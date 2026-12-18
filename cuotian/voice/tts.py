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
        # Distinct futuristic Jarvis / holographic cyber-AI tone (noticeable yet crystal clear)
        x = _highpass(x, 190.0, sr)
        # Stronger dual short metallic tube/helmet comb resonance
        res = _comb(x, 4.6, 0.42, sr)
        res = _comb(res, 7.8, -0.32, sr)
        res = _comb(res, 11.3, 0.22, sr)
        # Subtle harmonic synth modulation (gives clear futuristic AI texture)
        mod = 0.78 + 0.22 * np.sin(2.0 * np.pi * 112.0 * t)
        ring = 0.68 * res + 0.32 * (res * mod)
        # Crisp metallic micro-slapback (hologram room vibe)
        out = _comb(ring, 28.0, 0.18, sr)
        out = _comb(out, 54.0, 0.10, sr)
    elif effect == "robot":
        # Heavy classic sci-fi robot / vocoder voice
        x = _highpass(x, 220.0, sr)
        res = _comb(x, 3.8, 0.55, sr)
        res = _comb(res, 6.9, 0.42, sr)
        ring = res * (0.52 + 0.48 * np.sin(2.0 * np.pi * 96.0 * t))
        ring = np.round(ring * 32.0) / 32.0
        out = _comb(ring, 32.0, 0.20, sr)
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
        self._clips: dict[str, np.ndarray] = {}

    def stop(self) -> None:
        self._stop_flag.set()

    def _synthesize_samples(self, text: str) -> np.ndarray | None:
        cleaned = clean_for_speech(text)
        if not cleaned:
            return None
        mp3_bytes = self._synthesize_mp3(cleaned)
        if not mp3_bytes:
            return None
        decoded = miniaudio.decode(
            mp3_bytes,
            output_format=miniaudio.SampleFormat.FLOAT32,
            nchannels=1,
            sample_rate=TTS_SAMPLE_RATE,
        )
        samples = np.frombuffer(decoded.samples, dtype=np.float32)
        return apply_voice_effect(samples, TTS_SAMPLE_RATE, self.effect)

    def preload_clip(self, name: str, text: str) -> None:
        """Pre-synthesize a short phrase (e.g. 'Yes boss?') for 0ms instant playback."""
        try:
            samples = self._synthesize_samples(text)
            if samples is not None:
                self._clips[name] = samples
        except Exception:
            pass

    def _play_samples(
        self, samples: np.ndarray, on_level: Callable[[float], None] | None = None
    ) -> None:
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

    def play_clip(
        self, name: str, fallback_text: str = "", on_level: Callable[[float], None] | None = None
    ) -> None:
        """Play a preloaded clip instantly (or synthesize fallback_text if not cached yet)."""
        self._stop_flag.clear()
        samples = self._clips.get(name)
        if samples is None and fallback_text:
            samples = self._synthesize_samples(fallback_text)
            if samples is not None:
                self._clips[name] = samples
        if samples is not None and not self._stop_flag.is_set():
            self._play_samples(samples, on_level=on_level)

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
        self._stop_flag.clear()
        samples = self._synthesize_samples(text)
        if samples is None or self._stop_flag.is_set():
            return
        self._play_samples(samples, on_level=on_level)
