"""Unit tests for CameraManager with a mocked cv2.VideoCapture."""

import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from src.camera import (
    CameraConfig,
    CameraManager,
    CameraNotFoundError,
    CameraNotOpenError,
)


class TestCameraManager(unittest.TestCase):
    def _make_mock_capture(self, is_open: bool = True, frame: np.ndarray | None = None) -> MagicMock:
        cap = MagicMock()
        cap.isOpened.return_value = is_open
        if frame is None:
            # BGR blue frame: B=255, G=0, R=0
            frame = np.zeros((4, 6, 3), dtype=np.uint8)
            frame[:, :, 0] = 255
        cap.read.return_value = (True, frame)
        return cap

    def test_open_missing_camera_raises(self) -> None:
        cap = self._make_mock_capture(is_open=False)
        with patch("src.camera.camera_manager.cv2.VideoCapture", return_value=cap):
            manager = CameraManager(CameraConfig(device_index=3))
            with self.assertRaises(CameraNotFoundError):
                manager.open()
        cap.release.assert_called_once()

    def test_read_without_open_raises(self) -> None:
        manager = CameraManager(CameraConfig())
        with self.assertRaises(CameraNotOpenError):
            manager.read_frame()

    def test_context_manager_reads_rgb_and_flips(self) -> None:
        bgr = np.zeros((2, 2, 3), dtype=np.uint8)
        bgr[0, 0] = (255, 0, 0)  # Blue on left in BGR
        bgr[0, 1] = (0, 0, 255)  # Red on right in BGR
        cap = self._make_mock_capture(is_open=True, frame=bgr)

        with patch("src.camera.camera_manager.cv2.VideoCapture", return_value=cap):
            with CameraManager(CameraConfig(flip_horizontal=True)) as cam:
                self.assertTrue(cam.is_open())
                res = cam.read_frame()
                self.assertTrue(res.success)
                assert res.frame is not None
                # After BGR->RGB and horizontal flip, left pixel should be pure red (255, 0, 0).
                self.assertEqual(tuple(res.frame[0, 0]), (255, 0, 0))
                self.assertEqual(tuple(res.frame[0, 1]), (0, 0, 255))
        cap.release.assert_called_once()

    def test_read_failure_returns_unsuccessful_result(self) -> None:
        cap = self._make_mock_capture(is_open=True)
        cap.read.return_value = (False, None)
        with patch("src.camera.camera_manager.cv2.VideoCapture", return_value=cap):
            with CameraManager(CameraConfig()) as cam:
                res = cam.read_frame()
                self.assertFalse(res.success)
                self.assertIsNone(res.frame)


if __name__ == "__main__":
    unittest.main()
