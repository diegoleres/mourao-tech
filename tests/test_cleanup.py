import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path

from mourao_tech import cleanup

NOW = 2_000_000_000.0
DAY = 86400


class TestCleanup(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mourao_clean_"))
        self.root = self.tmp / "entrada"
        (self.root / "sub").mkdir(parents=True)
        # arquivo antigo (10 dias)
        self.old = self.root / "velho.tmp"
        self.old.write_bytes(b"x" * 100)
        os.utime(self.old, (NOW - 10 * DAY, NOW - 10 * DAY))
        # arquivo antigo em subpasta
        self.old_sub = self.root / "sub" / "velho2.log"
        self.old_sub.write_bytes(b"y" * 50)
        os.utime(self.old_sub, (NOW - 8 * DAY, NOW - 8 * DAY))
        # arquivo recente (hoje) -> não deve ser apagado
        self.new = self.root / "novo.tmp"
        self.new.write_bytes(b"z" * 10)
        os.utime(self.new, (NOW - 60, NOW - 60))
        # arquivo somente leitura antigo
        self.ro = self.root / "somente_leitura.dat"
        self.ro.write_bytes(b"r" * 30)
        os.utime(self.ro, (NOW - 9 * DAY, NOW - 9 * DAY))
        os.chmod(self.ro, 0o444)

    def tearDown(self):
        for p in self.tmp.rglob("*"):
            try:
                os.chmod(p, 0o666)
            except OSError:
                pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_scan_paths_counts_only_old_files(self):
        count, size = cleanup.scan_paths([self.root], 2, now=NOW)
        self.assertEqual(count, 3)
        self.assertEqual(size, 100 + 50 + 30)

    def test_scan_paths_respects_age_threshold(self):
        count, size = cleanup.scan_paths([self.root], 15, now=NOW)
        self.assertEqual((count, size), (0, 0))

    def test_clean_paths_removes_only_old_and_keeps_new(self):
        res = cleanup.clean_paths([self.root], 2, now=NOW)
        self.assertEqual(res["files"], 3)
        self.assertEqual(res["freed"], 180)
        self.assertEqual(res["errors"], 0)
        self.assertFalse(self.old.exists())
        self.assertFalse(self.old_sub.exists())
        self.assertFalse(self.ro.exists())
        self.assertTrue(self.new.exists())
        self.assertFalse((self.root / "sub").exists())  # pasta vazia removida
        self.assertTrue(self.root.exists())  # raiz preservada

    def test_missing_paths_are_ignored(self):
        self.assertEqual(cleanup.scan_paths([str(self.tmp / "nao_existe")], 2, now=NOW), (0, 0))
        res = cleanup.clean_paths([str(self.tmp / "nao_existe")], 2, now=NOW)
        self.assertEqual(res["files"], 0)

    def test_scan_all_and_clean_with_custom_categories(self):
        cats = [
            {"key": "a", "title": "A", "desc": "", "paths": [str(self.root)], "min_age_days": 2, "requires_admin": False},
            {"key": "b", "title": "B", "desc": "", "paths": [str(self.tmp / "outra")], "min_age_days": 7, "requires_admin": True},
        ]
        scanned = cleanup.scan_all(now=NOW, categories=cats)
        self.assertEqual([c["key"] for c in scanned], ["a", "b"])
        self.assertEqual(scanned[0]["count"], 3)
        self.assertEqual(scanned[1]["count"], 0)
        results = cleanup.clean(["a"], now=NOW, categories=cats)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["files"], 3)
        self.assertTrue(results[0]["title"] == "A")

    def test_default_categories_include_fivem_logs_only_when_installed(self):
        keys_without = {c["key"] for c in cleanup.default_categories({"installed": False})}
        self.assertNotIn("fivem_logs", keys_without)
        self.assertIn("user_temp", keys_without)
        keys_with = {c["key"] for c in cleanup.default_categories(
            {"installed": True, "install_dir": str(self.tmp)})}
        self.assertIn("fivem_logs", keys_with)

    def test_reparse_point_not_followed(self):
        # Garante que a função ignora diretórios que sejam links/junctions (se suportado)
        target = self.tmp / "alvo"
        target.mkdir()
        inside = target / "nao_apagar.tmp"
        inside.write_bytes(b"q" * 20)
        os.utime(inside, (NOW - 10 * DAY, NOW - 10 * DAY))
        link = self.root / "link"
        try:
            os.symlink(target, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("sem permissão para criar symlink neste Windows")
        count, _size = cleanup.scan_paths([self.root], 2, now=NOW)
        self.assertEqual(count, 3)  # o arquivo dentro do link não entra
        cleanup.clean_paths([self.root], 2, now=NOW)
        self.assertTrue(inside.exists())


if __name__ == "__main__":
    unittest.main()
