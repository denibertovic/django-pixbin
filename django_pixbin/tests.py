"""
Tests for django_pixbin SDK.
"""

import os
import tempfile
import uuid
from io import StringIO
from unittest.mock import Mock, patch

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.management import call_command
from django.db import models
from django.template import Context, Template
from django.test import TestCase, override_settings
from django.urls import reverse

from .client import get_pixbin_client
from .fields import PixbinImageField
from .forms import PixbinImageField as PixbinFormField
from .forms import PixbinImageUploadWidget, PixbinImageWidget


# Sample model for field testing
class SampleProduct(models.Model):
    """Sample model with PixbinImageField for testing."""

    name = models.CharField(max_length=200)
    image = PixbinImageField(blank=True, null=True)

    class Meta:
        app_label = "django_pixbin"


@override_settings(
    PIXBIN_API_TOKEN="test_token_12345", PIXBIN_BASE_URL="https://test.pixbin.net"
)
class ClientTests(TestCase):
    """Tests for Pixbin client initialization."""

    def setUp(self):
        """Clear client cache before each test."""
        get_pixbin_client.cache_clear()

    def test_get_client_with_settings(self):
        """Test that client is configured from Django settings."""
        client = get_pixbin_client()

        self.assertEqual(client.api_token, "test_token_12345")
        self.assertEqual(client.base_url, "https://test.pixbin.net")

    def test_get_client_singleton(self):
        """Test that get_pixbin_client returns same instance."""
        client1 = get_pixbin_client()
        client2 = get_pixbin_client()

        self.assertIs(client1, client2)

    @override_settings(PIXBIN_API_TOKEN=None)
    def test_missing_api_token_raises_error(self):
        """Test that missing API token raises ImproperlyConfigured."""
        # Clear cache
        get_pixbin_client.cache_clear()

        with self.assertRaises(ImproperlyConfigured):
            get_pixbin_client()

    @override_settings()
    def test_default_base_url(self):
        """Test that base URL defaults to https://pixbin.net."""
        del settings.PIXBIN_BASE_URL  # Remove setting
        get_pixbin_client.cache_clear()

        client = get_pixbin_client()
        self.assertEqual(client.base_url, "https://pixbin.net")


@override_settings(
    PIXBIN_API_TOKEN="test_token", PIXBIN_BASE_URL="https://test.pixbin.net"
)
class TemplateTagTests(TestCase):
    """Tests for Pixbin template tags."""

    def setUp(self):
        """Set up test fixtures."""
        self.image_id = str(uuid.uuid4())
        self.mock_client = Mock()
        self.mock_client.base_url = "https://test.pixbin.net"

    @patch("django_pixbin.templatetags.pixbin.get_pixbin_client")
    def test_pixbin_transform_tag(self, mock_get_client):
        """Test pixbin_transform template tag."""
        mock_get_client.return_value = self.mock_client
        self.mock_client.transform_url.return_value = f"https://test.pixbin.net/api/v1/image/sig/resize:300x300:fit/{self.image_id}"

        template = Template(
            "{% load pixbin %}{% pixbin_transform image_id 'resize:300x300:fit' %}"
        )
        context = Context({"image_id": self.image_id})
        output = template.render(context)

        self.mock_client.transform_url.assert_called_once_with(
            self.image_id, "resize:300x300:fit"
        )
        self.assertIn("resize:300x300:fit", output)

    @patch("django_pixbin.templatetags.pixbin.get_pixbin_client")
    def test_pixbin_thumbnail_tag(self, mock_get_client):
        """Test pixbin_thumbnail template tag."""
        mock_get_client.return_value = self.mock_client
        self.mock_client.transform_url.return_value = (
            "https://test.pixbin.net/thumbnail"
        )

        template = Template("{% load pixbin %}{% pixbin_thumbnail image_id 300 300 %}")
        context = Context({"image_id": self.image_id})
        template.render(context)  # Execute to trigger mock calls

        self.mock_client.transform_url.assert_called_once()
        call_args = self.mock_client.transform_url.call_args
        self.assertEqual(call_args[0][0], self.image_id)
        self.assertIn("resize:300x300", call_args[0][1])

    @patch("django_pixbin.templatetags.pixbin.get_pixbin_client")
    def test_pixbin_srcset_tag(self, mock_get_client):
        """Test pixbin_srcset template tag."""
        mock_get_client.return_value = self.mock_client

        def mock_transform(img_id, params):
            return f"https://test.pixbin.net/api/v1/image/sig/{params}/{img_id}"

        self.mock_client.transform_url.side_effect = mock_transform

        template = Template(
            "{% load pixbin %}{% pixbin_srcset image_id '300x300:fit@400w,600x600:fit@800w' %}"
        )
        context = Context({"image_id": self.image_id})
        output = template.render(context)

        self.assertIn("400w", output)
        self.assertIn("800w", output)
        self.assertIn(",", output)  # Should be comma-separated

    @patch("django_pixbin.templatetags.pixbin.get_pixbin_client")
    def test_pixbin_url_filter(self, mock_get_client):
        """Test pixbin_url template filter."""
        mock_get_client.return_value = self.mock_client
        self.mock_client.transform_url.return_value = (
            "https://test.pixbin.net/transformed"
        )

        template = Template(
            "{% load pixbin %}{{ image_id|pixbin_url:'resize:300x300:fit' }}"
        )
        context = Context({"image_id": self.image_id})
        output = template.render(context)

        self.assertIn("https://test.pixbin.net/transformed", output)

    def test_template_tags_with_empty_image_id(self):
        """Test that template tags handle empty image IDs gracefully."""
        template = Template(
            "{% load pixbin %}{% pixbin_transform image_id 'resize:300x300:fit' %}"
        )
        context = Context({"image_id": None})
        output = template.render(context)

        self.assertEqual(output.strip(), "")


class ModelFieldTests(TestCase):
    """Tests for PixbinImageField."""

    def test_field_accepts_uuid(self):
        """Test that field accepts valid UUID."""
        image_id = uuid.uuid4()
        field = PixbinImageField()

        # Should not raise
        field.validate(image_id, None)

    def test_field_accepts_string_uuid(self):
        """Test that field accepts string UUID."""
        image_id = str(uuid.uuid4())
        field = PixbinImageField()

        # Should not raise
        field.validate(image_id, None)

    def test_field_rejects_invalid_uuid(self):
        """Test that field rejects invalid UUID."""
        field = PixbinImageField()

        with self.assertRaises(ValidationError):
            field.validate("not-a-uuid", None)

    def test_field_accepts_none_when_nullable(self):
        """Test that field accepts None when nullable."""
        field = PixbinImageField(null=True, blank=True)

        # Should not raise
        field.validate(None, None)

    def test_field_path_for_migrations(self):
        """Test that field uses correct path in migrations."""
        field = PixbinImageField()
        _, path, _, _ = field.deconstruct()

        self.assertEqual(path, "django_pixbin.fields.PixbinImageField")

    @patch("django_pixbin.client.get_pixbin_client")
    def test_model_helper_methods(self, mock_get_client):
        """Test that field adds helper methods to model."""
        # Create test model instance
        product = SampleProduct(name="Test Product", image=uuid.uuid4())

        self.assertTrue(hasattr(product, "get_image_url"))
        self.assertFalse(hasattr(product, "get_image_transform_url"))

    def test_formfield_defaults_to_preview_widget(self):
        """Model field produces the form field with the preview widget."""
        formfield = SampleProduct._meta.get_field("image").formfield()

        self.assertIsInstance(formfield, PixbinFormField)
        self.assertIsInstance(formfield.widget, PixbinImageWidget)


class FormFieldTests(TestCase):
    """Tests for form fields."""

    def test_pixbin_form_field_accepts_uuid(self):
        """Test that form field accepts valid UUID."""
        field = PixbinFormField()
        image_id = str(uuid.uuid4())

        cleaned = field.clean(image_id)
        self.assertEqual(str(cleaned), image_id)

    def test_pixbin_form_field_rejects_invalid(self):
        """Test that form field rejects invalid UUID."""
        field = PixbinFormField()

        with self.assertRaises(ValidationError):
            field.clean("not-a-uuid")

    def test_preview_widget_renders_check_endpoint(self):
        """Widget exposes the exists endpoint for its JS preview."""
        html = PixbinFormField().widget.render("image", None)

        self.assertIn('data-check-endpoint="/pixbin/image/__IMAGE_ID__/exists/"', html)


class UploadWidgetTests(TestCase):
    """Tests for the direct upload widget."""

    def test_reads_uuid_from_post_data(self):
        """The UUID arrives as regular POST data, not as an uploaded file."""
        image_id = str(uuid.uuid4())
        widget = PixbinImageUploadWidget()

        value = widget.value_from_datadict({"image": image_id}, {}, "image")

        self.assertEqual(value, image_id)
        self.assertFalse(widget.needs_multipart_form)

    def test_form_with_upload_widget_validates(self):
        class UploadForm(forms.Form):
            image = PixbinFormField(widget=PixbinImageUploadWidget())

        image_id = uuid.uuid4()
        form = UploadForm({"image": str(image_id)})

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["image"], image_id)

    def test_file_input_has_no_required_attribute(self):
        class UploadForm(forms.Form):
            image = PixbinFormField(widget=PixbinImageUploadWidget())

        html = str(UploadForm()["image"])

        self.assertIn('type="file"', html)
        self.assertNotIn("required", html)


class ViewTests(TestCase):
    """Tests for the upload and preview endpoints."""

    def setUp(self):
        self.image_id = uuid.uuid4()
        self.url = reverse("django_pixbin:check_image_exists", args=[self.image_id])

    def test_check_image_exists_requires_login(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)

    def test_presigned_url_requires_login(self):
        response = self.client.post(
            reverse("django_pixbin:presigned_url"),
            content_type="application/json",
            data="{}",
        )

        self.assertEqual(response.status_code, 302)

    @patch("django_pixbin.views.get_pixbin_client")
    def test_check_image_exists_returns_preview(self, mock_get_client):
        client = Mock()
        client.get_status.return_value = {"processing_status": "completed"}
        client.transform_url.return_value = "https://test.pixbin.net/preview"
        mock_get_client.return_value = client
        user = get_user_model().objects.create_user("u", password="pw")
        self.client.force_login(user)

        response = self.client.get(self.url, {"thumbnail_size": "200x200"})

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["exists"])
        self.assertEqual(data["preview_url"], "https://test.pixbin.net/preview")
        client.transform_url.assert_called_once_with(
            str(self.image_id), "resize:200x200:fit"
        )


@override_settings(
    PIXBIN_API_TOKEN="test_token", PIXBIN_BASE_URL="https://test.pixbin.net"
)
class ManagementCommandTests(TestCase):
    """Tests for management commands."""

    def test_pixbin_status_command(self):
        """Test pixbin_status command runs successfully."""
        out = StringIO()
        call_command("pixbin_status", stdout=out)

        output = out.getvalue()
        self.assertIn("PIXBIN_API_TOKEN is set", output)
        self.assertIn("PIXBIN_BASE_URL", output)

    @patch("django_pixbin.management.commands.pixbin_upload.get_pixbin_client")
    def test_pixbin_upload_command(self, mock_get_client):
        """Test pixbin_upload command."""
        # Create temporary test file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".jpg", delete=False) as f:
            f.write("fake image data")
            temp_path = f.name

        try:
            # Mock client
            mock_client = Mock()
            mock_client.base_url = "https://test.pixbin.net"
            mock_client.upload_file.return_value = str(uuid.uuid4())
            mock_client.transform_url.return_value = "https://test.pixbin.net/thumbnail"
            mock_get_client.return_value = mock_client

            # Run command
            out = StringIO()
            call_command("pixbin_upload", temp_path, stdout=out)

            output = out.getvalue()
            self.assertIn("Successfully uploaded", output)
            self.assertIn("Image ID:", output)

            # Verify upload was called
            mock_client.upload_file.assert_called_once()

        finally:
            # Clean up
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    @patch("django_pixbin.management.commands.pixbin_upload.get_pixbin_client")
    def test_pixbin_upload_with_options(self, mock_get_client):
        """Test pixbin_upload command with options."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".jpg", delete=False) as f:
            f.write("fake image data")
            temp_path = f.name

        try:
            mock_client = Mock()
            mock_client.base_url = "https://test.pixbin.net"
            mock_client.upload_file.return_value = str(uuid.uuid4())
            mock_client.transform_url.return_value = "https://test.pixbin.net/thumbnail"
            mock_get_client.return_value = mock_client

            out = StringIO()
            call_command(
                "pixbin_upload",
                temp_path,
                "--caption",
                "Test Image",
                "--private",
                "--retention-hours",
                "24",
                stdout=out,
            )

            # Verify options were passed
            call_args = mock_client.upload_file.call_args
            self.assertEqual(call_args[1]["caption"], "Test Image")
            self.assertEqual(call_args[1]["private"], True)
            self.assertEqual(call_args[1]["retention_hours"], 24)

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    @override_settings(PIXBIN_API_TOKEN=None)
    def test_pixbin_status_missing_token(self):
        """Test pixbin_status command when token is missing."""
        get_pixbin_client.cache_clear()

        out = StringIO()
        call_command("pixbin_status", stdout=out)

        output = out.getvalue()
        self.assertIn("PIXBIN_API_TOKEN is not configured", output)
