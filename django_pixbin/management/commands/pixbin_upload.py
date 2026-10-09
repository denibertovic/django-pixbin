"""
Management command to upload images to Pixbin via API.
"""

import os

import requests
from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError
from pixbin import PixbinError

from django_pixbin import get_pixbin_client


class Command(BaseCommand):
    help = "Upload images to Pixbin via API"

    def add_arguments(self, parser):
        parser.add_argument("files", nargs="+", type=str, help="Image files to upload")
        parser.add_argument("--caption", type=str, help="Caption for the image(s)", default="")
        parser.add_argument("--private", action="store_true", help="Mark image(s) as private")
        parser.add_argument(
            "--retention-hours",
            type=int,
            default=-1,
            help="Retention hours (-1 for permanent)",
        )

    def handle(self, *args, **options):
        """Upload images to Pixbin."""
        files = options["files"]
        caption = options["caption"]
        private = options["private"]
        retention_hours = options["retention_hours"]

        self.stdout.write(self.style.SUCCESS(f"Uploading {len(files)} file(s) to Pixbin..."))
        self.stdout.write("")

        try:
            client = get_pixbin_client()
        except ImproperlyConfigured as e:
            raise CommandError(f"Failed to initialize Pixbin client: {e}") from e

        uploaded = []
        failed = []

        for filepath in files:
            # Validate file exists
            if not os.path.exists(filepath):
                self.stdout.write(self.style.ERROR(f"✗ File not found: {filepath}"))
                failed.append(filepath)
                continue

            # Get filename
            filename = os.path.basename(filepath)

            try:
                # Upload file
                self.stdout.write(f"Uploading {filename}...", ending="")

                image_id = client.upload_file(
                    filepath,
                    retention_hours=retention_hours,
                    caption=caption or filename,
                    private=private,
                )

                self.stdout.write(self.style.SUCCESS(" ✓"))
                self.stdout.write(f"  Image ID: {image_id}")

                # Generate example URLs
                original_url = f"{client.base_url}/api/v1/image/{image_id}"
                thumbnail_url = client.transform_url(image_id, "resize:300x300:fit")

                self.stdout.write(f"  Original: {original_url}")
                self.stdout.write(f"  Thumbnail: {thumbnail_url}")
                self.stdout.write("")

                uploaded.append((filename, image_id))

            except (PixbinError, requests.RequestException) as e:
                self.stdout.write(self.style.ERROR(" ✗"))
                self.stdout.write(f"  Error: {e}")
                self.stdout.write("")
                failed.append(filepath)

        # Summary
        self.stdout.write(self.style.SUCCESS(f"Successfully uploaded: {len(uploaded)}"))
        if failed:
            self.stdout.write(self.style.ERROR(f"Failed: {len(failed)}"))

        # Output uploaded IDs for scripting
        if uploaded:
            self.stdout.write("")
            self.stdout.write("Image IDs:")
            for filename, image_id in uploaded:
                self.stdout.write(f"  {image_id}  # {filename}")
