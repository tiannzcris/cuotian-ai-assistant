"""Native Windows system & media controls (zero external dependencies)."""

from __future__ import annotations

import ctypes
import shutil
import time

# Windows Virtual-Key codes
_VK_VOLUME_MUTE = 0xAD
_VK_VOLUME_DOWN = 0xAE
_VK_VOLUME_UP = 0xAF
_VK_MEDIA_NEXT = 0xB0
_VK_MEDIA_PREV = 0xB1
_VK_MEDIA_STOP = 0xB2
_VK_MEDIA_PLAY_PAUSE = 0xB3
_KEYEVENTF_KEYUP = 0x0002


def _tap_vk(vk: int, times: int = 1) -> None:
    u32 = ctypes.windll.user32
    for _ in range(max(1, min(times, 25))):
        u32.keybd_event(vk, 0, 0, 0)
        u32.keybd_event(vk, 0, _KEYEVENTF_KEYUP, 0)
        time.sleep(0.02)


def volume_control(action: str, steps: int = 5) -> str:
    act = (action or "").strip().lower()
    if act in ("up", "louder", "taas", "lakasan"):
        _tap_vk(_VK_VOLUME_UP, steps)
        return "Nilakasan ko na ang volume."
    if act in ("down", "quieter", "baba", "hinaan"):
        _tap_vk(_VK_VOLUME_DOWN, steps)
        return "Hininaan ko na ang volume."
    if act in ("mute", "unmute", "toggle"):
        _tap_vk(_VK_VOLUME_MUTE, 1)
        return "Na-toggle ko na ang mute ng volume."
    return f"Hindi kilalang volume command: {action}"


def media_control(action: str) -> str:
    act = (action or "").strip().lower()
    if act in ("play", "pause", "play_pause", "toggle"):
        _tap_vk(_VK_MEDIA_PLAY_PAUSE, 1)
        return "Na-play/pause ko na ang media."
    if act in ("next", "skip"):
        _tap_vk(_VK_MEDIA_NEXT, 1)
        return "Nilipat ko na sa susunod na kanta."
    if act in ("prev", "previous", "back"):
        _tap_vk(_VK_MEDIA_PREV, 1)
        return "Binalik ko sa nakaraang kanta."
    if act == "stop":
        _tap_vk(_VK_MEDIA_STOP, 1)
        return "Pinatigil ko na ang media."
    return f"Hindi kilalang media command: {action}"


def lock_pc() -> str:
    ctypes.windll.user32.LockWorkStation()
    return "Ni-lock ko na ang PC mo boss."


class _SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_byte),
        ("BatteryFlag", ctypes.c_byte),
        ("BatteryLifePercent", ctypes.c_byte),
        ("SystemStatusFlag", ctypes.c_byte),
        ("BatteryLifeTime", ctypes.c_ulong),
        ("BatteryFullLifeTime", ctypes.c_ulong),
    ]


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def system_status() -> str:
    """Return a concise summary of battery, RAM, and C: drive storage."""
    parts: list[str] = []

    # Battery
    pwr = _SYSTEM_POWER_STATUS()
    if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(pwr)):
        pct = pwr.BatteryLifePercent & 0xFF
        if pct <= 100:
            plugged = "naka-charge" if pwr.ACLineStatus == 1 else "on battery"
            parts.append(f"Battery: {pct}% ({plugged})")

    # RAM
    mem = _MEMORYSTATUSEX()
    mem.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
        used_gb = (mem.ullTotalPhys - mem.ullAvailPhys) / (1024 ** 3)
        total_gb = mem.ullTotalPhys / (1024 ** 3)
        parts.append(f"RAM: {mem.dwMemoryLoad}% ({used_gb:.1f}/{total_gb:.1f} GB)")

    # Disk C:
    try:
        du = shutil.disk_usage("C:\\")
        free_gb = du.free / (1024 ** 3)
        total_gb = du.total / (1024 ** 3)
        parts.append(f"Disk C: {free_gb:.0f} GB libre sa {total_gb:.0f} GB")
    except OSError:
        pass

    return " · ".join(parts) if parts else "Hindi mabasa ang system status."
