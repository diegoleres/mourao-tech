"""Gerenciamento de programas de inicialização (mesmo mecanismo do Gerenciador de Tarefas).

Nada é desinstalado: apenas gravamos o estado "desativado" em
HKCU/HKLM\\...\\Explorer\\StartupApproved (bytes 03 00 ... = desativado,
02 00 ... = ativado), exatamente como o Windows faz.
"""
from __future__ import annotations

import ctypes
import os
import re
import winreg
from pathlib import Path

from . import registry_utils as reg

BLOAT_RE = re.compile(
    r"utorrent|utweb|googlechromeautolaunch|chrome\.exe.*startup|msedge.*autolaunch|onedrive|"
    r"medal\.exe|virtual pet|ituneshelper|jusched|lightshot|anydesk|razerappengine|spotify|"
    r"tiktok|epicgameslauncher|battle\.net|skype|teamviewer|ccleaner|driverbooster|"
    r"opera.*autolaunch|brave.*autolaunch|yandex",
    re.IGNORECASE,
)

RUN_SOURCES = [
    ("Run (usuário)", "user", "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run",
     "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\StartupApproved\\Run"),
    ("Run (sistema)", "machine", "HKLM\\Software\\Microsoft\\Windows\\CurrentVersion\\Run",
     "HKLM\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\StartupApproved\\Run"),
    ("Run 32 bits (sistema)", "machine", "HKLM\\Software\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Run",
     "HKLM\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\StartupApproved\\Run32"),
]

STARTUP_FOLDERS = [
    ("Pasta Inicializar (usuário)", "user",
     Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs/Startup",
     "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\StartupApproved\\StartupFolder"),
    ("Pasta Inicializar (todos)", "machine",
     Path(os.environ.get("ProgramData", "")) / "Microsoft/Windows/Start Menu/Programs/Startup",
     "HKLM\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\StartupApproved\\StartupFolder"),
]


def _is_admin_safe() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def is_bloat(name: str, command: str) -> bool:
    return bool(BLOAT_RE.search(f"{name} {command}"))


def is_enabled_from_blob(data) -> bool:
    """StartupApproved: primeiro byte ímpar = desativado; par (ou ausente) = ativado."""
    if isinstance(data, (bytes, bytearray)) and len(data) >= 1:
        return (data[0] & 1) == 0
    return True


def _approved_map(approved_path: str) -> dict:
    out = {}
    for name, (data, _typ) in reg.list_values(approved_path).items():
        if isinstance(data, (bytes, bytearray)) and len(data) >= 1:
            out[name] = is_enabled_from_blob(data)
    return out


def list_startup_items() -> list[dict]:
    items: list[dict] = []
    for label, scope, run_path, approved_path in RUN_SOURCES:
        approved = _approved_map(approved_path)
        for name, (command, _typ) in sorted(reg.list_values(run_path).items(), key=lambda kv: kv[0].lower()):
            if not name or name.startswith("PS"):
                continue
            cmd = str(command)
            items.append({
                "key": f"run|{scope}|{name}",
                "name": name,
                "command": cmd,
                "source": label,
                "scope": scope,
                "kind": "run",
                "approved_path": approved_path,
                "enabled": approved.get(name, True),
                "bloat": is_bloat(name, cmd),
            })
    for label, scope, folder, approved_path in STARTUP_FOLDERS:
        if not folder.exists():
            continue
        approved = _approved_map(approved_path)
        try:
            entries = sorted(folder.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue
        for entry in entries:
            if entry.name.lower() == "desktop.ini" or entry.name.startswith("."):
                continue
            fname = entry.stem if entry.suffix.lower() == ".lnk" else entry.name
            items.append({
                "key": f"folder|{scope}|{entry.name}",
                "name": fname,
                "command": str(entry),
                "source": label,
                "scope": scope,
                "kind": "folder",
                "approved_path": approved_path,
                "enabled": approved.get(entry.name, True),
                "bloat": is_bloat(fname, str(entry)),
            })
    return items


def set_startup_enabled(item: dict, enabled: bool) -> None:
    if item.get("scope") == "machine" and not _is_admin_safe():
        raise PermissionError(f"'{item['name']}' é do sistema — requer executar como administrador.")
    data = bytes([2 if enabled else 3]) + b"\x00" * 11
    reg.write_value(item["approved_path"], item["name"], winreg.REG_BINARY, data)


def apply_startup_changes(session, items: list[dict]) -> list[str]:
    """Aplica as diferenças entre 'enabled' (atual) e 'desired_enabled'. Usa o backup informado."""
    disabled: list[str] = []
    enabled: list[str] = []
    for it in items:
        desired = bool(it.get("desired_enabled", it["enabled"]))
        if desired == it["enabled"]:
            continue
        if it.get("scope") == "machine" and not _is_admin_safe():
            raise PermissionError(f"'{it['name']}' é do sistema — requer executar como administrador.")
        session.backup_registry(it["approved_path"])
        set_startup_enabled(it, desired)
        (enabled if desired else disabled).append(it["name"])
    msgs = []
    if disabled:
        msgs.append(f"Inicialização: {len(disabled)} item(ns) desativado(s) — {', '.join(disabled)}.")
    if enabled:
        msgs.append(f"Inicialização: {len(enabled)} item(ns) reativado(s) — {', '.join(enabled)}.")
    return msgs
