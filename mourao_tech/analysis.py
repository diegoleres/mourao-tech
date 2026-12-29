"""Análise do diagnóstico: gera alertas, pontuação ("saúde gamer") e recomendações."""
from __future__ import annotations

import re
from pathlib import Path

from .diagnostics import OVERLAY_PROCESSES, WIN32_PRIORITY_GAMING

LEVEL_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "good": 4}
LEVEL_LABELS = {
    "critical": "CRÍTICO",
    "high": "ALTO",
    "medium": "MÉDIO",
    "low": "INFO",
    "good": "OK",
}

HIGH_PERF_GUIDS = {
    "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c",  # Alto desempenho
    "e9a42b02-d5df-448d-aa00-03f14749eb61",  # Ultimate / Desempenho máximo
}
LOW_PERF_GUIDS = {
    "381b4222-f694-41f0-9685-ff5bb260df2e",  # Equilibrado
    "a1841308-3541-4fab-bc81-f71556f20b4a",  # Economia de energia
}

VIRTUAL_GPU_RE = re.compile(
    r"microsoft basic display|virtual|parsec|citrix|vmware|hyper-v|remote display|meta quest|oculus",
    re.IGNORECASE,
)


def _channel_of(stick: dict):
    loc = (stick.get("locator") or "").upper().replace(" ", "")
    for pat in (r"DIMM_?([AB])\d", r"CHANNEL([AB])", r"^([AB])\d", r"SLOT([AB])\d"):
        m = re.search(pat, loc)
        if m:
            return m.group(1)
    bank = (stick.get("bank") or "").strip().upper()
    return bank or None


def analyze_ram(sticks: list[dict]) -> dict:
    out = {
        "count": len(sticks), "total_gb": 0.0, "mode": "unknown",
        "channels": [], "locators": [], "configured": 0, "rated": 0,
    }
    if not sticks:
        return out
    total = sum(int(s.get("capacityBytes") or 0) for s in sticks)
    if total:
        out["total_gb"] = round(total / (1024 ** 3), 1)
    out["locators"] = [str(s.get("locator") or "?") for s in sticks]
    configured = [int(s.get("configuredMHz") or 0) for s in sticks if int(s.get("configuredMHz") or 0)]
    rated = [int(s.get("ratedMHz") or 0) for s in sticks if int(s.get("ratedMHz") or 0)]
    out["configured"] = min(configured) if configured else 0
    out["rated"] = max(rated) if rated else 0

    chans = [_channel_of(s) for s in sticks]
    known = [c for c in chans if c]
    distinct = sorted(set(known))
    out["channels"] = distinct
    if len(sticks) == 1:
        out["mode"] = "one_stick"
    elif known and len(distinct) >= 2:
        out["mode"] = "dual"
    elif known and len(distinct) == 1:
        out["mode"] = "single"
    else:
        out["mode"] = "unknown"
    return out


def is_high_performance_plan(power: dict | None) -> bool:
    power = power or {}
    guid = (power.get("guid") or "").lower()
    if guid in HIGH_PERF_GUIDS:
        return True
    if guid in LOW_PERF_GUIDS:
        return False
    name = (power.get("name") or "").lower()
    return any(k in name for k in ("desempenho", "performance", "ultimate", "máximo", "maximo"))


def real_gpus(info: dict) -> list[dict]:
    seen = set()
    out = []
    for g in info.get("gpus") or []:
        name = (g.get("name") or "").strip()
        if not name or VIRTUAL_GPU_RE.search(name) or name.lower() in seen:
            continue
        seen.add(name.lower())
        out.append(g)
    return out


def disk_media_map(info: dict) -> dict:
    """{'C': 'SSD', 'E': 'HDD', ...}"""
    out: dict[str, str] = {}
    for d in info.get("disks") or []:
        media = (d.get("media") or "").upper()
        bus = (d.get("bus") or "").upper()
        if "NVME" in bus:
            media = "SSD"
        if media not in ("SSD", "HDD"):
            media = "SSD" if media.startswith("SSD") else media
        for letter in d.get("letters") or []:
            out[str(letter).upper()[:1]] = media or "?"
    return out


def fso_target_exes(info: dict) -> list[str]:
    """Executáveis que recebem a flag de tela cheia exclusiva (jogos detectados + FiveM)."""
    out: list[str] = []
    for e in (info.get("fivem") or {}).get("exe_paths") or []:
        if e and e not in out:
            out.append(e)
    for g in info.get("games") or []:
        e = g.get("exe")
        if e and e not in out:
            out.append(e)
    return out


def _media_of(path_str: str | None, disk_media: dict) -> str | None:
    if not path_str:
        return None
    try:
        letter = Path(path_str).drive[:1].upper()
    except Exception:
        return None
    return disk_media.get(letter) if letter else None


def analyze(info: dict) -> dict:
    alerts: list[dict] = []
    items: list[dict] = []

    def add_alert(level: str, title: str, detail: str, action: str | None = None):
        alerts.append({"level": level, "title": title, "detail": detail, "action": action})

    fivem = info.get("fivem") or {}
    display = info.get("display") or {}
    reg_state = info.get("reg") or {}
    power = info.get("power") or {}
    max_hz = int(display.get("max_hz") or 0)
    cur_hz = int(display.get("hz") or 0)

    # ------------------------------------------------------------------ RAM
    ram = analyze_ram(info.get("ram") or [])
    if ram["count"]:
        mode = ram["mode"]
        cfg, rated = ram["configured"], ram["rated"]
        ch_pts = {"dual": 15, "single": 0, "one_stick": 0, "unknown": 8}.get(mode, 8)
        if not cfg:
            spd_pts = 8
        elif cfg >= 3200:
            spd_pts = 15
        elif cfg >= 3000:
            spd_pts = 13
        elif cfg >= 2933:
            spd_pts = 12
        elif cfg >= 2800:
            spd_pts = 10
        elif cfg >= 2666:
            spd_pts = 7
        elif cfg >= 2400:
            spd_pts = 4
        elif cfg >= 2133:
            spd_pts = 1
        else:
            spd_pts = 0
        mode_txt = {"dual": "dual channel", "single": "canal único", "one_stick": "1 pente",
                    "unknown": "canal não identificado"}.get(mode, mode)
        total_txt = f"{ram['total_gb']:.0f}" if float(ram["total_gb"]).is_integer() else f"{ram['total_gb']:.1f}"
        items.append({"key": "ram", "label": "Memória RAM", "pts": ch_pts + spd_pts, "max": 30,
                      "note": f"{total_txt} GB · {cfg or '?'} MHz · {mode_txt}"})

        locs = ", ".join(ram["locators"])
        if mode == "single":
            add_alert(
                "critical", "Memória em canal único — perde de 20% a 40% de FPS",
                f"Os {ram['count']} pentes estão em {locs}, que pertencem ao mesmo canal. "
                "Mova um pente para o 2º slot e o outro para o 4º (A2 + B2, contando a partir do processador): "
                "é isso que ativa o dual channel. O ganho aparece na hora, sem trocar nenhuma peça.", "guia")
        elif mode == "one_stick":
            add_alert(
                "high", "Apenas 1 pente de memória instalado",
                "Com um único pente não existe dual channel. Instale um segundo pente de mesma capacidade e "
                "frequência nos slots A2 + B2 (2º e 4º) para ganhar largura de banda de memória.", "guia")

        if cfg and rated and cfg <= rated - 400:
            level = "high" if cfg < 2933 else "medium"
            add_alert(
                level, f"XMP/DOCP desligado: RAM a {cfg} MHz (os pentes suportam {rated} MHz)",
                "Entre na BIOS (Del no boot), ative o perfil XMP/DOCP (ASUS: Ai Tweaker → Ai Overclock Tuner → "
                "D.O.C.P.) e salve com F10. Sem isso a memória fica na velocidade padrão e segura o processador.", "guia")
        if mode == "dual" and (not cfg or not rated or cfg > rated - 400):
            add_alert(
                "good", f"Memória em dual channel a {cfg or rated} MHz",
                "Configuração adequada — é o que destrava o desempenho em jogos limitados por CPU, como o FiveM.")

    # ---------------------------------------------------------- armazenamento
    disk_media = disk_media_map(info)
    st_pts, st_max, st_note = 0, 0, []
    if fivem.get("installed") and fivem.get("install_dir"):
        media = _media_of(fivem["install_dir"], disk_media)
        st_max += 6
        if media == "SSD":
            st_pts += 6
            st_note.append("FiveM no SSD")
        elif media == "HDD":
            st_note.append("FiveM no HD")
            add_alert("high", "FiveM instalado no HD",
                      "Mova a instalação do FiveM para o SSD (C:): o carregamento de texturas e o streaming do "
                      "servidor ficam bem mais rápidos e sem travadas.", None)
        else:
            st_pts += 3
            st_note.append("FiveM (disco não identificado)")
    if fivem.get("gta_v_path"):
        media = _media_of(fivem["gta_v_path"], disk_media)
        st_max += 4
        if media == "SSD":
            st_pts += 4
            st_note.append("GTA V no SSD")
        elif media == "HDD":
            st_note.append("GTA V no HD")
            add_alert("medium", f"GTA V base instalado no HD ({fivem['gta_v_path']})",
                      "O FiveM lê as texturas do jogo base desse HD. Se um dia tiver SSD com espaço, mova a pasta "
                      "do GTA V e ajuste IVPath= no CitizenFX.ini. O cache do servidor já fica no SSD, o que evita "
                      "a maior parte das travadas.", None)
        else:
            st_pts += 2
    if st_max:
        items.append({"key": "storage", "label": "Armazenamento", "pts": st_pts, "max": st_max,
                      "note": " · ".join(st_note) or "—"})

    # ------------------------------------------------------ jogos instalados
    games_info = []
    for g in info.get("games") or []:
        gg = dict(g)
        gg["media"] = _media_of(g.get("path"), disk_media)
        try:
            gg["drive"] = Path(g.get("path") or "").drive[:1].upper() or "?"
        except Exception:
            gg["drive"] = "?"
        games_info.append(gg)
    hdd_games = [g for g in games_info
                 if g.get("media") == "HDD" and g.get("launcher") not in ("FiveM", "Rockstar/FiveM")]
    if hdd_games:
        names = ", ".join(g["name"] for g in hdd_games[:5]) + ("…" if len(hdd_games) > 5 else "")
        add_alert("medium", f"{len(hdd_games)} jogo(s) instalado(s) no HD",
                  f"Jogos em HD carregam mais devagar e podem causar travamento de texturas: {names}. "
                  "Mova para o SSD os que você mais joga (ou instale os próximos no SSD).", None)

    # ---------------------------------------------------------------- monitor
    if cur_hz and max_hz:
        items.append({"key": "monitor", "label": "Monitor", "pts": 10 if cur_hz >= max_hz else 4, "max": 10,
                      "note": f"{display.get('width')}x{display.get('height')} · {cur_hz} Hz de {max_hz} Hz"})
        if cur_hz < max_hz:
            add_alert("medium", f"Monitor rodando a {cur_hz} Hz, mas suporta {max_hz} Hz",
                      "Ajuste em Configurações do Windows → Sistema → Vídeo → Configurações avançadas de vídeo → "
                      f"Taxa de atualização. O preset do FiveM também grava {max_hz} Hz no jogo.", "otimizacoes")
        if max_hz <= 75:
            add_alert("low", f"Monitor de {max_hz} Hz: acima disso você não vê mais quadros",
                      f"De {max_hz} para 150 FPS o ganho é só de latência. Para aproveitar 140+ FPS, o próximo "
                      "upgrade é um monitor de 144 Hz ou mais.", None)
        elif max_hz >= 144:
            add_alert("good", f"Monitor de {max_hz} Hz",
                      "Combina com o alvo de 140+ FPS — dá para aproveitar tudo o que o PC entrega.", None)

    # ---------------------------------------------------------------- Windows
    w_pts, w_max = 0, 0
    power_high = is_high_performance_plan(power)
    w_max += 6
    if power_high:
        w_pts += 6
    else:
        add_alert("low", f"Plano de energia '{power.get('name') or 'desconhecido'}'",
                  "Ative o plano Alto desempenho (Otimizações → Windows) para o processador não reduzir clock "
                  "durante o jogo.", "otimizacoes")
    w_max += 5
    if reg_state.get("game_mode"):
        w_pts += 5
    else:
        add_alert("low", "Modo Jogo do Windows desativado",
                  "Prioriza o jogo em primeiro plano e reduz a interferência de processos em segundo plano. "
                  "Pode ser ativado em Otimizações.", "otimizacoes")
    w_max += 4
    if not reg_state.get("game_dvr", True):
        w_pts += 4
    else:
        add_alert("low", "Gravação em segundo plano (GameDVR) ativa",
                  "A captura de tela/vídeo nativa do Windows consome CPU/GPU. Desative em Otimizações.", "otimizacoes")
    exes = fivem.get("exe_paths") or []
    if exes:
        w_max += 3
        prefs = reg_state.get("gpu_prefs") or {}
        if all("GpuPreference=2" in str(prefs.get(e, "")) for e in exes):
            w_pts += 3
        else:
            add_alert("low", "FiveM sem preferência de GPU de alto desempenho",
                      "Em notebooks ou PCs com vídeo integrado + placa dedicada, isso garante que o FiveM use a "
                      "placa dedicada. Pode ser aplicado em Otimizações.", "otimizacoes")
    w_max += 2
    if reg_state.get("hags", 0) == 2:
        w_pts += 2
    else:
        add_alert("low", "HAGS (agendamento de GPU por hardware) desativado — opcional",
                  "Pode reduzir latência em GPUs recentes; exige administrador e reiniciar o PC. "
                  "Se sentir engasgos, reverta pelo backup.", "otimizacoes")
    w_max += 2
    cpu_tweaks_ok = (reg_state.get("win32_priority") == WIN32_PRIORITY_GAMING
                     and reg_state.get("power_throttling_off"))
    if cpu_tweaks_ok:
        w_pts += 2
    items.append({"key": "windows", "label": "Windows para jogos", "pts": w_pts, "max": w_max,
                  "note": "Energia, Modo Jogo, GameDVR, GPU, HAGS e CPU"})

    # ---------------------------------------------------------- inicialização
    startup_items = info.get("startup") or []
    bloat_count = 0
    if startup_items:
        bloat = [it for it in startup_items if it.get("enabled") and it.get("bloat")]
        bloat_count = len(bloat)
        n = bloat_count
        s_pts = 10 if n == 0 else 8 if n == 1 else 6 if n == 2 else 4 if n <= 4 else 1
        items.append({"key": "startup", "label": "Inicialização", "pts": s_pts, "max": 10,
                      "note": f"{n} app(s) desnecessário(s) ativo(s)"})
        if n:
            names = ", ".join(it["name"] for it in bloat[:6]) + ("…" if n > 6 else "")
            add_alert("medium" if n >= 2 else "low",
                      f"{n} programa(s) de inicialização desnecessários ativos",
                      f"Consomem RAM/CPU em segundo plano: {names}. Desmarque em Inicialização — nada é desinstalado "
                      "e dá para reativar quando quiser.", "inicializacao")

    # ------------------------------------------------------------------ FiveM
    if fivem.get("settings_exists") and fivem.get("eval"):
        ev = fivem["eval"]
        f_pts = int(round(20 * ev["passed"] / max(1, ev["total"])))
        items.append({"key": "fivem", "label": "FiveM / GTA RP", "pts": f_pts, "max": 20,
                      "note": f"{ev['passed']}/{ev['total']} ajustes ideais"})
        if not ev["optimized"]:
            failing = [c for c in ev["checks"] if not c["ok"]]
            detail = "Pendências: " + ", ".join(f"{c['label']} ({c['current']})" for c in failing) + \
                     ". Aplique o preset em Otimizações."
            add_alert("high" if len(failing) >= 3 else "medium",
                      f"Preset gráfico do FiveM não otimizado ({ev['passed']}/{ev['total']})", detail, "otimizacoes")
        if fivem.get("running"):
            add_alert("low", "FiveM está aberto agora",
                      "Feche o jogo antes de aplicar o preset gráfico — o FiveM regrava o arquivo ao sair.", None)
        add_alert("low", "GTA V Legacy: cuidado ao passar de ~140 FPS",
                  "Acima de ~140 FPS o motor de áudio do jogo pode causar engasgos. Se o FPS passar disso, limite a "
                  "138 FPS no Painel NVIDIA (Taxa de quadros máxima).", "guia")
        if fivem.get("asi_mods"):
            add_alert("low", f"{len(fivem['asi_mods'])} mod(s) ASI instalados no FiveM",
                      "Mods .asi podem causar travamentos e queda de FPS: " + ", ".join(fivem["asi_mods"][:5]) + ".",
                      None)
    elif fivem.get("installed"):
        add_alert("low", "FiveM instalado, mas sem gta5_settings.xml",
                  "Abra o FiveM uma vez (até a tela de servidores) para ele gerar o arquivo de configurações; "
                  "depois o preset fica disponível.", None)

    # ------------------------------------------------------------------ limpeza
    cleanup_cats = info.get("cleanup") or []
    cleanup_size = sum(int(c.get("size") or 0) for c in cleanup_cats)
    cleanup_count = sum(int(c.get("count") or 0) for c in cleanup_cats)
    if cleanup_size >= 500 * 1024 ** 2:
        if cleanup_size >= 1024 ** 3:
            size_txt = f"{cleanup_size / 1024 ** 3:.1f} GB"
        else:
            size_txt = f"{cleanup_size / 1024 ** 2:.0f} MB"
        add_alert("low", f"{size_txt} de arquivos desnecessários podem ser liberados",
                  f"{cleanup_count} arquivo(s) antigos em temporários, relatórios de erro e caches. "
                  "Use a aba Limpeza para remover — nada é desinstalado.", "limpeza")

    # --------------------------------------------------------- espaço em disco
    for vol in info.get("volumes") or []:
        try:
            letter = str(vol.get("letter") or "?").upper()[:1]
            used = int(vol.get("usedBytes") or 0)
            free = int(vol.get("freeBytes") or 0)
        except (TypeError, ValueError):
            continue
        total = used + free
        if total < 30 * 1024 ** 3:
            continue
        pct = free / total * 100 if total else 0
        if pct < 10:
            level = "high" if pct < 5 else "medium"
            add_alert(level, f"Disco {letter}: quase cheio — {free / 1024 ** 3:.1f} GB livres ({pct:.0f}%)",
                      "Disco cheio deixa o Windows e os jogos mais lentos, atrapalha atualizações e o cache de "
                      f"shaders. Libere espaço em {letter}: (Limpeza, desinstalar jogos que não usa ou mover para "
                      "outro disco).", "limpeza")

    # ------------------------------------------------------------------ sistema
    osinfo = info.get("os") or {}
    caption = (osinfo.get("caption") or "").lower()
    try:
        build_no = int(str(osinfo.get("build") or "0"))
    except ValueError:
        build_no = 0
    if "windows 10" in caption and 0 < build_no < 22000:
        add_alert("low", "Windows 10 sem suporte oficial desde outubro de 2025",
                  f"Seu sistema é o {osinfo.get('caption')} (build {build_no}), que não recebe mais atualizações "
                  "de segurança. Considere o Windows 11 (se o hardware for compatível) ou o programa ESU. O "
                  "Mourão Tech continua funcionando normalmente aqui.", None)

    # ------------------------------------------------------------------ overlays
    running = set(p.lower() for p in (info.get("processes") or []))
    overlays = sorted({label for exe, label in OVERLAY_PROCESSES.items() if exe in running})
    if overlays:
        add_alert("low", "Overlays em execução: " + ", ".join(overlays),
                  "Overlays (Medal, Overwolf, RTSS, Game Bar, NVIDIA) podem custar alguns FPS e causar conflitos. "
                  "Feche ou desative o overlay se não estiver usando.", None)

    # --------------------------------------------------------------------- rede
    net = info.get("net") or {}
    net_ok = False
    if net:
        loss = net.get("loss_pct")
        received = int(net.get("received") or 0)
        if loss is not None and received > 0:
            avg = net.get("avg_ms")
            jit = net.get("jitter_ms")
            if loss == 0 and jit is not None and jit <= 20:
                net_ok = True
                add_alert("good", f"Rede estável no teste rápido (ping médio {avg:g} ms · jitter {jit:g} ms)",
                          f"Teste ICMP para {net.get('host')} sem perda de pacotes. Para jogos online, prefira "
                          "cabo de rede.")
            elif loss >= 40:
                add_alert("low", f"Teste de ping com {loss:g}% de perda para {net.get('host')}",
                          "Pode ser bloqueio de ICMP na rede ou problema real de Wi-Fi/rota. Perda de pacotes não "
                          "reduz FPS, mas causa atraso e 'rubberbanding' em jogos online. Prefira cabo de rede.", None)
        elif loss == 100:
            add_alert("low", "Teste de ping sem resposta (ICMP bloqueado)",
                      "A rede/roteador pode estar bloqueando ping — não é necessariamente um problema. Se tiver "
                      "lag nos jogos, teste com cabo de rede.", None)

    # ---------------------------------------------------------------- pontuação
    total_pts = sum(i["pts"] for i in items)
    total_max = sum(i["max"] for i in items)
    score = int(round(100 * total_pts / total_max)) if total_max else 0
    if score >= 85:
        label = "Excelente"
    elif score >= 70:
        label = "Bom"
    elif score >= 50:
        label = "Regular"
    else:
        label = "Precisa de atenção"

    alerts.sort(key=lambda a: LEVEL_ORDER.get(a["level"], 9))
    return {
        "score": score,
        "score_label": label,
        "score_items": items,
        "alerts": alerts,
        "ram": ram,
        "disk_media": disk_media,
        "power_high": power_high,
        "bloat_count": bloat_count,
        "gpus": real_gpus(info),
        "games": games_info,
        "games_hdd": len(hdd_games),
        "games_ssd": sum(1 for g in games_info if g.get("media") == "SSD"),
        "cleanup_size": cleanup_size,
        "cleanup_count": cleanup_count,
        "cpu_tweaks_ok": cpu_tweaks_ok,
        "overlays": overlays,
        "net_ok": net_ok,
    }
