"""Unit tests for the geometric hand gesture classifier and smoother."""

import unittest

from src.vision import (
    GestureClassifier,
    GestureType,
    NormalizedPoint,
    TrackedHand,
    classify_landmarks,
)


def _make_hand_landmarks(
    index_ext: bool = False,
    middle_ext: bool = False,
    ring_ext: bool = False,
    pinky_ext: bool = False,
    thumb_up: bool = False,
    index_dx: float = 0.0,
    center_x: float = 0.5,
) -> tuple[NormalizedPoint, ...]:
    """Synthesize a plausible 21-point hand matching MediaPipe landmark layout."""
    wrist_y = 0.78
    pts = [NormalizedPoint(center_x, wrist_y)] * 21

    # Thumb: indices 1..4
    pts[1] = NormalizedPoint(center_x - 0.05, wrist_y - 0.05)
    pts[2] = NormalizedPoint(center_x - 0.08, wrist_y - 0.12)
    if thumb_up:
        pts[3] = NormalizedPoint(center_x - 0.08, wrist_y - 0.23)
        pts[4] = NormalizedPoint(center_x - 0.08, wrist_y - 0.34)
    else:
        pts[3] = NormalizedPoint(center_x - 0.04, wrist_y - 0.13)
        pts[4] = NormalizedPoint(center_x - 0.01, wrist_y - 0.12)

    def set_finger(base_idx: int, x_off: float, extended: bool, tip_dx: float = 0.0) -> None:
        mcp_x = center_x + x_off
        mcp_y = wrist_y - 0.18
        pts[base_idx] = NormalizedPoint(mcp_x, mcp_y)
        if extended:
            pts[base_idx + 1] = NormalizedPoint(mcp_x + tip_dx * 0.4, mcp_y - 0.08)
            pts[base_idx + 2] = NormalizedPoint(mcp_x + tip_dx * 0.75, mcp_y - 0.14)
            pts[base_idx + 3] = NormalizedPoint(mcp_x + tip_dx, mcp_y - 0.20)
        else:
            pts[base_idx + 1] = NormalizedPoint(mcp_x, mcp_y - 0.05)
            pts[base_idx + 2] = NormalizedPoint(mcp_x, mcp_y + 0.01)
            pts[base_idx + 3] = NormalizedPoint(mcp_x, mcp_y + 0.04)

    set_finger(5, -0.05, index_ext, tip_dx=index_dx)
    set_finger(9, -0.01, middle_ext)
    set_finger(13, 0.03, ring_ext)
    set_finger(17, 0.07, pinky_ext)
    return tuple(pts)


class TestGestureClassifier(unittest.TestCase):
    def test_invalid_landmark_count_returns_none(self) -> None:
        gesture, conf = classify_landmarks(())
        self.assertEqual(gesture, GestureType.NONE)
        self.assertEqual(conf, 0.0)

    def test_fist(self) -> None:
        lms = _make_hand_landmarks()
        gesture, conf = classify_landmarks(lms)
        self.assertEqual(gesture, GestureType.FIST)
        self.assertGreater(conf, 0.8)

    def test_open_palm(self) -> None:
        lms = _make_hand_landmarks(index_ext=True, middle_ext=True, ring_ext=True, pinky_ext=True)
        gesture, _ = classify_landmarks(lms)
        self.assertEqual(gesture, GestureType.OPEN_PALM)

    def test_peace(self) -> None:
        lms = _make_hand_landmarks(index_ext=True, middle_ext=True)
        gesture, _ = classify_landmarks(lms)
        self.assertEqual(gesture, GestureType.PEACE)

    def test_rock_on(self) -> None:
        lms = _make_hand_landmarks(index_ext=True, pinky_ext=True)
        gesture, _ = classify_landmarks(lms)
        self.assertEqual(gesture, GestureType.ROCK_ON)

    def test_thumbs_up(self) -> None:
        lms = _make_hand_landmarks(thumb_up=True)
        gesture, _ = classify_landmarks(lms)
        self.assertEqual(gesture, GestureType.THUMBS_UP)

    def test_point_left_and_right(self) -> None:
        left_lms = _make_hand_landmarks(index_ext=True, index_dx=-0.12)
        right_lms = _make_hand_landmarks(index_ext=True, index_dx=0.12)
        self.assertEqual(classify_landmarks(left_lms)[0], GestureType.POINT_LEFT)
        self.assertEqual(classify_landmarks(right_lms)[0], GestureType.POINT_RIGHT)

    def test_smoothing_filters_single_frame_noise(self) -> None:
        classifier = GestureClassifier(smoothing_window=4, min_votes=2)
        fist = TrackedHand(_make_hand_landmarks())
        palm = TrackedHand(_make_hand_landmarks(True, True, True, True))

        d1 = classifier.update(fist)
        self.assertEqual(d1.gesture, GestureType.NONE)
        d2 = classifier.update(fist)
        self.assertEqual(d2.gesture, GestureType.FIST)
        self.assertTrue(d2.is_new_trigger)

        # One noisy palm frame should not flip the smoothed FIST output.
        d3 = classifier.update(palm)
        self.assertEqual(d3.gesture, GestureType.FIST)
        self.assertFalse(d3.is_new_trigger)


if __name__ == "__main__":
    unittest.main()
