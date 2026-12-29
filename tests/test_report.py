import tempfile
import unittest
from pathlib import Path

from mourao_tech import report
from tests.test_analysis import make_info, stick


def rich_info():
    info = make_info()
    info["volumes"] = [{"letter": "C", "usedBytes": 120 * 1024 ** 3, "freeBytes": 80 * 1024 ** 3}]
    info["gpu_live"] = {"temp": 63.0, "util": 45.0, "clock": 1950.0, "mem_clock": 7500.0, "power": 110.0, "power_limit": 170.0}
    info["net"] = {"host": "1.1.1.1", "sent": 4, "received": 4, "avg_ms": 12.5, "jitter_ms": 3.0, "loss_pct": 0.0}
    info["processes"] = ["explorer.exe", "discord.exe"]
    info["games"] = [
        {"name": "Jogo <Teste> & Cia", "launcher": "Steam", "path": "C:\\Games\\Teste", "size_bytes": 5 * 1024 ** 3,
         "exe": "C:\\Games\\Teste\\game.exe"},
        {"name": "Jogo no HD", "launcher": "Epic Games", "path": "E:\\Games\\HD", "size_bytes": None, "exe": None},
    ]
    info["cleanup"] = [
        {"key": "user_temp", "title": "Temp", "size": 1024 ** 3, "count": 10, "default_on": True},
    ]
    info["startup"] = [
        {"name": "Discord", "command": "discord.exe", "enabled": True, "bloat": False, "scope": "user"},
        {"name": "utweb", "command": "utweb.exe", "enabled": True, "bloat": True, "scope": "user"},
    ]
    info["fivem"] = {"installed": True, "install_dir": "C:\\FiveM\\FiveM.app", "gta_v_path": "E:\\GTA V",
                     "settings_path": "x.xml", "settings_exists": True, "exe_paths": [], "running": False,
                     "eval": {"passed": 8, "total": 8, "optimized": True}}
    return info


class TestReport(unittest.TestCase):
    def test_text_report_sections(self):
        txt = report.build_text_report(rich_info())
        for needle in ("MOURÃO TECH", "Criado por Diego Mourão", "HARDWARE", "PONTUAÇÃO POR CATEGORIA",
                       "ALERTAS E RECOMENDAÇÕES", "JOGOS INSTALADOS (2)", "LIMPEZA", "INICIALIZAÇÃO",
                       "GPU (agora)", "Rede"):
            self.assertIn(needle, txt)
        self.assertIn("Jogo no HD", txt)
        self.assertIn("Jogo <Teste> & Cia", txt)

    def test_html_report_escapes_and_sections(self):
        html = report.build_html_report(rich_info(), now="29/12/2026 12:00")
        self.assertTrue(html.startswith("<!doctype html>"))
        self.assertIn("29/12/2026 12:00", html)
        self.assertIn("Jogo &lt;Teste&gt; &amp; Cia", html)  # escapado, sem HTML injetado
        self.assertNotIn("<Teste>", html)
        for needle in ("Pontuação por categoria", "Alertas e recomendações", "Hardware e sistema",
                       "Jogos instalados (2)", "Limpeza", "Inicialização", "FiveM / GTA RP"):
            self.assertIn(needle, html)
        self.assertIn("RTX 3060", html)
        self.assertIn("63 °C", html)
        self.assertIn("Criado por Diego Mourão", html)

    def test_history_record_and_load(self):
        tmp = Path(tempfile.mkdtemp(prefix="mourao_hist_"))
        try:
            path = tmp / "history.json"
            self.assertEqual(report.load_history(path), [])
            prev = report.record_score({}, {"score": 70, "score_label": "Bom"}, path=path, now="2026-12-28T10:00:00")
            self.assertIsNone(prev)
            prev = report.record_score({}, {"score": 85, "score_label": "Excelente"}, path=path, now="2026-12-29T10:00:00")
            self.assertEqual(prev["score"], 70)
            hist = report.load_history(path)
            self.assertEqual([h["score"] for h in hist], [70, 85])
            self.assertEqual(hist[-1]["label"], "Excelente")
        finally:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
