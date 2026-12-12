import sys
from pathlib import Path

import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parents[1] / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from processing.engine import AletheiaEngine
from processing.onnx_detector import ONNXFaceDetector


def test_missing_configured_model_uses_opencv_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv("ALETHEIA_ONNX_MODEL", str(tmp_path / "missing.onnx"))

    assert ONNXFaceDetector.from_environment() is None
    result = AletheiaEngine().analyze_session([])
    assert result["metrics"]["detectorBackend"] == "opencv"


def test_engine_reports_onnx_backend_when_model_is_loaded(monkeypatch):
    monkeypatch.setattr(
        ONNXFaceDetector, "from_environment", classmethod(lambda _cls: object())
    )

    result = AletheiaEngine().analyze_session([])

    assert result["metrics"]["detectorBackend"] == "onnx"


def test_yolo_output_detects_face_and_supported_screen_classes():
    class FakeSession:
        def run(self, _outputs, _inputs):
            return [
                np.array(
                    [[
                        [320, 320, 100, 100, 0.9, 0.1],
                        [100, 100, 80, 80, 0.1, 0.95],
                    ]],
                    dtype=np.float32,
                )
            ]

    detector = ONNXFaceDetector.__new__(ONNXFaceDetector)
    detector.model_path = Path("yolo-face.onnx")
    detector.session = FakeSession()
    detector.input_name = "images"
    detector.input_width = detector.input_height = 640
    detector.input_layout = "NCHW"
    detector.model_family = "yolo"
    detector.class_names = {0: "face", 1: "cell phone"}

    faces, objects = detector.detect(np.zeros((640, 640, 3), dtype=np.uint8))

    assert faces == [(270, 270, 100, 100)]
    assert objects == [
        {"label": "cell phone", "confidence": 0.95, "box": [60, 60, 80, 80]}
    ]


def test_yunet_stride_heads_decode_face_boxes():
    detector = ONNXFaceDetector.__new__(ONNXFaceDetector)
    detector.input_width = detector.input_height = 32
    detector.output_names = []
    outputs = []
    for kind in ("cls", "obj", "bbox"):
        for stride in (8, 16, 32):
            detector.output_names.append(f"{kind}_{stride}")
            channels = 4 if kind == "bbox" else 1
            output = np.zeros((1, (32 // stride) ** 2, channels), dtype=np.float32)
            if stride == 8 and kind in ("cls", "obj"):
                output[0, 5, 0] = 0.9
            elif stride == 8 and kind == "bbox":
                output[0, 5] = [0, 0, np.log(2), np.log(2)]
            outputs.append(output)

    candidates = detector._decode_yunet_heads(outputs, 32, 32, 1, 1)

    assert candidates is not None
    assert len(candidates) == 1
    assert candidates[0][0] == "face"
    assert candidates[0][1] == pytest.approx(0.9)
    assert candidates[0][2] == (0, 0, 16, 16)
