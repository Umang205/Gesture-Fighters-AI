"""Custom exceptions for the vision and hand-tracking module."""


class VisionError(Exception):
    """Base exception for all vision-related errors."""


class ModelNotFoundError(VisionError):
    """Raised when the hand landmarker model file cannot be found."""


class HandTrackerError(VisionError):
    """Raised when the MediaPipe hand tracker fails to initialize or run."""
