/**
 * Aletheia Face - Web SDK v0.1.0
 * Licencia: MIT
 */
export class AletheiaClient {
  constructor(config = {}) {
    this.endpointUrl = config.endpointUrl || '/api/v1/liveness/analyze';
    this.frameCount = config.frameCount || 6;
    this.intervalMs = config.intervalMs || 250;
    this.captureEvidence = config.captureEvidence ?? true;
    this.stream = null;
  }

  async startCamera(videoElement) {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error('La cámara requiere HTTPS o localhost.');
    }
    this.stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } },
      audio: false
    });
    videoElement.srcObject = this.stream;
    await videoElement.play();
  }

  stopCamera() {
    if (this.stream) {
      this.stream.getTracks().forEach(t => t.stop());
      this.stream = null;
    }
  }

  async captureAndAnalyze(videoElement) {
    const canvas = document.createElement('canvas');
    canvas.width = videoElement.videoWidth || 640;
    canvas.height = videoElement.videoHeight || 480;
    const ctx = canvas.getContext('2d');

    const frames = [];
    for (let i = 0; i < this.frameCount; i++) {
      ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
      frames.push(canvas.toDataURL('image/jpeg', 0.8));
      await new Promise(r => setTimeout(r, this.intervalMs));
    }

    const res = await fetch(this.endpointUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        frames,
        captureEvidence: this.captureEvidence
      })
    });

    if (!res.ok) {
      throw new Error(`Error del servidor Aletheia: ${res.status}`);
    }
    return await res.json();
  }
}
