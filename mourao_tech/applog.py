"""Log em arquivo para suporte (%LOCALAPPDATA%\\MouraoTech\\logs\\app.log)."""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

MAX_BYTES = 512 * 1024


def log_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "MouraoTech" / "logs" / "app.log"


def log_to_file(message: str) -> None:
    """Acrescenta uma linha ao log (nunca lança exceção)."""
    try:
        p = log_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            if p.exists() and p.stat().st_size > MAX_BYTES:
                p.write_text("", encoding="utf-8")
        except OSError:
            pass
        with p.open("a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  {message}\n")
    except Exception:
        pass
