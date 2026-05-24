from django.db import models
from django.contrib.auth.models import User
import uuid


class Tenant(models.Model):
    """Multi-tenant: one per client company."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    slug = models.SlugField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class TenantUser(models.Model):
    """Associates a Django user with a tenant and role."""
    ROLE_CHOICES = [('analyst', 'Analyst'), ('admin', 'Admin'), ('viewer', 'Viewer')]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='tenant_user')
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='users')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='analyst')

    def __str__(self):
        return f"{self.user.username} @ {self.tenant.name}"


class IngestionBatch(models.Model):
    """One upload / pull session. Tracks provenance."""
    SOURCE_TYPES = [
        ('sap_fuel_procurement', 'SAP Fuel & Procurement'),
        ('utility_electricity', 'Utility Electricity'),
        ('corporate_travel', 'Corporate Travel'),
    ]
    STATUS_CHOICES = [
        ('processing', 'Processing'),
        ('ready_for_review', 'Ready for Review'),
        ('approved', 'Approved'),
        ('failed', 'Failed'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='batches')
    source_type = models.CharField(max_length=50, choices=SOURCE_TYPES)
    filename = models.CharField(max_length=500, blank=True)
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='processing')
    row_count = models.IntegerField(default=0)
    error_count = models.IntegerField(default=0)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return f"{self.source_type} batch @ {self.uploaded_at:%Y-%m-%d %H:%M}"


class EmissionRecord(models.Model):
    """
    Normalized emission row. Source of truth for all ingested data.
    Scope 1: Direct (fuel combustion, company vehicles)
    Scope 2: Indirect electricity purchased
    Scope 3: Value chain (business travel, procurement)
    """
    SCOPE_CHOICES = [('1', 'Scope 1'), ('2', 'Scope 2'), ('3', 'Scope 3')]
    CATEGORY_CHOICES = [
        # Scope 1
        ('stationary_combustion', 'Stationary Combustion'),
        ('mobile_combustion', 'Mobile Combustion'),
        # Scope 2
        ('purchased_electricity', 'Purchased Electricity'),
        # Scope 3
        ('business_travel_air', 'Business Travel – Air'),
        ('business_travel_ground', 'Business Travel – Ground'),
        ('business_travel_hotel', 'Business Travel – Hotel'),
        ('purchased_goods', 'Purchased Goods & Services'),
        ('fuel_energy_upstream', 'Fuel & Energy Upstream'),
    ]
    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('flagged', 'Flagged – Needs Attention'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='records')
    batch = models.ForeignKey(IngestionBatch, on_delete=models.CASCADE, related_name='records')

    # Scope / category classification
    scope = models.CharField(max_length=1, choices=SCOPE_CHOICES)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)

    # Activity data (raw, preserved from source)
    source_row_id = models.CharField(max_length=200, blank=True, help_text="Row identifier in source system")
    activity_date = models.DateField()
    activity_description = models.CharField(max_length=500)
    raw_quantity = models.DecimalField(max_digits=20, decimal_places=6)
    raw_unit = models.CharField(max_length=50, help_text="Unit as received from source")

    # Normalized activity (after unit conversion)
    normalized_quantity = models.DecimalField(max_digits=20, decimal_places=6)
    normalized_unit = models.CharField(max_length=50, help_text="Canonical unit post-normalization")

    # Emission calculation
    emission_factor = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    emission_factor_source = models.CharField(max_length=200, blank=True, help_text="e.g. IPCC AR6, DEFRA 2023")
    co2e_kg = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True,
                                   help_text="CO2 equivalent in kg")

    # Source metadata (provenance)
    source_plant_code = models.CharField(max_length=100, blank=True)
    source_cost_center = models.CharField(max_length=100, blank=True)
    source_vendor = models.CharField(max_length=255, blank=True)
    source_location = models.CharField(max_length=255, blank=True)
    source_raw_json = models.JSONField(default=dict, help_text="Full original row preserved as JSON")

    # Review workflow
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    flag_reason = models.TextField(blank=True, help_text="Why this row was auto-flagged")
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name='reviewed_records')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    analyst_note = models.TextField(blank=True)

    # Audit trail: was this row manually edited post-ingestion?
    is_manually_edited = models.BooleanField(default=False)
    edit_history = models.JSONField(default=list, help_text="List of {field, old, new, by, at}")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-activity_date']
        indexes = [
            models.Index(fields=['tenant', 'scope', 'status']),
            models.Index(fields=['tenant', 'activity_date']),
            models.Index(fields=['batch', 'status']),
        ]

    def __str__(self):
        return f"{self.get_scope_display()} | {self.category} | {self.activity_date} | {self.co2e_kg} kgCO2e"


class AuditLog(models.Model):
    """Immutable audit trail for all analyst actions."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=100)  # e.g. 'approve_record', 'reject_record', 'edit_field'
    record = models.ForeignKey(EmissionRecord, on_delete=models.SET_NULL, null=True, blank=True)
    batch = models.ForeignKey(IngestionBatch, on_delete=models.SET_NULL, null=True, blank=True)
    detail = models.JSONField(default=dict)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
