/**
 * Pixbin Upload Widget
 *
 * Handles file uploads to Pixbin via presigned URLs.
 * The API token is never exposed to the frontend.
 *
 * 3-Phase Upload Flow:
 * 1. Request presigned URL from Django backend (which calls Pixbin API)
 * 2. Upload file directly to S3 using presigned URL and form fields
 * 3. Notify Django backend to complete the upload (which calls Pixbin API)
 */

(function () {
  "use strict";

  /**
   * Initialize a Pixbin upload widget
   * @param {HTMLElement} container - The widget container element
   */
  function initPixbinUpload(container) {
    const dropzone = container.querySelector(".pixbin-dropzone");
    const fileInput = container.querySelector(".pixbin-file-input");
    const hiddenInput = container.querySelector(".pixbin-hidden-input");
    const progressContainer = container.querySelector(".pixbin-progress");
    const progressFill = container.querySelector(".pixbin-progress-fill");
    const progressText = container.querySelector(".pixbin-progress-text");
    const previewContainer = container.querySelector(".pixbin-preview");
    const previewImage = container.querySelector(".pixbin-preview-image");
    const previewId = container.querySelector(".pixbin-preview-id");
    const removeBtn = container.querySelector(".pixbin-remove-btn");
    const errorContainer = container.querySelector(".pixbin-error");

    const presignedUrlEndpoint = container.dataset.presignedUrlEndpoint;
    const completeUploadEndpoint = container.dataset.completeUploadEndpoint;
    const csrfToken = getCsrfToken();

    if (!presignedUrlEndpoint) {
      showError("Upload widget not configured properly");
      return;
    }

    // Drag and drop handlers
    dropzone.addEventListener("dragenter", handleDragEnter);
    dropzone.addEventListener("dragover", handleDragOver);
    dropzone.addEventListener("dragleave", handleDragLeave);
    dropzone.addEventListener("drop", handleDrop);

    // Click to select file
    dropzone.addEventListener("click", function () {
      fileInput.click();
    });

    // File input change
    fileInput.addEventListener("change", function () {
      if (fileInput.files.length > 0) {
        uploadFile(fileInput.files[0]);
      }
    });

    // Remove button
    if (removeBtn) {
      removeBtn.addEventListener("click", function (e) {
        e.preventDefault();
        e.stopPropagation();
        clearUpload();
      });
    }

    function handleDragEnter(e) {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.add("dragover");
    }

    function handleDragOver(e) {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.add("dragover");
    }

    function handleDragLeave(e) {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.remove("dragover");
    }

    function handleDrop(e) {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.remove("dragover");

      const files = e.dataTransfer.files;
      if (files.length > 0) {
        uploadFile(files[0]);
      }
    }

    function showError(message) {
      errorContainer.textContent = message;
      errorContainer.classList.add("active");
    }

    function hideError() {
      errorContainer.classList.remove("active");
    }

    function showProgress() {
      progressContainer.classList.add("active");
      progressFill.style.width = "0%";
      progressText.textContent = "Preparing upload...";
    }

    function updateProgress(percent, text) {
      progressFill.style.width = percent + "%";
      if (text) {
        progressText.textContent = text;
      }
    }

    function hideProgress() {
      progressContainer.classList.remove("active");
    }

    function showPreview(imageId, previewUrl) {
      previewId.textContent = imageId;
      previewContainer.classList.add("active");
      dropzone.classList.add("has-image");
      previewImage.src = previewUrl;
    }

    function hidePreview() {
      previewContainer.classList.remove("active");
      dropzone.classList.remove("has-image");
    }

    function clearUpload() {
      hiddenInput.value = "";
      fileInput.value = "";
      hidePreview();
      hideError();
      hideProgress();
    }

    async function uploadFile(file) {
      hideError();
      showProgress();
      dropzone.classList.add("uploading");

      try {
        // Phase 1: Get presigned URL from Django backend
        updateProgress(10, "Getting upload URL...");

        const presignedResponse = await fetch(presignedUrlEndpoint, {
          method: "POST",
          headers: {
            "X-CSRFToken": csrfToken,
            "Content-Type": "application/json",
          },
          credentials: "same-origin",
          body: JSON.stringify({
            filename: file.name,
            content_type: file.type || "application/octet-stream",
            file_size: file.size,
          }),
        });

        if (!presignedResponse.ok) {
          const error = await presignedResponse.json();
          throw new Error(error.error || "Failed to get upload URL");
        }

        const presignedData = await presignedResponse.json();
        const uploadUrl = presignedData.upload_url;
        const uploadFields = presignedData.upload_fields;
        const imageId = presignedData.image_id;

        // Phase 2: Upload file to S3 presigned URL
        updateProgress(20, "Uploading image...");

        await uploadToS3(uploadUrl, uploadFields, file, function (percent) {
          // Map 0-100 to 20-80
          const adjustedPercent = 20 + percent * 0.6;
          updateProgress(
            adjustedPercent,
            "Uploading image... " + Math.round(percent) + "%",
          );
        });

        // Phase 3: Complete the upload
        updateProgress(85, "Finalizing...");

        var previewUrl = null;
        if (completeUploadEndpoint) {
          const completeResponse = await fetch(completeUploadEndpoint, {
            method: "POST",
            headers: {
              "X-CSRFToken": csrfToken,
              "Content-Type": "application/json",
            },
            credentials: "same-origin",
            body: JSON.stringify({ image_id: imageId }),
          });

          if (!completeResponse.ok) {
            const error = await completeResponse.json();
            throw new Error(error.error || "Failed to complete upload");
          }

          const completeData = await completeResponse.json();
          previewUrl = completeData.preview_url;
        }

        // Success - update hidden input and show preview
        updateProgress(100, "Upload complete!");

        hiddenInput.value = imageId;

        if (previewUrl) {
          showPreview(imageId, previewUrl);
        }

        // Dispatch custom event
        container.dispatchEvent(
          new CustomEvent("pixbin:uploaded", {
            bubbles: true,
            detail: { imageId: imageId },
          }),
        );
      } catch (error) {
        showError(error.message || "Upload failed");
        console.error("Pixbin upload error:", error);
      } finally {
        hideProgress();
        dropzone.classList.remove("uploading");
      }
    }

    /**
     * Upload file to S3 using presigned POST
     */
    function uploadToS3(url, fields, file, onProgress) {
      return new Promise(function (resolve, reject) {
        const formData = new FormData();

        // Add all the presigned form fields first
        for (const [key, value] of Object.entries(fields)) {
          formData.append(key, value);
        }

        // Add the file last (required by S3)
        formData.append("file", file);

        const xhr = new XMLHttpRequest();

        xhr.upload.addEventListener("progress", function (e) {
          if (e.lengthComputable && onProgress) {
            const percent = (e.loaded / e.total) * 100;
            onProgress(percent);
          }
        });

        xhr.addEventListener("load", function () {
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(xhr.response);
          } else {
            reject(new Error("Upload failed with status " + xhr.status));
          }
        });

        xhr.addEventListener("error", function () {
          reject(new Error("Network error during upload"));
        });

        xhr.open("POST", url);
        xhr.send(formData);
      });
    }
  }

  function getCsrfToken() {
    // Try to get CSRF token from cookie
    const name = "csrftoken";
    const cookies = document.cookie.split(";");
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i].trim();
      if (cookie.startsWith(name + "=")) {
        return cookie.substring(name.length + 1);
      }
    }

    // Try to get from meta tag
    const metaTag = document.querySelector('meta[name="csrf-token"]');
    if (metaTag) {
      return metaTag.getAttribute("content");
    }

    // Try to get from form input
    const csrfInput = document.querySelector(
      'input[name="csrfmiddlewaretoken"]',
    );
    if (csrfInput) {
      return csrfInput.value;
    }

    return "";
  }

  // Initialize all upload widgets on page load
  function initAll() {
    const widgets = document.querySelectorAll(".pixbin-upload-widget");
    widgets.forEach(initPixbinUpload);
  }

  // Run on DOM ready
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initAll);
  } else {
    initAll();
  }

  // Expose for manual initialization
  window.PixbinUpload = {
    init: initPixbinUpload,
    initAll: initAll,
  };
})();
