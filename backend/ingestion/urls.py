from django.urls import path
from . import views

urlpatterns = [
    path('ingest/', views.ingest_file, name='ingest_file'),
    path('sample-data/', views.sample_data, name='sample_data'),
]
