"""MediaPipe Tasks HandLandmarker wrapper for real-time webcam frames."""

import logging
from pathlib import Path
from types import TracebackType
from typing import Optional

import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision
import numpy as np

from src.utils.paths import default_hand_landmarker_path
from src.vision.exceptions import HandTrackerError, ModelNotFoundError
from src.vision.models import NormalizedPoint, TrackedHand

logger = logging.getLogger(__name__)


class HandTracker:
    """Detects up to `num_hands` hands and returns normalized 21-point landmarks.

    Uses the modern MediaPipe Tasks Vision API (`HandLandmarker`), compatible
    with MediaPipe 0.10.35+ where `mp.solutions` is no longer present.
    """

    def __init__(
        self,
        model_path: Optional[Path] = None,
        num_hands: int = 2,
        min_detection_confidence: float = 0.55,
        min_presence_confidence: float = 0.55,
        min_tracking_confidence: float = 0.50,
    ) -> None:
        self._model_path = Path(model_path) if model_path else default_hand_landmarker_path()
        self._num_hands = num_hands
        self._min_detection_confidence = min_detection_confidence
        self._min_presence_confidence = min_presence_confidence
        self._min_tracking_confidence = min_tracking_confidence
        self._landmarker: Optional[mp_vision.HandLandmarker] = None
        self._last_timestamp_ms: int = 0

    def open(self) -> None:
        """Load the MediaPipe model and initialize the landmarker."""
        if not self._model_path.is_file():
            raise ModelNotFoundError(
                f"Hand landmarker model not found at '{self._model_path}'."
            )

        try:
            base_options = mp_python.BaseOptions(
                model_asset_path=str(self._model_path),
            )
            options = mp_vision.HandLandmarkerOptions(
                base_options=base_options,
                running_mode=mp_vision.RunningMode.VIDEO,
                num_hands=self._num_hands,
                min_hand_detection_confidence=self._min_detection_confidence,
                min_hand_presence_confidence=self._min_presence_confidence,
                min_tracking_confidence=self._min_tracking_confidence,
            )
            self._landmarker = mp_vision.HandLandmarker.create_from_options(options)
            self._last_timestamp_ms = 0
            logger.info("HandTracker initialized with model %s", self._model_path)
        except Exception as exc:
            self._landmarker = None
            raise HandTrackerError(f"Failed to initialize HandLandmarker: {exc}") from exc

    def close(self) -> None:
        """Release underlying MediaPipe resources."""
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None
            logger.info("HandTracker closed.")

    def is_open(self) -> bool:
        """Return True when the landmarker is initialized."""
        return self._landmarker is not None

    def detect(self, rgb_frame: np.ndarray, timestamp_ms: int) -> list[TrackedHand]:
        """Run hand landmark detection on an RGB uint8 frame.

        Args:
            rgb_frame: HxWx3 RGB numpy array (as produced by CameraManager).
            timestamp_ms: Strictly increasing timestamp in milliseconds.
        """
        if self._landmarker is None:
            raise HandTrackerError("HandTracker is not open.")

        if timestamp_ms <= self._last_timestamp_ms:
            timestamp_ms = self._last_timestamp_ms + 1
        self._last_timestamp_ms = timestamp_ms

        contiguous = np.ascontiguousarray(rgb_frame)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=contiguous)

        try:
            result = self._landmarker.detect_for_video(mp_image, timestamp_ms)
        except Exception as exc:
            logger.warning("Hand detection error: %s", exc)
            return []

        hands: list[TrackedHand] = []
        for idx, hand_lms in enumerate(result.hand_landmarks):
            points = tuple(
                NormalizedPoint(x=float(lm.x), y=float(lm.y), z=float(lm.z))
                for lm in hand_lms
            )
            label = "Unknown"
            score = 0.0
            if idx < len(result.handedness) and result.handedness[idx]:
                category = result.handedness[idx][0]
                label = category.category_name or "Unknown"
                score = float(category.score or 0.0)
            hands.append(TrackedHand(landmarks=points, handedness=label, confidence=score))

        # Stable left-to-right ordering simplifies optional 2-hand assignment.
        hands.sort(key=lambda h: h.center_x)
        return hands

    def __enter__(self) -> "HandTracker":
        self.open()
        return self

    def __exit__(
        self,
        exc_type: Optional[type[BaseException]],
        exc_value: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> None:
        self.close()
