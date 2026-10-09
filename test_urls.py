"""URL configuration for the standalone test suite."""

from django.urls import include, path

urlpatterns = [
    path("pixbin/", include("django_pixbin.urls")),
]
