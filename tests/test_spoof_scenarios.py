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
    # Background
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
    # Add noise for texture to prevent < 0.35 texture score by default
    noise = np.random.randint(0, 50, (480, 640, 3), dtype=np.uint8)
    return cv2.add(img, noise)

class TestSpoofScenarios:
    def setup_method(self):
        self.engine = AletheiaEngine()
        self.call_count = 0
        def mock_detect(gray, **kwargs):
            # shift the box slightly based on call_count to simulate motion
            shift_x = self.call_count * 5
            shift_y = self.call_count * 0
            self.call_count += 1
            return np.array([[240 + shift_x, 140 + shift_y, 160, 200]])

        class DummyCascade:
            def __init__(self, func):
                self.func = func
            def detectMultiScale(self, *args, **kwargs):
                return self.func(*args, **kwargs)
        self.DummyCascade = DummyCascade
        self.engine.face_cascade = DummyCascade(mock_detect)

        def mock_detect_eyes(gray, **kwargs):
            return np.array([[10, 10, 20, 20], [70, 10, 20, 20]])
        self.engine.eye_cascade = DummyCascade(mock_detect_eyes)
        self.engine.onnx_detector = None

    def test_live_face_with_glasses_reflection(self):
        self.call_count = 0
        frames = []
        for i in range(3):
            img = generate_base_face()
            # Reflection in eye area (should be ignored)
            # face box is y:140 to 340, eye zone is 140+40(180) to 140+100(240).
            cv2.circle(img, (300, 200), 10, (255, 255, 255), -1)
            # Add non-rigid internal motion (mouth moving) but no rigid motion (shifting is handled by mock, but we don't shift the actual drawing here, so absdiff is high on mouth)
            if i % 2 == 0:
                cv2.ellipse(img, (320, 280), (30, 20), 0, 0, 180, (0, 0, 0), -1)
            frames.append(encode_image(img))

        # for live face, we shouldn't shift the box in mock, let's reset mock just for this
        self.engine.face_cascade = self.DummyCascade(lambda gray, **kw: np.array([[240, 140, 160, 200]]))

        result = self.engine.analyze_session(frames)
        assert result["attackType"] != "SCREEN_REPLAY"
        assert result["metrics"]["screenGlareScore"] < 0.50

    def test_printed_photo_rigid_motion(self):
        frames = []
        for i in range(3):
            frames.append(encode_image(generate_base_face()))

        # mock internal method to guarantee rigid motion detected
        original_analyze = self.engine._analyze_motion_details
        def mock_motion(gray_frames, face_rois):
            return (0.4, 1.0, True) # global_motion=0.4, internal=1.0, rigid=True
        self.engine._analyze_motion_details = mock_motion
        self.engine.face_cascade = self.DummyCascade(lambda gray, **kw: np.array([[240, 140, 160, 200]]))

        result = self.engine.analyze_session(frames)
        self.engine._analyze_motion_details = original_analyze # restore

        assert result["attackType"] == "PRINTED_PHOTO"
        assert "movimiento rígido" in " ".join(result["reasons"])

    def test_miniature_or_keychain(self):
        # face area very small
        def mock_detect_small(gray, **kwargs):
            return np.array([[300, 200, 40, 50]]) # 40x50 is 2000 area out of 307200 (0.006 ratio)
        self.engine.face_cascade = self.DummyCascade(mock_detect_small)

        frames = []
        for i in range(3):
            img = np.zeros((480, 640, 3), dtype=np.uint8)
            img[:] = (50, 50, 50)
            # draw a small face
            cv2.ellipse(img, (320, 225), (20, 25), 0, 0, 360, (200, 150, 120), -1)
            # draw a hard border around it (white frame)
            cv2.rectangle(img, (290, 190), (350, 260), (255, 255, 255), 5)
            # Add noise for texture to prevent < 0.35 texture score by default
            noise = np.random.randint(0, 50, (480, 640, 3), dtype=np.uint8)
            img = cv2.add(img, noise)

            # small internal motion
            if i % 2 == 0:
                cv2.ellipse(img, (320, 235), (5, 3), 0, 0, 180, (0, 0, 0), -1)
            frames.append(encode_image(img))

        result = self.engine.analyze_session(frames)
        assert result["attackType"] == "MINIATURE_OR_KEYCHAIN"
        assert result["metrics"]["faceAreaRatio"] < 0.08
        assert "llavero o miniatura" in " ".join(result["reasons"])

    def test_screen_replay(self):
        self.engine.face_cascade = self.DummyCascade(lambda gray, **kw: np.array([[240, 140, 160, 200]]))
        frames = []
        for i in range(3):
            img = generate_base_face()
            # simulate moire / high freq
            for y in range(0, 480, 5):
                cv2.line(img, (0, y), (640, y), (255, 255, 255), 1)
            for x in range(0, 640, 5):
                cv2.line(img, (x, 0), (x, 480), (255, 255, 255), 1)

            # white border (phone bezel)
            cv2.rectangle(img, (200, 100), (440, 380), (200, 200, 200), 10)

            # glare outside eye region (e.g. forehead)
            cv2.circle(img, (320, 160), 30, (255, 255, 255), -1) # y=160 which is face_y(140)+20 (10%). Eye region is 20-50%
            frames.append(encode_image(img))

        result = self.engine.analyze_session(frames)
        assert result["attackType"] == "SCREEN_REPLAY"
        assert result["metrics"]["screenGlareScore"] > 0.40

    def test_video_call_or_recording(self):
        self.engine.face_cascade = self.DummyCascade(lambda gray, **kw: np.array([[240, 140, 160, 200]]))
        frames = []
        base = generate_base_face()
        for i in range(3):
            img = base.copy()
            # simulate blockiness
            img = cv2.resize(img, (64, 48))
            img = cv2.resize(img, (640, 480), interpolation=cv2.INTER_NEAREST)
            # internal motion to avoid STATIC
            if i % 2 == 0:
                cv2.ellipse(img, (320, 280), (30, 20), 0, 0, 180, (0, 0, 0), -1)
            frames.append(encode_image(img))

        # Also let's test failing a challenge
        result = self.engine.analyze_session(frames, challenges=["TURN_LEFT"])
        assert result["attackType"] == "VIDEO_CALL_OR_RECORDING"
        # Since challenges failed, it sets it to video call or recording

        # Test just compression artifacts
        frames2 = []
        for i in range(3):
            img = base.copy()
            # Strong blockiness
            for y in range(0, 480, 8):
                cv2.line(img, (0, y), (640, y), (0, 0, 0), 1)
            for x in range(0, 640, 8):
                cv2.line(img, (x, 0), (x, 480), (0, 0, 0), 1)

            # huge lag jump
            if i == 1:
                M = np.float32([[1, 0, 50], [0, 1, 50]])
                img = cv2.warpAffine(img, M, (640, 480))
            if i % 2 == 0:
                cv2.ellipse(img, (320, 280), (30, 20), 0, 0, 180, (0, 0, 0), -1)
            frames2.append(encode_image(img))

        result2 = self.engine.analyze_session(frames2)
        assert result2["attackType"] == "VIDEO_CALL_OR_RECORDING"
        assert result2["metrics"]["compressionArtifactScore"] > 0.60
