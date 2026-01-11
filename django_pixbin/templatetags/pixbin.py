"""
Django template tags for Pixbin transformations.

Usage:
    {% load pixbin %}

    <!-- Generate transformation URL -->
    <img src="{% pixbin_transform image_id 'resize:300x300:fit' %}" alt="Thumbnail">

    <!-- Generate thumbnail -->
    <img src="{% pixbin_thumbnail image_id 300 300 %}" alt="Thumbnail">

    <!-- Generate srcset for responsive images -->
    <img
        src="{% pixbin_transform image_id 'resize:800x600:fit' %}"
        srcset="{% pixbin_srcset image_id '400x300:fit,800x600:fit,1200x900:fit' %}"
        sizes="(max-width: 600px) 400px, (max-width: 900px) 800px, 1200px"
        alt="Responsive"
    >
"""

from django import template
from django.utils.safestring import mark_safe
from ..client import get_pixbin_client

register = template.Library()


@register.simple_tag
def pixbin_transform(image_id, params):
    """
    Generate Pixbin transformation URL.

    Args:
        image_id: Pixbin image UUID (string or UUID object)
        params: Transformation parameters string

    Returns:
        Transformation URL

    Example:
        {% pixbin_transform product.image 'resize:300x300:fit,quality:85' %}
    """
    if not image_id:
        return ""

    client = get_pixbin_client()
    return client.transform_url(str(image_id), params)


@register.simple_tag
def pixbin_thumbnail(image_id, width, height, quality=85):
    """
    Generate thumbnail URL with common defaults.

    Args:
        image_id: Pixbin image UUID
        width: Thumbnail width in pixels
        height: Thumbnail height in pixels
        quality: JPEG quality (1-100, default: 85)

    Returns:
        Thumbnail URL

    Example:
        {% pixbin_thumbnail product.image 300 300 %}
        {% pixbin_thumbnail product.image 300 300 90 %}
    """
    if not image_id:
        return ""

    from pixbin import thumbnail

    params = thumbnail(width, height, quality)

    client = get_pixbin_client()
    return client.transform_url(str(image_id), params)


@register.simple_tag
def pixbin_srcset(image_id, sizes):
    """
    Generate srcset attribute for responsive images.

    Args:
        image_id: Pixbin image UUID
        sizes: Comma-separated list of transformations with widths

    Returns:
        srcset attribute value

    Example:
        {% pixbin_srcset image_id '300x300:fit@400w,600x600:fit@800w,1200x1200:fit@1600w' %}

        Outputs:
        https://pixbin.net/api/v1/image/sig/resize:300x300:fit/id 400w,
        https://pixbin.net/api/v1/image/sig/resize:600x600:fit/id 800w,
        https://pixbin.net/api/v1/image/sig/resize:1200x1200:fit/id 1600w
    """
    if not image_id:
        return ""

    client = get_pixbin_client()
    srcset_items = []

    for size_spec in sizes.split(","):
        size_spec = size_spec.strip()

        # Parse format: "300x300:fit@400w" or just "300x300:fit"
        if "@" in size_spec:
            params, width_descriptor = size_spec.split("@")
        else:
            # Extract width from params (e.g., "resize:300x300:fit" -> "300w")
            params = size_spec
            if "resize:" in params:
                resize_part = params.split("resize:")[1].split(",")[0]
                width = resize_part.split("x")[0]
                width_descriptor = f"{width}w"
            else:
                width_descriptor = ""

        url = client.transform_url(str(image_id), f"resize:{params}")

        if width_descriptor:
            srcset_items.append(f"{url} {width_descriptor}")
        else:
            srcset_items.append(url)

    return mark_safe(", ".join(srcset_items))


@register.simple_tag
def pixbin_image(image_id, params, alt="", css_class="", **kwargs):
    """
    Generate complete <img> tag with transformation.

    Args:
        image_id: Pixbin image UUID
        params: Transformation parameters
        alt: Alt text (default: '')
        css_class: CSS class(es) (default: '')
        **kwargs: Additional HTML attributes (e.g., loading='lazy')

    Returns:
        Complete <img> tag

    Example:
        {% pixbin_image product.image 'resize:800x600:fit' alt=product.name css_class='img-fluid' loading='lazy' %}
    """
    if not image_id:
        return ""

    client = get_pixbin_client()
    url = client.transform_url(str(image_id), params)

    attrs = []
    attrs.append(f'src="{url}"')

    if alt:
        attrs.append(f'alt="{alt}"')
    else:
        attrs.append('alt=""')

    if css_class:
        attrs.append(f'class="{css_class}"')

    for key, value in kwargs.items():
        # Convert snake_case to kebab-case
        attr_name = key.replace("_", "-")
        attrs.append(f'{attr_name}="{value}"')

    return mark_safe(f"<img {' '.join(attrs)}>")


@register.filter
def pixbin_url(image_id, params=""):
    """
    Template filter for generating Pixbin URLs.

    Args:
        image_id: Pixbin image UUID
        params: Optional transformation parameters

    Returns:
        Image URL

    Example:
        <img src="{{ product.image|pixbin_url:'resize:300x300:fit' }}" alt="Product">
        <img src="{{ product.image|pixbin_url }}" alt="Original">
    """
    if not image_id:
        return ""

    client = get_pixbin_client()

    if params:
        return client.transform_url(str(image_id), params)
    else:
        # Return direct image URL (no transformation)
        return f"{client.base_url}/api/v1/image/{image_id}"


@register.simple_tag
def pixbin_js(debug=False, poll_interval=2000, max_retries=30):
    """
    Output Pixbin JavaScript for auto-retry with shimmer animation.

    This script automatically handles loading states for Pixbin transformation URLs:
    - Shows blurred placeholder with shimmer animation while processing
    - Polls for completion and transitions to sharp image
    - Works with both auto-detected URLs and explicit data-pixbin="true" images

    Args:
        debug: Enable console logging (default: False)
        poll_interval: Milliseconds between polling attempts (default: 2000)
        max_retries: Maximum poll attempts before giving up (default: 30)

    Returns:
        Script tags for Pixbin.js

    Usage:
        {% load pixbin %}

        <!-- In base template head or end of body -->
        {% pixbin_js %}

        <!-- With options -->
        {% pixbin_js debug=True poll_interval=1000 %}

        <!-- Images are auto-detected by URL pattern, or explicit: -->
        <img src="{% pixbin_transform product.image 'resize:300x300' %}" data-pixbin="true">

    Events:
        pixbin:processing - Fired when placeholder detected, polling starts
        pixbin:ready - Fired when full image loads
        pixbin:timeout - Fired when max retries exceeded
    """
    import json
    from django.templatetags.static import static

    config = {
        "debug": debug,
        "pollInterval": poll_interval,
        "maxRetries": max_retries,
    }

    js_url = static("django_pixbin/js/pixbin.js")

    return mark_safe(
        f"<script>window.PIXBIN_CONFIG={json.dumps(config)}</script>\n"
        f'<script src="{js_url}" defer></script>'
    )
