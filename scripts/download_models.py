from pathlib import Path
from urllib.request import urlopen


MODEL_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/"
    "face_detection_yunet_2023mar.onnx"
)
MODEL_PATH = (
    Path(__file__).resolve().parents[1]
    / "server"
    / "models"
    / "face_detection_yunet_2023mar.onnx"
)


def main() -> None:
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    if MODEL_PATH.is_file() and MODEL_PATH.stat().st_size > 0:
        print(f"YuNet model already exists: {MODEL_PATH}")
        return

    temporary_path = MODEL_PATH.with_suffix(".onnx.part")
    try:
        with urlopen(MODEL_URL, timeout=60) as response:
            with temporary_path.open("wb") as model_file:
                while chunk := response.read(1024 * 1024):
                    model_file.write(chunk)
        temporary_path.replace(MODEL_PATH)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise

    print(f"Downloaded YuNet model to: {MODEL_PATH}")


if __name__ == "__main__":
    main()
