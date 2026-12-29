"""Componentes de interface reutilizáveis (Tkinter)."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .theme import C


class ScrollFrame(tk.Frame):
    """Frame com rolagem vertical; o conteúdo vai em `.inner`."""

    def __init__(self, parent, bg: str | None = None, **kw):
        bg = bg or C.BG
        super().__init__(parent, bg=bg, **kw)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview,
                                 style="Vertical.TScrollbar")
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.vsb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._on_inner)
        self.canvas.bind("<Configure>", self._on_canvas)

    def _on_inner(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas(self, event):
        self.canvas.itemconfigure(self._window, width=event.width)

    def scroll(self, units: int):
        first, last = self.canvas.yview()
        if first <= 0.0 and last >= 1.0:
            return
        self.canvas.yview_scroll(units, "units")

    def clear(self):
        for child in self.inner.winfo_children():
            child.destroy()
        self.canvas.yview_moveto(0)


def card(parent, bg: str | None = None, padx: int = 16, pady: int = 14, **kw) -> tk.Frame:
    """Frame com borda de 1px e fundo de superfície."""
    outer = tk.Frame(parent, bg=bg or C.SURFACE, highlightthickness=1,
                     highlightbackground=C.BORDER, highlightcolor=C.BORDER, **kw)
    body = tk.Frame(outer, bg=bg or C.SURFACE)
    body.pack(fill="both", expand=True, padx=padx, pady=pady)
    outer.body = body  # type: ignore[attr-defined]
    return outer


class FlatButton(tk.Label):
    """Botão plano baseado em Label (cores 100% controláveis no Windows)."""

    def __init__(self, parent, text: str, command=None, kind: str = "secondary",
                 font=None, padx: int = 16, pady: int = 8):
        self.kind = kind
        self.command = command
        self._enabled = True
        colors = {
            "primary": (C.ACCENT, "#0b0f14", C.ACCENT_HOVER, "#0b0f14"),
            "secondary": (C.SURFACE_3, C.TEXT, "#26384e", C.TEXT),
            "ghost": (C.SURFACE, C.MUTED, C.SURFACE_3, C.TEXT),
            "danger": ("#3a1a1a", C.RED, "#522222", C.RED),
        }[kind]
        self._normal = (colors[0], colors[1])
        self._hover = (colors[2], colors[3])
        super().__init__(parent, text=text, bg=colors[0], fg=colors[1],
                         font=font or ("Segoe UI", 10, "bold"),
                         padx=padx, pady=pady, cursor="hand2")
        self.bind("<Button-1>", self._click)
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)

    def _click(self, _event=None):
        if self._enabled and self.command:
            self.command()

    def _enter(self, _event=None):
        if self._enabled:
            self.configure(bg=self._hover[0], fg=self._hover[1])

    def _leave(self, _event=None):
        self.configure(bg=self._normal[0], fg=self._normal[1])

    def set_enabled(self, enabled: bool):
        self._enabled = bool(enabled)
        if enabled:
            self.configure(bg=self._normal[0], fg=self._normal[1], cursor="hand2")
        else:
            self.configure(bg=C.SURFACE_2, fg=C.BORDER, cursor="arrow")

    def set_text(self, text: str):
        self.configure(text=text)


def check_row(parent, variable: tk.Variable, title: str, desc: str = "",
              command=None, wraplength: int = 720, bg: str | None = None) -> tk.Frame:
    """Linha com Checkbutton + título + descrição."""
    bg = bg or C.SURFACE
    row = tk.Frame(parent, bg=bg)
    cb = tk.Checkbutton(
        row, text=title, variable=variable, command=command, bg=bg, fg=C.TEXT,
        activebackground=bg, activeforeground=C.TEXT, selectcolor=C.SURFACE_3,
        font=("Segoe UI", 10, "bold"), anchor="w", justify="left",
        highlightthickness=0, bd=0, cursor="hand2", padx=0)
    cb.pack(anchor="w", fill="x")
    if desc:
        lbl = tk.Label(row, text=desc, bg=bg, fg=C.MUTED, font=("Segoe UI", 9),
                       anchor="w", justify="left", wraplength=wraplength)
        lbl.pack(anchor="w", padx=24, pady=(0, 6))
    row.check = cb  # type: ignore[attr-defined]
    return row
