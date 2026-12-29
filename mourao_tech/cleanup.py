"""Limpeza segura de arquivos desnecessários (temporários, relatórios de erro e caches antigos).

Regras de segurança:
  - Só atua dentro das pastas conhecidas de temporários/relatórios/caches listadas abaixo.
  - Só apaga arquivos mais antigos que a idade mínima da categoria (2 a 7 dias).
  - Ignora links simbólicos/junctions (reparse points) e arquivos em uso.
  - Nunca apaga a pasta raiz da categoria nem desinstala nada.
  - Opcionalmente envia os arquivos para a Lixeira (reciclagem) em vez de excluir de vez.
"""
from __future__ import annotations

import ctypes
import glob
import os
import stat
import time
from ctypes import wintypes

_FILE_ATTRIBUTE_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)

_FO_DELETE = 3
_FOF_SILENT = 0x0004
_FOF_NOCONFIRMATION = 0x0010
_FOF_ALLOWUNDO = 0x0040
_FOF_NOERRORUI = 0x0400


class _SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("wFunc", wintypes.UINT),
        ("pFrom", wintypes.LPCWSTR),
        ("pTo", wintypes.LPCWSTR),
        ("fFlags", ctypes.c_ushort),
        ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", ctypes.c_void_p),
        ("lpszProgressTitle", wintypes.LPCWSTR),
    ]


def send_to_recycle_bin(path: str) -> bool:
    """Envia um arquivo para a Lixeira do Windows (SHFileOperationW + FOF_ALLOWUNDO)."""
    try:
        op = _SHFILEOPSTRUCTW()
        op.hwnd = None
        op.wFunc = _FO_DELETE
        op.pFrom = path + "\0"  # + terminador do ctypes = duplo NUL
        op.pTo = None
        op.fFlags = _FOF_ALLOWUNDO | _FOF_NOCONFIRMATION | _FOF_SILENT | _FOF_NOERRORUI
        rc = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        return rc == 0 and not op.fAnyOperationsAborted
    except Exception:
        return False


def _is_reparse(st) -> bool:
    return bool(getattr(st, "st_file_attributes", 0) & _FILE_ATTRIBUTE_REPARSE_POINT)


def default_categories(fivem: dict | None = None, steam_root=None) -> list[dict]:
    local = os.environ.get("LOCALAPPDATA", "")
    appdata = os.environ.get("APPDATA", "")
    windir = os.environ.get("WINDIR", r"C:\Windows")
    programdata = os.environ.get("ProgramData", r"C:\ProgramData")
    temp = os.environ.get("TEMP") or os.path.join(local, "Temp")
    cats = [
        {
            "key": "user_temp",
            "title": "Arquivos temporários do usuário",
            "desc": "Pasta Temp do usuário (restos de instaladores, caches temporários). Arquivos em uso e "
                    "recentes são ignorados.",
            "paths": [temp],
            "min_age_days": 2,
            "requires_admin": False,
        },
        {
            "key": "windows_temp",
            "title": "Arquivos temporários do Windows",
            "desc": "C:\\Windows\\Temp. A maior parte só é removida com privilégios de administrador.",
            "paths": [os.path.join(windir, "Temp")],
            "min_age_days": 2,
            "requires_admin": True,
        },
        {
            "key": "wer",
            "title": "Relatórios de erro e crash dumps",
            "desc": "Relatórios do Windows Error Reporting e dumps de travamento antigos.",
            "paths": [
                os.path.join(local, "Microsoft", "Windows", "WER", "ReportArchive"),
                os.path.join(local, "Microsoft", "Windows", "WER", "ReportQueue"),
                os.path.join(local, "CrashDumps"),
                os.path.join(programdata, "Microsoft", "Windows", "WER", "ReportArchive"),
                os.path.join(programdata, "Microsoft", "Windows", "WER", "ReportQueue"),
            ],
            "min_age_days": 7,
            "requires_admin": False,
        },
        {
            "key": "wu_cache",
            "title": "Cache de downloads do Windows Update",
            "desc": "Arquivos de atualizações antigas em SoftwareDistribution\\Download. O Windows baixa de novo "
                    "se precisar.",
            "paths": [os.path.join(windir, "SoftwareDistribution", "Download")],
            "min_age_days": 7,
            "requires_admin": True,
        },
        {
            "key": "driver_installers",
            "title": "Instaladores antigos de drivers (NVIDIA / AMD)",
            "desc": "Pastas C:\\NVIDIA e C:\\AMD com arquivos de extração de drivers já instalados.",
            "paths": [r"C:\NVIDIA", r"C:\AMD"],
            "min_age_days": 7,
            "requires_admin": True,
        },
    ]
    chrome = os.path.join(local, "Google", "Chrome", "User Data")
    edge = os.path.join(local, "Microsoft", "Edge", "User Data")
    cats += [
        {
            "key": "discord_cache",
            "title": "Caches do Discord",
            "desc": "Caches de imagens e código do Discord (feche o Discord para liberar tudo).",
            "paths": [os.path.join(appdata, "discord", "Cache"),
                      os.path.join(appdata, "discord", "Code Cache"),
                      os.path.join(appdata, "discord", "GPUCache")],
            "min_age_days": 7,
            "requires_admin": False,
        },
        {
            "key": "d3d_cache",
            "title": "Cache de shaders do DirectX (D3DSCache)",
            "desc": "Cache de shaders do DirectX. O Windows recria; o primeiro carregamento de cada jogo pode "
                    "ficar um pouco mais lento. Desmarcado por padrão.",
            "paths": [os.path.join(local, "D3DSCache")],
            "min_age_days": 7,
            "requires_admin": False,
            "default_on": False,
        },
        {
            "key": "browser_cache",
            "title": "Caches de navegadores (Chrome / Edge)",
            "desc": "Caches de páginas e código de todos os perfis do Chrome e Edge (feche os navegadores antes). "
                    "Desmarcado por padrão.",
            "paths": [os.path.join(chrome, "*", "Cache"), os.path.join(chrome, "*", "Code Cache"),
                      os.path.join(chrome, "*", "GPUCache"),
                      os.path.join(edge, "*", "Cache"), os.path.join(edge, "*", "Code Cache"),
                      os.path.join(edge, "*", "GPUCache")],
            "min_age_days": 7,
            "requires_admin": False,
            "default_on": False,
        },
    ]
    if steam_root:
        sr = str(steam_root)
        cats.append({
            "key": "steam_cache",
            "title": "Restos de downloads do Steam",
            "desc": "Arquivos de downloads interrompidos do Steam (steamapps\\downloading e \\temp). "
                    "Desmarcado por padrão.",
            "paths": [os.path.join(sr, "steamapps", "downloading"), os.path.join(sr, "steamapps", "temp")],
            "min_age_days": 7,
            "requires_admin": False,
            "default_on": False,
        })
    fv = fivem or {}
    if fv.get("installed") and fv.get("install_dir"):
        cats.append({
            "key": "fivem_logs",
            "title": "Logs e crashes antigos do FiveM",
            "desc": "Logs e relatórios de crash antigos da pasta do FiveM (o jogo recria quando precisar).",
            "paths": [os.path.join(fv["install_dir"], "logs"), os.path.join(fv["install_dir"], "crashes")],
            "min_age_days": 3,
            "requires_admin": False,
        })
    return cats


def _existing(paths) -> list[str]:
    out: list[str] = []
    for p in paths:
        if not p:
            continue
        try:
            p = os.fspath(p)
            matches = glob.glob(p) if any(ch in p for ch in "*?[") else [p]
        except (OSError, TypeError, ValueError):
            continue
        for m in matches:
            try:
                if os.path.isdir(m) and m not in out:
                    out.append(m)
            except OSError:
                continue
    return out


def scan_paths(paths, min_age_days: float, now: float | None = None) -> tuple[int, int]:
    """Retorna (quantidade, bytes) de arquivos elegíveis para remoção."""
    now = time.time() if now is None else now
    cutoff = now - float(min_age_days) * 86400
    count = 0
    size = 0
    for root in _existing(paths):
        for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
            kept = []
            for d in dirnames:
                try:
                    st = os.stat(os.path.join(dirpath, d), follow_symlinks=False)
                    if not _is_reparse(st):
                        kept.append(d)
                except OSError:
                    continue
            dirnames[:] = kept
            for fn in filenames:
                p = os.path.join(dirpath, fn)
                try:
                    st = os.stat(p, follow_symlinks=False)
                    if _is_reparse(st) or st.st_mtime > cutoff:
                        continue
                    count += 1
                    size += int(st.st_size)
                except OSError:
                    continue
    return count, size


def clean_paths(paths, min_age_days: float, now: float | None = None, recycle: bool = False) -> dict:
    """Remove (ou recicla) os arquivos elegíveis. Retorna {'files', 'dirs', 'freed', 'errors'}."""
    now = time.time() if now is None else now
    cutoff = now - float(min_age_days) * 86400
    files = dirs = freed = errors = 0
    for root in _existing(paths):
        root_key = os.path.normcase(os.path.abspath(root))
        for dirpath, _dirnames, filenames in os.walk(root, topdown=False, followlinks=False):
            try:
                if _is_reparse(os.stat(dirpath, follow_symlinks=False)):
                    continue
            except OSError:
                continue
            for fn in filenames:
                p = os.path.join(dirpath, fn)
                try:
                    st = os.stat(p, follow_symlinks=False)
                    if _is_reparse(st) or st.st_mtime > cutoff:
                        continue
                    size = int(st.st_size)
                    if recycle:
                        if not send_to_recycle_bin(p):
                            errors += 1
                            continue
                    else:
                        try:
                            os.remove(p)
                        except PermissionError:
                            os.chmod(p, stat.S_IWRITE)
                            os.remove(p)
                    files += 1
                    freed += size
                except OSError:
                    errors += 1
            if not recycle and os.path.normcase(os.path.abspath(dirpath)) != root_key:
                try:
                    os.rmdir(dirpath)
                    dirs += 1
                except OSError:
                    pass
    return {"files": files, "dirs": dirs, "freed": freed, "errors": errors}


def scan_all(fivem: dict | None = None, now: float | None = None,
             categories: list[dict] | None = None, steam_root=None) -> list[dict]:
    cats = categories if categories is not None else default_categories(fivem, steam_root=steam_root)
    out = []
    for cat in cats:
        paths = _existing(cat["paths"])
        count, size = scan_paths(paths, cat["min_age_days"], now)
        out.append({
            "key": cat["key"], "title": cat["title"], "desc": cat["desc"],
            "min_age_days": cat["min_age_days"], "requires_admin": bool(cat.get("requires_admin", False)),
            "default_on": bool(cat.get("default_on", True)),
            "paths": paths, "count": count, "size": size,
        })
    return out


def clean(keys, fivem: dict | None = None, now: float | None = None,
          categories: list[dict] | None = None, recycle: bool = False, steam_root=None) -> list[dict]:
    cats = categories if categories is not None else default_categories(fivem, steam_root=steam_root)
    wanted = set(keys or [])
    results = []
    for cat in cats:
        if cat["key"] not in wanted:
            continue
        paths = _existing(cat["paths"])
        res = clean_paths(paths, cat["min_age_days"], now, recycle=recycle)
        res["key"] = cat["key"]
        res["title"] = cat["title"]
        results.append(res)
    return results
