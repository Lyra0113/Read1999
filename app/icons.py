"""自己画的小图标（不依赖图片文件）。"""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QIcon, QPixmap, QPainter, QPainterPath, QPen, QColor


def speaker_icon(color="#5e4e8c", size=40):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 24.0
    body = QPainterPath()
    body.moveTo(3 * s, 9 * s)
    body.lineTo(7 * s, 9 * s)
    body.lineTo(12 * s, 4.5 * s)
    body.lineTo(12 * s, 19.5 * s)
    body.lineTo(7 * s, 15 * s)
    body.lineTo(3 * s, 15 * s)
    body.closeSubpath()
    p.fillPath(body, QColor(color))
    pen = QPen(QColor(color), 1.9 * s)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawArc(QRectF(10 * s, 8 * s, 8 * s, 8 * s), -50 * 16, 100 * 16)
    p.drawArc(QRectF(9 * s, 4.5 * s, 13 * s, 15 * s), -55 * 16, 110 * 16)
    p.end()
    return QIcon(pm)


def pin_icon(color="#a49cba", locked=False, size=40):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 24.0
    pen = QPen(QColor(color), 2 * s)
    p.setPen(pen)
    # 一把小锁
    p.drawRoundedRect(QRectF(5 * s, 11 * s, 14 * s, 10 * s), 2 * s, 2 * s)
    arc = QPainterPath()
    if locked:
        arc.moveTo(8 * s, 11 * s)
        arc.lineTo(8 * s, 7.5 * s)
        arc.arcTo(QRectF(8 * s, 3 * s, 8 * s, 9 * s), 180, -180)
        arc.lineTo(16 * s, 11 * s)
    else:
        arc.moveTo(8 * s, 11 * s)
        arc.lineTo(8 * s, 7.5 * s)
        arc.arcTo(QRectF(8 * s, 3 * s, 8 * s, 9 * s), 180, -180)
        arc.lineTo(16 * s, 8 * s)
    p.drawPath(arc)
    if locked:
        p.fillRect(QRectF(11 * s, 14.5 * s, 2 * s, 3.5 * s), QColor(color))
    p.end()
    return QIcon(pm)


def ui_image(name):
    """给样式表用的小图（下拉箭头、勾），画好后存成 png，返回路径（用 / 分隔）。"""
    import os
    from config import DATA
    import theme as T
    d = os.path.join(DATA, "ui")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, name + ".png")
    if not os.path.exists(path):
        pm = QPixmap(32, 32)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(T.PURPLE if name == "arrow" else "white"), 4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        path_ = QPainterPath()
        if name == "arrow":
            path_.moveTo(8, 12); path_.lineTo(16, 20); path_.lineTo(24, 12)
        else:
            path_.moveTo(7, 17); path_.lineTo(13, 23); path_.lineTo(25, 9)
        p.drawPath(path_)
        p.end()
        pm.save(path)
    return path.replace("\\", "/")
