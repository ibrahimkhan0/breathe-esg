from rest_framework import serializers
from .models import Tenant, IngestionBatch, EmissionRecord, AuditLog, TenantUser


class TenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = ['id', 'name', 'slug', 'created_at']


class IngestionBatchSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.SerializerMethodField()
    source_type_display = serializers.CharField(source='get_source_type_display', read_only=True)

    class Meta:
        model = IngestionBatch
        fields = ['id', 'tenant', 'source_type', 'source_type_display', 'filename',
                  'uploaded_by', 'uploaded_by_name', 'uploaded_at', 'status',
                  'row_count', 'error_count', 'notes']

    def get_uploaded_by_name(self, obj):
        return obj.uploaded_by.get_full_name() or obj.uploaded_by.username if obj.uploaded_by else None


class EmissionRecordSerializer(serializers.ModelSerializer):
    scope_display = serializers.CharField(source='get_scope_display', read_only=True)
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    reviewed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = EmissionRecord
        fields = '__all__'
        read_only_fields = ['id', 'tenant', 'batch', 'created_at', 'updated_at',
                            'source_raw_json', 'edit_history']

    def get_reviewed_by_name(self, obj):
        return obj.reviewed_by.get_full_name() or obj.reviewed_by.username if obj.reviewed_by else None


class AuditLogSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = ['id', 'action', 'user_name', 'detail', 'timestamp', 'record', 'batch']

    def get_user_name(self, obj):
        return obj.user.get_full_name() or obj.user.username if obj.user else 'System'
