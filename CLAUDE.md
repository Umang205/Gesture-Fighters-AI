# Gesture Fighters AI — Developer Guide

## Architecture Rules

- **Strict layer decoupling**:
  - `src/camera/`: OpenCV capture only; no vision or game dependencies.
  - `src/vision/`: MediaPipe Tasks (`HandLandmarker`) + pure geometric gesture classification; no Pygame dependency.
  - `src/game/`: Pure Python simulation engine (`GameEngine`, `Fighter`, `AIOpponent`, `GestureInputMapper`, `ParticleSystem`); zero OpenCV/Pygame/MediaPipe runtime dependency so all combat logic is headlessly testable.
  - `src/ui/`: Pygame rendering (`GameRenderer`), palette/font helpers (`theme.py`), and procedural NumPy SFX (`SoundEngine`).
  - `src/app.py`: Ties the layers together in the main 60 FPS loop.

## MediaPipe Note

This environment ships `mediapipe==0.10.35`, which removed legacy `mp.solutions`. Always use `mediapipe.tasks.python.vision.HandLandmarker` with `assets/models/hand_landmarker.task`.

## Verification Commands

- Unit tests: `.venv\Scripts\python.exe -m unittest discover -s tests -v`
- Headless syntax/import check: `.venv\Scripts\python.exe -m compileall src main.py tests`
- Run game (keyboard-only): `.venv\Scripts\python.exe main.py --no-camera`
