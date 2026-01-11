"""
Django-configured Pixbin client.

Provides a singleton PixbinClient configured from Django settings.
"""

from django.conf import settings
from functools import lru_cache

from pixbin import PixbinClient


@lru_cache(maxsize=1)
def get_pixbin_client():
    """
    Get configured Pixbin client from Django settings.

    Settings:
        PIXBIN_API_TOKEN (required): Your Pixbin API token
        PIXBIN_BASE_URL (optional): Base URL, defaults to https://pixbin.net

    Returns:
        PixbinClient: Configured client instance

    Raises:
        ImproperlyConfigured: If PIXBIN_API_TOKEN is not set

    Example:
        >>> from django_pixbin import get_pixbin_client
        >>> client = get_pixbin_client()
        >>> image_id = client.upload_file('photo.jpg')
    """
    from django.core.exceptions import ImproperlyConfigured

    api_token = getattr(settings, "PIXBIN_API_TOKEN", None)
    if not api_token:
        raise ImproperlyConfigured(
            "PIXBIN_API_TOKEN must be set in Django settings. "
            "Get your token from https://pixbin.net/account/settings"
        )

    base_url = getattr(settings, "PIXBIN_BASE_URL", "https://pixbin.net")

    return PixbinClient(api_token=api_token, base_url=base_url)
