"""Modo linha de comando do Mourão Tech.

Uso:
    python -m mourao_tech                -> abre a interface gráfica (como administrador)
    python -m mourao_tech --diag         -> relatório de diagnóstico no terminal
    python -m mourao_tech --json         -> diagnóstico completo em JSON
    python -m mourao_tech --html [arq]   -> gera relatório HTML (padrão: MourãoTech_relatorio.html)
    python -m mourao_tech --version      -> versão
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def _safe_stdout():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    _safe_stdout()
    from . import APP_NAME, AUTHOR, __version__

    if "--version" in argv or "-V" in argv:
        print(f"{APP_NAME} {__version__} — Criado por {AUTHOR}")
        return 0
    if "--help" in argv or "-h" in argv:
        print(__doc__ or "Mourão Tech")
        return 0
    if "--diag" in argv or "--json" in argv or "--html" in argv:
        from . import diagnostics, report

        info = diagnostics.collect_all()
        if "--json" in argv:
            print(json.dumps(info, ensure_ascii=False, indent=2, default=str))
        elif "--html" in argv:
            idx = argv.index("--html")
            out = "MouraoTech_relatorio.html"
            if idx + 1 < len(argv) and not argv[idx + 1].startswith("--"):
                out = argv[idx + 1]
            target = Path(out)
            target.write_text(report.build_html_report(info), encoding="utf-8")
            print(f"Relatório HTML salvo em: {target.resolve()}")
        else:
            print(report.build_text_report(info))
        return 0

    from .app import run

    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
