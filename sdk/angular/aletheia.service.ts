import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, firstValueFrom } from 'rxjs';
import {
  AletheiaResult,
  ChallengeType,
} from '../../packages/contracts/src/types';

export interface AletheiaConfig {
  endpointUrl?: string;
  frameCount?: number;
  intervalMs?: number;
  captureEvidence?: boolean;
}

@Injectable({
  providedIn: 'root',
})
export class AletheiaService {
  private endpointUrl = '/api/v1/liveness/analyze';
  private sessionUrl = '/api/v1/liveness/session';
  private frameCount = 6;
  private intervalMs = 250;
  private captureEvidence = true;

  private stream: MediaStream | null = null;

  constructor(private http: HttpClient) {}

  public configure(config: AletheiaConfig): void {
    if (config.endpointUrl) {
      this.endpointUrl = config.endpointUrl;
      this.sessionUrl = this.endpointUrl.replace(/\/analyze\/?(?=([?#]|$))/, '/session');
    }
    if (config.frameCount) this.frameCount = config.frameCount;
    if (config.intervalMs !== undefined) this.intervalMs = config.intervalMs;
    if (config.captureEvidence !== undefined) this.captureEvidence = config.captureEvidence;
  }

  public async startCamera(videoElement: HTMLVideoElement): Promise<void> {
    this.stopCamera(videoElement);
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error('La cámara requiere HTTPS o localhost.');
    }
    this.stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } },
      audio: false,
    });
    videoElement.muted = true;
    videoElement.playsInline = true;
    videoElement.srcObject = this.stream;
    await videoElement.play();
  }

  public stopCamera(videoElement?: HTMLVideoElement): void {
    if (this.stream) {
      this.stream.getTracks().forEach((track) => track.stop());
      this.stream = null;
    }
    if (videoElement) {
      videoElement.pause();
      videoElement.srcObject = null;
    }
  }

  public async analyzeSession(
    videoElement: HTMLVideoElement,
    challenges: ChallengeType[] = []
  ): Promise<AletheiaResult> {
    if (!videoElement || !this.stream) {
      throw new Error('Activa la cámara antes de analizar.');
    }

    const canvas = document.createElement('canvas');
    canvas.width = videoElement.videoWidth || 640;
    canvas.height = videoElement.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('No se pudo crear el contexto Canvas.');

    const frames: string[] = [];
    const totalSamples = this.frameCount * Math.max(challenges.length, 1);
    for (let i = 0; i < totalSamples; i++) {
      ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
      frames.push(canvas.toDataURL('image/jpeg', 0.8));
      if (this.intervalMs > 0) {
        await new Promise((r) => setTimeout(r, this.intervalMs));
      }
    }

    const sessionToken = await firstValueFrom(
      this.http.post<{ challengeToken: string }>(this.sessionUrl, {})
    );

    const result = await firstValueFrom(
      this.http.post<AletheiaResult>(this.endpointUrl, {
        frames,
        captureEvidence: this.captureEvidence,
        challenges,
        challengeToken: sessionToken.challengeToken,
      })
    );

    return result;
  }
}
