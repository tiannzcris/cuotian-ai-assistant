"""Text-to-Speech using edge-tts + cyber/robotic DSP filter + sounddevice playback."""

from __future__ import annotations

import asyncio
import re
import threading
from typing import Callable

import miniaudio
import numpy as np
import sounddevice as sd

TTS_SAMPLE_RATE = 24000


def clean_for_speech(text: str) -> str:
    """Strip markdown, code blocks, and URLs so spoken replies sound natural."""
    s = re.sub(r"```[\s\S]*?```", " code snippet ", text)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"https?://\S+", "", s)
    s = re.sub(r"[*_#~>|]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _comb(x: np.ndarray, delay_ms: float, gain: float, sr: int) -> np.ndarray:
    d = max(1, int(sr * delay_ms / 1000.0))
    if d >= len(x):
        return x
    out = x.copy()
    out[d:] += gain * x[:-d]
    return out


def _highpass(x: np.ndarray, cutoff_hz: float, sr: int) -> np.ndarray:
    """Simple 1-pole high-pass filter for crisp holographic/comms clarity."""
    rc = 1.0 / (2.0 * np.pi * cutoff_hz)
    dt = 1.0 / sr
    alpha = rc / (rc + dt)
    # Vectorized approximation via FFT (fast & zero-phase)
    freqs = np.fft.rfftfreq(len(x), d=dt)
    spec = np.fft.rfft(x)
    # Smooth high-pass + slight cyber presence boost around 2.5 kHz
    hp = 1.0 / np.sqrt(1.0 + (cutoff_hz / np.maximum(freqs, 1.0)) ** 4)
    presence = 1.0 + 0.35 * np.exp(-0.5 * ((freqs - 2600.0) / 900.0) ** 2)
    return np.fft.irfft(spec * hp * presence, n=len(x)).astype(np.float32)


def apply_voice_effect(samples: np.ndarray, sr: int, effect: str) -> np.ndarray:
    """Apply futuristic cyber or robotic DSP filter to mono float32 audio."""
    effect = (effect or "off").strip().lower()
    if effect == "off" or len(samples) == 0:
        return samples

    x = samples.astype(np.float32, copy=True)
    t = np.arange(len(x), dtype=np.float32) / float(sr)

    if effect == "cyber":
        # Sleek Jarvis / holographic cyber AI voice (crystal clear + futuristic metallic edge)
        x = _highpass(x, 160.0, sr)
        # Dual short metallic comb resonance
        res = _comb(x, 5.4, 0.28, sr)
        res = _comb(res, 8.9, -0.18, sr)
        # Subtle 68 Hz synthetic carrier shimmer
        ring = res * (0.86 + 0.14 * np.sin(2.0 * np.pi * 68.0 * t))
        # Subtle holographic micro-echo
        out = _comb(ring, 42.0, 0.12, sr)
    elif effect == "robot":
        # Heavier classic sci-fi robotic voice
        x = _highpass(x, 200.0, sr)
        res = _comb(x, 4.2, 0.45, sr)
        res = _comb(res, 7.6, 0.32, sr)
        ring = res * (0.65 + 0.35 * np.sin(2.0 * np.pi * 95.0 * t))
        # Subtle digital quantization texture
        ring = np.round(ring * 48.0) / 48.0
        out = _comb(ring, 35.0, 0.16, sr)
    else:
        return samples

    # Soft limiter & normalize peak to prevent clipping
    peak = float(np.max(np.abs(out))) if len(out) else 0.0
    if peak > 0.92:
        out = out * (0.92 / peak)
    return out.astype(np.float32)


class Speaker:
    """Synthesizes speech with edge-tts, applies cyber/robot DSP, plays via sounddevice."""

    def __init__(
        self,
        voice: str = "fil-PH-AngeloNeural",
        rate: str = "+5%",
        effect: str = "cyber",
    ):
        self.voice = voice
        self.rate = rate
        self.effect = effect
        self._stop_flag = threading.Event()

    def stop(self) -> None:
        self._stop_flag.set()

    def _synthesize_mp3(self, text: str) -> bytes:
        import edge_tts

        async def _run() -> bytes:
            comm = edge_tts.Communicate(text, voice=self.voice, rate=self.rate)
            chunks = bytearray()
            async for item in comm.stream():
                if item.get("type") == "audio":
                    chunks.extend(item["data"])
            return bytes(chunks)

        return asyncio.run(_run())

    def speak(self, text: str, on_level: Callable[[float], None] | None = None) -> None:
        """Speak text synchronously (call from a worker thread)."""
        cleaned = clean_for_speech(text)
        if not cleaned:
            return

        self._stop_flag.clear()
        mp3_bytes = self._synthesize_mp3(cleaned)
        if not mp3_bytes or self._stop_flag.is_set():
            return

        decoded = miniaudio.decode(
            mp3_bytes,
            output_format=miniaudio.SampleFormat.FLOAT32,
            nchannels=1,
            sample_rate=TTS_SAMPLE_RATE,
        )
        samples = np.frombuffer(decoded.samples, dtype=np.float32)
        samples = apply_voice_effect(samples, TTS_SAMPLE_RATE, self.effect)

        block = 1024
        idx = 0
        total = len(samples)

        try:
            with sd.OutputStream(
                samplerate=TTS_SAMPLE_RATE,
                channels=1,
                dtype="float32",
                blocksize=block,
            ) as stream:
                while idx < total and not self._stop_flag.is_set():
                    chunk = samples[idx : idx + block]
                    idx += block
                    if on_level:
                        rms = float(np.sqrt(np.mean(chunk ** 2)))
                        on_level(min(1.0, rms * 5.0))
                    stream.write(chunk.reshape(-1, 1))
        finally:
            if on_level:
                on_level(0.0)
