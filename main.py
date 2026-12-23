import localization
from app_update import VERSION
from update_menu import UpdateMenu
from localization import tr_text
import json
import os
import shutil
import subprocess
import sys
from PyQt6.QtCore import Qt, QUrl, QTime, QTimer, pyqtSignal, QEvent
from PyQt6.QtGui import QIcon, QFont, QKeySequence, QShortcut, QPixmap
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QComboBox, QCheckBox, QTextEdit, QProgressBar,
    QFileDialog, QMessageBox, QFrame, QSplitter, QListWidget, QListWidgetItem
)

from cache_helper import (
    get_cache_dir, clear_temp_cache, 
    get_cache_size_str, get_cache_size_bytes, get_cache_file_count
)
from downloader import DownloadWorker, StreamInfoWorker
from ffmpeg_helper import get_ffmpeg_path, get_video_fps
from icon_helper import create_vector_icon
from timeline_slider import TimelineSlider
from trimmer import TrimWorker, sec_to_timecode, clip_extension
from batch_trimmer import BatchTrimWorker
from updater import UpdateYtDlpWorker, UpdateDenoWorker

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def load_config() -> dict:
    default_cfg = {
        "download_folder": os.path.join(os.path.expanduser("~"), "Downloads", "VideoCuts"),
        "quality": "1080",
        "cookies_source": "firefox",
        "url_history": [],
        "max_history": 10,
        "no_audio": False
    }
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                default_cfg.update(data)
        except Exception:
            pass
    try:
        os.makedirs(default_cfg["download_folder"], exist_ok=True)
    except Exception:
        pass
    return default_cfg


def save_config(cfg: dict):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.download_folder = self.cfg.get("download_folder")
        self.cookies_source = self.cfg.get("cookies_source", "firefox")
        self.url_history = self.cfg.get("url_history", [])
        self.max_history = self.cfg.get("max_history", 10)

        self.setWindowTitle(f"Jumbo Cut Downloader (JCD) v{VERSION}")
        self.resize(1260, 890)
        self.setMinimumSize(1080, 720)

        app_icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jcd_icon.ico")
        if os.path.exists(app_icon_path):
            self.setWindowIcon(QIcon(app_icon_path))

        # Media & Player State
        self.media_player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.media_player.setAudioOutput(self.audio_output)
        self.audio_output.setVolume(1.0)

        self.video_fps = 30.0
        self.display_mode = "sec"  # "sec" or "frame"
        self.current_video_path = ""
        self.cached_video_path = ""
        self.is_cached_video = False
        self.is_online_stream = False
        self.current_online_url = ""
        self.current_loading_url = ""
        self.is_looping = False

        # Workers
        self.stream_worker = None
        self.download_worker = None
        self.trim_worker = None
        self.batch_trim_worker = None
        self.update_ytdlp_worker = None
        self.update_deno_worker = None
        self._is_switching_cuts = False
        self.active_cut_item = None

        self._init_ui()
        self._apply_dark_theme()
        self._setup_shortcuts()

        self._scrub_target = None
        self._scrub_sent = None
        self._resume_after_drag = False
        self._seek_timer = QTimer(self)
        self._seek_timer.setSingleShot(True)
        self._seek_timer.timeout.connect(self._send_scrub)
        self.video_widget.videoSink().videoFrameChanged.connect(self._preview_ready)
        self.timeline_slider.dragFinished.connect(self._finish_scrub)
        self.media_player.sourceChanged.connect(self._reset_scrub)
        self.media_player.positionChanged.connect(self._on_player_position_changed)
        self.media_player.durationChanged.connect(self._on_player_duration_changed)

    def _choose_language(self, index):
        lang = self.language_combo.itemData(index)
        try:
            localization.PREFERENCE.write_text(lang, encoding="utf-8")
        except OSError as error:
            self.language_combo.setCurrentIndex(self.language_combo.findData(localization.language()))
            QMessageBox.warning(self, tr_text("Error"), str(error))
            return
        if lang == localization.language():
            return
        # Keep active downloads and unsaved clips in the current window.
        workers = (self.stream_worker, self.download_worker, self.trim_worker,
                   self.batch_trim_worker, self.update_ytdlp_worker, self.update_deno_worker)
        if (self.list_cuts.count() or self.media_player.source().isValid()
                or self.combo_url.currentText() or any(w and w.isRunning() for w in workers)):
            QMessageBox.information(self, "English / Русский", tr_text(
                "Language saved. Reopen the app to apply it without interrupting this session."))
            return
        app = QApplication.instance()
        self.app_updates.stop()
        localization.set_language(app, lang)
        app.main_window = MainWindow()
        app.main_window.setGeometry(self.geometry())
        app.main_window.show()
        self.hide()
        self.deleteLater()

    def closeEvent(self, event):
        self.app_updates.stop()
        try:
            self.media_player.stop()
            self.media_player.setSource(QUrl())
            clear_temp_cache()
        except Exception:
            pass
        event.accept()

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(14, 12, 14, 10)
        main_layout.setSpacing(8)

        # =====================================================================
        # 1. TOP BAR (Folder Selector, Cookies, History limit, Updates, Logo)
        # =====================================================================
        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)

        # Folder Selection Frame
        folder_box = QFrame()
        folder_box.setObjectName("folderBox")
        folder_layout = QHBoxLayout(folder_box)
        folder_layout.setContentsMargins(8, 4, 8, 4)
        folder_layout.setSpacing(6)

        lbl_folder_title = QLabel(tr_text('Folder:'))
        lbl_folder_title.setObjectName("mutedLabel")
        folder_layout.addWidget(lbl_folder_title)

        self.lbl_folder_path = QLabel(self._shorten_path(self.download_folder))
        self.lbl_folder_path.setToolTip(self.download_folder)
        self.lbl_folder_path.setObjectName("folderPathLabel")
        folder_layout.addWidget(self.lbl_folder_path)

        btn_change_folder = QPushButton(tr_text('Browse'))
        btn_change_folder.setObjectName("btnSecondary")
        btn_change_folder.clicked.connect(self._choose_folder)
        folder_layout.addWidget(btn_change_folder)

        btn_open_folder = QPushButton(tr_text('↗ Open'))
        btn_open_folder.setObjectName("btnAccentSecondary")
        btn_open_folder.clicked.connect(self._open_folder)
        folder_layout.addWidget(btn_open_folder)
        top_bar.addWidget(folder_box)

        # Cookies Selector (Expanded browser list for 18+ and restricted videos)
        self.combo_cookies = QComboBox()
        self.combo_cookies.setObjectName("qualityCombo")
        self.combo_cookies.setToolTip(tr_text('Use a signed-in browser session to access videos available to your account'))
        self.combo_cookies.addItem(tr_text('🍪 No cookies'), "none")
        self.combo_cookies.addItem("🦊 Firefox", "firefox")
        self.combo_cookies.addItem("🌐 Google Chrome", "chrome")
        self.combo_cookies.addItem("🌀 Microsoft Edge", "edge")
        self.combo_cookies.addItem("🦁 Brave", "brave")
        self.combo_cookies.addItem("🎭 Opera / Opera GX", "opera")
        self.combo_cookies.addItem("🔴 Vivaldi", "vivaldi")
        self.combo_cookies.addItem("📁 cookies.txt...", "file")

        idx_c = self.combo_cookies.findData(self.cookies_source)
        if idx_c >= 0:
            self.combo_cookies.setCurrentIndex(idx_c)
        else:
            self.combo_cookies.setCurrentIndex(0)
        self.combo_cookies.currentIndexChanged.connect(self._on_cookies_changed)
        top_bar.addWidget(self.combo_cookies)

        # History Capacity Selector
        self.combo_hist_limit = QComboBox()
        self.combo_hist_limit.setObjectName("qualityCombo")
        self.combo_hist_limit.setToolTip(tr_text('Number of links to keep in history'))
        for lim in [5, 10, 20, 50]:
            self.combo_hist_limit.addItem(tr_text('🕒 History: {0}', lim), lim)
        idx_lim = self.combo_hist_limit.findData(self.max_history)
        if idx_lim >= 0:
            self.combo_hist_limit.setCurrentIndex(idx_lim)
        self.combo_hist_limit.currentIndexChanged.connect(self._on_hist_limit_changed)
        top_bar.addWidget(self.combo_hist_limit)

        self.language_combo = QComboBox()
        self.language_combo.setObjectName("qualityCombo")
        self.language_combo.addItem("English", "en")
        self.language_combo.addItem("Русский", "ru")
        self.language_combo.setCurrentIndex(self.language_combo.findData(localization.language()))
        self.language_combo.setToolTip(tr_text("Interface language"))
        self.language_combo.activated.connect(self._choose_language)
        top_bar.addWidget(self.language_combo)
        top_bar.addStretch()

        # DUAL UPDATE BUTTONS (yt-dlp and Deno with in-place progress)
        self.btn_update_ytdlp = QPushButton(" yt-dlp")
        self.btn_update_ytdlp.setIcon(create_vector_icon("refresh", "#38bdf8", 15))
        self.btn_update_ytdlp.setObjectName("btnUpdate")
        self.btn_update_ytdlp.setToolTip(tr_text('Check for yt-dlp updates in the background'))
        self.btn_update_ytdlp.clicked.connect(self._start_update_ytdlp)
        top_bar.addWidget(self.btn_update_ytdlp)

        self.btn_update_deno = QPushButton(" Deno")
        self.btn_update_deno.setIcon(create_vector_icon("refresh", "#34d399", 15))
        self.btn_update_deno.setObjectName("btnUpdate")
        self.btn_update_deno.setToolTip(tr_text('Download the latest Deno release'))
        self.btn_update_deno.clicked.connect(self._start_update_deno)
        top_bar.addWidget(self.btn_update_deno)

        logo_box = QWidget()
        logo_box.setObjectName("logoBox")
        logo_layout = QHBoxLayout(logo_box)
        logo_layout.setContentsMargins(4, 2, 4, 2)
        logo_layout.setSpacing(8)

        lbl_logo_icon = QLabel()
        logo_png = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jcd_icon.png")
        if not os.path.exists(logo_png) and getattr(sys, 'frozen', False):
            logo_png = os.path.join(os.path.dirname(sys.executable), "jcd_icon.png")
            if not os.path.exists(logo_png) and hasattr(sys, '_MEIPASS'):
                logo_png = os.path.join(sys._MEIPASS, "jcd_icon.png")

        if os.path.exists(logo_png):
            pm = QPixmap(logo_png).scaled(26, 26, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            lbl_logo_icon.setPixmap(pm)
        else:
            lbl_logo_icon.setPixmap(create_vector_icon("film", "#38bdf8", 22).pixmap(22, 22))
        logo_layout.addWidget(lbl_logo_icon)

        self.app_updates = UpdateMenu(self, logo_layout, save_config)
        top_bar.addWidget(logo_box)

        main_layout.addLayout(top_bar)

        # =====================================================================
        # =====================================================================
        input_bar = QFrame()
        input_bar.setObjectName("heroBar")
        input_layout = QHBoxLayout(input_bar)
        input_layout.setContentsMargins(8, 8, 8, 8)
        input_layout.setSpacing(8)

        btn_paste = QPushButton(tr_text('Paste'))
        btn_paste.setObjectName("btnSecondary")
        btn_paste.clicked.connect(self._paste_clipboard)
        input_layout.addWidget(btn_paste)

        # URL Combobox with Persistent History
        self.combo_url = QComboBox()
        self.combo_url.setEditable(True)
        self.combo_url.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.combo_url.setObjectName("urlInput")
        if self.combo_url.lineEdit():
            self.combo_url.lineEdit().setPlaceholderText(tr_text('Paste a link or select one from history…'))
            self.combo_url.lineEdit().returnPressed.connect(self._start_cached_stream)
            self.combo_url.lineEdit().textEdited.connect(self._on_url_text_edited)
        self.combo_url.activated.connect(self._on_history_item_selected)
        input_layout.addWidget(self.combo_url, stretch=1)

        self.quality_combo = QComboBox()
        self.quality_combo.setObjectName("qualityCombo")
        self.quality_combo.addItem("🎥 1080p Full HD (MP4)", "1080")
        self.quality_combo.addItem(tr_text('🔥 Best quality'), "best")
        self.quality_combo.addItem(tr_text('📺 720p HD (Fast)'), "720")
        self.quality_combo.addItem(tr_text('📱 480p SD (Small)'), "480")
        self.quality_combo.addItem(tr_text('🎵 Audio only (MP3 320k)'), "mp3")

        idx_q = self.quality_combo.findData(self.cfg.get("quality", "1080"))
        if idx_q >= 0:
            self.quality_combo.setCurrentIndex(idx_q)
        self.quality_combo.currentIndexChanged.connect(self._on_quality_changed)
        input_layout.addWidget(self.quality_combo)

        self.chk_no_audio = QCheckBox(tr_text('No audio'))
        self.chk_no_audio.setObjectName("chkNoAudio")
        self.chk_no_audio.setToolTip(tr_text('Save the video without its audio track'))
        self.chk_no_audio.toggled.connect(self._on_no_audio_toggled)
        input_layout.addWidget(self.chk_no_audio)

        self._update_no_audio_state()

        # BUTTON 1: Direct Online Stream (Emerald Green)
        self.btn_online_direct = QPushButton(tr_text(' Stream'))
        self.btn_online_direct.setIcon(create_vector_icon("globe", "#ffffff", 16))
        self.btn_online_direct.setObjectName("btnOnlineGreen")
        self.btn_online_direct.setToolTip(tr_text('Play directly without caching the video'))
        self.btn_online_direct.clicked.connect(self._start_direct_stream)
        input_layout.addWidget(self.btn_online_direct)

        # BUTTON 2: Fast Temp Cache (Cyan)
        self.btn_stream = QPushButton(tr_text(' Cache'))
        self.btn_stream.setIcon(create_vector_icon("bolt", "#ffffff", 16))
        self.btn_stream.setObjectName("btnStream")
        self.btn_stream.setToolTip(tr_text('Download a temporary copy for fast seeking'))
        self.btn_stream.clicked.connect(self._start_cached_stream)
        input_layout.addWidget(self.btn_stream)

        # BUTTON 3: Download Full Video (Slate)
        self.btn_download_full = QPushButton(tr_text(' Download video'))
        self.btn_download_full.setIcon(create_vector_icon("download", "#e2e8f0", 16))
        self.btn_download_full.setObjectName("btnSecondary")
        self.btn_download_full.setToolTip(tr_text('Save the full video to disk'))
        self.btn_download_full.clicked.connect(self._start_full_download)
        input_layout.addWidget(self.btn_download_full)

        main_layout.addWidget(input_bar)
        self._repopulate_history_combo()

        # =====================================================================
        # 3. MAIN SPLITTER (Left: Video & Zoom Timeline; Right: Cuts List & Logs)
        # =====================================================================
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(6)

        # --- LEFT COLUMN: Video Player & Timeline ---
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        # Video Preview Viewport
        video_frame = QFrame()
        video_frame.setObjectName("videoFrame")
        video_layout = QVBoxLayout(video_frame)
        video_layout.setContentsMargins(0, 0, 0, 0)
        video_layout.setSpacing(4)

        # Top bar on video
        video_header = QHBoxLayout()
        video_header.setContentsMargins(10, 8, 10, 0)

        self.lbl_video_info = QLabel(tr_text('▶ Ready to load a video'))
        self.lbl_video_info.setObjectName("videoBadge")
        video_header.addWidget(self.lbl_video_info)

        video_header.addStretch()

        self.btn_toggle_mode = QPushButton(tr_text('⏱ 00:00.000 (sec)'))
        self.btn_toggle_mode.setObjectName("badgeButton")
        self.btn_toggle_mode.clicked.connect(self._toggle_display_mode)
        video_header.addWidget(self.btn_toggle_mode)

        video_layout.addLayout(video_header)

        # Video Widget (Expands with stretch=1, guaranteed never to collapse)
        self.video_widget = QVideoWidget()
        self.video_widget.setObjectName("videoWidget")
        self.video_widget.setMinimumSize(320, 240)
        self.media_player.setVideoOutput(self.video_widget)
        video_layout.addWidget(self.video_widget, stretch=1)

        # In / Out overlay badges at bottom of screen
        markers_row = QHBoxLayout()
        markers_row.setContentsMargins(10, 0, 10, 8)

        self.lbl_marker_in = QLabel("IN: 00:00.000")
        self.lbl_marker_in.setObjectName("markerInBadge")
        markers_row.addWidget(self.lbl_marker_in)

        markers_row.addStretch()

        self.lbl_marker_out = QLabel("OUT: 00:00.000")
        self.lbl_marker_out.setObjectName("markerOutBadge")
        markers_row.addWidget(self.lbl_marker_out)

        video_layout.addLayout(markers_row)
        left_layout.addWidget(video_frame, stretch=1)

        # Precision Timeline & Transport Box
        trim_box = QFrame()
        trim_box.setObjectName("trimBox")
        trim_layout = QVBoxLayout(trim_box)
        trim_layout.setContentsMargins(10, 8, 10, 8)
        trim_layout.setSpacing(6)

        # TIMELINE HEADER (Position on Left, Icon-only Zoom Controls on Right!)
        tl_header = QHBoxLayout()
        tl_header.setSpacing(6)

        self.lbl_current_time = QLabel("00:00.000 / 00:00.000")
        self.lbl_current_time.setObjectName("monoTimeLabel")
        tl_header.addWidget(self.lbl_current_time)

        tl_header.addStretch()

        zoom_box = QHBoxLayout()
        zoom_box.setSpacing(4)

        self.btn_zoom_full = QPushButton()
        self.btn_zoom_full.setIcon(create_vector_icon("zoom_out", "#cbd5e1", 16))
        self.btn_zoom_full.setObjectName("btnZoomIcon")
        self.btn_zoom_full.setToolTip(tr_text('Show the entire timeline'))
        self.btn_zoom_full.clicked.connect(self._on_zoom_full_clicked)
        zoom_box.addWidget(self.btn_zoom_full)

        self.btn_zoom_io = QPushButton()
        self.btn_zoom_io.setIcon(create_vector_icon("target", "#38bdf8", 16))
        self.btn_zoom_io.setObjectName("btnZoomIcon")
        self.btn_zoom_io.setToolTip(tr_text('Zoom to the IN–OUT range'))
        self.btn_zoom_io.clicked.connect(self._on_zoom_io_clicked)
        zoom_box.addWidget(self.btn_zoom_io)

        tl_header.addLayout(zoom_box)
        trim_layout.addLayout(tl_header)

        # Thin Timeline Slider (with Top Pins, Bottom Handle & Zoom Viewport)
        self.timeline_slider = TimelineSlider()
        self.timeline_slider.inChanged.connect(self._on_in_changed)
        self.timeline_slider.outChanged.connect(self._on_out_changed)
        self.timeline_slider.seekRequested.connect(self._on_seek_requested)
        self.timeline_slider.addCutRequested.connect(self._add_current_cut)
        trim_layout.addWidget(self.timeline_slider)

        # TRANSPORT BAR (Speed selector, Duration, and Download Fragment)
        controls_bar = QHBoxLayout()
        controls_bar.setSpacing(4)

        # Jump to IN
        self.btn_jump_in = QPushButton()
        self.btn_jump_in.setIcon(create_vector_icon("jump_in", "#10b981", 18))
        self.btn_jump_in.setObjectName("btnTransport")
        self.btn_jump_in.setToolTip(tr_text('Go to IN'))
        self.btn_jump_in.clicked.connect(self._jump_to_in)
        controls_bar.addWidget(self.btn_jump_in)

        # Step -1 frame
        self.btn_step_back = QPushButton()
        self.btn_step_back.setIcon(create_vector_icon("step_left", "#cbd5e1", 16))
        self.btn_step_back.setObjectName("btnTransport")
        self.btn_step_back.setToolTip(tr_text('Previous frame (Left)'))
        self.btn_step_back.clicked.connect(lambda: self.timeline_slider.nudge_active_marker(-1))
        controls_bar.addWidget(self.btn_step_back)

        # Play / Pause
        self.btn_play = QPushButton()
        self.btn_play.setIcon(create_vector_icon("play", "#ffffff", 20))
        self.btn_play.setObjectName("btnPlayPrimary")
        self.btn_play.setToolTip(tr_text('Play / Pause (Space)'))
        self.btn_play.clicked.connect(self._toggle_playback)
        controls_bar.addWidget(self.btn_play)

        # Stop
        self.btn_stop = QPushButton()
        self.btn_stop.setIcon(create_vector_icon("stop", "#cbd5e1", 16))
        self.btn_stop.setObjectName("btnTransport")
        self.btn_stop.setToolTip(tr_text('Stop and return to IN'))
        self.btn_stop.clicked.connect(self._stop_playback)
        controls_bar.addWidget(self.btn_stop)

        # Step +1 frame
        self.btn_step_fwd = QPushButton()
        self.btn_step_fwd.setIcon(create_vector_icon("step_right", "#cbd5e1", 16))
        self.btn_step_fwd.setObjectName("btnTransport")
        self.btn_step_fwd.setToolTip(tr_text('Next frame (Right)'))
        self.btn_step_fwd.clicked.connect(lambda: self.timeline_slider.nudge_active_marker(1))
        controls_bar.addWidget(self.btn_step_fwd)

        # Jump to OUT
        self.btn_jump_out = QPushButton()
        self.btn_jump_out.setIcon(create_vector_icon("jump_out", "#f43f5e", 18))
        self.btn_jump_out.setObjectName("btnTransport")
        self.btn_jump_out.setToolTip(tr_text('Go to OUT'))
        self.btn_jump_out.clicked.connect(self._jump_to_out)
        controls_bar.addWidget(self.btn_jump_out)

        # Loop Toggle
        self.btn_loop = QPushButton()
        self.btn_loop.setIcon(create_vector_icon("loop", "#60a5fa", 18))
        self.btn_loop.setObjectName("btnTransport")
        self.btn_loop.setToolTip(tr_text('Loop the selected range'))
        self.btn_loop.clicked.connect(self._toggle_loop)
        controls_bar.addWidget(self.btn_loop)

        controls_bar.addSpacing(6)

        # Speed Selector
        self.combo_speed = QComboBox()
        self.combo_speed.setObjectName("comboSpeed")
        self.combo_speed.setToolTip(tr_text('Playback speed (0.5x–3.0x)'))
        speeds = [
            ("⚡ 0.5x", 0.5),
            ("⚡ 1.0x", 1.0),
            ("⚡ 1.5x", 1.5),
            ("⚡ 2.0x", 2.0),
            ("⚡ 2.5x", 2.5),
            ("⚡ 3.0x", 3.0),
        ]
        for text, rate in speeds:
            self.combo_speed.addItem(text, rate)
        self.combo_speed.setCurrentIndex(1)
        self.combo_speed.currentIndexChanged.connect(self._on_speed_changed)
        controls_bar.addWidget(self.combo_speed)

        controls_bar.addSpacing(6)

        # Duration Label
        self.lbl_clip_duration = QLabel(tr_text('Length: 0.00 s'))
        self.lbl_clip_duration.setObjectName("badgeDuration")
        controls_bar.addWidget(self.lbl_clip_duration)

        controls_bar.addStretch()

        self.btn_save_fragment = QPushButton(tr_text(' Download clip'))
        self.btn_save_fragment.setIcon(create_vector_icon("scissors", "#ffffff", 16))
        self.btn_save_fragment.setObjectName("btnSuccess")
        self.btn_save_fragment.setToolTip(tr_text('Save the selected range only'))
        self.btn_save_fragment.clicked.connect(self._save_fragment_action)
        controls_bar.addWidget(self.btn_save_fragment)

        trim_layout.addLayout(controls_bar)
        left_layout.addWidget(trim_box)
        splitter.addWidget(left_widget)

        # --- RIGHT COLUMN: MULTIPLE CUTS MANAGER & LOGS ---
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        cuts_frame = QFrame()
        cuts_frame.setObjectName("cutsFrame")
        cuts_layout = QVBoxLayout(cuts_frame)
        cuts_layout.setContentsMargins(10, 8, 10, 8)
        cuts_layout.setSpacing(6)

        cuts_header = QHBoxLayout()
        self.lbl_cuts_title = QLabel(tr_text('✂ Clips'))
        self.lbl_cuts_title.setObjectName("logTitle")
        cuts_header.addWidget(self.lbl_cuts_title)

        self.lbl_cuts_count = QLabel(tr_text('0 clips'))
        self.lbl_cuts_count.setObjectName("cutsBadge")
        cuts_header.addWidget(self.lbl_cuts_count)

        cuts_header.addStretch()

        self.btn_add_cut = QPushButton(tr_text('➕ Add (I–O)'))
        self.btn_add_cut.setObjectName("btnAccentSecondary")
        self.btn_add_cut.setToolTip(tr_text('Add the selected range to the list (A)'))
        self.btn_add_cut.clicked.connect(self._add_current_cut)
        cuts_header.addWidget(self.btn_add_cut)

        cuts_layout.addLayout(cuts_header)

        # Cuts List Widget with Checkboxes
        self.list_cuts = QListWidget()
        self.list_cuts.setObjectName("cutsList")
        self.list_cuts.itemClicked.connect(self._on_cut_item_clicked)
        self.list_cuts.currentItemChanged.connect(lambda cur, prev: self._on_cut_item_clicked(cur) if cur else None)
        self.list_cuts.viewport().installEventFilter(self)
        cuts_layout.addWidget(self.list_cuts, stretch=1)

        # Cuts toolbar
        cuts_toolbar = QHBoxLayout()
        cuts_toolbar.setSpacing(6)

        btn_select_all = QPushButton(tr_text('All'))
        btn_select_all.setObjectName("btnSecondary")
        btn_select_all.setToolTip(tr_text('Check or uncheck all clips'))
        btn_select_all.clicked.connect(self._toggle_select_all_cuts)
        cuts_toolbar.addWidget(btn_select_all)

        btn_deselect = QPushButton(tr_text('Deselect'))
        btn_deselect.setObjectName("btnSecondary")
        btn_deselect.setToolTip(tr_text('Deselect this clip to mark a new range'))
        btn_deselect.clicked.connect(self._deselect_cut)
        cuts_toolbar.addWidget(btn_deselect)

        btn_delete_cut = QPushButton(tr_text('🗑 Delete'))
        btn_delete_cut.setObjectName("btnSecondary")
        btn_delete_cut.setToolTip(tr_text('Delete the selected clip'))
        btn_delete_cut.clicked.connect(self._delete_selected_cut)
        cuts_toolbar.addWidget(btn_delete_cut)

        btn_clear_cuts = QPushButton(tr_text('Clear'))
        btn_clear_cuts.setObjectName("btnGhost")
        btn_clear_cuts.clicked.connect(self._clear_all_cuts)
        cuts_toolbar.addWidget(btn_clear_cuts)
        cuts_toolbar.addWidget(btn_clear_cuts)

        cuts_layout.addLayout(cuts_toolbar)

        # Batch Download Button
        self.btn_download_selected_cuts = QPushButton(tr_text('📥 Export checked clips'))
        self.btn_download_selected_cuts.setIcon(create_vector_icon("download", "#ffffff", 16))
        self.btn_download_selected_cuts.setObjectName("btnSuccess")
        self.btn_download_selected_cuts.setToolTip(tr_text('Export all checked clips as separate files'))
        self.btn_download_selected_cuts.clicked.connect(self._download_selected_cuts_action)
        cuts_layout.addWidget(self.btn_download_selected_cuts)

        right_layout.addWidget(cuts_frame, stretch=4)

        # BOX B: TERMINAL LOGS & SPEED
        log_frame = QFrame()
        log_frame.setObjectName("logFrame")
        log_layout = QVBoxLayout(log_frame)
        log_layout.setContentsMargins(10, 8, 10, 8)
        log_layout.setSpacing(6)

        log_header = QHBoxLayout()
        lbl_log_title = QLabel(tr_text('📟 Activity log'))
        lbl_log_title.setObjectName("logTitle")
        log_header.addWidget(lbl_log_title)
        log_header.addStretch()

        btn_clear_log = QPushButton(tr_text('Clear'))
        btn_clear_log.setObjectName("btnGhost")
        btn_clear_log.clicked.connect(self._clear_log)
        log_header.addWidget(btn_clear_log)
        log_layout.addLayout(log_header)

        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setObjectName("terminalLog")
        log_layout.addWidget(self.txt_log, stretch=1)

        speed_layout = QHBoxLayout()
        self.lbl_speed = QLabel(tr_text('⚡ Speed: 0.0 MB/s'))
        self.lbl_speed.setObjectName("monoTimeLabel")
        speed_layout.addWidget(self.lbl_speed)

        speed_layout.addStretch()

        self.lbl_percent = QLabel("0%")
        self.lbl_percent.setObjectName("accentText")
        speed_layout.addWidget(self.lbl_percent)
        log_layout.addLayout(speed_layout)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("customProgress")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        log_layout.addWidget(self.progress_bar)

        # Real Cache Stats Card
        cache_box = QFrame()
        cache_box.setObjectName("cacheBox")
        cache_layout = QHBoxLayout(cache_box)
        cache_layout.setContentsMargins(8, 4, 8, 4)
        cache_layout.setSpacing(6)

        self.lbl_cache_stats = QLabel(tr_text('⚡ Cache: 0.0 MB (0 files)'))
        self.lbl_cache_stats.setObjectName("cacheStatsLabel")
        cache_layout.addWidget(self.lbl_cache_stats)

        cache_layout.addStretch()

        btn_clear_cache = QPushButton(tr_text('🗑 Clear'))
        btn_clear_cache.setObjectName("btnDangerSmall")
        btn_clear_cache.setToolTip(tr_text('Clear the temporary cache (%TEMP%\\JCD_Temp_Cache)'))
        btn_clear_cache.clicked.connect(self._manual_clear_cache)
        cache_layout.addWidget(btn_clear_cache)

        log_layout.addWidget(cache_box)
        right_layout.addWidget(log_frame, stretch=5)

        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 7)
        splitter.setStretchFactor(1, 4)
        main_layout.addWidget(splitter, stretch=1)

        # =====================================================================
        # =====================================================================
        footer = QHBoxLayout()
        footer.setContentsMargins(4, 2, 4, 0)
        self.lbl_shortcuts_hint = QLabel(
            tr_text('💡 <b>Shortcuts:</b> &nbsp;← / → (1 frame) &nbsp;•&nbsp; <b>Shift + ← / →</b> (1 s) &nbsp;•&nbsp; <b>Ctrl+Shift + ← / →</b> (10 s) &nbsp;•&nbsp; <b>Space</b> (Play/Pause) &nbsp;•&nbsp; <b>I / O</b> (Mark range) &nbsp;•&nbsp; <b>A</b> (Add clip)')
        )
        self.lbl_shortcuts_hint.setObjectName("shortcutsHintBar")
        self.lbl_shortcuts_hint.setWordWrap(True)
        footer.addWidget(self.lbl_shortcuts_hint)
        main_layout.addLayout(footer)

        self._append_log(tr_text('[JCD Studio] Jumbo Cut Downloader is ready.'), "info")
        self._append_log(tr_text('[FFmpeg] Path: {0}', get_ffmpeg_path()), "info")
        if self.cookies_source and self.cookies_source != "none":
            self._append_log(tr_text('[Sign-in] Session: {0}', os.path.basename(self.cookies_source)), "info")

    def _setup_shortcuts(self):
        # Space: Play / Pause
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, self._toggle_playback)
        # I / O: Set In / Out markers
        QShortcut(QKeySequence(Qt.Key.Key_I), self, lambda: self.timeline_slider.set_in_point())
        QShortcut(QKeySequence(Qt.Key.Key_O), self, lambda: self.timeline_slider.set_out_point())
        # A: Add cut
        QShortcut(QKeySequence(Qt.Key.Key_A), self, self._add_current_cut)
        # Arrow Keys Timeline Scrubbing
        QShortcut(QKeySequence(Qt.Key.Key_Left), self, lambda: self._on_arrow_nudge(-1, shift=False, ctrl=False))
        QShortcut(QKeySequence(Qt.Key.Key_Right), self, lambda: self._on_arrow_nudge(1, shift=False, ctrl=False))
        QShortcut(QKeySequence("Shift+Left"), self, lambda: self._on_arrow_nudge(-1, shift=True, ctrl=False))
        QShortcut(QKeySequence("Shift+Right"), self, lambda: self._on_arrow_nudge(1, shift=True, ctrl=False))
        QShortcut(QKeySequence("Ctrl+Shift+Left"), self, lambda: self._on_arrow_nudge(-1, shift=True, ctrl=True))
        QShortcut(QKeySequence("Ctrl+Shift+Right"), self, lambda: self._on_arrow_nudge(1, shift=True, ctrl=True))

    def _on_arrow_nudge(self, direction: int, shift: bool = False, ctrl: bool = False):
        focused = QApplication.focusWidget()
        if isinstance(focused, (QLineEdit, QTextEdit)):
            return

        if ctrl and shift:
            step_sec = 10.0
        elif shift:
            step_sec = 1.0
        else:
            step_sec = 1.0 / max(1.0, self.video_fps)

        self.timeline_slider._step_timeline(direction * step_sec)

    def _apply_playback_rate(self):
        try:
            rate = self.combo_speed.currentData()
            if rate is not None:
                self.media_player.setPlaybackRate(float(rate))
        except Exception:
            pass

    def _on_speed_changed(self, index: int):
        self._apply_playback_rate()
        rate = self.combo_speed.currentData()
        if rate is not None:
            self._append_log(tr_text('[Player] Playback speed: {0}x', rate), "info")

    def _shorten_path(self, path: str, max_chars: int = 30) -> str:
        if len(path) <= max_chars:
            return path
        return "..." + path[-(max_chars - 3):]

    def _choose_folder(self):
        new_dir = QFileDialog.getExistingDirectory(self, tr_text('Choose a download folder'), self.download_folder)
        if new_dir:
            self.download_folder = new_dir
            self.cfg["download_folder"] = new_dir
            save_config(self.cfg)
            self.lbl_folder_path.setText(self._shorten_path(new_dir))
            self.lbl_folder_path.setToolTip(new_dir)
            self._append_log(tr_text('[Settings] Download folder: {0}', new_dir), "info")

    def _open_folder(self):
        if os.path.exists(self.download_folder):
            if sys.platform == "win32":
                os.startfile(self.download_folder)
            else:
                subprocess.Popen(["xdg-open", self.download_folder])

    def _paste_clipboard(self):
        cb = QApplication.clipboard()
        text = cb.text().strip()
        if text:
            self._clear_all_cuts()
            if self.combo_url.lineEdit():
                self.combo_url.lineEdit().setText(text)
            self._start_cached_stream()

    def _on_url_text_edited(self, text: str):
        if self.list_cuts.count() > 0:
            self._clear_all_cuts()

    def _on_cookies_changed(self):
        val = self.combo_cookies.currentData()
        if val == "file":
            file_path, _ = QFileDialog.getOpenFileName(self, tr_text('Select cookies.txt'), "", "Text Files (*.txt);;All Files (*)")
            if file_path:
                self.cookies_source = file_path
                self.cfg["cookies_source"] = file_path
                save_config(self.cfg)
                self._append_log(tr_text('[Cookies] Loaded file: {0}', os.path.basename(file_path)), "info")
            else:
                self.combo_cookies.setCurrentIndex(0)
        else:
            self.cookies_source = val
            self.cfg["cookies_source"] = val
            save_config(self.cfg)
            if val == "none":
                self._append_log(tr_text('[Cookies] Using a public session without cookies.'), "info")
            else:
                b_name = self.combo_cookies.currentText()
                self._append_log(tr_text('[Cookies] Browser: {0}', b_name), "info")

    def _on_hist_limit_changed(self):
        val = self.combo_hist_limit.currentData()
        if val:
            self.max_history = int(val)
            self.cfg["max_history"] = self.max_history
            if len(self.url_history) > self.max_history:
                self.url_history = self.url_history[:self.max_history]
                self.cfg["url_history"] = self.url_history
                self._repopulate_history_combo()
            save_config(self.cfg)
            self._append_log(tr_text('[History] Link limit: {0}', self.max_history), "info")

    def _add_to_history(self, url: str, title: str = ""):
        if not url:
            return
        url = url.strip()
        if not title:
            title = url

        # Remove duplicate if exists
        self.url_history = [item for item in self.url_history if item.get("url") != url]
        self.url_history.insert(0, {"url": url, "title": title})

        if len(self.url_history) > self.max_history:
            self.url_history = self.url_history[:self.max_history]

        self.cfg["url_history"] = self.url_history
        save_config(self.cfg)
        self._repopulate_history_combo()

    def _repopulate_history_combo(self):
        self.combo_url.blockSignals(True)
        cur_text = ""
        if self.combo_url.lineEdit():
            cur_text = self.combo_url.lineEdit().text().strip()
        else:
            cur_text = self.combo_url.currentText().strip()

        self.combo_url.clear()
        for item in self.url_history:
            u = item.get("url", "")
            t = item.get("title", u)
            label = f"🎬 {t[:55]}..." if len(t) > 55 else f"🎬 {t}"
            self.combo_url.addItem(label, u)

        if cur_text:
            self.combo_url.setEditText(cur_text)
        else:
            self.combo_url.setCurrentIndex(-1)
            if self.combo_url.lineEdit():
                self.combo_url.lineEdit().clear()
        self.combo_url.blockSignals(False)

    def _on_history_item_selected(self, index: int):
        if index < 0 or index >= self.combo_url.count():
            return
        url = self.combo_url.itemData(index)
        if url:
            self._clear_all_cuts()
            if self.combo_url.lineEdit():
                self.combo_url.lineEdit().setText(url)
            self._start_cached_stream()

    def _get_active_url(self) -> str:
        # Priority 1: user-visible text in the line edit
        text = ""
        if self.combo_url.lineEdit():
            text = self.combo_url.lineEdit().text().strip()
        else:
            text = self.combo_url.currentText().strip()

        if not text:
            return ""

        # Priority 2: if text is a history title label (starts with 🎬), resolve it
        if text.startswith("🎬 "):
            data = self.combo_url.currentData()
            if data and str(data).strip():
                return str(data).strip()
            # Fallback search by title in url_history
            clean_label = text[2:].strip().rstrip(".")
            for item in self.url_history:
                t = item.get("title", "")
                if t and (clean_label in t or t.startswith(clean_label)):
                    return item.get("url", "").strip()

        # Priority 3: direct URL entered or pasted by the user
        return text

    def _update_cache_display(self):
        try:
            sz_str = get_cache_size_str()
            cnt = get_cache_file_count()
            self.lbl_cache_stats.setText(tr_text('⚡ Cache: {0} (files: {1})', sz_str, cnt))
        except Exception:
            pass

    def _manual_clear_cache(self):
        try:
            self.media_player.stop()
            self.media_player.setSource(QUrl())
        except Exception:
            pass
        clear_temp_cache()
        self.cached_video_path = ""
        self.is_cached_video = False
        self._update_cache_display()
        self._append_log(tr_text('[Cache] Temporary files cleared.'), "success")

    def _on_quality_changed(self):
        val = self.quality_combo.currentData()
        self.cfg["quality"] = val
        save_config(self.cfg)
        self._update_no_audio_state()

    def _on_no_audio_toggled(self, checked: bool):
        if self.quality_combo.currentData() != "mp3":
            self.cfg["no_audio"] = checked
            save_config(self.cfg)
            if checked:
                self._append_log(tr_text('[Settings] Audio disabled.'), "info")
            else:
                self._append_log(tr_text('[Settings] Audio enabled.'), "info")

    def _update_no_audio_state(self):
        val = self.quality_combo.currentData()
        if val == "mp3":
            self.chk_no_audio.blockSignals(True)
            self.chk_no_audio.setChecked(False)
            self.chk_no_audio.blockSignals(False)
            self.chk_no_audio.setEnabled(False)
            self.chk_no_audio.setToolTip(tr_text('Unavailable in audio-only mode (MP3)'))
        else:
            self.chk_no_audio.setEnabled(True)
            self.chk_no_audio.blockSignals(True)
            self.chk_no_audio.setChecked(self.cfg.get("no_audio", False))
            self.chk_no_audio.blockSignals(False)
            self.chk_no_audio.setToolTip(tr_text('Save the video without its audio track'))

    # --- IN-PLACE DUAL UPDATE WORKERS (Zero new windows!) ---
    def _start_update_ytdlp(self):
        if self.update_ytdlp_worker and self.update_ytdlp_worker.isRunning():
            return
        self.btn_update_ytdlp.setEnabled(False)
        self.btn_update_ytdlp.setText(" ⟳ yt-dlp...")
        self.update_ytdlp_worker = UpdateYtDlpWorker()
        self.update_ytdlp_worker.progress_signal.connect(self._on_ytdlp_update_progress)
        self.update_ytdlp_worker.finished_signal.connect(self._on_ytdlp_update_finished)
        self.update_ytdlp_worker.start()

    def _on_ytdlp_update_progress(self, percent: int, status: str):
        self.btn_update_ytdlp.setText(f" ⟳ {percent}%")
        self._append_log(tr_text('[yt-dlp update] {0}', status), "info")

    def _on_ytdlp_update_finished(self, success: bool, message: str):
        self.btn_update_ytdlp.setEnabled(True)
        if success:
            self.btn_update_ytdlp.setText(" ✓ yt-dlp")
            self._append_log(tr_text('[Update] {0}', message), "success")
        else:
            self.btn_update_ytdlp.setText(tr_text(' ✗ Error'))
            self._append_log(tr_text('[Update] {0}', message), "error")
        QTimer.singleShot(3500, lambda: self.btn_update_ytdlp.setText(" yt-dlp"))

    def _start_update_deno(self):
        if self.update_deno_worker and self.update_deno_worker.isRunning():
            return
        self.btn_update_deno.setEnabled(False)
        self.btn_update_deno.setText(" ⟳ Deno...")
        self.update_deno_worker = UpdateDenoWorker()
        self.update_deno_worker.progress_signal.connect(self._on_deno_update_progress)
        self.update_deno_worker.finished_signal.connect(self._on_deno_update_finished)
        self.update_deno_worker.start()

    def _on_deno_update_progress(self, percent: int, status: str):
        self.btn_update_deno.setText(f" ⟳ {percent}%")
        self._append_log(tr_text('[Deno update] {0}', status), "info")

    def _on_deno_update_finished(self, success: bool, message: str):
        self.btn_update_deno.setEnabled(True)
        if success:
            self.btn_update_deno.setText(" ✓ Deno")
            self._append_log(tr_text('[Update] {0}', message), "success")
        else:
            self.btn_update_deno.setText(tr_text(' ✗ Error'))
            self._append_log(tr_text('[Update] {0}', message), "error")
        QTimer.singleShot(3500, lambda: self.btn_update_deno.setText(" Deno"))

    # --- TIMELINE ZOOM ACTIONS (Icon-only) ---
    def _on_zoom_io_clicked(self):
        self.timeline_slider.zoom_to_io()
        self._append_log(tr_text('[Zoom] Showing the IN–OUT range.'), "info")

    def _on_zoom_full_clicked(self):
        self.timeline_slider.reset_zoom()
        self._append_log(tr_text('[Zoom] Showing the full video.'), "info")

    # --- CUTS LIST MANAGER LOGIC ---
    def _save_active_cut_state(self):
        """Persists the current timeline IN/OUT markers to the actively selected cut item."""
        if self.active_cut_item and not self._is_switching_cuts:
            in_sec = self.timeline_slider.in_sec
            out_sec = self.timeline_slider.out_sec
            dur = max(0.0, out_sec - in_sec)
            self.active_cut_item.setData(Qt.ItemDataRole.UserRole, (in_sec, out_sec))
            cur_row = self.list_cuts.row(self.active_cut_item)
            if cur_row >= 0:
                self.active_cut_item.setText(tr_text('#{0}  {1} ➜ {2}  ({3:.2f} s)', cur_row + 1, sec_to_timecode(in_sec), sec_to_timecode(out_sec), dur))

    def _update_current_selected_cut(self):
        """Called dynamically on marker drag/step to keep the active cut in sync and remembered."""
        if self._is_switching_cuts or not self.active_cut_item:
            return
        in_sec = self.timeline_slider.in_sec
        out_sec = self.timeline_slider.out_sec
        dur = max(0.0, out_sec - in_sec)
        self.active_cut_item.setData(Qt.ItemDataRole.UserRole, (in_sec, out_sec))
        cur_row = self.list_cuts.row(self.active_cut_item)
        if cur_row >= 0:
            self.active_cut_item.setText(tr_text('#{0}  {1} ➜ {2}  ({3:.2f} s)', cur_row + 1, sec_to_timecode(in_sec), sec_to_timecode(out_sec), dur))
        self._sync_cuts_to_slider()

    def _add_current_cut(self):
        in_sec = self.timeline_slider.in_sec
        out_sec = self.timeline_slider.out_sec
        if out_sec <= in_sec + 0.05:
            QMessageBox.warning(self, tr_text('Invalid clip'), tr_text('OUT must be after IN.'))
            return

        # Save previous cut if any before adding a new one
        self._save_active_cut_state()

        cut_num = self.list_cuts.count() + 1
        dur = out_sec - in_sec
        t_in = sec_to_timecode(in_sec)
        t_out = sec_to_timecode(out_sec)

        item = QListWidgetItem(tr_text('#{0}  {1} ➜ {2}  ({3:.2f} s)', cut_num, t_in, t_out, dur))
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Checked)
        item.setData(Qt.ItemDataRole.UserRole, (in_sec, out_sec))
        self.list_cuts.addItem(item)

        # Clear active editing cut so user can freely seek to next scene without modifying this cut
        self._is_switching_cuts = True
        try:
            self.list_cuts.clearSelection()
            self.list_cuts.setCurrentItem(None)
            self.active_cut_item = None
            if hasattr(self, 'lbl_cuts_title'):
                self.lbl_cuts_title.setText(tr_text('✂ Clips'))
        finally:
            self._is_switching_cuts = False

        self._sync_cuts_to_slider()
        self._append_log(tr_text('[Clip #{0}] Added {1} ➜ {2} ({3:.2f} s)', cut_num, t_in, t_out, dur), "success")

    def _on_cut_item_clicked(self, item: QListWidgetItem):
        if not item:
            self.active_cut_item = None
            if hasattr(self, 'lbl_cuts_title'):
                self.lbl_cuts_title.setText(tr_text('✂ Clips'))
            return

        # Save changes to the previously active cut before switching to this one
        if self.active_cut_item and self.active_cut_item != item and not self._is_switching_cuts:
            self._save_active_cut_state()

        data = item.data(Qt.ItemDataRole.UserRole)
        if data:
            s_in, s_out = data
            self._is_switching_cuts = True
            try:
                self.active_cut_item = item
                row = self.list_cuts.row(item)
                if hasattr(self, 'lbl_cuts_title'):
                    self.lbl_cuts_title.setText(tr_text('✂ Clips (#{0})', row + 1))
                self.timeline_slider.set_in_out_points(s_in, s_out)
                self.media_player.setPosition(int(round(s_in * 1000)))
            finally:
                self._is_switching_cuts = False

    def _deselect_cut(self):
        if self.active_cut_item and not self._is_switching_cuts:
            self._save_active_cut_state()
        self.active_cut_item = None
        if hasattr(self, 'lbl_cuts_title'):
            self.lbl_cuts_title.setText(tr_text('✂ Clips'))
        self.list_cuts.clearSelection()
        self.list_cuts.setCurrentItem(None)
        self._append_log(tr_text('[Clips] Selection cleared. Mark a new range with I and O.'), "info")

    def _delete_selected_cut(self):
        cur_row = self.list_cuts.currentRow()
        if cur_row >= 0:
            self.list_cuts.takeItem(cur_row)
            self.active_cut_item = self.list_cuts.currentItem()
            if self.active_cut_item:
                row = self.list_cuts.row(self.active_cut_item)
                if hasattr(self, 'lbl_cuts_title'):
                    self.lbl_cuts_title.setText(tr_text('✂ Clips (#{0})', row + 1))
            else:
                if hasattr(self, 'lbl_cuts_title'):
                    self.lbl_cuts_title.setText(tr_text('✂ Clips'))
            self._renumber_cuts()
            self._sync_cuts_to_slider()

    def _clear_all_cuts(self):
        self.active_cut_item = None
        if hasattr(self, 'lbl_cuts_title'):
            self.lbl_cuts_title.setText(tr_text('✂ Clips'))
        self.list_cuts.clear()
        self._sync_cuts_to_slider()
        self._append_log(tr_text('[Clips] List cleared.'), "info")

    def eventFilter(self, source, event):
        if hasattr(self, 'list_cuts') and source == self.list_cuts.viewport():
            if event.type() == QEvent.Type.MouseButtonPress:
                item = self.list_cuts.itemAt(event.pos())
                if not item:
                    self._deselect_cut()
        return super().eventFilter(source, event)

    def _toggle_select_all_cuts(self):
        all_checked = all(self.list_cuts.item(i).checkState() == Qt.CheckState.Checked for i in range(self.list_cuts.count()))
        new_state = Qt.CheckState.Unchecked if all_checked else Qt.CheckState.Checked
        for i in range(self.list_cuts.count()):
            self.list_cuts.item(i).setCheckState(new_state)

    def _renumber_cuts(self):
        for i in range(self.list_cuts.count()):
            item = self.list_cuts.item(i)
            data = item.data(Qt.ItemDataRole.UserRole)
            if data:
                s_in, s_out = data
                dur = s_out - s_in
                item.setText(tr_text('#{0}  {1} ➜ {2}  ({3:.2f} s)', i + 1, sec_to_timecode(s_in), sec_to_timecode(s_out), dur))
        self.lbl_cuts_count.setText(tr_text('Clips: {0}', self.list_cuts.count()))

    def _sync_cuts_to_slider(self):
        cuts = []
        for i in range(self.list_cuts.count()):
            data = self.list_cuts.item(i).data(Qt.ItemDataRole.UserRole)
            if data:
                cuts.append(data)
        self.timeline_slider.set_cuts(cuts)
        cnt = self.list_cuts.count()
        self.lbl_cuts_count.setText(tr_text('Clips: {0}', cnt))

    def _download_selected_cuts_action(self):
        checked_cuts = []
        for i in range(self.list_cuts.count()):
            item = self.list_cuts.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                data = item.data(Qt.ItemDataRole.UserRole)
                if data:
                    checked_cuts.append((i + 1, data[0], data[1]))

        if not checked_cuts:
            QMessageBox.information(self, tr_text('No clips checked'), tr_text('Check the clips to export.'))
            return

        source_file = self.cached_video_path if self.is_cached_video else self.current_video_path
        if source_file and os.path.exists(source_file):
            # Batch cut using FFmpeg from local/cache
            self.btn_download_selected_cuts.setEnabled(False)
            self.btn_download_selected_cuts.setText(tr_text(' Exporting…'))
            no_audio = self.chk_no_audio.isChecked() and (self.quality_combo.currentData() != "mp3")

            self.batch_trim_worker = BatchTrimWorker(source_file, checked_cuts, self.download_folder, no_audio=no_audio)
            self.batch_trim_worker.log_signal.connect(self._append_log)
            self.batch_trim_worker.progress_signal.connect(self._on_batch_trim_progress)
            self.batch_trim_worker.finished_signal.connect(self._on_batch_trim_finished)
            self.batch_trim_worker.error_signal.connect(self._on_batch_trim_error)
            self.batch_trim_worker.start()
        else:
            QMessageBox.information(
                self, 
                tr_text('Video required'),
                tr_text('Cache the video or download it first to export multiple clips.')
            )

    def _on_batch_trim_progress(self, current: int, total: int):
        pct = int((current / total) * 100)
        self.progress_bar.setValue(pct)
        self.lbl_percent.setText(f"{current}/{total}")

    def _on_batch_trim_finished(self, saved_files: list):
        self.btn_download_selected_cuts.setEnabled(True)
        self.btn_download_selected_cuts.setText(tr_text('📥 Export checked clips'))
        self.progress_bar.setValue(100)
        self.lbl_percent.setText(tr_text('100% Done'))
        QMessageBox.information(
            self,
            tr_text('Clips saved'),
            tr_text('Saved {0} clips to:\n\n{1}', len(saved_files), self.download_folder)
        )

    def _on_batch_trim_error(self, err: str):
        self.btn_download_selected_cuts.setEnabled(True)
        self.btn_download_selected_cuts.setText(tr_text('📥 Export checked clips'))
        QMessageBox.critical(self, tr_text('Batch export failed'), err)

    # --- WORKFLOW 1: DIRECT ONLINE STREAM ---
    def _start_direct_stream(self):
        url = self._get_active_url()
        if not url:
            QMessageBox.information(self, tr_text('Link required'), tr_text('Paste a video link or select one from history.'))
            return

        self._clear_all_cuts()

        if self.stream_worker and self.stream_worker.isRunning():
            return

        self.btn_online_direct.setEnabled(False)
        self.btn_online_direct.setText(tr_text(' Streaming…'))
        self.lbl_percent.setText(tr_text('Connecting…'))

        self._append_log(tr_text('[Stream] Opening video…'), "info")

        self.stream_worker = StreamInfoWorker(url, self.cookies_source)
        self.stream_worker.log_signal.connect(self._append_log)
        self.stream_worker.stream_ready.connect(self._on_direct_stream_ready)
        self.stream_worker.error_signal.connect(self._on_direct_stream_error)
        self.stream_worker.start()

    def _on_direct_stream_ready(self, stream_url: str, meta: dict):
        self.btn_online_direct.setEnabled(True)
        self.btn_online_direct.setText(tr_text(' Stream'))
        self.lbl_percent.setText(tr_text('Streaming'))

        self.is_online_stream = True
        self.is_cached_video = False
        self.current_online_url = meta.get("webpage_url", self._get_active_url())
        self.current_video_path = ""
        self.video_fps = meta.get("fps", 30.0)

        title = meta.get("title", tr_text('Online stream'))
        self._add_to_history(self.current_online_url, title)

        self.lbl_video_info.setText(tr_text('🌐 Streaming • FPS: {0:.2f}', self.video_fps))

        self.media_player.setSource(QUrl(stream_url))
        self._apply_playback_rate()
        self.media_player.pause()

        dur = meta.get("duration", 0.0)
        if dur > 0:
            self.timeline_slider.set_duration(dur, self.video_fps)

        self._append_log(tr_text('[Player] Ready to stream: {0}', title[:40]), "success")
        self._update_cache_display()

    def _on_direct_stream_error(self, err: str):
        self.btn_online_direct.setEnabled(True)
        self.btn_online_direct.setText(tr_text(' Stream'))
        self.lbl_percent.setText(tr_text('Error'))
        QMessageBox.critical(self, tr_text('Streaming error'), tr_text('Could not open the stream:\n\n{0}', err))

    # --- WORKFLOW 2: FAST TEMP CACHE ---
    def _start_cached_stream(self):
        url = self._get_active_url()
        if not url:
            QMessageBox.information(self, tr_text('Link required'), tr_text('Paste a video link or select one from history.'))
            return

        self._clear_all_cuts()
        self.current_loading_url = url

        self.btn_stream.setEnabled(False)
        self.btn_stream.setText(tr_text(' Caching…'))
        self.progress_bar.setValue(0)
        self.lbl_percent.setText("0%")

        cache_dir = get_cache_dir()
        self._append_log(tr_text('[Cache] Downloading to {0}…', cache_dir), "info")

        quality = self.quality_combo.currentData()
        self.download_worker = DownloadWorker(url, quality, cache_dir, self.cookies_source)
        self.download_worker.progress_signal.connect(self._on_download_progress)
        self.download_worker.log_signal.connect(self._append_log)
        self.download_worker.finished_signal.connect(self._on_cache_finished)
        self.download_worker.error_signal.connect(self._on_cache_error)
        self.download_worker.start()

    def _on_cache_finished(self, file_path: str):
        self.btn_stream.setEnabled(True)
        self.btn_stream.setText(tr_text(' Cache'))
        self.lbl_percent.setText(tr_text('Done'))
        self.progress_bar.setValue(100)
        self._load_cached_file(file_path)

    def _on_cache_error(self, err_msg: str):
        self.btn_stream.setEnabled(True)
        self.btn_stream.setText(tr_text(' Cache'))
        self.lbl_percent.setText(tr_text('Cache error'))
        QMessageBox.critical(self, tr_text('Caching failed'), tr_text('Could not cache the video:\n\n{0}', err_msg))

    def _load_cached_file(self, file_path: str):
        if not os.path.exists(file_path):
            return
        self.is_cached_video = True
        self.is_online_stream = False
        self.cached_video_path = file_path
        self.current_video_path = file_path
        self.video_fps = get_video_fps(file_path)

        filename = os.path.basename(file_path)
        title_guess = os.path.splitext(filename)[0]
        url = self.current_loading_url or self._get_active_url()
        self._add_to_history(url, title_guess)

        size_str = get_cache_size_str()
        self.lbl_video_info.setText(tr_text('⚡ Cached ({0}) • FPS: {1:.2f}', size_str, self.video_fps))

        self.media_player.setSource(QUrl.fromLocalFile(file_path))
        self._apply_playback_rate()
        self.media_player.pause()
        self._append_log(tr_text('[Cache] Video ready: {0} ({1})', filename[:45], size_str), "success")
        self._append_log(tr_text('[Info] Temporary files are removed when you exit.'), "info")
        self._update_cache_display()

    # --- WORKFLOW 3: FULL DOWNLOAD ---
    def _start_full_download(self):
        url = self._get_active_url()
        if not url and not self.cached_video_path:
            QMessageBox.information(self, tr_text('Link required'), tr_text('Paste a video link or select one from history.'))
            return

        no_audio = self.chk_no_audio.isChecked() and (self.quality_combo.currentData() != "mp3")

        # Instant copy/remux from temp cache
        if self.is_cached_video and self.cached_video_path and os.path.exists(self.cached_video_path):
            filename = os.path.basename(self.cached_video_path)
            if no_audio:
                stem, ext = os.path.splitext(filename)
                filename = f"{stem}_no_audio{ext}"

            dest_path = os.path.join(self.download_folder, filename)
            if os.path.exists(dest_path):
                base, ext = os.path.splitext(filename)
                cnt = 1
                while os.path.exists(os.path.join(self.download_folder, f"{base}_{cnt}{ext}")):
                    cnt += 1
                dest_path = os.path.join(self.download_folder, f"{base}_{cnt}{ext}")

            try:
                if no_audio:
                    ffmpeg_bin = get_ffmpeg_path()
                    cmd = [ffmpeg_bin, "-y", "-i", self.cached_video_path, "-c:v", "copy", "-an", dest_path]
                    subprocess.run(cmd, check=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                    self._append_log(tr_text('[Save] Saved cached video without audio: {0}', dest_path), "success")
                else:
                    shutil.copy2(self.cached_video_path, dest_path)
                    self._append_log(tr_text('[Save] Copied cached video to {0}', dest_path), "success")

                self.lbl_percent.setText(tr_text('100% Done'))
                self.progress_bar.setValue(100)
                self._load_local_file(dest_path)
                QMessageBox.information(
                    self, 
                    tr_text('Download complete'),
                    tr_text('Saved video {0}to:\n\n{1}\n\nThe player is now using the saved file.', tr_text('(no audio) ') if no_audio else '', dest_path)
                )
                return
            except Exception as e:
                self._append_log(tr_text('[Copy] {0}. Switching to a regular download…', e), "warning")

        if self.download_worker and self.download_worker.isRunning():
            QMessageBox.warning(self, tr_text('Download in progress'), tr_text('A file is already downloading.'))
            return

        quality = self.quality_combo.currentData()
        self.current_loading_url = url
        self.btn_download_full.setEnabled(False)
        self.btn_download_full.setText(tr_text(' Downloading…'))
        self.progress_bar.setValue(0)
        self.lbl_percent.setText("0%")

        self.download_worker = DownloadWorker(
            url=url, 
            quality=quality, 
            output_folder=self.download_folder, 
            cookies_source=self.cookies_source,
            no_audio=no_audio
        )
        self.download_worker.progress_signal.connect(self._on_download_progress)
        self.download_worker.log_signal.connect(self._append_log)
        self.download_worker.finished_signal.connect(self._on_full_download_finished)
        self.download_worker.error_signal.connect(self._on_download_error)
        self.download_worker.start()

    def _on_download_progress(self, percent: float, speed_text: str, eta_text: str):
        self.progress_bar.setValue(int(percent))
        self.lbl_percent.setText(f"{percent:.1f}% ({eta_text})")
        self.lbl_speed.setText(tr_text('⚡ Speed: {0}', speed_text))

    def _on_full_download_finished(self, file_path: str):
        self.btn_download_full.setEnabled(True)
        self.btn_download_full.setText(tr_text(' Download video'))
        self.lbl_percent.setText(tr_text('100% Done'))
        self.progress_bar.setValue(100)
        self._load_local_file(file_path)
        url = self.current_loading_url or self._get_active_url()
        self._add_to_history(url, os.path.splitext(os.path.basename(file_path))[0])

    def _on_download_error(self, err_msg: str):
        self.btn_download_full.setEnabled(True)
        self.btn_download_full.setText(tr_text(' Download video'))
        self.btn_save_fragment.setEnabled(True)
        self.btn_save_fragment.setText(tr_text(' Download clip'))
        self.lbl_percent.setText(tr_text('Error'))
        QMessageBox.critical(self, tr_text('Download error'), tr_text('Could not download the video:\n\n{0}', err_msg))

    def _load_local_file(self, file_path: str):
        if not os.path.exists(file_path):
            return
        self.is_cached_video = False
        self.is_online_stream = False
        self.cached_video_path = ""
        self.current_video_path = file_path
        self.video_fps = get_video_fps(file_path)

        filename = os.path.basename(file_path)
        self.lbl_video_info.setText(f"▶ {filename[:40]} • FPS: {self.video_fps:.2f}")

        self.media_player.setSource(QUrl.fromLocalFile(file_path))
        self._apply_playback_rate()
        self.media_player.pause()
        self._append_log(tr_text('[Player] Opened {0} (FPS: {1:.2f})', filename, self.video_fps), "success")
        self._update_cache_display()

    # --- WORKFLOW 4: SELECTIVE SINGLE FRAGMENT DOWNLOAD ---
    def _save_fragment_action(self):
        in_sec = self.timeline_slider.in_sec
        out_sec = self.timeline_slider.out_sec

        if out_sec <= in_sec:
            QMessageBox.warning(self, tr_text('Invalid range'), tr_text('OUT must be later than IN.'))
            return

        no_audio = self.chk_no_audio.isChecked() and (self.quality_combo.currentData() != "mp3")

        source_file = self.cached_video_path if self.is_cached_video else self.current_video_path
        if source_file and os.path.exists(source_file):
            base, ext = os.path.splitext(os.path.basename(source_file))
            audio_tag = "_no_audio" if no_audio else ""
            out_filename = f"{base}_clip_{int(in_sec)}s_{int(out_sec)}s{audio_tag}{clip_extension(ext)}"
            save_path = os.path.join(self.download_folder, out_filename)

            if os.path.exists(save_path):
                stem, ext2 = os.path.splitext(out_filename)
                cnt = 1
                while os.path.exists(os.path.join(self.download_folder, f"{stem}_{cnt}{ext2}")):
                    cnt += 1
                save_path = os.path.join(self.download_folder, f"{stem}_{cnt}{ext2}")

            self.btn_save_fragment.setEnabled(False)
            self.btn_save_fragment.setText(tr_text(' Cutting…'))
            audio_note = tr_text(' (NO AUDIO)') if no_audio else ""
            self._append_log(tr_text('[FFmpeg] Cutting clip{0} from {1:.2f} s to {2:.2f} s…', audio_note, in_sec, out_sec), "info")

            self.trim_worker = TrimWorker(source_file, save_path, in_sec, out_sec, no_audio=no_audio)
            self.trim_worker.log_signal.connect(self._append_log)
            self.trim_worker.finished_signal.connect(self._on_local_trim_finished)
            self.trim_worker.error_signal.connect(self._on_local_trim_error)
            self.trim_worker.start()
            return

        url = self._get_active_url()
        if url:
            quality = self.quality_combo.currentData()
            self.btn_save_fragment.setEnabled(False)
            self.btn_save_fragment.setText(tr_text(' Downloading clip…'))
            self.progress_bar.setValue(0)
            self.lbl_percent.setText(tr_text('Fetching…'))

            self.download_worker = DownloadWorker(
                url=url,
                quality=quality,
                output_folder=self.download_folder,
                cookies_source=self.cookies_source,
                section_start=in_sec,
                section_end=out_sec,
                no_audio=no_audio
            )
            self.download_worker.progress_signal.connect(self._on_download_progress)
            self.download_worker.log_signal.connect(self._append_log)
            self.download_worker.finished_signal.connect(self._on_fragment_download_finished)
            self.download_worker.error_signal.connect(self._on_download_error)
            self.download_worker.start()
        else:
            QMessageBox.information(self, tr_text('No video'), tr_text('Open a video or paste a link first.'))

    def _on_fragment_download_finished(self, file_path: str):
        self.btn_save_fragment.setEnabled(True)
        self.btn_save_fragment.setText(tr_text(' Download clip'))
        self.lbl_percent.setText(tr_text('Clip downloaded'))
        self.progress_bar.setValue(100)
        QMessageBox.information(
            self,
            tr_text('Clip downloaded'),
            tr_text('Saved the selected range to:\n\n{0}', file_path)
        )

    def _on_local_trim_finished(self, out_file: str):
        self.btn_save_fragment.setEnabled(True)
        self.btn_save_fragment.setText(tr_text(' Download clip'))
        self.lbl_percent.setText(tr_text('100% Done'))
        self.progress_bar.setValue(100)
        QMessageBox.information(
            self, 
            tr_text('Clip exported'),
            tr_text('Clip saved to:\n\n{0}', out_file)
        )

    def _on_local_trim_error(self, err_msg: str):
        self.btn_save_fragment.setEnabled(True)
        self.btn_save_fragment.setText(tr_text(' Download clip'))
        self.lbl_percent.setText(tr_text('Error'))
        QMessageBox.critical(self, tr_text('Export error'), tr_text('Could not export the clip:\n\n{0}', err_msg))

    # --- TRANSPORT & PLAYBACK LOGIC ---
    def _jump_to_in(self):
        self.media_player.setPosition(int(round(self.timeline_slider.in_sec * 1000)))
        self.timeline_slider.set_active_handle('in')
        self._update_time_display()

    def _jump_to_out(self):
        self.media_player.setPosition(int(round(self.timeline_slider.out_sec * 1000)))
        self.timeline_slider.set_active_handle('out')
        self._update_time_display()

    def _stop_playback(self):
        self.media_player.pause()
        self.btn_play.setIcon(create_vector_icon("play", "#ffffff", 20))
        self._jump_to_in()

    def _toggle_playback(self):
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
            self.btn_play.setIcon(create_vector_icon("play", "#ffffff", 20))
        else:
            cur_sec = self.media_player.position() / 1000.0
            if self.is_looping and cur_sec >= self.timeline_slider.out_sec - (0.5 / self.video_fps):
                self.media_player.setPosition(int(round(self.timeline_slider.in_sec * 1000)))
            self._apply_playback_rate()
            self.media_player.play()
            self.btn_play.setIcon(create_vector_icon("pause", "#ffffff", 20))

    def _toggle_loop(self):
        self.is_looping = not self.is_looping
        if self.is_looping:
            self.btn_loop.setIcon(create_vector_icon("loop", "#38bdf8", 18))
            self.btn_loop.setStyleSheet("background-color: rgba(56, 189, 248, 0.25); border: 1px solid #38bdf8;")
            self._append_log(tr_text('[Loop] Repeating the IN–OUT range.'), "info")
        else:
            self.btn_loop.setIcon(create_vector_icon("loop", "#60a5fa", 18))
            self.btn_loop.setStyleSheet("")
            self._append_log(tr_text('[Loop] Disabled.'), "info")

    def _on_player_position_changed(self, position_ms: int):
        pos_sec = position_ms / 1000.0
        is_playing = (self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState)
        is_dragging = (self.timeline_slider.dragging is not None)

        if self._scrub_target is not None:
            return
        if self.is_looping and is_playing and not is_dragging:
            if pos_sec >= self.timeline_slider.out_sec - (0.5 / self.video_fps):
                self.media_player.setPosition(int(round(self.timeline_slider.in_sec * 1000)))
                return

        self.timeline_slider.set_current_position(pos_sec)
        self._update_time_display()

    def _on_player_duration_changed(self, duration_ms: int):
        if duration_ms > 0:
            duration_sec = duration_ms / 1000.0
            self.timeline_slider.set_duration(duration_sec, self.video_fps)
            self._update_time_display()

    def _on_seek_requested(self, sec: float):
        player = self.media_player
        ms = round(sec * 1000)
        if self.timeline_slider.dragging and player.source().isLocalFile() and player.hasVideo():
            if self._scrub_target is None:
                self._resume_after_drag = player.isPlaying()
                if self._resume_after_drag:
                    player.pause()
            # Seeking to duration itself can clear the final frame.
            self._scrub_target = min(ms, max(0, player.duration() - round(500 / max(1, self.video_fps))))
            self.timeline_slider.set_current_position(sec)
            if not self._seek_timer.isActive():
                self._send_scrub()
        else:
            player.setPosition(ms)
        self._update_time_display()

    def _send_scrub(self):
        # Keep just the latest request. A new seek cancels decoding in Qt.
        if self._scrub_target is None or self._scrub_target == self._scrub_sent:
            return
        self._scrub_sent = self._scrub_target
        if self.media_player.position() == self._scrub_sent:
            return
        self._seek_timer.start(800)  # recover if a frame is never delivered
        self.media_player.setPosition(self._scrub_sent)

    def _preview_ready(self, frame):
        if self._scrub_sent is not None and frame.isValid():
            self._seek_timer.start(16)

    def _reset_scrub(self):
        self._seek_timer.stop()
        self._scrub_target = self._scrub_sent = None
        self._resume_after_drag = False

    def _finish_scrub(self):
        if self._scrub_target is None:
            return
        target, sent, resume = self._scrub_target, self._scrub_sent, self._resume_after_drag
        self._reset_scrub()
        if target != sent:
            self.media_player.setPosition(target)
        if resume:
            self.media_player.play()

    def _toggle_display_mode(self):
        if self.display_mode == "sec":
            self.display_mode = "frame"
            self.btn_toggle_mode.setText(tr_text('⏱ Frames'))
        else:
            self.display_mode = "sec"
            self.btn_toggle_mode.setText(tr_text('⏱ 00:00.000 (sec)'))
        self._update_time_display()

    def _format_time(self, sec: float) -> str:
        if self.display_mode == "frame":
            frame = round(sec * self.video_fps)
            return f"#{frame}"
        return sec_to_timecode(sec)

    def _update_time_display(self):
        cur = self.timeline_slider.current_sec
        tot = self.timeline_slider.total_duration
        in_s = self.timeline_slider.in_sec
        out_s = self.timeline_slider.out_sec
        dur = max(0.0, out_s - in_s)

        self.lbl_current_time.setText(f"{self._format_time(cur)} / {self._format_time(tot)}")
        self.lbl_marker_in.setText(f"IN: {self._format_time(in_s)}")
        self.lbl_marker_out.setText(f"OUT: {self._format_time(out_s)}")

        if self.display_mode == "frame":
            frames = round(dur * self.video_fps)
            self.lbl_clip_duration.setText(tr_text('Length: {0} frames', frames))
        else:
            self.lbl_clip_duration.setText(tr_text('Length: {0:.2f} s', dur))

    def _on_in_changed(self, sec: float, frame: int):
        self._update_time_display()
        self._update_current_selected_cut()

    def _on_out_changed(self, sec: float, frame: int):
        self._update_time_display()
        self._update_current_selected_cut()

    def _clear_log(self):
        self.txt_log.clear()

    def _append_log(self, message: str, level: str = "info"):
        time_str = QTime.currentTime().toString("hh:mm:ss")
        if level == "error":
            color = "#f43f5e"
        elif level == "warning":
            color = "#fbbf24"
        elif level == "success":
            color = "#34d399"
        else:
            color = "#94a3b8"

        html = f"<span style='color: #64748b;'>[{time_str}]</span> <span style='color: {color};'>{message}</span>"
        self.txt_log.append(html)
        self.txt_log.verticalScrollBar().setValue(self.txt_log.verticalScrollBar().maximum())

    def _apply_dark_theme(self):
        qss = """
        QMainWindow {
            background-color: #0b0f19;
        }
        QWidget {
            color: #e2e8f0;
            font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
            font-size: 13px;
        }

        #logoBox {
            background: transparent;
            border: none;
            padding: 0px 4px;
        }
        #logoText {
            font-size: 16px;
            font-weight: 800;
            color: #ffffff;
            letter-spacing: 1.5px;
        }

        #heroBar {
            background-color: #0f172a;
            border: 1px solid #1e293b;
            border-radius: 10px;
        }
        #folderBox, #cacheBox {
            background-color: #0f172a;
            border: 1px solid #1e293b;
            border-radius: 8px;
        }
        #folderPathLabel {
            font-family: 'Consolas', monospace;
            color: #38bdf8;
            font-size: 11px;
        }
        #mutedLabel {
            color: #64748b;
            font-size: 12px;
        }
        #cacheStatsLabel {
            font-family: 'Consolas', monospace;
            color: #34d399;
            font-size: 11px;
            font-weight: bold;
        }

        #urlInput {
            background-color: #090b10;
            border: 1px solid #334155;
            border-radius: 6px;
            padding: 5px 10px;
            color: #ffffff;
            font-size: 13px;
        }
        #urlInput:focus {
            border: 1px solid #38bdf8;
        }

        QComboBox QAbstractItemView, QMenu, QToolTip, QMessageBox {
            background-color: #1e293b;
            color: #f1f5f9;
            border: 1px solid #475569;
            selection-background-color: #1d4ed8;
            selection-color: #ffffff;
        }
        QComboBox QAbstractItemView::item:selected, QMenu::item:selected {
            background-color: #1d4ed8;
            color: #ffffff;
        }
        QMessageBox QPushButton {
            background-color: #334155;
            padding: 6px 14px;
        }
        QMessageBox QPushButton:hover { background-color: #1d4ed8; }

        #qualityCombo {
            background-color: #1e293b;
            border: 1px solid #334155;
            border-radius: 6px;
            padding: 4px 8px;
            color: #ffffff;
            font-size: 12px;
            font-weight: bold;
        }

        QPushButton {
            border-radius: 6px;
            padding: 5px 12px;
            font-weight: 600;
            font-size: 12px;
        }
        #btnSecondary {
            background-color: #1e293b;
            border: 1px solid #334155;
            color: #e2e8f0;
        }
        #btnSecondary:hover {
            background-color: #334155;
            border-color: #64748b;
        }
        #btnAccentSecondary {
            background-color: #1e3a8a;
            border: 1px solid #2563eb;
            color: #93c5fd;
        }
        #btnAccentSecondary:hover {
            background-color: #2563eb;
            color: #ffffff;
        }
        #btnOnlineGreen {
            background-color: #059669;
            border: 1px solid #10b981;
            color: #ffffff;
            font-weight: bold;
        }
        #btnOnlineGreen:hover {
            background-color: #10b981;
        }
        #btnStream {
            background-color: #0891b2;
            border: 1px solid #06b6d4;
            color: #ffffff;
            font-weight: bold;
        }
        #btnStream:hover {
            background-color: #06b6d4;
        }
        #btnSuccess {
            background-color: #10b981;
            color: #ffffff;
            border: none;
            font-size: 12px;
            font-weight: bold;
            padding: 6px 14px;
        }
        #btnSuccess:hover {
            background-color: #059669;
        }
        #btnUpdate {
            background-color: #1e293b;
            border: 1px solid #3b82f6;
            color: #38bdf8;
            font-size: 11px;
            font-weight: bold;
            padding: 4px 10px;
        }
        #btnUpdate:hover {
            background-color: #1e3a8a;
            color: #ffffff;
        }
        #btnGhost {
            background-color: transparent;
            border: 1px solid #334155;
            color: #94a3b8;
            padding: 2px 8px;
            font-size: 11px;
        }
        #btnGhost:hover {
            background-color: #1e293b;
            color: #ffffff;
        }
        #btnDangerSmall {
            background-color: #451a1a;
            border: 1px solid #f43f5e;
            color: #fda4af;
            padding: 2px 8px;
            font-size: 11px;
        }
        #btnDangerSmall:hover {
            background-color: #f43f5e;
            color: #ffffff;
        }
        #btnZoomIcon {
            background-color: #1e293b;
            border: 1px solid #334155;
            border-radius: 5px;
            padding: 4px;
            min-width: 28px;
            max-width: 28px;
            min-height: 24px;
            max-height: 24px;
        }
        #btnZoomIcon:hover {
            background-color: #334155;
            border-color: #38bdf8;
        }

        #btnTransport {
            background-color: #18202f;
            border: 1px solid #2a354c;
            border-radius: 6px;
            padding: 4px 8px;
        }
        #btnTransport:hover {
            background-color: #243047;
            border-color: #3b82f6;
        }
        #btnPlayPrimary {
            background-color: #2563eb;
            border: none;
            border-radius: 8px;
            padding: 4px 14px;
        }
        #btnPlayPrimary:hover {
            background-color: #1d4ed8;
        }

        #videoFrame {
            background-color: #000000;
            border: 1px solid #1e293b;
            border-radius: 12px;
        }
        #trimBox, #cutsFrame, #logFrame {
            background-color: #0f172a;
            border: 1px solid #1e293b;
            border-radius: 12px;
        }
        #cutsBadge {
            background-color: #1e3a8a;
            color: #93c5fd;
            font-family: 'Consolas', monospace;
            font-size: 11px;
            font-weight: bold;
            border-radius: 4px;
            padding: 2px 6px;
        }
        #cutsList {
            background-color: #090b10;
            border: 1px solid #1e293b;
            border-radius: 8px;
            color: #e2e8f0;
            font-family: 'Consolas', monospace;
            font-size: 12px;
            padding: 4px;
        }
        #cutsList::item {
            padding: 6px 8px;
            border-radius: 5px;
            margin-bottom: 2px;
        }
        #cutsList::item:selected {
            background-color: #1e3a8a;
            color: #ffffff;
            border: 1px solid #3b82f6;
        }
        #cutsList::item:hover {
            background-color: #18202f;
        }

        #videoBadge {
            background-color: rgba(8, 145, 178, 0.85);
            border: 1px solid #22d3ee;
            border-radius: 6px;
            padding: 3px 8px;
            color: #ffffff;
            font-weight: bold;
            font-size: 11px;
        }
        #badgeButton {
            background-color: rgba(0, 0, 0, 0.7);
            border: 1px solid #334155;
            border-radius: 6px;
            padding: 3px 8px;
            color: #e2e8f0;
            font-size: 11px;
            font-family: 'Consolas', monospace;
        }
        #markerInBadge {
            background-color: rgba(16, 185, 129, 0.85);
            color: #ffffff;
            font-family: 'Consolas', monospace;
            font-weight: bold;
            font-size: 12px;
            border-radius: 6px;
            padding: 3px 8px;
        }
        #markerOutBadge {
            background-color: rgba(244, 63, 94, 0.85);
            color: #ffffff;
            font-family: 'Consolas', monospace;
            font-weight: bold;
            font-size: 12px;
            border-radius: 6px;
            padding: 3px 8px;
        }

        #logTitle {
            font-size: 13px;
            font-weight: bold;
            color: #f1f5f9;
        }
        #terminalLog {
            background-color: #090b10;
            border: 1px solid #1e293b;
            border-radius: 8px;
            font-family: 'Consolas', monospace;
            font-size: 11px;
        }
        #monoTimeLabel {
            font-family: 'Consolas', monospace;
            color: #94a3b8;
            font-size: 12px;
        }
        #badgeDuration {
            font-family: 'Consolas', monospace;
            color: #60a5fa;
            background-color: rgba(59, 130, 246, 0.15);
            border: 1px solid rgba(59, 130, 246, 0.3);
            border-radius: 6px;
            padding: 3px 8px;
            font-size: 11px;
            font-weight: bold;
        }
        #accentText {
            color: #38bdf8;
            font-family: 'Consolas', monospace;
            font-weight: bold;
            font-size: 12px;
        }
        #shortcutsHintBar {
            background-color: #0b0f19;
            border: 1px solid #1e293b;
            border-radius: 6px;
            padding: 4px 10px;
            color: #94a3b8;
            font-size: 11px;
        }
        #comboSpeed {
            background-color: #1e293b;
            border: 1px solid #3b82f6;
            border-radius: 6px;
            padding: 2px 6px;
            color: #ffffff;
            font-size: 11px;
            font-weight: bold;
            min-width: 72px;
        }
        #comboSpeed:hover {
            background-color: #2e3d55;
            border-color: #60a5fa;
        }
        #comboSpeed::drop-down {
            border: none;
            width: 14px;
        }

        QCheckBox#chkNoAudio {
            color: #cbd5e1;
            font-size: 12px;
            font-weight: 500;
            spacing: 5px;
            padding: 3px 6px;
        }
        QCheckBox#chkNoAudio:hover {
            color: #ffffff;
        }
        QCheckBox#chkNoAudio:disabled {
            color: #475569;
        }

        #customProgress {
            border: none;
            background-color: #1e293b;
            border-radius: 4px;
            height: 6px;
        }
        #customProgress::chunk {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563eb, stop:1 #06b6d4);
            border-radius: 4px;
        }
        """
        self.setStyleSheet(qss)


def main():
    app = QApplication(sys.argv)
    # Windows can otherwise draw native popup backgrounds in the system theme.
    app.setStyle("Fusion")
    from PyQt6.QtGui import QPalette, QColor
    palette = app.palette()
    role = QPalette.ColorRole
    for key, color in {
        role.Window: "#0f172a", role.WindowText: "#f1f5f9",
        role.Base: "#1e293b", role.AlternateBase: "#263449",
        role.Text: "#f1f5f9", role.Button: "#334155", role.ButtonText: "#ffffff",
        role.Highlight: "#1d4ed8", role.HighlightedText: "#ffffff",
        role.ToolTipBase: "#1e293b", role.ToolTipText: "#ffffff",
        role.PlaceholderText: "#94a3b8",
    }.items():
        palette.setColor(key, QColor(color))
    app.setPalette(palette)
    localization.set_language(app, localization.preferred_language())
    app.main_window = MainWindow()
    app.main_window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
