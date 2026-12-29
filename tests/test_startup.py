import unittest

from mourao_tech import startup


class TestStartup(unittest.TestCase):
    def test_is_enabled_from_blob(self):
        self.assertTrue(startup.is_enabled_from_blob(bytes([2]) + b"\x00" * 11))
        self.assertTrue(startup.is_enabled_from_blob(bytes([6]) + b"\x00" * 11))
        self.assertFalse(startup.is_enabled_from_blob(bytes([3]) + b"\x00" * 11))
        self.assertFalse(startup.is_enabled_from_blob(bytes([7]) + b"\x00" * 11))
        self.assertTrue(startup.is_enabled_from_blob(None))

    def test_bloat_heuristics(self):
        self.assertTrue(startup.is_bloat("utweb", "C:\\uTorrent Web\\utweb.exe /MINIMIZED"))
        self.assertTrue(startup.is_bloat("ut", "C:\\utorrent\\uTorrent.exe /MINIMIZED"))
        self.assertTrue(startup.is_bloat("GoogleChromeAutoLaunch_ABC", "chrome.exe --startup-foreground-launch"))
        self.assertTrue(startup.is_bloat("OneDrive", "OneDrive.exe /background"))
        self.assertTrue(startup.is_bloat("Medal", "C:\\Medal\\Medal.exe"))
        self.assertFalse(startup.is_bloat("Discord", "Discord.exe --startup"))
        self.assertFalse(startup.is_bloat("SecurityHealth", "SecurityHealthSystray.exe"))
        self.assertFalse(startup.is_bloat("RiotClient", "RiotClientServices.exe --launch-background-mode"))

    def test_list_startup_items_shape(self):
        items = startup.list_startup_items()
        self.assertIsInstance(items, list)
        for it in items:
            for key in ("key", "name", "command", "source", "scope", "kind", "approved_path", "enabled", "bloat"):
                self.assertIn(key, it)
            self.assertIn(it["scope"], ("user", "machine"))


if __name__ == "__main__":
    unittest.main()
