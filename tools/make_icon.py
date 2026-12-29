"""Gera assets/mourao_tech.ico (64x64, PNG dentro de ICO) sem dependências externas."""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

SIZE = 64
ORANGE = (255, 138, 31, 255)
DARK = (11, 15, 20, 255)
CLEAR = (0, 0, 0, 0)

FONT = {
    "M": ["10001", "11011", "10101", "10001", "10001", "10001", "10001"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
}


def _rounded_rect_alpha(x: int, y: int, size: int = SIZE, radius: int = 13) -> bool:
    """True se o pixel está dentro de um quadrado de cantos arredondados."""
    cx = min(max(x, radius), size - 1 - radius)
    cy = min(max(y, radius), size - 1 - radius)
    return (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2


def _build_pixels() -> list[list[tuple[int, int, int, int]]]:
    px = [[CLEAR for _ in range(SIZE)] for _ in range(SIZE)]
    for y in range(SIZE):
        for x in range(SIZE):
            if _rounded_rect_alpha(x, y):
                px[y][x] = ORANGE
    # Letras "MT" em blocos 4x4, grid 11x7 -> 44x28, centrado
    scale = 4
    ox, oy = (SIZE - 11 * scale) // 2, (SIZE - 7 * scale) // 2
    col = 0
    for ch in "MT":
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, cell in enumerate(row):
                if cell != "1":
                    continue
                for dy in range(scale):
                    for dx in range(scale):
                        x = ox + (col + gx) * scale + dx
                        y = oy + gy * scale + dy
                        if 0 <= x < SIZE and 0 <= y < SIZE:
                            px[y][x] = DARK
        col += len(glyph[0]) + 1
    return px


def _png_bytes(px) -> bytes:
    raw = b"".join(b"\x00" + b"".join(bytes(p) for p in row) for row in px)

    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0)  # 8-bit RGBA
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def build_ico(path: Path) -> None:
    png = _png_bytes(_build_pixels())
    header = struct.pack("<HHH", 0, 1, 1)  # reserved, type=icon, count=1
    entry = struct.pack("<BBBBHHII", SIZE, SIZE, 0, 0, 1, 32, len(png), 22)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + entry + png)


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "assets" / "mourao_tech.ico"
    build_ico(out)
    print(f"Ícone gerado: {out} ({out.stat().st_size} bytes)")
