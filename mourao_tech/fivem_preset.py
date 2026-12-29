"""Preset gráfico do FiveM / GTA V Legacy (arquivo gta5_settings.xml).

Todos os valores foram validados contra a tabela de valores aceitos pelo GTA V
(versão 27 do arquivo). O preset só altera valores de tags já existentes,
preservando o restante do arquivo (versão, VideoCardDescription, seções etc.).
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

SHADOW_NAMES = {"0": "Desligado", "1": "Normal", "2": "Alto", "3": "Muito alto"}
REFLECTION_NAMES = {"0": "Normal", "1": "Alto", "2": "Muito alto", "3": "Ultra"}
SSAO_NAMES = {"0": "Desligado", "1": "Normal", "2": "Alto"}
POSTFX_NAMES = {"0": "Normal", "1": "Alto", "2": "Muito alto", "3": "Ultra"}
WINDOWED_NAMES = {"0": "Tela cheia", "1": "Janela", "2": "Janela sem bordas"}

# Preset "Equilibrado (recomendado)": muito mais FPS mantendo boa aparência.
BASE = {
    "Tessellation": "1",
    "LodScale": "0.500000",
    "PedLodBias": "0.200000",
    "VehicleLodBias": "0.000000",
    "ShadowQuality": "1",
    "ReflectionQuality": "0",
    "ReflectionMSAA": "0",
    "SSAO": "0",
    "AnisotropicFiltering": "16",
    "MSAA": "0",
    "MSAAFragments": "0",
    "MSAAQuality": "0",
    "SamplingMode": "0",
    "TextureQuality": "1",
    "ParticleQuality": "0",
    "WaterQuality": "0",
    "GrassQuality": "0",
    "ShaderQuality": "0",
    "Shadow_SoftShadows": "0",
    "UltraShadows_Enabled": "false",
    "Shadow_ParticleShadows": "false",
    "Shadow_Distance": "0.000000",
    "Shadow_LongShadows": "false",
    "Reflection_MipBlur": "false",
    "FXAA_Enabled": "true",
    "TXAA_Enabled": "false",
    "Lighting_FogVolumes": "false",
    "Shader_SSA": "false",
    "DX_Version": "2",
    "CityDensity": "0.300000",
    "PedVarietyMultiplier": "0.300000",
    "VehicleVarietyMultiplier": "0.300000",
    "PostFX": "0",
    "DoF": "false",
    "HdStreamingInFlight": "false",
    "MaxLodScale": "0.000000",
    "MotionBlurStrength": "0.000000",
}

# "Máximo FPS": para PCs bem fracos ou quem quer o teto absoluto.
EXTREME = {
    "Tessellation": "0",
    "LodScale": "0.300000",
    "ShadowQuality": "0",
    "AnisotropicFiltering": "8",
    "TextureQuality": "0",
    "FXAA_Enabled": "false",
    "CityDensity": "0.100000",
    "PedVarietyMultiplier": "0.100000",
    "VehicleVarietyMultiplier": "0.100000",
}

PROFILES = {
    "equilibrado": {**BASE},
    "maximo": {**BASE, **EXTREME},
}

PROFILE_LABELS = {
    "equilibrado": "Equilibrado (recomendado)",
    "maximo": "Máximo FPS",
}
LABEL_TO_PROFILE = {v: k for k, v in PROFILE_LABELS.items()}

TARGET_LABELS = {
    "Sombras": "Normal (Sharp)",
    "Reflexos": "Normal, sem MSAA",
    "Oclusão de ambiente (SSAO)": "Desligado",
    "PostFX": "Normal",
    "Fog volumes / Shader SSA": "Desligado",
    "População": "0.3 ou menos",
    "Tela cheia": "Tela cheia",
    "Taxa de atualização": "Hz máximo do monitor",
}


def profile_values(profile: str, refresh_rate: int | None = None, windowed: str = "0") -> dict[str, str]:
    if profile not in PROFILES:
        raise ValueError(f"Perfil desconhecido: {profile!r}")
    values = dict(PROFILES[profile])
    if refresh_rate:
        values["RefreshRate"] = str(int(refresh_rate))
    values["Windowed"] = str(windowed)
    values["VSync"] = "0"
    values["PauseOnFocusLoss"] = values.get("PauseOnFocusLoss", "1")
    return values


def get_values(xml_text: str) -> dict[str, str]:
    """Lê todas as tags <Tag value="..."/> das seções graphics/video/audio."""
    root = ET.fromstring(xml_text)
    out: dict[str, str] = {}
    for section in ("graphics", "video", "audio"):
        el = root.find(section)
        if el is None:
            continue
        for child in el:
            value = child.get("value")
            if value is not None:
                out[child.tag] = value
    return out


def apply_preset(xml_text: str, profile: str = "equilibrado",
                 refresh_rate: int | None = None, windowed: str = "0") -> str:
    """Retorna o XML com os valores do perfil aplicados (sem tocar no resto do arquivo)."""
    values = profile_values(profile, refresh_rate=refresh_rate, windowed=windowed)
    new = xml_text
    for tag, val in values.items():
        pattern = re.compile(r'(<%s\s+value=")[^"]*("\s*/>)' % re.escape(tag))
        if pattern.search(new):
            new = pattern.sub(lambda m, v=val: m.group(1) + escape(v, {'"': "&quot;"}) + m.group(2), new, count=1)

    # Validação: o XML precisa continuar íntegro e com os valores desejados.
    ET.fromstring(new)
    got = get_values(new)
    missing = [t for t in values if t != "PauseOnFocusLoss" and got.get(t) != values[t]]
    if missing:
        raise ValueError("Não foi possível aplicar: " + ", ".join(sorted(missing)))
    if not new.lstrip().startswith("<?xml"):
        new = '<?xml version="1.0" encoding="UTF-8"?>\n' + new
    return new


def evaluate(xml_text: str, refresh_rate: int | None = None) -> dict:
    """Avalia o quão otimizado está o arquivo atual. Retorna checks e contagem."""
    v = get_values(xml_text)

    def i(tag: str, default: int = 0) -> int:
        try:
            return int(float(v.get(tag, default)))
        except (TypeError, ValueError):
            return default

    def f(tag: str, default: float = 0.0) -> float:
        try:
            return float(v.get(tag, default))
        except (TypeError, ValueError):
            return default

    def b(tag: str) -> bool:
        return str(v.get(tag, "false")).strip().lower() == "true"

    checks: list[dict] = []

    def add(label: str, ok: bool, current: str):
        checks.append({"label": label, "ok": bool(ok), "current": current})

    sq = v.get("ShadowQuality", "?")
    add("Sombras", i("ShadowQuality") <= 1 and i("Shadow_SoftShadows") == 0,
        SHADOW_NAMES.get(sq, sq))
    rq = v.get("ReflectionQuality", "?")
    add("Reflexos", i("ReflectionQuality") == 0 and i("ReflectionMSAA") == 0,
        REFLECTION_NAMES.get(rq, rq))
    ssao = v.get("SSAO", "?")
    add("Oclusão de ambiente (SSAO)", i("SSAO") == 0, SSAO_NAMES.get(ssao, ssao))
    pfx = v.get("PostFX", "?")
    add("PostFX", i("PostFX") == 0, POSTFX_NAMES.get(pfx, pfx))
    add("Fog volumes / Shader SSA", (not b("Lighting_FogVolumes")) and (not b("Shader_SSA")),
        "Ligado" if (b("Lighting_FogVolumes") or b("Shader_SSA")) else "Desligado")
    pop = max(f("CityDensity"), f("PedVarietyMultiplier"), f("VehicleVarietyMultiplier"))
    add("População", f("CityDensity") <= 0.4 + 1e-9 and f("PedVarietyMultiplier") <= 0.4 + 1e-9
        and f("VehicleVarietyMultiplier") <= 0.4 + 1e-9, f"{pop:.1f}")
    win = v.get("Windowed", "?")
    add("Tela cheia", win == "0", WINDOWED_NAMES.get(win, win))
    if refresh_rate:
        add("Taxa de atualização", i("RefreshRate") >= int(refresh_rate), f"{i('RefreshRate')} Hz")

    passed = sum(1 for c in checks if c["ok"])
    return {
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "optimized": passed == len(checks),
    }


def describe_changes(xml_text: str, refresh_rate: int | None = None) -> list[str]:
    """Lista legível do que está pendente: 'Sombras: Alto → Normal (Sharp)'."""
    ev = evaluate(xml_text, refresh_rate=refresh_rate)
    lines = []
    for c in ev["checks"]:
        if not c["ok"]:
            lines.append(f"{c['label']}: {c['current']} → {TARGET_LABELS.get(c['label'], 'ideal')}")
    return lines
