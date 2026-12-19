"""Glassy dark floating chat panel window (PySide6)."""

from __future__ import annotations

import html
import re
import threading

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from cuotian.brain import Brain, NoProviderAvailable
from cuotian.config import Settings
from cuotian.memory import MemoryStore
from cuotian.tools import (
    CodingResult,
    PendingCodingTask,
    analyze_screen,
    capture_screen_png,
    execute_action,
    is_cancel,
    is_confirm,
    parse_action,
    run_coding_agent,
)
from cuotian.tools.shortcuts import ShortcutStore, run_shortcut_steps
from cuotian.updater import UpdateInfo, check_for_updates
from cuotian.voice import (
    Speaker,
    STTError,
    Transcriber,
    VoiceprintStore,
    WakeWordListener,
    is_guest_disable_phrase,
    is_guest_enable_phrase,
    play_done_chime,
    play_error_tone,
    play_reminder_alarm,
    play_think_blip,
    play_wake_chime,
    record_utterance,
)


STATE_LABELS = {
    "idle": "idle",
    "listening": "nakikinig...",
    "thinking": "nag-iisip...",
    "speaking": "nagsasalita...",
    "claude": "Claude Code...",
}


def _hex_rgba(hx: str, alpha: float) -> str:
    hx = hx.lstrip("#")
    if len(hx) != 6:
        return f"rgba(34, 211, 238, {alpha})"
    r, g, b = int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha})"


def _format_text(text: str) -> str:
    s = html.escape(text)
    s = re.sub(
        r"```(?:\w*)\n?([\s\S]*?)```",
        lambda m: f"<pre style='background:rgba(0,0,0,0.45);padding:6px;border-radius:6px;font-family:Consolas;'>{m.group(1).strip()}</pre>",
        s,
    )
    s = re.sub(
        r"`([^`]+)`",
        r"<code style='background:rgba(0,0,0,0.4);padding:1px 4px;border-radius:4px;font-family:Consolas;'>\1</code>",
        s,
    )
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    return s.replace("\n", "<br>")


class _AskWorker(QThread):
    finished_reply = Signal(object)
    failed = Signal(str)

    def __init__(self, brain: Brain, text: str):
        super().__init__()
        self.brain = brain
        self.text = text

    def run(self) -> None:
        try:
            reply = self.brain.ask(self.text)
            self.finished_reply.emit(reply)
        except NoProviderAvailable as e:
            self.failed.emit(str(e))
        except Exception as e:
            self.failed.emit(f"Unexpected error: {e}")


class _ListenWorker(QThread):
    level = Signal(float)
    transcribing = Signal()
    finished_text = Signal(str)
    ignored_speaker = Signal(float)
    no_speech = Signal()
    failed = Signal(str)

    def __init__(
        self,
        transcriber: Transcriber,
        speech_threshold: float = 0.010,
        voiceprint: VoiceprintStore | None = None,
        verify_owner: bool = False,
    ):
        super().__init__()
        self.transcriber = transcriber
        self.speech_threshold = speech_threshold
        self.voiceprint = voiceprint
        self.verify_owner = verify_owner
        self._stop = threading.Event()

    def stop_recording(self) -> None:
        self._stop.set()

    def run(self) -> None:
        try:
            wav = record_utterance(
                on_level=lambda lv: self.level.emit(lv),
                stop_event=self._stop,
                speech_threshold=self.speech_threshold,
            )
            if not wav:
                self.no_speech.emit()
                return
            if self.verify_owner and self.voiceprint and self.voiceprint.has_voiceprint:
                is_owner, score = self.voiceprint.verify_wav(wav)
                if not is_owner:
                    self.ignored_speaker.emit(score)
                    return
            self.transcribing.emit()
            text = self.transcriber.transcribe(wav)
            if text:
                self.finished_text.emit(text)
            else:
                self.no_speech.emit()
        except STTError as e:
            self.failed.emit(str(e))
        except Exception as e:
            self.failed.emit(f"Mic / STT error: {e}")


class _EnrollWorker(QThread):
    level = Signal(float)
    finished_enroll = Signal(bool, int)

    def __init__(self, voiceprint: VoiceprintStore, speech_threshold: float = 0.010):
        super().__init__()
        self.voiceprint = voiceprint
        self.speech_threshold = speech_threshold
        self._stop = threading.Event()

    def run(self) -> None:
        wav = record_utterance(
            on_level=lambda lv: self.level.emit(lv),
            stop_event=self._stop,
            silence_seconds=1.6,
            max_seconds=10.0,
            no_speech_timeout=8.0,
            speech_threshold=self.speech_threshold,
        )
        if not wav:
            self.finished_enroll.emit(False, self.voiceprint.profile_count)
            return
        ok = self.voiceprint.enroll_wav(wav, label="mic")
        self.finished_enroll.emit(ok, self.voiceprint.profile_count)


class _SpeakWorker(QThread):
    level = Signal(float)
    done = Signal()

    def __init__(self, speaker: Speaker, text: str = "", clip_name: str = ""):
        super().__init__()
        self.speaker = speaker
        self.text = text
        self.clip_name = clip_name

    def run(self) -> None:
        try:
            if self.clip_name:
                self.speaker.play_clip(
                    self.clip_name,
                    fallback_text=self.text,
                    on_level=lambda lv: self.level.emit(lv),
                )
            else:
                self.speaker.speak(self.text, on_level=lambda lv: self.level.emit(lv))
        except Exception:
            pass
        finally:
            self.done.emit()


class _CodingWorker(QThread):
    finished_coding = Signal(object)

    def __init__(self, pending: PendingCodingTask):
        super().__init__()
        self.pending = pending

    def run(self) -> None:
        res = run_coding_agent(
            self.pending.agent, self.pending.project_path, self.pending.task
        )
        self.finished_coding.emit(res)


class _VisionWorker(QThread):
    finished_vision = Signal(str)

    def __init__(self, png_bytes: bytes, question: str, cfg: Settings):
        super().__init__()
        self.png_bytes = png_bytes
        self.question = question
        self.cfg = cfg

    def run(self) -> None:
        answer = analyze_screen(self.png_bytes, self.question, self.cfg)
        self.finished_vision.emit(answer)


class _UpdateCheckWorker(QThread):
    finished_check = Signal(object, bool)

    def __init__(self, manual: bool = False):
        super().__init__()
        self.manual = manual

    def run(self) -> None:
        info = check_for_updates()
        self.finished_check.emit(info, self.manual)


class ChatPanel(QWidget):
    state_changed = Signal(str)
    audio_level = Signal(float)
    bot_replied = Signal()
    notify_requested = Signal(str, str)
    guest_mode_changed = Signal(bool)
    _wake_triggered = Signal(str)

    def __init__(self, brain: Brain, cfg: Settings, memory: MemoryStore | None = None):
        super().__init__()
        self.brain = brain
        self.cfg = cfg
        self.memory = memory
        self.theme_color = cfg.orb_color
        self.tts_enabled = cfg.tts_enabled
        self.wake_enabled = cfg.wake_word_enabled
        self.speaker_lock = cfg.speaker_lock
        self.guest_mode = False
        self.transcriber = Transcriber(cfg)
        self.speaker = Speaker(voice=cfg.tts_voice, rate=cfg.tts_rate, effect=cfg.tts_effect)
        self.shortcuts = ShortcutStore()
        self.voiceprint = VoiceprintStore(threshold=cfg.speaker_threshold)
        self._worker: _AskWorker | None = None
        self._listen_worker: _ListenWorker | None = None
        self._enroll_worker: _EnrollWorker | None = None
        self._speak_worker: _SpeakWorker | None = None
        self._coding_worker: _CodingWorker | None = None
        self._vision_worker: _VisionWorker | None = None
        self._update_worker: _UpdateCheckWorker | None = None
        self._pending_coding: PendingCodingTask | None = None
        self._listen_after_speak = False
        self._reminder_timers: list[QTimer] = []
        self._guest_timer = QTimer(self)
        self._guest_timer.setSingleShot(True)
        self._guest_timer.timeout.connect(self._on_guest_timeout)
        self._me_bubbles: list[QLabel] = []

        self._wake_triggered.connect(self._on_wake_triggered)
        self._wake = WakeWordListener(
            wake_word=cfg.wake_word,
            model_size=cfg.wake_model,
            speech_threshold=cfg.mic_sensitivity,
            clap_wake=cfg.clap_wake,
            speaker_verify=self._verify_wake_speaker,
            on_wake=lambda rem: self._wake_triggered.emit(rem),
        )

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(360, 440)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(0)

        # ---- Header ----
        hdr = QWidget()
        hdr_lay = QHBoxLayout(hdr)
        hdr_lay.setContentsMargins(12, 10, 10, 10)
        hdr_lay.setSpacing(8)

        self._dot = QLabel()
        self._dot.setFixedSize(9, 9)
        hdr_lay.addWidget(self._dot)

        self._title = QLabel(cfg.assistant_name.upper())
        self._title.setStyleSheet("color:#f1f5f9; font-weight:700; font-size:13px; letter-spacing:1px;")
        hdr_lay.addWidget(self._title)

        self._state_lbl = QLabel("idle")
        self._state_lbl.setStyleSheet("color:#94a3b8; font-size:11px;")
        hdr_lay.addWidget(self._state_lbl)
        hdr_lay.addStretch()

        self._prov = QComboBox()
        self._prov.addItem("Auto", "auto")
        for name in brain.all_provider_names:
            self._prov.addItem(name, name)
        self._prov.currentIndexChanged.connect(self._on_provider_changed)
        self._prov.setStyleSheet(
            """
            QComboBox {
                background: rgba(255,255,255,0.08);
                color: #cbd5e1;
                border: 1px solid rgba(255,255,255,0.14);
                border-radius: 6px;
                padding: 2px 8px;
                font-size: 11px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                background: #0b1424; color: #e2e8f0;
                selection-background-color: rgba(34,211,238,0.25);
            }
            """
        )
        hdr_lay.addWidget(self._prov)

        btn_style = (
            "QPushButton { background: transparent; color: #94a3b8; border: none; "
            "border-radius: 6px; font-size: 14px; } "
            "QPushButton:hover { background: rgba(255,255,255,0.12); color: #fff; }"
        )
        btn_reset = QPushButton("↺")
        btn_reset.setToolTip("Reset usapan")
        btn_reset.setFixedSize(26, 26)
        btn_reset.setStyleSheet(btn_style)
        btn_reset.clicked.connect(self._on_reset)
        hdr_lay.addWidget(btn_reset)

        self._btn_tts = QPushButton("🔊" if self.tts_enabled else "🔇")
        self._btn_tts.setToolTip("Mute / Unmute boses ni " + cfg.assistant_name)
        self._btn_tts.setFixedSize(26, 26)
        self._btn_tts.setStyleSheet(btn_style)
        self._btn_tts.clicked.connect(self._toggle_tts)
        hdr_lay.addWidget(self._btn_tts)

        btn_close = QPushButton("×")
        btn_close.setToolTip("Isara")
        btn_close.setFixedSize(26, 26)
        btn_close.setStyleSheet(btn_style)
        btn_close.clicked.connect(self.hide)
        hdr_lay.addWidget(btn_close)

        self._hdr = hdr
        root.addWidget(hdr)

        # ---- Messages scroll area ----
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet(
            """
            QScrollArea { background: transparent; }
            QScrollBar:vertical { background: transparent; width: 6px; margin: 4px 2px; }
            QScrollBar::handle:vertical { background: rgba(255,255,255,0.16); border-radius: 3px; min-height: 20px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
            """
        )
        self._msg_container = QWidget()
        self._msg_container.setStyleSheet("background: transparent;")
        self._msg_lay = QVBoxLayout(self._msg_container)
        self._msg_lay.setContentsMargins(12, 10, 12, 10)
        self._msg_lay.setSpacing(8)
        self._msg_lay.addStretch()
        self._scroll.setWidget(self._msg_container)
        root.addWidget(self._scroll, 1)

        # ---- Input footer ----
        ftr = QWidget()
        ftr_lay = QHBoxLayout(ftr)
        ftr_lay.setContentsMargins(10, 10, 10, 10)
        ftr_lay.setSpacing(6)

        self._inp = QLineEdit()
        self._inp.setPlaceholderText("Mag-type ng mensahe...")
        self._inp.returnPressed.connect(self._on_send)
        self._inp.setStyleSheet(
            """
            QLineEdit {
                background: rgba(255,255,255,0.07);
                color: #f1f5f9;
                border: 1px solid rgba(255,255,255,0.12);
                border-radius: 10px;
                padding: 7px 11px;
                font-size: 13px;
            }
            QLineEdit:focus { border-color: rgba(34,211,238,0.55); }
            """
        )
        ftr_lay.addWidget(self._inp, 1)

        act_style = (
            "QPushButton { background: rgba(255,255,255,0.10); color: #e2e8f0; "
            "border: none; border-radius: 10px; font-size: 14px; } "
            "QPushButton:hover { background: rgba(255,255,255,0.20); }"
        )
        self._btn_send = QPushButton("➤")
        self._btn_send.setFixedSize(34, 34)
        self._btn_send.setStyleSheet(act_style)
        self._btn_send.clicked.connect(self._on_send)
        ftr_lay.addWidget(self._btn_send)

        self._btn_mic_base_style = act_style
        self._btn_mic = QPushButton("🎤")
        self._btn_mic.setToolTip("Magsalita (auto-stop kapag tapos na)")
        self._btn_mic.setFixedSize(34, 34)
        self._btn_mic.setStyleSheet(act_style)
        self._btn_mic.clicked.connect(self.toggle_listen)
        ftr_lay.addWidget(self._btn_mic)

        self._ftr = ftr
        root.addWidget(ftr)

        self.set_theme_color(self.theme_color)

        # Welcome message + preload instant "Yes boss?" clip + greet & auto-listen on launch
        if brain.provider_names:
            wake_hint = f' · Sabihin ang "{cfg.wake_word.title()}"' if self.wake_enabled else ""
            greet = f"{cfg.assistant_name} online, {cfg.user_title}! Ano ang gagawin natin?"
            self.add_message(
                "bot",
                greet,
                " → ".join(brain.provider_names) + wake_hint,
            )
            if self.speaker_lock and not self.voiceprint.has_voiceprint:
                self.add_message(
                    "bot",
                    "🔒 Naka-default ON ang Speaker Lock. Right-click orb → **🎙️ Enroll My Voice** para ikaw lang ang pakinggan!",
                    "tip",
                )
            threading.Thread(
                target=self.speaker.preload_clip,
                args=("yes_boss", f"Yes {cfg.user_title}?"),
                daemon=True,
            ).start()
            QTimer.singleShot(350, lambda: self._greet_and_listen(greet))
        else:
            self.add_message("err", "Walang naka-setup na AI provider sa .env file.")

        if self.wake_enabled:
            self._wake.start()

        # Silent background update check 4 seconds after launch
        QTimer.singleShot(4000, lambda: self.check_updates_now(manual=False))

    def set_theme_color(self, hex_color: str) -> None:
        self.theme_color = hex_color
        self._dot.setStyleSheet(f"background:{hex_color}; border-radius:4px;")
        self._hdr.setStyleSheet(f"border-bottom: 1px solid {_hex_rgba(hex_color, 0.22)};")
        self._ftr.setStyleSheet(f"border-top: 1px solid {_hex_rgba(hex_color, 0.22)};")
        for b in self._me_bubbles:
            b.setStyleSheet(self._me_bubble_style())
        self.update()

    def _me_bubble_style(self) -> str:
        return (
            f"background: {_hex_rgba(self.theme_color, 0.22)}; "
            f"border: 1px solid {_hex_rgba(self.theme_color, 0.40)}; "
            "color: #f1f5f9; border-radius: 12px; padding: 8px 11px; font-size: 13px;"
        )

    def _set_state(self, state: str) -> None:
        self._state_lbl.setText(STATE_LABELS.get(state, state))
        self.state_changed.emit(state)
        if state == "idle" and self.wake_enabled:
            self._wake.resume()
        elif state in ("listening", "thinking", "speaking", "claude"):
            self._wake.pause()

    def add_message(self, who: str, text: str, meta: str = "") -> None:
        row = QWidget()
        row.setStyleSheet("background: transparent;")
        rlay = QVBoxLayout(row)
        rlay.setContentsMargins(0, 0, 0, 0)
        rlay.setSpacing(2)

        bubble = QLabel(_format_text(text))
        bubble.setWordWrap(True)
        bubble.setTextFormat(Qt.TextFormat.RichText)
        bubble.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        bubble.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)

        if who == "me":
            bubble.setStyleSheet(self._me_bubble_style())
            self._me_bubbles.append(bubble)
            rlay.setAlignment(Qt.AlignmentFlag.AlignRight)
        elif who == "err":
            bubble.setStyleSheet(
                "background: rgba(239,68,68,0.20); border: 1px solid rgba(239,68,68,0.45); "
                "color: #fecaca; border-radius: 12px; padding: 8px 11px; font-size: 13px;"
            )
            rlay.setAlignment(Qt.AlignmentFlag.AlignLeft)
        else:
            bubble.setStyleSheet(
                "background: rgba(255,255,255,0.07); color: #e2e8f0; "
                "border-radius: 12px; padding: 8px 11px; font-size: 13px;"
            )
            rlay.setAlignment(Qt.AlignmentFlag.AlignLeft)

        # Compute exact wrapped width & height so Qt never clips the last line
        max_w = 270
        bubble.ensurePolished()
        natural_w = bubble.sizeHint().width()
        target_w = min(max_w, max(60, natural_w))
        bubble.setFixedWidth(target_w)
        h = bubble.heightForWidth(target_w)
        if h > 0:
            bubble.setMinimumHeight(h)

        rlay.addWidget(bubble)

        if meta:
            mlbl = QLabel(meta)
            mlbl.setStyleSheet("color: #64748b; font-size: 10px; padding: 0 4px;")
            rlay.addWidget(mlbl)

        # Insert before the bottom stretch
        self._msg_lay.insertWidget(self._msg_lay.count() - 1, row)
        QTimer.singleShot(30, self._scroll_bottom)

    def _scroll_bottom(self) -> None:
        bar = self._scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _on_provider_changed(self) -> None:
        val = self._prov.currentData()
        self.brain.forced = None if val == "auto" else val

    def _on_reset(self) -> None:
        self.brain.reset()
        self._me_bubbles.clear()
        while self._msg_lay.count() > 1:
            item = self._msg_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.add_message("bot", f"Na-reset na ang usapan, {self.cfg.user_title}. Ano ang bago?")

    def _on_send(self) -> None:
        text = self._inp.text().strip()
        if not text:
            return
        self._inp.clear()
        self.send_text(text)

    def _greet_and_listen(self, greet_text: str) -> None:
        if self.tts_enabled:
            self._speak(greet_text, listen_after=True)
        else:
            self.toggle_listen()

    def _speak(self, text: str, clip_name: str = "", listen_after: bool = False) -> None:
        self._listen_after_speak = listen_after
        if self.tts_enabled and (text.strip() or clip_name):
            self._set_state("speaking")
            self._speak_worker = _SpeakWorker(self.speaker, text=text, clip_name=clip_name)
            self._speak_worker.level.connect(self.audio_level.emit)
            self._speak_worker.done.connect(self._on_speak_done)
            self._speak_worker.start()
        else:
            if listen_after:
                self._listen_after_speak = False
                self.toggle_listen()
            else:
                self._set_state("speaking")
                QTimer.singleShot(1100, self._on_speak_done)

    def _verify_wake_speaker(self, audio, sr: int) -> bool:
        if not self.speaker_lock or self.guest_mode or not self.voiceprint.has_voiceprint:
            return True
        ok, _ = self.voiceprint.verify_audio(audio, sr)
        return ok

    def _select_provider(self, name: str) -> None:
        idx = self._prov.findData(name)
        if idx >= 0:
            self._prov.setCurrentIndex(idx)
        else:
            self.brain.forced = None if name == "auto" else name

    def send_text(self, text: str) -> None:
        if not text or (self._worker and self._worker.isRunning()) or (
            self._coding_worker and self._coding_worker.isRunning()
        ):
            return
        self.speaker.stop()

        # Quick slash commands inside the orb chat panel (/use, /auto, /providers)
        if text.startswith("/"):
            cmd, _, arg = text.partition(" ")
            cmd = cmd.lower()
            arg = arg.strip().lower()
            if cmd == "/auto":
                self.add_message("me", text)
                self._select_provider("auto")
                self.add_message("bot", "🔁 Balik sa **Auto-switch** mode.", "providers")
                return
            if cmd == "/use":
                self.add_message("me", text)
                if arg in self.brain.all_provider_names:
                    self._select_provider(arg)
                    self.add_message("bot", f"🧠 Lumipat na kay **{arg}**.", "provider switched")
                elif arg == "claude_cli":
                    self.add_message(
                        "err",
                        "Hindi pa naka-install ang Claude Code CLI. I-run muna sa terminal:\n"
                        "`npm install -g @anthropic-ai/claude-code` tapos i-run ang `claude` para mag-login sa Claude subscription mo.",
                    )
                elif arg == "codex_cli":
                    self.add_message(
                        "err",
                        "Hindi pa naka-install ang Codex CLI. I-run muna sa terminal:\n"
                        "`npm install -g @openai/codex` tapos i-run ang `codex` para mag-login sa ChatGPT subscription mo.",
                    )
                else:
                    avail = ", ".join(self.brain.all_provider_names)
                    self.add_message("err", f"Hindi available: `{arg}`. Pagpipilian: {avail}")
                return
            if cmd == "/providers":
                self.add_message("me", text)
                lines = [f"• **{n}** (`{m}`) — {st}" for n, m, st in self.brain.status()]
                self.add_message("bot", "\n".join(lines), "providers")
                return

        # Check pending Claude Code / Codex confirmation first
        if self._pending_coding is not None:
            pending = self._pending_coding
            self._pending_coding = None
            if is_confirm(text):
                self.add_message("me", text)
                self._start_coding(pending)
                return
            if is_cancel(text):
                self.add_message("me", text)
                msg = f"Okay {self.cfg.user_title}, kinansel ko na."
                self.add_message("bot", msg)
                self._speak(msg)
                return

        # Guest mode voice commands ("kausapin mo din tong kaibigan ko" / "ako na ulit")
        if is_guest_enable_phrase(text):
            self.add_message("me", text)
            self.set_guest_mode(True)
            msg = f"Sige {self.cfg.user_title}, naka-Guest Mode na ako! Puwede nang magsalita ang kasama mo."
            self.add_message("bot", msg, "guest mode ON")
            self._speak(msg)
            return
        if is_guest_disable_phrase(text):
            self.add_message("me", text)
            self.set_guest_mode(False)
            msg = f"Copy {self.cfg.user_title}, balik na sa Solo Mode. Ikaw na lang ulit ang pakikinggan ko."
            self.add_message("bot", msg, "speaker lock ON")
            self._speak(msg)
            return

        # Instant Vocal Shortcuts (codewords -> 0ms AI latency!)
        self.shortcuts.load()
        sc = self.shortcuts.match(text)
        if sc is not None:
            self.add_message("me", text)
            results = run_shortcut_steps(sc.steps, self.cfg)
            if self.cfg.sfx_enabled:
                play_done_chime()
            details = "\n".join(f"⚡ {r}" for r in results) if results else ""
            display = f"{sc.reply}\n\n{details}".strip()
            self.add_message("bot", display, f'shortcut · "{sc.phrase}"')
            self.bot_replied.emit()
            self._speak(sc.reply)
            return

        self.add_message("me", text)
        self._inp.setEnabled(False)
        self._btn_send.setEnabled(False)
        self._set_state("thinking")

        self._worker = _AskWorker(self.brain, text)
        self._worker.finished_reply.connect(self._on_reply)
        self._worker.failed.connect(self._on_error)
        self._worker.start()
        if self.cfg.sfx_enabled:
            play_think_blip()

    def _start_coding(self, pending: PendingCodingTask) -> None:
        label = "Codex CLI" if "codex" in pending.agent else "Claude Code"
        self.add_message("bot", f"🛠️ Pinapagawa ko na kay **{label}** sa `{pending.project_path.name}`...", label)
        self._inp.setEnabled(False)
        self._btn_send.setEnabled(False)
        self._set_state("claude")

        self._coding_worker = _CodingWorker(pending)
        self._coding_worker.finished_coding.connect(self._on_coding_done)
        self._coding_worker.start()

    def _on_coding_done(self, res: CodingResult) -> None:
        self._inp.setEnabled(True)
        self._btn_send.setEnabled(True)
        if self.isVisible():
            self._inp.setFocus()

        label = "Codex CLI" if res.agent == "codex" else "Claude Code"
        if res.ok:
            if self.cfg.sfx_enabled:
                play_done_chime()
            self.add_message("bot", f"✅ Tapos na si **{label}** sa `{res.project}`:\n\n{res.output}", label)
            spoken = f"Tapos na {self.cfg.user_title}! Natapos na ni {label} ang task sa project na {res.project}."
        else:
            if self.cfg.sfx_enabled:
                play_error_tone()
            self.add_message("err", res.output, label)
            spoken = f"May problema sa {label}, {self.cfg.user_title}. Tingnan mo sa chat ang detalye."

        self.bot_replied.emit()
        self._speak(spoken)

    def _schedule_reminder(self, seconds: float, message: str) -> None:
        timer = QTimer(self)
        timer.setSingleShot(True)

        def _fire() -> None:
            if timer in self._reminder_timers:
                self._reminder_timers.remove(timer)
            if self.cfg.sfx_enabled:
                play_reminder_alarm()
            alert_text = f"⏰ **Paalala ({self.cfg.user_title}):** {message}"
            self.add_message("bot", alert_text, "reminder")
            self.bot_replied.emit()
            self.notify_requested.emit(f"{self.cfg.assistant_name} Reminder", message)
            self._speak(f"{self.cfg.user_title}, paalala lang: {message}")

        timer.timeout.connect(_fire)
        timer.start(int(max(1.0, seconds) * 1000))
        self._reminder_timers.append(timer)

    def _start_vision(self, question: str) -> None:
        self._inp.setEnabled(False)
        self._btn_send.setEnabled(False)
        self._set_state("thinking")
        try:
            png = capture_screen_png()
        except Exception as e:
            self._on_error(f"Screen capture failed: {e}")
            return
        self._vision_worker = _VisionWorker(png, question, self.cfg)
        self._vision_worker.finished_vision.connect(self._on_vision_done)
        self._vision_worker.start()

    def _on_vision_done(self, answer: str) -> None:
        self._inp.setEnabled(True)
        self._btn_send.setEnabled(True)
        if self.isVisible():
            self._inp.setFocus()
        if self.cfg.sfx_enabled:
            play_done_chime()
        self.add_message("bot", f"👁️ {answer}", "screen vision")
        self.bot_replied.emit()
        self._speak(answer)

    def _on_reply(self, reply) -> None:
        meta = reply.provider + (" · switched" if reply.errors else "")
        clean_text, action = parse_action(reply.text)

        self._inp.setEnabled(True)
        self._btn_send.setEnabled(True)
        if self.isVisible():
            self._inp.setFocus()

        if action is not None:
            outcome = execute_action(action, self.cfg, memory=self.memory)
            if outcome.memory_changed:
                self.brain.refresh_system_prompt()

            if outcome.pending_coding is not None:
                if self.cfg.coding_confirm:
                    self._pending_coding = outcome.pending_coding
                    self.add_message("bot", outcome.message, meta)
                    self.bot_replied.emit()
                    self._speak(outcome.message)
                else:
                    self._start_coding(outcome.pending_coding)
                return

            if outcome.vision is not None:
                self.add_message("bot", outcome.message, f"{meta} · vision")
                self._start_vision(outcome.vision.question)
                return

            if outcome.reminder is not None:
                self._schedule_reminder(outcome.reminder.seconds, outcome.reminder.message)

            display = f"{clean_text}\n\n⚙️ {outcome.message}" if clean_text else f"⚙️ {outcome.message}"
            self.add_message("bot", display, f"{meta} · {action.tool}")
            self.bot_replied.emit()
            self._speak(clean_text or outcome.message)
            return

        self.add_message("bot", clean_text, meta)
        self.bot_replied.emit()
        self._speak(clean_text)

    def _on_speak_done(self) -> None:
        if self._listen_after_speak:
            self._listen_after_speak = False
            self.toggle_listen()
            return
        if (
            not (self._listen_worker and self._listen_worker.isRunning())
            and not (self._worker and self._worker.isRunning())
            and not (self._coding_worker and self._coding_worker.isRunning())
            and not (self._vision_worker and self._vision_worker.isRunning())
        ):
            self._set_state("idle")

    def _on_error(self, err: str) -> None:
        if self.cfg.sfx_enabled:
            play_error_tone()
        self.add_message("err", err)
        self._inp.setEnabled(True)
        self._btn_send.setEnabled(True)
        if self.isVisible():
            self._inp.setFocus()
        self._set_state("idle")

    def trigger_hotkey_listen(self) -> None:
        """Called when the global hotkey (Alt+C) or tray Listen is pressed."""
        if self._listen_worker and self._listen_worker.isRunning():
            self._listen_worker.stop_recording()
            return
        if self._speak_worker and self._speak_worker.isRunning():
            return
        if self.tts_enabled:
            self._speak(f"Yes {self.cfg.user_title}?", clip_name="yes_boss", listen_after=True)
        else:
            if self.cfg.sfx_enabled:
                play_wake_chime(blocking=False)
            self.toggle_listen()

    # ---- Voice (STT & TTS controls) ----
    def _toggle_tts(self) -> None:
        self.tts_enabled = not self.tts_enabled
        self._btn_tts.setText("🔊" if self.tts_enabled else "🔇")
        if not self.tts_enabled:
            self.speaker.stop()
            self._on_speak_done()

    def toggle_listen(self) -> None:
        if self._listen_worker and self._listen_worker.isRunning():
            self._listen_worker.stop_recording()
            return
        if self._worker and self._worker.isRunning():
            return

        self.speaker.stop()
        self._set_state("listening")
        self._btn_mic.setText("⏹")
        self._btn_mic.setStyleSheet(
            "QPushButton { background: rgba(239,68,68,0.75); color: #fff; "
            "border: none; border-radius: 10px; font-size: 14px; } "
            "QPushButton:hover { background: rgba(239,68,68,0.95); }"
        )

        verify = self.speaker_lock and not self.guest_mode and self.voiceprint.has_voiceprint
        self._listen_worker = _ListenWorker(
            self.transcriber,
            speech_threshold=self.cfg.mic_sensitivity,
            voiceprint=self.voiceprint,
            verify_owner=verify,
        )
        self._listen_worker.level.connect(self.audio_level.emit)
        self._listen_worker.transcribing.connect(lambda: self._set_state("thinking"))
        self._listen_worker.finished_text.connect(self._on_heard)
        self._listen_worker.ignored_speaker.connect(self._on_ignored_speaker)
        self._listen_worker.no_speech.connect(self._on_no_speech)
        self._listen_worker.failed.connect(self._on_listen_error)
        self._listen_worker.start()

    def _on_ignored_speaker(self, score: float) -> None:
        self._reset_mic_btn()
        self._set_state("idle")
        self.add_message(
            "bot",
            f"🔒 Hindi ko boses mo ang narinig (match {int(score * 100)}%). "
            'Sabihin ang **"guest mode"** para makinig sa iba.',
            "speaker lock",
        )

    def set_speaker_lock(self, enabled: bool) -> None:
        self.speaker_lock = enabled
        if enabled and not self.voiceprint.has_voiceprint:
            self.add_message(
                "bot",
                "🔒 Naka-ON ang Speaker Lock, pero wala ka pang voiceprint. "
                "Right-click sa orb → **🎙️ Enroll My Voice** para makilala ko ang boses mo!",
            )

    def set_guest_mode(self, enabled: bool) -> None:
        self.guest_mode = enabled
        self.guest_mode_changed.emit(enabled)
        if enabled:
            # Auto-revert to owner-only after 5 minutes of Guest Mode
            self._guest_timer.start(5 * 60 * 1000)
        else:
            self._guest_timer.stop()

    def _on_guest_timeout(self) -> None:
        if self.guest_mode:
            self.guest_mode = False
            self.guest_mode_changed.emit(False)

    def start_voice_enrollment(self) -> None:
        if self._enroll_worker and self._enroll_worker.isRunning():
            return
        self.speaker.stop()
        self.add_message(
            "bot",
            "🎙️ **Voice Enrollment:** Magsalita ka ngayon ng 3–5 segundo (hal. "
            '"Hey Cuotian, ako ang boss mo, kilalanin mo ang boses ko kahit may ingay sa paligid"). '
            "Puwede mo rin itong ulitin kapag naka-headset ka para pareho kong kilala!",
            "enrolling...",
        )
        self._set_state("listening")
        self._enroll_worker = _EnrollWorker(self.voiceprint, speech_threshold=self.cfg.mic_sensitivity)
        self._enroll_worker.level.connect(self.audio_level.emit)
        self._enroll_worker.finished_enroll.connect(self._on_enroll_done)
        self._enroll_worker.start()

    def _on_enroll_done(self, ok: bool, count: int) -> None:
        self._set_state("idle")
        if ok:
            self.speaker_lock = True
            if self.cfg.sfx_enabled:
                play_done_chime()
            msg = f"✅ Kilala ko na ang boses mo, {self.cfg.user_title}! ({count} mic profile saved). Naka-ON na ang Speaker Lock."
            self.add_message("bot", msg, "voiceprint saved")
            self._speak(f"Kilala ko na ang boses mo, {self.cfg.user_title}! Naka-on na ang speaker lock.")
        else:
            self.add_message("err", "Walang malinaw na boses na narinig. Subukan ulit ang Enroll My Voice.")

    def _reset_mic_btn(self) -> None:
        self._btn_mic.setText("🎤")
        self._btn_mic.setStyleSheet(self._btn_mic_base_style)

    def _on_heard(self, text: str) -> None:
        self._reset_mic_btn()
        self.send_text(text)

    def _on_no_speech(self) -> None:
        self._reset_mic_btn()
        self._set_state("idle")

    def _on_listen_error(self, err: str) -> None:
        self._reset_mic_btn()
        self.add_message("err", err)
        self._set_state("idle")

    def set_wake_enabled(self, enabled: bool) -> None:
        self.wake_enabled = enabled
        if enabled:
            if not self._wake.is_running:
                self._wake.start()
            else:
                self._wake.resume()
        else:
            self._wake.pause()

    def _on_wake_triggered(self, remainder: str) -> None:
        if len(remainder.strip()) >= 3:
            self.send_text(remainder.strip())
        elif self.tts_enabled:
            self._speak(f"Yes {self.cfg.user_title}?", clip_name="yes_boss", listen_after=True)
        else:
            self.toggle_listen()

    def check_updates_now(self, manual: bool = True) -> None:
        if self._update_worker and self._update_worker.isRunning():
            return
        self._update_worker = _UpdateCheckWorker(manual=manual)
        self._update_worker.finished_check.connect(self._on_update_checked)
        self._update_worker.start()

    def _on_update_checked(self, info: UpdateInfo, manual: bool) -> None:
        if info.update_available and info.latest:
            msg = (
                f"⬆️ **May bagong update si {self.cfg.assistant_name}!** "
                f"(v{info.current} → **v{info.latest}**)\n"
                "I-run ang `.\\update` sa terminal para mag-update."
            )
            self.add_message("bot", msg, "update available")
            self.bot_replied.emit()
            self.notify_requested.emit(
                f"{self.cfg.assistant_name} Update Available",
                f"v{info.latest} is ready! Run .\\update to upgrade.",
            )
        elif manual:
            if info.error:
                self.add_message("err", f"Hindi ma-check ang update: {info.error}")
            else:
                self.add_message("bot", f"✅ Up to date si {self.cfg.assistant_name} (v{info.current}).", "update check")

    def shutdown(self) -> None:
        self._wake.stop()
        self.speaker.stop()
        if self._listen_worker and self._listen_worker.isRunning():
            self._listen_worker.stop_recording()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        rect = self.rect().adjusted(8, 8, -8, -8)

        # Soft outer theme glow
        glow_col = QColor(self.theme_color)
        for i, alpha in [(6, 18), (4, 30), (2, 48)]:
            glow_col.setAlpha(alpha)
            p.setPen(QPen(glow_col, i))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect, 18, 18)

        # Dark glassy panel fill + crisp border
        path = QPainterPath()
        path.addRoundedRect(rect, 18, 18)
        p.fillPath(path, QColor(7, 15, 27, 232))

        border = QColor(self.theme_color)
        border.setAlpha(105)
        p.setPen(QPen(border, 1.2))
        p.drawPath(path)
        p.end()
