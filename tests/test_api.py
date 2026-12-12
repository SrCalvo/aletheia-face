import sys
from pathlib import Path

import numpy as np

# Asegurar que el directorio server/ esté en sys.path para importar los módulos de la API
SERVER_DIR = Path(__file__).resolve().parents[1] / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from fastapi.testclient import TestClient
from api.main import app
from processing.engine import AletheiaEngine

client = TestClient(app)


def test_health_endpoint():
    """Verifica que GET /api/health responda 200 OK con status: ok."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "ok"
    assert "engine" in data


def test_liveness_analyze_empty_frames():
    """Verifica que POST /api/v1/liveness/analyze con frames vacíos devuelva UNCERTAIN, attackType y reasons."""
    response = client.post(
        "/api/v1/liveness/analyze",
        json={"frames": [], "captureEvidence": True},
    )
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "completed"
    assert "sessionId" in data

    liveness = data["liveness"]
    assert liveness["result"] == "UNCERTAIN"
    assert liveness["attackType"] == "UNKNOWN"
    assert liveness["metrics"]["faceDetected"] is False
    assert "screenGlareScore" in liveness["metrics"]
    assert "borderScore" in liveness["metrics"]
    assert isinstance(liveness["reasons"], list)
    assert len(liveness["reasons"]) > 0


def test_liveness_session_token_is_single_use(monkeypatch):
    monkeypatch.setenv("ALETHEIA_REQUIRE_TOKEN", "false")
    session_response = client.post("/api/v1/liveness/session")

    assert session_response.status_code == 200
    session = session_response.json()
    assert isinstance(session["challengeToken"], str)
    assert session["expiresInSeconds"] == 120
    another_session = client.post("/api/v1/liveness/session").json()
    assert another_session["challengeToken"] != session["challengeToken"]

    payload = {
        "frames": [],
        "captureEvidence": False,
        "challengeToken": session["challengeToken"],
    }
    first_response = client.post("/api/v1/liveness/analyze", json=payload)
    replay_response = client.post("/api/v1/liveness/analyze", json=payload)

    assert first_response.status_code == 200
    assert replay_response.status_code == 409
    assert "replay" in replay_response.json()["detail"].lower()


def test_liveness_token_required_when_configured(monkeypatch):
    monkeypatch.setenv("ALETHEIA_REQUIRE_TOKEN", "true")

    response = client.post(
        "/api/v1/liveness/analyze",
        json={"frames": [], "captureEvidence": False},
    )

    assert response.status_code == 400


def test_liveness_challenge_evaluation():
    engine = AletheiaEngine()
    challenges = ["TURN_LEFT", "TURN_RIGHT", "ZOOM_IN", "BLINK"]
    face_boxes = [(80, 20, 40, 40), (70, 20, 50, 50), (90, 20, 45, 45)]

    passed, completed = engine._evaluate_challenges(
        challenges, face_boxes, [2, 0, 2], [(640, 480)] * 3
    )

    assert passed is True
    assert completed == challenges


def test_rigidly_moving_printed_face_is_penalized():
    engine = AletheiaEngine()
    y, x = np.indices((96, 96))
    face_roi = ((x * 3 + y * 5) % 200 + 20).astype(np.uint8)
    gray_frames = []
    for offset in (20, 45, 70):
        frame = np.full((180, 240), 15, dtype=np.uint8)
        frame[40:136, offset : offset + 96] = face_roi
        gray_frames.append(frame)

    motion_score, internal_face_motion, rigid_motion = engine._analyze_motion_details(
        gray_frames, [face_roi, face_roi, face_roi]
    )

    assert rigid_motion is True
    assert motion_score < 0.20


def test_liveness_challenges_report_failure_without_face():
    response = client.post(
        "/api/v1/liveness/analyze",
        json={"frames": [], "challenges": ["TURN_LEFT"], "captureEvidence": False},
    )

    assert response.status_code == 200
    metrics = response.json()["liveness"]["metrics"]
    assert metrics["challengePassed"] is False
    assert metrics["challengesCompleted"] == []
    assert metrics["faceInOval"] is False


def test_liveness_analyze_synthetic_image_without_face():
    """Verifica que una imagen sintética sin rostro devuelva la estructura completa v0.2.0."""
    # Imagen PNG sintética de 1x1 píxel en Base64
    synthetic_b64 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    response = client.post(
        "/api/v1/liveness/analyze",
        json={"frames": [synthetic_b64], "captureEvidence": True},
    )
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "completed"

    liveness = data["liveness"]
    assert liveness["result"] == "UNCERTAIN"
    assert liveness["attackType"] == "UNKNOWN"
    assert liveness["metrics"]["faceDetected"] is False
    assert liveness["metrics"]["screenGlareScore"] == 0.0
    assert liveness["metrics"]["borderScore"] == 0.0
    assert isinstance(liveness["reasons"], list)
    assert "evidence" in data
