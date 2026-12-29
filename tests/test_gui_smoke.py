import os
import time
import unittest


@unittest.skipUnless(os.environ.get("MOURAO_GUI_TEST") == "1",
                     "teste de GUI opcional — defina MOURAO_GUI_TEST=1 para rodar")
class TestGuiSmoke(unittest.TestCase):
    def test_all_pages_render(self):
        import mourao_tech.app as appmod

        app = appmod.MouraoTechApp()
        try:
            app.withdraw()
            deadline = time.time() + 45
            while (app.info is None or app.busy) and time.time() < deadline:
                app.update()
                time.sleep(0.05)
            self.assertIsNotNone(app.info, "diagnóstico não terminou a tempo")
            for page in ("dashboard", "otimizacoes", "inicializacao", "limpeza", "backups", "guia"):
                self.assertIn(page, app.pages)
                app._show_page(page)
                app.update()
            self.assertGreaterEqual(len(app.cleanup_vars), 1)
            self.assertIsNotNone(app.analysis)
            self.assertIn("score", app.analysis)
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
