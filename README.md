# Gesture Fighters AI

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5.0-5C3EE8?logo=opencv&logoColor=white)
![MediaPipe](https://img.shields.io/badge/MediaPipe-Tasks_0.10.35-0097A7)
![Pygame](https://img.shields.io/badge/Pygame-2.6-2EA043)

A real-time arcade 2D fighting game controlled by **webcam hand gestures** (powered by OpenCV + MediaPipe Tasks `HandLandmarker`) with seamless **keyboard fallback**, an adaptive AI opponent, 2-player local versus mode, and a live training/calibration arena.

<p align="center">
  <img src="docs/preview.png" alt="Neo-Tokyo Rooftop — Special Wave & Live Gesture PiP" width="49%" />
  <img src="docs/dojo_preview.png" alt="Crimson Dojo — Attack Clash" width="49%" />
</p>

## Features

- **Real-time Hand Gesture Controls** using `mediapipe` 0.10.35+ Tasks Vision API (`HandLandmarker`) with scale-invariant geometric classification and majority-vote smoothing.
- **3 Playable Fighters**:
  - **KAZE** (*Cyber Striker*) — balanced speed & power, *Plasma Wave*
  - **RYUJIN** (*Crimson Ronin*) — high HP & heavy hits, *Dragon Slash*
  - **NOVA** (*Volt Acrobat*) — fastest speed & jump, *Spark Bolt*
- **2 Animated Arenas**: *Neo-Tokyo Rooftop* (neon skyline & rain) and *Crimson Dojo* (dusk mountains, torii gate & drifting cherry blossoms).
- **3 Game Modes**:
  - **Play vs AI** (`EASY`, `NORMAL`, `HARD`)
  - **2P Local Versus** (split webcam P1/P2 zones OR dual keyboard bindings)
  - **Training Mode** (infinite timer, HP/energy regen, expanded gesture camera & live pose legend)
- **Arcade Combat Feel**: hitstop freeze frames, screen shake, combo damage scaling, energy/super meter, attack clashes, projectile cancellation, best-of-3 rounds, procedural SFX (no external audio assets needed), and post-match stats.
- **Graceful Fallback**: automatically switches to keyboard mode if no webcam is found.

## Quick Start

Activate your virtual environment and run:

```powershell
.venv\Scripts\python.exe main.py
```

### Optional Flags

```powershell
.venv\Scripts\python.exe main.py --no-camera       # Launch straight in keyboard-only mode
.venv\Scripts\python.exe main.py --no-audio        # Disable procedural sound effects
.venv\Scripts\python.exe main.py --camera-index 1  # Choose an alternate webcam
.venv\Scripts\python.exe main.py --camera-preview  # Run standalone webcam smoke test
```

## Gesture Controls

| Hand Gesture | Fighter Action | Notes |
| --- | --- | --- |
| Closed Fist | **Punch** | Fast strike; hold to repeat at jab cadence |
| Peace Sign (Index + Middle) | **Kick** | Longer range, heavy knockback |
| Open Palm | **Block** | Energy shield reduces damage by ~80% |
| Point Index Left / Right | **Move** | Moves left or right |
| Rock-On / Horns (Index + Pinky) | **Special Wave** | Consumes 40% energy meter |
| Thumbs Up | **Jump** | Punch/kick mid-air for an Air Strike |

## Keyboard Controls

- **1P vs AI / Training**: `A`/`D` or `←`/`→` Move, `W`/`↑` Jump, `S`/`↓`/`Shift` Block, `J`/`Z` Punch, `K`/`X` Kick, `L`/`C` Special
- **2P Local Versus**:
  - **P1**: `WASD` + `F` Punch, `G` Kick, `H` Special
  - **P2**: Arrow Keys + `J` Punch, `K` Kick, `L` Special
- **Global**: `P`/`Esc` Pause, `V` Toggle Camera PiP, `M` Mute Audio, `R` Rematch / Restart

## Project Structure

```text
Gesture-Fighters-AI/
├── main.py                  # CLI entry point
├── assets/models/           # MediaPipe hand_landmarker.task model
├── docs/architecture.md     # System architecture & data flow
├── src/
│   ├── app.py               # Main application loop & screen state machine
│   ├── camera/              # Webcam acquisition wrapper (OpenCV)
│   ├── vision/              # HandLandmarker tracker, gesture classifier, PiP overlay
│   ├── game/                # Decoupled engine, fighters, AI, input mapper, particles
│   ├── ui/                  # Pygame renderer, theme, procedural SFX audio
│   └── utils/               # Path helpers & FPS counter
└── tests/                   # Headless unit tests (unittest)
```

## Running Tests

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```
