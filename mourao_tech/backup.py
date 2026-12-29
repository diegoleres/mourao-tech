"""Sessões de backup (arquivos + Registro do Windows + plano de energia) e restauração."""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime
from pathlib import Path

from . import registry_utils as reg


def default_backup_root() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "MouraoTech" / "backups"


class BackupSession:
    """Cria uma pasta de backup e guarda o estado original de tudo o que for alterado."""

    def __init__(self, base_root: str | Path | None = None):
        base_root = Path(base_root) if base_root else default_backup_root()
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        root = base_root / stamp
        n = 1
        while root.exists():
            n += 1
            root = base_root / f"{stamp}-{n}"
        self.root = root
        self.files_dir = root / "files"
        self.files_dir.mkdir(parents=True, exist_ok=True)
        self.manifest = {
            "created": datetime.now().isoformat(timespec="seconds"),
            "files": [],
            "registry": {},
            "power_plan": None,
            "actions": [],
        }
        self._file_counter = 0
        self._saved = False

    # ------------------------------------------------------------------ arquivos
    def backup_file(self, path: str | Path) -> None:
        path = Path(path)
        if not path.exists():
            return
        for entry in self.manifest["files"]:
            if Path(entry["original"]) == path:
                return
        self._file_counter += 1
        dest = self.files_dir / f"{self._file_counter:02d}_{path.name}"
        shutil.copy2(path, dest)
        self.manifest["files"].append({
            "original": str(path),
            "backup": str(dest.relative_to(self.root)),
        })

    # ------------------------------------------------------------------ registro
    def backup_registry(self, key_path: str) -> None:
        if key_path in self.manifest["registry"]:
            return
        self.manifest["registry"][key_path] = reg.snapshot_key(key_path)

    # --------------------------------------------------------------- power plan
    def set_power_plan_original(self, guid: str) -> None:
        if self.manifest["power_plan"] is None and guid:
            self.manifest["power_plan"] = guid

    # -------------------------------------------------------------------- ações
    def add_action(self, text: str) -> None:
        if text:
            self.manifest["actions"].append(text)

    def is_empty(self) -> bool:
        m = self.manifest
        return not m["files"] and not m["registry"] and not m["actions"] and not m["power_plan"]

    def save(self) -> None:
        if not self._saved:
            (self.root / "manifest.json").write_text(
                json.dumps(self.manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            self._saved = True

    def discard_if_empty(self) -> bool:
        """Apaga a pasta da sessão se nada foi salvo. Retorna True se descartada."""
        if self.is_empty():
            shutil.rmtree(self.root, ignore_errors=True)
            return True
        return False


def list_backups(base_root: str | Path | None = None) -> list[dict]:
    root = Path(base_root) if base_root else default_backup_root()
    out: list[dict] = []
    if not root.exists():
        return out
    for d in sorted([p for p in root.iterdir() if p.is_dir()], reverse=True):
        mf = d / "manifest.json"
        if not mf.exists():
            continue
        try:
            m = json.loads(mf.read_text(encoding="utf-8"))
        except Exception:
            continue
        out.append({
            "root": d,
            "created": m.get("created", ""),
            "actions": m.get("actions", []),
            "files": len(m.get("files", [])),
            "registry": len(m.get("registry", {})),
            "manifest": m,
        })
    return out


def restore_backup(backup_dir: str | Path, set_power_plan=None) -> list[str]:
    """Restaura Registro, arquivos e plano de energia de uma sessão. Retorna linhas de log."""
    backup_dir = Path(backup_dir)
    manifest = json.loads((backup_dir / "manifest.json").read_text(encoding="utf-8"))
    log: list[str] = []

    for key_path, snap in manifest.get("registry", {}).items():
        try:
            reg.restore_key(key_path, snap)
            log.append(f"Registro restaurado: {key_path}")
        except Exception as exc:  # pragma: no cover - proteção
            log.append(f"FALHA ao restaurar registro {key_path}: {exc}")

    for entry in manifest.get("files", []):
        src = backup_dir / entry["backup"]
        dst = Path(entry["original"])
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            log.append(f"Arquivo restaurado: {dst}")
        except Exception as exc:  # pragma: no cover - proteção
            log.append(f"FALHA ao restaurar arquivo {dst}: {exc}")

    power_plan = manifest.get("power_plan")
    if power_plan and set_power_plan is not None:
        try:
            set_power_plan(power_plan)
            log.append("Plano de energia original reativado.")
        except Exception as exc:
            log.append(f"FALHA ao restaurar plano de energia: {exc}")

    return log
