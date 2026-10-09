"""
Django views for Pixbin integration.

Provides endpoints for presigned URL generation and image verification.
"""

import json

import requests
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST
from pixbin import PixbinError

from .client import get_pixbin_client


@login_required
@require_POST
@csrf_protect
def get_presigned_url(request):
    """
    Get a presigned URL for uploading an image to Pixbin.

    This endpoint keeps the API token server-side and returns a presigned
    URL that the frontend can use to upload directly to S3.

    Request body (JSON):
        - filename: Original filename
        - content_type: MIME type (e.g., "image/jpeg")
        - file_size: Size in bytes

    Returns:
        JSON response with:
        - upload_url: S3 presigned URL for POST upload
        - upload_fields: Form fields required for S3 POST
        - image_id: The UUID assigned to the image

    Example:
        POST /pixbin/presigned-url/
        {"filename": "photo.jpg", "content_type": "image/jpeg", "file_size": 12345}

        Response:
        {
            "upload_url": "https://s3.amazonaws.com/...",
            "upload_fields": {"key": "...", "policy": "...", ...},
            "image_id": "550e8400-e29b-41d4-a716-446655440000"
        }
    """
    try:
        # Parse request body
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON"}, status=400)

        filename = data.get("filename", "image.jpg")
        content_type = data.get("content_type", "image/jpeg")
        file_size = data.get("file_size", 0)

        if not file_size:
            return JsonResponse({"error": "file_size is required"}, status=400)

        # Call Pixbin API to start upload and get presigned URL
        client = get_pixbin_client()
        response = client._post(
            "/api/v1/upload/start",
            json={
                "filename": filename,
                "content_type": content_type,
                "file_size": file_size,
                "caption": filename,
                "private": False,
                "retention_hours": -1,  # Permanent
            },
        )

        start_data = response.json()["data"]

        return JsonResponse(
            {
                "upload_url": start_data["upload_url"],
                "upload_fields": start_data["upload_fields"],
                "image_id": start_data["image_id"],
            }
        )

    except (PixbinError, requests.RequestException) as e:
        return JsonResponse({"error": str(e)}, status=500)


@login_required
@require_POST
@csrf_protect
def complete_upload(request):
    """
    Mark an upload as complete after the file has been uploaded to S3.

    Request body (JSON):
        - image_id: The UUID returned from get_presigned_url

    Returns:
        JSON response with:
        - success: Boolean
        - image_id: The image UUID
    """
    try:
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON"}, status=400)

        image_id = data.get("image_id")
        if not image_id:
            return JsonResponse({"error": "image_id is required"}, status=400)

        # Call Pixbin API to complete the upload
        client = get_pixbin_client()
        client._post(
            "/api/v1/upload/complete",
            json={"image_id": image_id},
        )

        # Generate a signed preview URL
        preview_url = client.transform_url(str(image_id), "resize:300x300:fit")

        return JsonResponse(
            {
                "success": True,
                "image_id": image_id,
                "preview_url": preview_url,
            }
        )

    except (PixbinError, requests.RequestException) as e:
        return JsonResponse({"error": str(e)}, status=500)


@login_required
@require_GET
def check_image_exists(request, image_id):
    """
    Check if an image exists in Pixbin.

    Used by PixbinImageWidget for the live preview.

    Args:
        image_id: UUID of the image to check

    Query params:
        - thumbnail_size: Size for preview thumbnail (e.g. "200x200")

    Returns:
        JSON response with:
        - exists: Boolean indicating if image exists
        - image_id: The image ID that was checked
        - status: Processing status if image exists
        - preview_url: Signed thumbnail URL (if image exists and thumbnail_size provided)
    """
    try:
        client = get_pixbin_client()
        status = client.get_status(str(image_id))

        data = {
            "exists": True,
            "image_id": str(image_id),
            "status": status,
        }

        thumbnail_size = request.GET.get("thumbnail_size")
        if thumbnail_size:
            data["preview_url"] = client.transform_url(
                str(image_id), f"resize:{thumbnail_size}:fit"
            )

        return JsonResponse(data)

    except PixbinError:
        return JsonResponse(
            {
                "exists": False,
                "image_id": str(image_id),
            }
        )
