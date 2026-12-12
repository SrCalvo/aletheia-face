import { Component, ElementRef, ViewChild, OnDestroy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { AletheiaService } from '../../sdk/angular/aletheia.service';
import { AletheiaResult, ChallengeType } from '../../packages/contracts/src/types';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="container">
      <h1 class="title">Angular Demo - Aletheia Face</h1>

      <div class="video-wrapper">
        <video #videoElement playsinline muted class="camera"></video>
      </div>

      <p *ngIf="error" class="error">{{ error }}</p>

      <div class="controls">
        <button (click)="toggleCamera()" class="btn btn-primary">
          {{ cameraReady ? 'Stop Camera' : 'Start Camera' }}
        </button>
        <button
          (click)="analyze()"
          [disabled]="!cameraReady || isAnalyzing"
          class="btn btn-success">
          {{ isAnalyzing ? 'Analyzing...' : 'Analyze Liveness' }}
        </button>
      </div>

      <div *ngIf="result" class="result">
        <h3>Verdict: <span [class.success]="result.liveness.result === 'LIVE'" [class.fail]="result.liveness.result !== 'LIVE'">{{ result.liveness.result }}</span></h3>
        <p>Attack Type: {{ result.liveness.attackType }}</p>
        <ul>
          <li *ngFor="let reason of result.liveness.reasons">{{ reason }}</li>
        </ul>
      </div>
    </div>
  `,
  styles: [`
    .container { font-family: sans-serif; max-width: 600px; margin: 40px auto; padding: 20px; background: #0f172a; color: #f8fafc; border-radius: 12px; }
    .title { color: #38bdf8; text-align: center; }
    .video-wrapper { width: 100%; border-radius: 12px; overflow: hidden; background-color: black; margin-bottom: 20px; position: relative; }
    .camera { width: 100%; transform: scaleX(-1); display: block; }
    .controls { display: flex; gap: 10px; margin-bottom: 20px; }
    .btn { flex: 1; padding: 10px; border: none; border-radius: 6px; cursor: pointer; color: white; font-weight: bold; }
    .btn-primary { background: #0284c7; }
    .btn-success { background: #10b981; }
    .btn:disabled { background: #475569; cursor: not-allowed; }
    .error { color: #ef4444; }
    .result { background: #1e293b; padding: 20px; border-radius: 8px; }
    .success { color: #10b981; }
    .fail { color: #ef4444; }
  `]
})
export class AppComponent implements OnDestroy {
  @ViewChild('videoElement') videoElement!: ElementRef<HTMLVideoElement>;

  cameraReady = false;
  isAnalyzing = false;
  result: AletheiaResult | null = null;
  error: string | null = null;

  constructor(private aletheia: AletheiaService) {
    this.aletheia.configure({
      endpointUrl: 'http://localhost:8000/api/v1/liveness/analyze'
    });
  }

  ngOnDestroy() {
    this.aletheia.stopCamera(this.videoElement?.nativeElement);
  }

  async toggleCamera() {
    try {
      this.error = null;
      if (this.cameraReady) {
        this.aletheia.stopCamera(this.videoElement.nativeElement);
        this.cameraReady = false;
      } else {
        await this.aletheia.startCamera(this.videoElement.nativeElement);
        this.cameraReady = true;
      }
    } catch (e: any) {
      this.error = e.message;
    }
  }

  async analyze() {
    this.isAnalyzing = true;
    this.error = null;
    try {
      const challenges: ChallengeType[] = ['BLINK'];
      this.result = await this.aletheia.analyzeSession(this.videoElement.nativeElement, challenges);
    } catch (e: any) {
      this.error = e.message;
    } finally {
      this.isAnalyzing = false;
    }
  }
}
