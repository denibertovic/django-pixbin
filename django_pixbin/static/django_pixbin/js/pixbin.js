/**
 * Pixbin JavaScript - Auto-retry with shimmer animation
 *
 * Automatically handles image loading states for Pixbin transformation URLs:
 * - Shows blurred placeholder with shimmer animation while processing
 * - Polls for completion and transitions to sharp image
 * - Supports both auto-detection (URL pattern) and explicit marking (data-pixbin)
 *
 * Usage:
 *   {% pixbin_js %}  <!-- in template -->
 *   <img src="{% pixbin_transform image.id 'resize:300x300' %}">
 */
(function () {
  "use strict";

  const CONFIG = {
    pollInterval: 2000,
    maxRetries: 30,
    transitionDuration: 500,
    debug: false,
    // Match Pixbin transformation URLs: /api/v1/image/{signature}/{params}/{uuid}
    urlPattern: /\/api\/v1\/image\/[a-f0-9]+\/[^\/]+\/[a-f0-9-]+/i,
  };

  // Merge user config if provided
  if (window.PIXBIN_CONFIG) {
    Object.assign(CONFIG, window.PIXBIN_CONFIG);
  }

  function log(...args) {
    if (CONFIG.debug) {
      console.log("[Pixbin]", ...args);
    }
  }

  /**
   * Wrap image in container and add shimmer overlay
   */
  function addShimmer(img) {
    // Don't add if already has shimmer
    if (img.parentElement?.classList.contains("pixbin-wrapper")) {
      return img.parentElement;
    }

    const wrapper = document.createElement("div");
    wrapper.className = "pixbin-wrapper";
    wrapper.style.cssText =
      "position:relative;display:inline-block;overflow:hidden";
    img.parentNode.insertBefore(wrapper, img);
    wrapper.appendChild(img);

    const shimmer = document.createElement("div");
    shimmer.className = "pixbin-shimmer";
    shimmer.style.cssText = `
            position:absolute;top:0;left:0;right:0;bottom:0;
            background:linear-gradient(180deg,transparent,rgba(255,255,255,0.4),transparent);
            animation:pixbin-shimmer 1.5s infinite;pointer-events:none;
        `;
    wrapper.appendChild(shimmer);

    log("Added shimmer to", img.src);
    return wrapper;
  }

  /**
   * Remove shimmer overlay
   */
  function removeShimmer(img) {
    const wrapper = img.parentElement;
    if (wrapper?.classList.contains("pixbin-wrapper")) {
      const shimmer = wrapper.querySelector(".pixbin-shimmer");
      if (shimmer) {
        shimmer.remove();
        log("Removed shimmer");
      }
    }
  }

  /**
   * Poll for image completion using image preloading (avoids CORS issues)
   */
  function pollImage(img, retries = 0) {
    const baseUrl = img.dataset.pixbinUrl;

    if (retries >= CONFIG.maxRetries) {
      log("Max retries reached for", baseUrl);
      removeShimmer(img);
      img.dataset.pixbinState = "timeout";
      img.dispatchEvent(
        new CustomEvent("pixbin:timeout", { detail: { url: baseUrl } }),
      );
      return;
    }

    log(`Polling (${retries + 1}/${CONFIG.maxRetries}):`, baseUrl);

    // Use Image() to test-load the image (avoids CORS issues)
    const testImg = new Image();
    const testUrl =
      baseUrl + (baseUrl.includes("?") ? "&" : "?") + "_poll=" + Date.now();

    testImg.onload = function () {
      // Check dimensions - placeholder is tiny (<=32px), real image is larger
      if (testImg.naturalWidth > 32 || testImg.naturalHeight > 32) {
        // Full image is ready!
        log(
          "Image ready (dimensions:",
          testImg.naturalWidth,
          "x",
          testImg.naturalHeight + ")",
        );
        transitionToSharp(img, baseUrl);
      } else {
        // Still returning placeholder - keep polling
        log(
          "Still placeholder (dimensions:",
          testImg.naturalWidth,
          "x",
          testImg.naturalHeight + ")",
        );
        setTimeout(() => pollImage(img, retries + 1), CONFIG.pollInterval);
      }
    };

    testImg.onerror = function () {
      log("Poll image load error, retrying...");
      setTimeout(() => pollImage(img, retries + 1), CONFIG.pollInterval);
    };

    testImg.src = testUrl;
  }

  /**
   * Transition from blur to sharp
   */
  function transitionToSharp(img, baseUrl) {
    log("Transitioning to sharp");
    img.dataset.pixbinState = "transitioning";

    // Apply transition styles
    img.style.transition = `filter ${CONFIG.transitionDuration}ms ease-out, transform ${CONFIG.transitionDuration}ms ease-out`;
    img.style.filter = "blur(0)";
    img.style.transform = "scale(1)";

    // Update src to load the full image (with cache buster)
    img.src =
      baseUrl + (baseUrl.includes("?") ? "&" : "?") + "_t=" + Date.now();

    // Remove shimmer after transition
    setTimeout(() => {
      removeShimmer(img);
      img.dataset.pixbinState = "ready";
      img.dispatchEvent(
        new CustomEvent("pixbin:ready", { detail: { url: baseUrl } }),
      );
      log("Transition complete");
    }, CONFIG.transitionDuration);
  }

  /**
   * Initialize a single image for Pixbin handling
   */
  function initImage(img) {
    // Skip if already initialized
    if (img.dataset.pixbinInit) return;
    img.dataset.pixbinInit = "true";

    // Check if this is a Pixbin image
    const isPixbin =
      img.dataset.pixbin === "true" || CONFIG.urlPattern.test(img.src);
    if (!isPixbin) return;

    // Store the base URL (without cache busters)
    const baseUrl = img.src.split("?")[0];
    img.dataset.pixbinUrl = baseUrl;
    img.dataset.pixbinState = "loading";

    log("Initializing:", baseUrl);

    // Handler for when image loads
    function handleLoad() {
      // Skip if we're in the middle of transitioning or already ready
      const state = img.dataset.pixbinState;
      if (
        state === "transitioning" ||
        state === "ready" ||
        state === "polling"
      ) {
        log("Skipping handleLoad, state:", state);
        return;
      }

      // Placeholder is tiny (20x20), real image is larger
      if (img.naturalWidth <= 32 && img.naturalHeight <= 32) {
        log("Detected placeholder:", img.naturalWidth, "x", img.naturalHeight);
        img.dataset.pixbinState = "polling";

        // Apply blur effect
        img.style.filter = "blur(10px)";
        img.style.transform = "scale(1.1)";

        // Add shimmer
        addShimmer(img);

        // Start polling
        pollImage(img);

        img.dispatchEvent(
          new CustomEvent("pixbin:processing", { detail: { url: baseUrl } }),
        );
      } else {
        log("Full image loaded:", img.naturalWidth, "x", img.naturalHeight);
        img.dataset.pixbinState = "ready";
        img.dispatchEvent(
          new CustomEvent("pixbin:ready", { detail: { url: baseUrl } }),
        );
      }
    }

    // Attach load handler
    img.addEventListener("load", handleLoad);

    // Handle already-loaded images
    if (img.complete && img.naturalWidth > 0) {
      handleLoad();
    }
  }

  /**
   * Initialize all Pixbin images and set up observer
   */
  function init() {
    log("Initializing Pixbin.js");

    // Inject CSS for shimmer animation
    if (!document.getElementById("pixbin-styles")) {
      const style = document.createElement("style");
      style.id = "pixbin-styles";
      style.textContent = `
                @keyframes pixbin-shimmer {
                    0% { transform: translateY(-100%); }
                    100% { transform: translateY(100%); }
                }
                .pixbin-wrapper img {
                    display: block;
                }
            `;
      document.head.appendChild(style);
    }

    // Initialize existing images
    const selector = 'img[data-pixbin="true"], img[src*="/api/v1/image/"]';
    document.querySelectorAll(selector).forEach(initImage);

    // Watch for dynamically added images
    const observer = new MutationObserver((mutations) => {
      mutations.forEach((mutation) => {
        if (
          mutation.type === "attributes" &&
          mutation.target.tagName === "IMG"
        ) {
          // src changed on an existing img — re-initialize if it's a pixbin URL
          const img = mutation.target;
          if (
            img.src &&
            CONFIG.urlPattern.test(img.src) &&
            !img.dataset.pixbinInit
          ) {
            initImage(img);
          }
          return;
        }
        mutation.addedNodes.forEach((node) => {
          if (node.nodeType === Node.ELEMENT_NODE) {
            if (node.tagName === "IMG") {
              initImage(node);
            } else if (node.querySelectorAll) {
              node.querySelectorAll(selector).forEach(initImage);
            }
          }
        });
      });
    });

    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["src"],
    });

    log("Initialization complete");
  }

  // Initialize when DOM is ready
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  // Expose API for manual control
  window.Pixbin = {
    init: init,
    initImage: initImage,
    config: CONFIG,
  };
})();
