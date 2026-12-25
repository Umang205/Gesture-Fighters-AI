"""Unit tests for gesture-to-fighter input mapping and merging."""

import unittest

from src.game import FighterInput, GestureInputMapper, merge_inputs
from src.vision import GestureDetection, GestureType


class TestInputMapper(unittest.TestCase):
    def test_fist_triggers_on_entry_then_repeats_at_interval(self) -> None:
        mapper = GestureInputMapper(punch_repeat_interval=0.30)
        det = GestureDetection(gesture=GestureType.FIST, confidence=0.95, hand=None)

        first = mapper.map_gesture(det, 0.016)
        self.assertTrue(first.punch)

        held_early = mapper.map_gesture(det, 0.12)
        self.assertFalse(held_early.punch)

        held_repeat = mapper.map_gesture(det, 0.20)
        self.assertTrue(held_repeat.punch)

    def test_open_palm_holds_block_continuously(self) -> None:
        mapper = GestureInputMapper()
        det = GestureDetection(gesture=GestureType.OPEN_PALM, confidence=0.95, hand=None)
        self.assertTrue(mapper.map_gesture(det, 0.016).block)
        self.assertTrue(mapper.map_gesture(det, 0.20).block)

    def test_merge_inputs_combines_camera_and_keyboard(self) -> None:
        cam = FighterInput(move_right=True, source="CAMERA")
        kb = FighterInput(punch=True, source="KEYS")
        merged = merge_inputs(cam, kb)
        self.assertTrue(merged.move_right)
        self.assertTrue(merged.punch)
        self.assertEqual(merged.source, "BOTH")


if __name__ == "__main__":
    unittest.main()
