"""Camera acquisition module for Gesture Fighters AI."""

from src.camera.camera_manager import CameraManager, FrameResult
from src.camera.config import CameraConfig
from src.camera.exceptions import (
    CameraError,
    CameraInitializationError,
    CameraNotFoundError,
    CameraNotOpenError,
)

__all__ = [
    "CameraConfig",
    "CameraError",
    "CameraInitializationError",
    "CameraManager",
    "CameraNotFoundError",
    "CameraNotOpenError",
    "FrameResult",
]
