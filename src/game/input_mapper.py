"""Unified fighter input representation combining webcam gestures and keyboard."""

from dataclasses import dataclass
from typing import Optional

from src.vision.models import GestureDetection, GestureType


@dataclass(frozen=True)
class FighterInput:
    """Action commands issued to a fighter on a single simulation frame."""

    move_left: bool = False
    move_right: bool = False
    jump: bool = False
    block: bool = False
    punch: bool = False
    kick: bool = False
    special: bool = False
    source: str = "NONE"

    def any_action(self) -> bool:
        return (
            self.move_left
            or self.move_right
            or self.jump
            or self.block
            or self.punch
            or self.kick
            or self.special
        )


class GestureInputMapper:
    """Translates smoothed GestureDetection streams into crisp FighterInputs.

    Prevents unintended attack spam while still letting players keep a pose
    held to repeat attacks at a comfortable arcade cadence.
    """

    def __init__(
        self,
        punch_repeat_interval: float = 0.34,
        kick_repeat_interval: float = 0.56,
        special_repeat_interval: float = 0.65,
        jump_repeat_interval: float = 0.55,
    ) -> None:
        self._intervals: dict[GestureType, float] = {
            GestureType.FIST: punch_repeat_interval,
            GestureType.PEACE: kick_repeat_interval,
            GestureType.ROCK_ON: special_repeat_interval,
            GestureType.THUMBS_UP: jump_repeat_interval,
        }
        self._hold_time: dict[GestureType, float] = {}
        self._last_gesture: GestureType = GestureType.NONE

    def map_gesture(
        self,
        detection: Optional[GestureDetection],
        dt: float,
    ) -> FighterInput:
        """Convert a GestureDetection and elapsed dt into a FighterInput."""
        if detection is None or detection.gesture == GestureType.NONE:
            self._last_gesture = GestureType.NONE
            self._hold_time.clear()
            return FighterInput()

        gesture = detection.gesture
        is_new = gesture != self._last_gesture
        self._last_gesture = gesture

        if is_new:
            self._hold_time[gesture] = 0.0
        else:
            self._hold_time[gesture] = self._hold_time.get(gesture, 0.0) + max(0.0, dt)

        trigger = is_new
        if not trigger and gesture in self._intervals:
            if self._hold_time[gesture] >= self._intervals[gesture]:
                self._hold_time[gesture] = 0.0
                trigger = True

        return FighterInput(
            move_left=(gesture == GestureType.POINT_LEFT),
            move_right=(gesture == GestureType.POINT_RIGHT),
            block=(gesture == GestureType.OPEN_PALM),
            punch=(gesture == GestureType.FIST and trigger),
            kick=(gesture == GestureType.PEACE and trigger),
            special=(gesture == GestureType.ROCK_ON and trigger),
            jump=(gesture == GestureType.THUMBS_UP and trigger),
            source="CAMERA",
        )

    def reset(self) -> None:
        """Reset repeat timers and gesture memory."""
        self._last_gesture = GestureType.NONE
        self._hold_time.clear()


def merge_inputs(primary: FighterInput, secondary: FighterInput) -> FighterInput:
    """Combine camera and keyboard inputs so either can control seamlessly."""
    if not secondary.any_action():
        return primary
    if not primary.any_action():
        return secondary
    return FighterInput(
        move_left=primary.move_left or secondary.move_left,
        move_right=primary.move_right or secondary.move_right,
        jump=primary.jump or secondary.jump,
        block=primary.block or secondary.block,
        punch=primary.punch or secondary.punch,
        kick=primary.kick or secondary.kick,
        special=primary.special or secondary.special,
        source="BOTH",
    )
