"""Interface gráfica do Mourão Tech (Tkinter, sem dependências externas)."""
from __future__ import annotations

import ctypes
import os
import queue
import sys
import threading
from datetime import datetime
from pathlib import Path
from tkinter import (Tk, Canvas, Frame, Label, Text, IntVar, StringVar, TclError, messagebox, ttk,
                     Checkbutton, filedialog)

from . import (APP_NAME, AUTHOR, CREDIT, __version__, analysis, backup, cleanup, diagnostics,
               fivem_preset, games, guides, optimizer, report)
from .applog import log_to_file
from .theme import C, LEVEL_COLORS, f, mono
from .widgets import FlatButton, ScrollFrame, card, check_row

_single_instance_handle = None

NAV_ITEMS = [
    ("dashboard", "Painel"),
    ("otimizacoes", "Otimizações"),
    ("inicializacao", "Inicialização"),
    ("limpeza", "Limpeza"),
    ("backups", "Backups"),
    ("guia", "Guia BIOS/GPU"),
]


def _fmt_size(size) -> str:
    if not size:
        return "—"
    try:
        value = float(size)
    except (TypeError, ValueError):
        return "—"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            if unit in ("B", "KB", "MB"):
                return f"{value:.0f} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024
    return "—"


class MouraoTechApp(Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} — Otimizador de PC e Jogos")
        self.geometry("1180x800")
        self.minsize(1060, 700)
        self.configure(bg=C.BG)

        self.is_admin = diagnostics.is_admin()
        self.info: dict | None = None
        self.analysis: dict | None = None
        self.busy = False
        self.page = "dashboard"
        self.nav_widgets: dict = {}
        self.pages: dict = {}
        self.q: queue.Queue = queue.Queue()
        self.backup_rows: dict = {}
        self.startup_vars: dict = {}
        self.backups_tv = None
        self.prev_score: dict | None = None
        self.guide_sections: list[dict] = []

        self.var_fivem = IntVar(value=0)
        self.var_profile = StringVar(value=fivem_preset.PROFILE_LABELS["equilibrado"])
        self.var_power = IntVar(value=0)
        self.var_gamemode = IntVar(value=0)
        self.var_dvr = IntVar(value=0)
        self.var_fso = IntVar(value=0)
        self.var_gpupref = IntVar(value=0)
        self.var_gpugames = IntVar(value=0)
        self.var_cputweaks = IntVar(value=0)
        self.var_hags = IntVar(value=0)
        self.var_recycle = IntVar(value=1)

        self._build_style()
        self._build_header()
        self._build_body()
        self._show_page("dashboard")
        self.bind_all("<MouseWheel>", self._on_mousewheel)
        self.bind("<F5>", lambda _e: self.refresh_diagnostics())
        for idx, (key, _label) in enumerate(NAV_ITEMS, start=1):
            self.bind(f"<Control-Key-{idx}>", lambda _e, k=key: self._show_page(k))
        self._log_direct(f"{APP_NAME} v{__version__} iniciado. Modo: {'administrador' if self.is_admin else 'usuário comum'}.")
        self._poll_queue()
        self.after(80, self.refresh_diagnostics)

    # ================================================================ estilo
    def _build_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except TclError:
            pass
        style.configure("TCombobox", fieldbackground=C.SURFACE_3, background=C.SURFACE_3, foreground=C.TEXT,
                        arrowcolor=C.TEXT, bordercolor=C.BORDER, lightcolor=C.SURFACE_3,
                        darkcolor=C.SURFACE_3, padding=5)
        style.map("TCombobox",
                  fieldbackground=[("readonly", C.SURFACE_3)],
                  foreground=[("readonly", C.TEXT)],
                  selectbackground=[("readonly", C.SURFACE_3)],
                  selectforeground=[("readonly", C.TEXT)],
                  bordercolor=[("focus", C.ACCENT)])
        style.configure("Accent.Horizontal.TProgressbar", troughcolor=C.SURFACE_3, background=C.ACCENT,
                        bordercolor=C.SURFACE_3, lightcolor=C.ACCENT, darkcolor=C.ACCENT, thickness=10)
        style.configure("Treeview", background=C.SURFACE, fieldbackground=C.SURFACE, foreground=C.TEXT,
                        bordercolor=C.BORDER, rowheight=30, font=f(10), borderwidth=0)
        style.configure("Treeview.Heading", background=C.SURFACE_2, foreground=C.MUTED, relief="flat",
                        font=f(9, "bold"), padding=(8, 6))
        style.map("Treeview", background=[("selected", C.SURFACE_3)], foreground=[("selected", C.TEXT)])
        style.map("Treeview.Heading", background=[("active", C.SURFACE_3)])
        style.configure("Vertical.TScrollbar", background=C.SURFACE_3, troughcolor=C.BG, bordercolor=C.BG,
                        arrowcolor=C.MUTED, lightcolor=C.SURFACE_3, darkcolor=C.SURFACE_3, gripcount=0)

    # ================================================================ header
    def _build_header(self):
        header = Frame(self, bg=C.SURFACE, height=66)
        header.pack(side="top", fill="x")
        header.pack_propagate(False)
        Frame(header, bg=C.BORDER, height=1).pack(side="bottom", fill="x")

        left = Frame(header, bg=C.SURFACE)
        left.pack(side="left", padx=18)
        logo = Canvas(left, width=40, height=40, bg=C.SURFACE, highlightthickness=0)
        logo.pack(side="left", pady=12)
        logo.create_oval(2, 2, 38, 38, fill=C.ACCENT, outline="")
        logo.create_text(20, 20, text="MT", fill="#0b0f14", font=f(12, "bold"))
        tbox = Frame(left, bg=C.SURFACE)
        tbox.pack(side="left", padx=10)
        Label(tbox, text="MOURÃO TECH", bg=C.SURFACE, fg=C.TEXT, font=f(14, "bold")).pack(anchor="w")
        Label(tbox, text=f"Otimizador de PC e Jogos  ·  {CREDIT}  ·  v{__version__}",
              bg=C.SURFACE, fg=C.MUTED, font=f(9)).pack(anchor="w")

        right = Frame(header, bg=C.SURFACE)
        right.pack(side="right", padx=18)
        self.btn_reeval = FlatButton(right, "Reanalisar", self.refresh_diagnostics,
                                     kind="secondary", font=f(9, "bold"), padx=12, pady=6)
        self.btn_reeval.pack(side="right", padx=(8, 0))
        self.lbl_admin = Label(right, text="", bg=C.SURFACE_2, fg=C.MUTED, font=f(9, "bold"),
                               padx=10, pady=6)
        self.lbl_admin.pack(side="right", padx=(8, 0))
        self.btn_elevate = FlatButton(right, "Elevar (admin)", self._elevate,
                                      kind="ghost", font=f(9, "bold"), padx=10, pady=6)
        if not self.is_admin:
            self.btn_elevate.pack(side="right")
        self._update_admin_badge()

    def _update_admin_badge(self):
        if self.is_admin:
            self.lbl_admin.configure(text="●  ADMINISTRADOR", fg=C.GREEN)
        else:
            self.lbl_admin.configure(text="●  USUÁRIO COMUM", fg=C.YELLOW)

    def _elevate(self):
        if _relaunch_as_admin():
            self.destroy()
        else:
            messagebox.showerror(APP_NAME, "Não foi possível elevar os privilégios (UAC cancelado ou bloqueado).")

    # ================================================================== body
    def _build_body(self):
        body = Frame(self, bg=C.BG)
        body.pack(fill="both", expand=True)

        sidebar = Frame(body, bg=C.SURFACE, width=204)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        Frame(sidebar, bg=C.BORDER, width=1).pack(side="right", fill="y")
        self._build_nav(sidebar)

        right = Frame(body, bg=C.BG)
        right.pack(side="left", fill="both", expand=True)
        self.page_container = Frame(right, bg=C.BG)
        self.page_container.pack(side="top", fill="both", expand=True)
        self._build_log(right)

        self.pages["dashboard"] = ScrollFrame(self.page_container)
        self.pages["otimizacoes"] = ScrollFrame(self.page_container)
        self.pages["inicializacao"] = ScrollFrame(self.page_container)
        self.pages["limpeza"] = ScrollFrame(self.page_container)
        self.pages["backups"] = Frame(self.page_container, bg=C.BG)
        self.pages["guia"] = ScrollFrame(self.page_container)

    def _build_nav(self, sidebar):
        Label(sidebar, text="NAVEGAÇÃO", bg=C.SURFACE, fg=C.MUTED, font=f(8, "bold")).pack(
            anchor="w", padx=18, pady=(18, 8))
        for key, label in NAV_ITEMS:
            row = Frame(sidebar, bg=C.SURFACE, cursor="hand2")
            row.pack(fill="x")
            bar = Frame(row, bg=C.SURFACE, width=4)
            bar.pack(side="left", fill="y")
            lbl = Label(row, text=label, bg=C.SURFACE, fg=C.MUTED, font=f(10, "bold"),
                        anchor="w", padx=16, pady=11, cursor="hand2")
            lbl.pack(side="left", fill="x", expand=True)
            for w in (row, bar, lbl):
                w.bind("<Button-1>", lambda _e, k=key: self._show_page(k))
                w.bind("<Enter>", lambda _e, k=key: self._nav_hover(k, True))
                w.bind("<Leave>", lambda _e, k=key: self._nav_hover(k, False))
            self.nav_widgets[key] = (row, bar, lbl)

        foot = Frame(sidebar, bg=C.SURFACE)
        foot.pack(side="bottom", fill="x", padx=16, pady=14)
        Label(foot, text=CREDIT, bg=C.SURFACE, fg=C.ACCENT, font=f(9, "bold")).pack(anchor="w", pady=(0, 6))
        Label(foot, text="Backups em:\n%LOCALAPPDATA%\\MouraoTech\\backups",
              bg=C.SURFACE, fg=C.MUTED, font=f(8), justify="left", wraplength=175).pack(anchor="w")

    def _nav_hover(self, key, entering):
        if key == self.page:
            return
        row, _bar, lbl = self.nav_widgets[key]
        bg = C.SURFACE_2 if entering else C.SURFACE
        row.configure(bg=bg)
        lbl.configure(bg=bg, fg=C.TEXT if entering else C.MUTED)

    def _show_page(self, key: str):
        if key not in self.pages:
            return
        for k, (row, bar, lbl) in self.nav_widgets.items():
            active = (k == key)
            bg = C.SURFACE_2 if active else C.SURFACE
            row.configure(bg=bg)
            lbl.configure(bg=bg, fg=C.TEXT if active else C.MUTED)
            bar.configure(bg=C.ACCENT if active else bg)
        for page in self.pages.values():
            page.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        self.page = key
        if key == "guia" and self.info:
            self._render_guide()
        if key == "backups":
            self._fill_backups()

    def _build_log(self, parent):
        logwrap = Frame(parent, bg=C.SURFACE, height=112)
        logwrap.pack(side="bottom", fill="x")
        logwrap.pack_propagate(False)
        Frame(logwrap, bg=C.BORDER, height=1).pack(side="top", fill="x")
        head = Frame(logwrap, bg=C.SURFACE)
        head.pack(fill="x", padx=14, pady=(6, 0))
        Label(head, text="REGISTRO", bg=C.SURFACE, fg=C.MUTED, font=f(8, "bold")).pack(side="left")
        self.lbl_status = Label(head, text="Pronto.", bg=C.SURFACE, fg=C.MUTED, font=f(9))
        self.lbl_status.pack(side="right")
        body = Frame(logwrap, bg=C.SURFACE)
        body.pack(fill="both", expand=True, padx=10, pady=(2, 8))
        self.log_text = Text(body, bg=C.SURFACE, fg=C.TEXT, font=mono(9), bd=0, highlightthickness=0,
                             wrap="word", state="disabled", insertbackground=C.TEXT,
                             selectbackground=C.SURFACE_3)
        self.log_text.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(body, orient="vertical", command=self.log_text.yview,
                           style="Vertical.TScrollbar")
        sb.pack(side="right", fill="y")
        self.log_text.configure(yscrollcommand=sb.set)
        self.log_text.tag_configure("err", foreground=C.RED)
        self.log_text.tag_configure("time", foreground=C.MUTED)
        self.log_text.tag_configure("ok", foreground=C.GREEN)

    # ============================================================== log/fila
    def _log_direct(self, msg: str, tag: str | None = None):
        log_to_file(str(msg))
        if not self.winfo_exists():
            return
        self.log_text.configure(state="normal")
        self.log_text.insert("end", datetime.now().strftime("%H:%M:%S  "), "time")
        self.log_text.insert("end", str(msg) + "\n", tag or "")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _log(self, msg: str, tag: str | None = None):
        self._log_direct(msg, tag)

    def _post(self, fn, *args):
        self.q.put((fn, args))

    def _poll_queue(self):
        try:
            while True:
                try:
                    fn, args = self.q.get_nowait()
                except queue.Empty:
                    break
                try:
                    fn(*args)
                except Exception as exc:  # pragma: no cover
                    self._log_direct(f"ERRO interno: {exc}", "err")
        finally:
            if self.winfo_exists():
                self.after(60, self._poll_queue)

    # ============================================================ execução bg
    def _set_status(self, text: str):
        self.lbl_status.configure(text=text)

    def _set_busy(self, busy: bool):
        self.busy = busy
        self.btn_reeval.set_enabled(not busy)
        try:
            self.configure(cursor="watch" if busy else "")
        except TclError:
            pass

    def _run_bg(self, fn, on_done):
        if self.busy:
            return
        self._set_busy(True)

        def worker():
            try:
                res = fn()
                self._post(self._finish_bg, res, None, on_done)
            except Exception as exc:
                self._post(self._finish_bg, None, exc, on_done)

        threading.Thread(target=worker, daemon=True).start()

    def _finish_bg(self, res, err, on_done):
        self._set_busy(False)
        if err is not None:
            self._log(f"ERRO: {err}", "err")
            self._set_status("Erro.")
            messagebox.showerror(APP_NAME, f"Ocorreu um erro:\n\n{err}")
            return
        on_done(res)

    # ============================================================== mousewheel
    def _on_mousewheel(self, event):
        try:
            w = self.winfo_containing(event.x_root, event.y_root)
        except Exception:
            return
        while w is not None and not isinstance(w, ScrollFrame):
            w = getattr(w, "master", None)
        if w is not None:
            w.scroll(int(-event.delta / 120))

    # ============================================================ diagnóstico
    def refresh_diagnostics(self):
        if self.busy:
            return
        self._set_status("Analisando o PC...")
        self._log("Coletando informações do sistema...")
        self._run_bg(diagnostics.collect_all, self._on_diag)

    def _on_diag(self, info: dict):
        self.info = info
        self.analysis = analysis.analyze(info)
        try:
            self.prev_score = report.record_score(info, self.analysis)
        except Exception:
            self.prev_score = None
        self.is_admin = bool(info.get("is_admin"))
        self._update_admin_badge()
        if self.is_admin:
            self.btn_elevate.pack_forget()
        self._render_dashboard()
        self._render_optimizations()
        self._render_startup()
        self._render_cleanup()
        self._render_backups()
        self._render_guide()
        start_page = os.environ.get("MOURAO_TECH_PAGE", "").strip()
        if start_page in self.pages and not getattr(self, "_start_page_done", False):
            self._start_page_done = True
            self._show_page(start_page)
        a = self.analysis
        self._log(f"Diagnóstico concluído: pontuação {a['score']}/100 ({a['score_label']}) — "
                  f"{len(a['alerts'])} alerta(s).")
        if info.get("ps_error"):
            self._log(f"Aviso: coleta de hardware incompleta ({info['ps_error']})", "err")
        self._set_status("Pronto.")

    # ================================================================ painel
    def _render_dashboard(self):
        sf = self.pages["dashboard"]
        sf.clear()
        if not self.info:
            return
        info, a = self.info, self.analysis
        wrap = Frame(sf.inner, bg=C.BG)
        wrap.pack(fill="both", expand=True, padx=24, pady=(20, 18))
        head = Frame(wrap, bg=C.BG)
        head.pack(fill="x", pady=(0, 14))
        hl = Frame(head, bg=C.BG)
        hl.pack(side="left")
        Label(hl, text="Painel", bg=C.BG, fg=C.TEXT, font=f(18, "bold")).pack(anchor="w")
        Label(hl, text="Visão geral do PC e do que está segurando o desempenho.",
              bg=C.BG, fg=C.MUTED, font=f(10)).pack(anchor="w", pady=(2, 0))
        hr = Frame(head, bg=C.BG)
        hr.pack(side="right", anchor="n")
        FlatButton(hr, "Exportar HTML", lambda: self._export_report("html"), kind="secondary",
                   font=f(9, "bold"), padx=10, pady=6).pack(side="left", padx=(0, 6))
        FlatButton(hr, "Exportar TXT", lambda: self._export_report("txt"), kind="ghost",
                   font=f(9, "bold"), padx=10, pady=6).pack(side="left", padx=(0, 6))
        FlatButton(hr, "Copiar diagnóstico", self._copy_report, kind="ghost",
                   font=f(9, "bold"), padx=10, pady=6).pack(side="left")

        top = Frame(wrap, bg=C.BG)
        top.pack(fill="x")

        # --- cartão de pontuação
        sc = card(top)
        sc.pack(side="left", fill="y")
        sb = sc.body
        Label(sb, text="PONTUAÇÃO DO PC", bg=C.SURFACE, fg=C.MUTED, font=f(8, "bold")).pack(anchor="w")
        score = a["score"]
        color = C.GREEN if score >= 85 else C.YELLOW if score >= 70 else C.ORANGE if score >= 50 else C.RED
        row = Frame(sb, bg=C.SURFACE)
        row.pack(anchor="w", pady=(2, 0))
        Label(row, text=str(score), bg=C.SURFACE, fg=color, font=f(40, "bold")).pack(side="left")
        Label(row, text="/100", bg=C.SURFACE, fg=C.MUTED, font=f(11)).pack(side="left", anchor="s",
                                                                             pady=(0, 12), padx=(2, 0))
        Label(sb, text=a["score_label"], bg=C.SURFACE, fg=color, font=f(11, "bold")).pack(anchor="w")
        pb = ttk.Progressbar(sb, style="Accent.Horizontal.TProgressbar", maximum=100,
                             value=score, length=240, mode="determinate")
        pb.pack(anchor="w", pady=(8, 8))
        if self.prev_score and "score" in self.prev_score:
            prev_val = int(self.prev_score.get("score", score))
            delta = score - prev_val
            if delta:
                txt = f"Última análise: {prev_val} → {'+' if delta > 0 else ''}{delta} pontos"
                Label(sb, text=txt, bg=C.SURFACE, fg=C.GREEN if delta > 0 else C.ORANGE,
                      font=f(8, "bold")).pack(anchor="w", pady=(0, 8))
            else:
                Label(sb, text="Mesma pontuação da última análise.", bg=C.SURFACE, fg=C.MUTED,
                      font=f(8)).pack(anchor="w", pady=(0, 8))
        for it in a["score_items"]:
            r = Frame(sb, bg=C.SURFACE)
            r.pack(fill="x", pady=1)
            Label(r, text=it["label"], bg=C.SURFACE, fg=C.TEXT, font=f(9)).pack(side="left")
            Label(r, text=f"{it['pts']}/{it['max']}", bg=C.SURFACE, fg=C.MUTED, font=f(9, "bold")).pack(side="right")

        # --- cartões de hardware
        grid = Frame(top, bg=C.BG)
        grid.pack(side="left", fill="both", expand=True, padx=(14, 0))
        stats = self._stat_cards(info, a)
        for idx, (cap, val, sub) in enumerate(stats[:6]):
            c = card(grid, padx=12, pady=10)
            c.grid(row=idx // 2, column=idx % 2, sticky="nsew",
                   padx=(0 if idx % 2 == 0 else 8, 0), pady=(0 if idx < 2 else 8, 0))
            Label(c.body, text=cap, bg=C.SURFACE, fg=C.MUTED, font=f(8, "bold")).pack(anchor="w")
            Label(c.body, text=val, bg=C.SURFACE, fg=C.TEXT, font=f(11, "bold"),
                  wraplength=300, justify="left", anchor="w").pack(anchor="w", pady=(2, 0))
            Label(c.body, text=sub, bg=C.SURFACE, fg=C.MUTED, font=f(9),
                  wraplength=300, justify="left", anchor="w").pack(anchor="w")
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        # --- alertas
        Label(wrap, text=f"Alertas e recomendações ({len(a['alerts'])})", bg=C.BG, fg=C.TEXT,
              font=f(12, "bold")).pack(anchor="w", pady=(20, 8))
        if not a["alerts"]:
            Label(wrap, text="Nenhum alerta — o PC está bem ajustado.", bg=C.BG, fg=C.GREEN,
                  font=f(10)).pack(anchor="w")
        for al in a["alerts"]:
            self._alert_row(wrap, al).pack(fill="x", pady=(0, 8))

    def _export_report(self, kind: str):
        if not self.info:
            return
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        if kind == "html":
            content = report.build_html_report(self.info)
            ext, ftypes = ".html", [("Página HTML", "*.html")]
        else:
            content = report.build_text_report(self.info)
            ext, ftypes = ".txt", [("Arquivo de texto", "*.txt")]
        docs = Path.home() / "Documents"
        initial_dir = docs if docs.exists() else Path.home()
        path = filedialog.asksaveasfilename(
            title="Salvar relatório", defaultextension=ext,
            initialfile=f"MouraoTech_relatorio_{stamp}{ext}", initialdir=str(initial_dir),
            filetypes=ftypes)
        if not path:
            return
        try:
            Path(path).write_text(content, encoding="utf-8")
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"Não foi possível salvar o relatório:\n{exc}")
            return
        self._log(f"Relatório salvo em: {path}", "ok")
        if messagebox.askyesno(APP_NAME, f"Relatório salvo em:\n{path}\n\nAbrir agora?"):
            try:
                os.startfile(path)  # type: ignore[attr-defined]
            except Exception as exc:
                messagebox.showerror(APP_NAME, f"Não foi possível abrir o arquivo:\n{exc}")

    def _copy_report(self):
        if not self.info:
            return
        txt = report.build_text_report(self.info)
        self.clipboard_clear()
        self.clipboard_append(txt)
        self.update_idletasks()
        self._log("Diagnóstico copiado para a área de transferência.", "ok")
        messagebox.showinfo(APP_NAME, "Diagnóstico copiado para a área de transferência.")

    def _stat_cards(self, info: dict, a: dict) -> list[tuple[str, str, str]]:
        stats: list[tuple[str, str, str]] = []
        cpu = info.get("cpu") or {}
        cpu_name = (cpu.get("name") or "CPU desconhecido")
        for junk in ("(R)", "(TM)", "CPU", "Processor", "6-Core", "8-Core", "12-Core", "16-Core"):
            cpu_name = cpu_name.replace(junk, "")
        cpu_name = " ".join(cpu_name.split())
        stats.append(("PROCESSADOR", cpu_name, f"{cpu.get('cores', '?')} núcleos · {cpu.get('threads', '?')} threads"))

        gpus = a.get("gpus") or []
        g = gpus[0] if gpus else {}
        vram = g.get("vramBytes") or 0
        vram_txt = f"{vram / 1024 ** 3:.0f} GB VRAM" if vram else "VRAM não detectada"
        gname = (g.get("name") or "GPU não detectada").replace("NVIDIA ", "").replace("AMD ", "").strip()
        sub = vram_txt + (f" · driver {g.get('driver')}" if g.get("driver") else "")
        live = info.get("gpu_live") or {}
        if live:
            lp = []
            if live.get("temp") is not None:
                lp.append(f"{live['temp']:.0f} °C")
            if live.get("util") is not None:
                lp.append(f"{live['util']:.0f}% uso")
            if live.get("clock") is not None:
                lp.append(f"{live['clock']:.0f} MHz")
            if lp:
                sub += " · agora: " + " · ".join(lp)
        stats.append(("PLACA DE VÍDEO", gname, sub))

        ram = a["ram"]
        mode_txt = {"dual": "Dual channel", "single": "Canal único (atenção!)",
                    "one_stick": "Apenas 1 pente", "unknown": "Canal não identificado"}.get(ram["mode"], "?")
        total = f"{ram['total_gb']:.0f}" if ram["total_gb"] and float(ram["total_gb"]).is_integer() else f"{ram['total_gb']}"
        stats.append(("MEMÓRIA RAM", f"{total} GB · {ram['configured'] or '?'} MHz",
                      f"{mode_txt} · {ram['count']} pente(s) em {', '.join(ram['locators']) or '?'}"))

        disp = info.get("display") or {}
        stats.append(("MONITOR", f"{disp.get('width', '?')}x{disp.get('height', '?')} · {disp.get('hz', '?')} Hz",
                      f"Máximo suportado: {disp.get('max_hz', '?')} Hz"))

        board = info.get("board") or {}
        btxt = " ".join(x for x in ((board.get("manufacturer") or ""), (board.get("product") or "")) if x)
        btxt = (btxt.replace("ASUSTeK COMPUTER INC.", "ASUS")
                .replace("Micro-Star International Co., Ltd.", "MSI")
                .replace("Gigabyte Technology Co., Ltd.", "Gigabyte")
                .replace("ASRock", "ASRock")).strip() or "Placa-mãe não identificada"
        stats.append(("PLACA-MÃE / BIOS", btxt,
                      f"BIOS {board.get('biosVersion') or '?'}" + (f" · {board.get('biosDate')}" if board.get("biosDate") else "")))

        fv = info.get("fivem") or {}
        games = a.get("games") or []
        if games:
            ssd = a.get("games_ssd", 0)
            hdd = a.get("games_hdd", 0)
            sub = f"{ssd} no SSD · {hdd} no HD" + (" · FiveM incluído" if fv.get("installed") else "")
            stats.append(("JOGOS INSTALADOS", f"{len(games)} jogo(s) detectado(s)", sub))
        elif fv.get("installed"):
            letter = Path(fv.get("install_dir") or "").drive[:1].upper()
            d = a["disk_media"].get(letter, "?")
            stats.append(("FIVEM / GTA V", f"FiveM no {d}", f"GTA V: {fv.get('gta_v_path') or 'não encontrado'}"))
        else:
            power = info.get("power") or {}
            stats.append(("FIVEM / GTA V", "FiveM não detectado", f"Plano de energia: {power.get('name') or '?'}"))
        return stats

    def _alert_row(self, parent, al: dict):
        lvl = al["level"]
        color = LEVEL_COLORS.get(lvl, C.MUTED)
        label = analysis.LEVEL_LABELS.get(lvl, lvl.upper())
        outer = Frame(parent, bg=C.SURFACE, highlightthickness=1, highlightbackground=C.BORDER)
        Frame(outer, bg=color, width=4).pack(side="left", fill="y")
        body = Frame(outer, bg=C.SURFACE)
        body.pack(side="left", fill="both", expand=True, padx=12, pady=10)
        head = Frame(body, bg=C.SURFACE)
        head.pack(fill="x")
        Label(head, text=label, bg=C.SURFACE_3, fg=color, font=f(8, "bold"), padx=8, pady=2).pack(side="left")
        Label(head, text=al["title"], bg=C.SURFACE, fg=C.TEXT, font=f(10, "bold")).pack(side="left", padx=(8, 0))
        if al.get("action"):
            act = Label(head, text="Abrir →", bg=C.SURFACE, fg=C.ACCENT, font=f(9, "bold"), cursor="hand2")
            act.pack(side="right")
            act.bind("<Button-1>", lambda _e, t=al["action"]: self._show_page(t))
            act.bind("<Enter>", lambda _e, w=act: w.configure(fg=C.ACCENT_HOVER))
            act.bind("<Leave>", lambda _e, w=act: w.configure(fg=C.ACCENT))
        Label(body, text=al["detail"], bg=C.SURFACE, fg=C.MUTED, font=f(9), justify="left",
              anchor="w", wraplength=800).pack(anchor="w", pady=(5, 0))
        return outer

    # ============================================================ otimizações
    def _render_optimizations(self):
        sf = self.pages["otimizacoes"]
        sf.clear()
        if not self.info:
            return
        info, a = self.info, self.analysis
        fv = info.get("fivem") or {}
        reg_state = info.get("reg") or {}
        exes = fv.get("exe_paths") or []
        disp = info.get("display") or {}
        max_hz = disp.get("max_hz") or None

        wrap = Frame(sf.inner, bg=C.BG)
        wrap.pack(fill="both", expand=True, padx=24, pady=(20, 18))
        Label(wrap, text="Otimizações", bg=C.BG, fg=C.TEXT, font=f(18, "bold")).pack(anchor="w")
        Label(wrap, text="Marque o que deseja aplicar. Um backup automático é criado antes de qualquer alteração.",
              bg=C.BG, fg=C.MUTED, font=f(10)).pack(anchor="w", pady=(2, 14))

        # valores padrão (somente o que ainda não está aplicado)
        ev = fv.get("eval") or {} if fv.get("settings_exists") else {}
        self.var_fivem.set(1 if (fv.get("settings_exists") and not ev.get("optimized", False)) else 0)
        self.var_power.set(0 if a["power_high"] else 1)
        self.var_gamemode.set(0 if reg_state.get("game_mode") else 1)
        self.var_dvr.set(0 if not reg_state.get("game_dvr", True) else 1)
        prefs = reg_state.get("gpu_prefs") or {}
        gpu_ok = bool(exes) and all("GpuPreference=2" in str(prefs.get(e, "")) for e in exes)
        self.var_gpupref.set(0 if (gpu_ok or not exes) else 1)
        layers = reg_state.get("layers") or {}
        fso_targets = analysis.fso_target_exes(info)
        fso_pending = (not reg_state.get("fso")) or any(
            layers.get(e, "") != optimizer.FSO_LAYER_VALUE for e in fso_targets)
        self.var_fso.set(1 if fso_pending else 0)
        cpu_ok = (reg_state.get("win32_priority") == diagnostics.WIN32_PRIORITY_GAMING
                  and reg_state.get("power_throttling_off"))
        self.var_cputweaks.set(0 if cpu_ok else 1)
        self.var_hags.set(0)

        # ---------- FiveM
        c = card(wrap)
        c.pack(fill="x", pady=(0, 12))
        b = c.body
        Label(b, text="FiveM / GTA RP", bg=C.SURFACE, fg=C.ACCENT, font=f(12, "bold")).pack(anchor="w")
        if fv.get("settings_exists"):
            check_row(b, self.var_fivem, "Aplicar preset gráfico otimizado (gta5_settings.xml)",
                      "Ajusta sombras, reflexos, SSAO, população, taxa de atualização e tela cheia. "
                      "Feche o FiveM antes — o arquivo original vai para o backup.").pack(fill="x", pady=(6, 2))
            prow = Frame(b, bg=C.SURFACE)
            prow.pack(fill="x", padx=24, pady=(2, 4))
            Label(prow, text="Perfil:", bg=C.SURFACE, fg=C.MUTED, font=f(9)).pack(side="left", padx=(0, 8))
            cb = ttk.Combobox(prow, textvariable=self.var_profile, values=list(fivem_preset.LABEL_TO_PROFILE.keys()),
                              state="readonly", width=30)
            cb.pack(side="left")
            status_txt = f"Configuração atual: {ev.get('passed', '?')}/{ev.get('total', '?')} ajustes ideais."
            Label(b, text=status_txt, bg=C.SURFACE, fg=C.GREEN if ev.get("optimized") else C.YELLOW,
                  font=f(9, "bold")).pack(anchor="w", padx=24, pady=(4, 0))
            changes = fivem_preset.describe_changes(fv.get("settings_text") or "", refresh_rate=max_hz)
            if changes:
                Label(b, text="Pendências: " + " · ".join(changes), bg=C.SURFACE, fg=C.MUTED,
                      font=f(9), wraplength=820, justify="left").pack(anchor="w", padx=24, pady=(2, 0))
            else:
                Label(b, text="Tudo já está no preset ideal — marque acima apenas se quiser reaplicar.",
                      bg=C.SURFACE, fg=C.MUTED, font=f(9)).pack(anchor="w", padx=24, pady=(2, 0))
            if fv.get("running"):
                Label(b, text="Atenção: o FiveM está aberto — feche o jogo antes de aplicar.",
                      bg=C.SURFACE, fg=C.RED, font=f(9, "bold")).pack(anchor="w", padx=24, pady=(4, 0))
        elif fv.get("installed"):
            Label(b, text="O FiveM está instalado, mas ainda não existe o gta5_settings.xml. Abra o FiveM uma vez "
                          "(até a lista de servidores) e clique em Reanalisar.",
                  bg=C.SURFACE, fg=C.MUTED, font=f(9), wraplength=820, justify="left").pack(anchor="w", pady=(6, 0))
        else:
            Label(b, text="FiveM não detectado neste PC. As otimizações de Windows continuam disponíveis abaixo.",
                  bg=C.SURFACE, fg=C.MUTED, font=f(9)).pack(anchor="w", pady=(6, 0))

        # ---------- jogos instalados
        games = a.get("games") or []
        c = card(wrap)
        c.pack(fill="x", pady=(0, 12))
        b = c.body
        head = Frame(b, bg=C.SURFACE)
        head.pack(fill="x")
        Label(head, text=f"Jogos instalados no PC ({len(games)})", bg=C.SURFACE, fg=C.ACCENT,
              font=f(12, "bold")).pack(side="left")
        if games:
            Label(head, text=f"{a.get('games_ssd', 0)} no SSD · {a.get('games_hdd', 0)} no HD",
                  bg=C.SURFACE, fg=C.MUTED, font=f(9, "bold")).pack(side="right")
            Label(b, text="Leitura automática: Steam, Epic Games, GOG, Rockstar, EA, Ubisoft Connect, "
                          "Battle.net, Riot Games, Xbox e instaladores próprios.",
                  bg=C.SURFACE, fg=C.MUTED, font=f(9)).pack(anchor="w", pady=(2, 8))
            cols = (("name", "Jogo", 250, "w"), ("launcher", "Launcher", 120, "w"),
                    ("disk", "Disco", 110, "w"), ("size", "Tamanho", 80, "e"),
                    ("path", "Pasta de instalação", 290, "w"))
            tree = ttk.Treeview(b, columns=[col[0] for col in cols], show="headings",
                                height=min(9, max(3, len(games))), style="Treeview")
            for col, txt, width, anchor in cols:
                tree.heading(col, text=txt)
                tree.column(col, width=width, anchor=anchor, stretch=(col == "path"))
            for g in games:
                media = g.get("media") or "?"
                disk_txt = f"{g.get('drive') or '?'}: " + (
                    "SSD" if media == "SSD" else "HD" if media == "HDD" else "?")
                tree.insert("", "end", values=(g.get("name", "?"), g.get("launcher", "?"), disk_txt,
                                               _fmt_size(g.get("size_bytes")), g.get("path", "")))
            tree.pack(fill="x")
            hdd_list = [g for g in games if g.get("media") == "HDD"
                        and g.get("launcher") not in ("FiveM", "Rockstar/FiveM")]
            if hdd_list:
                names = ", ".join(g["name"] for g in hdd_list[:5]) + ("…" if len(hdd_list) > 5 else "")
                Label(b, text=f"{len(hdd_list)} jogo(s) em HD — carregamento e texturas mais lentos: {names}. "
                              "Mova para o SSD os que mais joga.",
                      bg=C.SURFACE, fg=C.ORANGE, font=f(9, "bold"), wraplength=820,
                      justify="left").pack(anchor="w", pady=(8, 0))
            game_exes = []
            for g in games:
                e = g.get("exe")
                if e and e not in game_exes:
                    game_exes.append(e)
            prefs = reg_state.get("gpu_prefs") or {}
            pending_exes = [e for e in game_exes if "GpuPreference=2" not in str(prefs.get(e, ""))]
            self.var_gpugames.set(1 if pending_exes else 0)
            r = check_row(b, self.var_gpugames,
                          f"Preferência de GPU de alto desempenho para os jogos detectados ({len(game_exes)} executável(is))",
                          "Define a placa dedicada como preferida para cada jogo — útil em notebooks e PCs com "
                          "vídeo integrado. Não altera nada em PCs que só têm placa dedicada.")
            r.pack(fill="x", pady=(8, 0))
            if not game_exes:
                r.check.configure(state="disabled")
        else:
            self.var_gpugames.set(0)
            Label(b, text="Nenhum jogo de launchers conhecidos foi encontrado neste PC.",
                  bg=C.SURFACE, fg=C.MUTED, font=f(9)).pack(anchor="w", pady=(4, 0))
        gbtns = Frame(b, bg=C.SURFACE)
        gbtns.pack(fill="x", padx=24 if games else 0, pady=(8, 0))
        FlatButton(gbtns, "Adicionar pasta de jogo", self._add_game_folder, kind="secondary",
                   font=f(9, "bold"), padx=10, pady=5).pack(side="left")
        manual_count = sum(1 for g in games if g.get("launcher") == "Pasta manual")
        if manual_count:
            FlatButton(gbtns, f"Limpar pastas manuais ({manual_count})", self._clear_game_folders,
                       kind="ghost", font=f(9, "bold"), padx=10, pady=5).pack(side="left", padx=(8, 0))
        Label(gbtns, text="A pasta adicionada vira um jogo na lista (nome = nome da pasta).",
              bg=C.SURFACE, fg=C.MUTED, font=f(8)).pack(side="left", padx=10)

        # ---------- Windows
        c = card(wrap)
        c.pack(fill="x", pady=(0, 12))
        b = c.body
        Label(b, text="Windows", bg=C.SURFACE, fg=C.ACCENT, font=f(12, "bold")).pack(anchor="w")
        Label(b, text="Ajustes de sistema que valem para qualquer jogo.", bg=C.SURFACE, fg=C.MUTED,
              font=f(9)).pack(anchor="w", pady=(0, 8))
        check_row(b, self.var_power, "Plano de energia de alto desempenho",
                  "Troca o plano ativo para 'Alto desempenho' — evita o processador reduzir clock no jogo.").pack(fill="x", pady=(0, 4))
        check_row(b, self.var_gamemode, "Modo Jogo do Windows",
                  "Prioriza o jogo em primeiro plano e reduz a interferência de processos em segundo plano.").pack(fill="x", pady=(0, 4))
        check_row(b, self.var_dvr, "Desativar gravação em segundo plano (GameDVR)",
                  "Remove a captura nativa do Windows, que consome CPU/GPU.").pack(fill="x", pady=(0, 4))
        check_row(b, self.var_fso, "Desativar otimizações de tela cheia para os jogos detectados",
                  "Força fullscreen exclusivo de verdade nos executáveis dos jogos detectados (e do FiveM) — "
                  "mais FPS e menos latência.").pack(fill="x", pady=(0, 4))
        check_row(b, self.var_gpupref, "Preferência de GPU de alto desempenho para FiveM",
                  "Garante que o FiveM use a placa dedicada em vez do vídeo integrado (notebooks/APUs).").pack(fill="x", pady=(0, 4))
        r_cpu = check_row(b, self.var_cputweaks, "Prioridade de CPU para jogos + desativar Power Throttling (avançado)",
                          "Win32PrioritySeparation=38 e PowerThrottlingOff=1 — dá mais tempo de CPU ao jogo em "
                          "primeiro plano e evita limitação de energia em segundo plano.")
        r_cpu.pack(fill="x", pady=(0, 4))
        if not self.is_admin:
            r_cpu.check.configure(state="disabled")
        hags_desc = ("Pode reduzir latência em GPUs recentes. Requer administrador e reiniciar o PC; "
                     "se sentir engasgos, reverta pelo backup.")
        if not self.is_admin:
            hags_desc += "  (requer executar como administrador)"
        r = check_row(b, self.var_hags, "HAGS — agendamento de GPU acelerado por hardware (opcional)", hags_desc)
        r.pack(fill="x", pady=(0, 4))
        if not self.is_admin:
            r.check.configure(state="disabled")

        # ---------- aplicar
        foot = card(wrap)
        foot.pack(fill="x")
        fb = foot.body
        self.btn_apply = FlatButton(fb, "Aplicar otimizações selecionadas", self._apply_optimizations,
                                    kind="primary", font=f(11, "bold"), padx=22, pady=11)
        self.btn_apply.pack(side="left")
        Label(fb, text="O backup fica em %LOCALAPPDATA%\\MouraoTech\\backups e pode ser restaurado na aba Backups.",
              bg=C.SURFACE, fg=C.MUTED, font=f(9), wraplength=560, justify="left").pack(side="left", padx=14)

    def _apply_optimizations(self):
        if self.busy or not self.info:
            return
        fv = self.info.get("fivem") or {}
        games = self.info.get("games") or []
        game_exes = []
        for g in games:
            e = g.get("exe")
            if e and e not in game_exes:
                game_exes.append(e)
        opts = {
            "fivem_preset": bool(self.var_fivem.get()) and bool(fv.get("settings_exists")),
            "fivem_profile": fivem_preset.LABEL_TO_PROFILE.get(self.var_profile.get(), "equilibrado"),
            "power": bool(self.var_power.get()),
            "game_mode": bool(self.var_gamemode.get()),
            "game_dvr": bool(self.var_dvr.get()),
            "fso": bool(self.var_fso.get()),
            "gpu_pref": bool(self.var_gpupref.get()),
            "gpu_pref_games": bool(self.var_gpugames.get()) and bool(game_exes),
            "cpu_tweaks": bool(self.var_cputweaks.get()),
            "hags": bool(self.var_hags.get()),
        }
        selected_keys = ("fivem_preset", "power", "game_mode", "game_dvr", "fso",
                         "gpu_pref", "gpu_pref_games", "cpu_tweaks", "hags")
        if not any(opts[k] for k in selected_keys):
            messagebox.showinfo(APP_NAME, "Nenhuma otimização selecionada.")
            return
        labels = []
        if opts["fivem_preset"]:
            labels.append(f"• Preset do FiveM ({fivem_preset.PROFILE_LABELS[opts['fivem_profile']]})")
        if opts["power"]:
            labels.append("• Plano de energia: Alto desempenho")
        if opts["game_mode"]:
            labels.append("• Modo Jogo do Windows")
        if opts["game_dvr"]:
            labels.append("• Desativar GameDVR")
        if opts["fso"]:
            labels.append("• Desativar otimizações de tela cheia (jogos detectados)")
        if opts["gpu_pref"]:
            labels.append("• Preferência de GPU de alto desempenho (FiveM)")
        if opts["gpu_pref_games"]:
            labels.append(f"• Preferência de GPU de alto desempenho para {len(game_exes)} jogo(s) detectado(s)")
        if opts["cpu_tweaks"]:
            labels.append("• Prioridade de CPU para jogos + Power Throttling desativado")
        if opts["hags"]:
            labels.append("• HAGS (reiniciar depois)")
        if not messagebox.askyesno(APP_NAME, "Aplicar as seguintes otimizações?\n\n" + "\n".join(labels)
                                   + "\n\nUm backup automático será criado antes."):
            return
        self._log("Aplicando otimizações...")
        self._set_status("Aplicando...")
        self._run_bg(lambda: optimizer.Optimizer(self.info).run(opts), self._on_optimizer_done)

    def _on_optimizer_done(self, res: dict):
        for line in res["lines"]:
            self._log("OK  " + line, "ok")
        for err in res["errors"]:
            self._log("FALHA  " + err, "err")
        if res["changed"]:
            self._log(f"Backup salvo em: {res['backup_root']}")
        if not res["lines"] and not res["errors"]:
            self._log("Nada a alterar: tudo o que foi selecionado já está aplicado.")
            messagebox.showinfo(APP_NAME, "Tudo o que foi selecionado já está aplicado.")
        elif res["changed"]:
            msg = "Otimizações aplicadas!" if not res["errors"] else "Aplicado com algumas falhas (veja o registro)."
            if any("HAGS" in line for line in res["lines"]):
                msg += "\n\nReinicie o PC para o HAGS entrar em vigor."
            messagebox.showinfo(APP_NAME, msg)
        self.refresh_diagnostics()

    # ------------------------------------------------------------ pastas manuais
    def _add_game_folder(self):
        if self.busy:
            return
        folder = filedialog.askdirectory(title="Escolha a pasta do jogo")
        if not folder:
            return
        try:
            added = games.add_extra_folder(folder)
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Não foi possível adicionar a pasta:\n{exc}")
            return
        if added:
            self._log(f"Pasta de jogo adicionada: {folder}")
        else:
            self._log("Essa pasta já está na lista de jogos.")
        self.refresh_diagnostics()

    def _clear_game_folders(self):
        if self.busy:
            return
        if not messagebox.askyesno(APP_NAME, "Remover todas as pastas de jogo adicionadas manualmente?\n\n"
                                   "Os jogos continuam instalados — só saem da lista."):
            return
        games.clear_extra_folders()
        self._log("Pastas manuais removidas da lista.")
        self.refresh_diagnostics()

    # ============================================================ inicialização
    def _render_startup(self):
        sf = self.pages["inicializacao"]
        sf.clear()
        if not self.info:
            return
        items = self.info.get("startup") or []
        wrap = Frame(sf.inner, bg=C.BG)
        wrap.pack(fill="both", expand=True, padx=24, pady=(20, 18))
        Label(wrap, text="Inicialização", bg=C.BG, fg=C.TEXT, font=f(18, "bold")).pack(anchor="w")
        Label(wrap, text="Programas que abrem junto com o Windows. Desmarque o que não precisa — nada é desinstalado.",
              bg=C.BG, fg=C.MUTED, font=f(10)).pack(anchor="w", pady=(2, 12))
        c = card(wrap)
        c.pack(fill="x")
        b = c.body
        self.startup_vars = {}
        if not items:
            Label(b, text="Nenhum programa de inicialização encontrado.", bg=C.SURFACE, fg=C.MUTED,
                  font=f(9)).pack(anchor="w")
            return
        ordered = sorted(items, key=lambda it: (0 if (it["enabled"] and it["bloat"]) else 1,
                                                0 if it["enabled"] else 1, it["name"].lower()))
        for it in ordered:
            v = IntVar(value=1 if it["enabled"] else 0)
            self.startup_vars[it["key"]] = (v, it)
            row = Frame(b, bg=C.SURFACE)
            row.pack(fill="x", pady=(0, 8))
            cb = Checkbutton(
                row, variable=v, bg=C.SURFACE, fg=C.TEXT, activebackground=C.SURFACE,
                activeforeground=C.TEXT, selectcolor=C.SURFACE_3,
                highlightthickness=0, bd=0, cursor="hand2")
            cb.pack(side="left", anchor="n")
            txt = Frame(row, bg=C.SURFACE)
            txt.pack(side="left", fill="x", expand=True, padx=(4, 0))
            line1 = Frame(txt, bg=C.SURFACE)
            line1.pack(fill="x")
            Label(line1, text=it["name"], bg=C.SURFACE, fg=C.TEXT, font=f(10, "bold")).pack(side="left")
            if it["bloat"]:
                Label(line1, text="SUGERIDO DESATIVAR", bg="#3a2a10", fg=C.ORANGE, font=f(7, "bold"),
                      padx=6, pady=1).pack(side="left", padx=(8, 0))
            tag = ("SISTEMA" if it["scope"] == "machine" else "USUÁRIO")
            if not it["enabled"]:
                tag += " · DESATIVADO"
            Label(line1, text=tag, bg=C.SURFACE, fg=C.MUTED, font=f(8, "bold")).pack(side="right")
            cmd = it["command"] if len(it["command"]) <= 110 else it["command"][:107] + "..."
            Label(txt, text=cmd, bg=C.SURFACE, fg=C.MUTED, font=f(8)).pack(anchor="w")
            if it["scope"] == "machine" and not self.is_admin:
                cb.configure(state="disabled")
                Label(txt, text="Requer administrador para alterar (botão Elevar).", bg=C.SURFACE,
                      fg=C.YELLOW, font=f(8)).pack(anchor="w")
        btns = Frame(wrap, bg=C.BG)
        btns.pack(fill="x", pady=(12, 0))
        FlatButton(btns, "Aplicar alterações", self._apply_startup, kind="primary",
                   font=f(10, "bold")).pack(side="left")
        FlatButton(btns, "Sugeridos (desmarcar)", self._startup_suggest, kind="secondary",
                   font=f(9, "bold")).pack(side="left", padx=(8, 0))
        FlatButton(btns, "Marcar todos", self._startup_all, kind="ghost",
                   font=f(9, "bold")).pack(side="left", padx=(8, 0))

    def _startup_suggest(self):
        for _key, (v, it) in self.startup_vars.items():
            if it["scope"] == "machine" and not self.is_admin:
                continue
            v.set(0 if it["bloat"] else 1)

    def _startup_all(self):
        for _key, (v, it) in self.startup_vars.items():
            if it["scope"] == "machine" and not self.is_admin:
                continue
            v.set(1)

    def _apply_startup(self):
        if self.busy or not self.info:
            return
        items_copy, changes = [], []
        for _key, (v, it) in self.startup_vars.items():
            d = dict(it)
            d["desired_enabled"] = bool(v.get())
            items_copy.append(d)
            if d["desired_enabled"] != it["enabled"]:
                changes.append(("ativar" if d["desired_enabled"] else "desativar", it["name"]))
        if not changes:
            messagebox.showinfo(APP_NAME, "Nenhuma alteração para aplicar.")
            return
        preview = "\n".join(f"• {act.capitalize()}: {name}" for act, name in changes[:14])
        if len(changes) > 14:
            preview += f"\n… e mais {len(changes) - 14}"
        if not messagebox.askyesno(APP_NAME, "Aplicar estas alterações na inicialização?\n\n" + preview
                                   + "\n\nUm backup automático será criado antes."):
            return
        self._log("Atualizando inicialização...")
        self._set_status("Aplicando...")
        self._run_bg(lambda: optimizer.Optimizer(self.info).run_startup(items_copy),
                     self._on_startup_done)

    def _on_startup_done(self, res: dict):
        for line in res["lines"]:
            self._log("OK  " + line, "ok")
        for err in res["errors"]:
            self._log("FALHA  " + err, "err")
        if res["changed"]:
            self._log(f"Backup salvo em: {res['backup_root']}")
            messagebox.showinfo(APP_NAME, "Inicialização atualizada!")
        self.refresh_diagnostics()

    # ================================================================= limpeza
    def _render_cleanup(self):
        sf = self.pages["limpeza"]
        sf.clear()
        if not self.info:
            return
        cats = self.info.get("cleanup") or []
        wrap = Frame(sf.inner, bg=C.BG)
        wrap.pack(fill="both", expand=True, padx=24, pady=(20, 18))
        Label(wrap, text="Limpeza", bg=C.BG, fg=C.TEXT, font=f(18, "bold")).pack(anchor="w")
        Label(wrap, text="Remove arquivos temporários, relatórios de erro e caches antigos que não são mais "
                         "necessários. Nada é desinstalado e arquivos em uso são ignorados.",
              bg=C.BG, fg=C.MUTED, font=f(10), wraplength=860, justify="left").pack(anchor="w", pady=(2, 12))

        total_size = sum(int(c.get("size") or 0) for c in cats)
        total_count = sum(int(c.get("count") or 0) for c in cats)

        c = card(wrap)
        c.pack(fill="x", pady=(0, 12))
        b = c.body
        head = Frame(b, bg=C.SURFACE)
        head.pack(fill="x")
        Label(head, text="Itens desnecessários encontrados", bg=C.SURFACE, fg=C.ACCENT,
              font=f(12, "bold")).pack(side="left")
        Label(head, text=f"{_fmt_size(total_size)} · {total_count} arquivo(s)", bg=C.SURFACE,
              fg=C.TEXT if total_size else C.MUTED, font=f(10, "bold")).pack(side="right")
        Label(b, text="Idade mínima de 2 a 7 dias por categoria, para não apagar nada que instaladores ou jogos "
                      "estejam usando agora.",
              bg=C.SURFACE, fg=C.MUTED, font=f(9)).pack(anchor="w", pady=(2, 10))

        self.cleanup_vars: dict = {}
        if not cats:
            Label(b, text="Não foi possível analisar as pastas de limpeza.", bg=C.SURFACE,
                  fg=C.MUTED, font=f(9)).pack(anchor="w")
        for cat in cats:
            size = int(cat.get("size") or 0)
            count = int(cat.get("count") or 0)
            v = IntVar(value=1 if (size > 0 and cat.get("default_on", True)) else 0)
            self.cleanup_vars[cat["key"]] = (v, cat)
            row = Frame(b, bg=C.SURFACE)
            row.pack(fill="x", pady=(0, 8))
            cb = Checkbutton(row, variable=v, bg=C.SURFACE, fg=C.TEXT, activebackground=C.SURFACE,
                             activeforeground=C.TEXT, selectcolor=C.SURFACE_3, highlightthickness=0,
                             bd=0, cursor="hand2")
            cb.pack(side="left", anchor="n")
            txt = Frame(row, bg=C.SURFACE)
            txt.pack(side="left", fill="x", expand=True, padx=(4, 0))
            l1 = Frame(txt, bg=C.SURFACE)
            l1.pack(fill="x")
            Label(l1, text=cat["title"], bg=C.SURFACE, fg=C.TEXT, font=f(10, "bold")).pack(side="left")
            if cat.get("requires_admin") and not self.is_admin:
                Label(l1, text="REQUER ADMIN", bg="#3a2a10", fg=C.ORANGE, font=f(7, "bold"),
                      padx=6, pady=1).pack(side="left", padx=(8, 0))
            Label(l1, text=f"{_fmt_size(size)} · {count} arquivo(s)", bg=C.SURFACE,
                  fg=C.TEXT if size else C.MUTED, font=f(9, "bold")).pack(side="right")
            Label(txt, text=cat["desc"], bg=C.SURFACE, fg=C.MUTED, font=f(8),
                  wraplength=760, justify="left").pack(anchor="w")
            if size <= 0:
                cb.configure(state="disabled")

        optrow = Frame(wrap, bg=C.BG)
        optrow.pack(fill="x", pady=(0, 10))
        Checkbutton(optrow, text="Enviar para a Lixeira em vez de excluir permanentemente (mais seguro)",
                    variable=self.var_recycle, bg=C.BG, fg=C.TEXT, activebackground=C.BG,
                    activeforeground=C.TEXT, selectcolor=C.SURFACE_3, highlightthickness=0, bd=0,
                    font=f(9, "bold"), cursor="hand2").pack(side="left")

        btns = Frame(wrap, bg=C.BG)
        btns.pack(fill="x", pady=(2, 0))
        FlatButton(btns, "Limpar selecionados", self._apply_cleanup, kind="primary",
                   font=f(10, "bold")).pack(side="left")
        FlatButton(btns, "Analisar novamente", self.refresh_diagnostics, kind="secondary",
                   font=f(9, "bold")).pack(side="left", padx=(8, 0))
        Label(btns, text="São arquivos temporários/antigos: o Windows recria o que precisar. Desmarque a Lixeira "
                         "para excluir de vez (mais rápido).", bg=C.BG, fg=C.MUTED, font=f(8)).pack(side="left", padx=12)

    def _apply_cleanup(self):
        if self.busy or not self.info:
            return
        keys = [k for k, (v, _cat) in getattr(self, "cleanup_vars", {}).items() if v.get()]
        if not keys:
            messagebox.showinfo(APP_NAME, "Nenhuma categoria selecionada.")
            return
        total = sum(int(cat.get("size") or 0) for k, (v, cat) in self.cleanup_vars.items() if k in keys)
        if total <= 0:
            messagebox.showinfo(APP_NAME, "Nada para limpar nas categorias selecionadas.")
            return
        recycle = bool(self.var_recycle.get())
        destino = "enviados para a Lixeira" if recycle else "excluídos permanentemente"
        if not messagebox.askyesno(APP_NAME, f"Limpar os arquivos selecionados ({_fmt_size(total)})?\n\n"
                                   f"Somente arquivos antigos serão {destino}. Arquivos em uso são ignorados."):
            return
        self._log("Limpando arquivos desnecessários...")
        self._set_status("Limpando...")
        fivem = self.info.get("fivem") or {}
        self._run_bg(lambda: cleanup.clean(keys, fivem, recycle=recycle), self._on_cleanup_done)

    def _on_cleanup_done(self, results: list[dict]):
        freed = sum(int(r.get("freed") or 0) for r in results)
        files = sum(int(r.get("files") or 0) for r in results)
        errors = sum(int(r.get("errors") or 0) for r in results)
        for r in results:
            tail = f" ({r['errors']} ignorado(s)/em uso)" if r.get("errors") else ""
            self._log(f"Limpeza: {r['title']} — {_fmt_size(r.get('freed'))} liberados, "
                      f"{r.get('files', 0)} arquivo(s){tail}.", "ok" if r.get("files") or not r.get("errors") else "err")
        msg = f"Limpeza concluída!\n\n{_fmt_size(freed)} liberados ({files} arquivo(s))."
        if errors:
            msg += f"\n{errors} arquivo(s) não puderam ser processados (em uso ou bloqueados)."
        messagebox.showinfo(APP_NAME, msg)
        self.refresh_diagnostics()

    # ================================================================ backups
    def _render_backups(self):
        page = self.pages["backups"]
        for child in page.winfo_children():
            child.destroy()
        wrap = Frame(page, bg=C.BG)
        wrap.pack(fill="both", expand=True, padx=24, pady=(20, 18))
        Label(wrap, text="Backups", bg=C.BG, fg=C.TEXT, font=f(18, "bold")).pack(anchor="w")
        Label(wrap, text="Cada aplicação cria um ponto de restauração. Restaurar devolve arquivos, valores de "
                         "registro e plano de energia ao estado anterior.",
              bg=C.BG, fg=C.MUTED, font=f(10)).pack(anchor="w", pady=(2, 12))
        cols = ("when", "files", "reg", "actions")
        tv = ttk.Treeview(wrap, columns=cols, show="headings", height=10, style="Treeview")
        tv.heading("when", text="Quando")
        tv.column("when", width=150, anchor="w")
        tv.heading("files", text="Arquivos")
        tv.column("files", width=80, anchor="center")
        tv.heading("reg", text="Chaves de registro")
        tv.column("reg", width=130, anchor="center")
        tv.heading("actions", text="O que foi alterado")
        tv.column("actions", width=460, anchor="w")
        tv.pack(fill="both", expand=True)
        self.backups_tv = tv
        self.backup_rows = {}
        self._fill_backups()
        btns = Frame(wrap, bg=C.BG)
        btns.pack(fill="x", pady=(12, 0))
        FlatButton(btns, "Restaurar selecionado", self._restore_selected_backup, kind="danger",
                   font=f(10, "bold")).pack(side="left")
        FlatButton(btns, "Abrir pasta de backups", self._open_backup_folder, kind="secondary",
                   font=f(9, "bold")).pack(side="left", padx=(8, 0))
        FlatButton(btns, "Atualizar lista", self._fill_backups, kind="ghost",
                   font=f(9, "bold")).pack(side="left", padx=(8, 0))

    def _fill_backups(self):
        tv = self.backups_tv
        if tv is None:
            return
        try:
            if not tv.winfo_exists():
                return
        except TclError:
            return
        for iid in tv.get_children():
            tv.delete(iid)
        self.backup_rows = {}
        for b in backup.list_backups():
            when = (b["created"] or "").replace("T", " ")
            acts = " | ".join(b["actions"]) or "—"
            iid = tv.insert("", "end", values=(when, b["files"], b["registry"], acts))
            self.backup_rows[iid] = b

    def _restore_selected_backup(self):
        if self.busy or self.backups_tv is None:
            return
        sel = self.backups_tv.selection()
        if not sel:
            messagebox.showinfo(APP_NAME, "Selecione um backup na lista.")
            return
        b = self.backup_rows.get(sel[0])
        if not b:
            return
        when = (b["created"] or "").replace("T", " ")
        if not messagebox.askyesno(APP_NAME, f"Restaurar o backup de {when}?\n\n"
                                   "Isso desfaz as alterações feitas naquela sessão."):
            return
        self._log("Restaurando backup...")
        self._set_status("Restaurando...")
        self._run_bg(lambda: backup.restore_backup(b["root"], set_power_plan=optimizer.set_power_plan),
                     self._on_restore_done)

    def _on_restore_done(self, lines: list[str]):
        for line in lines:
            tag = "err" if line.startswith("FALHA") else "ok"
            self._log(line, tag)
        messagebox.showinfo(APP_NAME, "Backup restaurado! Faça logoff/logon se a inicialização foi alterada.")
        self.refresh_diagnostics()

    def _open_backup_folder(self):
        root = backup.default_backup_root()
        root.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(root))  # type: ignore[attr-defined]
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Não foi possível abrir a pasta:\n{exc}")

    # =================================================================== guia
    def _render_guide(self):
        sf = self.pages["guia"]
        sf.clear()
        if not self.info or not self.analysis:
            return
        wrap = Frame(sf.inner, bg=C.BG)
        wrap.pack(fill="both", expand=True, padx=24, pady=(20, 18))
        head = Frame(wrap, bg=C.BG)
        head.pack(fill="x", pady=(0, 12))
        hl = Frame(head, bg=C.BG)
        hl.pack(side="left")
        Label(hl, text="Guia BIOS / GPU", bg=C.BG, fg=C.TEXT, font=f(18, "bold")).pack(anchor="w")
        Label(hl, text="Passo a passo do que não dá para automatizar (BIOS e painel da placa de vídeo).",
              bg=C.BG, fg=C.MUTED, font=f(10)).pack(anchor="w", pady=(2, 0))
        hr = Frame(head, bg=C.BG)
        hr.pack(side="right", anchor="n")
        FlatButton(hr, "Abrir painel da GPU", self._open_gpu_panel, kind="secondary",
                   font=f(9, "bold"), padx=10, pady=6).pack(side="left", padx=(0, 6))
        FlatButton(hr, "Copiar guia", self._copy_guide, kind="ghost",
                   font=f(9, "bold"), padx=10, pady=6).pack(side="left")
        self.guide_sections = guides.build_guide(self.info, self.analysis)
        for sec in self.guide_sections:
            c = card(wrap)
            c.pack(fill="x", pady=(0, 12))
            Label(c.body, text=sec["title"], bg=C.SURFACE, fg=C.ACCENT,
                  font=f(12, "bold")).pack(anchor="w", pady=(0, 6))
            for line in sec["lines"]:
                if line == "":
                    Frame(c.body, bg=C.SURFACE, height=6).pack()
                else:
                    is_bullet = line.startswith("•")
                    Label(c.body, text=line, bg=C.SURFACE, fg=C.MUTED if is_bullet else C.TEXT,
                          font=f(10), justify="left", anchor="w", wraplength=830).pack(anchor="w", pady=1)
        Label(wrap, text=f"{APP_NAME} v{__version__}  ·  {CREDIT}", bg=C.BG, fg=C.MUTED,
              font=f(9)).pack(anchor="w", pady=(2, 4))

    def _open_gpu_panel(self):
        if not self.info:
            return
        ok, msg = guides.open_gpu_panel(self.info)
        self._log(msg, "ok" if ok else None)
        if not ok:
            messagebox.showinfo(APP_NAME, msg)

    def _copy_guide(self):
        if not self.guide_sections:
            return
        parts = []
        for sec in self.guide_sections:
            parts.append(sec["title"])
            parts.extend(sec["lines"])
            parts.append("")
        self.clipboard_clear()
        self.clipboard_append("\n".join(parts).strip())
        self.update_idletasks()
        self._log("Guia copiado para a área de transferência.", "ok")
        messagebox.showinfo(APP_NAME, "Guia copiado para a área de transferência.")


def _icon_path() -> Path | None:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    candidate = base / "assets" / "mourao_tech.ico"
    return candidate if candidate.exists() else None


def _acquire_single_instance() -> bool:
    """False se já existir outra instância do Mourão Tech na sessão do usuário."""
    global _single_instance_handle
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        handle = kernel32.CreateMutexW(None, False, "Local\\MouraoTechSingleInstance")
        if not handle:
            return True
        _single_instance_handle = handle  # mantém o handle vivo enquanto o app rodar
        return int(kernel32.GetLastError()) != 183  # ERROR_ALREADY_EXISTS
    except Exception:
        return True


def _relaunch_as_admin() -> bool:
    """Reabre o programa com privilégios de administrador (UAC). True se conseguiu disparar."""
    try:
        if getattr(sys, "frozen", False):
            rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, "", None, 1)
        else:
            pkg_root = str(Path(__file__).resolve().parent.parent)
            rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, "-m mourao_tech", pkg_root, 1)
        return int(rc) > 32
    except Exception:
        return False


def run():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    # O Mourão Tech sempre roda como administrador: se não estiver elevado, reabre via UAC.
    if not diagnostics.is_admin():
        if _relaunch_as_admin():
            return
        root = Tk()
        root.withdraw()
        messagebox.showwarning(APP_NAME, "O Mourão Tech precisa ser executado como administrador.\n\n"
                               "Abra novamente e aceite o pedido do Windows (Controle de Conta de Usuário).")
        root.destroy()
        return
    if not _acquire_single_instance():
        root = Tk()
        root.withdraw()
        messagebox.showinfo(APP_NAME, "O Mourão Tech já está aberto.")
        root.destroy()
        return
    app = MouraoTechApp()
    icon = _icon_path()
    if icon is not None:
        try:
            app.iconbitmap(default=str(icon))
        except Exception:
            pass
    app.mainloop()
