"""Run with python -m unittest test_languages on a development installation."""
import ast
import json
import os
from pathlib import Path
from string import Formatter
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import localization
import main


class LanguageTests(unittest.TestCase):
    def test_templates(self):
        root = Path(__file__).parent
        translations = json.loads((root / "ru.json").read_text(encoding="utf-8"))
        for path in root.glob("*.py"):
            for call in ast.walk(ast.parse(path.read_bytes())):
                if not isinstance(call, ast.Call) or getattr(call.func, "id", "") != "tr_text":
                    continue
                key = call.args[0].value
                with self.subTest(message=key):
                    for text in (key, translations[key]):
                        fields = {int(f) for _, f, _, _ in Formatter().parse(text) if f is not None}
                        self.assertEqual(fields, set(range(len(call.args) - 1)))
                        text.format(*range(len(call.args) - 1))

    def test_switch_and_keep_marks(self):
        app = main.QApplication.instance() or main.QApplication([])
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(localization, "PREFERENCE", Path(folder) / "language.txt"), \
                patch.object(main, "load_config", return_value={"download_folder": folder}), \
                patch.object(main, "save_config"), patch.object(main.QMessageBox, "information"):
            localization.set_language(app, "en")
            app.main_window = main.MainWindow()
            self.assertIn("Download clip", app.main_window.btn_save_fragment.text())
            app.main_window._choose_language(1)
            window = app.main_window
            self.assertEqual(localization.preferred_language(), "ru")
            self.assertIn("Скачать фрагмент", window.btn_save_fragment.text())
            window.timeline_slider.set_duration(60)
            window.timeline_slider.set_in_out_points(13, 21)
            window._add_current_cut()
            window._choose_language(0)
            self.assertEqual(localization.preferred_language(), "en")
            self.assertEqual(localization.language(), "ru")
            self.assertEqual(window.list_cuts.count(), 1)
            window.hide()
            window.deleteLater()
