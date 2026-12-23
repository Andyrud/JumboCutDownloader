import math
from PyQt6.QtCore import Qt, QRectF, pyqtSignal, QPointF
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QLinearGradient, QFont, QPainterPath
from PyQt6.QtWidgets import QWidget

class TimelineSlider(QWidget):
    inChanged = pyqtSignal(float, int)        # seconds, frame
    outChanged = pyqtSignal(float, int)       # seconds, frame
    dragFinished = pyqtSignal()
    seekRequested = pyqtSignal(float)         # seconds
    activeHandleChanged = pyqtSignal(str)     # 'in', 'out', or 'playhead'
    addCutRequested = pyqtSignal()            # triggered on 'A' key press
    zoomChanged = pyqtSignal(bool)            # is_zoomed

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumHeight(66)

        self.total_duration = 0.0
        self.fps = 30.0
        self.in_sec = 0.0
        self.out_sec = 0.0
        self.current_sec = 0.0

        # Zoom view range
        self.view_start = 0.0
        self.view_end = 0.0

        self.active_handle = 'playhead'  # 'in', 'out', or 'playhead'
        self.dragging = None             # 'in', 'out', 'playhead', None
        self.margin = 16

        # Secondary cuts to display on the timeline as markers
        self.cuts = []  # list of (start_sec, end_sec)

    def set_duration(self, duration_sec: float, fps: float = 30.0):
        self.total_duration = max(0.1, duration_sec)
        self.fps = max(1.0, fps)
        self.view_start = 0.0
        self.view_end = self.total_duration
        self.in_sec = 0.0
        self.out_sec = self.total_duration
        self.current_sec = 0.0
        self.update()
        self._emit_markers()
        self.zoomChanged.emit(self.is_zoomed())

    def set_cuts(self, cuts: list):
        """Pass list of (start_sec, end_sec) to visualize on timeline."""
        self.cuts = cuts
        self.update()

    def set_current_position(self, current_sec: float):
        self.current_sec = max(0.0, min(self.total_duration, current_sec))
        self.update()

    def set_active_handle(self, which: str):
        if which in ('in', 'out', 'playhead'):
            self.active_handle = which
            self.activeHandleChanged.emit(which)
            self.setFocus()
            self.update()

    def set_in_point(self, sec: float = None):
        if sec is None:
            sec = self.current_sec
        frame = round(sec * self.fps)
        sec = frame / self.fps
        self.in_sec = max(0.0, min(self.out_sec - (1.0 / self.fps), sec))
        self.set_active_handle('in')
        self.inChanged.emit(self.in_sec, round(self.in_sec * self.fps))
        self.seekRequested.emit(self.in_sec)
        self.update()

    def set_out_point(self, sec: float = None):
        if sec is None:
            sec = self.current_sec
        frame = round(sec * self.fps)
        sec = frame / self.fps
        self.out_sec = min(self.total_duration, max(self.in_sec + (1.0 / self.fps), sec))
        self.set_active_handle('out')
        self.outChanged.emit(self.out_sec, round(self.out_sec * self.fps))
        self.seekRequested.emit(self.out_sec)
        self.update()

    def set_in_out_points(self, in_sec: float, out_sec: float):
        """Atomically set both IN and OUT points without clamping against stale markers."""
        in_sec = max(0.0, min(self.total_duration, float(in_sec)))
        out_sec = max(in_sec + (1.0 / self.fps), min(self.total_duration, float(out_sec)))
        self.in_sec = in_sec
        self.out_sec = out_sec
        self.current_sec = in_sec
        self.set_active_handle('in')
        self.inChanged.emit(self.in_sec, round(self.in_sec * self.fps))
        self.outChanged.emit(self.out_sec, round(self.out_sec * self.fps))
        self.seekRequested.emit(self.in_sec)
        self.update()

    def is_zoomed(self) -> bool:
        if self.total_duration <= 0:
            return False
        return (self.view_start > 0.01) or (self.view_end < self.total_duration - 0.01)

    def zoom_to_io(self):
        """Zooms timeline to fit current IN-OUT interval with 12% padding."""
        span = max(0.5, self.out_sec - self.in_sec)
        pad = max(0.5, span * 0.12)
        self.view_start = max(0.0, self.in_sec - pad)
        self.view_end = min(self.total_duration, self.out_sec + pad)
        self.update()
        self.zoomChanged.emit(self.is_zoomed())

    def reset_zoom(self):
        """Resets zoom so the entire video is visible (100%)."""
        self.view_start = 0.0
        self.view_end = self.total_duration
        self.update()
        self.zoomChanged.emit(self.is_zoomed())

    def _step_timeline(self, delta_sec: float):
        if self.active_handle == 'in':
            new_in = max(0.0, min(self.out_sec - (1.0 / self.fps), self.in_sec + delta_sec))
            self.in_sec = new_in
            self.inChanged.emit(self.in_sec, round(self.in_sec * self.fps))
            self.seekRequested.emit(self.in_sec)
        elif self.active_handle == 'out':
            new_out = min(self.total_duration, max(self.in_sec + (1.0 / self.fps), self.out_sec + delta_sec))
            self.out_sec = new_out
            self.outChanged.emit(self.out_sec, round(self.out_sec * self.fps))
            self.seekRequested.emit(self.out_sec)
        else:
            new_pos = max(0.0, min(self.total_duration, self.current_sec + delta_sec))
            self.current_sec = new_pos
            self.seekRequested.emit(new_pos)
        self.update()

    def nudge_active_marker(self, frames_delta: int):
        step_sec = frames_delta / self.fps
        self._step_timeline(step_sec)

    def _emit_markers(self):
        self.inChanged.emit(self.in_sec, round(self.in_sec * self.fps))
        self.outChanged.emit(self.out_sec, round(self.out_sec * self.fps))

    def _sec_to_x(self, sec: float) -> float:
        track_w = self.width() - 2 * self.margin
        visible_span = max(0.001, self.view_end - self.view_start)
        ratio = (sec - self.view_start) / visible_span
        return self.margin + ratio * track_w

    def _x_to_sec(self, x: float) -> float:
        track_w = self.width() - 2 * self.margin
        if track_w <= 0:
            return 0.0
        ratio = max(0.0, min(1.0, (x - self.margin) / track_w))
        visible_span = max(0.001, self.view_end - self.view_start)
        sec = self.view_start + ratio * visible_span
        frame = round(sec * self.fps)
        return frame / self.fps

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()

        track_y = 28.0
        track_h = 8.0
        track_w = w - 2 * self.margin

        # 0. Mini-map overview strip if zoomed in
        if self.is_zoomed() and self.total_duration > 0:
            mm_y = 4.0
            mm_h = 4.0
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#1e293b"))
            painter.drawRoundedRect(QRectF(self.margin, mm_y, track_w, mm_h), 2, 2)

            # Draw saved cuts on minimap
            for cs, ce in self.cuts:
                cx1 = self.margin + (cs / self.total_duration) * track_w
                cx2 = self.margin + (ce / self.total_duration) * track_w
                painter.setBrush(QColor("#3b82f6"))
                painter.drawRect(QRectF(cx1, mm_y, max(2.0, cx2 - cx1), mm_h))

            # Draw viewfinder window on minimap
            vx1 = self.margin + (self.view_start / self.total_duration) * track_w
            vx2 = self.margin + (self.view_end / self.total_duration) * track_w
            painter.setBrush(QColor(56, 189, 248, 60))
            painter.setPen(QPen(QColor("#38bdf8"), 1.2))
            painter.drawRoundedRect(QRectF(vx1, mm_y - 1, max(4.0, vx2 - vx1), mm_h + 2), 2, 2)

        x_in = self._sec_to_x(self.in_sec)
        x_out = self._sec_to_x(self.out_sec)
        x_play = self._sec_to_x(self.current_sec)

        # 1. Main Timeline Track Bar
        track_rect = QRectF(self.margin, track_y, track_w, track_h)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#1e293b"))
        painter.drawRoundedRect(track_rect, 4, 4)

        # Draw other saved cuts as muted segments on track
        for cs, ce in self.cuts:
            if cs != self.in_sec or ce != self.out_sec:
                cx1 = max(float(self.margin), min(float(w - self.margin), self._sec_to_x(cs)))
                cx2 = max(float(self.margin), min(float(w - self.margin), self._sec_to_x(ce)))
                if cx2 > cx1:
                    painter.setBrush(QColor(59, 130, 246, 90))
                    painter.drawRoundedRect(QRectF(cx1, track_y, cx2 - cx1, track_h), 2, 2)

        # 2. Highlighted Cut Range Bar for Active Cut
        clamped_in = max(float(self.margin), min(float(w - self.margin), x_in))
        clamped_out = max(float(self.margin), min(float(w - self.margin), x_out))
        if clamped_out > clamped_in:
            range_rect = QRectF(clamped_in, track_y, clamped_out - clamped_in, track_h)
            grad = QLinearGradient(clamped_in, track_y, clamped_out, track_y)
            grad.setColorAt(0.0, QColor("#10b981"))
            grad.setColorAt(0.5, QColor("#3b82f6"))
            grad.setColorAt(1.0, QColor("#f43f5e"))
            painter.setBrush(QBrush(grad))
            painter.drawRoundedRect(range_rect, 3, 3)

        # 3. Laser Hairlines for IN and OUT
        if self.margin <= x_in <= w - self.margin:
            painter.setPen(QPen(QColor("#34d399"), 2))
            painter.drawLine(QPointF(x_in, 21.0), QPointF(x_in, track_y + track_h + 2))

        if self.margin <= x_out <= w - self.margin:
            painter.setPen(QPen(QColor("#fb7185"), 2))
            painter.drawLine(QPointF(x_out, 21.0), QPointF(x_out, track_y + track_h + 2))

        # 4. TOP PINS (IN and OUT)
        font = QFont("Arial", 8, QFont.Weight.Bold)
        painter.setFont(font)
        pin_radius = 9.0

        # In Pin
        draw_in_x = max(float(self.margin), min(float(w - self.margin), x_in))
        pin_in_center = QPointF(draw_in_x, 12.0)
        if self.active_handle == 'in':
            painter.setPen(QPen(QColor("#ffffff"), 2.2))
            painter.setBrush(QColor("#10b981"))
            painter.drawEllipse(pin_in_center, pin_radius + 1.5, pin_radius + 1.5)
        else:
            painter.setPen(QPen(QColor("#ffffff"), 1.5))
            painter.setBrush(QColor("#10b981"))
            painter.drawEllipse(pin_in_center, pin_radius, pin_radius)

        painter.setPen(QColor("#ffffff"))
        painter.drawText(QRectF(draw_in_x - 8, 3, 16, 18), Qt.AlignmentFlag.AlignCenter, "I")

        # Out Pin
        draw_out_x = max(float(self.margin), min(float(w - self.margin), x_out))
        pin_out_center = QPointF(draw_out_x, 12.0)
        if self.active_handle == 'out':
            painter.setPen(QPen(QColor("#ffffff"), 2.2))
            painter.setBrush(QColor("#f43f5e"))
            painter.drawEllipse(pin_out_center, pin_radius + 1.5, pin_radius + 1.5)
        else:
            painter.setPen(QPen(QColor("#ffffff"), 1.5))
            painter.setBrush(QColor("#f43f5e"))
            painter.drawEllipse(pin_out_center, pin_radius, pin_radius)

        painter.setPen(QColor("#ffffff"))
        painter.drawText(QRectF(draw_out_x - 8, 3, 16, 18), Qt.AlignmentFlag.AlignCenter, "O")

        # 5. BOTTOM PLAYHEAD SCRUBBER
        if self.margin <= x_play <= w - self.margin:
            painter.setPen(QPen(QColor("#ffffff"), 2.0))
            painter.drawLine(QPointF(x_play, track_y - 2), QPointF(x_play, 42.0))

            play_center = QPointF(x_play, 51.0)
            if self.active_handle == 'playhead':
                painter.setPen(QPen(QColor("#38bdf8"), 2.2))
                painter.setBrush(QColor("#ffffff"))
                painter.drawEllipse(play_center, pin_radius + 1.5, pin_radius + 1.5)
            else:
                painter.setPen(QPen(QColor("#0f172a"), 1.5))
                painter.setBrush(QColor("#ffffff"))
                painter.drawEllipse(play_center, pin_radius, pin_radius)

            # Upward arrow inside playhead cap
            arrow = QPainterPath()
            arrow.moveTo(x_play, 47.5)
            arrow.lineTo(x_play - 4.2, 54.5)
            arrow.lineTo(x_play + 4.2, 54.5)
            arrow.closeSubpath()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#0f172a"))
            painter.drawPath(arrow)

    def mousePressEvent(self, event):
        x = event.position().x()
        y = event.position().y()
        x_in = self._sec_to_x(self.in_sec)
        x_out = self._sec_to_x(self.out_sec)
        x_play = self._sec_to_x(self.current_sec)
        radius = 14.0

        # ZONE 1: TOP ZONE (y <= 24.0) - Exclusively selects IN and OUT top pins!
        if y <= 24.0:
            if abs(x - x_in) <= radius:
                self.dragging = 'in'
                self.set_active_handle('in')
                return
            elif abs(x - x_out) <= radius:
                self.dragging = 'out'
                self.set_active_handle('out')
                return

        # ZONE 2: BOTTOM ZONE (y >= 38.0) - Exclusively selects PLAYHEAD bottom handle
        if y >= 38.0:
            self.dragging = 'playhead'
            self.set_active_handle('playhead')
            if abs(x - x_play) > radius:
                sec = self._x_to_sec(x)
                self.current_sec = sec
                self.seekRequested.emit(sec)
            self.update()
            return

        # ZONE 3: MIDDLE TRACK ZONE (24.0 < y < 38.0) - Direct timeline scrubbing
        self.dragging = 'playhead'
        self.set_active_handle('playhead')
        sec = self._x_to_sec(x)
        self.current_sec = sec
        self.seekRequested.emit(sec)
        self.update()

    def mouseMoveEvent(self, event):
        if not self.dragging:
            return
        x = event.position().x()
        sec = self._x_to_sec(x)

        if self.dragging == 'in':
            self.in_sec = max(0.0, min(self.out_sec - (1.0 / self.fps), sec))
            self.inChanged.emit(self.in_sec, round(self.in_sec * self.fps))
            self.seekRequested.emit(self.in_sec)
        elif self.dragging == 'out':
            self.out_sec = min(self.total_duration, max(self.in_sec + (1.0 / self.fps), sec))
            self.outChanged.emit(self.out_sec, round(self.out_sec * self.fps))
            self.seekRequested.emit(self.out_sec)
        elif self.dragging == 'playhead':
            self.current_sec = max(0.0, min(self.total_duration, sec))
            self.seekRequested.emit(self.current_sec)

        self.update()

    def mouseReleaseEvent(self, event):
        self.dragging = None
        self.dragFinished.emit()
        self.update()

    def keyPressEvent(self, event):
        key = event.key()
        modifiers = event.modifiers()

        is_ctrl = bool(modifiers & Qt.KeyboardModifier.ControlModifier)
        is_shift = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)

        if is_ctrl and is_shift:
            step_sec = 10.0
        elif is_shift:
            step_sec = 1.0
        else:
            step_sec = 1.0 / self.fps

        if key == Qt.Key.Key_Left:
            self._step_timeline(-step_sec)
            event.accept()
        elif key == Qt.Key.Key_Right:
            self._step_timeline(step_sec)
            event.accept()
        elif key in (Qt.Key.Key_I, Qt.Key.Key_BracketLeft):
            self.set_in_point()
            event.accept()
        elif key in (Qt.Key.Key_O, Qt.Key.Key_BracketRight):
            self.set_out_point()
            event.accept()
        elif key == Qt.Key.Key_A:
            self.addCutRequested.emit()
            event.accept()
        elif key == Qt.Key.Key_Space:
            event.ignore()
        else:
            super().keyPressEvent(event)
