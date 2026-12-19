"""Local hands-free wake word listener ('Hey Cuotian') with adaptive mic sensitivity."""

from __future__ import annotations

import difflib
import re
import threading
import time
from typing import Callable

import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16000

# Common phonetic spellings Whisper produces for "Cuotian" (pronounced "Koo-shan")
_CUOTIAN_ALIASES = (
    "cuotian",
    "coutian",
    "cushion",
    "caution",
    "quotient",
    "kushan",
    "kooshan",
    "cooshan",
    "cushon",
    "kushion",
    "kushon",
    "coshan",
    "koshan",
    "cuoshan",
    "cutian",
    "koo shan",
    "ku shan",
    "ko shan",
    "co shan",
    "question",
    "ocean",
)

_GREETINGS = ("hey", "hi", "hay", "a", "eh", "oy", "uy", "ok", "okay", "he", "ey")


def play_wake_chime() -> None:
    """Play a short futuristic two-tone cyan activation chime."""
    sr = 24000
    dur = 0.24
    t = np.linspace(0.0, dur, int(sr * dur), dtype=np.float32)

    env1 = np.exp(-((t - 0.04) / 0.045) ** 2) * (t < 0.14)
    env2 = np.exp(-((t - 0.14) / 0.055) ** 2) * (t >= 0.07)
    sig = (
        0.22 * env1 * (np.sin(2 * np.pi * 660 * t) + 0.3 * np.sin(2 * np.pi * 1320 * t))
        + 0.26 * env2 * (np.sin(2 * np.pi * 990 * t) + 0.35 * np.sin(2 * np.pi * 1980 * t))
    ).astype(np.float32)

    try:
        sd.play(sig, sr, blocking=True)
    except Exception:
        pass


def _clean_words(text: str) -> list[str]:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return [w for w in cleaned.split() if w]


def _normalize_audio(audio: np.ndarray) -> np.ndarray:
    """Gently boost quiet speech without amplifying background room noise."""
    peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
    if peak < 0.008:
        return audio
    gain = min(4.0, 0.85 / peak)
    return np.clip(audio * gain, -1.0, 1.0).astype(np.float32)


def extract_wake_command(text: str, wake_word: str = "hey cuotian") -> tuple[bool, str]:
    """Check if `text` contains the wake word.

    Returns `(matched, remaining_command_text)`.
    """
    words = _clean_words(text)
    if not words:
        return False, ""

    target = " ".join(_clean_words(wake_word))
    if not target:
        return False, ""

    joined = " ".join(words)

    # 1. Exact substring match
    idx = joined.find(target)
    if idx != -1:
        return True, joined[idx + len(target) :].strip()

    # 2. Phonetic alias match when wake word includes "cuotian" (pronounced "Koo-shan")
    if "cuotian" in target:
        for alias in _CUOTIAN_ALIASES:
            for g in _GREETINGS:
                phrase = f"{g} {alias}"
                pos = joined.find(phrase)
                if pos != -1:
                    return True, joined[pos + len(phrase) :].strip()
        # Standalone clear "cuotian" / "kooshan" / "kushan" when user speaks it directly
        for direct in ("cuotian", "coutian", "kooshan", "kushan", "cooshan", "cuoshan"):
            if direct in words:
                i = words.index(direct)
                return True, " ".join(words[i + 1 :]).strip()

    # 3. Fuzzy window match for any custom wake word
    target_parts = target.split()
    tlen = len(target_parts)
    for win in range(max(1, tlen - 1), tlen + 2):
        for i in range(0, max(0, len(words) - win + 1)):
            cand = " ".join(words[i : i + win])
            ratio = difflib.SequenceMatcher(None, cand, target).ratio()
            if ratio >= 0.74:
                return True, " ".join(words[i + win :]).strip()

    return False, ""


def is_clap_chunk(chunk: np.ndarray, min_peak: float = 0.22) -> bool:
    """Detect a sharp percussive clap impulse (high peak, high crest factor, crisp ZCR)."""
    if len(chunk) < 64:
        return False
    abs_c = np.abs(chunk)
    peak = float(np.max(abs_c))
    if peak < min_peak:
        return False
    rms = float(np.sqrt(np.mean(chunk ** 2))) + 1e-6
    crest = peak / rms
    active = chunk[abs_c > peak * 0.08]
    if len(active) < 8:
        return False
    zcr = float(np.mean(active[:-1] * active[1:] < 0))
    return crest >= 3.0 and zcr >= 0.14


class WakeWordListener:
    """Listens locally on the mic for the wake word and/or double-clap (👏 👏)."""

    def __init__(
        self,
        wake_word: str = "hey cuotian",
        model_size: str = "base",
        on_wake: Callable[[str], None] | None = None,
        on_status: Callable[[str], None] | None = None,
        speech_threshold: float = 0.005,
        clap_wake: bool = True,
        speaker_verify: Callable[[np.ndarray, int], bool] | None = None,
    ):
        self.wake_word = wake_word
        self.model_size = model_size
        self.on_wake = on_wake
        self.on_status = on_status
        self.base_threshold = max(0.002, speech_threshold)
        self.speech_threshold = self.base_threshold
        self.clap_wake = clap_wake
        self.speaker_verify = speaker_verify

        self._stop = threading.Event()
        self._paused = threading.Event()
        self._thread: threading.Thread | None = None
        self._model = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def pause(self) -> None:
        self._paused.set()

    def resume(self) -> None:
        self._paused.clear()

    def start(self) -> None:
        if self.is_running:
            return
        self._stop.clear()
        self._paused.clear()
        self._thread = threading.Thread(target=self._loop, name="cuotian-wake", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def _calibrate_noise_floor(self) -> None:
        """Measure 0.45s of room noise so threshold adapts to the user's mic."""
        samples: list[float] = []
        try:
            with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", blocksize=1024) as s:
                for _ in range(7):
                    if self._stop.is_set():
                        return
                    data, _ = s.read(1024)
                    samples.append(float(np.sqrt(np.mean(data ** 2))))
        except Exception:
            return
        if samples:
            ambient = float(np.median(samples))
            # Stay sensitive even from across the desk, but above steady fan/AC hum
            self.speech_threshold = max(self.base_threshold, min(0.018, ambient * 2.4 + 0.002))

    def _load_model(self):
        if self._model is not None:
            return self._model
        from faster_whisper import WhisperModel

        if self.on_status:
            self.on_status("loading")
        self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
        if self.on_status:
            self.on_status("ready")
        return self._model

    def _loop(self) -> None:
        try:
            model = self._load_model()
        except Exception as e:
            if self.on_status:
                self.on_status(f"error: {e}")
            return

        self._calibrate_noise_floor()

        while not self._stop.is_set():
            if self._paused.is_set():
                time.sleep(0.1)
                continue

            audio, clapped = self._capture_short_utterance()
            if self._stop.is_set() or self._paused.is_set():
                continue
            if clapped:
                self.pause()
                play_wake_chime()
                if self.on_wake:
                    self.on_wake("")
                continue
            if audio is None:
                continue

            boosted = _normalize_audio(audio)
            try:
                segments, _ = model.transcribe(
                    boosted,
                    beam_size=1,
                    best_of=1,
                    vad_filter=False,
                    initial_prompt=f"{self.wake_word}, Hey Cuotian, Cuotian.",
                )
                text = " ".join(seg.text for seg in segments).strip()
            except Exception:
                continue

            if not text:
                continue

            matched, remainder = extract_wake_command(text, self.wake_word)
            if matched and not self._paused.is_set() and not self._stop.is_set():
                # Enforce Speaker Lock on wake word too (unless Guest Mode is active)
                if self.speaker_verify and not self.speaker_verify(audio, SAMPLE_RATE):
                    continue
                self.pause()
                play_wake_chime()
                if self.on_wake:
                    self.on_wake(remainder)

    def _capture_short_utterance(self) -> tuple[np.ndarray | None, bool]:
        """Wait for a short speech burst OR a double-clap (👏 👏)."""
        frames: list[np.ndarray] = []
        pre_roll: list[np.ndarray] = []
        speaking = False
        last_voice = 0.0
        speech_start = 0.0
        last_clap = 0.0
        clapped = False
        done = threading.Event()

        def callback(indata: np.ndarray, _frames: int, _ti, _status) -> None:
            nonlocal speaking, last_voice, speech_start, last_clap, clapped
            if self._stop.is_set() or self._paused.is_set():
                done.set()
                return

            chunk = indata[:, 0].copy()
            now = time.monotonic()

            # Instant double-clap detection (0.16s .. 0.75s between 2 claps)
            if self.clap_wake and is_clap_chunk(chunk):
                gap = now - last_clap
                if 0.16 <= gap <= 0.75:
                    clapped = True
                    last_clap = 0.0
                    done.set()
                    return
                elif gap > 0.14:
                    last_clap = now

            rms = float(np.sqrt(np.mean(chunk ** 2)))

            if not speaking:
                pre_roll.append(chunk)
                if len(pre_roll) > 11:  # ~0.70s pre-roll so "Hey" is never clipped
                    pre_roll.pop(0)
                if rms >= self.speech_threshold:
                    speaking = True
                    speech_start = now
                    last_voice = now
                    frames.extend(pre_roll)
                    pre_roll.clear()
            else:
                frames.append(chunk)
                if rms >= self.speech_threshold * 0.8:
                    last_voice = now
                if (now - last_voice >= 0.65) or (now - speech_start >= 4.0):
                    done.set()

        try:
            with sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="float32",
                blocksize=1024,
                callback=callback,
            ):
                while not done.is_set() and not self._stop.is_set() and not self._paused.is_set():
                    done.wait(0.08)
        except Exception:
            time.sleep(0.5)
            return None, False

        if clapped:
            return None, True
        if not speaking or not frames:
            return None, False

        audio = np.concatenate(frames)
        if len(audio) < int(SAMPLE_RATE * 0.25):
            return None, False
        return audio.astype(np.float32), False
