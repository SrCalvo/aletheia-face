import numpy as np
import cv2
import pytest
from processing.engine import AletheiaEngine


@pytest.fixture
def engine():
    return AletheiaEngine()


def test_analyze_texture_empty_or_none(engine):
    assert engine._analyze_texture(None) == 0.0
    assert engine._analyze_texture(np.array([], dtype=np.uint8)) == 0.0


def test_analyze_texture_sharp_vs_blurry(engine):
    # Generar imagen sintética con gradiente nítido (alta frecuencia de bordes)
    sharp_roi = np.zeros((100, 100), dtype=np.uint8)
    for i in range(100):
        if (i // 5) % 2 == 0:
            sharp_roi[:, i] = 255

    # Generar versión desenfocada
    blurry_roi = cv2.GaussianBlur(sharp_roi, (15, 15), 0)

    sharp_score = engine._analyze_texture(sharp_roi)
    blurry_score = engine._analyze_texture(blurry_roi)

    assert sharp_score >= blurry_score


def test_analyze_motion_static_vs_moving(engine):
    # Dos marcos idénticos (sin movimiento)
    f1 = np.full((120, 160), 128, dtype=np.uint8)
    f2 = np.full((120, 160), 128, dtype=np.uint8)
    static_motion = engine._analyze_motion([f1, f2])

    # Dos marcos con cambio de intensidad (movimiento sintético)
    f3 = np.full((120, 160), 220, dtype=np.uint8)
    moving_motion = engine._analyze_motion([f1, f3])

    assert moving_motion > static_motion


def test_analyze_screen_glare(engine):
    # ROI normal en BGR
    normal_roi = np.full((100, 100, 3), (120, 140, 160), dtype=np.uint8)
    normal_glare = engine._analyze_screen_glare(normal_roi)

    # ROI con destello brillante (V alto, S bajo en HSV: BGR alto casi blanco especular)
    specular_roi = np.full((100, 100, 3), (250, 250, 250), dtype=np.uint8)
    specular_glare = engine._analyze_screen_glare(specular_roi)

    assert specular_glare >= normal_glare


def test_evaluate_challenges(engine):
    # Probar evaluación de reto TURN_LEFT y BLINK
    face_boxes = [(100, 50, 80, 80), (60, 50, 80, 80)]  # Desplazamiento a la izquierda
    eye_counts = [2, 0]  # Parpadeo (ojos abiertos -> ojos cerrados)
    frame_sizes = [(320, 240), (320, 240)]

    passed, completed = engine._evaluate_challenges(
        ["TURN_LEFT", "BLINK"], face_boxes, eye_counts, frame_sizes
    )
    assert "TURN_LEFT" in completed
    assert "BLINK" in completed
    assert passed is True
