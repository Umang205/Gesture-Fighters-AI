"""Scale-invariant geometric hand gesture classifier with smoothing.

Classifies a 21-point MediaPipe hand landmark tuple into a GestureType using
distance ratios relative to palm size. This avoids brittle pixel thresholds
and works regardless of distance from the webcam or left/right handedness.
"""

from collections import Counter, deque
import math
from typing import Optional

from src.vision.models import GestureDetection, GestureType, NormalizedPoint, TrackedHand

# Standard MediaPipe hand landmark indices.
WRIST = 0
THUMB_CMC, THUMB_MCP, THUMB_IP, THUMB_TIP = 1, 2, 3, 4
INDEX_MCP, INDEX_PIP, INDEX_DIP, INDEX_TIP = 5, 6, 7, 8
MIDDLE_MCP, MIDDLE_PIP, MIDDLE_DIP, MIDDLE_TIP = 9, 10, 11, 12
RING_MCP, RING_PIP, RING_DIP, RING_TIP = 13, 14, 15, 16
PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP = 17, 18, 19, 20

_EXPECTED_LANDMARKS = 21


def _dist2d(a: NormalizedPoint, b: NormalizedPoint) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def _finger_extended(
    landmarks: tuple[NormalizedPoint, ...],
    mcp_idx: int,
    pip_idx: int,
    tip_idx: int,
    extension_margin: float = 1.08,
) -> bool:
    """Return True when a non-thumb finger is extended relative to the wrist."""
    wrist = landmarks[WRIST]
    tip_dist = _dist2d(wrist, landmarks[tip_idx])
    pip_dist = _dist2d(wrist, landmarks[pip_idx])
    mcp_dist = _dist2d(wrist, landmarks[mcp_idx])
    return tip_dist > pip_dist * extension_margin and tip_dist > mcp_dist * 1.25


def _thumb_extended_up(
    landmarks: tuple[NormalizedPoint, ...],
    palm_size: float,
) -> bool:
    """Return True when the thumb points clearly upward relative to the palm."""
    if palm_size <= 1e-6:
        return False
    thumb_tip = landmarks[THUMB_TIP]
    thumb_ip = landmarks[THUMB_IP]
    thumb_mcp = landmarks[THUMB_MCP]
    index_mcp = landmarks[INDEX_MCP]

    # Smaller y is higher in image coordinates.
    vertical_rise = thumb_mcp.y - thumb_tip.y
    above_ip = thumb_tip.y < thumb_ip.y
    above_index_knuckle = thumb_tip.y < index_mcp.y - palm_size * 0.15
    length_ok = _dist2d(thumb_tip, thumb_mcp) > palm_size * 0.45
    return vertical_rise > palm_size * 0.35 and above_ip and above_index_knuckle and length_ok


def classify_landmarks(
    landmarks: tuple[NormalizedPoint, ...],
) -> tuple[GestureType, float]:
    """Classify a single 21-landmark hand without temporal smoothing.

    Returns:
        (gesture, confidence) where confidence is in [0.0, 1.0].
    """
    if len(landmarks) != _EXPECTED_LANDMARKS:
        return GestureType.NONE, 0.0

    palm_size = _dist2d(landmarks[WRIST], landmarks[MIDDLE_MCP])
    if palm_size <= 1e-5:
        return GestureType.NONE, 0.0

    index_ext = _finger_extended(landmarks, INDEX_MCP, INDEX_PIP, INDEX_TIP)
    middle_ext = _finger_extended(landmarks, MIDDLE_MCP, MIDDLE_PIP, MIDDLE_TIP)
    ring_ext = _finger_extended(landmarks, RING_MCP, RING_PIP, RING_TIP)
    pinky_ext = _finger_extended(landmarks, PINKY_MCP, PINKY_PIP, PINKY_TIP)
    thumb_up = _thumb_extended_up(landmarks, palm_size)

    # 1. Open palm: all four main fingers clearly extended.
    if index_ext and middle_ext and ring_ext and pinky_ext:
        return GestureType.OPEN_PALM, 0.95

    # 2. Rock-on / horns: index + pinky extended, middle + ring curled.
    if index_ext and pinky_ext and not middle_ext and not ring_ext:
        return GestureType.ROCK_ON, 0.92

    # 3. Peace / V-sign: index + middle extended, ring + pinky curled.
    if index_ext and middle_ext and not ring_ext and not pinky_ext:
        return GestureType.PEACE, 0.93

    # 4. Pointing: only index extended; choose left/right by finger direction,
    #    falling back to horizontal position when pointing straight up.
    if index_ext and not middle_ext and not ring_ext and not pinky_ext:
        dx = landmarks[INDEX_TIP].x - landmarks[INDEX_MCP].x
        if abs(dx) > palm_size * 0.22:
            return (
                GestureType.POINT_RIGHT if dx > 0 else GestureType.POINT_LEFT,
                0.90,
            )
        center_x = (landmarks[WRIST].x + landmarks[MIDDLE_MCP].x) * 0.5
        return (
            GestureType.POINT_RIGHT if center_x >= 0.5 else GestureType.POINT_LEFT,
            0.80,
        )

    # 5. Four fingers curled: distinguish thumbs-up (jump) from fist (punch).
    if not index_ext and not middle_ext and not ring_ext and not pinky_ext:
        if thumb_up:
            return GestureType.THUMBS_UP, 0.88
        return GestureType.FIST, 0.92

    return GestureType.NONE, 0.25


class GestureClassifier:
    """Stateful gesture classifier adding majority-vote smoothing per player."""

    def __init__(self, smoothing_window: int = 4, min_votes: int = 2) -> None:
        if smoothing_window < 1:
            raise ValueError("smoothing_window must be at least 1.")
        if min_votes < 1 or min_votes > smoothing_window:
            raise ValueError("min_votes must be between 1 and smoothing_window.")
        self._window_size = smoothing_window
        self._min_votes = min_votes
        self._history: deque[GestureType] = deque(maxlen=smoothing_window)
        self._last_gesture: GestureType = GestureType.NONE

    def update(self, hand: Optional[TrackedHand]) -> GestureDetection:
        """Classify a tracked hand frame and apply temporal smoothing."""
        if hand is None:
            self._history.append(GestureType.NONE)
            smoothed = self._vote()
            is_new = smoothed != self._last_gesture
            self._last_gesture = smoothed
            return GestureDetection(
                gesture=smoothed,
                confidence=0.0,
                hand=None,
                is_new_trigger=is_new and smoothed != GestureType.NONE,
            )

        raw_gesture, raw_conf = classify_landmarks(hand.landmarks)
        self._history.append(raw_gesture)
        smoothed = self._vote()
        is_new = smoothed != self._last_gesture and smoothed != GestureType.NONE
        self._last_gesture = smoothed

        return GestureDetection(
            gesture=smoothed,
            confidence=raw_conf if smoothed == raw_gesture else raw_conf * 0.85,
            hand=hand,
            is_new_trigger=is_new,
            hand_center_x=hand.center_x,
            hand_center_y=hand.center_y,
        )

    def _vote(self) -> GestureType:
        if not self._history:
            return GestureType.NONE
        counts = Counter(self._history)
        gesture, count = counts.most_common(1)[0]
        if count >= self._min_votes:
            return gesture
        return self._last_gesture

    def reset(self) -> None:
        """Reset smoothing history and previous gesture state."""
        self._history.clear()
        self._last_gesture = GestureType.NONE
