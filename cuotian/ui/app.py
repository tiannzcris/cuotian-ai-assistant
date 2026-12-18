"""Cuotian v2.0 desktop app: 3D cyan sun orb + chat panel + global hotkey + system tray."""

from __future__ import annotations

import sys

from PySide6.QtCore import QPoint
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtWidgets import QApplication

from cuotian.brain import Brain
from cuotian.config import Settings, settings
from cuotian.memory import MemoryStore
from cuotian.ui.hotkey import GlobalHotkey
from cuotian.ui.orb import SunOrbWidget
from cuotian.ui.panel import ChatPanel
from cuotian.ui.tray import CuotianTray


def run_orb(cfg: Settings | None = None) -> None:
    cfg = cfg or settings
    fmt = QSurfaceFormat()
    fmt.setAlphaBufferSize(8)
    fmt.setSamples(4)
    QSurfaceFormat.setDefaultFormat(fmt)

    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    memory = MemoryStore()
    brain = Brain(cfg, memory=memory)
    orb = SunOrbWidget(
        assistant_name=cfg.assistant_name,
        color=cfg.orb_color,
        wake_word=cfg.wake_word,
        wake_enabled=cfg.wake_word_enabled,
        speaker_lock=cfg.speaker_lock,
    )
    panel = ChatPanel(brain=brain, cfg=cfg, memory=memory)
    tray = CuotianTray(
        assistant_name=cfg.assistant_name,
        color=cfg.orb_color,
        hotkey=cfg.hotkey,
        wake_word=cfg.wake_word,
        wake_enabled=cfg.wake_word_enabled,
    )
    hotkey = GlobalHotkey(app, spec=cfg.hotkey)

    # Start orb on the right side of the primary screen
    screen = app.primaryScreen().availableGeometry()
    orb.move(screen.right() - orb.width() - 30, screen.center().y() - orb.height() // 2)

    def place_panel() -> None:
        sg = app.primaryScreen().availableGeometry()
        ox, oy = orb.x(), orb.y()
        if ox - panel.width() + 10 >= sg.left():
            px = ox - panel.width() + 10
        else:
            px = ox + orb.width() - 10
        py = oy + orb.height() // 2 - panel.height() // 2
        py = max(sg.top() + 10, min(py, sg.bottom() - panel.height() - 10))
        panel.move(px, py)

    def toggle_panel() -> None:
        if panel.isVisible():
            panel.hide()
        else:
            place_panel()
            orb.set_unread(False)
            panel.show()
            panel.raise_()
            panel.activateWindow()
            panel._inp.setFocus()

    def toggle_orb() -> None:
        if orb.isVisible():
            orb.hide()
        else:
            orb.show()
            orb.raise_()

    def on_orb_moved(_pos: QPoint) -> None:
        if panel.isVisible():
            place_panel()

    def on_bot_replied() -> None:
        if not panel.isVisible():
            orb.set_unread(True)

    def on_wake_toggled(enabled: bool) -> None:
        orb.wake_enabled = enabled
        tray.set_wake_checked(enabled)
        panel.set_wake_enabled(enabled)

    def on_color_changed(hex_color: str) -> None:
        panel.set_theme_color(hex_color)
        tray.set_color(hex_color)

    def on_quit() -> None:
        hotkey.unregister()
        tray.hide()
        panel.shutdown()
        app.quit()

    def on_guest_mode_changed(enabled: bool) -> None:
        orb.guest_mode = enabled

    orb.clicked.connect(toggle_panel)
    orb.moved.connect(on_orb_moved)
    orb.color_changed.connect(on_color_changed)
    orb.listen_requested.connect(panel.trigger_hotkey_listen)
    orb.wake_toggled.connect(on_wake_toggled)
    orb.enroll_requested.connect(panel.start_voice_enrollment)
    orb.speaker_lock_toggled.connect(panel.set_speaker_lock)
    orb.guest_mode_toggled.connect(panel.set_guest_mode)
    orb.hide_requested.connect(toggle_orb)
    orb.quit_requested.connect(on_quit)

    tray.toggle_chat.connect(toggle_panel)
    tray.toggle_orb.connect(toggle_orb)
    tray.listen_now.connect(panel.trigger_hotkey_listen)
    tray.wake_toggled.connect(on_wake_toggled)
    tray.check_updates.connect(lambda: panel.check_updates_now(manual=True))
    tray.quit_requested.connect(on_quit)

    hotkey.triggered.connect(panel.trigger_hotkey_listen)

    panel.state_changed.connect(orb.set_state)
    panel.audio_level.connect(orb.set_audio_level)
    panel.bot_replied.connect(on_bot_replied)
    panel.notify_requested.connect(tray.notify)
    panel.guest_mode_changed.connect(on_guest_mode_changed)

    if not hotkey.registered:
        panel.add_message(
            "err",
            f"Hindi ma-register ang hotkey na {cfg.hotkey.upper()} (baka gamit na ng ibang app). "
            "Palitan ang HOTKEY sa .env, hal. HOTKEY=ctrl+alt+n",
        )

    tray.show()
    orb.show()
    sys.exit(app.exec())
