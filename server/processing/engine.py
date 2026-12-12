import base64
import cv2
import numpy as np
from typing import List, Dict, Any


class AletheiaEngine:
    """
    Motor de referencia Aletheia Face basado en visión por computadora (OpenCV).
    Compatible 100% con licencia MIT/Apache-2.0.
    """

    def __init__(self):
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self.face_cascade = cv2.CascadeClassifier(cascade_path)

    def _decode_base64_image(self, data_url: str) -> np.ndarray:
        if "," in data_url:
            data_url = data_url.split(",", 1)[1]
        img_bytes = base64.b64decode(data_url)
        np_arr = np.frombuffer(img_bytes, np.uint8)
        return cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    def _analyze_texture(self, face_roi_gray: np.ndarray) -> float:
        lap_var = cv2.Laplacian(face_roi_gray, cv2.CV_64F).var()
        sharpness_score = min(lap_var / 150.0, 1.0)

        f = np.fft.fft2(face_roi_gray)
        fshift = np.fft.fftshift(f)
        magnitude = 20 * np.log(np.abs(fshift) + 1e-8)
        mean_freq = float(np.mean(magnitude))
        freq_penalty = 0.0 if mean_freq < 180.0 else 0.25

        score = max(0.0, min(1.0, sharpness_score - freq_penalty))
        return round(score, 4)

    def _analyze_motion(self, gray_frames: List[np.ndarray]) -> float:
        if len(gray_frames) < 2:
            return 0.0

        diffs = []
        for i in range(1, len(gray_frames)):
            prev_f = cv2.resize(gray_frames[i - 1], (160, 120))
            curr_f = cv2.resize(gray_frames[i], (160, 120))
            diff = cv2.absdiff(prev_f, curr_f)
            diffs.append(float(np.mean(diff)))

        avg_motion = float(np.mean(diffs))
        if avg_motion < 0.8:
            return round(avg_motion / 2.0, 4)
        return round(min(avg_motion / 5.0, 1.0), 4)

    def analyze_session(self, frames_b64: List[str]) -> Dict[str, Any]:
        gray_frames = []
        face_rois = []

        for b64 in frames_b64:
            img = self._decode_base64_image(b64)
            if img is None:
                continue
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            gray_frames.append(gray)

            faces = self.face_cascade.detectMultiScale(
                gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60)
            )
            if len(faces) > 0:
                x, y, w, h = max(faces, key=lambda r: r[2] * r[3])
                face_rois.append(gray[y : y + h, x : x + w])

        if not face_rois:
            return {
                "result": "UNCERTAIN",
                "score": 0.0,
                "metrics": {
                    "textureScore": 0.0,
                    "motionScore": 0.0,
                    "faceDetected": False,
                },
            }

        texture_scores = [self._analyze_texture(roi) for roi in face_rois]
        avg_texture = round(float(np.mean(texture_scores)), 4)
        motion_score = self._analyze_motion(gray_frames)

        final_score = round((avg_texture * 0.55) + (motion_score * 0.45), 4)

        if final_score >= 0.65 and motion_score >= 0.30:
            decision = "LIVE"
        elif final_score < 0.40 or motion_score < 0.15:
            decision = "SPOOF"
        else:
            decision = "UNCERTAIN"

        return {
            "result": decision,
            "score": final_score,
            "metrics": {
                "textureScore": avg_texture,
                "motionScore": motion_score,
                "faceDetected": True,
            },
        }
