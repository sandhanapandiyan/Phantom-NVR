/**
 * Camera Form Handling - Pure Django MVT
 * Simple JavaScript for form interactions without APIs
 */

// Wait for DOM to load
document.addEventListener('DOMContentLoaded', function () {
    console.log('Camera Form JS loaded');

    // Initialize any camera-related UI interactions
    initCameraUI();
});

function initCameraUI() {
    // Add any client-side validation or UI enhancements here
    const cameraForms = document.querySelectorAll('form');

    cameraForms.forEach(form => {
        form.addEventListener('submit', function (e) {
            // Optional: Add loading state
            const submitBtn = form.querySelector('button[type="submit"]');
            if (submitBtn) {
                submitBtn.disabled = true;
                submitBtn.innerHTML = '<span>Processing...</span>';
            }
        });
    });
}

// Utility function to show messages
function showMessage(message, type = 'info') {
    // Django messages are already handled server-side
    console.log(`[${type.toUpperCase()}] ${message}`);
}
