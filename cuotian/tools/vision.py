"""On-demand screen vision (ONLY captures when explicitly requested by the user)."""

from __future__ import annotations

import base64

from cuotian.config import Settings


def capture_screen_png(max_width: int = 1600) -> bytes:
    """Capture the primary screen into PNG bytes using PySide6 (must run on GUI thread)."""
    from PySide6.QtCore import QBuffer, QIODevice, Qt
    from PySide6.QtGui import QGuiApplication

    screen = QGuiApplication.primaryScreen()
    if screen is None:
        raise RuntimeError("Walang mahanap na screen.")

    pixmap = screen.grabWindow(0)
    if pixmap.width() > max_width:
        pixmap = pixmap.scaledToWidth(max_width, Qt.TransformationMode.SmoothTransformation)

    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    pixmap.save(buf, "PNG")
    return bytes(buf.data())


def analyze_screen(png_bytes: bytes, question: str, cfg: Settings) -> str:
    """Send the screenshot + question to Gemini Vision (free tier) or OpenAI Vision."""
    q = (question or "Ano ang nakikita mo sa screen at may error ba? Ipaliwanag nang maikli.").strip()
    prompt = (
        f"You are {cfg.assistant_name}, answering '{cfg.user_title}' in natural Taglish. "
        "Keep the explanation concise, clear, and conversational (2-4 sentences) so it can be spoken out loud. "
        "If there is a code error on screen, point out the exact bug and how to fix it.\n\n"
        f"User question: {q}"
    )

    errors: list[str] = []

    # 1. Google Gemini Vision (free tier)
    gem = cfg.provider("gemini")
    if gem.enabled:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=gem.api_key)
            resp = client.models.generate_content(
                model=gem.model,
                contents=[
                    types.Part.from_bytes(data=png_bytes, mime_type="image/png"),
                    prompt,
                ],
            )
            text = (resp.text or "").strip()
            if text:
                return text
        except Exception as e:
            errors.append(f"gemini-vision: {e}")

    # 2. OpenAI Vision fallback
    oai = cfg.provider("openai")
    if oai.enabled:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=oai.api_key, timeout=cfg.request_timeout)
            b64 = base64.b64encode(png_bytes).decode("ascii")
            resp = client.chat.completions.create(
                model=oai.model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                        ],
                    }
                ],
            )
            text = (resp.choices[0].message.content or "").strip() if resp.choices else ""
            if text:
                return text
        except Exception as e:
            errors.append(f"openai-vision: {e}")

    if errors:
        return "Hindi ko mabasa ang screen ngayon: " + "; ".join(errors)
    return "Kailangan ng GEMINI_API_KEY (o OPENAI_API_KEY) para sa Screen Vision."
