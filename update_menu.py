"""Non-blocking app update menu. Only the GUI thread touches widgets."""
from queue import Empty, SimpleQueue
from html import escape
import subprocess
import sys
from threading import Event, Thread

from PyQt6.QtCore import QObject, QTimer, Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QMenu, QMessageBox, QPushButton, QProgressDialog

import app_update as updates
from localization import preferred_language, tr_text


class UpdateMenu(QObject):
    def __init__(self, window, layout, save):
        super().__init__(window)
        self.window = window
        self.button = QPushButton("JCD", window)
        self.button.setObjectName("btnUpdate")
        self.button.setToolTip(tr_text("App updates"))
        layout.addWidget(self.button)
        menu = QMenu(self.button)
        self.button.setMenu(menu)
        menu.addAction(tr_text("Check for updates…"), lambda: self.check(True))
        automatic = menu.addAction(tr_text("Check on startup"))
        automatic.setCheckable(True)
        automatic.setChecked(window.cfg.get("check_updates", True))
        automatic.toggled.connect(lambda enabled: self.set_auto(enabled, save))
        menu.addAction(tr_text("Release history"), lambda: QDesktopServices.openUrl(
            QUrl(updates.RELEASES)))
        self.events = SimpleQueue()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.startup = QTimer(self)
        self.startup.setSingleShot(True)
        self.startup.timeout.connect(lambda: self.check(False))
        self.cancelled = Event()
        self.dialog = None
        if automatic.isChecked() and getattr(sys, "frozen", False):
            self.startup.start(2500)

    def set_auto(self, enabled, save):
        self.window.cfg["check_updates"] = enabled
        save(self.window.cfg)
        if not enabled:
            self.startup.stop()

    def check(self, manual):
        if self.timer.isActive():
            return
        self.startup.stop()
        self.manual = manual
        self.button.setText("JCD …")
        self.run(updates.fetch_release)

    def run(self, operation):
        self.button.setEnabled(False)
        self.cancelled = Event()
        queue = self.events
        cancel = self.cancelled

        def worker():
            try:
                result = operation()
                if cancel.is_set():
                    if hasattr(result, "unlink"):
                        result.unlink(missing_ok=True)
                    queue.put(("cancelled", None))
                    return
                queue.put(("result", result))
            except Exception as exc:
                queue.put(("error", str(exc)))

        self.timer.start(100)
        Thread(target=worker, daemon=True).start()

    def stop(self):
        self.startup.stop()
        self.cancelled.set()
        self.timer.stop()

    def poll(self):
        while True:
            try:
                kind, value = self.events.get_nowait()
            except Empty:
                return
            if kind != "progress":
                break
            if self.dialog and not self.cancelled.is_set():
                self.timer.stop()
                self.dialog.setValue(min(99, value))
                self.timer.start()
        self.timer.stop()
        self.button.setEnabled(True)
        self.button.setText("JCD")
        downloading = self.dialog is not None
        if downloading:
            self.dialog.reset()
            self.dialog.deleteLater()
            self.dialog = None
        if self.cancelled.is_set():
            if kind == "result" and downloading:
                value.unlink(missing_ok=True)
            return
        if kind == "error":
            self.failure(value)
        elif downloading:
            self.launch(value)
        elif value:
            self.offer(value)
        elif self.manual:
            QMessageBox.information(self.window, tr_text("App updates"),
                                    tr_text("JCD v{0} is up to date.", updates.VERSION))

    def failure(self, detail):
        message = tr_text("Update failed. Please try again later.") + "\n" + detail
        self.window._append_log(escape(message), "error")
        if self.manual:
            QMessageBox.warning(self.window, tr_text("App updates"), message)

    def busy(self):
        w = self.window
        return any(job and job.isRunning() for job in (
            w.stream_worker, w.download_worker, w.trim_worker, w.batch_trim_worker,
            w.update_ytdlp_worker, w.update_deno_worker))

    def offer(self, release):
        version, url, size, digest = release
        self.button.setText("JCD v" + version)
        if self.busy() or (not self.manual and self.window.media_player.source().isValid()):
            msg = tr_text("JCD v{0} is available. Finish your current task and check again.", version)
            self.window._append_log(msg, "info")
            if self.manual:
                QMessageBox.information(self.window, tr_text("App updates"), msg)
            return
        if not getattr(sys, "frozen", False):
            QDesktopServices.openUrl(QUrl(updates.RELEASES + "/tag/v" + version))
            return
        prompt = QMessageBox(self.window)
        prompt.setWindowTitle(tr_text("App updates"))
        prompt.setText(tr_text("Update JCD from v{0} to v{1}?", updates.VERSION, version))
        prompt.setInformativeText(tr_text(
            "Download the installer ({0:.1f} MB), close JCD and restart after setup? "
            "Unsaved clips will be lost. Setup needs internet access.", size / 1e6))
        install = prompt.addButton(tr_text("Update now"), QMessageBox.ButtonRole.AcceptRole)
        later = prompt.addButton(tr_text("Later"), QMessageBox.ButtonRole.RejectRole)
        prompt.setDefaultButton(later)
        prompt.exec()
        if prompt.clickedButton() != install or self.busy():
            return
        self.manual = True
        self.dialog = QProgressDialog(tr_text("Downloading JCD v{0}…", version),
                                      tr_text("Cancel"), 0, 100, self.window)
        self.dialog.setWindowTitle(tr_text("App updates"))
        self.dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.dialog.setMinimumDuration(0)
        self.dialog.show()
        self.run(lambda: updates.download(
            release, self.cancelled, lambda pct: self.events.put(("progress", pct))))
        self.dialog.canceled.connect(self.cancelled.set)

    def launch(self, path):
        if self.busy():
            path.unlink(missing_ok=True)
            self.failure(tr_text("Wait for the current task to finish."))
            return
        try:
            subprocess.Popen(updates.setup_command(path, preferred_language()), cwd=path.parent)
        except OSError as exc:
            path.unlink(missing_ok=True)
            self.failure(str(exc))
            return
        self.window.close()
