"""
URL configuration for django_pixbin.

Include these URLs in your project's urlpatterns:

    from django.urls import path, include

    urlpatterns = [
        ...
        path('pixbin/', include('django_pixbin.urls')),
    ]
"""

from django.urls import path

from . import views

app_name = "django_pixbin"

urlpatterns = [
    path(
        "presigned-url/",
        views.get_presigned_url,
        name="presigned_url",
    ),
    path(
        "complete-upload/",
        views.complete_upload,
        name="complete_upload",
    ),
    path(
        "image/<uuid:image_id>/exists/",
        views.check_image_exists,
        name="check_image_exists",
    ),
]
