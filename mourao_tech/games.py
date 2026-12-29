"""Detecção de todos os jogos instalados no PC.

Fontes lidas (sem dependências externas):
  - Steam (libraryfolders.vdf + appmanifest_*.acf de todas as bibliotecas)
  - Epic Games (manifests *.item)
  - GOG, Rockstar, EA, Ubisoft Connect, Battle.net e Riot Games (registro)
  - Xbox / Microsoft Store (pasta C:\\XboxGames)
  - Fallback: chaves de programas instalados (Uninstall) de publishers de jogos
  - FiveM e pasta base do GTA V (quando presentes)
"""
from __future__ import annotations

import json
import os
import re
import winreg
from pathlib import Path

from . import registry_utils as reg

SKIP_EXE_RE = re.compile(
    r"^(unins|uninstall|vcredist|vc_redist|dxsetup|dxwebsetup|directx|dotnet|dotnetfx|ndp\d|"
    r"crash|eac|easyanticheat|start_protected|setup|install|redist|oalinst|physx|ue4prereq|"
    r"ue5prereq|touchup|report|cleanup|autorun|msiexec|7za|python|steamerrorreporter|"
    r"settings?|config(uration)?|repair|updater|patcher|patch|register|dxdiag|benchmark|"
    r"epicwebhelper|ucldr_|vconsole\d*|vconfig)",
    re.IGNORECASE,
)
SKIP_DIRS = {
    "data", "content", "engine", "assets", "packs", "movies", "audio", "sound", "textures",
    "localization", "redist", "_commonredist", "redistributables", "directx", "prerequisites",
    "installers", "support", "tools", "docs", "loc", "video", "music", "cache", "logs",
    "screenshots", "mods", "workshop", "dlc", "depotcache",
}
STORE_EXCLUDE_RE = re.compile(
    r"^(steam|steamvr|epic games launcher|gog galaxy|ubisoft connect|uplay|ea app|origin|"
    r"battle\.?net|blizzard battle\.?net|riot client|rockstar games launcher|rockstar games social club|"
    r"xbox|gaming services|xbox game bar|xbox identity provider|geforce experience|nvidia app|"
    r"amd software|razer synapse|logitech g hub|corsair icue|wallpaper engine|medal|obs studio|"
    r"discord|spotify|vlc media player|python|java|winrar|7-zip|anydesk|teamviewer|msi afterburner|"
    r"hwinfo|cpuid|ccleaner|utorrent|microsoft visual c\+\+|windows sdk|rockstar games sdk)",
    re.IGNORECASE,
)
GAME_PUBLISHER_RE = re.compile(
    r"rockstar|ubisoft|electronic arts|\bea\b|activision|blizzard|bethesda|2k games|take-two|"
    r"capcom|square enix|bandai namco|sega|konami|cd projekt|riot games|valve|epic games|"
    r"xbox game studios|microsoft studios|warner bros|thq nordic|paradox|devolver|techland|"
    r"fromsoftware|nexon|gaijin|wargaming|digital extremes|grinding gear|supergiant|hoyoverse|"
    r"croteam|bohemia|rockfish|re-logic|tripwire|deep silver|koch media|focus entertainment|"
    r"prime matter|private division|505 games|team17|curve games|annapurna|raw fury|coffee stain|"
    r"krafton|tencent|netease|garena|pearl abyss|smilegate|kakao|daedalic|kalypso|eclipse|"
    r"amplitude|frontier|rebellion|funcom|starbreeze|overkill|tinybuild|humble games|nacon|"
    r"bigben|microids|plug in digital|digerati|playstation pc|sony interactive|saber interactive|"
    r"11 bit|owlcat|larian|mimimi|aspyr|nightdive|beamdog|gsc game world|4a games|"
    r"cyberpunk|no man|unknown worlds|klei|chucklefish|team cherry|motion twin",
    re.IGNORECASE,
)
LAUNCHER_PRIORITY = {
    "FiveM": 9, "Steam": 5, "Epic Games": 5, "GOG": 5, "Rockstar": 5, "EA": 5,
    "Ubisoft Connect": 5, "Battle.net": 5, "Riot Games": 5, "Xbox": 5,
    "Rockstar/FiveM": 4, "Pasta manual": 2, "Instalador": 1,
}
# Ferramentas/redistribuíveis que não são jogos
NON_GAME_NAME_RE = re.compile(
    r"^(steamworks common redistributables|steam linux runtime.*|proton.*|steamvr.*|"
    r"steam controller.*|steam 360.*|steam link.*|steam play.*|steamworks sdk.*|"
    r"unreal engine.*|epic online services.*|easy anti-cheat.*|battleye.*)$",
    re.IGNORECASE,
)
ROCKSTAR_NON_GAME_RE = re.compile(
    r"^(launcher|social club|rockstar games launcher|rockstar games social club|sdk|"
    r"rockstar games sdk|socialclub)$",
    re.IGNORECASE,
)

_VDF_PATH_RE = re.compile(r'"path"\s+"((?:[^"\\]|\\.)*)"', re.IGNORECASE)
_VDF_OLD_RE = re.compile(r'^\s*"\d+"\s+"([A-Za-z]:[^"]+)"', re.MULTILINE)


def _unescape_vdf(text: str) -> str:
    return text.replace("\\\\", "\\").replace('\\"', '"')


def _subkeys(path: str) -> list[str]:
    out: list[str] = []
    try:
        hive, sub = reg.split_path(path)
        with winreg.OpenKey(hive, sub, 0, winreg.KEY_READ) as k:
            i = 0
            while True:
                try:
                    out.append(winreg.EnumKey(k, i))
                except OSError:
                    break
                i += 1
    except OSError:
        pass
    return out


def _reg_str(path: str, name: str) -> str | None:
    val = reg.read_value(path, name, None)
    if val is None:
        return None
    text = str(val).strip()
    return text or None


# --------------------------------------------------------------------- parsers
def parse_vdf_library_folders(text: str) -> list[str]:
    paths: list[str] = []
    for m in _VDF_PATH_RE.finditer(text):
        p = _unescape_vdf(m.group(1)).strip()
        if p and p not in paths:
            paths.append(p)
    if not paths:
        for m in _VDF_OLD_RE.finditer(text):
            p = _unescape_vdf(m.group(1)).strip()
            if p and p not in paths:
                paths.append(p)
    return paths


def parse_appmanifest(text: str) -> dict | None:
    def field(name: str) -> str:
        m = re.search(r'"%s"\s+"((?:[^"\\]|\\.)*)"' % re.escape(name), text, re.IGNORECASE)
        return _unescape_vdf(m.group(1)) if m else ""

    name = field("name")
    installdir = field("installdir")
    if not name or not installdir:
        return None
    try:
        size = int(field("SizeOnDisk") or 0)
    except ValueError:
        size = 0
    return {"appid": field("appid"), "name": name, "installdir": installdir, "size_bytes": size}


# ------------------------------------------------------------------ executáveis
def _iter_exes(root: Path, max_depth: int = 3):
    out: list[Path] = []

    def walk(d: Path, depth: int):
        if depth > max_depth or len(out) > 250:
            return
        try:
            entries = list(os.scandir(d))
        except OSError:
            return
        for e in entries:
            try:
                if e.is_file():
                    if e.name.lower().endswith(".exe"):
                        out.append(Path(e.path))
                elif e.is_dir():
                    low = e.name.lower()
                    if depth < max_depth and low not in SKIP_DIRS and not low.startswith(".") and not low.endswith("_data"):
                        walk(Path(e.path), depth + 1)
            except OSError:
                continue

    walk(root, 0)
    return out


def find_game_exe(install_dir: str | Path, hint: str | None = None) -> str | None:
    """Heurística para achar o executável principal do jogo dentro da pasta."""
    root = Path(install_dir)
    if not root.exists():
        return None
    if hint:
        rel = str(hint).replace("/", "\\")
        direct = Path(rel) if Path(rel).is_absolute() else root / rel
        try:
            if direct.is_file() and direct.suffix.lower() == ".exe":
                return str(direct)
        except OSError:
            pass
        hname = Path(rel).name.lower()
        if hname:
            for p in _iter_exes(root, 3):
                if p.name.lower() == hname:
                    return str(p)
    candidates = [p for p in _iter_exes(root, 3) if not SKIP_EXE_RE.search(p.stem)]
    if not candidates:
        return None
    try:
        return str(max(candidates, key=lambda p: p.stat().st_size))
    except OSError:
        return str(candidates[0])


# ---------------------------------------------------------------------- Steam
def find_steam_root() -> Path | None:
    candidates: list[str] = []
    for path, name in (("HKCU\\Software\\Valve\\Steam", "SteamPath"),
                       ("HKLM\\SOFTWARE\\WOW6432Node\\Valve\\Steam", "InstallPath"),
                       ("HKLM\\SOFTWARE\\Valve\\Steam", "InstallPath")):
        val = _reg_str(path, name)
        if val:
            candidates.append(val)
    candidates += [r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"]
    for cand in candidates:
        try:
            p = Path(cand.replace("/", "\\"))
            if (p / "steamapps").exists():
                return p
        except OSError:
            continue
    return None


def load_steam_games(steam_root: str | Path) -> list[dict]:
    root = Path(steam_root)
    libs: list[Path] = []

    def add_lib(p) -> None:
        try:
            p = Path(str(p).replace("/", "\\"))
        except OSError:
            return
        if p.exists() and all(str(p).lower() != str(x).lower() for x in libs):
            libs.append(p)

    add_lib(root)
    lf = root / "steamapps" / "libraryfolders.vdf"
    if lf.exists():
        try:
            for p in parse_vdf_library_folders(lf.read_text(encoding="utf-8", errors="replace")):
                add_lib(p)
        except OSError:
            pass
    games: list[dict] = []
    for lib in libs:
        steamapps = lib / "steamapps"
        if not steamapps.exists():
            continue
        for mf in sorted(steamapps.glob("appmanifest_*.acf")):
            try:
                info = parse_appmanifest(mf.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            if not info:
                continue
            install = steamapps / "common" / info["installdir"]
            if not install.exists():
                continue
            games.append({
                "name": info["name"], "launcher": "Steam", "path": str(install),
                "size_bytes": info["size_bytes"] or None, "exe_hint": None, "exe": None,
                "store_id": info["appid"],
            })
    return games


# ----------------------------------------------------------------------- Epic
def load_epic_games(manifests_dir: str | Path) -> list[dict]:
    d = Path(manifests_dir)
    out: list[dict] = []
    if not d.exists():
        return out
    for f in sorted(d.glob("*.item")):
        try:
            data = json.loads(f.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        name = str(data.get("DisplayName") or data.get("MandatoryAppFolderName") or "").strip()
        loc = str(data.get("InstallLocation") or "").strip()
        if not name or not loc:
            continue
        try:
            install = Path(loc)
            if not install.exists():
                continue
        except OSError:
            continue
        size = None
        for key in ("InstallSize", "StagingStoreSize", "SizeOnDisk"):
            if data.get(key):
                try:
                    size = int(data[key])
                    break
                except (TypeError, ValueError):
                    pass
        out.append({
            "name": name, "launcher": "Epic Games", "path": str(install), "size_bytes": size,
            "exe_hint": (str(data.get("LaunchExecutable")).strip() or None) if data.get("LaunchExecutable") else None,
            "exe": None, "store_id": str(data.get("AppName") or ""),
        })
    return out


# ------------------------------------------------------- lojas via registro
def find_gog_games() -> list[dict]:
    out = []
    for root in ("HKLM\\SOFTWARE\\WOW6432Node\\GOG.com\\Games", "HKLM\\SOFTWARE\\GOG.com\\Games",
                 "HKCU\\Software\\GOG.com\\Games"):
        for sub in _subkeys(root):
            p = root + "\\" + sub
            name = _reg_str(p, "gameName")
            path = _reg_str(p, "path")
            if not name or not path:
                continue
            try:
                if not Path(path).exists():
                    continue
            except OSError:
                continue
            out.append({"name": name, "launcher": "GOG", "path": path, "size_bytes": None,
                        "exe_hint": _reg_str(p, "exe"), "exe": None, "store_id": sub})
    return out


def find_rockstar_games() -> list[dict]:
    out = []
    for root in ("HKLM\\SOFTWARE\\WOW6432Node\\Rockstar Games", "HKLM\\SOFTWARE\\Rockstar Games"):
        for sub in _subkeys(root):
            p = root + "\\" + sub
            folder = _reg_str(p, "InstallFolder")
            if not folder:
                continue
            try:
                if not Path(folder).is_dir():
                    continue
            except OSError:
                continue
            out.append({"name": sub, "launcher": "Rockstar", "path": folder, "size_bytes": None,
                        "exe_hint": None, "exe": None, "store_id": sub})
    return out


def find_ea_games() -> list[dict]:
    out = []
    for root in ("HKLM\\SOFTWARE\\WOW6432Node\\EA Games", "HKLM\\SOFTWARE\\EA Games",
                 "HKCU\\Software\\EA Games"):
        for sub in _subkeys(root):
            p = root + "\\" + sub
            folder = _reg_str(p, "Install Dir") or _reg_str(p, "InstallDir")
            if not folder:
                continue
            try:
                if not Path(folder).exists():
                    continue
            except OSError:
                continue
            out.append({"name": sub, "launcher": "EA", "path": folder, "size_bytes": None,
                        "exe_hint": None, "exe": None, "store_id": sub})
    return out


def find_ubisoft_games() -> list[dict]:
    out = []
    names: dict[str, str] = {}
    for root in ("HKLM\\SOFTWARE\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall",
                 "HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall"):
        for sub in _subkeys(root):
            low = sub.lower()
            if low.startswith("uplay install"):
                dn = _reg_str(root + "\\" + sub, "DisplayName")
                if dn:
                    names[sub.split()[-1]] = dn
    for root in ("HKLM\\SOFTWARE\\WOW6432Node\\Ubisoft\\Launcher\\Installs",
                 "HKLM\\SOFTWARE\\Ubisoft\\Launcher\\Installs"):
        for sub in _subkeys(root):
            p = root + "\\" + sub
            folder = _reg_str(p, "InstallDir")
            if not folder:
                continue
            try:
                if not Path(folder).exists():
                    continue
            except OSError:
                continue
            out.append({"name": names.get(sub, f"Jogo Ubisoft {sub}"), "launcher": "Ubisoft Connect",
                        "path": folder, "size_bytes": None, "exe_hint": None, "exe": None, "store_id": sub})
    return out


def find_battlenet_games() -> list[dict]:
    out = []
    for root in ("HKLM\\SOFTWARE\\WOW6432Node\\Blizzard Entertainment", "HKLM\\SOFTWARE\\Blizzard Entertainment"):
        for sub in _subkeys(root):
            low = sub.lower()
            if "battle.net" in low or low == "blizzard":
                continue
            p = root + "\\" + sub
            folder = _reg_str(p, "InstallPath")
            if not folder:
                continue
            try:
                if not Path(folder).exists():
                    continue
            except OSError:
                continue
            out.append({"name": sub, "launcher": "Battle.net", "path": folder, "size_bytes": None,
                        "exe_hint": None, "exe": None, "store_id": sub})
    return out


def find_riot_games() -> list[dict]:
    out = []
    for root in ("HKLM\\SOFTWARE\\WOW6432Node\\Riot Games, Inc", "HKLM\\SOFTWARE\\Riot Games, Inc",
                 "HKCU\\Software\\Riot Games, Inc", "HKLM\\SOFTWARE\\WOW6432Node\\Riot Games",
                 "HKCU\\Software\\Riot Games"):
        for sub in _subkeys(root):
            p = root + "\\" + sub
            folder = None
            for vn in ("InstallLocation", "InstallDir", "Location", "Path"):
                folder = _reg_str(p, vn)
                if folder:
                    break
            if not folder:
                continue
            try:
                if not Path(folder).exists():
                    continue
            except OSError:
                continue
            out.append({"name": sub, "launcher": "Riot Games", "path": folder, "size_bytes": None,
                        "exe_hint": None, "exe": None, "store_id": sub})
    try:
        rg = Path(r"C:\Riot Games")
        if rg.exists():
            for sub in sorted(rg.iterdir()):
                if sub.is_dir() and any(sub.glob("*.exe")):
                    out.append({"name": sub.name, "launcher": "Riot Games", "path": str(sub),
                                "size_bytes": None, "exe_hint": None, "exe": None, "store_id": sub.name})
    except OSError:
        pass
    return out


def find_xbox_games() -> list[dict]:
    """Procura a pasta XboxGames em todas as unidades (C:, D:, E:...)."""
    out = []
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        base = Path(f"{letter}:\\XboxGames")
        try:
            if not base.is_dir():
                continue
            for sub in sorted(base.iterdir()):
                if sub.is_dir() and (sub / "Content").exists():
                    out.append({"name": sub.name, "launcher": "Xbox", "path": str(sub),
                                "size_bytes": None, "exe_hint": None, "exe": None, "store_id": sub.name})
        except OSError:
            continue
    return out


# ------------------------------------------------------- pastas manuais (config)
def _extra_folders_file() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "MouraoTech" / "extra_games.json"


def load_extra_folders() -> list[str]:
    try:
        p = _extra_folders_file()
        if not p.exists():
            return []
        data = json.loads(p.read_text(encoding="utf-8"))
        folders = data.get("folders", []) if isinstance(data, dict) else []
        return [str(f) for f in folders if isinstance(f, str) and f]
    except Exception:
        return []


def save_extra_folders(folders: list[str]) -> None:
    p = _extra_folders_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"folders": folders}, ensure_ascii=False, indent=2), encoding="utf-8")


def add_extra_folder(path: str | Path) -> bool:
    p = str(Path(path))
    if not Path(p).is_dir():
        raise ValueError(f"Pasta não encontrada: {p}")
    folders = load_extra_folders()
    key = _norm_path(p)
    if any(_norm_path(f) == key for f in folders):
        return False
    folders.append(p)
    save_extra_folders(folders)
    return True


def clear_extra_folders() -> None:
    try:
        _extra_folders_file().unlink()
    except OSError:
        pass


def load_extra_folder_games() -> list[dict]:
    out = []
    for folder in load_extra_folders():
        p = Path(folder)
        try:
            if not p.is_dir():
                continue
        except OSError:
            continue
        out.append({"name": p.name or str(p), "launcher": "Pasta manual", "path": str(p),
                    "size_bytes": None, "exe_hint": None, "exe": None, "store_id": "manual"})
    return out


def find_uninstall_games() -> list[dict]:
    """Fallback: programas instalados de publishers de jogos (instaladores próprios)."""
    out = []
    roots = ("HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall",
             "HKLM\\SOFTWARE\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall",
             "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall")
    for root in roots:
        for sub in _subkeys(root):
            p = root + "\\" + sub
            name = _reg_str(p, "DisplayName")
            loc = _reg_str(p, "InstallLocation")
            pub = _reg_str(p, "Publisher") or ""
            if not name or not loc:
                continue
            loc = loc.strip().strip('"')
            if not loc:
                continue
            if STORE_EXCLUDE_RE.search(name) or STORE_EXCLUDE_RE.search(pub):
                continue
            if not GAME_PUBLISHER_RE.search(pub):
                continue
            try:
                if not Path(loc).exists():
                    continue
            except OSError:
                continue
            out.append({"name": name, "launcher": "Instalador", "path": loc, "size_bytes": None,
                        "exe_hint": _reg_str(p, "DisplayIcon"), "exe": None, "store_id": sub})
    return out


# ---------------------------------------------------------------- orquestração
def _norm_path(p: str) -> str:
    try:
        return os.path.normcase(os.path.abspath(p)).rstrip("\\/")
    except Exception:
        return str(p).lower()


def merge_games(games: list[dict]) -> list[dict]:
    """Remove duplicatas (mesma pasta vinda de fontes diferentes) preservando o melhor rótulo."""
    by_path: dict[str, dict] = {}
    for g in games:
        key = _norm_path(g.get("path") or "")
        if not g.get("path"):
            continue
        name = g.get("name") or ""
        if NON_GAME_NAME_RE.match(name):
            continue
        if g.get("launcher") == "Rockstar" and ROCKSTAR_NON_GAME_RE.match(name):
            continue
        if key in by_path:
            cur = by_path[key]
            if not cur.get("size_bytes") and g.get("size_bytes"):
                cur["size_bytes"] = g["size_bytes"]
            if not cur.get("exe_hint") and g.get("exe_hint"):
                cur["exe_hint"] = g["exe_hint"]
            if LAUNCHER_PRIORITY.get(g.get("launcher"), 0) > LAUNCHER_PRIORITY.get(cur.get("launcher"), 0):
                cur["launcher"] = g["launcher"]
                if g.get("name"):
                    cur["name"] = g["name"]
        else:
            by_path[key] = dict(g)
    return sorted(by_path.values(), key=lambda g: (g.get("name") or "").lower())


def find_games(fivem: dict | None = None) -> list[dict]:
    games: list[dict] = []
    try:
        steam = find_steam_root()
        if steam is not None:
            games += load_steam_games(steam)
    except Exception:
        pass
    try:
        program_data = Path(os.environ.get("ProgramData", r"C:\ProgramData"))
        games += load_epic_games(program_data / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests")
    except Exception:
        pass
    for fn in (find_gog_games, find_rockstar_games, find_ea_games, find_ubisoft_games,
               find_battlenet_games, find_riot_games, find_xbox_games, find_uninstall_games):
        try:
            games += fn()
        except Exception:
            continue

    try:
        games += load_extra_folder_games()
    except Exception:
        pass

    games = merge_games(games)

    # FiveM e pasta base do GTA V (quando existirem)
    fv = fivem or {}
    if fv.get("installed") and fv.get("install_dir"):
        exes = fv.get("exe_paths") or []
        games.append({
            "name": "FiveM (GTA RP)", "launcher": "FiveM", "path": fv["install_dir"],
            "size_bytes": None, "exe_hint": None, "exe": exes[0] if exes else None,
            "store_id": "fivem",
        })
    gta = fv.get("gta_v_path")
    if gta:
        try:
            if Path(gta).exists():
                known = {_norm_path(g["path"]) for g in games}
                if _norm_path(gta) not in known:
                    games.append({
                        "name": "Grand Theft Auto V (base do FiveM)", "launcher": "Rockstar/FiveM",
                        "path": gta, "size_bytes": None, "exe_hint": None, "exe": None,
                        "store_id": "gta5-base",
                    })
        except OSError:
            pass

    for g in games:
        if not g.get("exe"):
            try:
                g["exe"] = find_game_exe(g["path"], g.get("exe_hint"))
            except Exception:
                g["exe"] = None
    return sorted(games, key=lambda g: (g.get("name") or "").lower())
