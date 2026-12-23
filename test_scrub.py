import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import main


class ScrubTests(unittest.TestCase):
    def setUp(self):
        self.app = main.QApplication.instance() or main.QApplication([])
        with patch.object(main, "load_config", return_value={"download_folder": os.getcwd()}):
            self.w = main.MainWindow()
        self.w.timeline_slider.set_duration(31, 30)
        self.player = Mock()
        self.player.source.return_value = main.QUrl.fromLocalFile(os.path.abspath("cached.mp4"))
        self.player.duration.return_value = 31000
        self.player.position.return_value = 0
        self.player.isPlaying.return_value = False
        self.w.media_player = self.player
        self.addCleanup(self.w.deleteLater)
        self.addCleanup(self.w._reset_scrub)

    def test_move_and_release(self):
        w = self.w
        w.timeline_slider.dragging = "playhead"
        for sec in (1, 2, 3):
            w._on_seek_requested(sec)
        self.player.setPosition.assert_called_once_with(1000)
        w._on_player_position_changed(1000)
        self.assertEqual(w.timeline_slider.current_sec, 3)
        w._preview_ready(Mock())
        self.assertEqual(w._seek_timer.interval(), 16)
        w._seek_timer.timeout.emit()
        self.player.setPosition.assert_called_with(3000)
        w._on_seek_requested(4)
        w.timeline_slider.mouseReleaseEvent(None)
        self.player.setPosition.assert_called_with(4000)
        self.player.play.assert_not_called()
        self.assertFalse(w._seek_timer.isActive())

    def test_marker_drag_resumes_playback(self):
        self.player.isPlaying.return_value = True
        self.w.timeline_slider.dragging = "out"
        self.w._on_seek_requested(14)
        self.w._on_seek_requested(31)
        self.player.pause.assert_called_once()
        self.w.timeline_slider.mouseReleaseEvent(None)
        self.player.play.assert_called_once()
        self.assertLess(self.player.setPosition.call_args.args[0], 31000)

    def test_keyboard_seeks_are_immediate(self):
        for sec in (4, 5, 6):
            self.w._on_seek_requested(sec)
        self.assertEqual(self.player.setPosition.call_count, 3)
        self.assertFalse(self.w._seek_timer.isActive())
