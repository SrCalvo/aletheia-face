import React, { useState } from 'react';
import { useAletheia } from '../../sdk/react/useAletheia';

export default function App() {
  const [useChallenges, setUseChallenges] = useState(false);
  const {
    videoProps,
    videoWrapperProps,
    ovalGuide,
    cameraReady,
    isAnalyzing,
    result,
    error,
    startCamera,
    stopCamera,
    analyze,
  } = useAletheia({
    endpointUrl: 'http://localhost:8000/api/v1/liveness/analyze',
    showOvalGuide: true,
    activeChallenges: useChallenges ? ['BLINK'] : [],
  });

  return (
    <div style={{ fontFamily: 'sans-serif', maxWidth: 600, margin: '40px auto', padding: 20, background: '#0f172a', color: '#f8fafc', borderRadius: 12 }}>
      <h1 style={{ color: '#38bdf8', textAlign: 'center' }}>React Demo - Aletheia Face</h1>

      <div {...videoWrapperProps} style={{ ...videoWrapperProps.style, width: '100%', borderRadius: 12, overflow: 'hidden', backgroundColor: 'black', marginBottom: 20 }}>
        <video {...videoProps} style={{ width: '100%', transform: 'scaleX(-1)' }} />
        {ovalGuide}
      </div>

      {error && <p style={{ color: '#ef4444' }}>{error}</p>}

      <div style={{ display: 'flex', gap: 10, marginBottom: 20 }}>
        <button
          onClick={cameraReady ? stopCamera : startCamera}
          style={{ flex: 1, padding: 10, background: '#0284c7', color: 'white', border: 'none', borderRadius: 6, cursor: 'pointer' }}
        >
          {cameraReady ? 'Stop Camera' : 'Start Camera'}
        </button>
        <button
          onClick={analyze}
          disabled={!cameraReady || isAnalyzing}
          style={{ flex: 1, padding: 10, background: !cameraReady || isAnalyzing ? '#475569' : '#10b981', color: 'white', border: 'none', borderRadius: 6, cursor: !cameraReady || isAnalyzing ? 'not-allowed' : 'pointer' }}
        >
          {isAnalyzing ? 'Analyzing...' : 'Analyze Liveness'}
        </button>
      </div>

      <div style={{ marginBottom: 20 }}>
        <label style={{ display: 'flex', alignItems: 'center', gap: 10, cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={useChallenges}
            onChange={(e) => setUseChallenges(e.target.checked)}
          />
          Require BLINK challenge
        </label>
      </div>

      {result && (
        <div style={{ background: '#1e293b', padding: 20, borderRadius: 8 }}>
          <h3>Verdict: <span style={{ color: result.liveness.result === 'LIVE' ? '#10b981' : '#ef4444' }}>{result.liveness.result}</span></h3>
          <p>Attack Type: {result.liveness.attackType}</p>
          <ul>
            {result.liveness.reasons.map((r, i) => <li key={i}>{r}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}
