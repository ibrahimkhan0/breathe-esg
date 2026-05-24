import csv
import io
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.models import User
from emissions.models import Tenant, IngestionBatch, EmissionRecord, AuditLog, TenantUser
from .parsers import parse_sap, parse_utility, parse_travel


def get_tenant(request):
    try:
        return request.user.tenant_user.tenant
    except Exception:
        return Tenant.objects.first()


SOURCE_PARSERS = {
    'sap_fuel_procurement': parse_sap,
    'utility_electricity': parse_utility,
    'corporate_travel': parse_travel,
}


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def ingest_file(request):
    """
    Accepts a CSV file upload + source_type.
    Creates an IngestionBatch and EmissionRecord rows.
    """
    source_type = request.data.get('source_type')
    if source_type not in SOURCE_PARSERS:
        return Response({'error': f'Unknown source_type: {source_type}'}, status=400)

    uploaded_file = request.FILES.get('file')
    if not uploaded_file:
        return Response({'error': 'No file uploaded'}, status=400)

    tenant = get_tenant(request)
    content = uploaded_file.read().decode('utf-8-sig', errors='replace')  # handle BOM

    parser_fn = SOURCE_PARSERS[source_type]
    records, errors = parser_fn(content)

    batch = IngestionBatch.objects.create(
        tenant=tenant,
        source_type=source_type,
        filename=uploaded_file.name,
        uploaded_by=request.user,
        status='ready_for_review' if records else 'failed',
        row_count=len(records),
        error_count=len(errors),
        notes=f"{len(errors)} parse errors." if errors else '',
    )

    created_records = []
    for rec in records:
        activity_date = rec.pop('activity_date')
        status_val = rec.pop('status', 'pending')
        flag_reason = rec.pop('flag_reason', '')

        # Convert floats back to Decimal-compatible
        er = EmissionRecord.objects.create(
            tenant=tenant,
            batch=batch,
            activity_date=activity_date,
            status=status_val,
            flag_reason=flag_reason,
            **rec
        )
        created_records.append(str(er.id))

    AuditLog.objects.create(
        tenant=tenant,
        user=request.user,
        action='ingest_file',
        batch=batch,
        detail={
            'source_type': source_type,
            'filename': uploaded_file.name,
            'rows_ingested': len(records),
            'errors': errors[:10],  # cap to avoid huge JSON
        }
    )

    return Response({
        'batch_id': str(batch.id),
        'source_type': source_type,
        'rows_ingested': len(records),
        'errors': errors,
        'status': batch.status,
    }, status=201)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def sample_data(request):
    """Return sample CSV content for each source type for UI download."""
    source_type = request.query_params.get('source_type', 'sap_fuel_procurement')

    samples = {
        'sap_fuel_procurement': """Belegnummer\tBuchungsdatum\tWerk\tKostenstelle\tMaterialbeschreibung\tMenge\tMengeneinheit\tWert\tWahrung\tLieferant
5100012301\t15.01.2024\tWK01\tCC-MFG-01\tDiesel Kraftstoff\t1.234,56\tL\t1.234,56\tINR\tBP India Ltd
5100012302\t22.01.2024\tWK02\tCC-LOG-02\tPetrol Regular\t876,00\tL\t876,00\tINR\tHP Fuel
5100012303\t03.02.2024\tWK01\tCC-MFG-01\tErdgas Heizung\t450,00\tM3\t450,00\tINR\tGAIL India
5100012304\t14.02.2024\tWK03\tCC-OPS-03\tDiesel Generator\t2.100,00\tL\t2100,00\tINR\tIOCL
5100012305\t28.02.2024\tWK01\tCC-MFG-01\tRaw Material Steel\t5.000,00\tKG\t45000,00\tINR\tTata Steel
5100012306\t05.03.2024\tWK02\tCC-LOG-02\tPackaging Material\t1.200,00\tKG\t12000,00\tINR\tSeal-It Corp
5100012307\t19.03.2024\tWK01\tCC-MFG-01\tLPG Cylinders\t300,00\tL\t3000,00\tINR\tBharat Gas""",

        'utility_electricity': """Meter ID,Location,Billing Period Start,Billing Period End,kWh,Tariff,Country,Cost,Currency
MTR-BLR-001,Bangalore Office,2024-01-05,2024-02-07,45230,Commercial HT,IN,361840,INR
MTR-BLR-002,Bangalore Factory,2024-01-05,2024-02-07,128450,Industrial HT,IN,1027600,INR
MTR-DEL-001,Delhi Office,2024-01-08,2024-02-09,32100,Commercial LT,IN,256800,INR
MTR-MUM-001,Mumbai Warehouse,2024-01-10,2024-02-12,89200,Industrial MT,IN,713600,INR
MTR-BLR-001,Bangalore Office,2024-02-08,2024-03-06,41800,Commercial HT,IN,334400,INR
MTR-BLR-002,Bangalore Factory,2024-02-08,2024-03-06,119700,Industrial HT,IN,957600,INR
MTR-HYD-001,Hyderabad R&D,2024-01-12,2024-02-14,28600,Commercial HT,IN,228800,INR""",

        'corporate_travel': """Trip ID,Traveler,Travel Type,Origin,Destination,Travel Date,Return Date,Cabin Class,Distance (km),Hotel Name,Nights,Amount,Currency,Cost Center
TRP-2024-001,Rahul Sharma,flight,DEL,BLR,2024-01-15,2024-01-18,economy,,,,15200,INR,CC-SALES
TRP-2024-002,Priya Nair,hotel,,,2024-01-15,2024-01-18,,,The Leela Bangalore,3,18000,INR,CC-SALES
TRP-2024-003,Rahul Sharma,taxi,BLR,BLR,2024-01-15,,,,,,800,INR,CC-SALES
TRP-2024-004,Amit Patel,flight,BOM,LHR,2024-01-20,2024-01-27,business,,,,285000,INR,CC-EXEC
TRP-2024-005,Amit Patel,hotel,,,2024-01-20,2024-01-27,,,Marriott London,7,140000,INR,CC-EXEC
TRP-2024-006,Sunita Rao,flight,DEL,DXB,2024-02-01,2024-02-03,economy,,,,22000,INR,CC-OPS
TRP-2024-007,Karthik Menon,train,DEL,BOM,2024-02-05,,economy,1400,,,2200,INR,CC-SALES
TRP-2024-008,Priya Nair,flight,BLR,MAA,2024-02-10,2024-02-12,economy,,,,8500,INR,CC-HR"""
    }

    return Response({
        'source_type': source_type,
        'csv_content': samples.get(source_type, ''),
        'filename': f'sample_{source_type}.csv',
    })
