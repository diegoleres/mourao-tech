import shutil
import tempfile
import unittest
from pathlib import Path

from mourao_tech import backup, fivem_preset, optimizer
from tests.test_fivem_preset import SAMPLE


class TestOptimizerFiveM(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mourao_opt_"))
        self.xml = self.tmp / "gta5_settings.xml"
        self.xml.write_text(SAMPLE.replace("\n", "\r\n"), encoding="utf-8", newline="")
        self.base = self.tmp / "backups"
        self.info = {
            "fivem": {"settings_exists": True, "settings_path": str(self.xml), "running": False},
            "display": {"max_hz": 144},
        }

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_apply_fivem_preset_and_restore(self):
        res = optimizer.Optimizer(self.info, base_root=self.base).run(
            {"fivem_preset": True, "fivem_profile": "maximo"})
        self.assertTrue(res["changed"])
        self.assertTrue(Path(res["backup_root"]).exists())
        v = fivem_preset.get_values(self.xml.read_text(encoding="utf-8"))
        self.assertEqual(v["ShadowQuality"], "0")
        self.assertEqual(v["RefreshRate"], "144")
        self.assertEqual(v["Windowed"], "0")
        self.assertTrue(fivem_preset.evaluate(self.xml.read_text(encoding="utf-8"), refresh_rate=144)["optimized"])

        # restaura o arquivo original (com CRLF preservado)
        log = backup.restore_backup(res["backup_root"])
        self.assertTrue(any("restaurado" in l for l in log))
        self.assertEqual(self.xml.read_bytes(), SAMPLE.replace("\n", "\r\n").encode("utf-8"))

    def test_apply_twice_is_noop(self):
        opt = optimizer.Optimizer(self.info, base_root=self.base)
        first = opt.run({"fivem_preset": True, "fivem_profile": "equilibrado"})
        self.assertTrue(first["changed"])
        # recarrega o texto atual e tenta de novo -> nada a alterar
        self.info["fivem"]["settings_path"] = str(self.xml)
        second = optimizer.Optimizer(self.info, base_root=self.base).run(
            {"fivem_preset": True, "fivem_profile": "equilibrado"})
        self.assertFalse(second["changed"])
        self.assertIsNone(second["backup_root"])

    def test_running_fivem_blocks_apply(self):
        self.info["fivem"]["running"] = True
        res = optimizer.Optimizer(self.info, base_root=self.base).run(
            {"fivem_preset": True, "fivem_profile": "equilibrado"})
        self.assertFalse(res["changed"])
        self.assertTrue(res["errors"])
        self.assertEqual(self.xml.read_bytes(), SAMPLE.replace("\n", "\r\n").encode("utf-8"))

    def test_no_options(self):
        res = optimizer.Optimizer(self.info, base_root=self.base).run({})
        self.assertFalse(res["changed"])
        self.assertEqual(list(self.base.glob("*")) if self.base.exists() else [], [])


if __name__ == "__main__":
    unittest.main()
