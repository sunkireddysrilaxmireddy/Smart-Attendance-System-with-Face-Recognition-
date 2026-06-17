// Smart Attendance System - Client-side Controller

class WebcamController {
    constructor(videoElementId, canvasElementId = null) {
        this.video = document.getElementById(videoElementId);
        this.canvas = canvasElementId ? document.getElementById(canvasElementId) : null;
        this.stream = null;
    }

    async start() {
        if (!this.video) return false;
        try {
            this.stream = await navigator.mediaDevices.getUserMedia({
                video: { width: 640, height: 480, facingMode: "user" }
            });
            this.video.srcObject = this.stream;
            await this.video.play();
            return true;
        } catch (err) {
            console.error("Error accessing webcam:", err);
            return false;
        }
    }

    stop() {
        if (this.stream) {
            this.stream.getTracks().forEach(track => track.stop());
            this.video.srcObject = null;
            this.stream = null;
        }
    }

    captureFrame(format = "image/jpeg", quality = 0.85) {
        if (!this.video) return null;
        
        // If no canvas provided, create an in-memory one
        const canvas = this.canvas || document.createElement('canvas');
        canvas.width = this.video.videoWidth || 640;
        canvas.height = this.video.videoHeight || 480;
        
        const ctx = canvas.getContext('2d');
        // Clear canvas
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        
        // Draw the current video frame (uncropped)
        ctx.drawImage(this.video, 0, 0, canvas.width, canvas.height);
        
        return canvas.toDataURL(format, quality);
    }
}

// Global UI utility to draw bounding boxes
function drawFaceBoxes(canvasId, boxes, videoWidth, videoHeight) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    
    if (!boxes || boxes.length === 0) return;
    
    // Calculate scale ratio (if canvas size differs from video resolution)
    const scaleX = canvas.width / videoWidth;
    const scaleY = canvas.height / videoHeight;
    
    boxes.forEach(face => {
        // face.box is [top, right, bottom, left]
        const [top, right, bottom, left] = face.box;
        
        // Convert to x, y, width, height
        let x = left * scaleX;
        let y = top * scaleY;
        let width = (right - left) * scaleX;
        let height = (bottom - top) * scaleY;
        
        // Since video is mirrored: CSS transform: scaleX(-1) is applied to video and canvas,
        // so we don't need manual coordinate flipping in JS if both are mirrored together.
        
        // Pick color: green for matched, red for unknown
        const color = face.matched ? "#10b981" : "#ef4444";
        
        // Draw Box
        ctx.strokeStyle = color;
        ctx.lineWidth = 3;
        ctx.strokeRect(x, y, width, height);
        
        // Draw label background
        ctx.fillStyle = color;
        ctx.font = "bold 14px 'Outfit', sans-serif";
        const label = face.matched ? `${face.name} (${face.confidence}%)` : "Scanning...";
        const textWidth = ctx.measureText(label).width;
        
        ctx.fillRect(x - 1.5, y - 25, textWidth + 16, 25);
        
        // Draw label text
        ctx.fillStyle = "#ffffff";
        ctx.fillText(label, x + 6, y - 8);
    });
}

// Handle Bootstrap Sidebar Toggle
document.addEventListener("DOMContentLoaded", () => {
    const sidebarToggle = document.getElementById("sidebarToggle");
    const sidebar = document.querySelector(".sidebar");
    if (sidebarToggle && sidebar) {
        sidebarToggle.addEventListener("click", () => {
            sidebar.classList.toggle("active");
        });
    }
});
