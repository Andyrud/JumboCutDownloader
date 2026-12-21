import hashlib
from io import BytesIO
from pathlib import Path
import tempfile
from threading import Event
import unittest
from unittest.mock import patch

import app_update as update


class Response(BytesIO):
    def geturl(self):
        return "https://release-assets.githubusercontent.com/test"


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.payload = b"example payload"
        name = "JumboCutDownloader-1.10-Setup.exe"
        self.asset = dict(name=name, state="uploaded", size=len(self.payload),
                          digest="sha256:" + hashlib.sha256(self.payload).hexdigest(),
                          browser_download_url=f"{update.RELEASES}/download/v1.10/{name}")
        self.data = dict(tag_name="v1.10", assets=[self.asset])
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        temp = patch.object(tempfile, "gettempdir", return_value=self.folder.name)
        temp.start()
        self.addCleanup(temp.stop)

    def test_numeric_versions(self):
        self.assertEqual(update.select_release(self.data, "1.9.9")[0], "1.10")
        for installed in ("1.10", "1.10.0", "2.0"):
            self.assertIsNone(update.select_release(self.data, installed))
        for flag in ("prerelease", "draft"):
            self.assertIsNone(update.select_release(dict(self.data, **{flag: True}), "1.0"))
        with self.assertRaises(ValueError):
            update.version_key("1.11-beta")

    def test_require_exact_asset(self):
        for key, value in (("digest", ""), ("browser_download_url", "https://example.org"),
                           ("state", "starter"), ("size", -1), ("name", "other.exe")):
            with self.subTest(key=key), patch.dict(self.asset, {key: value}):
                with self.assertRaises(ValueError):
                    update.select_release(self.data, "1.0")

    def test_verified_download_and_args(self):
        release = update.select_release(self.data, "1.0")
        with patch.object(update, "urlopen", return_value=Response(self.payload)):
            path = update.download(release, Event(), lambda value: None)
        self.assertEqual(path.read_bytes(), self.payload)
        command = update.setup_command(path, "ru")
        self.assertIn("/LANG=ru", command)
        self.assertIn("/JCDUPDATE=1", command)
        self.assertIn("/DIR=" + str(Path(update.sys.executable).parent), command)
        with patch.object(update, "VERSION", "1.10"):
            update.remove_old_installers()
        self.assertFalse(path.exists())

    def test_reject_corrupt_partial_and_cancelled(self):
        release = update.select_release(self.data, "1.0")
        for payload in (self.payload[:-1], self.payload + b"x", self.payload.upper(), self.payload):
            cancel = Event()
            if payload == self.payload:
                cancel.set()
            with patch.object(update, "urlopen", return_value=Response(payload)):
                with self.assertRaises(InterruptedError if cancel.is_set() else ValueError):
                    update.download(release, cancel, lambda value: None)
            self.assertFalse(list(Path(self.folder.name).rglob("*.exe")))
