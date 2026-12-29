"""Paleta de cores e fontes do Mourão Tech."""

FONT = "Segoe UI"
MONO = "Consolas"


class C:
    BG = "#0b0f14"
    SURFACE = "#111823"
    SURFACE_2 = "#16202d"
    SURFACE_3 = "#1d2a3a"
    BORDER = "#243244"
    TEXT = "#e8eef5"
    MUTED = "#8ea0b5"
    ACCENT = "#ff8a1f"
    ACCENT_HOVER = "#ffa24d"
    ACCENT_DARK = "#7a3f0c"
    GREEN = "#34d399"
    YELLOW = "#fbbf24"
    ORANGE = "#fb923c"
    RED = "#f87171"
    BLUE = "#60a5fa"
    CYAN = "#38bdf8"


LEVEL_COLORS = {
    "critical": C.RED,
    "high": C.ORANGE,
    "medium": C.YELLOW,
    "low": C.BLUE,
    "good": C.GREEN,
}


def f(size: int = 10, weight: str = "normal"):
    return (FONT, size, weight)


def mono(size: int = 9):
    return (MONO, size)
