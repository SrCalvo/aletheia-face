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

    def _analyze_motion(
        self,
        gray_frames: List[np.ndarray],
        face_rois: Optional[List[np.ndarray]] = None,
    ) -> float:
        motion_score, _, _ = self._analyze_motion_details(gray_frames, face_rois or [])
        return motion_score

    
    def _analyze_3d_depth_optical_flow(self, face_rois: List[np.ndarray]) -> float:
        """
        Calcula el Flujo Óptico Denso (Farneback) para validar la profundidad 3D del rostro.
        Los rostros reales 3D tienen alta varianza porque la nariz y mejillas se mueven a
        distinta velocidad por la perspectiva. Las fotos 2D tienen varianza cercana a 0.
        """
        if len(face_rois) < 2:
            return 1.0 # Asumimos buena profundidad si no hay frames suficientes para evitar falso rechazo.

        depth_scores = []
        for i in range(1, len(face_rois)):
            if face_rois[i-1].size == 0 or face_rois[i].size == 0:
                continue
            prev = cv2.resize(face_rois[i-1], (96, 96))
            curr = cv2.resize(face_rois[i], (96, 96))

            # Farneback Optical Flow
            flow = cv2.calcOpticalFlowFarneback(
                prev, curr, None, 0.5, 3, 15, 3, 5, 1.2, 0
            )

            mag, ang = cv2.cartToPolar(flow[..., 0], flow[..., 1])
            mean_mag = float(np.mean(mag))

            if mean_mag < 0.2:
                # Si hay poquísimo movimiento, ignorar la comparación para no meter ruido
                continue

            # Varianza de las magnitudes y ángulos de los vectores de movimiento
            mag_var = float(np.var(mag))
            ang_var = float(np.var(ang))

            # Normalizar score de profundidad: una varianza alta indica 3D.
            # Una hoja plana o pantalla que se mueve generará varianza ~ 0.
            score = min(mag_var * 4.0 + ang_var * 1.5, 1.0)
            depth_scores.append(score)

        if not depth_scores:
            return 1.0

        return round(float(np.mean(depth_scores)), 4)

    def _analyze_compression_and_lag(self, gray_frames: List[np.ndarray]) -> float:
        if len(gray_frames) < 2:
            return 0.0

        blockiness_scores = []
        for gray in gray_frames:
            h, w = gray.shape
            h, w = (h // 8) * 8, (w // 8) * 8
            if h == 0 or w == 0:
                continue
            roi = gray[:h, :w].astype(np.float32)

            diff_h = np.abs(roi[1:, :] - roi[:-1, :])
            diff_v = np.abs(roi[:, 1:] - roi[:, :-1])

            bound_h = np.mean(diff_h[7::8, :])
            inside_h = np.mean(diff_h[np.mod(np.arange(h-1), 8) != 7, :])

            bound_v = np.mean(diff_v[:, 7::8])
            inside_v = np.mean(diff_v[:, np.mod(np.arange(w-1), 8) != 7])

            mean_bound = (bound_h + bound_v) / 2
            mean_inside = (inside_h + inside_v) / 2

            if mean_inside > 1.0:
                blockiness = max(0.0, (mean_bound - mean_inside) / mean_inside)
                blockiness_scores.append(blockiness)

        avg_blockiness = float(np.mean(blockiness_scores)) if blockiness_scores else 0.0

        diffs = []
        for i in range(1, len(gray_frames)):
            prev_f = cv2.resize(gray_frames[i - 1], (160, 120))
            curr_f = cv2.resize(gray_frames[i], (160, 120))
            diffs.append(float(np.mean(cv2.absdiff(prev_f, curr_f))))

        lag_score = 0.0
        if len(diffs) >= 2:
            std_diff = float(np.std(diffs))
            mean_diff = float(np.mean(diffs))
            if mean_diff > 0.5:
                cv_diff = std_diff / mean_diff
                if cv_diff > 0.8:
                    lag_score = min(cv_diff - 0.8, 1.0)

        score = min(avg_blockiness * 5.0 + lag_score, 1.0)
        return round(float(score), 4)

    def _analyze_motion_details(
        self, gray_frames: List[np.ndarray], face_rois: List[np.ndarray]
    ) -> Tuple[float, float, bool]:
        if len(gray_frames) < 2:
            return 0.0, False

        diffs = []
        for i in range(1, len(gray_frames)):
            prev_f = cv2.resize(gray_frames[i - 1], (160, 120))
            curr_f = cv2.resize(gray_frames[i], (160, 120))
            diff = cv2.absdiff(prev_f, curr_f)
            diffs.append(float(np.mean(diff)))

        avg_motion = float(np.mean(diffs))
        if avg_motion < 0.8:
            global_motion = round(avg_motion / 2.0, 4)
        else:
            global_motion = round(min(avg_motion / 5.0, 1.0), 4)

        aligned_faces = []
        for face_roi in face_rois:
            if face_roi is None or face_roi.size == 0:
                continue
            aligned = cv2.resize(face_roi, (96, 96), interpolation=cv2.INTER_AREA)
            aligned_faces.append(cv2.equalizeHist(aligned))

        internal_diffs = []
        for prev_face, curr_face in zip(aligned_faces, aligned_faces[1:]):
            diff = cv2.absdiff(prev_face, curr_face)
            eye_motion = float(np.mean(diff[19:48, :]))
            mouth_motion = float(np.mean(diff[58:87, :]))
            face_motion = float(np.mean(diff))
            internal_diffs.append(
                (eye_motion + mouth_motion) * 0.35 + face_motion * 0.30
            )

        internal_face_motion = (
            float(np.mean(internal_diffs)) if internal_diffs else 0.0
        )
        rigid_motion = global_motion > 0.20 and internal_face_motion < 3.0
        if rigid_motion:
            return min(global_motion, 0.19), internal_face_motion, True
        return global_motion, internal_face_motion, False

    def _analyze_screen_glare(self, face_roi_bgr: np.ndarray) -> float:
        """
        Analiza reflejos especulares y anomalías de saturación en espacio HSV/YCrCb
        típicas de pantallas LCD/OLED o retransmisión digital.
        """
        if face_roi_bgr is None or face_roi_bgr.size == 0:
            return 0.0

        height, width = face_roi_bgr.shape[:2]
        hsv = cv2.cvtColor(face_roi_bgr, cv2.COLOR_BGR2HSV)
        s_channel = hsv[:, :, 1]
        v_channel = hsv[:, :, 2]

        # Los reflejos de gafas suelen concentrarse entre los ojos.
        specular_mask = (v_channel > 210) & (s_channel < 50)
        specular_mask[int(height * 0.20) : int(height * 0.50), :] = False
        total_pixels = float(height * width)
        specular_ratio = float(np.sum(specular_mask)) / max(total_pixels, 1.0)
        specular_score = min(specular_ratio * 4.0, 1.0)

        ycrcb = cv2.cvtColor(face_roi_bgr, cv2.COLOR_BGR2YCrCb)
        cr = ycrcb[:, :, 1]
        cb = ycrcb[:, :, 2]
        skin_chroma = (cr >= 133) & (cr <= 173) & (cb >= 77) & (cb <= 127)
        skin_ratio = float(np.mean(skin_chroma))
        chroma_anomaly = float(np.clip((0.65 - skin_ratio) / 0.55, 0.0, 1.0))

        luminance = cv2.resize(
            ycrcb[:, :, 0], (64, 64), interpolation=cv2.INTER_AREA
        ).astype(np.float32)
        luminance -= float(np.mean(luminance))
        spectrum = np.fft.fftshift(np.fft.fft2(luminance))
        magnitude = np.abs(spectrum)
        yy, xx = np.ogrid[:64, :64]
        radius = np.sqrt((xx - 32) ** 2 + (yy - 32) ** 2)
        high_frequency = radius >= 16
        high_energy = float(np.sum(magnitude[high_frequency] ** 2))
        total_energy = float(np.sum(magnitude**2))
        high_frequency_ratio = high_energy / max(total_energy, 1e-8)
        peak_ratio = float(np.max(magnitude[high_frequency])) / max(
            float(np.mean(magnitude[high_frequency])), 1e-8
        )
        frequency_score = 0.6 * float(
            np.clip((high_frequency_ratio - 0.20) / 0.35, 0.0, 1.0)
        ) + 0.4 * float(np.clip((peak_ratio - 8.0) / 12.0, 0.0, 1.0))

        glare_score = (
            0.12 * specular_score
            + 0.38 * chroma_anomaly
            + 0.50 * frequency_score
        )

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
        face_area = float(fw * fh)

        edges = cv2.Canny(full_frame_gray, 50, 150)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        max_border_score = 0.0

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < max(img_area * 0.002, face_area * 0.08):
                continue

            peri = cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, 0.03 * peri, True)

            if len(approx) == 4 and cv2.isContourConvex(approx):
                bx, by, bw, bh = cv2.boundingRect(approx)
                margin_x = max(4, int(fw * 0.05))
                margin_y = max(4, int(fh * 0.05))
                if (
                    bx <= fx + margin_x
                    and by <= fy + margin_y
                    and bx + bw >= fx + fw - margin_x
                    and by + bh >= fy + fh - margin_y
                    and bw >= fw * 1.05
                    and bh >= fh * 1.05
                ):
                    aspect_ratio = float(bw) / float(bh) if bh > 0 else 0.0
                    if 0.4 <= aspect_ratio <= 2.2:
                        score = min(
                            max(
                                area / (img_area * 0.65),
                                area / max(face_area * 2.8, 1.0),
                            ),
                            1.0,
                        )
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
        motion_score, internal_face_motion, rigid_motion = self._analyze_motion_details(
            gray_frames, face_rois_gray
        )
        compression_artifact_score = self._analyze_compression_and_lag(gray_frames)
        depth_variance_score = self._analyze_3d_depth_optical_flow(face_rois_gray)

        face_area_ratios = [
            (w * h) / (frame_w * frame_h)
            for (x, y, w, h), (frame_w, frame_h) in zip(face_boxes, face_frame_sizes)
        ]
        avg_face_area_ratio = round(float(np.mean(face_area_ratios)), 4) if face_area_ratios else 0.0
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

        video_call = compression_artifact_score > 0.60
        failed_challenge = bool(challenges and not challenge_passed)
        miniature = avg_face_area_ratio < 0.08 and avg_border > 0.15
        flat_2d_attack = depth_variance_score < 0.05 and motion_score > 0.25

        # Calibración de decisión final
        if final_score >= 0.78 and motion_score >= 0.35 and avg_glare <= 0.35 and avg_border <= 0.40 and not video_call and not failed_challenge and not miniature and not flat_2d_attack:
            decision = "LIVE"
        elif final_score < 0.45 or motion_score < 0.15 or avg_glare > 0.35 or avg_border > 0.40 or avg_texture < 0.35 or video_call or failed_challenge or miniature or flat_2d_attack:
            decision = "SPOOF"
        else:
            decision = "UNCERTAIN"

        screen_replay = avg_glare > 0.60 or (
            avg_glare > 0.42 and avg_border > 0.35
        )

        if decision == "LIVE":
            attack_type = "NONE"
        elif video_call or failed_challenge:
            attack_type = "VIDEO_CALL_OR_RECORDING"
        elif miniature:
            attack_type = "MINIATURE_OR_KEYCHAIN"
        elif flat_2d_attack:
            attack_type = "PRINTED_PHOTO"
        elif rigid_motion:
            attack_type = "PRINTED_PHOTO"
        elif screen_replay:
            attack_type = "SCREEN_REPLAY"
        elif avg_texture < 0.35:
            attack_type = "PRINTED_PHOTO"
        elif motion_score < 0.20:
            attack_type = "STATIC_ATTACK"
        else:
            attack_type = "UNKNOWN"

        reasons = []
        if decision == "LIVE":
            reasons.append("Verificación exitosa: Rostro real detectado con textura y movimiento consistentes.")
        else:
            if failed_challenge:
                reasons.append("El usuario no respondió correctamente a los retos activos (posible videollamada o grabación).")
            if video_call:
                reasons.append(f"Se detectaron artefactos de compresión o lag característicos de un video grabado o videollamada (Nivel: {compression_artifact_score}).")
            if flat_2d_attack:
                reasons.append(f"El análisis de flujo óptico y geometría indica un objeto 2D completamente plano sin profundidad espacial (Flujo: {depth_variance_score}).")
            if miniature:
                reasons.append(f"El rostro detectado es anormalmente pequeño con bordes duros, posible llavero o miniatura (Proporción: {avg_face_area_ratio}).")
            if screen_replay:
                reasons.append(f"Se detectaron reflejos de luz especulares compatibles con la pantalla de un dispositivo (Nivel: {avg_glare}).")
            if rigid_motion:
                reasons.append("Se detectó movimiento rígido (posible fotografía impresa o credencial en movimiento).")
            if avg_border > 0.40 and not miniature and not flat_2d_attack:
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
                "rigidMotionScore": round(float(internal_face_motion), 4),
                "compressionArtifactScore": compression_artifact_score,
                "depthVarianceScore": depth_variance_score,
                "faceAreaRatio": avg_face_area_ratio,
                "faceDetected": True,
                "faceInOval": face_in_oval,
                "challengePassed": challenge_passed,
                "challengesCompleted": challenges_completed,
                "detectorBackend": self.detector_backend,
                "detectedObjects": detected_objects,
            },
            "reasons": reasons,
        }
