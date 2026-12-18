"""Synthesized futuristic sci-fi sound effects for Cuotian (zero external audio files)."""

from __future__ import annotations

import threading

import numpy as np
import sounddevice as sd

_SR = 24000


def _play(sig: np.ndarray, blocking: bool = False) -> None:
    def _go() -> None:
        try:
            sd.play(sig.astype(np.float32), _SR, blocking=True)
        except Exception:
            pass

    if blocking:
        _go()
    else:
        threading.Thread(target=_go, daemon=True).start()


def play_wake_chime(blocking: bool = True) -> None:
    """Ascending two-tone cyan activation chime."""
    dur = 0.24
    t = np.linspace(0.0, dur, int(_SR * dur), dtype=np.float32)
    env1 = np.exp(-((t - 0.04) / 0.045) ** 2) * (t < 0.14)
    env2 = np.exp(-((t - 0.14) / 0.055) ** 2) * (t >= 0.07)
    sig = (
        0.22 * env1 * (np.sin(2 * np.pi * 660 * t) + 0.3 * np.sin(2 * np.pi * 1320 * t))
        + 0.26 * env2 * (np.sin(2 * np.pi * 990 * t) + 0.35 * np.sin(2 * np.pi * 1980 * t))
    )
    _play(sig, blocking=blocking)


def play_think_blip() -> None:
    """Subtle short cyber processing blip."""
    dur = 0.11
    t = np.linspace(0.0, dur, int(_SR * dur), dtype=np.float32)
    env = np.exp(-((t - 0.03) / 0.035) ** 2)
    freq = 520.0 + 380.0 * (t / dur)
    sig = 0.14 * env * np.sin(2 * np.pi * freq * t)
    _play(sig, blocking=False)


def play_done_chime() -> None:
    """Clean three-note futuristic completion chord."""
    dur = 0.34
    t = np.linspace(0.0, dur, int(_SR * dur), dtype=np.float32)
    e1 = np.exp(-((t - 0.04) / 0.05) ** 2)
    e2 = np.exp(-((t - 0.12) / 0.06) ** 2)
    e3 = np.exp(-((t - 0.21) / 0.08) ** 2)
    sig = (
        0.18 * e1 * np.sin(2 * np.pi * 587.33 * t)
        + 0.18 * e2 * np.sin(2 * np.pi * 880.0 * t)
        + 0.22 * e3 * np.sin(2 * np.pi * 1174.66 * t)
    )
    _play(sig, blocking=False)


def play_error_tone() -> None:
    """Descending low cyber alert tone."""
    dur = 0.26
    t = np.linspace(0.0, dur, int(_SR * dur), dtype=np.float32)
    e1 = np.exp(-((t - 0.05) / 0.045) ** 2)
    e2 = np.exp(-((t - 0.16) / 0.055) ** 2)
    sig = 0.22 * e1 * np.sin(2 * np.pi * 340 * t) + 0.22 * e2 * np.sin(2 * np.pi * 240 * t)
    _play(sig, blocking=False)


def play_reminder_alarm() -> None:
    """Bright triple-pulse holographic reminder chime."""
    dur = 0.65
    t = np.linspace(0.0, dur, int(_SR * dur), dtype=np.float32)
    sig = np.zeros_like(t)
    for idx, center in enumerate((0.08, 0.26, 0.44)):
        env = np.exp(-((t - center) / 0.06) ** 2)
        f = 880.0 if idx < 2 else 1320.0
        sig += 0.24 * env * (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * f * 2 * t))
    _play(sig, blocking=False)
