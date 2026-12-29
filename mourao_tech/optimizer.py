"""Aplicação das otimizações (FiveM, energia, Windows, HAGS, inicialização) com backup automático."""
from __future__ import annotations

import os
import shutil
import subprocess
import winreg
from pathlib import Path

from . import fivem_preset, registry_utils as reg, startup
from .analysis import HIGH_PERF_GUIDS, fso_target_exes
from .backup import BackupSession
from .diagnostics import (CREATE_NO_WINDOW, FSO_VALUES, GAME_BAR, GAME_CONFIG, GAME_DVR_KEY,
                          GPU_PREFS, GRAPHICS_DRIVERS, LAYERS, POWER_THROTTLING, PRIORITY_CONTROL,
                          WIN32_PRIORITY_GAMING, get_power_plan, is_admin)

HIGH_PERF_GUID = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
FSO_LAYER_VALUE = "~ DISABLEDXMAXIMIZEDWINDOWEDMODE"


def set_power_plan(guid: str) -> None:
    r = subprocess.run(["powercfg", "/setactive", guid], capture_output=True,
                       creationflags=CREATE_NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError(f"powercfg não conseguiu ativar o plano {guid}")


class Optimizer:
    """Recebe o diagnóstico atual e aplica as opções escolhidas, sempre com backup."""

    def __init__(self, info: dict, base_root=None):
        self.info = info
        self.base_root = base_root

    # ------------------------------------------------------------------ geral
    def run(self, opts: dict) -> dict:
        session = BackupSession(self.base_root)
        lines: list[str] = []
        errors: list[str] = []

        def step(name: str, fn):
            try:
                msg = fn()
                if msg:
                    lines.append(msg)
                    session.add_action(msg)
            except Exception as exc:
                errors.append(f"{name}: {exc}")

        fv = self.info.get("fivem") or {}
        if opts.get("fivem_preset") and fv.get("settings_exists"):
            step("Preset do FiveM",
                 lambda: self._apply_fivem(session, opts.get("fivem_profile", "equilibrado")))
        if opts.get("power"):
            step("Plano de energia", lambda: self._apply_power(session))
        if opts.get("game_mode"):
            step("Modo Jogo", lambda: self._apply_game_mode(session))
        if opts.get("game_dvr"):
            step("GameDVR", lambda: self._apply_game_dvr(session))
        if opts.get("fso"):
            step("Tela cheia (FSO)", lambda: self._apply_fso(session))
        if opts.get("gpu_pref"):
            step("Preferência de GPU", lambda: self._apply_gpu_pref(session))
        if opts.get("gpu_pref_games"):
            step("Preferência de GPU (jogos)", lambda: self._apply_gpu_pref_games(session))
        if opts.get("cpu_tweaks"):
            step("Ajustes de CPU", lambda: self._apply_cpu_tweaks(session))
        if opts.get("hags"):
            step("HAGS", lambda: self._apply_hags(session))

        if session.is_empty():
            shutil.rmtree(session.root, ignore_errors=True)
            return {"changed": False, "backup_root": None, "lines": lines, "errors": errors}
        for err in errors:
            session.add_action("FALHA — " + err)
        session.save()
        return {"changed": True, "backup_root": str(session.root), "lines": lines, "errors": errors}

    def run_startup(self, items: list[dict]) -> dict:
        session = BackupSession(self.base_root)
        errors: list[str] = []
        msgs: list[str] = []
        try:
            msgs = startup.apply_startup_changes(session, items)
        except Exception as exc:
            errors.append(str(exc))
        if session.is_empty():
            shutil.rmtree(session.root, ignore_errors=True)
            return {"changed": False, "backup_root": None, "lines": msgs, "errors": errors}
        for m in msgs:
            session.add_action(m)
        for err in errors:
            session.add_action("FALHA — " + err)
        session.save()
        return {"changed": True, "backup_root": str(session.root), "lines": msgs, "errors": errors}

    # ------------------------------------------------------------------ FiveM
    def _apply_fivem(self, session: BackupSession, profile: str) -> str | None:
        fv = self.info.get("fivem") or {}
        if fv.get("running"):
            raise RuntimeError("o FiveM está aberto. Feche o jogo e tente novamente.")
        if not fv.get("settings_path"):
            return None
        path = Path(fv["settings_path"])
        xml = path.read_text(encoding="utf-8", errors="replace")
        refresh = (self.info.get("display") or {}).get("max_hz") or None
        new = fivem_preset.apply_preset(xml, profile=profile, refresh_rate=refresh, windowed="0")
        if new == xml:
            return None
        session.backup_file(path)
        path.write_text(new, encoding="utf-8")
        hz_txt = f"{refresh} Hz" if refresh else "taxa atual"
        label = fivem_preset.PROFILE_LABELS.get(profile, profile)
        return (f"FiveM: preset '{label}' aplicado — sombras, reflexos, SSAO e população ajustados, "
                f"{hz_txt} e tela cheia.")

    # ---------------------------------------------------------------- energia
    def _apply_power(self, session: BackupSession) -> str | None:
        cur = get_power_plan().get("guid", "")
        if cur in HIGH_PERF_GUIDS:
            return None
        session.set_power_plan_original(cur)
        try:
            set_power_plan(HIGH_PERF_GUID)
        except RuntimeError:
            set_power_plan("SCHEME_MIN")
        now = get_power_plan().get("guid", "")
        if now not in HIGH_PERF_GUIDS:
            raise RuntimeError(f"o plano de energia não mudou (atual: {now or '?'})")
        return "Windows: plano de energia 'Alto desempenho' ativado."

    # --------------------------------------------------------------- Modo Jogo
    def _apply_game_mode(self, session: BackupSession) -> str | None:
        if (reg.read_value(GAME_BAR, "AutoGameModeEnabled", 0) == 1
                and reg.read_value(GAME_BAR, "AllowAutoGameMode", 0) == 1):
            return None
        session.backup_registry(GAME_BAR)
        reg.write_value(GAME_BAR, "AutoGameModeEnabled", winreg.REG_DWORD, 1)
        reg.write_value(GAME_BAR, "AllowAutoGameMode", winreg.REG_DWORD, 1)
        return "Windows: Modo Jogo ativado."

    # ------------------------------------------------------------------ GameDVR
    def _apply_game_dvr(self, session: BackupSession) -> str | None:
        dvr = reg.read_value(GAME_CONFIG, "GameDVR_Enabled", None)
        cap = reg.read_value(GAME_DVR_KEY, "AppCaptureEnabled", None)
        if dvr == 0 and cap in (0, None):
            return None
        session.backup_registry(GAME_CONFIG)
        session.backup_registry(GAME_DVR_KEY)
        reg.write_value(GAME_CONFIG, "GameDVR_Enabled", winreg.REG_DWORD, 0)
        reg.write_value(GAME_DVR_KEY, "AppCaptureEnabled", winreg.REG_DWORD, 0)
        reg.write_value(GAME_DVR_KEY, "HistoricalCaptureEnabled", winreg.REG_DWORD, 0)
        return "Windows: gravação em segundo plano (GameDVR) desativada."

    # ---------------------------------------------------------- tela cheia (FSO)
    def _apply_fso(self, session: BackupSession) -> str | None:
        gc = reg.list_values(GAME_CONFIG)
        changed = any(gc.get(k, (None, None))[0] != v for k, v in FSO_VALUES.items())
        exes = fso_target_exes(self.info)
        layers_needed = [e for e in exes if reg.read_value(LAYERS, e, "") != FSO_LAYER_VALUE]
        if not changed and not layers_needed:
            return None
        session.backup_registry(GAME_CONFIG)
        for k, v in FSO_VALUES.items():
            reg.write_value(GAME_CONFIG, k, winreg.REG_DWORD, v)
        if layers_needed:
            session.backup_registry(LAYERS)
            for exe in layers_needed:
                reg.write_value(LAYERS, exe, winreg.REG_SZ, FSO_LAYER_VALUE)
        suffix = f" para {len(exes)} executável(is) de jogos detectados." if exes else " (global)."
        return "Windows: otimizações de tela cheia desativadas" + suffix

    # ------------------------------------------------------ preferência de GPU
    def _apply_gpu_pref(self, session: BackupSession) -> str | None:
        exes = (self.info.get("fivem") or {}).get("exe_paths") or []
        if not exes:
            return None
        needed = [e for e in exes if "GpuPreference=2" not in str(reg.read_value(GPU_PREFS, e, ""))]
        if not needed:
            return None
        session.backup_registry(GPU_PREFS)
        for exe in needed:
            reg.write_value(GPU_PREFS, exe, winreg.REG_SZ, "GpuPreference=2;")
        return "Windows: preferência de GPU de alto desempenho definida para o FiveM."

    def _apply_gpu_pref_games(self, session: BackupSession) -> str | None:
        exes: list[str] = []
        for g in self.info.get("games") or []:
            exe = g.get("exe")
            if exe and os.path.exists(exe) and exe not in exes:
                exes.append(exe)
        if not exes:
            return None
        needed = [e for e in exes if "GpuPreference=2" not in str(reg.read_value(GPU_PREFS, e, ""))]
        if not needed:
            return None
        session.backup_registry(GPU_PREFS)
        for exe in needed:
            reg.write_value(GPU_PREFS, exe, winreg.REG_SZ, "GpuPreference=2;")
        return f"Windows: preferência de GPU de alto desempenho definida para {len(needed)} jogo(s) detectado(s)."

    # ------------------------------------------------------- ajustes avançados de CPU
    def _apply_cpu_tweaks(self, session: BackupSession) -> str | None:
        if not is_admin():
            raise PermissionError("os ajustes avançados de CPU requerem administrador.")
        prio_ok = reg.read_value(PRIORITY_CONTROL, "Win32PrioritySeparation", None) == WIN32_PRIORITY_GAMING
        throttle_ok = reg.read_value(POWER_THROTTLING, "PowerThrottlingOff", None) == 1
        if prio_ok and throttle_ok:
            return None
        session.backup_registry(PRIORITY_CONTROL)
        session.backup_registry(POWER_THROTTLING)
        reg.write_value(PRIORITY_CONTROL, "Win32PrioritySeparation", winreg.REG_DWORD, WIN32_PRIORITY_GAMING)
        reg.write_value(POWER_THROTTLING, "PowerThrottlingOff", winreg.REG_DWORD, 1)
        return "Windows: prioridade de CPU para o jogo em primeiro plano ativada e Power Throttling desativado."

    # -------------------------------------------------------------------- HAGS
    def _apply_hags(self, session: BackupSession) -> str | None:
        if not is_admin():
            raise PermissionError("HAGS requer executar o Mourão Tech como administrador (botão 'Elevar').")
        if reg.read_value(GRAPHICS_DRIVERS, "HwSchMode", None) == 2:
            return None
        session.backup_registry(GRAPHICS_DRIVERS)
        reg.write_value(GRAPHICS_DRIVERS, "HwSchMode", winreg.REG_DWORD, 2)
        return "Windows: HAGS (agendamento de GPU por hardware) ativado — reinicie o PC para valer."
