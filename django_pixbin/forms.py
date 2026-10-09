"""
Django form fields and widgets for Pixbin images.

Provides form integration for uploading and managing Pixbin images.
"""

from typing import ClassVar

import requests
from django import forms
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.urls import NoReverseMatch, reverse
from pixbin import PixbinError


class PixbinImageWidget(forms.TextInput):
    """
    Text input for a Pixbin image ID with a live thumbnail preview.

    This is the default widget for the model PixbinImageField, so ModelForms
    and the admin show the current image without extra configuration.

    Example:
        class ProductForm(forms.Form):
            image = PixbinImageField(widget=PixbinImageWidget(thumbnail_size="200x200"))
    """

    template_name = "django_pixbin/widgets/pixbin_image.html"

    def __init__(self, attrs=None, thumbnail_size="300x300"):
        """
        Initialize widget.

        Args:
            attrs: HTML attributes for the input
            thumbnail_size: Size for preview thumbnail (default: '300x300')
        """
        self.thumbnail_size = thumbnail_size
        super().__init__(attrs)

    def get_context(self, name, value, attrs):
        """Add Pixbin preview URL and check endpoint to context."""
        from django.urls import reverse

        from .client import get_pixbin_client

        context = super().get_context(name, value, attrs)

        context["widget"]["thumbnail_size"] = self.thumbnail_size
        context["widget"]["preview_url"] = None

        # Build the check endpoint URL pattern for JS (replace the UUID placeholder)
        try:
            placeholder = "00000000-0000-0000-0000-000000000000"
            check_url = reverse("django_pixbin:check_image_exists", args=[placeholder])
            context["widget"]["check_endpoint"] = check_url.replace(
                placeholder, "__IMAGE_ID__"
            )
        except NoReverseMatch:
            context["widget"]["check_endpoint"] = None

        if value:
            try:
                client = get_pixbin_client()
            except ImproperlyConfigured:
                return context
            context["widget"]["preview_url"] = client.transform_url(
                str(value), f"resize:{self.thumbnail_size}:fit"
            )

        return context


class PixbinImageField(forms.UUIDField):
    """
    Form field for Pixbin image IDs.

    Validates that the value is a valid UUID and optionally verifies
    the image exists in Pixbin.

    Example:
        class ProductForm(forms.Form):
            name = forms.CharField(max_length=200)
            image = PixbinImageField(
                required=False,
                verify_exists=True,
                widget=PixbinImageUploadWidget(),
            )
    """

    widget = PixbinImageWidget

    def __init__(self, *args, verify_exists=False, **kwargs):
        """
        Initialize field.

        Args:
            verify_exists: Whether to verify image exists in Pixbin (default: False)
            **kwargs: Standard form field arguments
        """
        self.verify_exists = verify_exists
        super().__init__(*args, **kwargs)

    def clean(self, value):
        """Validate the image ID."""
        value = super().clean(value)

        if value and self.verify_exists:
            from .client import get_pixbin_client

            client = get_pixbin_client()
            try:
                client.get_status(str(value))
            except PixbinError as e:
                if "404" in str(e):
                    raise ValidationError(
                        f"Image with ID {value} does not exist in Pixbin.",
                        code="image_not_found",
                    ) from e
                raise ValidationError(
                    f"Unable to verify image existence: {e}",
                    code="verification_error",
                ) from e
            except requests.RequestException as e:
                raise ValidationError(
                    f"Unable to verify image existence: {e}",
                    code="verification_error",
                ) from e

        return value


class PixbinImageUploadWidget(forms.TextInput):
    """
    Widget that handles file upload directly to Pixbin via presigned URLs.

    Uses JavaScript to:
    1. Request a presigned URL from the Django backend
    2. Upload the file directly to Pixbin using the presigned URL
    3. Populate a hidden field with the resulting image UUID

    The API token is never exposed to the frontend.

    The widget posts the image UUID in a hidden text input, so it extends
    TextInput (plain POST data, no multipart form) and pairs with
    PixbinImageField or a CharField, not with forms.FileField.

    Example:
        class ProductForm(forms.Form):
            image = PixbinImageField(
                widget=PixbinImageUploadWidget(),
                required=False
            )
    """

    template_name = "django_pixbin/widgets/pixbin_upload.html"

    class Media:
        js = ("django_pixbin/js/upload.js",)
        css: ClassVar[dict] = {"all": ("django_pixbin/css/upload.css",)}

    def __init__(self, attrs=None, presigned_url_name="django_pixbin:presigned_url"):
        """
        Initialize upload widget.

        Args:
            attrs: HTML attributes
            presigned_url_name: URL name for the presigned URL endpoint
        """
        self.presigned_url_name = presigned_url_name
        super().__init__(attrs)

    def use_required_attribute(self, initial):
        # The visible file input is cleared after upload, so a browser-side
        # required check would block submitting the hidden UUID.
        return False

    def get_context(self, name, value, attrs):
        """Add presigned URL endpoint to context."""
        context = super().get_context(name, value, attrs)

        try:
            context["widget"]["presigned_url_endpoint"] = reverse(
                self.presigned_url_name
            )
            context["widget"]["complete_upload_endpoint"] = reverse(
                "django_pixbin:complete_upload"
            )
            context["widget"]["error"] = None
        except NoReverseMatch as e:
            context["widget"]["presigned_url_endpoint"] = None
            context["widget"]["complete_upload_endpoint"] = None
            context["widget"]["error"] = str(e)

        return context
