export type LivenessDecision = 'LIVE' | 'SPOOF' | 'UNCERTAIN';

export type AttackType = 'NONE' | 'PRINTED_PHOTO' | 'SCREEN_REPLAY' | 'MINIATURE_OR_KEYCHAIN' | 'VIDEO_CALL_OR_RECORDING' | 'STATIC_ATTACK' | 'UNKNOWN';

export type ChallengeType = 'BLINK' | 'TURN_LEFT' | 'TURN_RIGHT' | 'ZOOM_IN' | 'SMILE' | 'NONE';

export type ExecutionMode = 'local' | 'hybrid';

export interface AletheiaConfig {
  mode: ExecutionMode;
  endpointUrl?: string;
  activeChallenges?: ChallengeType[];
  captureEvidence?: boolean;
  minConfidenceScore?: number;
  showOvalGuide?: boolean;
  modeProfile?: 'passive' | 'oval' | 'active_challenges';
}

export interface LivenessMetrics {
  textureScore: number;
  motionScore: number;
  screenGlareScore: number;
  borderScore: number;
  rigidMotionScore?: number;
  compressionArtifactScore?: number;
  depthVarianceScore?: number;
  faceAreaRatio?: number;
  faceDetected: boolean;
  challengePassed?: boolean;
  challengesCompleted?: ChallengeType[];
  faceInOval?: boolean;
  detectorBackend?: 'onnx' | 'opencv';
  detectedObjects?: Array<{
    label: string;
    confidence: number;
    box: [number, number, number, number];
  }>;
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
    attackType: AttackType;
    score: number;
    metrics: LivenessMetrics;
    reasons: string[];
  };
  evidence?: AletheiaEvidence;
}
