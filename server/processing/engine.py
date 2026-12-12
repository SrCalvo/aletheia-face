import base64
import cv2
import numpy as np
from typing import List, Dict, Any, Tuple, Optional

from .onnx_detector import ONNXFaceDetector


class AletheiaEngine:
    """
    Motor de referencia Aletheia Face basado en visión por computadora (OpenCV).
    Compatible 100% con licencia MIT/Apache-2.0.
    Evolucionado a v1.0.0 con clasificación de tipo de ataque (pantalla, foto impresa, estático).
    """

    def __init__(self):
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self.face_cascade = cv2.CascadeClassifier(cascade_path)
        eye_cascade_path = cv2.data.haarcascades + "haarcascade_eye.xml"
        self.eye_cascade = cv2.CascadeClassifier(eye_cascade_path)
        self.onnx_detector = ONNXFaceDetector.from_environment()
        self.detector_backend = "onnx" if self.onnx_detector else "opencv"

    def _decode_base64_image(self, data_url: str) -> Optional[np.ndarray]:
        try:
            if "," in data_url:
                data_url = data_url.split(",", 1)[1]
            img_bytes = base64.b64decode(data_url)
            np_arr = np.frombuffer(img_bytes, np.uint8)
            return cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        except Exception:
            return None

    def _analyze_texture(self, face_roi_gray: np.ndarray) -> float:
        if face_roi_gray is None or face_roi_gray.size == 0:
            return 0.0

        lap_var = cv2.Laplacian(face_roi_gray, cv2.CV_64F).var()
        sharpness_score = min(lap_var / 150.0, 1.0)

        f = np.fft.fft2(face_roi_gray)
        fshift = np.fft.fftshift(f)
        magnitude = 20 * np.log(np.abs(fshift) + 1e-8)
        mean_freq = float(np.mean(magnitude))
        freq_penalty = 0.0 if mean_freq < 180.0 else 0.25

        score = max(0.0, min(1.0, sharpness_score - freq_penalty))
        return round(float(score), 4)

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

    def _analyze_screen_glare(self, face_roi_bgr: np.ndarray) -> float:
        """
        Analiza reflejos especulares y anomalías de saturación en espacio HSV/YCrCb
        típicas de pantallas LCD/OLED o retransmisión digital.
        """
        if face_roi_bgr is None or face_roi_bgr.size == 0:
            return 0.0

        hsv = cv2.cvtColor(face_roi_bgr, cv2.COLOR_BGR2HSV)
        s_channel = hsv[:, :, 1]
        v_channel = hsv[:, :, 2]

        # Brillo alto (V > 210) con saturación reducida (S < 50) indica reflejo de pantalla
        specular_mask = (v_channel > 210) & (s_channel < 50)
        total_pixels = float(face_roi_bgr.shape[0] * face_roi_bgr.shape[1])
        specular_ratio = float(np.sum(specular_mask)) / max(total_pixels, 1.0)

        # Varianza croma YCrCb para detectar uniformidad no natural de pantalla
        ycrcb = cv2.cvtColor(face_roi_bgr, cv2.COLOR_BGR2YCrCb)
        cr_var = float(np.var(ycrcb[:, :, 1]))
        cb_var = float(np.var(ycrcb[:, :, 2]))

        glare_score = min(specular_ratio * 12.0, 1.0)
        if cr_var < 15.0 and cb_var < 15.0:
            glare_score = max(glare_score, 0.38)

        return round(float(glare_score), 4)

    def _analyze_screen_borders(self, full_frame_gray: np.ndarray, face_box: Tuple[int, int, int, int]) -> float:
        """
        Busca bordes rectangulares fuertes (Canny + findContours) enmarcando el rostro,
        típicos de teléfonos móviles o bordes de papel/marcos sostenidos frente a la cámara.
        """
        if full_frame_gray is None or full_frame_gray.size == 0 or not face_box:
            return 0.0

        fx, fy, fw, fh = face_box
        h_img, w_img = full_frame_gray.shape
        img_area = float(h_img * w_img)

        edges = cv2.Canny(full_frame_gray, 50, 150)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        max_border_score = 0.0

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < img_area * 0.04:
                continue

            peri = cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, 0.03 * peri, True)

            if len(approx) == 4 and cv2.isContourConvex(approx):
                bx, by, bw, bh = cv2.boundingRect(approx)
                # Comprobar si el contorno engloba la región facial o está contigua
                if (bx <= fx + 30) and (by <= fy + 30) and (bx + bw >= fx + fw - 30) and (by + bh >= fy + fh - 30):
                    aspect_ratio = float(bw) / float(bh) if bh > 0 else 0.0
                    if 0.4 <= aspect_ratio <= 2.2:
                        score = min(area / (img_area * 0.65), 1.0)
                        if score > max_border_score:
                            max_border_score = score

        return round(float(max_border_score), 4)

    def _evaluate_challenges(
        self,
        challenges: List[str],
        face_boxes: List[Tuple[int, int, int, int]],
        eye_counts: List[int],
        face_frame_sizes: List[Tuple[int, int]],
    ) -> Tuple[bool, List[str]]:
        requested = set(challenges)
        supported = {"TURN_LEFT", "TURN_RIGHT", "ZOOM_IN", "BLINK"}
        completed = []
        if not face_boxes:
            return not requested, completed

        centers = [
            (x + width / 2) / max(frame_width, 1)
            for (x, _, width, _), (frame_width, _) in zip(face_boxes, face_frame_sizes)
        ]
        scales = [
            width / max(frame_width, 1)
            for (_, _, width, _), (frame_width, _) in zip(face_boxes, face_frame_sizes)
        ]
        first_scale = max(scales[0], 1e-8)
        zoom_ratio = max(scales) / first_scale

        if "TURN_LEFT" in requested and (centers[0] - min(centers)) / first_scale >= 0.12:
            completed.append("TURN_LEFT")
        if "TURN_RIGHT" in requested and (max(centers) - centers[0]) / first_scale >= 0.12:
            completed.append("TURN_RIGHT")
        if "ZOOM_IN" in requested and zoom_ratio >= 1.15:
            completed.append("ZOOM_IN")
        if "BLINK" in requested and any(
            before >= 2 and after < 2
            for before, after in zip(eye_counts, eye_counts[1:])
        ):
            completed.append("BLINK")

        completed = [challenge for challenge in challenges if challenge in completed]
        return requested.issubset(supported) and requested.issubset(completed), completed

    def analyze_session(
        self, frames_b64: List[str], challenges: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        challenges = challenges or []
        gray_frames = []
        bgr_frames = []
        face_rois_gray = []
        face_rois_bgr = []
        face_boxes = []
        face_frame_indices = []
        face_frame_sizes = []
        eye_counts = []
        frame_sizes = []
        detected_objects = []

        for b64 in frames_b64:
            img = self._decode_base64_image(b64)
            if img is None:
                continue
            bgr_frames.append(img)
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            gray_frames.append(gray)
            frame_sizes.append((img.shape[1], img.shape[0]))

            if self.onnx_detector:
                faces, objects = self.onnx_detector.detect(img)
                detected_objects.extend(objects)
            else:
                faces = self.face_cascade.detectMultiScale(
                    gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60)
                )
            if len(faces) > 0:
                max_face = max(faces, key=lambda r: r[2] * r[3])
                x, y, w, h = max_face
                face_boxes.append((x, y, w, h))
                face_frame_indices.append(len(gray_frames) - 1)
                face_frame_sizes.append((img.shape[1], img.shape[0]))
                face_rois_gray.append(gray[y : y + h, x : x + w])
                face_rois_bgr.append(img[y : y + h, x : x + w])
                eye_region = gray[y : y + int(h * 0.6), x : x + w]
                detected_eyes = self.eye_cascade.detectMultiScale(
                    eye_region, scaleFactor=1.1, minNeighbors=4, minSize=(12, 12)
                )
                eye_counts.append(len(detected_eyes))

        if not face_rois_gray:
            challenge_passed, challenges_completed = self._evaluate_challenges(
                challenges, [], [], []
            )
            return {
                "result": "UNCERTAIN",
                "attackType": "UNKNOWN",
                "score": 0.0,
                "metrics": {
                    "textureScore": 0.0,
                    "motionScore": 0.0,
                    "screenGlareScore": 0.0,
                    "borderScore": 0.0,
                    "faceDetected": False,
                    "faceInOval": False,
                    "challengePassed": challenge_passed,
                    "challengesCompleted": challenges_completed,
                    "detectorBackend": self.detector_backend,
                    "detectedObjects": detected_objects,
                },
                "reasons": ["No se detectó ningún rostro en la secuencia de imágenes."],
            }

        texture_scores = [self._analyze_texture(roi) for roi in face_rois_gray]
        glare_scores = [self._analyze_screen_glare(roi) for roi in face_rois_bgr]
        border_scores = [
            self._analyze_screen_borders(gray_frames[i], face_boxes[i])
            for i in range(len(face_boxes))
        ]

        avg_texture = round(float(np.mean(texture_scores)), 4)
        avg_glare = round(float(np.mean(glare_scores)), 4) if glare_scores else 0.0
        avg_border = round(float(np.mean(border_scores)), 4) if border_scores else 0.0
        motion_score = self._analyze_motion(gray_frames)
        in_oval = []
        for box, frame_index in zip(face_boxes, face_frame_indices):
            x, y, width, height = box
            frame_width, frame_height = frame_sizes[frame_index]
            center_x = x + width / 2
            center_y = y + height / 2
            in_oval.append(
                abs(center_x - frame_width / 2) <= frame_width * 0.12
                and abs(center_y - frame_height * 0.47) <= frame_height * 0.12
                and frame_width * 0.22 <= width <= frame_width * 0.65
                and frame_height * 0.30 <= height <= frame_height * 0.85
            )
        face_in_oval = any(in_oval)
        challenge_passed, challenges_completed = self._evaluate_challenges(
            challenges, face_boxes, eye_counts, face_frame_sizes
        )

        raw_score = (avg_texture * 0.50) + (motion_score * 0.50)

        # Penalizaciones si se detectan reflejos o bordes de pantalla
        glare_penalty = (avg_glare - 0.35) * 0.5 if avg_glare > 0.35 else 0.0
        border_penalty = (avg_border - 0.40) * 0.5 if avg_border > 0.40 else 0.0

        final_score = round(max(0.0, min(1.0, raw_score - glare_penalty - border_penalty)), 4)

        # Calibración de decisión final v0.2.0
        if final_score >= 0.78 and motion_score >= 0.35 and avg_glare <= 0.35 and avg_border <= 0.40:
            decision = "LIVE"
        elif final_score < 0.45 or motion_score < 0.15 or avg_glare > 0.35 or avg_border > 0.40 or avg_texture < 0.35:
            decision = "SPOOF"
        else:
            decision = "UNCERTAIN"

        # Clasificación de tipo de ataque (attackType)
        if decision == "LIVE":
            attack_type = "NONE"
        elif avg_glare > 0.35 or avg_border > 0.40:
            attack_type = "SCREEN_REPLAY"
        elif avg_texture < 0.35:
            attack_type = "PRINTED_PHOTO"
        elif motion_score < 0.20:
            attack_type = "STATIC_ATTACK"
        else:
            attack_type = "UNKNOWN"

        # Generación de motivos explícitos en español (reasons)
        reasons = []
        if decision == "LIVE":
            reasons.append("Verificación exitosa: Rostro real detectado con textura y movimiento consistentes.")
        else:
            if avg_glare > 0.35:
                reasons.append(f"Se detectaron reflejos de luz especulares compatibles con la pantalla de un dispositivo (Nivel: {avg_glare}).")
            if avg_border > 0.40:
                reasons.append(f"Se detectaron bordes rectangulares envolventes compatibles con un marco de pantalla o papel (Nivel: {avg_border}).")
            if avg_texture < 0.35:
                reasons.append(f"Baja definición y nitidez en la textura facial, compatible con fotografía impresa (Nivel: {avg_texture}).")
            if motion_score < 0.20:
                reasons.append(f"Falta de micro-movimiento facial natural entre fotogramas (Nivel: {motion_score}).")
            if not reasons:
                reasons.append("Puntuación general insuficiente para confirmar presencia de vida real.")

        return {
            "result": decision,
            "attackType": attack_type,
            "score": final_score,
            "metrics": {
                "textureScore": avg_texture,
                "motionScore": motion_score,
                "screenGlareScore": avg_glare,
                "borderScore": avg_border,
                "faceDetected": True,
                "faceInOval": face_in_oval,
                "challengePassed": challenge_passed,
                "challengesCompleted": challenges_completed,
                "detectorBackend": self.detector_backend,
                "detectedObjects": detected_objects,
            },
            "reasons": reasons,
        }
