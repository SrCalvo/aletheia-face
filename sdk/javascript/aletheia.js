/**
 * Aletheia Face - Web SDK v1.0.0
 * Licencia: MIT
 */
export class AletheiaClient {
  constructor(config = {}) {
    this.endpointUrl = config.endpointUrl || '/api/v1/liveness/analyze';
    this.sessionUrl = config.sessionUrl
      || this.endpointUrl.replace(/\/analyze\/?(?=([?#]|$))/, '/session');
    this.frameCount = config.frameCount || 6;
    this.intervalMs = config.intervalMs || 250;
    this.captureEvidence = config.captureEvidence ?? true;
    this.modeProfile = config.modeProfile
      || (config.activeChallenges && config.activeChallenges.length
        ? 'active_challenges'
        : 'passive');
    this.activeChallenges = this.modeProfile === 'passive'
      ? []
      : (config.activeChallenges || []);
    this.showOvalGuide = config.showOvalGuide
      ?? (this.modeProfile === 'oval' || this.modeProfile === 'active_challenges');
    this.stream = null;
    this.videoElement = null;
    this.guideElements = null;
  }

  configure(config = {}) {
    this.modeProfile = config.modeProfile
      || (config.activeChallenges && config.activeChallenges.length
        ? 'active_challenges'
        : 'passive');
    this.activeChallenges = this.modeProfile === 'passive'
      ? []
      : (config.activeChallenges || []);
    this.showOvalGuide = config.showOvalGuide
      ?? (this.modeProfile === 'oval' || this.modeProfile === 'active_challenges');
    if (this.videoElement && this.showOvalGuide) {
      this._setupOvalGuide(this.videoElement);
    } else if (this.videoElement && !this.showOvalGuide) {
      const guide = this.videoElement.parentElement.querySelector('[data-alethea-oval-guide]');
      if (guide) guide.remove();
      this.guideElements = null;
    }
  }

  _setupOvalGuide(videoElement) {
    if (!this.showOvalGuide) return;

    let wrapper = videoElement.parentElement;
    if (wrapper && wrapper.dataset.aletheaVideoFrame === 'true'
      && wrapper.querySelector('[data-alethea-oval-guide]')) {
      return;
    }
    if (!wrapper || wrapper.dataset.aletheaVideoFrame !== 'true') {
      wrapper = document.createElement('div');
      wrapper.dataset.aletheaVideoFrame = 'true';
      wrapper.style.position = 'relative';
      wrapper.style.width = '100%';
      videoElement.parentNode.insertBefore(wrapper, videoElement);
      wrapper.appendChild(videoElement);
    }

    const svgNamespace = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNamespace, 'svg');
    svg.setAttribute('viewBox', '0 0 640 480');
    svg.setAttribute('preserveAspectRatio', 'none');
    svg.setAttribute('aria-hidden', 'true');
    svg.dataset.aletheaOvalGuide = 'true';
    Object.assign(svg.style, {
      position: 'absolute',
      inset: '0',
      width: '100%',
      height: '100%',
      pointerEvents: 'none'
    });

    const ellipse = document.createElementNS(svgNamespace, 'ellipse');
    ellipse.setAttribute('cx', '320');
    ellipse.setAttribute('cy', '225');
    ellipse.setAttribute('rx', '145');
    ellipse.setAttribute('ry', '190');
    ellipse.setAttribute('fill', 'none');
    ellipse.setAttribute('stroke', '#94a3b8');
    ellipse.setAttribute('stroke-width', '5');
    ellipse.setAttribute('stroke-dasharray', '12 8');

    const label = document.createElementNS(svgNamespace, 'text');
    label.setAttribute('x', '320');
    label.setAttribute('y', '455');
    label.setAttribute('text-anchor', 'middle');
    label.setAttribute('fill', '#f8fafc');
    label.setAttribute('stroke', '#0f172a');
    label.setAttribute('stroke-width', '3');
    label.setAttribute('paint-order', 'stroke');
    label.setAttribute('font-size', '18');
    label.setAttribute('font-family', 'system-ui, sans-serif');

    svg.append(ellipse, label);
    wrapper.appendChild(svg);
    this.guideElements = { ellipse, label };
    this._setGuide('Coloca tu rostro dentro del óvalo', '#94a3b8');
  }

  _setGuide(instruction, color) {
    if (!this.guideElements) return;
    this.guideElements.ellipse.setAttribute('stroke', color);
    this.guideElements.label.textContent = instruction;
  }

  async startCamera(videoElement) {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error('La cámara requiere HTTPS o localhost.');
    }
    this.stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } },
      audio: false
    });
    this.videoElement = videoElement;
    this._setupOvalGuide(videoElement);
    videoElement.srcObject = this.stream;
    await videoElement.play();
    this._setGuide('Coloca tu rostro dentro del óvalo', '#22c55e');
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
    const challenges = this.activeChallenges;
    const totalSamples = this.frameCount * Math.max(challenges.length, 1);
    this._setGuide('Coloca tu rostro dentro del óvalo', '#22c55e');
    for (let i = 0; i < totalSamples; i++) {
      const challenge = challenges.length
        ? challenges[Math.floor(i / this.frameCount)]
        : null;
      this._setGuide(
        challenge ? this._challengeInstruction(challenge) : 'Capturando...',
        '#22c55e'
      );
      ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
      frames.push(canvas.toDataURL('image/jpeg', 0.8));
      await new Promise(r => setTimeout(r, this.intervalMs));
    }

    const sessionRes = await fetch(this.sessionUrl, { method: 'POST' });
    if (!sessionRes.ok) {
      throw new Error(`Error creando sesión Aletheia: ${sessionRes.status}`);
    }
    const session = await sessionRes.json();
    if (!session || typeof session.challengeToken !== 'string') {
      throw new Error('La respuesta de sesión Aletheia no incluye challengeToken.');
    }

    const res = await fetch(this.endpointUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        frames,
        captureEvidence: this.captureEvidence,
        challenges,
        challengeToken: session.challengeToken
      })
    });

    if (!res.ok) {
      throw new Error(`Error del servidor Aletheia: ${res.status}`);
    }
    const result = await res.json();
    const metrics = result.liveness && result.liveness.metrics;
    if (metrics && metrics.faceInOval === false) {
      this._setGuide('Centra tu rostro y ajusta la distancia', '#f59e0b');
    } else {
      this._setGuide('Rostro dentro del óvalo', '#22c55e');
    }
    return result;
  }

  _challengeInstruction(challenge) {
    const instructions = {
      BLINK: 'Parpadea una vez',
      TURN_LEFT: 'Gira ligeramente a la izquierda',
      TURN_RIGHT: 'Gira ligeramente a la derecha',
      ZOOM_IN: 'Acércate un poco'
    };
    return instructions[challenge] || 'Sigue la instrucción';
  }
}
