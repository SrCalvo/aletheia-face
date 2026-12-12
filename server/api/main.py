import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from processing.engine import AletheiaEngine

app = FastAPI(title="Aletheia Face Reference Server", version="0.1.0")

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


@app.get("/api/health")
def health():
    return {"status": "ok", "engine": "Aletheia-OpenCV-v0.1.0"}


@app.post("/api/v1/liveness/analyze")
def analyze_liveness(payload: LivenessRequest):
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
