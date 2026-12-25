"""Custom exceptions for the camera module.

These exceptions translate OpenCV's largely silent failure modes
(e.g. VideoCapture returning False instead of raising) into explicit,
typed errors that calling code can catch and handle deliberately.
"""


class CameraError(Exception):
    """Base exception for all camera-related errors.

    Calling code can catch this to handle any camera failure
    generically, or catch a specific subclass for finer-grained
    handling.
    """


class CameraNotFoundError(CameraError):
    """Raised when the configured camera device cannot be found."""



class CameraInitializationError(CameraError):
    """Raised when a camera device is found but fails to initialize."""


class CameraNotOpenError(CameraError):
    """Raised when an operation requires an open camera."""