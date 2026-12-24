# urls.py
from django.urls import path

from .views import PermitCreateView

app_name = "epermit_app"

urlpatterns = [
    path("create/", PermitCreateView.as_view(), name="permit-create"),
]