"""
Django form fields and widgets for Pixbin images.

Provides form integration for uploading and managing Pixbin images.
"""

from django import forms
from django.core.exceptions import ValidationError
from django.utils.safestring import mark_safe
import uuid


class PixbinImageWidget(forms.TextInput):
    """
    Widget for Pixbin image field with preview.

    Shows current image thumbnail and provides upload interface.

    Example:
        class ProductForm(forms.ModelForm):
            class Meta:
                model = Product
                fields = ['name', 'image']
                widgets = {
                    'image': PixbinImageWidget()
                }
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

    def render(self, name, value, attrs=None, renderer=None):
        """Render the widget with preview."""
        from .client import get_pixbin_client

        html = super().render(name, value, attrs, renderer)

        # Add preview if value exists
        if value:
            try:
                client = get_pixbin_client()
                preview_url = client.transform_url(
                    str(value), f"resize:{self.thumbnail_size}:fit"
                )

                preview_html = f'''
                <div class="pixbin-preview" style="margin-top: 10px;">
                    <img src="{preview_url}"
                         alt="Current image"
                         style="max-width: 300px; border: 1px solid #ddd; border-radius: 4px;">
                    <p style="margin-top: 5px; color: #666; font-size: 12px;">
                        Image ID: {value}
                    </p>
                </div>
                '''
                html += preview_html
            except Exception:
                # If preview fails, just show the input
                pass

        return mark_safe(html)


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
                help_text="Upload an image to Pixbin and enter its ID"
            )
    """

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
            # TODO: Add API call to verify image exists
            # This would require an API endpoint to check image status
            pass

        return value


class PixbinImageUploadWidget(forms.FileInput):
    """
    Widget that handles file upload directly to Pixbin via API.

    Uses JavaScript to upload file to Pixbin and populate hidden UUID field.
    Requires PIXBIN_API_TOKEN in settings.

    Example:
        class ProductForm(forms.Form):
            image = forms.FileField(
                widget=PixbinImageUploadWidget(),
                required=False
            )
    """

    template_name = "django_pixbin/widgets/pixbin_upload.html"

    class Media:
        js = ("django_pixbin/js/upload.js",)
        css = {"all": ("django_pixbin/css/upload.css",)}

    def __init__(self, attrs=None, api_token_setting="PIXBIN_API_TOKEN"):
        """
        Initialize upload widget.

        Args:
            attrs: HTML attributes
            api_token_setting: Name of setting containing API token
        """
        self.api_token_setting = api_token_setting
        super().__init__(attrs)

    def get_context(self, name, value, attrs):
        """Add Pixbin API configuration to context."""
        from django.conf import settings
        from .client import get_pixbin_client

        context = super().get_context(name, value, attrs)

        try:
            client = get_pixbin_client()
            context["widget"]["pixbin_api_url"] = f"{client.base_url}/api/v1"
            context["widget"]["pixbin_api_token"] = settings.PIXBIN_API_TOKEN
        except Exception:
            # If client setup fails, widget will show error
            context["widget"]["pixbin_api_url"] = None
            context["widget"]["pixbin_api_token"] = None

        return context


class PixbinMultipleImageField(forms.Field):
    """
    Form field for multiple Pixbin image IDs.

    Accepts comma-separated UUIDs or list of UUIDs.

    Example:
        class GalleryForm(forms.Form):
            images = PixbinMultipleImageField(
                required=False,
                help_text="Enter image IDs separated by commas"
            )
    """

    def __init__(self, *args, max_images=None, **kwargs):
        """
        Initialize field.

        Args:
            max_images: Maximum number of images allowed (default: None/unlimited)
            **kwargs: Standard form field arguments
        """
        self.max_images = max_images
        super().__init__(*args, **kwargs)

    def to_python(self, value):
        """Convert value to list of UUIDs."""
        if not value:
            return []

        # Handle string input (comma-separated)
        if isinstance(value, str):
            value = [v.strip() for v in value.split(",") if v.strip()]

        # Validate each UUID
        uuids = []
        for v in value:
            try:
                uuids.append(uuid.UUID(str(v)))
            except (ValueError, AttributeError):
                raise ValidationError(f"{v} is not a valid image ID (must be UUID)")

        return uuids

    def validate(self, value):
        """Validate the list of image IDs."""
        super().validate(value)

        if self.max_images and len(value) > self.max_images:
            raise ValidationError(
                f"Too many images. Maximum allowed: {self.max_images}",
                code="max_images",
            )
