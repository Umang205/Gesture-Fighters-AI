"""Data models for hand tracking and gesture classification."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class GestureType(str, Enum):
    """Recognized hand gestures for combat control."""

    NONE = "NONE"
    FIST = "FIST"
    PEACE = "PEACE"
    OPEN_PALM = "OPEN_PALM"
    POINT_LEFT = "POINT_LEFT"
    POINT_RIGHT = "POINT_RIGHT"
    ROCK_ON = "ROCK_ON"
    THUMBS_UP = "THUMBS_UP"


GESTURE_LABELS: dict[GestureType, str] = {
    GestureType.NONE: "IDLE",
    GestureType.FIST: "PUNCH",
    GestureType.PEACE: "KICK",
    GestureType.OPEN_PALM: "BLOCK",
    GestureType.POINT_LEFT: "MOVE LEFT",
    GestureType.POINT_RIGHT: "MOVE RIGHT",
    GestureType.ROCK_ON: "SPECIAL",
    GestureType.THUMBS_UP: "JUMP",
}


@dataclass(frozen=True)
class NormalizedPoint:
    """Single 3D landmark in normalized image coordinates ([0, 1] x [0, 1])."""

    x: float
    y: float
    z: float = 0.0


@dataclass(frozen=True)
class TrackedHand:
    """Detected hand with 21 MediaPipe landmarks and metadata."""

    landmarks: tuple[NormalizedPoint, ...]
    handedness: str = "Unknown"
    confidence: float = 0.0

    @property
    def center_x(self) -> float:
        """Approximate horizontal center using wrist and middle MCP."""
        if len(self.landmarks) <= 9:
            return 0.5
        return (self.landmarks[0].x + self.landmarks[9].x) * 0.5

    @property
    def center_y(self) -> float:
        """Approximate vertical center using wrist and middle MCP."""
        if len(self.landmarks) <= 9:
            return 0.5
        return (self.landmarks[0].y + self.landmarks[9].y) * 0.5


@dataclass(frozen=True)
class GestureDetection:
    """Classification outcome for a single tracked hand."""

    gesture: GestureType
    confidence: float
    hand: Optional[TrackedHand]
    is_new_trigger: bool = False
    hand_center_x: float = 0.5
    hand_center_y: float = 0.5
