import json
import shutil
import tempfile
import unittest
import winreg
from pathlib import Path

from mourao_tech import backup, registry_utils as reg

TEST_KEY = "HKCU\\Software\\MouraoTechTestTmp"


class TestBackup(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mourao_test_"))
        reg.delete_tree(TEST_KEY)

    def tearDown(self):
        reg.delete_tree(TEST_KEY)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_file_backup_and_restore(self):
        original = self.tmp / "settings.xml"
        original.write_text("<Settings><A value='1'/></Settings>", encoding="utf-8")
        session = backup.BackupSession(self.tmp / "backups")
        session.backup_file(original)
        session.backup_file(original)  # duplicado não deve gerar outra cópia
        session.add_action("Teste")
        session.save()
        self.assertEqual(len(session.manifest["files"]), 1)

        original.write_text("MODIFICADO", encoding="utf-8")
        log = backup.restore_backup(session.root)
        self.assertEqual(original.read_text(encoding="utf-8"), "<Settings><A value='1'/></Settings>")
        self.assertTrue(any("restaurado" in l for l in log))

    def test_registry_backup_and_restore(self):
        reg.write_value(TEST_KEY, "Texto", winreg.REG_SZ, "original")
        reg.write_value(TEST_KEY, "Numero", winreg.REG_DWORD, 1)
        reg.write_value(TEST_KEY, "Binario", winreg.REG_BINARY, b"\x02\x00\x00\x00")
        session = backup.BackupSession(self.tmp / "backups")
        session.backup_registry(TEST_KEY)
        # altera / cria valores
        reg.write_value(TEST_KEY, "Texto", winreg.REG_SZ, "novo")
        reg.write_value(TEST_KEY, "CriadoDepois", winreg.REG_DWORD, 99)
        reg.delete_value(TEST_KEY, "Numero")
        session.add_action("Registro")
        session.save()

        backup.restore_backup(session.root)
        vals = reg.list_values(TEST_KEY)
        self.assertEqual(vals["Texto"][0], "original")
        self.assertEqual(vals["Numero"][0], 1)
        self.assertEqual(vals["Binario"][0], b"\x02\x00\x00\x00")
        self.assertNotIn("CriadoDepois", vals)

    def test_registry_key_that_did_not_exist_is_removed(self):
        self.assertFalse(reg.key_exists(TEST_KEY))
        session = backup.BackupSession(self.tmp / "backups")
        session.backup_registry(TEST_KEY)
        reg.write_value(TEST_KEY, "Criado", winreg.REG_DWORD, 5)
        session.add_action("Criou chave")
        session.save()
        backup.restore_backup(session.root)
        self.assertFalse(reg.key_exists(TEST_KEY))

    def test_power_plan_restore_callback(self):
        session = backup.BackupSession(self.tmp / "backups")
        session.set_power_plan_original("guid-original")
        session.add_action("Plano")
        session.save()
        called = []
        backup.restore_backup(session.root, set_power_plan=lambda g: called.append(g))
        self.assertEqual(called, ["guid-original"])

    def test_list_backups(self):
        s1 = backup.BackupSession(self.tmp / "backups")
        s1.backup_file(self.tmp / "nao_existe.txt")  # ignorado
        s1.set_power_plan_original("abc")
        s1.add_action("Ação 1")
        s1.save()
        (self.tmp / "backups" / "lixo").mkdir(exist_ok=True)  # sem manifest -> ignorado
        listed = backup.list_backups(self.tmp / "backups")
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["actions"], ["Ação 1"])
        self.assertIsInstance(json.loads((s1.root / "manifest.json").read_text(encoding="utf-8")), dict)

    def test_empty_session_discard(self):
        session = backup.BackupSession(self.tmp / "backups")
        self.assertTrue(session.is_empty())
        self.assertTrue(session.discard_if_empty())
        self.assertFalse(session.root.exists())


if __name__ == "__main__":
    unittest.main()
