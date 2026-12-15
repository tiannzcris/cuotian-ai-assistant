"""Speech-to-Text with automatic fallback: Groq Whisper -> Gemini Audio."""

from __future__ import annotations

import io

from naitou.config import Settings


class STTError(Exception):
    pass


class Transcriber:
    def __init__(self, cfg: Settings):
        self.cfg = cfg

    def transcribe(self, wav_bytes: bytes) -> str:
        errors: list[str] = []

        # 1. Groq Whisper (fast, free tier, great with Taglish)
        groq_cfg = self.cfg.provider("groq")
        if groq_cfg.enabled:
            try:
                text = self._transcribe_groq(wav_bytes, groq_cfg.api_key)
                if text:
                    return text
            except Exception as e:
                errors.append(f"groq-stt: {e}")

        # 2. Gemini Audio fallback (free tier, works even if user only has Gemini key)
        gemini_cfg = self.cfg.provider("gemini")
        if gemini_cfg.enabled:
            try:
                text = self._transcribe_gemini(wav_bytes, gemini_cfg.api_key, gemini_cfg.model)
                if text:
                    return text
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
        resp = client.audio.transcriptions.create(
            model=self.cfg.stt_model,
            file=audio_file,
            prompt="Taglish, Tagalog, and English voice commands for Naitou assistant.",
        )
        return (getattr(resp, "text", "") or "").strip()

    def _transcribe_gemini(self, wav_bytes: bytes, api_key: str, model: str) -> str:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model=model,
            contents=[
                types.Part.from_bytes(data=wav_bytes, mime_type="audio/wav"),
                "Transcribe this speech accurately in its original language (Tagalog, Taglish, or English). "
                "Output ONLY the transcription text, nothing else.",
            ],
        )
        return (resp.text or "").strip()
