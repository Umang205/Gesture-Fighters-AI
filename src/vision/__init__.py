"""Hand tracking, gesture classification, and webcam overlay utilities."""

from src.vision.exceptions import HandTrackerError, ModelNotFoundError, VisionError
from src.vision.gesture_classifier import GestureClassifier, classify_landmarks
from src.vision.hand_tracker import HandTracker
from src.vision.models import (
    GESTURE_LABELS,
    GestureDetection,
    GestureType,
    NormalizedPoint,
    TrackedHand,
)
from src.vision.overlay import HAND_CONNECTIONS, draw_hand_overlay

__all__ = [
    "GESTURE_LABELS",
    "GestureClassifier",
    "GestureDetection",
    "GestureType",
    "HAND_CONNECTIONS",
    "HandTracker",
    "HandTrackerError",
    "ModelNotFoundError",
    "NormalizedPoint",
    "TrackedHand",
    "VisionError",
    "classify_landmarks",
    "draw_hand_overlay",
]
