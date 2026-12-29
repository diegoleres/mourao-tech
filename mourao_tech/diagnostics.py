"""Coleta de diagnóstico do sistema: hardware (PowerShell/CIM), display, energia,
registro, FiveM e inicialização."""
from __future__ import annotations

import base64
import csv
import ctypes
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from . import cleanup, fivem_preset, games, registry_utils as reg, startup
from .diag_script import PS_DIAG
from .display import get_display_info

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

GAME_BAR = "HKCU\\Software\\Microsoft\\GameBar"
GAME_CONFIG = "HKCU\\System\\GameConfigStore"
GAME_DVR_KEY = "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\GameDVR"
GRAPHICS_DRIVERS = "HKLM\\SYSTEM\\CurrentControlSet\\Control\\GraphicsDrivers"
GPU_PREFS = "HKCU\\Software\\Microsoft\\DirectX\\UserGpuPreferences"
LAYERS = "HKCU\\Software\\Microsoft\\Windows NT\\CurrentVersion\\AppCompatFlags\\Layers"
PRIORITY_CONTROL = "HKLM\\SYSTEM\\CurrentControlSet\\Control\\PriorityControl"
POWER_THROTTLING = "HKLM\\SYSTEM\\CurrentControlSet\\Control\\Power\\PowerThrottling"
WIN32_PRIORITY_GAMING = 38
OVERLAY_PROCESSES = {
    "medal.exe": "Medal", "overwolf.exe": "Overwolf", "rtss.exe": "RivaTuner (RTSS)",
    "gamebar.exe": "Xbox Game Bar", "nvidia share.exe": "NVIDIA Share/Overlay",
    "nvidia overlay.exe": "NVIDIA Overlay", "outplayed.exe": "Outplayed",
}

FSO_VALUES = {
    "GameDVR_FSEBehavior": 2,
    "GameDVR_FSEBehaviorMode": 2,
    "GameDVR_HonorUserFSEBehaviorMode": 1,
    "GameDVR_DXGIHonorFSEWindowsCompatible": 1,
    "GameDVR_EFSEFeatureFlags": 0,
}


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def run_ps_diag() -> dict:
    """Executa o script PowerShell embutido e devolve o JSON coletado."""
    fd, tmp = tempfile.mkstemp(prefix="mourao_diag_", suffix=".json")
    os.close(fd)
    try:
        script = PS_DIAG.replace("__OUT__", tmp.replace("'", "''"))
        encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
             "-EncodedCommand", encoded],
            capture_output=True, timeout=90, creationflags=CREATE_NO_WINDOW,
        )
        text = Path(tmp).read_text(encoding="utf-8-sig", errors="replace").strip()
        if not text:
            err = proc.stderr.decode("utf-8", "replace")[:300] if proc.stderr else ""
            raise RuntimeError(f"PowerShell não retornou dados (código {proc.returncode}). {err}")
        data = json.loads(text)
        for key in ("ram", "gpus", "disks", "volumes"):
            val = data.get(key)
            if val is None:
                data[key] = []
            elif isinstance(val, dict):
                data[key] = [val]
        return data
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def get_power_plan() -> dict:
    raw = b""
    try:
        raw = subprocess.run(["powercfg", "/getactivescheme"], capture_output=True,
                             timeout=15, creationflags=CREATE_NO_WINDOW).stdout or b""
    except Exception:
        pass
    text = ""
    for enc in ("utf-8", "cp850", "cp1252", "mbcs"):
        try:
            text = raw.decode(enc)
            break
        except Exception:
            continue
    m = re.search(r"([0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12})", text)
    guid = m.group(1).lower() if m else ""
    nm = re.search(r"\(([^)]+)\)", text)
    name = nm.group(1).strip() if nm else ""
    return {"guid": guid, "name": name, "raw": text.strip()}


def get_reg_state() -> dict:
    gm = reg.read_value(GAME_BAR, "AutoGameModeEnabled", None)
    dvr = reg.read_value(GAME_CONFIG, "GameDVR_Enabled", None)
    appcap = reg.read_value(GAME_DVR_KEY, "AppCaptureEnabled", None)
    hags = reg.read_value(GRAPHICS_DRIVERS, "HwSchMode", None)
    gc = reg.list_values(GAME_CONFIG)
    fso_ok = all(gc.get(k, (None, None))[0] == v for k, v in FSO_VALUES.items())

    def _str_values(path: str) -> dict:
        out = {}
        for name, (data, _typ) in reg.list_values(path).items():
            if isinstance(data, str):
                out[name] = data
        return out

    game_dvr_on = True
    if dvr is not None:
        game_dvr_on = bool(dvr)
    elif appcap is not None:
        game_dvr_on = bool(appcap)

    win32_prio = reg.read_value(PRIORITY_CONTROL, "Win32PrioritySeparation", None)
    throttle_off = reg.read_value(POWER_THROTTLING, "PowerThrottlingOff", None)

    return {
        "game_mode": bool(gm) if gm is not None else False,
        "game_dvr": game_dvr_on,
        "hags": int(hags) if hags is not None else 0,
        "fso": fso_ok,
        "gpu_prefs": _str_values(GPU_PREFS),
        "layers": _str_values(LAYERS),
        "win32_priority": int(win32_prio) if win32_prio is not None else 0,
        "power_throttling_off": bool(throttle_off) if throttle_off is not None else False,
    }


def find_fivem() -> dict:
    res = {
        "installed": False, "install_dir": None, "settings_path": None,
        "settings_exists": False, "settings_text": None,
        "gta_v_path": None, "exe_paths": [], "running": False, "asi_mods": [],
    }
    local = os.environ.get("LOCALAPPDATA", "")
    appdata = os.environ.get("APPDATA", "")
    candidates = [Path(local) / "FiveM" / "FiveM.app", Path(local) / "FiveM.app"]
    install = None
    for c in candidates:
        if (c / "CitizenFX.ini").exists() or (c / "FiveM.exe").exists() or (c / "FiveM.com").exists():
            install = c
            break
    if install is None:
        return res
    res["installed"] = True
    res["install_dir"] = str(install)

    ini = install / "CitizenFX.ini"
    if ini.exists():
        try:
            for line in ini.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.lower().startswith("ivpath="):
                    res["gta_v_path"] = line.split("=", 1)[1].strip()
        except OSError:
            pass

    settings_candidates = [
        Path(appdata) / "CitizenFX" / "gta5_settings.xml",
        Path(local) / "CitizenFX" / "gta5_settings.xml",
        install / "settings.xml",
    ]
    sp = next((p for p in settings_candidates if p.exists()), None)
    if sp is not None:
        res["settings_path"] = str(sp)
        res["settings_exists"] = True
        try:
            res["settings_text"] = sp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            res["settings_exists"] = False

    exes: list[str] = []
    launcher = install.parent / "FiveM.exe"
    if launcher.exists():
        exes.append(str(launcher))
    sub = install / "data" / "cache" / "subprocess"
    if sub.exists():
        exes += [str(p) for p in sorted(sub.glob("FiveM_b*_GTAProcess.exe"))]
    res["exe_paths"] = exes

    plugins = install / "plugins"
    if plugins.exists():
        res["asi_mods"] = [p.name for p in sorted(plugins.glob("*.asi"))]

    try:
        out = subprocess.run(["tasklist", "/NH"], capture_output=True, text=True,
                             errors="replace", timeout=10,
                             creationflags=CREATE_NO_WINDOW).stdout.lower()
        res["running"] = ("fivem" in out) or ("gtaprocess" in out)
    except Exception:
        pass
    return res


def get_gpu_live() -> dict | None:
    """Dados ao vivo da GPU NVIDIA via nvidia-smi (temperatura, uso, clocks, consumo)."""
    candidates = [shutil.which("nvidia-smi"), r"C:\Windows\System32\nvidia-smi.exe",
                  r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"]
    exe = next((c for c in candidates if c and os.path.exists(c)), None)
    if not exe:
        return None
    try:
        r = subprocess.run(
            [exe, "--query-gpu=temperature.gpu,utilization.gpu,clocks.current.graphics,"
                   "clocks.current.memory,power.draw,power.limit", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=8, creationflags=CREATE_NO_WINDOW)
        lines = [ln for ln in (r.stdout or "").strip().splitlines() if ln.strip()]
        if not lines:
            return None
        parts = [p.strip() for p in lines[0].split(",")]

        def num(i):
            try:
                return float(parts[i])
            except Exception:
                return None

        return {"temp": num(0), "util": num(1), "clock": num(2), "mem_clock": num(3),
                "power": num(4), "power_limit": num(5)}
    except Exception:
        return None


def list_running_processes() -> list[str]:
    try:
        out = subprocess.run(["tasklist", "/NH", "/FO", "CSV"], capture_output=True, text=True,
                             errors="replace", timeout=10, creationflags=CREATE_NO_WINDOW).stdout
        names: list[str] = []
        for row in csv.reader(io.StringIO(out)):
            if row and row[0]:
                n = row[0].strip().lower()
                if n and n not in names:
                    names.append(n)
        return names
    except Exception:
        return []


def measure_network(host: str = "1.1.1.1", packets: int = 4) -> dict | None:
    """Teste rápido de ping/jitter/perda (ICMP). Pode não responder em redes que bloqueiam ICMP."""
    try:
        r = subprocess.run(["ping", "-n", str(packets), "-w", "1000", host], capture_output=True,
                           timeout=14, creationflags=CREATE_NO_WINDOW)
    except Exception:
        return None
    text = ""
    for enc in ("utf-8", "cp850", "cp1252", "mbcs"):
        try:
            text = (r.stdout or b"").decode(enc)
            break
        except Exception:
            continue
    times = []
    for line in text.splitlines():
        if "ttl" not in line.lower():
            continue
        m = re.search(r"(\d+)\s*ms", line)
        if m:
            times.append(int(m.group(1)))
    if not times:
        return {"host": host, "sent": packets, "received": 0, "avg_ms": None,
                "jitter_ms": None, "loss_pct": 100.0}
    received = len(times)
    avg = sum(times) / received
    jitter = 0.0
    if received > 1:
        jitter = sum(abs(times[i] - times[i - 1]) for i in range(1, received)) / (received - 1)
    loss = max(0.0, (packets - received) / packets * 100.0)
    return {"host": host, "sent": packets, "received": received, "avg_ms": round(avg, 1),
            "jitter_ms": round(jitter, 1), "loss_pct": round(loss, 1)}


def collect_all() -> dict:
    info: dict = {}
    net_result: dict | None = None

    def _net_worker():
        nonlocal net_result
        net_result = measure_network()

    net_thread = threading.Thread(target=_net_worker, daemon=True)
    net_thread.start()
    try:
        info.update(run_ps_diag())
    except Exception as exc:
        info["ps_error"] = str(exc)
        for key, default in (("cpu", {}), ("system", {}), ("os", {}), ("board", {}),
                             ("ram", []), ("gpus", []), ("disks", []), ("volumes", [])):
            info.setdefault(key, default)
    info["display"] = get_display_info()
    info["power"] = get_power_plan()
    info["reg"] = get_reg_state()
    fv = find_fivem()
    if fv.get("settings_exists") and fv.get("settings_text"):
        try:
            fv["eval"] = fivem_preset.evaluate(
                fv["settings_text"], refresh_rate=info["display"].get("max_hz") or None)
        except Exception as exc:
            fv["eval_error"] = str(exc)
    info["fivem"] = fv
    try:
        info["games"] = games.find_games(fv)
    except Exception:
        info["games"] = []
    try:
        info["startup"] = startup.list_startup_items()
    except Exception:
        info["startup"] = []
    try:
        info["cleanup"] = cleanup.scan_all(fv, steam_root=games.find_steam_root())
    except Exception:
        info["cleanup"] = []
    try:
        info["gpu_live"] = get_gpu_live()
    except Exception:
        info["gpu_live"] = None
    try:
        info["processes"] = list_running_processes()
    except Exception:
        info["processes"] = []
    net_thread.join(timeout=15)
    info["net"] = net_result
    info["is_admin"] = is_admin()
    return info
