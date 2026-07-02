"""Root URL configuration."""

from django.contrib import admin
from django.urls import include, path

from core.swagger import swagger_json, swagger_ui

urlpatterns = [
    path("admin/", admin.site.urls),
    path("swagger/", swagger_ui, name="swagger_ui"),
    path("swagger.json", swagger_json, name="swagger_json"),
    path("", include("core.urls")),
]
