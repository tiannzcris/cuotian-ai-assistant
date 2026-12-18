"""Microphone recorder with simple energy-based auto-stop (VAD)."""

from __future__ import annotations

import io
import threading
import time
import wave
from typing import Callable

import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16000
CHANNELS = 1


def record_utterance(
    on_level: Callable[[float], None] | None = None,
    stop_event: threading.Event | None = None,
    silence_seconds: float = 1.4,
    max_seconds: float = 20.0,
    no_speech_timeout: float = 7.0,
    speech_threshold: float = 0.010,
) -> bytes | None:
    """Record from the default mic until the user finishes speaking.

    Returns WAV bytes, or None if no speech was detected.
    """
    frames: list[np.ndarray] = []
    started_speaking = False
    voice_streak = 0
    last_voice_time = time.monotonic()
    start_time = last_voice_time
    done = threading.Event()

    def callback(indata: np.ndarray, _frames: int, _time_info, _status) -> None:
        nonlocal started_speaking, voice_streak, last_voice_time
        chunk = indata.copy()
        frames.append(chunk)

        rms = float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2)))
        level = min(1.0, rms * 10.0)
        if on_level:
            on_level(level)

        now = time.monotonic()
        if rms >= speech_threshold:
            voice_streak += 1
            if voice_streak >= 2:
                started_speaking = True
            last_voice_time = now
        else:
            voice_streak = 0

        if stop_event and stop_event.is_set():
            done.set()
        elif now - start_time >= max_seconds:
            done.set()
        elif started_speaking and (now - last_voice_time >= silence_seconds):
            done.set()
        elif not started_speaking and (now - start_time >= no_speech_timeout):
            done.set()

    with sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype="float32",
        blocksize=1024,
        callback=callback,
    ):
        while not done.is_set():
            if stop_event and stop_event.is_set():
                break
            done.wait(0.05)

    if on_level:
        on_level(0.0)

    if not frames or not started_speaking:
        return None

    audio = np.concatenate(frames, axis=0)
    peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
    if peak > 0.008:
        audio = np.clip(audio * min(4.0, 0.85 / peak), -1.0, 1.0)
    pcm16 = np.clip(audio * 32767.0, -32768, 32767).astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm16.tobytes())
    return buf.getvalue()
