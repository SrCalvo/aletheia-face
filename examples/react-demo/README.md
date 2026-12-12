# Aletheia Face - React Demo

This is a minimal React application demonstrating how to integrate the `@aletheia-face/react` SDK hooks (`useAletheia`) into your own projects.

## Setup

1. Ensure the Aletheia FastAPI Server is running locally on `http://localhost:8000`.
2. Wrap the `App.tsx` component inside your Next.js or Vite React project.

## Code Highlight

```tsx
import { useAletheia } from '@aletheia/react';

const { videoProps, ovalGuide, analyze } = useAletheia({
  showOvalGuide: true,
  activeChallenges: ['BLINK']
});

// Render the camera view
<div style={{ position: 'relative' }}>
  <video {...videoProps} />
  {ovalGuide}
</div>
```
