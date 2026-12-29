import json
import shutil
import tempfile
import unittest
from pathlib import Path

from mourao_tech import analysis, games


class TestGamesParsers(unittest.TestCase):
    def test_parse_library_folders_new_format(self):
        vdf = '''"libraryfolders"
{
	"0"
	{
		"path"		"C:\\\\Program Files (x86)\\\\Steam"
		"label"		""
	}
	"1"
	{
		"path"		"D:\\\\SteamLibrary"
		"label"		""
	}
}
'''
        self.assertEqual(games.parse_vdf_library_folders(vdf),
                         [r"C:\Program Files (x86)\Steam", r"D:\SteamLibrary"])

    def test_parse_library_folders_old_format(self):
        vdf = '"LibraryFolders"\n{\n\t"1"\t"D:\\\\SteamLibrary"\n\t"2"\t"E:\\\\Jogos"\n}\n'
        self.assertEqual(games.parse_vdf_library_folders(vdf), [r"D:\SteamLibrary", r"E:\Jogos"])

    def test_parse_appmanifest(self):
        acf = '''"AppState"
{
	"appid"		"271590"
	"name"		"Grand Theft Auto V"
	"StateFlags"		"4"
	"installdir"		"Grand Theft Auto V"
	"SizeOnDisk"		"118000000000"
}
'''
        info = games.parse_appmanifest(acf)
        self.assertEqual(info["appid"], "271590")
        self.assertEqual(info["name"], "Grand Theft Auto V")
        self.assertEqual(info["installdir"], "Grand Theft Auto V")
        self.assertEqual(info["size_bytes"], 118000000000)
        self.assertIsNone(games.parse_appmanifest('"AppState" { "appid" "1" }'))

    def test_merge_games_removes_duplicates(self):
        merged = games.merge_games([
            {"name": "Jogo X", "launcher": "Instalador", "path": r"C:\Games\JogoX", "size_bytes": None, "exe_hint": None},
            {"name": "Jogo X (Steam)", "launcher": "Steam", "path": r"C:\Games\JogoX\\", "size_bytes": 100, "exe_hint": None},
        ])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["launcher"], "Steam")
        self.assertEqual(merged[0]["size_bytes"], 100)


class TestGamesFS(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mourao_games_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _make_game(self, base: Path, name: str, exe_name: str = "Game.exe") -> Path:
        d = base / name
        d.mkdir(parents=True, exist_ok=True)
        (d / exe_name).write_bytes(b"MZ" + b"\x00" * 64)
        (d / "unins000.exe").write_bytes(b"MZ" + b"\x00" * 500)
        return d

    def test_load_steam_games_with_two_libraries(self):
        steam = self.tmp / "Steam"
        lib2 = self.tmp / "SteamLibrary"
        (steam / "steamapps" / "common").mkdir(parents=True)
        (lib2 / "steamapps" / "common").mkdir(parents=True)
        (steam / "steamapps" / "libraryfolders.vdf").write_text(
            '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"%s"\n\t}\n\t"1"\n\t{\n\t\t"path"\t\t"%s"\n\t}\n}\n'
            % (str(steam).replace("\\", "\\\\"), str(lib2).replace("\\", "\\\\")),
            encoding="utf-8")
        (steam / "steamapps" / "appmanifest_100.acf").write_text(
            '"AppState" { "appid" "100" "name" "Jogo Um" "installdir" "Jogo Um" "SizeOnDisk" "5000" }',
            encoding="utf-8")
        (lib2 / "steamapps" / "appmanifest_200.acf").write_text(
            '"AppState" { "appid" "200" "name" "Jogo Dois" "installdir" "Jogo Dois" "SizeOnDisk" "7000" }',
            encoding="utf-8")
        (lib2 / "steamapps" / "appmanifest_300.acf").write_text(
            '"AppState" { "appid" "300" "name" "Sumiu" "installdir" "Sumiu" "SizeOnDisk" "1" }',
            encoding="utf-8")
        self._make_game(steam / "steamapps" / "common", "Jogo Um", "JogoUm.exe")
        self._make_game(lib2 / "steamapps" / "common", "Jogo Dois", "JogoDois.exe")

        found = games.load_steam_games(steam)
        self.assertEqual(sorted(g["name"] for g in found), ["Jogo Dois", "Jogo Um"])
        by_name = {g["name"]: g for g in found}
        self.assertEqual(by_name["Jogo Um"]["launcher"], "Steam")
        self.assertEqual(by_name["Jogo Dois"]["size_bytes"], 7000)

    def test_load_epic_games(self):
        manifest_dir = self.tmp / "Manifests"
        manifest_dir.mkdir()
        install = self._make_game(self.tmp / "EpicGames", "Meu Jogo Epic", "EpicGame.exe")
        data = {"DisplayName": "Meu Jogo Epic", "InstallLocation": str(install),
                "LaunchExecutable": "EpicGame.exe", "AppName": "abc123", "InstallSize": 999}
        (manifest_dir / "abc.item").write_text(json.dumps(data), encoding="utf-8")
        (manifest_dir / "invalido.item").write_text("{nao e json", encoding="utf-8")
        found = games.load_epic_games(manifest_dir)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["launcher"], "Epic Games")
        self.assertEqual(found[0]["exe_hint"], "EpicGame.exe")
        self.assertEqual(found[0]["size_bytes"], 999)

    def test_find_game_exe_ignores_uninstaller(self):
        d = self._make_game(self.tmp, "Jogo", "JogoPrincipal.exe")
        # desinstalador é maior, mas deve ser ignorado pela heurística
        self.assertEqual(Path(games.find_game_exe(d)).name, "JogoPrincipal.exe")

    def test_find_game_exe_with_hint(self):
        d = self._make_game(self.tmp, "Jogo", "JogoPrincipal.exe")
        self.assertEqual(Path(games.find_game_exe(d, "JogoPrincipal.exe")).name, "JogoPrincipal.exe")

    def test_find_game_exe_in_subfolder_depth(self):
        d = self.tmp / "JogoSub"
        (d / "Binaries" / "Win64").mkdir(parents=True)
        (d / "Binaries" / "Win64" / "Jogo-Win64-Shipping.exe").write_bytes(b"MZ" + b"\x00" * 32)
        self.assertEqual(Path(games.find_game_exe(d)).name, "Jogo-Win64-Shipping.exe")

    def test_find_games_smoke(self):
        # Execução real (somente leitura) no PC atual: não deve lançar exceção e
        # deve devolver uma lista de dicionários bem formados.
        found = games.find_games({"installed": False})
        self.assertIsInstance(found, list)
        for g in found:
            for key in ("name", "launcher", "path", "exe"):
                self.assertIn(key, g)
            self.assertTrue(Path(g["path"]).exists())


class TestGamesAnalysis(unittest.TestCase):
    def test_games_on_hdd_generate_alert(self):
        base = {
            "cpu": {"name": "CPU", "cores": 4, "threads": 8},
            "system": {"totalRamBytes": 16 * 1024 ** 3},
            "os": {"caption": "Windows 10"},
            "board": {"manufacturer": "X", "product": "Y"},
            "ram": [{"locator": "DIMM_A2", "bank": "B1", "capacityBytes": 8 * 1024 ** 3,
                     "configuredMHz": 3200, "ratedMHz": 3200},
                    {"locator": "DIMM_B2", "bank": "B3", "capacityBytes": 8 * 1024 ** 3,
                     "configuredMHz": 3200, "ratedMHz": 3200}],
            "gpus": [], "volumes": [],
            "disks": [{"media": "SSD", "bus": "NVMe", "letters": ["C"]},
                      {"media": "HDD", "bus": "SATA", "letters": ["E"]}],
            "display": {"width": 1920, "height": 1080, "hz": 144, "max_hz": 144, "modes_hz": [144]},
            "power": {"guid": "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c", "name": "Alto desempenho"},
            "reg": {"game_mode": True, "game_dvr": False, "hags": 2, "fso": True, "gpu_prefs": {}, "layers": {}},
            "fivem": {"installed": False},
            "games": [
                {"name": "Jogo no SSD", "launcher": "Steam", "path": "C:\\Games\\A", "size_bytes": 10, "exe": None},
                {"name": "Jogo no HD", "launcher": "Steam", "path": "E:\\Games\\B", "size_bytes": 20, "exe": None},
                {"name": "FiveM (GTA RP)", "launcher": "FiveM", "path": "E:\\FiveM", "size_bytes": None, "exe": None},
            ],
            "startup": [], "is_admin": False,
        }
        res = analysis.analyze(base)
        self.assertEqual(len(res["games"]), 3)
        self.assertEqual(res["games_hdd"], 1)  # FiveM não conta neste alerta
        self.assertEqual(res["games_ssd"], 1)
        self.assertTrue(any("instalado(s) no HD" in a["title"] and "Jogo no HD" in a["detail"]
                            for a in res["alerts"]))


if __name__ == "__main__":
    unittest.main()
