"""Procedural arcade sound effects synthesizer using NumPy and pygame.mixer."""

import logging
from typing import Optional

import numpy as np
import pygame

logger = logging.getLogger(__name__)

_SAMPLE_RATE = 22050


def _to_sound(wave: np.ndarray) -> pygame.mixer.Sound:
    clipped = np.clip(wave, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    stereo = np.column_stack((pcm, pcm))
    return pygame.sndarray.make_sound(stereo)


def _tone(freq: float, duration: float, decay: float = 8.0, volume: float = 0.45) -> np.ndarray:
    t = np.linspace(0.0, duration, int(_SAMPLE_RATE * duration), endpoint=False)
    env = np.exp(-decay * t)
    return np.sin(2.0 * np.pi * freq * t) * env * volume


def _sweep(
    start_freq: float,
    end_freq: float,
    duration: float,
    volume: float = 0.45,
    decay: float = 4.0,
) -> np.ndarray:
    t = np.linspace(0.0, duration, int(_SAMPLE_RATE * duration), endpoint=False)
    freqs = np.linspace(start_freq, end_freq, t.size)
    phase = 2.0 * np.pi * np.cumsum(freqs) / _SAMPLE_RATE
    env = np.exp(-decay * t)
    return np.sin(phase) * env * volume


def _noise(duration: float, decay: float = 12.0, volume: float = 0.35) -> np.ndarray:
    rng = np.random.default_rng(42)
    t = np.linspace(0.0, duration, int(_SAMPLE_RATE * duration), endpoint=False)
    env = np.exp(-decay * t)
    return rng.uniform(-1.0, 1.0, t.size) * env * volume


def _mix(*waves: np.ndarray) -> np.ndarray:
    """Sum arrays of potentially different lengths by zero-padding shorter ones."""
    max_len = max(w.size for w in waves)
    out = np.zeros(max_len, dtype=np.float64)
    for w in waves:
        out[: w.size] += w
    return out


class SoundEngine:
    """Synthesizes and plays lightweight arcade SFX without external audio files."""

    def __init__(self, enabled: bool = True) -> None:
        self.muted: bool = False
        self._available: bool = False
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        if enabled:
            self._init_mixer()

    def _init_mixer(self) -> None:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=_SAMPLE_RATE, size=-16, channels=2, buffer=512)
            self._available = True
            self._build_sounds()
        except Exception as exc:
            logger.warning("Audio mixer unavailable, continuing muted: %s", exc)
            self._available = False

    def _build_sounds(self) -> None:
        self._sounds = {
            "hit": _to_sound(_mix(_sweep(190, 58, 0.14, 0.52, 16.0), _noise(0.09, 26.0, 0.34))),
            "heavy_hit": _to_sound(_mix(_sweep(145, 42, 0.24, 0.62, 10.0), _noise(0.14, 18.0, 0.42))),
            "block": _to_sound(_mix(_tone(620, 0.13, 18.0, 0.35), _tone(930, 0.11, 22.0, 0.22))),
            "special": _to_sound(_mix(_sweep(240, 820, 0.26, 0.36, 4.5), _noise(0.24, 7.0, 0.20))),
            "jump": _to_sound(_sweep(180, 420, 0.13, 0.24, 10.0)),
            "clash": _to_sound(_mix(_tone(1100, 0.18, 12.0, 0.38), _tone(1650, 0.16, 14.0, 0.25))),
            "round_start": _to_sound(_mix(_tone(523.25, 0.35, 5.0, 0.36), _tone(659.25, 0.35, 5.5, 0.28))),
            "fight": _to_sound(_mix(_sweep(260, 520, 0.22, 0.42, 4.5), _tone(783.99, 0.32, 6.0, 0.32))),
            "ko": _to_sound(_mix(_sweep(130, 48, 0.72, 0.65, 3.2), _noise(0.35, 6.5, 0.32))),
            "click": _to_sound(_tone(740, 0.06, 30.0, 0.22)),
            "victory": _to_sound(self._build_fanfare()),
        }

    def _build_fanfare(self) -> np.ndarray:
        notes = [523.25, 659.25, 783.99, 1046.50]
        parts = [_tone(n, 0.18, 6.5, 0.34) for n in notes]
        return np.concatenate(parts)

    def play(self, name: str) -> None:
        if self.muted or not self._available:
            return
        sound: Optional[pygame.mixer.Sound] = self._sounds.get(name)
        if sound is not None:
            try:
                sound.play()
            except Exception:
                pass

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        return self.muted
