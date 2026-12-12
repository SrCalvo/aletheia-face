import os
import secrets
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from processing.engine import AletheiaEngine

app = FastAPI(title="Aletheia Face Reference Server", version="0.1.0")
SESSION_TOKEN_TTL_SECONDS = 120
_session_tokens: Dict[str, float] = {}
_session_tokens_lock = threading.Lock()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = AletheiaEngine()


class LivenessRequest(BaseModel):
    frames: List[str]
    captureEvidence: bool = True
    challenges: List[str] = Field(default_factory=list)
    challengeToken: Optional[str] = None


def _purge_expired_session_tokens(now: float) -> None:
    expired_tokens = [
        token for token, expires_at in _session_tokens.items() if expires_at <= now
    ]
    for token in expired_tokens:
        del _session_tokens[token]


def _consume_session_token(token: str) -> bool:
    now = time.monotonic()
    with _session_tokens_lock:
        _purge_expired_session_tokens(now)
        expires_at = _session_tokens.pop(token, None)
        return expires_at is not None and expires_at > now


@app.get("/api/health")
def health():
    return {"status": "ok", "engine": "Aletheia-OpenCV-v0.1.0"}


@app.post("/api/v1/liveness/session")
def create_liveness_session():
    now = time.monotonic()
    with _session_tokens_lock:
        _purge_expired_session_tokens(now)
        challenge_token = secrets.token_urlsafe(32)
        while challenge_token in _session_tokens:
            challenge_token = secrets.token_urlsafe(32)
        _session_tokens[challenge_token] = now + SESSION_TOKEN_TTL_SECONDS

    return {
        "challengeToken": challenge_token,
        "expiresInSeconds": SESSION_TOKEN_TTL_SECONDS,
    }


@app.post("/api/v1/liveness/analyze")
def analyze_liveness(payload: LivenessRequest):
    require_token = os.environ.get("ALETHEIA_REQUIRE_TOKEN", "").strip().lower() == "true"
    if require_token and payload.challengeToken is None:
        raise HTTPException(
            status_code=400,
            detail="challengeToken is required when ALETHEIA_REQUIRE_TOKEN=true.",
        )
    if payload.challengeToken is not None and not _consume_session_token(
        payload.challengeToken
    ):
        raise HTTPException(
            status_code=409,
            detail="Invalid, expired, or already used challengeToken; possible replay attack.",
        )

    analysis = engine.analyze_session(payload.frames, payload.challenges)
    session_id = f"session_{uuid.uuid4().hex[:10]}"

    response = {
        "sessionId": session_id,
        "status": "completed",
        "liveness": analysis,
    }

    if payload.captureEvidence and payload.frames:
        response["evidence"] = {
            "referenceImageBase64": payload.frames[0][:120] + "...(truncated)",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    return response


BASE_DIR = Path(__file__).resolve().parents[2]
SDK_DIR = BASE_DIR / "sdk" / "javascript"
DEMO_DIR = BASE_DIR / "examples" / "vanilla-web"

if SDK_DIR.exists():
    app.mount("/sdk", StaticFiles(directory=str(SDK_DIR)), name="sdk")

if DEMO_DIR.exists():
    app.mount("/", StaticFiles(directory=str(DEMO_DIR), html=True), name="demo")
