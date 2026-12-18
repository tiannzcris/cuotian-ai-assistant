"""Windows System Tray icon + 'Start with Windows' registry toggle."""

from __future__ import annotations

import sys
import winreg
from pathlib import Path

from PySide6.QtCore import QObject, QPointF, Qt, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QIcon, QPainter, QPixmap, QRadialGradient
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from cuotian.config import PROJECT_ROOT

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_VALUE_NAME = "CuotianAI"


def _startup_command() -> str:
    py = Path(sys.executable)
    pyw = py.with_name("pythonw.exe")
    exe = pyw if pyw.exists() else py
    return f'"{exe}" -m cuotian'


def is_autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_READ) as k:
            winreg.QueryValueEx(k, _VALUE_NAME)
            return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_autostart(enabled: bool) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if enabled:
                # Use a small launcher command that sets cwd via cmd? Better: pythonw with PYTHONPATH
                bat = PROJECT_ROOT / "cuotian.bat"
                cmd = f'"{bat}"' if bat.exists() else _startup_command()
                winreg.SetValueEx(k, _VALUE_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(k, _VALUE_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def make_orb_icon(hex_color: str = "#22d3ee") -> QIcon:
    """Draw a glowing cyan sun icon for the Windows system tray."""
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    c = QColor(hex_color)
    # Outer glow
    halo = QRadialGradient(32, 32, 31)
    c.setAlpha(200)
    halo.setColorAt(0.0, c)
    c.setAlpha(110)
    halo.setColorAt(0.55, c)
    c.setAlpha(0)
    halo.setColorAt(1.0, c)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(halo))
    p.drawEllipse(QPointF(32, 32), 31, 31)

    # Bright core
    core = QRadialGradient(28, 28, 17)
    core.setColorAt(0.0, QColor(255, 255, 255, 255))
    c.setAlpha(255)
    core.setColorAt(0.55, c)
    core.setColorAt(1.0, c.darker(140))
    p.setBrush(QBrush(core))
    p.drawEllipse(QPointF(32, 32), 16, 16)
    p.end()
    return QIcon(pm)


class CuotianTray(QObject):
    toggle_chat = Signal()
    toggle_orb = Signal()
    listen_now = Signal()
    wake_toggled = Signal(bool)
    check_updates = Signal()
    quit_requested = Signal()

    def __init__(
        self,
        assistant_name: str = "Cuotian",
        color: str = "#22d3ee",
        hotkey: str = "alt+c",
        wake_word: str = "hey cuotian",
        wake_enabled: bool = True,
    ):
        super().__init__()
        self._tray = QSystemTrayIcon(make_orb_icon(color), self)
        self._tray.setToolTip(f"{assistant_name} AI ({hotkey.upper()})")

        menu = QMenu()
        menu.setStyleSheet(
            """
            QMenu {
                background-color: #0b1424;
                color: #e2e8f0;
                border: 1px solid rgba(34, 211, 238, 0.35);
                border-radius: 8px;
                padding: 6px;
                font-family: "Segoe UI";
                font-size: 12px;
            }
            QMenu::item { padding: 6px 14px; border-radius: 5px; }
            QMenu::item:selected { background-color: rgba(34, 211, 238, 0.22); }
            QMenu::separator { height: 1px; background: rgba(255,255,255,0.1); margin: 4px 6px; }
            """
        )

        act_chat = QAction("💬 Buksan / Isara Chat", menu)
        act_chat.triggered.connect(self.toggle_chat.emit)
        menu.addAction(act_chat)

        act_listen = QAction(f"🎤 Makinig ngayon ({hotkey.upper()})", menu)
        act_listen.triggered.connect(self.listen_now.emit)
        menu.addAction(act_listen)

        act_orb = QAction("👁️ Ipakita / Itago ang Orb", menu)
        act_orb.triggered.connect(self.toggle_orb.emit)
        menu.addAction(act_orb)

        menu.addSeparator()

        self._act_wake = QAction(f'👂 "{wake_word.title()}" Wake Word', menu)
        self._act_wake.setCheckable(True)
        self._act_wake.setChecked(wake_enabled)
        self._act_wake.toggled.connect(self.wake_toggled.emit)
        menu.addAction(self._act_wake)

        self._act_boot = QAction("🚀 Start with Windows", menu)
        self._act_boot.setCheckable(True)
        self._act_boot.setChecked(is_autostart_enabled())
        self._act_boot.toggled.connect(set_autostart)
        menu.addAction(self._act_boot)

        menu.addSeparator()

        act_upd = QAction("🔄 Check for Updates", menu)
        act_upd.triggered.connect(self.check_updates.emit)
        menu.addAction(act_upd)

        act_quit = QAction(f"⏻ Isara si {assistant_name}", menu)
        act_quit.triggered.connect(self.quit_requested.emit)
        menu.addAction(act_quit)

        self._menu = menu
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_activated)

    def show(self) -> None:
        self._tray.show()

    def hide(self) -> None:
        self._tray.hide()

    def set_color(self, hex_color: str) -> None:
        self._tray.setIcon(make_orb_icon(hex_color))

    def set_wake_checked(self, enabled: bool) -> None:
        self._act_wake.blockSignals(True)
        self._act_wake.setChecked(enabled)
        self._act_wake.blockSignals(False)

    def notify(self, title: str, message: str) -> None:
        self._tray.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 4500)

    def _on_activated(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.Trigger,
        ):
            self.toggle_chat.emit()
