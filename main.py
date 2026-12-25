"""Entry point for Gesture Fighters AI."""

import argparse
import logging

import cv2

from src.app import GestureFightersApp
from src.camera import CameraConfig, CameraError, CameraManager

logger = logging.getLogger(__name__)


def run_camera_preview(device_index: int) -> None:
    """Standalone smoke test for the webcam module (press 'q' to quit)."""
    config = CameraConfig(device_index=device_index)
    try:
        with CameraManager(config) as camera:
            while True:
                result = camera.read_frame()
                if not result.success or result.frame is None:
                    logger.warning(result.error_message)
                    continue
                display_frame = cv2.cvtColor(result.frame, cv2.COLOR_RGB2BGR)
                cv2.imshow("Gesture Fighters AI - Camera Preview", display_frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    except CameraError as exc:
        logger.error("Camera error: %s", exc)
    finally:
        cv2.destroyAllWindows()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Gesture Fighters AI - Webcam Fighting Game")
    parser.add_argument(
        "--camera-index",
        type=int,
        default=0,
        help="Webcam device index to open (default: 0).",
    )
    parser.add_argument(
        "--no-camera",
        action="store_true",
        help="Launch directly in keyboard-only mode without opening the webcam.",
    )
    parser.add_argument(
        "--no-audio",
        action="store_true",
        help="Disable procedural sound effects.",
    )
    parser.add_argument(
        "--camera-preview",
        action="store_true",
        help="Run the standalone webcam preview smoke test.",
    )
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    args = parse_args()
    if args.camera_preview:
        run_camera_preview(args.camera_index)
        return

    app = GestureFightersApp(
        enable_camera=not args.no_camera,
        enable_audio=not args.no_audio,
        camera_index=args.camera_index,
    )
    app.run()


if __name__ == "__main__":
    main()
