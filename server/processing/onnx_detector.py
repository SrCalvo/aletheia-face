import json
import logging
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import onnxruntime as ort


logger = logging.getLogger(__name__)


class ONNXFaceDetector:
    """Optional ONNX face detector for YOLO-style and YuNet models."""

    confidence_threshold = 0.25
    nms_threshold = 0.45
    screen_labels = {
        "cell phone",
        "cellphone",
        "mobile phone",
        "phone",
        "screen",
        "display",
        "monitor",
        "tv",
        "television",
        "laptop",
    }

    @classmethod
    def from_environment(cls) -> Optional["ONNXFaceDetector"]:
        server_dir = Path(__file__).resolve().parents[1]
        configured_path = os.environ.get("ALETHEIA_ONNX_MODEL")
        if configured_path:
            model_path = Path(configured_path)
            if not model_path.is_absolute():
                model_path = server_dir / model_path
            model_path = model_path.resolve()
            if not model_path.is_file() or model_path.suffix.lower() != ".onnx":
                logger.warning("Configured ONNX model does not exist: %s", model_path)
                return None
        else:
            models_dir = server_dir / "models"
            candidates = sorted(models_dir.glob("*.onnx")) if models_dir.is_dir() else []
            if not candidates:
                return None
            model_path = candidates[0]
            if len(candidates) > 1:
                logger.warning(
                    "Multiple ONNX models found; selecting %s. Set ALETHEIA_ONNX_MODEL to choose another.",
                    model_path,
                )

        return cls(model_path)

    def __init__(self, model_path: Path):
        self.model_path = model_path
        self.session = ort.InferenceSession(
            str(model_path), providers=["CPUExecutionProvider"]
        )
        inputs = self.session.get_inputs()
        if len(inputs) != 1 or len(inputs[0].shape) != 4:
            raise ValueError("ONNX detector must have one rank-4 image input.")

        self.input_name = inputs[0].name
        shape = inputs[0].shape
        if shape[1] == 3:
            self.input_layout = "NCHW"
            height_dim, width_dim = shape[2], shape[3]
        elif shape[3] == 3:
            self.input_layout = "NHWC"
            height_dim, width_dim = shape[1], shape[2]
        else:
            raise ValueError("ONNX detector input must have three color channels.")

        self.input_height = height_dim if isinstance(height_dim, int) else 640
        self.input_width = width_dim if isinstance(width_dim, int) else 640
        self.output_names = [output.name for output in self.session.get_outputs()]
        self.class_names = self._load_class_names()
        output_names = " ".join(self.output_names).lower()
        self.model_family = (
            "yunet"
            if "yunet" in model_path.stem.lower()
            or re.search(r"(cls|obj|bbox)_8", output_names)
            else "yolo"
        )

    def _load_class_names(self) -> Dict[int, str]:
        configured_names = os.environ.get("ALETHEIA_ONNX_CLASSES")
        if configured_names:
            return {
                index: name.strip()
                for index, name in enumerate(configured_names.split(","))
                if name.strip()
            }

        metadata = self.session.get_modelmeta().custom_metadata_map
        raw_names = metadata.get("names")
        if not raw_names:
            return {}
        try:
            names = json.loads(raw_names)
        except json.JSONDecodeError:
            logger.warning("Ignoring unrecognized ONNX class-name metadata.")
            return {}
        if isinstance(names, dict):
            return {int(index): str(name) for index, name in names.items()}
        if isinstance(names, list):
            return {index: str(name) for index, name in enumerate(names)}
        return {}

    def _prepare_input(
        self, frame: np.ndarray
    ) -> Tuple[np.ndarray, float, float, float, float]:
        frame_height, frame_width = frame.shape[:2]
        if self.model_family == "yunet":
            resized = cv2.resize(frame, (self.input_width, self.input_height))
            blob = cv2.dnn.blobFromImage(
                resized,
                1.0,
                (self.input_width, self.input_height),
                (104, 117, 123),
                swapRB=False,
                crop=False,
            )
            scale_x = self.input_width / frame_width
            scale_y = self.input_height / frame_height
            pad_x = pad_y = 0.0
        else:
            scale = min(
                self.input_width / frame_width, self.input_height / frame_height
            )
            resized_width = max(1, int(round(frame_width * scale)))
            resized_height = max(1, int(round(frame_height * scale)))
            resized = cv2.resize(frame, (resized_width, resized_height))
            pad_x = (self.input_width - resized_width) // 2
            pad_y = (self.input_height - resized_height) // 2
            letterboxed = np.full(
                (self.input_height, self.input_width, 3), 114, dtype=np.uint8
            )
            letterboxed[
                pad_y : pad_y + resized_height,
                pad_x : pad_x + resized_width,
            ] = resized
            resized = cv2.cvtColor(letterboxed, cv2.COLOR_BGR2RGB)
            blob = resized.astype(np.float32) / 255.0
            blob = blob.transpose(2, 0, 1)[None, ...]
            scale_x = scale_y = scale

        if self.input_layout == "NHWC":
            blob = blob.transpose(0, 2, 3, 1)
        return blob.astype(np.float32), scale_x, scale_y, float(pad_x), float(pad_y)

    def detect(
        self, frame: np.ndarray
    ) -> Tuple[List[Tuple[int, int, int, int]], List[dict]]:
        blob, scale_x, scale_y, pad_x, pad_y = self._prepare_input(frame)
        outputs = self.session.run(None, {self.input_name: blob})
        if self.model_family == "yunet":
            candidates = self._decode_yunet_heads(
                outputs, frame.shape[1], frame.shape[0], scale_x, scale_y
            )
            if candidates is not None:
                return self._suppress(candidates)
        candidates = self._decode_rows(
            outputs[0],
            frame.shape[1],
            frame.shape[0],
            scale_x,
            scale_y,
            pad_x,
            pad_y,
        )
        return self._suppress(candidates)

    def _decode_yunet_heads(
        self,
        outputs: List[np.ndarray],
        frame_width: int,
        frame_height: int,
        scale_x: float,
        scale_y: float,
    ) -> Optional[List[Tuple[str, float, Tuple[int, int, int, int]]]]:
        named_outputs = {
            name.lower(): np.asarray(output)
            for name, output in zip(self.output_names, outputs)
        }
        heads = {}
        for name, output in named_outputs.items():
            match = re.search(r"(cls|obj|bbox)_(8|16|32)", name)
            if match:
                heads[(match.group(1), int(match.group(2)))] = output
        if not all((kind, stride) in heads for kind in ("cls", "obj", "bbox") for stride in (8, 16, 32)):
            return None

        candidates = []
        for stride in (8, 16, 32):
            grid_width = self.input_width // stride
            grid_height = self.input_height // stride
            scores = heads[("cls", stride)].reshape(-1)
            objectness = heads[("obj", stride)].reshape(-1)
            boxes = heads[("bbox", stride)].reshape(-1, 4)
            expected = grid_width * grid_height
            if len(scores) != expected or len(objectness) != expected or len(boxes) != expected:
                raise ValueError(f"Unexpected YuNet output dimensions for stride {stride}.")

            for index, (class_score, object_score, prediction) in enumerate(
                zip(scores, objectness, boxes)
            ):
                confidence = float(np.sqrt(max(class_score, 0.0) * max(object_score, 0.0)))
                if confidence < self.confidence_threshold:
                    continue
                anchor_x = index % grid_width
                anchor_y = index // grid_width
                center_x = (anchor_x - float(prediction[0])) * stride
                center_y = (anchor_y - float(prediction[1])) * stride
                width = np.exp(np.clip(prediction[2], -10, 10)) * stride
                height = np.exp(np.clip(prediction[3], -10, 10)) * stride
                box = self._map_box(
                    center_x - width / 2,
                    center_y - height / 2,
                    center_x + width / 2,
                    center_y + height / 2,
                    frame_width,
                    frame_height,
                    scale_x,
                    scale_y,
                    0.0,
                    0.0,
                )
                if box:
                    candidates.append(("face", confidence, box))
        return candidates

    def _decode_rows(
        self,
        output: np.ndarray,
        frame_width: int,
        frame_height: int,
        scale_x: float,
        scale_y: float,
        pad_x: float,
        pad_y: float,
    ) -> List[Tuple[str, float, Tuple[int, int, int, int]]]:
        rows = np.squeeze(np.asarray(output))
        if rows.ndim == 1:
            rows = rows[None, :]
        if rows.ndim != 2:
            raise ValueError(f"Unsupported ONNX detection output shape: {output.shape}")
        if rows.shape[0] <= 256 and rows.shape[1] > 256:
            rows = rows.T

        candidates = []
        for row in rows:
            if len(row) < 5:
                continue
            if self.model_family == "yunet" and len(row) >= 15:
                confidence = float(row[14])
                class_id = 0
                coords = row[:4]
                xyxy = False
            elif len(row) == 15 and (
                "face" in self.model_path.stem.lower() or not self.class_names
            ):
                confidence = float(row[4])
                class_id = 0
                coords = row[:4]
                xyxy = False
            elif self._is_postprocessed_yolo_row(row):
                confidence = float(row[4])
                class_id = int(round(float(row[5])))
                coords = row[:4]
                xyxy = True
            else:
                coords = row[:4]
                xyxy = False
                if len(row) == 5:
                    confidence, class_id = float(row[4]), 0
                elif len(row) > 6 and "yolov5" in self.model_path.stem.lower():
                    class_scores = row[5:]
                    class_id = int(np.argmax(class_scores))
                    confidence = float(row[4]) * float(class_scores[class_id])
                else:
                    class_scores = row[4:]
                    class_id = int(np.argmax(class_scores))
                    confidence = float(class_scores[class_id])

            if confidence < self.confidence_threshold:
                continue
            label = self._label_for_class(class_id)
            if label != "face" and label not in self.screen_labels:
                continue

            x1, y1, x2, y2 = map(float, coords)
            if max(abs(x1), abs(y1), abs(x2), abs(y2)) <= 1.5:
                x1 *= self.input_width
                x2 *= self.input_width
                y1 *= self.input_height
                y2 *= self.input_height
            if not xyxy:
                center_x, center_y, width, height = x1, y1, x2, y2
                x1, y1 = center_x - width / 2, center_y - height / 2
                x2, y2 = center_x + width / 2, center_y + height / 2

            box = self._map_box(
                x1,
                y1,
                x2,
                y2,
                frame_width,
                frame_height,
                scale_x,
                scale_y,
                pad_x,
                pad_y,
            )
            if box:
                candidates.append((label, confidence, box))
        return candidates

    @staticmethod
    def _is_postprocessed_yolo_row(row: np.ndarray) -> bool:
        if len(row) != 6:
            return False
        class_id = float(row[5])
        return (
            0.0 <= float(row[4]) <= 1.0
            and abs(class_id - round(class_id)) < 1e-4
            and float(row[2]) > float(row[0])
            and float(row[3]) > float(row[1])
        )

    def _label_for_class(self, class_id: int) -> str:
        if class_id in self.class_names:
            return self.class_names[class_id].strip().lower()
        if not self.class_names and class_id == 0:
            return "face"
        return f"class_{class_id}"

    @staticmethod
    def _map_box(
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        frame_width: int,
        frame_height: int,
        scale_x: float,
        scale_y: float,
        pad_x: float,
        pad_y: float,
    ) -> Optional[Tuple[int, int, int, int]]:
        left = max(0, min(frame_width, int(round((x1 - pad_x) / scale_x))))
        top = max(0, min(frame_height, int(round((y1 - pad_y) / scale_y))))
        right = max(0, min(frame_width, int(round((x2 - pad_x) / scale_x))))
        bottom = max(0, min(frame_height, int(round((y2 - pad_y) / scale_y))))
        if right <= left or bottom <= top:
            return None
        return left, top, right - left, bottom - top

    def _suppress(
        self, candidates: List[Tuple[str, float, Tuple[int, int, int, int]]]
    ) -> Tuple[List[Tuple[int, int, int, int]], List[dict]]:
        faces = []
        objects = []
        labels = {candidate[0] for candidate in candidates}
        for label in labels:
            matching = [candidate for candidate in candidates if candidate[0] == label]
            boxes = [list(candidate[2]) for candidate in matching]
            scores = [candidate[1] for candidate in matching]
            indices = cv2.dnn.NMSBoxes(
                boxes, scores, self.confidence_threshold, self.nms_threshold
            )
            for index in np.asarray(indices).reshape(-1):
                _, confidence, box = matching[int(index)]
                if label == "face":
                    faces.append(box)
                else:
                    objects.append(
                        {
                            "label": label,
                            "confidence": round(float(confidence), 4),
                            "box": list(box),
                        }
                    )
        return faces, objects
