from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QPen, QBrush, QPainterPath

def create_vector_icon(name: str, color_hex: str = "#e2e8f0", size: int = 24) -> QIcon:
    """
    Programmatically paints a vector QIcon using QPainter.
    100% independent of system fonts or external image files!
    """
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    color = QColor(color_hex)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(color))

    cx = size / 2.0
    cy = size / 2.0
    s = size * 0.38

    if name == "play":
        path = QPainterPath()
        path.moveTo(cx - s * 0.6, cy - s)
        path.lineTo(cx - s * 0.6, cy + s)
        path.lineTo(cx + s * 1.0, cy)
        path.closeSubpath()
        painter.drawPath(path)

    elif name == "pause":
        w = max(2.5, s * 0.45)
        painter.drawRoundedRect(QRectF(cx - s * 0.8, cy - s, w, s * 2), 1, 1)
        painter.drawRoundedRect(QRectF(cx + s * 0.8 - w, cy - s, w, s * 2), 1, 1)

    elif name == "stop":
        painter.drawRoundedRect(QRectF(cx - s * 0.75, cy - s * 0.75, s * 1.5, s * 1.5), 2, 2)

    elif name == "step_left":
        path = QPainterPath()
        path.moveTo(cx + s * 0.7, cy - s * 0.8)
        path.lineTo(cx + s * 0.7, cy + s * 0.8)
        path.lineTo(cx - s * 0.8, cy)
        path.closeSubpath()
        painter.drawPath(path)

    elif name == "step_right":
        path = QPainterPath()
        path.moveTo(cx - s * 0.7, cy - s * 0.8)
        path.lineTo(cx - s * 0.7, cy + s * 0.8)
        path.lineTo(cx + s * 0.8, cy)
        path.closeSubpath()
        painter.drawPath(path)

    elif name == "jump_in":
        painter.drawRoundedRect(QRectF(cx - s * 0.95, cy - s * 0.85, max(2.0, s * 0.35), s * 1.7), 1, 1)
        path = QPainterPath()
        path.moveTo(cx + s * 0.9, cy - s * 0.85)
        path.lineTo(cx + s * 0.9, cy + s * 0.85)
        path.lineTo(cx - s * 0.2, cy)
        path.closeSubpath()
        painter.drawPath(path)

    elif name == "jump_out":
        path = QPainterPath()
        path.moveTo(cx - s * 0.9, cy - s * 0.85)
        path.lineTo(cx - s * 0.9, cy + s * 0.85)
        path.lineTo(cx + s * 0.2, cy)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawRoundedRect(QRectF(cx + s * 0.6, cy - s * 0.85, max(2.0, s * 0.35), s * 1.7), 1, 1)

    elif name == "loop":
        pen = QPen(color, max(2.0, s * 0.28))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        bbox = QRectF(cx - s * 0.85, cy - s * 0.85, s * 1.7, s * 1.7)
        painter.drawArc(bbox, 30 * 16, 130 * 16)
        painter.drawArc(bbox, 210 * 16, 130 * 16)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        p1 = QPainterPath()
        p1.moveTo(cx - s * 0.85, cy - s * 0.2)
        p1.lineTo(cx - s * 0.2, cy - s * 0.6)
        p1.lineTo(cx - s * 0.8, cy - s * 0.95)
        p1.closeSubpath()
        painter.drawPath(p1)

        p2 = QPainterPath()
        p2.moveTo(cx + s * 0.85, cy + s * 0.2)
        p2.lineTo(cx + s * 0.2, cy + s * 0.6)
        p2.lineTo(cx + s * 0.8, cy + s * 0.95)
        p2.closeSubpath()
        painter.drawPath(p2)

    elif name == "refresh":
        pen = QPen(color, max(2.0, s * 0.28))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        bbox = QRectF(cx - s * 0.8, cy - s * 0.8, s * 1.6, s * 1.6)
        painter.drawArc(bbox, 40 * 16, 270 * 16)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        p = QPainterPath()
        p.moveTo(cx + s * 0.3, cy - s * 0.85)
        p.lineTo(cx + s * 0.85, cy - s * 0.45)
        p.lineTo(cx + s * 0.1, cy - s * 0.3)
        p.closeSubpath()
        painter.drawPath(p)

    elif name == "scissors":
        pen = QPen(color, 1.8)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(cx - s * 0.9, cy - s * 0.75, s * 0.7, s * 0.7))
        painter.drawEllipse(QRectF(cx - s * 0.9, cy + s * 0.05, s * 0.7, s * 0.7))
        painter.drawLine(QPointF(cx - s * 0.3, cy - s * 0.4), QPointF(cx + s * 0.9, cy + s * 0.7))
        painter.drawLine(QPointF(cx - s * 0.3, cy + s * 0.4), QPointF(cx + s * 0.9, cy - s * 0.7))

    elif name == "globe":
        pen = QPen(color, 1.8)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(cx - s * 0.8, cy - s * 0.8, s * 1.6, s * 1.6))
        painter.drawLine(QPointF(cx - s * 0.8, cy), QPointF(cx + s * 0.8, cy))
        painter.drawEllipse(QRectF(cx - s * 0.4, cy - s * 0.8, s * 0.8, s * 1.6))

    elif name == "bolt":
        path = QPainterPath()
        path.moveTo(cx + s * 0.2, cy - s * 0.9)
        path.lineTo(cx - s * 0.6, cy + s * 0.1)
        path.lineTo(cx, cy + s * 0.1)
        path.lineTo(cx - s * 0.2, cy + s * 0.9)
        path.lineTo(cx + s * 0.6, cy - s * 0.1)
        path.lineTo(cx, cy - s * 0.1)
        path.closeSubpath()
        painter.drawPath(path)

    elif name == "download":
        pen = QPen(color, 2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(cx, cy - s * 0.8), QPointF(cx, cy + s * 0.35))
        painter.drawLine(QPointF(cx - s * 0.8, cy + s * 0.85), QPointF(cx + s * 0.8, cy + s * 0.85))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        p = QPainterPath()
        p.moveTo(cx - s * 0.6, cy + s * 0.15)
        p.lineTo(cx + s * 0.6, cy + s * 0.15)
        p.lineTo(cx, cy + s * 0.75)
        p.closeSubpath()
        painter.drawPath(p)

    elif name == "trash":
        pen = QPen(color, 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(cx - s * 0.55, cy - s * 0.35, s * 1.1, s * 1.2), 2, 2)
        painter.drawLine(QPointF(cx - s * 0.8, cy - s * 0.35), QPointF(cx + s * 0.8, cy - s * 0.35))
        painter.drawLine(QPointF(cx - s * 0.3, cy - s * 0.65), QPointF(cx + s * 0.3, cy - s * 0.65))

    elif name == "clock":
        pen = QPen(color, 1.8)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(cx - s * 0.8, cy - s * 0.8, s * 1.6, s * 1.6))
        painter.drawLine(QPointF(cx, cy - s * 0.5), QPointF(cx, cy))
        painter.drawLine(QPointF(cx, cy), QPointF(cx + s * 0.4, cy))

    elif name == "speed":
        pen = QPen(color, 1.8)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(cx - s * 0.85, cy - s * 0.85, s * 1.7, s * 1.7), 210 * 16, -240 * 16)
        painter.drawLine(QPointF(cx, cy), QPointF(cx + s * 0.5, cy - s * 0.3))

    elif name == "zoom_in":
        # Magnifying glass with plus (+)
        pen = QPen(color, 1.8)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(cx - s * 0.85, cy - s * 0.85, s * 1.2, s * 1.2))
        painter.drawLine(QPointF(cx + s * 0.1, cy + s * 0.1), QPointF(cx + s * 0.85, cy + s * 0.85))
        # Plus inside
        painter.drawLine(QPointF(cx - s * 0.25, cy - s * 0.55), QPointF(cx - s * 0.25, cy - s * 0.05))
        painter.drawLine(QPointF(cx - s * 0.5, cy - s * 0.3), QPointF(cx, cy - s * 0.3))

    elif name == "zoom_out":
        # Magnifying glass with minus (-)
        pen = QPen(color, 1.8)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(cx - s * 0.85, cy - s * 0.85, s * 1.2, s * 1.2))
        painter.drawLine(QPointF(cx + s * 0.1, cy + s * 0.1), QPointF(cx + s * 0.85, cy + s * 0.85))
        # Minus inside
        painter.drawLine(QPointF(cx - s * 0.5, cy - s * 0.3), QPointF(cx, cy - s * 0.3))

    elif name == "target":
        # Bullseye target (Focus on selection)
        pen = QPen(color, 1.6)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(cx - s * 0.85, cy - s * 0.85, s * 1.7, s * 1.7))
        painter.drawEllipse(QRectF(cx - s * 0.4, cy - s * 0.4, s * 0.8, s * 0.8))
        painter.drawLine(QPointF(cx, cy - s * 0.95), QPointF(cx, cy + s * 0.95))
        painter.drawLine(QPointF(cx - s * 0.95, cy), QPointF(cx + s * 0.95, cy))

    elif name == "plus":
        pen = QPen(color, 2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(cx, cy - s * 0.75), QPointF(cx, cy + s * 0.75))
        painter.drawLine(QPointF(cx - s * 0.75, cy), QPointF(cx + s * 0.75, cy))

    elif name == "check":
        pen = QPen(color, 2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(cx - s * 0.7, cy), QPointF(cx - s * 0.1, cy + s * 0.6))
        painter.drawLine(QPointF(cx - s * 0.1, cy + s * 0.6), QPointF(cx + s * 0.8, cy - s * 0.6))

    painter.end()
    return QIcon(pixmap)
