import sys
from pathlib import Path

# Asegurar que el directorio server/ esté en sys.path para importar los módulos de la API
SERVER_DIR = Path(__file__).resolve().parents[1] / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)


def test_health_endpoint():
    """Verifica que GET /api/health responda 200 OK con status: ok."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "ok"
    assert "engine" in data


def test_liveness_analyze_empty_frames():
    """Verifica que POST /api/v1/liveness/analyze con frames vacíos devuelva UNCERTAIN y faceDetected: False."""
    response = client.post(
        "/api/v1/liveness/analyze",
        json={"frames": [], "captureEvidence": True},
    )
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "completed"
    assert "sessionId" in data
    assert data["liveness"]["result"] == "UNCERTAIN"
    assert data["liveness"]["metrics"]["faceDetected"] is False


def test_liveness_analyze_synthetic_image_without_face():
    """Verifica que una imagen sintética sin rostro devuelva UNCERTAIN y faceDetected: False."""
    # Imagen PNG sintética de 1x1 píxel en Base64
    synthetic_b64 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    response = client.post(
        "/api/v1/liveness/analyze",
        json={"frames": [synthetic_b64], "captureEvidence": True},
    )
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "completed"
    assert data["liveness"]["result"] == "UNCERTAIN"
    assert data["liveness"]["metrics"]["faceDetected"] is False
    assert "evidence" in data
