"""Configuration objects for the camera module.

This module defines the data used to describe how a camera device
should be opened and operated. It intentionally contains no behavior
and no dependency on OpenCV, keeping configuration fully decoupled
from camera hardware access logic.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CameraConfig:
    """Immutable configuration for a single camera capture session.

    Attributes:
        device_index: Index of the physical camera device to open.
            0 typically refers to the default/built-in webcam.
        frame_width: Requested capture frame width, in pixels. The
            underlying driver may not honor this exactly.
        frame_height: Requested capture frame height, in pixels. The
            underlying driver may not honor this exactly.
        fps: Requested capture frame rate, in frames per second. The
            underlying driver may not honor this exactly.
        flip_horizontal: Whether captured frames should be mirrored
            horizontally. Enabled by default so players see themselves
            mirrored, as in a standard webcam preview.
    """

    device_index: int = 0
    frame_width: int = 640
    frame_height: int = 480
    fps: int = 30
    flip_horizontal: bool = True