from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.contrib.auth.models import User
from django.utils import timezone
from django.db.models import Count, Sum, Q
from .models import Tenant, IngestionBatch, EmissionRecord, AuditLog, TenantUser
from .serializers import (TenantSerializer, IngestionBatchSerializer,
                           EmissionRecordSerializer, AuditLogSerializer)


def get_tenant(request):
    try:
        return request.user.tenant_user.tenant
    except Exception:
        return Tenant.objects.first()


@api_view(['GET'])
@permission_classes([AllowAny])
def health(request):
    return Response({'status': 'ok'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def me(request):
    user = request.user
    try:
        tu = user.tenant_user
        tenant = tu.tenant
        role = tu.role
    except Exception:
        tenant = None
        role = 'analyst'
    return Response({
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'full_name': user.get_full_name(),
        'role': role,
        'tenant': TenantSerializer(tenant).data if tenant else None,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dashboard_stats(request):
    tenant = get_tenant(request)
    records = EmissionRecord.objects.filter(tenant=tenant)

    total_co2e = records.filter(co2e_kg__isnull=False).aggregate(t=Sum('co2e_kg'))['t'] or 0
    by_scope = {}
    for scope in ['1', '2', '3']:
        val = records.filter(scope=scope, co2e_kg__isnull=False).aggregate(t=Sum('co2e_kg'))['t'] or 0
        by_scope[f'scope_{scope}'] = round(float(val) / 1000, 2)

    pending = records.filter(status='pending').count()
    flagged = records.filter(status='flagged').count()
    approved = records.filter(status='approved').count()
    rejected = records.filter(status='rejected').count()

    batches = IngestionBatch.objects.filter(tenant=tenant)
    recent_batches = IngestionBatchSerializer(batches[:5], many=True).data

    # Monthly trend
    from django.db.models.functions import TruncMonth
    monthly = (
        records.filter(co2e_kg__isnull=False)
        .annotate(month=TruncMonth('activity_date'))
        .values('month', 'scope')
        .annotate(total=Sum('co2e_kg'))
        .order_by('month')
    )
    monthly_data = {}
    for row in monthly:
        key = row['month'].strftime('%Y-%m') if row['month'] else 'unknown'
        if key not in monthly_data:
            monthly_data[key] = {'month': key, 'scope_1': 0, 'scope_2': 0, 'scope_3': 0}
        monthly_data[key][f"scope_{row['scope']}"] = round(float(row['total']) / 1000, 2)

    return Response({
        'total_co2e_tonnes': round(float(total_co2e) / 1000, 2),
        'by_scope': by_scope,
        'review_queue': {
            'pending': pending,
            'flagged': flagged,
            'approved': approved,
            'rejected': rejected,
        },
        'recent_batches': recent_batches,
        'monthly_trend': sorted(monthly_data.values(), key=lambda x: x['month']),
    })


class EmissionRecordViewSet(viewsets.ModelViewSet):
    serializer_class = EmissionRecordSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        tenant = get_tenant(self.request)
        qs = EmissionRecord.objects.filter(tenant=tenant).select_related('batch', 'reviewed_by')

        scope = self.request.query_params.get('scope')
        status_filter = self.request.query_params.get('status')
        source_type = self.request.query_params.get('source_type')
        batch_id = self.request.query_params.get('batch')
        search = self.request.query_params.get('search')

        if scope:
            qs = qs.filter(scope=scope)
        if status_filter:
            qs = qs.filter(status=status_filter)
        if source_type:
            qs = qs.filter(batch__source_type=source_type)
        if batch_id:
            qs = qs.filter(batch_id=batch_id)
        if search:
            qs = qs.filter(
                Q(activity_description__icontains=search) |
                Q(source_vendor__icontains=search) |
                Q(source_plant_code__icontains=search) |
                Q(source_location__icontains=search)
            )
        return qs

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        record = self.get_object()
        note = request.data.get('note', '')
        old_status = record.status
        record.status = 'approved'
        record.reviewed_by = request.user
        record.reviewed_at = timezone.now()
        if note:
            record.analyst_note = note
        record.save()
        AuditLog.objects.create(
            tenant=get_tenant(request),
            user=request.user,
            action='approve_record',
            record=record,
            detail={'old_status': old_status, 'note': note}
        )
        return Response({'status': 'approved'})

    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        record = self.get_object()
        note = request.data.get('note', '')
        old_status = record.status
        record.status = 'rejected'
        record.reviewed_by = request.user
        record.reviewed_at = timezone.now()
        record.analyst_note = note
        record.save()
        AuditLog.objects.create(
            tenant=get_tenant(request),
            user=request.user,
            action='reject_record',
            record=record,
            detail={'old_status': old_status, 'note': note}
        )
        return Response({'status': 'rejected'})

    @action(detail=True, methods=['post'])
    def flag(self, request, pk=None):
        record = self.get_object()
        reason = request.data.get('reason', 'Manually flagged by analyst')
        record.status = 'flagged'
        record.flag_reason = reason
        record.save()
        AuditLog.objects.create(
            tenant=get_tenant(request),
            user=request.user,
            action='flag_record',
            record=record,
            detail={'reason': reason}
        )
        return Response({'status': 'flagged'})

    @action(detail=False, methods=['post'])
    def bulk_approve(self, request):
        ids = request.data.get('ids', [])
        tenant = get_tenant(request)
        records = EmissionRecord.objects.filter(tenant=tenant, id__in=ids, status='pending')
        count = records.count()
        records.update(status='approved', reviewed_by=request.user, reviewed_at=timezone.now())
        AuditLog.objects.create(
            tenant=tenant,
            user=request.user,
            action='bulk_approve',
            detail={'count': count, 'ids': [str(i) for i in ids]}
        )
        return Response({'approved': count})


class IngestionBatchViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = IngestionBatchSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        tenant = get_tenant(self.request)
        return IngestionBatch.objects.filter(tenant=tenant)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        tenant = get_tenant(self.request)
        return AuditLog.objects.filter(tenant=tenant).select_related('user')
