export type LivenessDecision = 'LIVE' | 'SPOOF' | 'UNCERTAIN';

export type ChallengeType = 'BLINK' | 'TURN_LEFT' | 'TURN_RIGHT' | 'SMILE' | 'NONE';

export type ExecutionMode = 'local' | 'hybrid';

export interface AletheiaConfig {
  mode: ExecutionMode;
  endpointUrl?: string;
  activeChallenges?: ChallengeType[];
  captureEvidence?: boolean;
  minConfidenceScore?: number;
}

export interface LivenessMetrics {
  textureScore: number;
  motionScore: number;
  faceDetected: boolean;
  challengePassed?: boolean;
}

export interface AletheiaEvidence {
  referenceImageBase64?: string;
  timestamp: string;
}

export interface AletheiaResult {
  sessionId: string;
  status: 'completed' | 'failed' | 'timeout';
  liveness: {
    result: LivenessDecision;
    score: number;
    metrics: LivenessMetrics;
  };
  evidence?: AletheiaEvidence;
}
