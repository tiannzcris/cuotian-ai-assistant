"""Phase 2: Launches the transparent 3D cyan sun orb + glassy chat panel."""

from __future__ import annotations

import sys

from PySide6.QtCore import QPoint
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtWidgets import QApplication

from naitou.brain import Brain
from naitou.config import Settings, settings
from naitou.ui.orb import SunOrbWidget
from naitou.ui.panel import ChatPanel


def run_orb(cfg: Settings | None = None) -> None:
    cfg = cfg or settings
    fmt = QSurfaceFormat()
    fmt.setAlphaBufferSize(8)
    fmt.setSamples(4)
    QSurfaceFormat.setDefaultFormat(fmt)

    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    brain = Brain(cfg)
    orb = SunOrbWidget(
        assistant_name=cfg.assistant_name,
        color=cfg.orb_color,
        wake_word=cfg.wake_word,
        wake_enabled=cfg.wake_word_enabled,
    )
    panel = ChatPanel(brain=brain, cfg=cfg)

    # Start orb on the right side of the primary screen
    screen = app.primaryScreen().availableGeometry()
    orb.move(screen.right() - orb.width() - 30, screen.center().y() - orb.height() // 2)

    def place_panel() -> None:
        sg = app.primaryScreen().availableGeometry()
        ox, oy = orb.x(), orb.y()
        # Open to the left of the orb if there's room, otherwise to the right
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

    def on_orb_moved(_pos: QPoint) -> None:
        if panel.isVisible():
            place_panel()

    def on_bot_replied() -> None:
        if not panel.isVisible():
            orb.set_unread(True)

    def on_quit() -> None:
        panel.shutdown()
        app.quit()

    orb.clicked.connect(toggle_panel)
    orb.moved.connect(on_orb_moved)
    orb.color_changed.connect(panel.set_theme_color)
    orb.listen_requested.connect(panel.toggle_listen)
    orb.wake_toggled.connect(panel.set_wake_enabled)
    orb.quit_requested.connect(on_quit)

    panel.state_changed.connect(orb.set_state)
    panel.audio_level.connect(orb.set_audio_level)
    panel.bot_replied.connect(on_bot_replied)

    orb.show()
    sys.exit(app.exec())
