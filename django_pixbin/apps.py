"""
Django app configuration for django_pixbin.
"""

from django.apps import AppConfig


class DjangoPixbinConfig(AppConfig):
    """Configuration for the django_pixbin app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "django_pixbin"
    verbose_name = "Pixbin Image SDK"

    def ready(self):
        """App initialization."""
        # Import here to avoid AppRegistryNotReady errors
        pass
