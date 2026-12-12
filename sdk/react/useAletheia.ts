import {
  createElement,
  useCallback,
  useEffect,
  useRef,
  useState,
  type ReactElement,
} from 'react';
import type {
  AletheiaResult,
  ChallengeType,
} from '../../packages/contracts/src/types';

export interface UseAletheiaOptions {
  endpointUrl?: string;
  frameCount?: number;
  intervalMs?: number;
  captureEvidence?: boolean;
  showOvalGuide?: boolean;
  activeChallenges?: ChallengeType[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isAletheiaResult(value: unknown): value is AletheiaResult {
  if (!isRecord(value) || typeof value.sessionId !== 'string') return false;
  if (!['completed', 'failed', 'timeout'].includes(String(value.status))) return false;
  if (!isRecord(value.liveness)) return false;

  const liveness = value.liveness;
  if (!['LIVE', 'SPOOF', 'UNCERTAIN'].includes(String(liveness.result))) return false;
  if (!['NONE', 'PRINTED_PHOTO', 'SCREEN_REPLAY', 'STATIC_ATTACK', 'UNKNOWN']
    .includes(String(liveness.attackType))) return false;
  if (typeof liveness.score !== 'number' || !Array.isArray(liveness.reasons)
    || !liveness.reasons.every(reason => typeof reason === 'string')
    || !isRecord(liveness.metrics)) return false;

  const metrics = liveness.metrics;
  return typeof metrics.textureScore === 'number'
    && typeof metrics.motionScore === 'number'
    && typeof metrics.screenGlareScore === 'number'
    && typeof metrics.borderScore === 'number'
    && typeof metrics.faceDetected === 'boolean';
}

function waitForVideoFrame(video: HTMLVideoElement): Promise<void> {
  if (video.videoWidth > 0 && video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA) {
    return Promise.resolve();
  }

  return new Promise((resolve, reject) => {
    const cleanup = () => {
      video.removeEventListener('loadeddata', onLoaded);
      video.removeEventListener('error', onError);
    };
    const onLoaded = () => {
      cleanup();
      resolve();
    };
    const onError = () => {
      cleanup();
      reject(new Error('No se pudo leer un fotograma de la cámara.'));
    };
    video.addEventListener('loadeddata', onLoaded, { once: true });
    video.addEventListener('error', onError, { once: true });
  });
}

function challengeInstruction(challenge: ChallengeType): string {
  const instructions: Partial<Record<ChallengeType, string>> = {
    BLINK: 'Parpadea una vez',
    TURN_LEFT: 'Gira ligeramente a la izquierda',
    TURN_RIGHT: 'Gira ligeramente a la derecha',
    ZOOM_IN: 'Acércate un poco',
  };
  return instructions[challenge] || 'Sigue la instrucción';
}

export function useAletheia(options: UseAletheiaOptions = {}) {
  const optionsRef = useRef(options);
  optionsRef.current = options;

  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [cameraReady, setCameraReady] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [result, setResult] = useState<AletheiaResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [guideInstruction, setGuideInstruction] = useState(
    'Coloca tu rostro dentro del óvalo',
  );
  const [guideColor, setGuideColor] = useState('#94a3b8');

  const stopCamera = useCallback(() => {
    streamRef.current?.getTracks().forEach(track => track.stop());
    streamRef.current = null;
    if (videoRef.current) {
      videoRef.current.pause();
      videoRef.current.srcObject = null;
    }
    setCameraReady(false);
  }, []);

  useEffect(() => () => {
    streamRef.current?.getTracks().forEach(track => track.stop());
    streamRef.current = null;
  }, []);

  const startCamera = useCallback(async () => {
    stopCamera();
    setError(null);
    let stream: MediaStream | null = null;
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error('La cámara requiere HTTPS o localhost.');
      }
      const video = videoRef.current;
      if (!video) throw new Error('Asigna videoProps.ref a un elemento <video>.');

      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      streamRef.current = stream;
      video.muted = true;
      video.playsInline = true;
      video.srcObject = stream;
      await video.play();
      await waitForVideoFrame(video);
      setCameraReady(true);
      setGuideInstruction('Coloca tu rostro dentro del óvalo');
      setGuideColor('#22c55e');
    } catch (cameraError) {
      stream?.getTracks().forEach(track => track.stop());
      streamRef.current = null;
      if (videoRef.current) {
        videoRef.current.pause();
        videoRef.current.srcObject = null;
      }
      setCameraReady(false);
      setError(cameraError instanceof Error ? cameraError.message : String(cameraError));
      stopCamera();
      throw cameraError;
    }
  }, [stopCamera]);

  const analyze = useCallback(async (): Promise<AletheiaResult> => {
    const video = videoRef.current;
    if (!video || !streamRef.current || !cameraReady) {
      const cameraError = new Error('Activa la cámara antes de analizar.');
      setError(cameraError.message);
      throw cameraError;
    }

    setIsAnalyzing(true);
    setError(null);
    const currentOptions = optionsRef.current;
    const challenges = currentOptions.activeChallenges || [];
    const frameCount = Math.max(1, Math.floor(currentOptions.frameCount ?? 6));
    const intervalMs = Math.max(0, currentOptions.intervalMs ?? 250);

    try {
      const canvas = document.createElement('canvas');
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      const context = canvas.getContext('2d');
      if (!context) throw new Error('No se pudo crear el contexto Canvas.');

      const frames: string[] = [];
      const totalSamples = frameCount * Math.max(challenges.length, 1);
      for (let index = 0; index < totalSamples; index += 1) {
        const challenge = challenges.length
          ? challenges[Math.floor(index / frameCount)]
          : null;
        if (currentOptions.showOvalGuide) {
          setGuideInstruction(
            challenge ? challengeInstruction(challenge) : 'Capturando...',
          );
          setGuideColor('#22c55e');
        }
        context.drawImage(video, 0, 0, canvas.width, canvas.height);
        frames.push(canvas.toDataURL('image/jpeg', 0.8));
        if (intervalMs > 0) {
          await new Promise(resolve => setTimeout(resolve, intervalMs));
        }
      }

      const response = await fetch(
        currentOptions.endpointUrl || '/api/v1/liveness/analyze',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            frames,
            challenges,
            captureEvidence: currentOptions.captureEvidence ?? true,
          }),
        },
      );
      if (!response.ok) {
        throw new Error(`Error del servidor Aletheia: ${response.status}`);
      }
      const payload: unknown = await response.json();
      if (!isAletheiaResult(payload)) {
        throw new Error('La respuesta del servidor Aletheia tiene un formato inválido.');
      }

      setResult(payload);
      if (currentOptions.showOvalGuide) {
        if (payload.liveness.metrics.faceInOval === false) {
          setGuideInstruction('Centra tu rostro y ajusta la distancia');
          setGuideColor('#f59e0b');
        } else {
          setGuideInstruction('Rostro dentro del óvalo');
          setGuideColor('#22c55e');
        }
      }
      return payload;
    } catch (analysisError) {
      const message = analysisError instanceof Error
        ? analysisError.message
        : String(analysisError);
      setError(message);
      throw analysisError;
    } finally {
      setIsAnalyzing(false);
    }
  }, [cameraReady]);

  const showOvalGuide = options.showOvalGuide ?? false;
  const ovalGuide: ReactElement | null = showOvalGuide
    ? createElement(
      'svg',
      {
        viewBox: '0 0 640 480',
        preserveAspectRatio: 'none',
        'aria-hidden': true,
        style: {
          position: 'absolute',
          inset: 0,
          width: '100%',
          height: '100%',
          pointerEvents: 'none',
        },
      },
      createElement('ellipse', {
        cx: 320,
        cy: 225,
        rx: 145,
        ry: 190,
        fill: 'none',
        stroke: guideColor,
        strokeWidth: 5,
        strokeDasharray: '12 8',
      }),
      createElement('text', {
        x: 320,
        y: 455,
        textAnchor: 'middle',
        fill: '#f8fafc',
        stroke: '#0f172a',
        strokeWidth: 3,
        paintOrder: 'stroke',
        fontSize: 18,
        fontFamily: 'system-ui, sans-serif',
      }, guideInstruction),
    )
    : null;

  return {
    videoProps: { ref: videoRef, autoPlay: true, muted: true, playsInline: true },
    videoWrapperProps: { style: { position: 'relative', display: 'inline-block' } },
    ovalGuide,
    cameraReady,
    isAnalyzing,
    result,
    error,
    startCamera,
    stopCamera,
    analyze,
  };
}
