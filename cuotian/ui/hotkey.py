"""Native Windows global hotkey using RegisterHotKey + PySide6 event filter."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal

_WM_HOTKEY = 0x0312
_MOD_ALT = 0x0001
_MOD_CONTROL = 0x0002
_MOD_SHIFT = 0x0004
_MOD_WIN = 0x0008
_MOD_NOREPEAT = 0x4000

_SPECIAL_VK = {
    "space": 0x20,
    "tab": 0x09,
    "enter": 0x0D,
    "esc": 0x1B,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73,
    "f5": 0x74, "f6": 0x75, "f7": 0x76, "f8": 0x77,
    "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
}


def parse_hotkey(spec: str) -> tuple[int, int] | None:
    """Parse a combo like 'alt+n' or 'ctrl+shift+space' into (modifiers, vk)."""
    parts = [p.strip().lower() for p in (spec or "").split("+") if p.strip()]
    if not parts:
        return None

    mods = _MOD_NOREPEAT
    vk = 0
    for p in parts:
        if p == "alt":
            mods |= _MOD_ALT
        elif p in ("ctrl", "control"):
            mods |= _MOD_CONTROL
        elif p == "shift":
            mods |= _MOD_SHIFT
        elif p in ("win", "meta", "super"):
            mods |= _MOD_WIN
        elif p in _SPECIAL_VK:
            vk = _SPECIAL_VK[p]
        elif len(p) == 1 and p.isalnum():
            vk = ord(p.upper())
        else:
            return None

    return (mods, vk) if vk else None


class _WinHotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, hotkey_id: int, callback):
        super().__init__()
        self._id = hotkey_id
        self._cb = callback

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            try:
                msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
                if msg.message == _WM_HOTKEY and msg.wParam == self._id:
                    self._cb()
                    return True, 0
            except Exception:
                pass
        return False, 0


class GlobalHotkey(QObject):
    triggered = Signal()

    def __init__(self, app, spec: str = "alt+n", hotkey_id: int = 0x4E41):
        super().__init__()
        self._app = app
        self._id = hotkey_id
        self._registered = False
        self._filter = _WinHotkeyFilter(hotkey_id, self.triggered.emit)

        parsed = parse_hotkey(spec)
        if parsed:
            mods, vk = parsed
            u32 = ctypes.windll.user32
            u32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_uint, ctypes.c_uint]
            u32.RegisterHotKey.restype = wintypes.BOOL
            u32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
            u32.UnregisterHotKey.restype = wintypes.BOOL
            ok = u32.RegisterHotKey(None, self._id, mods, vk)
            if ok:
                self._registered = True
                self._app.installNativeEventFilter(self._filter)

    @property
    def registered(self) -> bool:
        return self._registered

    def unregister(self) -> None:
        if self._registered:
            self._app.removeNativeEventFilter(self._filter)
            ctypes.windll.user32.UnregisterHotKey(None, self._id)
            self._registered = False
