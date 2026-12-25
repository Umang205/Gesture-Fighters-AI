"""Project path resolution utilities."""

from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
ASSETS_DIR: Path = PROJECT_ROOT / "assets"
MODELS_DIR: Path = ASSETS_DIR / "models"


def default_hand_landmarker_path() -> Path:
    """Return the default filesystem path for the MediaPipe hand model."""
    return MODELS_DIR / "hand_landmarker.task"
