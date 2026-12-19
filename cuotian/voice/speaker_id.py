"""Lightweight multi-profile voiceprint (Speaker Lock + Guest Mode) in pure numpy.

Supports enrolling multiple mic profiles (e.g., laptop built-in mic + headset)
so Cuotian recognizes your voice regardless of which mic you use.
"""

from __future__ import annotations

import io
import json
import re
import wave
from pathlib import Path

import numpy as np

from cuotian.config import PROJECT_ROOT

VOICEPRINT_PATH = PROJECT_ROOT / "cuotian_voiceprint.json"

_GUEST_ON_PHRASES = (
    "guest mode",
    "open mic",
    "group mode",
    "party mode",
    "allow guest",
    "kausapin mo din",
    "kausapin mo rin",
    "kausapin mo siya",
    "talk to my friend",
)

_GUEST_OFF_PHRASES = (
    "solo mode",
    "focus mode",
    "voice lock",
    "lock voice",
    "ako lang",
    "ako na ulit",
    "ako lang ulit",
    "owner only",
    "speaker lock on",
    "exit guest mode",
)


def is_guest_enable_phrase(text: str) -> bool:
    low = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    low = " ".join(low.split())
    return any(p in low for p in _GUEST_ON_PHRASES)


def is_guest_disable_phrase(text: str) -> bool:
    low = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    low = " ".join(low.split())
    return any(p in low for p in _GUEST_OFF_PHRASES)


def _hz_to_mel(hz: np.ndarray) -> np.ndarray:
    return 2595.0 * np.log10(1.0 + hz / 700.0)


def _mel_to_hz(mel: np.ndarray) -> np.ndarray:
    return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)


def _mel_filterbank(n_fft: int, sr: int, n_mels: int = 26, fmin: float = 80.0, fmax: float = 7600.0) -> np.ndarray:
    mels = np.linspace(_hz_to_mel(np.array(fmin)), _hz_to_mel(np.array(fmax)), n_mels + 2)
    hz = _mel_to_hz(mels)
    bins = np.floor((n_fft + 1) * hz / sr).astype(int)
    fb = np.zeros((n_mels, n_fft // 2 + 1), dtype=np.float32)
    for m in range(1, n_mels + 1):
        left, center, right = bins[m - 1], bins[m], bins[m + 1]
        if center > left:
            fb[m - 1, left:center] = (np.arange(left, center) - left) / (center - left)
        if right > center:
            fb[m - 1, center:right] = (right - np.arange(center, right)) / (right - center)
    return fb


def _dct_matrix(n_mfcc: int, n_mels: int) -> np.ndarray:
    n = np.arange(n_mels, dtype=np.float32)
    k = np.arange(n_mfcc, dtype=np.float32)[:, None]
    return np.cos(np.pi * k * (2.0 * n + 1.0) / (2.0 * n_mels)).astype(np.float32)


def wav_to_float32(wav_bytes: bytes) -> tuple[np.ndarray, int]:
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
        pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if wf.getnchannels() > 1:
            pcm = pcm.reshape(-1, wf.getnchannels()).mean(axis=1)
    return pcm, sr


def extract_embedding(audio: np.ndarray, sr: int = 16000) -> np.ndarray | None:
    """Compute a normalized MFCC + spectral speaker embedding from mono float32 audio."""
    if len(audio) < int(sr * 0.35):
        return None

    # Pre-emphasis filter to highlight vocal tract formants
    x = np.append(audio[0], audio[1:] - 0.97 * audio[:-1]).astype(np.float32)

    frame_len = int(sr * 0.025)  # 25ms
    hop = int(sr * 0.010)        # 10ms
    n_fft = 512
    n_frames = 1 + (len(x) - frame_len) // hop
    if n_frames < 8:
        return None

    idx = np.arange(frame_len)[None, :] + np.arange(n_frames)[:, None] * hop
    frames = x[idx] * np.hamming(frame_len).astype(np.float32)

    # Keep only voiced frames above 20% of median frame energy
    energies = np.sqrt(np.mean(frames ** 2, axis=1))
    thr = max(0.004, float(np.percentile(energies, 35)))
    voiced = frames[energies >= thr]
    if len(voiced) < 6:
        return None

    mag = np.abs(np.fft.rfft(voiced, n=n_fft)) ** 2
    fb = _mel_filterbank(n_fft, sr, n_mels=26)
    mel_e = np.maximum(1e-10, mag @ fb.T)
    log_mel = np.log(mel_e)

    # 18 MFCCs (skip c0 overall loudness so distance to mic doesn't break matching)
    dct = _dct_matrix(19, 26)
    mfcc = (log_mel @ dct.T)[:, 1:19]  # shape (T, 18)

    # Cepstral mean + std across voiced frames
    mean_v = np.mean(mfcc, axis=0)
    std_v = np.std(mfcc, axis=0)
    vec = np.concatenate([mean_v, std_v]).astype(np.float32)

    norm = float(np.linalg.norm(vec))
    if norm < 1e-6:
        return None
    return vec / norm


class VoiceprintStore:
    """Stores one or more owner voice embeddings (e.g. laptop mic + headset)."""

    def __init__(self, path: Path = VOICEPRINT_PATH, threshold: float = 0.80):
        self.path = path
        self.threshold = threshold
        self._profiles: list[dict] = []
        self.load()

    @property
    def has_voiceprint(self) -> bool:
        return len(self._profiles) > 0

    @property
    def profile_count(self) -> int:
        return len(self._profiles)

    def load(self) -> None:
        if not self.path.exists():
            self._profiles = []
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self._profiles = [p for p in data if isinstance(p, dict) and p.get("vec")]
        except Exception:
            self._profiles = []

    def _save(self) -> None:
        self.path.write_text(json.dumps(self._profiles, indent=2), encoding="utf-8")

    def clear(self) -> None:
        self._profiles = []
        if self.path.exists():
            try:
                self.path.unlink()
            except OSError:
                pass

    def enroll_wav(self, wav_bytes: bytes, label: str = "mic") -> bool:
        audio, sr = wav_to_float32(wav_bytes)
        emb = extract_embedding(audio, sr)
        if emb is None:
            return False
        self._profiles.append({"label": label, "vec": emb.tolist()})
        # Keep up to 6 most recent profiles (e.g. laptop mic + headset + room variations)
        self._profiles = self._profiles[-6:]
        self._save()
        return True

    def verify_audio(self, audio: np.ndarray, sr: int = 16000) -> tuple[bool, float]:
        """Return (is_owner, best_cosine_similarity) directly from a float32 audio array."""
        if not self._profiles:
            return True, 1.0
        emb = extract_embedding(audio, sr)
        if emb is None:
            return False, 0.0

        best = -1.0
        for p in self._profiles:
            ref = np.array(p["vec"], dtype=np.float32)
            if ref.shape == emb.shape:
                sim = float(np.dot(emb, ref))
                if sim > best:
                    best = sim
        return (best >= self.threshold), best

    def verify_wav(self, wav_bytes: bytes) -> tuple[bool, float]:
        """Return (is_owner, best_cosine_similarity)."""
        if not self._profiles:
            return True, 1.0
        audio, sr = wav_to_float32(wav_bytes)
        return self.verify_audio(audio, sr)
