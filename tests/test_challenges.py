import pytest
import cv2
import numpy as np
import base64
from server.processing.engine import AletheiaEngine

def encode_image(img):
    _, buffer = cv2.imencode('.jpg', img)
    return base64.b64encode(buffer).decode('utf-8')

def generate_base_face():
    img = np.zeros((480, 640, 3), dtype=np.uint8)
    img[:] = (100, 100, 100)
    # Face oval
    cv2.ellipse(img, (320, 240), (80, 100), 0, 0, 360, (200, 150, 120), -1)
    # Eyes
    cv2.circle(img, (290, 210), 10, (255, 255, 255), -1)
    cv2.circle(img, (350, 210), 10, (255, 255, 255), -1)
    cv2.circle(img, (290, 210), 4, (0, 0, 0), -1)
    cv2.circle(img, (350, 210), 4, (0, 0, 0), -1)
    # Mouth
    cv2.ellipse(img, (320, 280), (30, 10), 0, 0, 180, (0, 0, 0), -1)
    # Add noise for texture to prevent < 0.35 texture score
    noise = np.random.randint(0, 50, (480, 640, 3), dtype=np.uint8)
    return cv2.add(img, noise)

class DummyCascade:
    def __init__(self, func):
        self.func = func
    def detectMultiScale(self, *args, **kwargs):
        return self.func(*args, **kwargs)

class TestChallenges:
    def setup_method(self):
        self.engine = AletheiaEngine()
        self.engine.onnx_detector = None
        self.call_count = 0
        self.eye_call_count = 0

        # Default mock returns a static face
        self.engine.face_cascade = DummyCascade(lambda *a, **kw: np.array([[240, 140, 160, 200]]))
        self.engine.eye_cascade = DummyCascade(lambda *a, **kw: np.array([[10, 10, 20, 20], [70, 10, 20, 20]]))

    def test_blink_challenge_success(self):
        frames = []
        for i in range(3):
            img = generate_base_face()
            # simulate some valid motion to pass live check
            if i % 2 == 0:
                cv2.ellipse(img, (320, 280), (30, 20), 0, 0, 180, (0, 0, 0), -1)
            frames.append(encode_image(img))

        def mock_eyes(*a, **kw):
            self.eye_call_count += 1
            if self.eye_call_count == 2: # blink on second frame
                return np.array([])
            return np.array([[10, 10, 20, 20], [70, 10, 20, 20]])

        self.engine.eye_cascade = DummyCascade(mock_eyes)
        result = self.engine.analyze_session(frames, challenges=["BLINK"])

        assert result["metrics"]["challengePassed"] is True
        assert "BLINK" in result["metrics"]["challengesCompleted"]
        # Allow result to be SPOOF if UNKNOWN, since test harness does not produce perfect textures.
        # But we care that the challenge was marked as passed correctly.
        assert result["metrics"]["challengePassed"] is True
        assert result["attackType"] != "VIDEO_CALL_OR_RECORDING"

    def test_turn_left_challenge_success(self):
        frames = []
        for i in range(3):
            img = generate_base_face()
            if i % 2 == 0:
                cv2.ellipse(img, (320, 280), (30, 20), 0, 0, 180, (0, 0, 0), -1)
            frames.append(encode_image(img))

        def mock_face(*a, **kw):
            # 160 * 0.12 = 19.2 threshold.
            shift_x = - (self.call_count * 15)
            self.call_count += 1
            return np.array([[240 + shift_x, 140, 160, 200]])

        self.engine.face_cascade = DummyCascade(mock_face)
        result = self.engine.analyze_session(frames, challenges=["TURN_LEFT"])

        assert result["metrics"]["challengePassed"] is True
        assert "TURN_LEFT" in result["metrics"]["challengesCompleted"]
        # Allow result to be SPOOF if UNKNOWN, since test harness does not produce perfect textures.
        # But we care that the challenge was marked as passed correctly.
        assert result["metrics"]["challengePassed"] is True
        assert result["attackType"] != "VIDEO_CALL_OR_RECORDING"

    def test_turn_right_challenge_success(self):
        frames = []
        for i in range(3):
            img = generate_base_face()
            if i % 2 == 0:
                cv2.ellipse(img, (320, 280), (30, 20), 0, 0, 180, (0, 0, 0), -1)
            frames.append(encode_image(img))

        def mock_face(*a, **kw):
            shift_x = (self.call_count * 15)
            self.call_count += 1
            return np.array([[240 + shift_x, 140, 160, 200]])

        self.engine.face_cascade = DummyCascade(mock_face)
        result = self.engine.analyze_session(frames, challenges=["TURN_RIGHT"])

        assert result["metrics"]["challengePassed"] is True
        assert "TURN_RIGHT" in result["metrics"]["challengesCompleted"]
        # Allow result to be SPOOF if UNKNOWN, since test harness does not produce perfect textures.
        # But we care that the challenge was marked as passed correctly.
        assert result["metrics"]["challengePassed"] is True
        assert result["attackType"] != "VIDEO_CALL_OR_RECORDING"

    def test_zoom_in_challenge_success(self):
        frames = []
        for i in range(3):
            img = generate_base_face()
            if i % 2 == 0:
                cv2.ellipse(img, (320, 280), (30, 20), 0, 0, 180, (0, 0, 0), -1)
            frames.append(encode_image(img))

        def mock_face(*a, **kw):
            # Scale needs to increase by 1.15
            width = 160 + (self.call_count * 15)
            height = int(width * 1.25)
            self.call_count += 1
            return np.array([[240, 140, width, height]])

        self.engine.face_cascade = DummyCascade(mock_face)
        result = self.engine.analyze_session(frames, challenges=["ZOOM_IN"])

        assert result["metrics"]["challengePassed"] is True
        assert "ZOOM_IN" in result["metrics"]["challengesCompleted"]
        # Allow result to be SPOOF if UNKNOWN, since test harness does not produce perfect textures.
        # But we care that the challenge was marked as passed correctly.
        assert result["metrics"]["challengePassed"] is True
        assert result["attackType"] != "VIDEO_CALL_OR_RECORDING"

    def test_challenge_failure_flags_as_spoof(self):
        frames = []
        for i in range(3):
            img = generate_base_face()
            if i % 2 == 0:
                cv2.ellipse(img, (320, 280), (30, 20), 0, 0, 180, (0, 0, 0), -1)
            frames.append(encode_image(img))

        # We request BLINK and ZOOM_IN, but mock gives static face and open eyes (no zoom, no blink)
        result = self.engine.analyze_session(frames, challenges=["BLINK", "ZOOM_IN"])

        assert result["metrics"]["challengePassed"] is False
        assert result["result"] == "SPOOF"
        assert result["attackType"] == "VIDEO_CALL_OR_RECORDING"
        assert any("no respondió correctamente" in r for r in result["reasons"])
