import unittest

from mourao_tech import analysis


def stick(locator, bank, gb=8, cfg=3200, rated=3200):
    return {
        "locator": locator, "bank": bank, "capacityBytes": gb * 1024 ** 3,
        "configuredMHz": cfg, "ratedMHz": rated, "manufacturer": "X", "partNumber": "Y",
    }


def make_info(**over):
    info = {
        "cpu": {"name": "AMD Ryzen 5 5600G", "cores": 6, "threads": 12},
        "system": {"totalRamBytes": 16 * 1024 ** 3},
        "os": {"caption": "Windows 10 Pro", "build": "19045"},
        "board": {"manufacturer": "ASUSTeK COMPUTER INC.", "product": "TUF GAMING A520M-PLUS II",
                  "biosVersion": "3641", "biosDate": "2026-06-22"},
        "ram": [stick("DIMM_A2", "BANK 1"), stick("DIMM_B2", "BANK 3")],
        "gpus": [{"name": "NVIDIA GeForce RTX 3060", "vramBytes": 12 * 1024 ** 3, "driver": "1"}],
        "disks": [{"media": "SSD", "bus": "NVMe", "letters": ["C"]},
                  {"media": "HDD", "bus": "SATA", "letters": ["E"]}],
        "volumes": [],
        "display": {"width": 1920, "height": 1080, "hz": 75, "max_hz": 75, "modes_hz": [59, 60, 75]},
        "power": {"guid": "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c", "name": "Alto desempenho"},
        "reg": {"game_mode": True, "game_dvr": False, "hags": 0, "fso": True,
                "gpu_prefs": {}, "layers": {}},
        "fivem": {"installed": False},
        "startup": [],
        "is_admin": False,
    }
    info.update(over)
    return info


def titles(result):
    return [a["title"] for a in result["alerts"]]


def levels(result):
    return {a["level"] for a in result["alerts"]}


class TestAnalysis(unittest.TestCase):
    def test_ram_single_channel_is_critical(self):
        info = make_info(ram=[stick("DIMM_A1", "BANK 0", cfg=2133), stick("DIMM_A2", "BANK 0", cfg=2133)])
        res = analysis.analyze(info)
        self.assertEqual(res["ram"]["mode"], "single")
        self.assertIn("critical", levels(res))
        self.assertTrue(any("canal único" in t.lower() for t in titles(res)))
        self.assertTrue(any("XMP/DOCP" in t for t in titles(res)))
        ram_item = next(i for i in res["score_items"] if i["key"] == "ram")
        self.assertLessEqual(ram_item["pts"], 2)

    def test_ram_dual_3200_is_good(self):
        res = analysis.analyze(make_info())
        self.assertEqual(res["ram"]["mode"], "dual")
        self.assertNotIn("critical", levels(res))
        self.assertNotIn("high", levels(res))
        self.assertIn("good", levels(res))
        ram_item = next(i for i in res["score_items"] if i["key"] == "ram")
        self.assertEqual(ram_item["pts"], ram_item["max"])

    def test_ram_dual_but_low_speed(self):
        info = make_info(ram=[stick("DIMM_A2", "BANK 1", cfg=2133), stick("DIMM_B2", "BANK 3", cfg=2133)])
        res = analysis.analyze(info)
        self.assertEqual(res["ram"]["mode"], "dual")
        self.assertTrue(any("XMP/DOCP" in t for t in titles(res)))
        self.assertNotIn("critical", levels(res))

    def test_ram_channel_parsing_fallback(self):
        self.assertEqual(analysis.analyze_ram([stick("DIMM_A1", ""), stick("DIMM_A2", "")])["mode"], "single")
        self.assertEqual(analysis.analyze_ram([stick("DIMM_A2", ""), stick("DIMM_B2", "")])["mode"], "dual")
        self.assertEqual(analysis.analyze_ram([stick("Slot 1", "BANK 1"), stick("Slot 2", "BANK 3")])["mode"], "dual")
        self.assertEqual(analysis.analyze_ram([stick("DIMM_A1", "")])["mode"], "one_stick")

    def test_monitor_below_max(self):
        info = make_info(display={"width": 1920, "height": 1080, "hz": 60, "max_hz": 75, "modes_hz": [60, 75]})
        res = analysis.analyze(info)
        self.assertTrue(any("60 Hz" in t and "75 Hz" in t for t in titles(res)))

    def test_monitor_144_is_good(self):
        info = make_info(display={"width": 2560, "height": 1440, "hz": 144, "max_hz": 144, "modes_hz": [144]})
        res = analysis.analyze(info)
        self.assertTrue(any("144 Hz" in t for t in titles(res)))

    def test_storage_hdd_alerts(self):
        info = make_info(fivem={"installed": True, "install_dir": "E:\\FiveM\\FiveM.app",
                                "gta_v_path": "E:\\Grand Theft Auto V", "exe_paths": [], "running": False})
        res = analysis.analyze(info)
        self.assertTrue(any("FiveM instalado no HD" in t for t in titles(res)))
        self.assertTrue(any("GTA V base instalado no HD" in t for t in titles(res)))

    def test_startup_bloat(self):
        items = [{"name": "utweb", "command": "utweb.exe", "enabled": True, "bloat": True, "scope": "user"},
                 {"name": "Discord", "command": "Discord.exe", "enabled": True, "bloat": False, "scope": "user"},
                 {"name": "ut", "command": "utorrent.exe", "enabled": False, "bloat": True, "scope": "user"}]
        res = analysis.analyze(make_info(startup=items))
        self.assertEqual(res["bloat_count"], 1)
        self.assertTrue(any("inicialização" in t for t in titles(res)))

    def test_fivem_unoptimized(self):
        fv = {"installed": True, "install_dir": "C:\\FiveM\\FiveM.app", "gta_v_path": "C:\\GTA V",
              "settings_path": "x.xml", "settings_exists": True, "settings_text": "<x/>", "exe_paths": [],
              "running": False,
              "eval": {"passed": 2, "total": 8, "optimized": False,
                       "checks": [{"label": "Sombras", "ok": False, "current": "Alto"}]}}
        res = analysis.analyze(make_info(fivem=fv))
        self.assertTrue(any("Preset gráfico do FiveM não otimizado" in t for t in titles(res)))
        item = next(i for i in res["score_items"] if i["key"] == "fivem")
        self.assertEqual(item["pts"], 5)

    def test_score_range_and_order(self):
        info = make_info(ram=[stick("DIMM_A1", "BANK 0", cfg=2133), stick("DIMM_A2", "BANK 0", cfg=2133)],
                         power={"guid": "381b4222-f694-41f0-9685-ff5bb260df2e", "name": "Equilibrado"},
                         reg={"game_mode": False, "game_dvr": True, "hags": 0, "fso": False,
                              "gpu_prefs": {}, "layers": {}})
        res = analysis.analyze(info)
        self.assertGreaterEqual(res["score"], 0)
        self.assertLessEqual(res["score"], 100)
        order = [analysis.LEVEL_ORDER[a["level"]] for a in res["alerts"]]
        self.assertEqual(order, sorted(order))
        self.assertLess(res["score"], 60)

    def test_high_performance_plan_detection(self):
        self.assertTrue(analysis.is_high_performance_plan({"guid": "e9a42b02-d5df-448d-aa00-03f14749eb61"}))
        self.assertTrue(analysis.is_high_performance_plan({"guid": "custom", "name": "Desempenho Máximo"}))
        self.assertFalse(analysis.is_high_performance_plan({"guid": "381b4222-f694-41f0-9685-ff5bb260df2e"}))
        self.assertFalse(analysis.is_high_performance_plan({"guid": "custom", "name": "Equilibrado"}))


if __name__ == "__main__":
    unittest.main()
