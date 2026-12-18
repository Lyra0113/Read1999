"""自绘文字控件：自动换行、描边（透明背景也看得清）、点击单词、拖动选词组。"""
import re
from PySide6.QtCore import Qt, QPointF, QRectF, Signal, QSize
from PySide6.QtGui import QPainter, QPainterPath, QPen, QColor, QFont, QFontMetricsF
from PySide6.QtWidgets import QWidget

CJK = re.compile(r"[　-鿿＀-￯]")


def tokenize(text):
    """英文按单词（带后面的空格）切，中文按单字切。返回 [(文字, 后面有没有空格, 是不是单词)]。"""
    out = []
    for m in re.finditer(r"\S+|\s+", text):
        piece = m.group()
        if piece.isspace():
            if out:
                out[-1] = (out[-1][0], True, out[-1][2])
            continue
        if CJK.search(piece):
            buf = ""
            for ch in piece:
                if CJK.match(ch):
                    if buf:
                        out.append((buf, False, False))
                        buf = ""
                    out.append((ch, False, False))
                else:
                    buf += ch
            if buf:
                out.append((buf, False, False))
        else:
            # 把 "word—word" 这种破折号连接拆开
            parts = re.split(r"(—)", piece)
            for p in parts:
                if p:
                    out.append((p, False, bool(re.search(r"[A-Za-z]", p))))
    return out


class TextView(QWidget):
    wordClicked = Signal(int, QPointF)          # 单词序号, 全局坐标
    rangeSelected = Signal(int, int, QPointF)   # 起止序号（含）, 全局坐标

    def __init__(self, interactive=False, parent=None):
        super().__init__(parent)
        self.interactive = interactive
        self.tokens = []
        self.font_ = QFont()
        self.color = QColor("#211c20")
        self.outline = None
        self.accent = QColor("#c54e12")
        self.line_spacing = 1.35
        self._layout = []       # [(rect, token_index)]
        self._height = 0
        self._hover = -1
        self._press = -1
        self._sel = None
        self.setMouseTracking(interactive)
        if interactive:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    # ---- 外观 ----
    def setStyle(self, font, color, outline=None, line_spacing=None):
        self.font_, self.color, self.outline = font, QColor(color), (QColor(outline) if outline else None)
        if line_spacing:
            self.line_spacing = line_spacing
        self._relayout()

    def setText(self, text):
        self.tokens = tokenize(text or "")
        self._sel = None
        self._hover = -1
        self._relayout()

    def words(self):
        return [t[0] for t in self.tokens]

    # ---- 排版 ----
    def _relayout(self):
        self._height = self._compute(self.width() or 600, store=True)
        self.updateGeometry()
        self.update()

    def _compute(self, width, store=False):
        fm = QFontMetricsF(self.font_)
        space = fm.horizontalAdvance(" ")
        lh = fm.height() * self.line_spacing
        x, y = 0.0, 0.0
        layout = []
        for i, (txt, sp, _) in enumerate(self.tokens):
            w = fm.horizontalAdvance(txt)
            if x > 0 and x + w > width:
                x, y = 0.0, y + lh
            layout.append((QRectF(x, y, w, fm.height()), i))
            x += w + (space if sp else 0)
        if store:
            self._layout = layout
        return int(y + (lh if self.tokens else 0) + 4)

    def heightForWidth(self, w):
        return self._compute(w)

    def hasHeightForWidth(self):
        return True

    def sizeHint(self):
        return QSize(400, max(self._height, 10))

    def resizeEvent(self, e):
        self._relayout()

    # ---- 绘制 ----
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        fm = QFontMetricsF(self.font_)
        sel = self._sel_range()
        for rect, i in self._layout:
            txt = self.tokens[i][0]
            active = (i == self._hover) or (sel and sel[0] <= i <= sel[1])
            color = self.accent if active and self.interactive else self.color
            base = QPointF(rect.x(), rect.y() + fm.ascent())
            if self.outline is not None:
                path = QPainterPath()
                path.addText(base, self.font_, txt)
                pen = QPen(self.outline, max(2.0, self.font_.pointSizeF() / 6))
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                p.strokePath(path, pen)
                p.fillPath(path, color)
            else:
                p.setFont(self.font_)
                p.setPen(color)
                p.drawText(base, txt)
            if active and self.interactive:
                p.fillRect(QRectF(rect.x(), rect.bottom() - 1, rect.width(), 2), self.accent)

    # ---- 鼠标 ----
    def _hit(self, pos):
        for rect, i in self._layout:
            if rect.adjusted(-3, -2, 3, 2).contains(pos):
                return i
        return -1

    def _sel_range(self):
        if not self._sel:
            return None
        a, b = self._sel
        return (min(a, b), max(a, b))

    def mouseMoveEvent(self, e):
        if not self.interactive:
            return super().mouseMoveEvent(e)
        if e.buttons() and self._press < 0:
            return super().mouseMoveEvent(e)
        i = self._hit(e.position())
        if self._press >= 0 and i >= 0:
            self._sel = (self._press, i)
        if i != self._hover:
            self._hover = i
        self.update()

    def leaveEvent(self, e):
        self._hover = -1
        self.update()

    def mousePressEvent(self, e):
        if self.interactive and e.button() == Qt.MouseButton.LeftButton:
            self._press = self._hit(e.position())
            self._sel = None
            if self._press < 0:
                e.ignore()        # 点在空白处：交给小窗，用来拖动
                return
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        if not self.interactive or e.button() != Qt.MouseButton.LeftButton or self._press < 0:
            self._press = -1
            return super().mouseReleaseEvent(e)
        i = self._hit(e.position())
        start, self._press = self._press, -1
        g = e.globalPosition()
        if start >= 0 and i >= 0 and i != start:
            a, b = min(start, i), max(start, i)
            self._sel = (a, b)
            self.rangeSelected.emit(a, b, g)
        elif i >= 0 and self.tokens[i][2]:
            self._sel = (i, i)
            self.wordClicked.emit(i, g)
        self.update()

    def clearSelection(self):
        self._sel = None
        self.update()
