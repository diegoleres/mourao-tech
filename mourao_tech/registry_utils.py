"""Utilitários para ler/escrever o Registro do Windows com backup fiel de valores."""
from __future__ import annotations

import base64
import winreg

HIVES = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}

_STR_TYPES = (winreg.REG_SZ, winreg.REG_EXPAND_SZ)
_INT_TYPES = (winreg.REG_DWORD, winreg.REG_QWORD)


def split_path(path: str):
    """'HKCU\\Software\\...' -> (hive, subpath)."""
    if "\\" not in path:
        raise ValueError(f"Caminho de registro inválido: {path!r}")
    root, sub = path.split("\\", 1)
    root = root.strip().upper()
    if root not in HIVES or not sub:
        raise ValueError(f"Caminho de registro inválido: {path!r}")
    return HIVES[root], sub


def _open(path: str, access: int = winreg.KEY_READ):
    hive, sub = split_path(path)
    return winreg.OpenKey(hive, sub, 0, access)


def key_exists(path: str) -> bool:
    try:
        with _open(path):
            return True
    except OSError:
        return False


def list_values(path: str) -> dict:
    """Retorna {nome: (dado, tipo)} de uma chave (vazio se não existir)."""
    out = {}
    try:
        with _open(path) as k:
            i = 0
            while True:
                try:
                    name, data, typ = winreg.EnumValue(k, i)
                except OSError:
                    break
                out[name] = (data, typ)
                i += 1
    except OSError:
        pass
    return out


def read_value_ex(path: str, name: str):
    try:
        with _open(path) as k:
            data, typ = winreg.QueryValueEx(k, name)
            return data, typ
    except OSError:
        return None, None


def read_value(path: str, name: str, default=None):
    data, _ = read_value_ex(path, name)
    return default if data is None else data


def write_value(path: str, name: str, typ: int, value) -> None:
    hive, sub = split_path(path)
    with winreg.CreateKeyEx(hive, sub, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, name, 0, typ, value)


def delete_value(path: str, name: str) -> bool:
    try:
        with _open(path, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, name)
        return True
    except OSError:
        return False


def delete_tree(path: str) -> None:
    """Apaga uma chave e subchaves (usado apenas em testes/limpeza)."""
    hive, sub = split_path(path)
    try:
        with _open(path, winreg.KEY_READ | winreg.KEY_WRITE) as k:
            while True:
                try:
                    child = winreg.EnumKey(k, 0)
                except OSError:
                    break
                delete_tree(path + "\\" + child)
        winreg.DeleteKey(hive, sub)
    except OSError:
        pass


def encode(typ: int, data):
    if typ in _STR_TYPES:
        return str(data)
    if typ in _INT_TYPES:
        return int(data)
    if typ == winreg.REG_BINARY:
        return base64.b64encode(bytes(data)).decode("ascii")
    if typ == winreg.REG_MULTI_SZ:
        return list(data)
    return str(data)


def decode(typ: int, stored):
    if typ in _STR_TYPES:
        return str(stored)
    if typ in _INT_TYPES:
        return int(stored)
    if typ == winreg.REG_BINARY:
        return base64.b64decode(stored)
    if typ == winreg.REG_MULTI_SZ:
        return list(stored)
    return stored


def snapshot_key(path: str) -> dict:
    """Fotografia uma chave: se existe e todos os valores (para restauração exata)."""
    snap = {"exists": False, "values": {}}
    try:
        with _open(path) as k:
            snap["exists"] = True
            i = 0
            while True:
                try:
                    name, data, typ = winreg.EnumValue(k, i)
                except OSError:
                    break
                snap["values"][name] = [typ, encode(typ, data)]
                i += 1
    except OSError:
        pass
    return snap


def restore_key(path: str, snap: dict) -> None:
    """Restaura uma chave a partir de snapshot_key()."""
    hive, sub = split_path(path)
    if not snap.get("exists"):
        if not key_exists(path):
            return
        current = list_values(path)
        for name in current:
            if name not in snap.get("values", {}):
                delete_value(path, name)
        try:
            winreg.DeleteKey(hive, sub)
        except OSError:
            pass
        return

    access = winreg.KEY_SET_VALUE | winreg.KEY_READ
    with winreg.CreateKeyEx(hive, sub, 0, access) as k:
        existing = []
        i = 0
        while True:
            try:
                existing.append(winreg.EnumValue(k, i)[0])
            except OSError:
                break
            i += 1
        for name in existing:
            if name not in snap["values"]:
                try:
                    winreg.DeleteValue(k, name)
                except OSError:
                    pass
        for name, (typ, stored) in snap["values"].items():
            winreg.SetValueEx(k, name, 0, typ, decode(typ, stored))
