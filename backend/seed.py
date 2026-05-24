"""
Seed script: creates demo tenant, users, and ingests sample data for all 3 sources.
"""
import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from django.contrib.auth.models import User
from emissions.models import Tenant, TenantUser, IngestionBatch, EmissionRecord
from ingestion.parsers import parse_sap, parse_utility, parse_travel

# ── Create tenant ──────────────────────────────────────────────────────────
tenant, _ = Tenant.objects.get_or_create(name='Apex Industries Ltd', slug='apex')

# ── Create users ───────────────────────────────────────────────────────────
def make_user(username, password, first, last, role):
    u, created = User.objects.get_or_create(username=username)
    if created:
        u.set_password(password)
        u.first_name = first
        u.last_name = last
        u.email = f'{username}@apex.com'
        u.save()
    TenantUser.objects.get_or_create(user=u, defaults={'tenant': tenant, 'role': role})
    return u

analyst = make_user('analyst', 'demo1234', 'Priya', 'Nair', 'analyst')
admin_u = make_user('admin', 'demo1234', 'Saurav', 'Mehta', 'admin')
print("✓ Users created: analyst / admin (password: demo1234)")

# ── Sample data ────────────────────────────────────────────────────────────
SAP_CSV = """Belegnummer\tBuchungsdatum\tWerk\tKostenstelle\tMaterialbeschreibung\tMenge\tMengeneinheit\tWert\tWahrung\tLieferant
5100012301\t15.01.2024\tWK01\tCC-MFG-01\tDiesel Kraftstoff\t1.234,56\tL\t98765\tINR\tBP India Ltd
5100012302\t22.01.2024\tWK02\tCC-LOG-02\tPetrol Regular\t876,00\tL\t70080\tINR\tHP Fuel
5100012303\t03.02.2024\tWK01\tCC-MFG-01\tErdgas Heizung\t450,00\tM3\t36000\tINR\tGAIL India
5100012304\t14.02.2024\tWK03\tCC-OPS-03\tDiesel Generator\t2100,00\tL\t168000\tINR\tIOCL
5100012305\t28.02.2024\tWK01\tCC-MFG-01\tRaw Material Steel\t5000,00\tKG\t450000\tINR\tTata Steel
5100012306\t05.03.2024\tWK02\tCC-LOG-02\tPackaging Material\t1200,00\tKG\t120000\tINR\tSeal-It Corp
5100012307\t19.03.2024\tWK01\tCC-MFG-01\tLPG Cylinders\t300,00\tL\t30000\tINR\tBharat Gas
5100012308\t02.04.2024\tWK02\tCC-LOG-02\tDiesel Kraftstoff\t3200,00\tL\t256000\tINR\tHP Fuel
5100012309\t15.04.2024\tWK03\tCC-OPS-03\tNatural Gas\t680,00\tM3\t54400\tINR\tGAIL India
5100012310\t29.04.2024\tWK01\tCC-MFG-01\tChemicals Procurement\t8500,00\tKG\t850000\tINR\tReliance Chemicals"""

UTILITY_CSV = """Meter ID,Location,Billing Period Start,Billing Period End,kWh,Tariff,Country,Cost,Currency
MTR-BLR-001,Bangalore Office,2024-01-05,2024-02-07,45230,Commercial HT,IN,361840,INR
MTR-BLR-002,Bangalore Factory,2024-01-05,2024-02-07,128450,Industrial HT,IN,1027600,INR
MTR-DEL-001,Delhi Office,2024-01-08,2024-02-09,32100,Commercial LT,IN,256800,INR
MTR-MUM-001,Mumbai Warehouse,2024-01-10,2024-02-12,89200,Industrial MT,IN,713600,INR
MTR-BLR-001,Bangalore Office,2024-02-08,2024-03-06,41800,Commercial HT,IN,334400,INR
MTR-BLR-002,Bangalore Factory,2024-02-08,2024-03-06,119700,Industrial HT,IN,957600,INR
MTR-HYD-001,Hyderabad R&D,2024-01-12,2024-02-14,28600,Commercial HT,IN,228800,INR
MTR-DEL-001,Delhi Office,2024-02-10,2024-03-11,29800,Commercial LT,IN,238400,INR
MTR-MUM-001,Mumbai Warehouse,2024-02-13,2024-03-14,94500,Industrial MT,IN,756000,INR
MTR-BLR-003,Bangalore DC,2024-01-03,2024-02-05,215400,Data Center HT,IN,1723200,INR"""

TRAVEL_CSV = """Trip ID,Traveler,Travel Type,Origin,Destination,Travel Date,Return Date,Cabin Class,Distance (km),Hotel Name,Nights,Amount,Currency,Cost Center
TRP-2024-001,Rahul Sharma,flight,DEL,BLR,2024-01-15,2024-01-18,economy,,,,15200,INR,CC-SALES
TRP-2024-002,Rahul Sharma,hotel,,,2024-01-15,2024-01-18,,,The Leela Bangalore,3,18000,INR,CC-SALES
TRP-2024-003,Rahul Sharma,taxi,BLR,BLR,2024-01-15,,,,,,800,INR,CC-SALES
TRP-2024-004,Amit Patel,flight,BOM,LHR,2024-01-20,2024-01-27,business,,,,285000,INR,CC-EXEC
TRP-2024-005,Amit Patel,hotel,,,2024-01-20,2024-01-27,,,Marriott London,7,140000,INR,CC-EXEC
TRP-2024-006,Sunita Rao,flight,DEL,DXB,2024-02-01,2024-02-03,economy,,,,22000,INR,CC-OPS
TRP-2024-007,Karthik Menon,train,DEL,BOM,2024-02-05,,economy,1400,,,2200,INR,CC-SALES
TRP-2024-008,Priya Mehta,flight,BLR,MAA,2024-02-10,2024-02-12,economy,,,,8500,INR,CC-HR
TRP-2024-009,Amit Patel,flight,LHR,JFK,2024-02-15,2024-02-22,business,,,,385000,INR,CC-EXEC
TRP-2024-010,Sunita Rao,hotel,,,2024-02-15,2024-02-22,,,The Plaza New York,7,210000,INR,CC-EXEC
TRP-2024-011,Rahul Sharma,flight,DEL,BOM,2024-03-03,2024-03-05,economy,,,,9800,INR,CC-SALES
TRP-2024-012,Vikram Singh,flight,DEL,SIN,2024-03-10,2024-03-14,premium_economy,,,,65000,INR,CC-BD"""

def ingest(source_type, csv_content, parser_fn):
    records, errors = parser_fn(csv_content)
    batch = IngestionBatch.objects.create(
        tenant=tenant,
        source_type=source_type,
        filename=f'seed_{source_type}.csv',
        uploaded_by=admin_u,
        status='ready_for_review',
        row_count=len(records),
        error_count=len(errors),
    )
    for rec in records:
        activity_date = rec.pop('activity_date')
        status_val = rec.pop('status', 'pending')
        flag_reason = rec.pop('flag_reason', '')
        EmissionRecord.objects.create(
            tenant=tenant,
            batch=batch,
            activity_date=activity_date,
            status=status_val,
            flag_reason=flag_reason,
            **rec
        )
    print(f"✓ {source_type}: {len(records)} records, {len(errors)} errors")

ingest('sap_fuel_procurement', SAP_CSV, parse_sap)
ingest('utility_electricity', UTILITY_CSV, parse_utility)
ingest('corporate_travel', TRAVEL_CSV, parse_travel)

# Approve a few for realism
ids = list(EmissionRecord.objects.filter(tenant=tenant, status='pending').values_list('id', flat=True)[:4])
EmissionRecord.objects.filter(id__in=ids).update(status='approved')
print("✓ Seed complete")
