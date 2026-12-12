# Aletheia Face - Angular Demo

This is a minimal Angular application demonstrating how to integrate the `@aletheia-face/angular` SDK (`AletheiaService`) into your own projects.

## Setup

1. Ensure the Aletheia FastAPI Server is running locally on `http://localhost:8000`.
2. Ensure you have injected `HttpClient` in your `app.config.ts`.
3. Drop the `app.component.ts` component into your Angular project.

## Code Highlight

```ts
import { AletheiaService } from '@aletheia/angular';

constructor(private aletheia: AletheiaService) {
  this.aletheia.configure({ endpointUrl: 'http://localhost:8000/api/v1/liveness/analyze' });
}

async start() {
  await this.aletheia.startCamera(this.videoRef.nativeElement);
}

async analyze() {
  const result = await this.aletheia.analyzeSession(this.videoRef.nativeElement, ['BLINK']);
  console.log(result.liveness.result);
}
```
