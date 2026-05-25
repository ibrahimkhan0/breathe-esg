import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from emissions.models import EmissionRecord, IngestionBatch, AuditLog
AuditLog.objects.all().delete()
EmissionRecord.objects.all().delete()
IngestionBatch.objects.all().delete()
print("✓ Database cleared")

from django.contrib.auth.models import User
from emissions.models import Tenant, TenantUser

# Create tenant
tenant, _ = Tenant.objects.get_or_create(name='Apex Industries Ltd', slug='apex')

# Create users only — no sample data
def make_user(username, password, first, last, role):
    u, created = User.objects.get_or_create(username=username)
    if created:
        u.set_password(password)
        u.first_name = first
        u.last_name = last
        u.email = f'{username}@apex.com'
        u.save()
    TenantUser.objects.get_or_create(user=u, defaults={'tenant': tenant, 'role': role})

make_user('analyst', 'demo1234', 'Priya', 'Nair', 'analyst')
make_user('admin', 'demo1234', 'Saurav', 'Mehta', 'admin')
print("✓ Users ready")