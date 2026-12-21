import os
import tempfile
import time
import unittest
from unittest.mock import patch
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox
import main
import app_update
from localization import set_language


class UpdateMenuTests(unittest.TestCase):
    def test_check_prompt_download_and_start(self):
        app = QApplication.instance() or QApplication([])
        set_language(app, 'en')
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(main, 'load_config', return_value={'download_folder': folder}), \
                patch.object(main, 'save_config') as save, \
                patch.object(main.sys, 'frozen', True, create=True), \
                patch.object(main, 'clear_temp_cache'), \
                patch('update_menu.subprocess.Popen') as launch, \
                patch.object(app_update, 'fetch_release', return_value=('2.0', 'url', 123, 'hash')), \
                patch.object(app_update, 'download', return_value=Path(folder) / "Setup.exe") as download:
            window = main.MainWindow()
            menu = window.app_updates
            self.assertTrue(menu.startup.isActive())
            actions = menu.button.menu().actions()
            actions[1].trigger()
            self.assertFalse(window.cfg['check_updates'])
            save.assert_called_once()
            self.assertFalse(menu.startup.isActive())

            def respond():
                dialog = app.activeModalWidget()
                if isinstance(dialog, QMessageBox):
                    next(b for b in dialog.buttons() if b.text() == choice).click()
                elif time.monotonic() < deadline:
                    QTimer.singleShot(20, respond)

            for choice in ('Later', 'Update now'):
                deadline = time.monotonic() + 4
                actions[0].trigger()
                QTimer.singleShot(20, respond)
                while menu.timer.isActive() and time.monotonic() < deadline:
                    app.processEvents()
                    time.sleep(.01)
                if choice == 'Later':
                    download.assert_not_called()
                    launch.assert_not_called()
            download.assert_called_once()
            launch.assert_called_once()
            self.assertIn('/JCDUPDATE=1', launch.call_args.args[0])
            window.deleteLater()
