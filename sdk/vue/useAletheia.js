import { ref, onUnmounted } from 'vue';

export function useAletheia(options = {}) {
  const endpointUrl = options.endpointUrl || '/api/v1/liveness/analyze';
  const sessionUrl = options.sessionUrl
    || endpointUrl.replace(/\/analyze\/?(?=([?#]|$))/, '/session');
  const frameCount = options.frameCount || 6;
  const intervalMs = options.intervalMs || 250;
  const captureEvidence = options.captureEvidence ?? true;

  const cameraReady = ref(false);
  const isAnalyzing = ref(false);
  const result = ref(null);
  const error = ref(null);

  let mediaStream = null;

  function stopCamera(videoElement) {
    if (mediaStream) {
      mediaStream.getTracks().forEach(track => track.stop());
      mediaStream = null;
    }
    if (videoElement) {
      videoElement.pause();
      videoElement.srcObject = null;
    }
    cameraReady.value = false;
  }

  onUnmounted(() => {
    stopCamera(null);
  });

  async function startCamera(videoElement) {
    stopCamera(videoElement);
    error.value = null;

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      const err = new Error('La cámara requiere HTTPS o localhost.');
      error.value = err.message;
      throw err;
    }

    try {
      mediaStream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });

      videoElement.muted = true;
      videoElement.playsInline = true;
      videoElement.srcObject = mediaStream;
      await videoElement.play();
      cameraReady.value = true;
    } catch (err) {
      error.value = err.message || String(err);
      stopCamera(videoElement);
      throw err;
    }
  }

  async function analyze(videoElement, challenges = []) {
    if (!videoElement || !mediaStream || !cameraReady.value) {
      const err = new Error('Activa la cámara antes de analizar.');
      error.value = err.message;
      throw err;
    }

    isAnalyzing.value = true;
    error.value = null;

    try {
      const canvas = document.createElement('canvas');
      canvas.width = videoElement.videoWidth || 640;
      canvas.height = videoElement.videoHeight || 480;
      const ctx = canvas.getContext('2d');

      const frames = [];
      const totalSamples = frameCount * Math.max(challenges.length, 1);
      for (let i = 0; i < totalSamples; i++) {
        ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
        frames.push(canvas.toDataURL('image/jpeg', 0.8));
        if (intervalMs > 0) {
          await new Promise(r => setTimeout(r, intervalMs));
        }
      }

      const sessionRes = await fetch(sessionUrl, { method: 'POST' });
      if (!sessionRes.ok) {
        throw new Error(`Error creando sesión Aletheia: ${sessionRes.status}`);
      }
      const session = await sessionRes.json();

      const res = await fetch(endpointUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          frames,
          captureEvidence,
          challenges,
          challengeToken: session.challengeToken,
        }),
      });

      if (!res.ok) {
        throw new Error(`Error del servidor Aletheia: ${res.status}`);
      }

      const data = await res.json();
      result.value = data;
      return data;
    } catch (err) {
      const msg = err.message || String(err);
      error.value = msg;
      throw err;
    } finally {
      isAnalyzing.value = false;
    }
  }

  return {
    cameraReady,
    isAnalyzing,
    result,
    error,
    startCamera,
    stopCamera,
    analyze,
  };
}
