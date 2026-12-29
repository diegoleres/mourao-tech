"""Relatórios (texto e HTML) e histórico de pontuação do Mourão Tech."""
from __future__ import annotations

import html
import json
import os
from datetime import datetime
from pathlib import Path

from . import APP_NAME, AUTHOR, CREDIT, __version__, analysis


def _size(num) -> str:
    try:
        n = float(num or 0)
    except (TypeError, ValueError):
        return "—"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB", "MB") else f"{n:.1f} {unit}"
        n /= 1024
    return "—"


# ----------------------------------------------------------------- histórico
def history_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "MouraoTech" / "history.json"


def load_history(path: str | Path | None = None) -> list[dict]:
    p = Path(path) if path else history_path()
    try:
        if not p.exists():
            return []
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [d for d in data if isinstance(d, dict) and "score" in d]
    except Exception:
        pass
    return []


def record_score(info: dict, result: dict, path: str | Path | None = None,
                 now: str | None = None) -> dict | None:
    """Registra a pontuação atual e retorna o registro anterior (se existir)."""
    p = Path(path) if path else history_path()
    history = load_history(p)
    previous = history[-1] if history else None
    entry = {
        "ts": now or datetime.now().isoformat(timespec="seconds"),
        "score": int(result.get("score", 0)),
        "label": result.get("score_label", ""),
    }
    history.append(entry)
    history = history[-100:]
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass
    return previous


# --------------------------------------------------------------------- texto
def build_text_report(info: dict) -> str:
    a = analysis.analyze(info)
    lines: list[str] = []
    lines.append("=" * 64)
    lines.append(f"  MOURÃO TECH — DIAGNÓSTICO   |   Pontuação: {a['score']}/100 ({a['score_label']})")
    lines.append(f"  Otimizador de PC e Jogos  ·  {CREDIT}  ·  v{__version__}")
    lines.append("=" * 64)

    cpu = info.get("cpu") or {}
    sysinfo = info.get("system") or {}
    osinfo = info.get("os") or {}
    board = info.get("board") or {}
    lines.append("")
    lines.append("HARDWARE")
    lines.append(f"  CPU..........: {cpu.get('name', '?')} ({cpu.get('cores', '?')}C/{cpu.get('threads', '?')}T)")
    for g in a["gpus"]:
        vram = g.get("vramBytes") or 0
        vram_txt = f"{vram / 1024 ** 3:.0f} GB" if vram else "VRAM ?"
        lines.append(f"  GPU..........: {g.get('name', '?')} ({vram_txt}) driver {g.get('driver', '?')}")
    if not a["gpus"]:
        lines.append("  GPU..........: não detectada")
    live = info.get("gpu_live") or {}
    if live:
        parts = []
        if live.get("temp") is not None:
            parts.append(f"{live['temp']:.0f} °C")
        if live.get("util") is not None:
            parts.append(f"{live['util']:.0f}% de uso")
        if live.get("clock") is not None:
            parts.append(f"{live['clock']:.0f} MHz")
        if live.get("power") is not None:
            parts.append(f"{live['power']:.0f} W")
        if parts:
            lines.append("  GPU (agora)..: " + " · ".join(parts))
    total = (sysinfo.get("totalRamBytes") or 0) / 1024 ** 3
    lines.append(f"  RAM..........: {total:.1f} GB")
    for s in info.get("ram") or []:
        lines.append(f"      {s.get('locator', '?'):<12} {int(s.get('capacityBytes') or 0) / 1024 ** 3:.0f} GB  "
                     f"{s.get('configuredMHz', '?')} MHz (nominal {s.get('ratedMHz', '?')})  "
                     f"{s.get('manufacturer', '')} {s.get('partNumber', '')}".rstrip())
    ram = a["ram"]
    mode_txt = {"dual": "DUAL CHANNEL", "single": "CANAL ÚNICO", "one_stick": "1 PENTE",
                "unknown": "não identificado"}.get(ram["mode"], "?")
    lines.append(f"  Modo de RAM..: {mode_txt}")
    lines.append(f"  Placa-mãe....: {board.get('manufacturer', '?')} {board.get('product', '?')} "
                 f"(BIOS {board.get('biosVersion', '?')})")
    lines.append(f"  Sistema......: {osinfo.get('caption', '?')} build {osinfo.get('build', '?')}")
    disp = info.get("display") or {}
    lines.append(f"  Monitor......: {disp.get('width', '?')}x{disp.get('height', '?')} @ {disp.get('hz', '?')} Hz "
                 f"(máx. {disp.get('max_hz', '?')} Hz; taxas: {', '.join(str(h) for h in disp.get('modes_hz', []))})")
    power = info.get("power") or {}
    lines.append(f"  Energia......: {power.get('name') or '?'}")
    for vol in info.get("volumes") or []:
        try:
            used = int(vol.get("usedBytes") or 0)
            free = int(vol.get("freeBytes") or 0)
            tot = used + free
            if tot >= 30 * 1024 ** 3:
                lines.append(f"  Disco {vol.get('letter', '?')}:.....: {free / 1024 ** 3:.1f} GB livres de "
                             f"{tot / 1024 ** 3:.0f} GB ({free / tot * 100:.0f}%)")
        except Exception:
            continue
    net = info.get("net") or {}
    if net.get("received"):
        lines.append(f"  Rede.........: ping médio {net.get('avg_ms')} ms · jitter {net.get('jitter_ms')} ms · "
                     f"perda {net.get('loss_pct')}% (teste ICMP para {net.get('host')})")
    elif net:
        lines.append(f"  Rede.........: sem resposta de ping para {net.get('host')} (ICMP pode estar bloqueado)")

    lines.append("")
    lines.append("PONTUAÇÃO POR CATEGORIA")
    for it in a["score_items"]:
        lines.append(f"  {it['label']:<22} {it['pts']:>3}/{it['max']:<3}  {it.get('note', '')}")

    lines.append("")
    lines.append("ALERTAS E RECOMENDAÇÕES")
    for al in a["alerts"]:
        lines.append(f"  [{analysis.LEVEL_LABELS.get(al['level'], al['level'])}] {al['title']}")
        lines.append(f"        {al['detail']}")

    fv = info.get("fivem") or {}
    lines.append("")
    lines.append("FIVEM")
    if fv.get("installed"):
        lines.append(f"  Instalação...: {fv.get('install_dir')}")
        lines.append(f"  Config.......: {fv.get('settings_path') or 'gta5_settings.xml ainda não gerado'}")
        lines.append(f"  GTA V base...: {fv.get('gta_v_path') or 'não encontrado'}")
        ev = fv.get("eval")
        if ev:
            lines.append(f"  Preset.......: {ev['passed']}/{ev['total']} ajustes ideais")
    else:
        lines.append("  FiveM não detectado neste PC.")

    lines.append("")
    games = a.get("games") or []
    lines.append(f"JOGOS INSTALADOS ({len(games)})")
    if games:
        for g in games:
            media = g.get("media") or "?"
            disk_txt = {"SSD": "SSD", "HDD": "HD"}.get(media, media)
            size = g.get("size_bytes")
            size_txt = f" — {size / 1024 ** 3:.1f} GB" if size else ""
            lines.append(f"  - {g.get('name', '?')} [{g.get('launcher', '?')}] — {g.get('drive', '?')}: "
                         f"{disk_txt}{size_txt}")
            lines.append(f"        {g.get('path', '')}")
    else:
        lines.append("  Nenhum jogo de launchers conhecidos detectado.")

    lines.append("")
    cats = info.get("cleanup") or []
    total_clean = sum(int(c.get("size") or 0) for c in cats)
    lines.append(f"LIMPEZA — itens desnecessários ({total_clean / 1024 ** 2:.0f} MB)")
    if cats:
        for c in cats:
            lines.append(f"  - {c['title']}: {int(c.get('size') or 0) / 1024 ** 2:.1f} MB · "
                         f"{int(c.get('count') or 0)} arquivo(s)")
    else:
        lines.append("  Nada a analisar.")

    lines.append("")
    lines.append("INICIALIZAÇÃO (itens ativos)")
    for it in info.get("startup") or []:
        if it.get("enabled"):
            flag = "  [sugerido desativar]" if it.get("bloat") else ""
            lines.append(f"  - {it['name']} ({it['scope']}){flag}")

    lines.append("")
    lines.append("=" * 64)
    return "\n".join(lines)


# ---------------------------------------------------------------------- HTML
_CSS = """
body{margin:0;background:#0b0f14;color:#e8eef5;font-family:'Segoe UI',Arial,sans-serif;font-size:14px}
.wrap{max-width:1000px;margin:0 auto;padding:28px 20px 40px}
h1{font-size:26px;margin:0 0 2px}
h2{font-size:17px;margin:30px 0 10px;color:#ff8a1f}
.sub{color:#8ea0b5;font-size:13px;margin-bottom:18px}
.card{background:#111823;border:1px solid #243244;border-radius:8px;padding:16px 18px;margin-bottom:12px}
.score{display:flex;align-items:center;gap:22px;flex-wrap:wrap}
.score .num{font-size:52px;font-weight:700;line-height:1}
.score .num small{font-size:16px;color:#8ea0b5;font-weight:400}
.bar{height:10px;background:#1d2a3a;border-radius:5px;overflow:hidden;flex:1;min-width:200px}
.bar span{display:block;height:100%;background:#ff8a1f}
table{width:100%;border-collapse:collapse;font-size:13px}
th{text-align:left;color:#8ea0b5;font-weight:600;padding:7px 8px;border-bottom:1px solid #243244;background:#16202d}
td{padding:7px 8px;border-bottom:1px solid #1b2736;vertical-align:top;word-break:break-word}
.muted{color:#8ea0b5}
.ok{color:#34d399}.warn{color:#fbbf24}.bad{color:#f87171}.info{color:#60a5fa}.high{color:#fb923c}
.badge{display:inline-block;padding:1px 8px;border-radius:10px;background:#1d2a3a;font-size:11px;font-weight:700}
.alert{border-left:4px solid #60a5fa;background:#111823;border-radius:6px;padding:10px 12px;margin-bottom:8px}
.alert b{display:block;margin-bottom:3px}
.alert.critical{border-color:#f87171}.alert.high{border-color:#fb923c}.alert.medium{border-color:#fbbf24}
.alert.low{border-color:#60a5fa}.alert.good{border-color:#34d399}
.tag{font-size:11px;font-weight:700;padding:1px 7px;border-radius:8px;background:#1d2a3a;margin-right:6px}
.foot{margin-top:28px;color:#8ea0b5;font-size:12px;border-top:1px solid #243244;padding-top:10px}
ul{margin:6px 0 0 18px;padding:0}
"""


def _esc(text) -> str:
    return html.escape(str(text if text is not None else ""))


def build_html_report(info: dict, now: str | None = None) -> str:
    a = analysis.analyze(info)
    e = _esc
    ts = now or datetime.now().strftime("%d/%m/%Y %H:%M")
    cpu = info.get("cpu") or {}
    sysinfo = info.get("system") or {}
    osinfo = info.get("os") or {}
    board = info.get("board") or {}
    disp = info.get("display") or {}
    power = info.get("power") or {}
    score = a["score"]
    scolor = "#34d399" if score >= 85 else "#fbbf24" if score >= 70 else "#fb923c" if score >= 50 else "#f87171"

    parts: list[str] = []
    parts.append(f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'>"
                 f"<title>{e(APP_NAME)} — Relatório {e(ts)}</title><style>{_CSS}</style></head><body><div class='wrap'>")
    parts.append(f"<h1>{e(APP_NAME)} <span style='color:#ff8a1f'>— Relatório do PC</span></h1>"
                 f"<div class='sub'>Gerado em {e(ts)} · versão {e(__version__)} · {e(CREDIT)}</div>")

    # pontuação
    parts.append("<div class='card score'>"
                 f"<div class='num' style='color:{scolor}'>{score}<small>/100</small></div>"
                 f"<div><div style='font-weight:700;color:{scolor}'>{e(a['score_label'])}</div>"
                 f"<div class='bar' style='width:260px;margin-top:8px'><span style='width:{score}%'></span></div></div>"
                 "</div>")

    parts.append("<h2>Pontuação por categoria</h2><div class='card'><table><tr><th>Categoria</th><th>Pontos</th>"
                 "<th>Detalhes</th></tr>")
    for it in a["score_items"]:
        parts.append(f"<tr><td><b>{e(it['label'])}</b></td><td>{it['pts']}/{it['max']}</td>"
                     f"<td class='muted'>{e(it.get('note', ''))}</td></tr>")
    parts.append("</table></div>")

    # alertas
    parts.append("<h2>Alertas e recomendações</h2>")
    if not a["alerts"]:
        parts.append("<div class='card ok'>Nenhum alerta — o PC está bem ajustado.</div>")
    for al in a["alerts"]:
        lvl = al["level"]
        parts.append(f"<div class='alert {lvl}'><b><span class='tag'>{e(analysis.LEVEL_LABELS.get(lvl, lvl))}</span>"
                     f"{e(al['title'])}</b><span class='muted'>{e(al['detail'])}</span></div>")

    # hardware
    parts.append("<h2>Hardware e sistema</h2><div class='card'><table>")
    parts.append(f"<tr><th>CPU</th><td>{e(cpu.get('name', '?'))} ({e(cpu.get('cores', '?'))} núcleos / "
                 f"{e(cpu.get('threads', '?'))} threads)</td></tr>")
    for g in a["gpus"]:
        vram = g.get("vramBytes") or 0
        vram_txt = f"{vram / 1024 ** 3:.0f} GB" if vram else "VRAM ?"
        parts.append(f"<tr><th>GPU</th><td>{e(g.get('name', '?'))} ({vram_txt}) · driver {e(g.get('driver', '?'))}</td></tr>")
    live = info.get("gpu_live") or {}
    if live:
        lp = []
        if live.get("temp") is not None:
            lp.append(f"{live['temp']:.0f} °C")
        if live.get("util") is not None:
            lp.append(f"{live['util']:.0f}% de uso")
        if live.get("clock") is not None:
            lp.append(f"{live['clock']:.0f} MHz")
        if live.get("power") is not None:
            lp.append(f"{live['power']:.0f} W")
        if lp:
            parts.append(f"<tr><th>GPU agora</th><td>{e(' · '.join(lp))}</td></tr>")
    total = (sysinfo.get("totalRamBytes") or 0) / 1024 ** 3
    mode_txt = {"dual": "Dual channel", "single": "Canal único (atenção)", "one_stick": "1 pente",
                "unknown": "Canal não identificado"}.get(a["ram"]["mode"], "?")
    parts.append(f"<tr><th>RAM</th><td>{total:.1f} GB · {e(a['ram']['configured'] or '?')} MHz · {e(mode_txt)}<br>"
                 + "<br>".join(e(f"{s.get('locator', '?')}: {int(s.get('capacityBytes') or 0) / 1024 ** 3:.0f} GB "
                                 f"{s.get('configuredMHz', '?')} MHz {s.get('manufacturer', '')} {s.get('partNumber', '')}".strip())
                               for s in (info.get("ram") or []))
                 + "</td></tr>")
    parts.append(f"<tr><th>Placa-mãe</th><td>{e(board.get('manufacturer', '?'))} {e(board.get('product', '?'))} · "
                 f"BIOS {e(board.get('biosVersion', '?'))}</td></tr>")
    parts.append(f"<tr><th>Sistema</th><td>{e(osinfo.get('caption', '?'))} build {e(osinfo.get('build', '?'))}</td></tr>")
    parts.append(f"<tr><th>Monitor</th><td>{e(disp.get('width', '?'))}x{e(disp.get('height', '?'))} @ "
                 f"{e(disp.get('hz', '?'))} Hz (máx. {e(disp.get('max_hz', '?'))} Hz)</td></tr>")
    parts.append(f"<tr><th>Energia</th><td>{e(power.get('name') or '?')}</td></tr>")
    for vol in info.get("volumes") or []:
        try:
            used = int(vol.get("usedBytes") or 0)
            free = int(vol.get("freeBytes") or 0)
            tot = used + free
            if tot >= 30 * 1024 ** 3:
                parts.append(f"<tr><th>Disco {e(vol.get('letter', '?'))}:</th><td>{free / 1024 ** 3:.1f} GB livres de "
                             f"{tot / 1024 ** 3:.0f} GB ({free / tot * 100:.0f}%)</td></tr>")
        except Exception:
            continue
    net = info.get("net") or {}
    if net.get("received"):
        parts.append(f"<tr><th>Rede (teste)</th><td>ping médio {e(net.get('avg_ms'))} ms · jitter {e(net.get('jitter_ms'))} ms · "
                     f"perda {e(net.get('loss_pct'))}%</td></tr>")
    parts.append("</table></div>")

    # jogos
    games = a.get("games") or []
    parts.append(f"<h2>Jogos instalados ({len(games)})</h2><div class='card'>")
    if games:
        parts.append("<table><tr><th>Jogo</th><th>Launcher</th><th>Disco</th><th>Tamanho</th><th>Pasta</th></tr>")
        for g in games:
            media = {"SSD": "SSD", "HDD": "HD"}.get(g.get("media"), "?")
            mark = "bad" if g.get("media") == "HDD" and g.get("launcher") not in ("FiveM", "Rockstar/FiveM") else "ok"
            parts.append(f"<tr><td><b>{e(g.get('name'))}</b></td><td>{e(g.get('launcher'))}</td>"
                         f"<td class='{mark}'>{e(g.get('drive'))}: {e(media)}</td>"
                         f"<td>{e(_size(g.get('size_bytes')))}</td><td class='muted'>{e(g.get('path'))}</td></tr>")
        parts.append("</table>")
    else:
        parts.append("<span class='muted'>Nenhum jogo detectado.</span>")
    parts.append("</div>")

    # limpeza
    cats = info.get("cleanup") or []
    parts.append("<h2>Limpeza — itens desnecessários</h2><div class='card'><table>"
                 "<tr><th>Categoria</th><th>Tamanho</th><th>Arquivos</th></tr>")
    for c in cats:
        parts.append(f"<tr><td>{e(c['title'])}</td><td>{e(_size(c.get('size')))}</td>"
                     f"<td>{e(int(c.get('count') or 0))}</td></tr>")
    total_clean = sum(int(c.get("size") or 0) for c in cats)
    parts.append(f"<tr><td><b>Total</b></td><td><b>{e(_size(total_clean))}</b></td>"
                 f"<td><b>{e(sum(int(c.get('count') or 0) for c in cats))}</b></td></tr></table></div>")

    # inicialização
    startup = info.get("startup") or []
    parts.append("<h2>Inicialização (ativos)</h2><div class='card'><table><tr><th>Programa</th><th>Escopo</th>"
                 "<th>Observação</th></tr>")
    any_active = False
    for it in startup:
        if not it.get("enabled"):
            continue
        any_active = True
        note = "<span class='warn'>sugerido desativar</span>" if it.get("bloat") else ""
        parts.append(f"<tr><td>{e(it['name'])}</td><td>{e('Sistema' if it.get('scope') == 'machine' else 'Usuário')}</td>"
                     f"<td>{note}</td></tr>")
    if not any_active:
        parts.append("<tr><td colspan='3' class='muted'>Nenhum item ativo.</td></tr>")
    parts.append("</table></div>")

    # fivem (bônus)
    fv = info.get("fivem") or {}
    if fv.get("installed"):
        ev = fv.get("eval") or {}
        parts.append("<h2>FiveM / GTA RP (bônus)</h2><div class='card'><table>")
        parts.append(f"<tr><th>Instalação</th><td>{e(fv.get('install_dir'))}</td></tr>")
        parts.append(f"<tr><th>GTA V base</th><td>{e(fv.get('gta_v_path') or 'não encontrado')}</td></tr>")
        if ev:
            parts.append(f"<tr><th>Preset gráfico</th><td>{e(ev.get('passed'))}/{e(ev.get('total'))} ajustes ideais</td></tr>")
        parts.append("</table></div>")

    parts.append(f"<div class='foot'>{e(APP_NAME)} v{e(__version__)} — {e(CREDIT)}. Relatório gerado automaticamente. "
                 "Nenhuma alteração foi feita no PC ao gerar este relatório.</div>")
    parts.append("</div></body></html>")
    return "".join(parts)
