"""Camera acquisition for Gesture Fighters AI.

This module provides CameraManager, a thin, safe wrapper around
cv2.VideoCapture responsible solely for opening a webcam, reading
frames, and releasing the device. It has no knowledge of hand
tracking, gestures, or game logic.
"""

import logging
from dataclasses import dataclass
from types import TracebackType
from typing import Optional

import cv2
import numpy as np

from src.camera.config import CameraConfig
from src.camera.exceptions import (
    CameraInitializationError,
    CameraNotFoundError,
    CameraNotOpenError,
)

logger = logging.getLogger(__name__)


@dataclass
class FrameResult:
    """Outcome of a single frame read attempt."""

    success: bool
    frame: Optional[np.ndarray]
    error_message: Optional[str]


class CameraManager:
    """Manages the lifecycle of a single webcam capture session."""

    def __init__(self, config: CameraConfig) -> None:
        self._config = config
        self._capture: Optional[cv2.VideoCapture] = None

    def open(self) -> None:
        logger.info(
            "Opening camera device %d", self._config.device_index
        )

        capture = self._initialize_capture()

        if not capture.isOpened():
            capture.release()
            raise CameraNotFoundError(
                f"Camera device {self._config.device_index} could not be found or accessed."
            )

        self._capture = capture

        try:
            self._apply_config()
        except Exception as exc:
            self._capture.release()
            self._capture = None
            raise CameraInitializationError(
                "Failed to initialize camera."
            ) from exc

        logger.info("Camera opened successfully.")

    def close(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None
            logger.info("Camera released.")

    def is_open(self) -> bool:
        return (
            self._capture is not None
            and self._capture.isOpened()
        )

    def read_frame(self) -> FrameResult:
        if self._capture is None:
            raise CameraNotOpenError(
                "Camera is not open."
            )

        grabbed, frame = self._capture.read()

        if not grabbed or not self._validate_frame(frame):
            logger.warning("Failed to capture frame.")
            return FrameResult(
                success=False,
                frame=None,
                error_message="Frame capture failed.",
            )

        frame = self._convert_color_space(frame)

        if self._config.flip_horizontal:
            frame = cv2.flip(frame, 1)

        return FrameResult(
            success=True,
            frame=frame,
            error_message=None,
        )

    def _initialize_capture(self) -> cv2.VideoCapture:
        return cv2.VideoCapture(self._config.device_index)

    def _apply_config(self) -> None:
        assert self._capture is not None

        self._capture.set(
            cv2.CAP_PROP_FRAME_WIDTH,
            self._config.frame_width,
        )

        self._capture.set(
            cv2.CAP_PROP_FRAME_HEIGHT,
            self._config.frame_height,
        )

        self._capture.set(
            cv2.CAP_PROP_FPS,
            self._config.fps,
        )

    def _validate_frame(
        self,
        frame: Optional[np.ndarray],
    ) -> bool:
        return frame is not None and frame.size > 0

    def _convert_color_space(
        self,
        frame: np.ndarray,
    ) -> np.ndarray:
        return cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB,
        )

    def __enter__(self) -> "CameraManager":
        self.open()
        return self

    def __exit__(
        self,
        exc_type: Optional[type[BaseException]],
        exc_value: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> None:
        self.close()