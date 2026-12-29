"""Conteúdo do guia (BIOS / Painel NVIDIA / Monitor / FiveM) gerado a partir do diagnóstico."""
from __future__ import annotations

import os
import shutil

from .analysis import analyze_ram, real_gpus


def open_gpu_panel(info: dict) -> tuple[bool, str]:
    """Tenta abrir o painel de controle da GPU detectada (NVIDIA/AMD)."""
    names = " ".join((g.get("name") or "").lower() for g in real_gpus(info))
    candidates: list[str] = []
    if "nvidia" in names or "geforce" in names:
        nvc = shutil.which("nvcplui.exe")
        if nvc:
            candidates.append(nvc)
        candidates += [
            r"C:\Windows\System32\nvcplui.exe",
            r"C:\Program Files\NVIDIA Corporation\NVIDIA App\CEF\NVIDIA App.exe",
            r"C:\Program Files\NVIDIA Corporation\NVIDIA GeForce Experience\NVIDIA GeForce Experience.exe",
        ]
    if "amd" in names or "radeon" in names:
        for c in (shutil.which("RadeonSoftware.exe"),
                  r"C:\Program Files\AMD\CNext\CNext\RadeonSoftware.exe"):
            if c:
                candidates.append(c)
    for cand in candidates:
        try:
            if cand and os.path.exists(cand):
                os.startfile(cand)  # type: ignore[attr-defined]
                return True, "Painel da placa de vídeo aberto."
        except Exception:
            continue
    try:
        os.startfile("ms-settings:display-advanced")  # type: ignore[attr-defined]
        return False, "Painel da GPU não encontrado — abri as configurações avançadas de vídeo do Windows."
    except Exception:
        return False, "Não foi possível abrir o painel da GPU neste PC."


def _board_short(info: dict) -> str:
    b = info.get("board") or {}
    man = (b.get("manufacturer") or "").strip()
    prod = (b.get("product") or "").strip()
    man = (man.replace("ASUSTeK COMPUTER INC.", "ASUS")
              .replace("Micro-Star International Co., Ltd.", "MSI")
              .replace("Gigabyte Technology Co., Ltd.", "Gigabyte")
              .replace("ASRock", "ASRock"))
    text = " ".join(x for x in (man, prod) if x)
    return text or "sua placa-mãe"


def _vendor_keys(board: str) -> tuple[str, str]:
    low = board.lower()
    if "asus" in low:
        return "Del", "Ai Tweaker → Ai Overclock Tuner → D.O.C.P. (Profile 1)"
    if "msi" in low:
        return "Del", "A-XMP (Profile 1)"
    if "gigabyte" in low:
        return "Del", "XMP (Profile 1)"
    if "asrock" in low:
        return "F2", "XMP (Profile 1)"
    return "Del/F2", "XMP/DOCP (Profile 1)"


def build_guide(info: dict, analysis: dict) -> list[dict]:
    sections: list[dict] = []
    ram = analyze_ram(info.get("ram") or [])
    display = info.get("display") or {}
    fivem = info.get("fivem") or {}
    board = _board_short(info)
    b = info.get("board") or {}
    key, profile_path = _vendor_keys(board)

    # ------------------------------------------------------------------ BIOS/RAM
    lines: list[str] = []
    lines.append(f"Placa-mãe detectada: {board} · BIOS {b.get('biosVersion') or '?'} ({b.get('biosDate') or '?'}).")
    if ram["count"]:
        mode_txt = {"dual": "dual channel", "single": "CANAL ÚNICO", "one_stick": "apenas 1 pente",
                    "unknown": "não identificado"}.get(ram["mode"], ram["mode"])
        lines.append(
            f"Situação atual: {ram['count']} pente(s) em {', '.join(ram['locators'])} · {ram['configured'] or '?'} MHz "
            f"(nominal {ram['rated'] or '?'} MHz) · {mode_txt}.")
    lines.append("")
    if ram["mode"] == "single":
        lines.append("Seus pentes estão no mesmo canal de memória. Faça o seguinte:")
        lines.append("1. Desligue o PC, tire da tomada e segure o botão de ligar por 5 s para descarregar a energia.")
        lines.append("2. Reinstale os pentes nos slots A2 e B2 (2º e 4º contando a partir do processador). "
                     "Em placas ASUS: DIMM_A2 + DIMM_B2.")
        lines.append(f"3. Ligue e pressione {key} durante o boot para entrar na BIOS.")
        lines.append(f"4. Ative o perfil de memória: {profile_path}.")
        lines.append("5. Salve e saia (F10). Se o PC não ligar ou ficar instável, volte na BIOS e teste 3000 ou "
                     "2933 MHz — o dual channel continua valendo.")
        lines.append("6. Confira no Gerenciador de Tarefas → Desempenho → Memória: '2 de 4 slots usados', "
                     "velocidade próxima de 3200 MHz e 'Em cache' maior que zero.")
        lines.append("")
        lines.append("Impacto esperado: +20% a +40% de FPS em jogos limitados por CPU (FiveM, CS, Valorant, simuladores) "
                     "e 1% low muito melhor. É a otimização de maior retorno que existe — nenhuma configuração de "
                     "software substitui o dual channel.")
    elif ram["mode"] == "one_stick":
        lines.append("Só há um pente instalado. Compre um segundo pente de mesma capacidade (idealmente mesmo modelo) "
                     "e instale nos slots A2 + B2 (2º e 4º). Em placas ASUS: DIMM_A2 + DIMM_B2.")
        lines.append(f"Depois ative o perfil de memória na BIOS ({key} no boot → {profile_path}) e salve com F10.")
    elif ram["configured"] and ram["rated"] and ram["configured"] <= ram["rated"] - 400:
        lines.append("O dual channel já está ativo. Falta ativar o perfil de memória para sair da velocidade padrão:")
        lines.append(f"1. Reinicie e pressione {key} durante o boot para entrar na BIOS.")
        lines.append(f"2. Ative: {profile_path}.")
        lines.append("3. Salve e saia (F10). Se ficar instável, reduza para 3000/2933 MHz.")
    else:
        lines.append("Sua memória já está em dual channel na velocidade nominal — não há nada para ajustar aqui.")
    sections.append({"title": "1. Memória RAM e BIOS", "lines": lines})

    # --------------------------------------------------------------- NVIDIA/AMD
    gpus = real_gpus(info)
    gpu_txt = ", ".join(g.get("name", "?") for g in gpus) or "GPU"
    lines = [f"Placa de vídeo detectada: {gpu_txt}.", ""]
    if any("nvidia" in (g.get("name") or "").lower() or "geforce" in (g.get("name") or "").lower() for g in gpus):
        lines.append("NVIDIA — Painel de Controle NVIDIA → Gerenciar configurações 3D → Configurações globais:")
        lines.append("• Modo de gerenciamento de energia: Preferir desempenho máximo")
        lines.append("• Modo de baixa latência: Ativado (evite 'Ultra' no FiveM)")
        lines.append("• Filtragem de textura – Qualidade: Alto desempenho")
        lines.append("• Sincronização vertical: Desligado")
        lines.append("• Oclusão de ambiente: Desligado")
        lines.append("• Taxa de quadros máxima: 138 (se jogar FiveM/GTA V — evita o engasgo de áudio acima de ~140 FPS)")
        lines.append("• Preferir taxa de atualização mais alta: Disponível")
        lines.append("")
    lines.append("AMD — Software AMD Adrenalin → Jogos → Configurações gráficas globais:")
    lines.append("• Radeon Anti-Lag: Ativado · Radeon Chill: Desligado · Boost: Desligado")
    lines.append("• Sincronização vertical: Desligada · Filtro de textura: Padrão/Alto desempenho")
    lines.append("• Taxa de quadros máxima: 138 para FiveM/GTA V")
    sections.append({"title": "2. Painel NVIDIA / AMD", "lines": lines})

    # ------------------------------------------------------------------ Monitor
    lines = []
    if display.get("hz"):
        lines.append(f"Monitor atual: {display.get('width')}x{display.get('height')} a {display.get('hz')} Hz.")
        if display.get("modes_hz"):
            lines.append("Taxas suportadas nessa resolução: " + ", ".join(f"{h} Hz" for h in display["modes_hz"]) + ".")
        if display.get("hz", 0) < display.get("max_hz", 0):
            lines.append("")
            lines.append(f"Seu monitor está abaixo do máximo. Ative {display['max_hz']} Hz em:")
            lines.append("Configurações do Windows → Sistema → Vídeo → Configurações avançadas de vídeo → "
                         "Taxa de atualização.")
        lines.append("")
        lines.append(f"O que esperar: acima de {display.get('max_hz')} FPS você não vê mais quadros — ganha apenas "
                     "latência menor. Para enxergar 140+ FPS, o próximo upgrade é um monitor de 144 Hz ou mais.")
    else:
        lines.append("Não foi possível detectar o monitor.")
    sections.append({"title": "3. Monitor e taxa de atualização", "lines": lines})

    # ------------------------------------------------------------------- FiveM
    lines = []
    if fivem.get("installed"):
        lines.append(f"Instalação do FiveM: {fivem.get('install_dir')}")
        if fivem.get("settings_path"):
            lines.append(f"Arquivo de configurações: {fivem['settings_path']}")
        if fivem.get("gta_v_path"):
            lines.append(f"GTA V base (IVPath): {fivem['gta_v_path']}")
        lines.append("")
        lines.append("Preset 'Equilibrado (recomendado)' — o que ele muda no gta5_settings.xml:")
        lines.append("• Sombras: Normal + Sharp (sem PCSS, sem sombras de partículas, distância estendida 0)")
        lines.append("• Reflexos: Normal, Reflection MSAA desligado; SSAO (oclusão de ambiente) desligado")
        lines.append("• Tessellation, Particles, Water, Grass e Shader Quality: Normal")
        lines.append("• PostFX Normal, Fog Volumes e Shader SSA off, população 0.3 (densidade e variedade)")
        lines.append("• Tela cheia exclusiva, VSync desligado, taxa de atualização = máximo do monitor")
        lines.append("• Mantém: resolução, MSAA off, FXAA ligado, AF 16x, textura High, DX11, distancia 0.5")
        lines.append("")
        lines.append("Preset 'Máximo FPS': vai além — sombras desligadas, textura Normal, população 0.1, FXAA off, "
                     "distância 0.3. Use em PCs muito fracos.")
        lines.append("")
        lines.append("Sempre feche o FiveM antes de aplicar: ele regrava o arquivo ao sair.")
        lines.append("")
        lines.append("Sobre 140 FPS: o GTA V Legacy (base do FiveM) tem um problema conhecido de sincronia do áudio "
                     "acima de ~140 FPS que causa engasgos. Se o FPS passar disso, limite a 138 FPS no Painel NVIDIA.")
        sections.append({"title": "4. FiveM / GTA RP (bônus)", "lines": lines})
    else:
        sections.append({"title": "4. FiveM / GTA RP (bônus)", "lines": [
            "FiveM não foi detectado neste PC. Quando ele estiver instalado, o preset gráfico aparece em Otimizações.",
            "O GTA V Legacy (base do FiveM) pode engasgar acima de ~140 FPS por causa do áudio: limite a 138 FPS.",
        ]})

    # ---------------------------------------------------------------- gerais
    lines = [
        "• Rede: para RP, use cabo de rede em vez de Wi-Fi. Perda de pacotes (PL) alta não reduz FPS, mas causa "
        "carros 'voltando' e ações que não registram.",
        "• Memória: com 16 GB, feche navegadores (Chrome/Edge) antes de jogar FiveM — eles + jogo estouram a RAM e "
        "causam engasgos.",
        "• Temperatura: limpe o PC a cada 6 meses e troque a pasta térmica a cada 2–3 anos; acima de ~90 °C o "
        "processador reduz clock e o FPS despenca.",
        "• Drivers: mantenha o driver de vídeo atualizado (e evite instalar 'packs de otimização' milagrosos).",
        "• Cuidado com 'FPS boost' de internet (Lossless Scaling, mods de frame generation): geram quadros "
        "interpolados — o contador sobe, mas a latência aumenta e não é desempenho real.",
    ]
    sections.append({"title": "5. Dicas gerais", "lines": lines})
    return sections
