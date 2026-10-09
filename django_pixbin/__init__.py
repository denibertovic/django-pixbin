"""
Django Pixbin SDK

Django integration for the Pixbin Image API. Provides template tags, model fields,
forms, and management commands for working with Pixbin images in Django projects.

Usage:
    # settings.py
    INSTALLED_APPS = [
        ...
        'django_pixbin',
    ]

    PIXBIN_API_TOKEN = 'your_api_token_here'
    PIXBIN_BASE_URL = 'https://pixbin.net'  # optional, defaults to https://pixbin.net

    # models.py
    from django_pixbin.fields import PixbinImageField

    class Product(models.Model):
        image = PixbinImageField()

    # templates
    {% load pixbin %}
    <img src="{% pixbin_transform product.image 'resize:300x300:fit' %}" alt="{{ product.name }}">
"""

from importlib.metadata import PackageNotFoundError, version

from .client import get_pixbin_client
from .fields import PixbinImageField

try:
    __version__ = version("django-pixbin")
except PackageNotFoundError:
    # Running from a source checkout that was not pip-installed.
    __version__ = "0.0.0"
__all__ = ["PixbinImageField", "get_pixbin_client"]
