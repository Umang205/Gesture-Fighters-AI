# Architecture Overview

Gesture Fighters AI uses a unidirectional frame pipeline with decoupled modules:

```text
Webcam (CameraManager)
   │  RGB flipped frame
   ▼
HandTracker (MediaPipe Tasks HandLandmarker)
   │  0..2 TrackedHand (21 normalized landmarks each)
   ▼
GestureClassifier (scale-invariant ratios + majority vote smoothing)
   │  GestureDetection
   ▼
GestureInputMapper ──┐
                     ├─► merge_inputs() ─► FighterInput ─┐
Keyboard State ──────┘                                    ├─► GameEngine.update(dt)
AIOpponent (in VS_AI mode) ───────────────────────────────┘        │
                                                                   ▼
                                           GameEvent queue ──► SoundEngine (procedural SFX)
                                           World state ──────► GameRenderer (Pygame 1280×720)
```

## Key Design Decisions

1. **Scale-Invariant Gesture Classification**: Distances between finger tips, PIPs, and MCPs are compared against wrist distance and palm size (`dist(wrist, middle_mcp)`), so poses work across camera distances and both hands.
2. **Repeat Cadence on Held Poses**: `GestureInputMapper` triggers attacks immediately on entering a pose and re-triggers at move-appropriate intervals while held so players never need frantic hand shaking.
3. **Hitstop & Damage Scaling**: Impact freeze-frames (`hitstop_timer`), screen shake, and combo scaling (`max(0.55, 1.0 - 0.08 * combo)`) give melee hits arcade weight while preventing unfair burst combos.
4. **Dual-Hand 2P Support**: In `2P VERSUS` mode, `HandTracker` detects up to 2 hands and assigns the left frame zone (`x < 0.5`) to P1 and right zone (`x >= 0.5`) to P2.
5. **Procedural Audio**: All SFX are generated at startup with NumPy waveforms into `pygame.mixer.Sound`, keeping the repository asset-light while failing gracefully if no audio output device exists.
