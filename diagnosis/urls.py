from django.urls import path
from . import views

urlpatterns = [
    path("", views.home_dashboard, name="home_dashboard"),
    path("upload/", views.upload_diagnosis_pdf, name="upload_diagnosis_pdf"),
    path("encrypt/", views.encrypt_diagnosis_pdf, name="encrypt_diagnosis_pdf"),
    path("codes/", views.codes_lookup, name="codes_lookup"),
]