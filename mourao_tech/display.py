"""Detecção do monitor atual e modos de vídeo suportados (user32.EnumDisplaySettingsW)."""
from __future__ import annotations

import ctypes
from ctypes import wintypes

ENUM_CURRENT_SETTINGS = 0xFFFFFFFF


class DEVMODEW(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", ctypes.c_wchar * 32),
        ("dmSpecVersion", ctypes.c_ushort),
        ("dmDriverVersion", ctypes.c_ushort),
        ("dmSize", ctypes.c_ushort),
        ("dmDriverExtra", ctypes.c_ushort),
        ("dmFields", ctypes.c_ulong),
        ("dmPositionX", ctypes.c_long),
        ("dmPositionY", ctypes.c_long),
        ("dmDisplayOrientation", ctypes.c_ulong),
        ("dmDisplayFixedOutput", ctypes.c_ulong),
        ("dmColor", ctypes.c_short),
        ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short),
        ("dmTTOption", ctypes.c_short),
        ("dmCollate", ctypes.c_short),
        ("dmFormName", ctypes.c_wchar * 32),
        ("dmLogPixels", ctypes.c_ushort),
        ("dmBitsPerPel", ctypes.c_ulong),
        ("dmPelsWidth", ctypes.c_ulong),
        ("dmPelsHeight", ctypes.c_ulong),
        ("dmDisplayFlags", ctypes.c_ulong),
        ("dmDisplayFrequency", ctypes.c_ulong),
        ("dmICMMethod", ctypes.c_ulong),
        ("dmICMIntent", ctypes.c_ulong),
        ("dmMediaType", ctypes.c_ulong),
        ("dmDitherType", ctypes.c_ulong),
        ("dmReserved1", ctypes.c_ulong),
        ("dmReserved2", ctypes.c_ulong),
        ("dmPanningWidth", ctypes.c_ulong),
        ("dmPanningHeight", ctypes.c_ulong),
    ]


def _enum_settings():
    user32 = ctypes.windll.user32
    user32.EnumDisplaySettingsW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(DEVMODEW)]
    user32.EnumDisplaySettingsW.restype = wintypes.BOOL

    def enum(index):
        dm = DEVMODEW()
        dm.dmSize = ctypes.sizeof(DEVMODEW)
        if user32.EnumDisplaySettingsW(None, index, ctypes.byref(dm)):
            return dm
        return None

    current = enum(ENUM_CURRENT_SETTINGS)
    modes = []
    i = 0
    while True:
        dm = enum(i)
        if dm is None:
            break
        modes.append({
            "width": int(dm.dmPelsWidth),
            "height": int(dm.dmPelsHeight),
            "hz": int(dm.dmDisplayFrequency),
            "bpp": int(dm.dmBitsPerPel),
        })
        i += 1
        if i > 4000:  # trava de segurança
            break
    return current, modes


def get_display_info() -> dict:
    """Retorna resolução/taxa atual, taxas suportadas na resolução atual e Hz máximo."""
    info = {
        "width": 0, "height": 0, "hz": 0,
        "modes_hz": [], "min_hz": 0, "max_hz": 0,
        "native_max_hz": 0,
    }
    try:
        current, modes = _enum_settings()
    except Exception:
        return info
    if current is not None:
        info["width"] = int(current.dmPelsWidth)
        info["height"] = int(current.dmPelsHeight)
        info["hz"] = int(current.dmDisplayFrequency)

    at_res = sorted({m["hz"] for m in modes
                     if m["width"] == info["width"] and m["height"] == info["height"]
                     and m["bpp"] >= 32 and m["hz"] > 0})
    info["modes_hz"] = at_res
    if at_res:
        info["min_hz"] = at_res[0]
        info["max_hz"] = at_res[-1]

    # Maior taxa em qualquer resolução com a mesma largura nativa (caso o painel
    # anuncie 144 Hz em 1920x1080 e o usuário esteja em 1280x720, por exemplo).
    if not info["max_hz"]:
        everything = sorted({m["hz"] for m in modes if m["bpp"] >= 32 and m["hz"] > 0})
        if everything:
            info["max_hz"] = everything[-1]
    if not info["max_hz"] and info["hz"]:
        info["max_hz"] = info["hz"]
    info["native_max_hz"] = info["max_hz"]
    return info
