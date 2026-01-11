"""
Management command to check Pixbin API connection and configuration.
"""

from django.core.management.base import BaseCommand
from django.conf import settings
from django_pixbin import get_pixbin_client


class Command(BaseCommand):
    help = "Check Pixbin API connection and configuration"

    def handle(self, *args, **options):
        """Check Pixbin configuration and connectivity."""
        self.stdout.write(self.style.SUCCESS("Checking Pixbin configuration..."))
        self.stdout.write("")

        # Check settings
        api_token = getattr(settings, "PIXBIN_API_TOKEN", None)
        if not api_token:
            self.stdout.write(self.style.ERROR("✗ PIXBIN_API_TOKEN is not configured"))
            return
        self.stdout.write(self.style.SUCCESS("✓ PIXBIN_API_TOKEN is set"))

        try:
            base_url = settings.PIXBIN_BASE_URL
            self.stdout.write(self.style.SUCCESS(f"✓ PIXBIN_BASE_URL: {base_url}"))
        except AttributeError:
            base_url = "https://pixbin.net"
            self.stdout.write(
                self.style.WARNING(
                    f"⚠ PIXBIN_BASE_URL not set, using default: {base_url}"
                )
            )

        # Try to initialize client
        try:
            client = get_pixbin_client()
            self.stdout.write(self.style.SUCCESS("✓ Pixbin client initialized"))
            self.stdout.write(f"  Base URL: {client.base_url}")
            self.stdout.write(f"  API Token: {api_token[:8]}...")
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"✗ Failed to initialize client: {e}"))
            return

        # Test API connectivity (if possible)
        # Note: This would require a health check endpoint in the API
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Configuration check complete!"))
        self.stdout.write("")
        self.stdout.write("Usage examples:")
        self.stdout.write("  python manage.py pixbin_upload /path/to/image.jpg")
