"""OpenCV overlay drawing helpers for the live webcam PiP feed."""

import cv2
import numpy as np

from src.vision.models import GESTURE_LABELS, GestureDetection, GestureType, TrackedHand

# Hand skeleton bone pairs matching MediaPipe's 21-landmark topology.
HAND_CONNECTIONS: tuple[tuple[int, int], ...] = (
    (0, 1), (1, 2), (2, 3), (3, 4),          # Thumb
    (0, 5), (5, 6), (6, 7), (7, 8),          # Index
    (5, 9), (9, 10), (10, 11), (11, 12),     # Middle
    (9, 13), (13, 14), (14, 15), (15, 16),   # Ring
    (13, 17), (17, 18), (18, 19), (19, 20),  # Pinky
    (0, 17),                                  # Palm base
)

_GESTURE_COLORS_RGB: dict[GestureType, tuple[int, int, int]] = {
    GestureType.NONE: (150, 165, 185),
    GestureType.FIST: (255, 95, 70),
    GestureType.PEACE: (255, 200, 60),
    GestureType.OPEN_PALM: (70, 210, 255),
    GestureType.POINT_LEFT: (120, 255, 150),
    GestureType.POINT_RIGHT: (120, 255, 150),
    GestureType.ROCK_ON: (210, 110, 255),
    GestureType.THUMBS_UP: (100, 240, 220),
}


def draw_hand_overlay(
    rgb_frame: np.ndarray,
    detection: GestureDetection,
    player_tag: str = "P1",
    draw_zone_divider: bool = False,
    secondary_detection: GestureDetection | None = None,
) -> np.ndarray:
    """Return a copy of `rgb_frame` annotated with hand skeletons and gesture badges."""
    annotated = rgb_frame.copy()
    height, width = annotated.shape[:2]

    if draw_zone_divider:
        mid_x = width // 2
        cv2.line(annotated, (mid_x, 0), (mid_x, height), (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(
            annotated,
            "P1 ZONE",
            (10, 22),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (80, 225, 255),
            2,
            cv2.LINE_AA,
        )
        cv2.putText(
            annotated,
            "P2 ZONE",
            (mid_x + 10, 22),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 110, 110),
            2,
            cv2.LINE_AA,
        )

    if detection.hand is not None:
        _draw_skeleton(annotated, detection.hand, _GESTURE_COLORS_RGB[detection.gesture])
        _draw_badge(annotated, detection, player_tag, align_right=False)
    else:
        _draw_badge(annotated, detection, player_tag, align_right=False)

    if secondary_detection is not None:
        if secondary_detection.hand is not None:
            _draw_skeleton(
                annotated,
                secondary_detection.hand,
                _GESTURE_COLORS_RGB[secondary_detection.gesture],
            )
        _draw_badge(annotated, secondary_detection, "P2", align_right=True)

    return annotated


def _draw_skeleton(
    canvas: np.ndarray,
    hand: TrackedHand,
    color: tuple[int, int, int],
) -> None:
    height, width = canvas.shape[:2]
    points = [
        (int(lm.x * width), int(lm.y * height))
        for lm in hand.landmarks
    ]
    for start_idx, end_idx in HAND_CONNECTIONS:
        if start_idx < len(points) and end_idx < len(points):
            cv2.line(canvas, points[start_idx], points[end_idx], (255, 255, 255), 3, cv2.LINE_AA)
            cv2.line(canvas, points[start_idx], points[end_idx], color, 2, cv2.LINE_AA)

    for idx, pt in enumerate(points):
        radius = 6 if idx in (4, 8, 12, 16, 20) else 4
        cv2.circle(canvas, pt, radius, color, -1, cv2.LINE_AA)
        cv2.circle(canvas, pt, radius, (20, 24, 34), 1, cv2.LINE_AA)


def _draw_badge(
    canvas: np.ndarray,
    detection: GestureDetection,
    player_tag: str,
    align_right: bool,
) -> None:
    height, width = canvas.shape[:2]
    color = _GESTURE_COLORS_RGB[detection.gesture]
    label = f"{player_tag}: {GESTURE_LABELS[detection.gesture]}"

    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = 0.62
    thickness = 2
    (text_w, text_h), baseline = cv2.getTextSize(label, font, scale, thickness)

    pad_x, pad_y = 10, 7
    box_w = text_w + pad_x * 2
    box_h = text_h + baseline + pad_y * 2
    x0 = width - box_w - 8 if align_right else 8
    y0 = height - box_h - 8

    overlay = canvas.copy()
    cv2.rectangle(overlay, (x0, y0), (x0 + box_w, y0 + box_h), (12, 16, 28), -1)
    cv2.addWeighted(overlay, 0.72, canvas, 0.28, 0, canvas)
    cv2.rectangle(canvas, (x0, y0), (x0 + box_w, y0 + box_h), color, 2)
    cv2.putText(
        canvas,
        label,
        (x0 + pad_x, y0 + pad_y + text_h),
        font,
        scale,
        color,
        thickness,
        cv2.LINE_AA,
    )
