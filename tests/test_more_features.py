import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mourao_tech import analysis, cleanup, games
from tests.test_analysis import make_info, stick


class TestNewAnalysis(unittest.TestCase):
    def test_disk_almost_full(self):
        info = make_info(volumes=[{"letter": "C", "usedBytes": 190 * 1024 ** 3, "freeBytes": 10 * 1024 ** 3},
                                  {"letter": "D", "usedBytes": 1 * 1024 ** 3, "freeBytes": 200 * 1024 ** 2}])
        res = analysis.analyze(info)
        titles = [a["title"] for a in res["alerts"]]
        self.assertTrue(any("Disco C: quase cheio" in t for t in titles))
        self.assertFalse(any("Disco D:" in t for t in titles))  # volume pequeno é ignorado
        self.assertTrue(any(a["level"] == "medium" and "Disco C" in a["title"] for a in res["alerts"]))

    def test_disk_critically_full_is_high(self):
        info = make_info(volumes=[{"letter": "E", "usedBytes": 196 * 1024 ** 3, "freeBytes": 4 * 1024 ** 3}])
        res = analysis.analyze(info)
        self.assertTrue(any(a["level"] == "high" and "Disco E" in a["title"] for a in res["alerts"]))

    def test_windows_10_eol_alert(self):
        res = analysis.analyze(make_info())  # make_info usa Windows 10 build 19045
        self.assertTrue(any("Windows 10 sem suporte" in a["title"] for a in res["alerts"]))
        win11 = make_info(os={"caption": "Microsoft Windows 11 Pro", "build": "26100"})
        res11 = analysis.analyze(win11)
        self.assertFalse(any("Windows 10 sem suporte" in a["title"] for a in res11["alerts"]))

    def test_overlay_process_alert(self):
        res = analysis.analyze(make_info(processes=["explorer.exe", "Medal.exe"]))
        self.assertTrue(any("Overlays em execução" in a["title"] and "Medal" in a["title"] for a in res["alerts"]))

    def test_network_alerts(self):
        good = analysis.analyze(make_info(net={"host": "1.1.1.1", "sent": 4, "received": 4, "avg_ms": 12.0,
                                               "jitter_ms": 2.0, "loss_pct": 0.0}))
        self.assertTrue(any(a["level"] == "good" and "Rede estável" in a["title"] for a in good["alerts"]))
        bad = analysis.analyze(make_info(net={"host": "1.1.1.1", "sent": 4, "received": 2, "avg_ms": 80.0,
                                              "jitter_ms": 30.0, "loss_pct": 50.0}))
        self.assertTrue(any("perda" in a["title"] for a in bad["alerts"]))

    def test_cpu_tweaks_scoring(self):
        base = make_info()
        without = analysis.analyze(base)
        reg = dict(base["reg"])
        reg.update({"win32_priority": 38, "power_throttling_off": True})
        with_tweaks = analysis.analyze(make_info(reg=reg))
        i1 = next(i for i in without["score_items"] if i["key"] == "windows")
        i2 = next(i for i in with_tweaks["score_items"] if i["key"] == "windows")
        self.assertEqual(i2["pts"] - i1["pts"], 2)
        self.assertEqual(i1["max"], i2["max"])

    def test_fso_target_exes_includes_games_and_fivem(self):
        info = make_info(fivem={"installed": True, "exe_paths": ["C:\\FiveM\\FiveM.exe", "C:\\FiveM\\sub\\GTAProcess.exe"]},
                         games=[{"name": "A", "launcher": "Steam", "exe": "C:\\Games\\A\\a.exe", "path": "C:\\Games\\A"},
                                {"name": "B", "launcher": "Steam", "exe": "C:\\Games\\A\\a.exe", "path": "C:\\Games\\B"},
                                {"name": "C", "launcher": "Steam", "exe": None, "path": "C:\\Games\\C"}])
        exes = analysis.fso_target_exes(info)
        self.assertEqual(exes, ["C:\\FiveM\\FiveM.exe", "C:\\FiveM\\sub\\GTAProcess.exe", "C:\\Games\\A\\a.exe"])


class TestExtraFolderGames(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mourao_extra_"))
        self.game_dir = self.tmp / "Meu Jogo Manual"
        self.game_dir.mkdir()
        (self.game_dir / "manual.exe").write_bytes(b"MZ" + b"\x00" * 40)
        self.env = mock.patch.dict(os.environ, {"LOCALAPPDATA": str(self.tmp / "local")})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_add_list_clear_extra_folders(self):
        self.assertEqual(games.load_extra_folders(), [])
        self.assertTrue(games.add_extra_folder(self.game_dir))
        self.assertFalse(games.add_extra_folder(self.game_dir))  # duplicada
        self.assertEqual(games.load_extra_folders(), [str(self.game_dir)])
        loaded = games.load_extra_folder_games()
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["launcher"], "Pasta manual")
        self.assertEqual(loaded[0]["name"], "Meu Jogo Manual")
        games.clear_extra_folders()
        self.assertEqual(games.load_extra_folders(), [])

    def test_add_invalid_folder_raises(self):
        with self.assertRaises(ValueError):
            games.add_extra_folder(self.tmp / "nao_existe")

    def test_merge_keeps_store_launcher_over_manual(self):
        merged = games.merge_games([
            {"name": "Jogo", "launcher": "Pasta manual", "path": str(self.game_dir), "size_bytes": None, "exe_hint": None},
            {"name": "Jogo", "launcher": "Steam", "path": str(self.game_dir), "size_bytes": 123, "exe_hint": None},
        ])
        self.assertEqual(merged[0]["launcher"], "Steam")
        self.assertEqual(merged[0]["size_bytes"], 123)


class TestCleanupExtras(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mourao_clean2_"))
        self.root = self.tmp / "dir"
        (self.root / "profile1").mkdir(parents=True)
        self.f_old = self.root / "profile1" / "old.tmp"
        self.f_old.write_bytes(b"a" * 64)
        os.utime(self.f_old, (1_000_000, 1_000_000))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_glob_patterns_are_expanded(self):
        cats = [{"key": "x", "title": "X", "desc": "", "paths": [str(self.root / "*")], "min_age_days": 2,
                 "requires_admin": False, "default_on": False}]
        scanned = cleanup.scan_all(now=2_000_000_000, categories=cats)
        self.assertEqual(scanned[0]["count"], 1)
        self.assertFalse(scanned[0]["default_on"])

    def test_clean_paths_recycle_moves_file(self):
        res = cleanup.clean_paths([self.root], 2, now=2_000_000_000, recycle=True)
        self.assertEqual(res["files"], 1)
        self.assertEqual(res["freed"], 64)
        self.assertEqual(res["errors"], 0)
        self.assertFalse(self.f_old.exists())

    def test_default_categories_have_optional_cache_flags(self):
        cats = {c["key"]: c for c in cleanup.default_categories({"installed": False})}
        self.assertTrue(cats["user_temp"].get("default_on", True))
        self.assertFalse(cats["d3d_cache"]["default_on"])
        self.assertFalse(cats["browser_cache"]["default_on"])
        self.assertIn("discord_cache", cats)
        cats_steam = {c["key"]: c for c in cleanup.default_categories({"installed": False}, steam_root=r"C:\Steam")}
        self.assertIn("steam_cache", cats_steam)
        self.assertFalse(cats_steam["steam_cache"]["default_on"])


if __name__ == "__main__":
    unittest.main()
