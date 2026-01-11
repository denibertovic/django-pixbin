"""
Django model fields for Pixbin images.

Provides custom model fields for storing Pixbin image IDs with helper methods.
"""

from django.db import models
from django.core.exceptions import ValidationError
import uuid


class PixbinImageField(models.UUIDField):
    """
    Model field for storing Pixbin image IDs.

    Stores the image UUID and provides helper methods for generating transformation URLs.

    Example:
        class Product(models.Model):
            name = models.CharField(max_length=200)
            image = PixbinImageField(blank=True, null=True)

        # Upload image
        product = Product.objects.create(name="Widget")
        from django_pixbin import get_pixbin_client
        client = get_pixbin_client()
        product.image = client.upload_file('widget.jpg')
        product.save()

        # In template
        {% load pixbin %}
        <img src="{% pixbin_transform product.image 'resize:300x300:fit' %}">

        # Or in Python
        thumbnail_url = product.get_image_transform_url('resize:300x300:fit')
    """

    description = "Pixbin image UUID"

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("editable", True)
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        # Use our custom field path for migrations
        path = "django_pixbin.fields.PixbinImageField"
        return name, path, args, kwargs

    def validate(self, value, model_instance):
        """Validate that the value is a valid UUID."""
        super().validate(value, model_instance)

        if value is not None:
            try:
                uuid.UUID(str(value))
            except (ValueError, AttributeError):
                raise ValidationError(
                    f"{value} is not a valid Pixbin image ID (must be UUID)",
                    code="invalid",
                    params={"value": value},
                )

    def contribute_to_class(self, cls, name, **kwargs):
        """Add helper methods to the model class."""
        super().contribute_to_class(cls, name, **kwargs)

        # Add helper method to get transformation URL
        def get_transform_url(instance, params, include_host=True):
            """
            Generate transformation URL for this image.

            Args:
                params: Transformation parameters string
                include_host: Include full URL (default) or just path

            Returns:
                Transformation URL

            Example:
                >>> product.get_image_transform_url('resize:300x300:fit')
                'https://pixbin.net/api/v1/image/abc123/resize:300x300:fit/uuid'
            """
            from .client import get_pixbin_client

            image_id = getattr(instance, name)
            if not image_id:
                return None

            client = get_pixbin_client()
            return client.transform_url(str(image_id), params, include_host)

        # Add method with field name
        method_name = f"get_{name}_transform_url"
        setattr(cls, method_name, get_transform_url)

        # Also add generic helper
        def get_image_url(instance, params=None, include_host=True):
            """
            Get image URL (original or transformed).

            Args:
                params: Optional transformation parameters
                include_host: Include full URL (default) or just path

            Returns:
                Image URL

            Example:
                >>> product.get_image_url()  # Original
                'https://pixbin.net/api/v1/image/uuid'
                >>> product.get_image_url('resize:300x300:fit')  # Transformed
                'https://pixbin.net/api/v1/image/sig/resize:300x300:fit/uuid'
            """
            from .client import get_pixbin_client

            image_id = getattr(instance, name)
            if not image_id:
                return None

            client = get_pixbin_client()

            if params:
                return client.transform_url(str(image_id), params, include_host)
            else:
                # Return direct image URL
                base_url = client.base_url if include_host else ""
                return f"{base_url}/api/v1/image/{image_id}"

        image_url_method = f"get_{name}_url"
        setattr(cls, image_url_method, get_image_url)
