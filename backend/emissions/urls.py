from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register('records', views.EmissionRecordViewSet, basename='record')
router.register('batches', views.IngestionBatchViewSet, basename='batch')
router.register('audit-log', views.AuditLogViewSet, basename='auditlog')

urlpatterns = [
    path('', include(router.urls)),
    path('health/', views.health),
    path('me/', views.me),
    path('dashboard/', views.dashboard_stats),
]
