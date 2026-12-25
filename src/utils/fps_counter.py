"""Smoothed frame-rate tracking utility."""

from collections import deque


class FPSCounter:
    """Computes a rolling-average frames-per-second measurement."""

    def __init__(self, window_size: int = 30) -> None:
        if window_size < 1:
            raise ValueError("window_size must be at least 1.")
        self._samples: deque[float] = deque(maxlen=window_size)

    def tick(self, dt: float) -> float:
        """Record a frame delta time in seconds and return the smoothed FPS."""
        if dt > 0.0:
            self._samples.append(dt)
        return self.fps

    @property
    def fps(self) -> float:
        """Return the current smoothed FPS value."""
        if not self._samples:
            return 0.0
        avg_dt = sum(self._samples) / len(self._samples)
        if avg_dt <= 0.0:
            return 0.0
        return 1.0 / avg_dt

    def reset(self) -> None:
        """Clear recorded samples."""
        self._samples.clear()
