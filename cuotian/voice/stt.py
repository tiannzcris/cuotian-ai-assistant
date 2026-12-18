"""Speech-to-Text with hallucination filtering and automatic fallback: Groq Whisper -> Gemini Audio."""

from __future__ import annotations

import io
import re

from cuotian.config import Settings

# Known phrases Whisper hallucinates on silence or background noise
_HALLUCINATIONS = {
    "thank you",
    "thank you.",
    "thanks for watching",
    "thanks for watching.",
    "thank you for watching",
    "thank you for watching.",
    "subscribe",
    "you",
    "bye",
    "bye.",
    "salamat",
    "salamat.",
    "maraming salamat",
    "maraming salamat.",
    "maraming salamat sa panonood",
    "subtitle",
    "subtitles",
    "mbc",
}


class STTError(Exception):
    pass


def _is_hallucination(text: str) -> bool:
    clean = re.sub(r"[^a-z0-9\s]", "", text.lower()).strip()
    if not clean or len(clean) <= 1:
        return True
    if text.strip().lower() in _HALLUCINATIONS or clean in _HALLUCINATIONS:
        return True
    return False


class Transcriber:
    def __init__(self, cfg: Settings):
        self.cfg = cfg

    def transcribe(self, wav_bytes: bytes) -> str:
        errors: list[str] = []

        # 1. Groq Whisper (fast, free tier, filtered against noise hallucinations)
        groq_cfg = self.cfg.provider("groq")
        if groq_cfg.enabled:
            try:
                text = self._transcribe_groq(wav_bytes, groq_cfg.api_key)
                return text  # empty string means silence/hallucination -> do not fallback
            except Exception as e:
                errors.append(f"groq-stt: {e}")

        # 2. Gemini Audio fallback (free tier, works even if user only has Gemini key)
        gemini_cfg = self.cfg.provider("gemini")
        if gemini_cfg.enabled:
            try:
                text = self._transcribe_gemini(wav_bytes, gemini_cfg.api_key, gemini_cfg.model)
                return "" if _is_hallucination(text) else text
            except Exception as e:
                errors.append(f"gemini-stt: {e}")

        if errors:
            raise STTError("Nag-fail ang voice transcription:\n" + "\n".join(errors))
        raise STTError("Walang available na STT provider. Maglagay ng GROQ_API_KEY o GEMINI_API_KEY sa .env.")

    def _transcribe_groq(self, wav_bytes: bytes, api_key: str) -> str:
        from openai import OpenAI

        client = OpenAI(
            api_key=api_key,
            base_url="https://api.groq.com/openai/v1",
            timeout=self.cfg.request_timeout,
            max_retries=0,
        )
        audio_file = io.BytesIO(wav_bytes)
        audio_file.name = "voice.wav"

        kwargs: dict = {
            "model": self.cfg.stt_model,
            "file": audio_file,
            "response_format": "verbose_json",
            "temperature": 0.0,
        }
        lang = (self.cfg.stt_language or "").strip().lower()
        if lang and lang != "auto":
            kwargs["language"] = lang

        resp = client.audio.transcriptions.create(**kwargs)
        text = (getattr(resp, "text", "") or "").strip()

        # Check Whisper segment confidence so silence/noise isn't treated as speech
        segments = getattr(resp, "segments", None) or []
        if segments:
            avg_no_speech = sum(
                float(s.get("no_speech_prob", 0.0) if isinstance(s, dict) else getattr(s, "no_speech_prob", 0.0))
                for s in segments
            ) / len(segments)
            if avg_no_speech > 0.65:
                return ""

        if _is_hallucination(text):
            return ""
        return text

    def _transcribe_gemini(self, wav_bytes: bytes, api_key: str, model: str) -> str:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model=model,
            contents=[
                types.Part.from_bytes(data=wav_bytes, mime_type="audio/wav"),
                "Transcribe this speech accurately in Tagalog, Taglish, or English. "
                "If there is only silence or background noise with no clear speech, output an empty string. "
                "Output ONLY the transcription text, nothing else.",
            ],
        )
        return (resp.text or "").strip()
