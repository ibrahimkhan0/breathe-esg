from django.contrib import admin
from .models import Tenant, TenantUser, IngestionBatch, EmissionRecord, AuditLog

admin.site.register(Tenant)
admin.site.register(TenantUser)
admin.site.register(IngestionBatch)
admin.site.register(EmissionRecord)
admin.site.register(AuditLog)
