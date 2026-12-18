"""游戏上方的翻译小窗 + 查词弹窗 + 框选窗口。"""
from PySide6.QtCore import Qt, QPoint, QRect, QPointF, Signal, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QGuiApplication, QCursor
from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
                               QFrame)

import theme as T
import winutil
from textview import TextView
from icons import speaker_icon, pin_icon, ui_image
from PySide6.QtCore import QSize

def hotkey_label(k):
    return {"MOUSE4": "鼠标侧键·后退", "MOUSE5": "鼠标侧键·前进", "`": "` 键（Esc 下面）"}.get(k.strip().upper(), k)


HEADER_BTN = f"""
QPushButton {{ background: transparent; border: 0; border-radius: 6px; color: {T.LAVENDER}; padding: 3px 6px;
    min-width: 0; font-size: 13px; }}
QPushButton:hover {{ color: white; background: rgba(94,78,140,.6); }}
QPushButton[on="true"] {{ background: {T.PURPLE}; color: white; }}
"""


class Overlay(QWidget):
    wordClicked = Signal(int, QPointF)
    rangeSelected = Signal(int, int, QPointF)
    action = Signal(str)                 # 菜单/按钮动作

    def __init__(self, cfg):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.cfg = cfg
        self.effective_theme = "paper"
        self._drag = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 标题栏
        self.header = QFrame()
        self.header.setFixedHeight(34)
        self.header.setStyleSheet("QFrame { background: rgba(19,9,45,220); }" + HEADER_BTN)
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(12, 0, 6, 0)
        hl.setSpacing(0)
        title = QLabel("Read 1999")
        title.setStyleSheet(f"color: {T.PAPER}; font-family: 'Noto Serif', Georgia, serif; font-size: 14px; background: transparent;")
        self.status = QLabel("")
        self._status_qss = f"color: {T.LAVENDER}; font-size: 12px; background: transparent; padding-left: 10px;"
        self.status.setStyleSheet(self._status_qss)
        hl.addWidget(title)
        hl.addWidget(self.status, 1)
        self.btn_auto = self._btn("自动", "toggle_auto", "自动翻译开/关（F9）")
        self.btn_once = self._btn("翻译", "translate", "立刻翻译一次（F8）")
        self.btn_region = self._btn("框选", "select_region", "重新框选游戏对话框的位置")
        self.btn_theme = self._btn("外观", "theme_menu", "切换白底/透明/自动")
        self.btn_book = self._btn("单词本", "open_book", "单词本、复习、翻译历史")
        self.btn_set = self._btn("设置", "open_settings", "字体、快捷键等设置")
        self.btn_lock = self._btn("", "toggle_lock", "锁定位置（锁定后不能拖动和拉伸）")
        self.btn_lock.setIconSize(QSize(16, 16))
        self.btn_hide = self._btn("—", "toggle_window", "隐藏小窗（F10 再显示）")
        self.btn_quit = self._btn("×", "quit", "退出 Read 1999")
        self.btn_quit.setStyleSheet("QPushButton { font-size: 16px; } QPushButton:hover { background: #c54e12; color: white; }")
        for b in (self.btn_auto, self.btn_once, self.btn_region, self.btn_theme, self.btn_book, self.btn_set, self.btn_lock, self.btn_hide, self.btn_quit):
            hl.addWidget(b)
        root.addWidget(self.header)

        # 正文
        self.body = QWidget()
        bl = QVBoxLayout(self.body)
        bl.setContentsMargins(20, 12, 20, 14)
        bl.setSpacing(6)
        self.speaker = QLabel("")
        self.speaker.setStyleSheet("background: transparent;")
        self.en = TextView(interactive=True)
        self.rule = QFrame()
        self.rule.setFixedHeight(1)
        self.zh = TextView(interactive=False)
        bl.addWidget(self.speaker)
        # 英文 + 中文放在可滚动的区域里：字太多、超过小窗高度时出现细滚动条，不会溢出
        from PySide6.QtWidgets import QScrollArea
        self.content = QWidget()
        self.content.setObjectName("content")
        cl = QVBoxLayout(self.content)
        cl.setContentsMargins(0, 0, 10, 0)      # 右边留点空，给滚动条
        cl.setSpacing(6)
        cl.addWidget(self.en)
        cl.addWidget(self.rule)
        cl.addWidget(self.zh)
        cl.addStretch(1)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.content)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.setStyleSheet(
            "QScrollArea, QWidget#content { background: transparent; border: 0; }"
            "QScrollBar:vertical { background: transparent; width: 6px; margin: 2px 0; }"
            "QScrollBar::handle:vertical { background: rgba(164,156,186,180); border-radius: 3px; min-height: 24px; }"
            "QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { height: 0; background: none; }")
        bl.addWidget(self.scroll, 1)
        root.addWidget(self.body)

        # 四条边、四个角都能拖动改大小（自己做的，因为小窗没有系统边框）
        self.handles = [EdgeHandle(self, e) for e in ("l", "r", "t", "b", "tl", "tr", "bl", "br")]

        self.en.wordClicked.connect(self.wordClicked)
        self.en.rangeSelected.connect(self.rangeSelected)

        self.set_hotkey_tips()
        self.set_locked(cfg.get("locked", False))
        x, y, w, h = cfg["window"]       # 保存的是正文（不含标题栏）的位置
        # 换了屏幕或分辨率后，保存的位置可能跑到屏幕外面，那就放回主屏幕上方
        if not any(s.availableGeometry().intersects(QRect(x, y, w, h).adjusted(40, 0, -40, 0))
                   for s in QGuiApplication.screens()):
            ag = QGuiApplication.primaryScreen().availableGeometry()
            x, y = ag.x() + (ag.width() - w) // 2, ag.y() + 80
        self.setGeometry(x, y - 34, w, h + 34)
        self.setMinimumWidth(360)
        self.apply_style()

    def set_hotkey_tips(self):
        hk = {k: hotkey_label(v) for k, v in self.cfg["hotkeys"].items()}
        self.btn_auto.setToolTip(f"自动翻译开/关（{hk['toggle_auto']}）")
        self.btn_once.setToolTip(f"立刻翻译一次（{hk['translate']}）")
        self.btn_hide.setToolTip(f"隐藏小窗（{hk['toggle_window']} 再显示）")
        self.btn_set.setToolTip("设置：字号、间距、快捷键等")

    def _btn(self, text, act, tip):
        b = QPushButton(text)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.clicked.connect(lambda: self.action.emit(act))
        return b

    def showEvent(self, e):
        super().showEvent(e)
        winutil.make_overlay(int(self.winId()), self.cfg.get("taskbar", False))

    def apply_taskbar(self):
        """切换「任务栏里显示按钮」：要先藏起来再显示，任务栏才会更新。"""
        if self.isVisible():
            self.hide()
            self.show()
        else:
            winutil.make_overlay(int(self.winId()), self.cfg.get("taskbar", False))

    # ---- 外观 ----
    def set_auto_state(self, on):
        self.btn_auto.setProperty("on", "true" if on else "false")
        self.btn_auto.setText("自动 开" if on else "自动 关")
        self.btn_auto.style().unpolish(self.btn_auto)
        self.btn_auto.style().polish(self.btn_auto)

    def set_effective_theme(self, name):
        if name != self.effective_theme:
            self.effective_theme = name
            self.apply_style()

    def apply_style(self):
        cfg = self.cfg
        th = cfg["theme"] if cfg["theme"] != "auto" else self.effective_theme
        f_en = QFont(cfg["font_en"])
        f_en.setPixelSize(int(cfg["size_en"] * 1.25))
        f_en.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, float(cfg.get("spacing_en", 0)))
        f_zh = QFont(cfg["font_zh"])
        f_zh.setPixelSize(int(cfg["size_zh"] * 1.25))
        f_zh.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, float(cfg.get("spacing_zh", 0)))
        self.en.line_spacing = float(cfg.get("line_en", 1.25))
        self.zh.line_spacing = float(cfg.get("line_zh", 1.35))
        self.body.layout().setSpacing(int(cfg.get("gap", 6)))
        if th == "paper":
            self.en.setStyle(f_en, T.INK)
            self.zh.setStyle(f_zh, T.INK)
            spk, rule = T.MUTED, "rgba(33,28,32,70)"
        elif th == "clear_black":
            self.en.setStyle(f_en, T.INK, "#ffffff")
            self.zh.setStyle(f_zh, T.INK, "#ffffff")
            spk, rule = T.INK, "rgba(255,255,255,140)"
        else:  # clear_white
            self.en.setStyle(f_en, "#ffffff", "#000000")
            self.zh.setStyle(f_zh, "#f2efe9", "#000000")
            spk, rule = T.LAVENDER, "rgba(255,255,255,90)"
        self.en.accent = QColor(T.ACCENT if th != "clear_white" else "#ff9a5c")
        self.speaker.setStyleSheet(f"background: transparent; color: {spk}; font-size: 12px; letter-spacing: 1px;")
        self.rule.setStyleSheet(f"background: {rule};")
        self._paper = th == "paper"
        self.apply_header()
        self.update_handles()
        self.fit_height()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        r = self.rect().adjusted(0, self.header_h(), 0, 0)
        if self._paper:
            c = QColor(T.PAPER)
            c.setAlphaF(max(0.0, min(1.0, self.cfg["paper_opacity"])))
            if c.alpha() < 3:
                c = QColor(0, 0, 0, 3)     # 0% 时也留一点点，免得鼠标点穿到游戏里
            p.fillRect(r, c)
        else:
            # 几乎透明，但仍能接住鼠标点击（免得点穿到游戏里）
            p.fillRect(r, QColor(0, 0, 0, 3))

    # ---- 内容 ----
    def show_text(self, speaker, en, zh):
        self.speaker.setText(speaker.upper() if speaker else "")
        self.speaker.setVisible(bool(speaker))
        self.en.setText(en)
        self.zh.setText(zh)
        self.fit_height()

    def show_hint(self, text):
        self.speaker.setVisible(False)
        self.en.setText("")
        self.zh.setText(text)
        self.fit_height()

    def set_status(self, text):
        self.status.setText(text)

    def fit_height(self):
        """高度「跟着文字变」时：文字多就自动变高，最高到屏幕的一半，再多就出现滚动条。
        「固定」时：保持你拖出来的高度，字多了就滚动。"""
        self.scroll.verticalScrollBar().setValue(0)
        if not self.cfg.get("auto_height", True):
            return
        w = self.width() - 50
        gap = int(self.cfg.get("gap", 6))
        h = self.header_h() + 12 + 14 + gap * 2 + 6 + 4
        if self.speaker.isVisible():
            h += self.speaker.sizeHint().height()
        h += self.en.heightForWidth(w) + 1 + self.zh.heightForWidth(w)
        scr = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
        cap = int(scr.availableGeometry().height() * 0.5)
        self.resize(self.width(), max(110, min(h, cap)))

    def update_handles(self):
        locked = self.cfg.get("locked", False)
        auto = self.cfg.get("auto_height", True)
        m = 6
        W, H = self.width(), self.height()
        for hd in self.handles:
            e = hd.edges
            vertical = "t" in e or "b" in e
            # 自动高度时，上下边只能改宽度不能改高度，所以只留左右两条边
            hd.setVisible(not locked and (not vertical or not auto))
            x = 0 if "l" in e else W - m if "r" in e else m
            y = 0 if "t" in e else H - m if "b" in e else m
            w = m if ("l" in e or "r" in e) else W - 2 * m
            h = m if ("t" in e or "b" in e) else H - 2 * m
            if len(e) == 2:
                w = h = m * 2
                x = 0 if "l" in e else W - w
                y = 0 if "t" in e else H - h
            hd.setGeometry(x, y, w, h)
            hd.raise_()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.update_handles()
        if not getattr(self, "_fitting", False):
            self._fitting = True
            QTimer.singleShot(0, self._refit)

    def _refit(self):
        self.fit_height()
        self._fitting = False

    # ---- 标题栏显示方式 ----
    def header_h(self):
        return self.header.height() if self.header.isVisible() else 0

    def _set_header(self, vis):
        if vis == (not self.header.isHidden()):
            return
        h = self.header.height()
        g = self.geometry()
        if vis:
            self.header.show()
            self.setGeometry(g.x(), g.y() - h, g.width(), g.height() + h)
        else:
            self.header.hide()
            self.setGeometry(g.x(), g.y() + h, g.width(), max(60, g.height() - h))
        t = getattr(self, "_toast", None)
        if t is not None and t.isVisible() and t.in_header != vis:
            # 标题栏显示/隐藏时，正在显示的提示跟着换位置
            self.toast(t.text, max(300, t.life.remainingTime()), t.kind)
        self.update()

    def apply_header(self):
        mode = self.cfg.get("header", "always")
        self._set_header(mode == "always" or (mode == "hover" and self.underMouse()))

    def body_geometry(self):
        g = self.geometry()
        hh = self.header_h()
        return [g.x(), g.y() + hh, g.width(), g.height() - hh]

    def enterEvent(self, e):
        if self.cfg.get("header", "always") == "hover":
            self._set_header(True)

    def leaveEvent(self, e):
        if self.cfg.get("header", "always") == "hover":
            QTimer.singleShot(700, self._hover_hide)

    def _hover_hide(self):
        if self.cfg.get("header", "always") == "hover" and not self.underMouse() and self._drag is None:
            self._set_header(False)

    # ---- 拖动（标题栏或正文空白处都能拖）----
    def set_locked(self, locked):
        self.btn_lock.setIcon(pin_icon("#ffffff" if locked else T.LAVENDER, locked))
        self.btn_lock.setProperty("on", "true" if locked else "false")
        self.btn_lock.setToolTip("已锁定位置（点一下解锁）" if locked else "锁定位置（锁定后不能拖动和拉伸）")
        self.btn_lock.style().unpolish(self.btn_lock)
        self.btn_lock.style().polish(self.btn_lock)
        self.update_handles()

    def toast(self, text, ms=1600, kind=None):
        """小窗右上角冒出一个圆润的小提示，淡入淡出（标题栏隐藏时也看得到）。
        kind: busy 转圈 / ok 打勾 / warn 橙点 / info 紫点；不写就按文字自动判断。"""
        if not hasattr(self, "_toast"):
            self._toast = Toast(self)
            self._toast.hidden.connect(lambda: self.status.setStyleSheet(self._status_qss))
        if kind is None:
            kind = ("busy" if text.endswith("…") else "ok" if "✓" in text or text.startswith("已") else
                    "warn" if any(k in text for k in ("失败", "没认出", "没找到")) else "info")
        in_header = self.header.isVisible()
        self._toast.in_header = in_header
        self._toast.popup(text.replace(" ✓", "").replace("✓", ""), kind, ms)
        if in_header:
            # 放在标题栏里「Read 1999」右边，原来状态文字的位置（状态文字暂时隐去，不影响按钮排列）
            x = self.status.mapTo(self, QPoint(0, 0)).x() + 8
            self._toast.move(x, (self.header.height() - self._toast.height()) // 2)
            self.status.setStyleSheet(self._status_qss.replace(f"color: {T.LAVENDER}", "color: transparent"))
        else:
            self._toast.move(self.width() - self._toast.width() - 10, 8)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.cfg.get("locked"):
            return
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        elif e.button() == Qt.MouseButton.RightButton:
            self.action.emit("context_menu")

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        if self._drag is not None:
            self._drag = None
            self.action.emit("save_geometry")



class EdgeHandle(QWidget):
    """小窗边缘的看不见的拖动条：l/r/t/b 四条边，tl/tr/bl/br 四个角。"""
    CURSORS = {"l": Qt.CursorShape.SizeHorCursor, "r": Qt.CursorShape.SizeHorCursor,
               "t": Qt.CursorShape.SizeVerCursor, "b": Qt.CursorShape.SizeVerCursor,
               "tl": Qt.CursorShape.SizeFDiagCursor, "br": Qt.CursorShape.SizeFDiagCursor,
               "tr": Qt.CursorShape.SizeBDiagCursor, "bl": Qt.CursorShape.SizeBDiagCursor}

    def __init__(self, win, edges):
        super().__init__(win)
        self.win, self.edges = win, edges
        self.setCursor(self.CURSORS[edges])
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self._start = None

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))      # 几乎透明，但能接住鼠标
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._start = (e.globalPosition().toPoint(), self.win.geometry())

    def mouseMoveEvent(self, e):
        if not self._start:
            return
        p0, g = self._start
        d = e.globalPosition().toPoint() - p0
        x, y, w, h = g.x(), g.y(), g.width(), g.height()
        minw, minh = self.win.minimumWidth(), 90
        auto = self.win.cfg.get("auto_height", True)
        if "l" in self.edges:
            nw = max(minw, w - d.x())
            x, w = x + (w - nw), nw
        if "r" in self.edges:
            w = max(minw, w + d.x())
        if not auto:
            if "t" in self.edges:
                nh = max(minh, h - d.y())
                y, h = y + (h - nh), nh
            if "b" in self.edges:
                h = max(minh, h + d.y())
        self.win.setGeometry(x, y, w, h)

    def mouseReleaseEvent(self, e):
        if self._start:
            self._start = None
            self.win.action.emit("save_geometry")


class Toast(QWidget):
    """圆角胶囊提示：左边小图标（转圈 / 勾 / 点），淡入淡出。"""
    hidden = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        from PySide6.QtWidgets import QGraphicsOpacityEffect
        from PySide6.QtCore import QPropertyAnimation
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.text, self.kind, self.angle = "", "info", 0
        self.in_header = False
        self.fx = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.fx)
        self.anim = QPropertyAnimation(self.fx, b"opacity", self)
        self.anim.finished.connect(self._anim_done)
        self.spin = QTimer(self)
        self.spin.timeout.connect(self._step)
        self.life = QTimer(self)
        self.life.setSingleShot(True)
        self.life.timeout.connect(self.fade_out)
        self.f = QFont("Microsoft YaHei")
        self.f.setPixelSize(12)
        self.hide()

    def popup(self, text, kind, ms):
        from PySide6.QtGui import QFontMetrics
        self.text, self.kind = text, kind
        w = QFontMetrics(self.f).horizontalAdvance(text)
        self.resize(w + 40, 24)
        if kind == "busy":
            self.spin.start(30)
        else:
            self.spin.stop()
        if not self.isVisible() or self.anim.endValue() == 0.0:
            self.anim.stop()
            self.anim.setDuration(160)
            self.anim.setStartValue(self.fx.opacity() if self.isVisible() else 0.0)
            self.anim.setEndValue(1.0)
            self.show()
            self.anim.start()
        self.raise_()
        self.update()
        self.life.start(ms)

    def fade_out(self):
        self.anim.stop()
        self.anim.setDuration(350)
        self.anim.setStartValue(self.fx.opacity())
        self.anim.setEndValue(0.0)
        self.anim.start()

    def _anim_done(self):
        if self.anim.endValue() == 0.0:
            self.hide()
            self.spin.stop()
            self.hidden.emit()

    def _step(self):
        self.angle = (self.angle + 12) % 360
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect().adjusted(0, 0, -1, -1)
        if self.in_header:
            p.setPen(QPen(QColor(164, 156, 186, 150), 1))
            p.setBrush(QColor(94, 78, 140, 230))
        else:
            p.setPen(QPen(QColor(T.LAVENDER), 1))
            p.setBrush(QColor(19, 9, 45, 225))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        cx, cy = 15, self.height() / 2
        if self.kind == "busy":
            pen = QPen(QColor(T.LAVENDER), 2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(int(cx - 5), int(cy - 5), 10, 10, -self.angle * 16, 270 * 16)
        elif self.kind == "ok":
            pen = QPen(QColor("#9fd9a8"), 2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawPolyline([QPointF(cx - 4.5, cy), QPointF(cx - 1.5, cy + 3), QPointF(cx + 4.5, cy - 3.5)])
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(T.ACCENT if self.kind == "warn" else T.LAVENDER))
            p.drawEllipse(QPointF(cx, cy), 3.5, 3.5)
        p.setPen(QColor("white"))
        p.setFont(self.f)
        p.drawText(self.rect().adjusted(26, 0, -12, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text)
        p.end()

class LookupPopup(QWidget):
    """查词弹窗：音标、考试标签、原形、释义、原句、发音、收藏。"""
    collect = Signal(dict)
    collectSentence = Signal()
    withExample = Signal(bool)
    speak = Signal(str)

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedWidth(360)
        self.setStyleSheet(f"""
            LookupPopup {{ background: {T.PAPER}; border-top: 4px solid {T.PURPLE}; }}
            QLabel {{ background: transparent; color: {T.INK}; }}
            QPushButton {{ border: 1px solid {T.LAVENDER}; color: {T.PURPLE}; background: white; padding: 6px 12px;
                border-radius: 15px; min-width: 0; }}
            QPushButton:hover {{ border-color: {T.PURPLE}; }}
            QPushButton:disabled {{ color: {T.LAVENDER}; background: transparent; border-color: {T.SIDEBAR}; }}
            QPushButton#star {{ background: {T.ACCENT}; border: 1px solid {T.ACCENT}; color: white; }}
            QPushButton#star:hover {{ background: #a8420f; }}
            QPushButton#star[done="true"], QPushButton#sent[done="true"] {{ background: {T.LAVENDER}; border-color: {T.LAVENDER}; color: {T.NAV}; }}
            QCheckBox {{ background: transparent; color: {T.MUTED}; font-size: 12px; spacing: 6px; }}
            QCheckBox::indicator {{ width: 14px; height: 14px; border-radius: 4px; border: 1px solid {T.LAVENDER}; background: white; }}
            QCheckBox::indicator:checked {{ background: {T.PURPLE}; border-color: {T.PURPLE}; image: url({ui_image("check")}); }}
            QPushButton#close {{ border: 0; background: transparent; color: {T.MUTED}; font-size: 16px; padding: 0 6px; }}
            QPushButton#close:hover {{ color: {T.ACCENT}; }}
            QPushButton#say {{ border: 0; padding: 0; background: transparent; }}
            QPushButton#say:hover {{ background: {T.SIDEBAR}; }}
        """)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 14, 16)
        lay.setSpacing(8)
        top = QHBoxLayout()
        self.word = QLabel()
        self.word.setStyleSheet(f"font-family: 'Noto Serif', Georgia, serif; font-size: 26px; color: {T.INK};")
        self.phon = QLabel()
        self.phon.setStyleSheet(f"color: {T.MUTED}; font-size: 14px;")
        self.tags = QLabel()
        self.tags.setTextFormat(Qt.TextFormat.RichText)
        close = QPushButton("×")
        close.setObjectName("close")
        close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close.clicked.connect(self.hide)
        self.btn_say = QPushButton()
        self.btn_say.setObjectName("say")
        self.btn_say.setIcon(speaker_icon(T.PURPLE))
        self.btn_say.setIconSize(QSize(20, 20))
        self.btn_say.setFixedSize(30, 30)
        self.btn_say.setToolTip("听发音")
        self.btn_say.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_say.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        top.addWidget(self.word)
        top.addWidget(self.phon)
        top.addWidget(self.btn_say)
        top.addStretch(1)
        top.addWidget(close)
        lay.addLayout(top)
        lay.addWidget(self.tags)
        self.form = QLabel()
        self.form.setStyleSheet(f"color: {T.MUTED}; font-size: 13px;")
        lay.addWidget(self.form)
        self.trans = QLabel()
        self.trans.setWordWrap(True)
        self.trans.setStyleSheet("font-size: 15px; line-height: 150%;")
        lay.addWidget(self.trans)
        self.extra = QLabel()
        self.extra.setWordWrap(True)
        self.extra.setStyleSheet(f"font-size: 13px; color: {T.INK}; background: {T.SIDEBAR}; padding: 6px 8px;")
        lay.addWidget(self.extra)
        self.sent = QLabel()
        self.sent.setWordWrap(True)
        self.sent.setTextFormat(Qt.TextFormat.RichText)
        self.sent.setStyleSheet(f"font-family: 'Noto Serif', Georgia, serif; font-size: 13px; color: {T.MUTED};")
        lay.addWidget(self.sent)
        from PySide6.QtWidgets import QCheckBox
        self.chk_ex = QCheckBox("带上例句")
        self.chk_ex.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_ex.toggled.connect(self.withExample)
        lay.addSpacing(2)
        lay.addWidget(self.chk_ex)
        btns = QHBoxLayout()
        btns.setSpacing(8)
        self.btn_star = QPushButton("收藏单词")
        self.btn_star.setObjectName("star")
        self.btn_star.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_sent = QPushButton("收藏这句")
        self.btn_sent.setObjectName("sent")
        self.btn_sent.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_sent.setToolTip("把整句英文和中文收进单词本的「收藏句子」页")
        self.btn_sent.clicked.connect(self.collectSentence)
        btns.addWidget(self.btn_star, 1)
        btns.addWidget(self.btn_sent, 1)
        lay.addLayout(btns)
        self.btn_say.clicked.connect(lambda: self.speak.emit(self.entry["word"]) if self.entry else None)
        self.btn_star.clicked.connect(self._collect)
        self.entry = None

    def showEvent(self, e):
        super().showEvent(e)
        winutil.make_overlay(int(self.winId()))

    def _collect(self):
        if self.entry:
            self.collect.emit(self.entry)

    def set_collected(self, done):
        self._set_btn(self.btn_star, done, "已收藏单词", "收藏单词")

    def set_sentence_saved(self, done, available=True):
        self._set_btn(self.btn_sent, done, "已收藏这句", "收藏这句")
        self.btn_sent.setEnabled(available)

    def set_with_example(self, on):
        self.chk_ex.blockSignals(True)
        self.chk_ex.setChecked(on)
        self.chk_ex.blockSignals(False)

    @staticmethod
    def _set_btn(b, done, on_text, off_text):
        b.setText(on_text if done else off_text)
        b.setToolTip("再点一下取消收藏" if done else
                     "把整句英文和中文收进单词本的「收藏句子」页" if b.objectName() == "sent" else "收藏这个词")
        b.setProperty("done", "true" if done else "false")
        b.style().unpolish(b)
        b.style().polish(b)

    def show_entry(self, entry, sentence_html, tag_names, phrase=None, collected=False, at=None, not_found=None):
        import html
        self.entry = entry
        if entry is None:
            self.word.setText(html.escape(not_found or ""))
            self.phon.setText("")
            self.tags.setText(""); self.tags.hide()
            self.form.setText("")
            self.trans.setText("词典里没找到这个词。可能是人名、地名或游戏专有名词。")
            self.extra.hide()
            self.sent.hide()
            self.btn_star.setEnabled(False)
            self.chk_ex.setEnabled(False)
            self.btn_say.setEnabled(bool(not_found))
            self.entry = {"word": not_found} if not_found else None
        else:
            self.word.setText(html.escape(entry["word"]))
            self.phon.setText(f"/{entry['phonetic']}/" if entry.get("phonetic") else "")
            self.tags.setText("".join(
                (f"<span style='background:{T.ACCENT}; color:white;'>&nbsp;{t}&nbsp;</span>&nbsp;" if t == "雅思高频" else
                 f"<span style='background:{T.LAVENDER}; color:{T.NAV};'>&nbsp;{t}&nbsp;</span>&nbsp;")
                for t in tag_names))
            self.tags.setVisible(bool(tag_names))
            if entry.get("from_form"):
                kind = f"（{entry['form_kind']}）" if entry.get("form_kind") else ""
                self.form.setText(f"{entry['from_form']} → 原形 {entry['word']}{kind}")
                self.form.show()
            else:
                self.form.setText("")
                self.form.hide()
            lines = [l for l in entry["translation"].split("\n") if l.strip()][:5]
            self.trans.setText("\n".join(lines))
            if phrase:
                self.extra.setText(f"词组  {phrase['word']}：{phrase['translation'].splitlines()[0]}")
                self.extra.show()
            else:
                self.extra.hide()
            self.sent.setText(sentence_html)
            self.sent.setVisible(bool(sentence_html))
            self.btn_star.setEnabled(True)
            self.chk_ex.setEnabled(True)
            self.btn_say.setEnabled(True)
            self.set_collected(collected)
        self.adjustSize()
        self._place(at)
        self.show()
        self.raise_()

    def _place(self, at):
        pos = (at.toPoint() if at is not None else QCursor.pos()) + QPoint(12, 18)
        scr = QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()
        g = scr.availableGeometry()
        x = min(pos.x(), g.right() - self.width() - 8)
        y = pos.y()
        if y + self.height() > g.bottom() - 8:
            y = pos.y() - self.height() - 36
        self.move(max(g.left() + 8, x), max(g.top() + 8, y))


class RegionSelector(QWidget):
    """全屏半透明遮罩，拖一个框选中游戏对话框。"""
    selected = Signal(QRect)

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.start = self.end = None

    def begin(self):
        scr = QGuiApplication.primaryScreen()
        self.setGeometry(scr.geometry())
        self.start = self.end = None
        self.show()
        winutil.exclude_capture(int(self.winId()))   # 截图时看不到这层遮罩
        self.activateWindow()
        self.raise_()
        self.setFocus()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(10, 6, 20, 110))
        p.setPen(QColor("white"))
        f = p.font()
        f.setPixelSize(20)
        p.setFont(f)
        p.drawText(self.rect().adjusted(0, 60, 0, 0), Qt.AlignmentFlag.AlignHCenter,
                   "按住鼠标左键，框住游戏里显示英文对话的区域　·　Esc 取消")
        if self.start and self.end:
            r = QRect(self.start, self.end).normalized()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            p.fillRect(r, Qt.GlobalColor.transparent)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            pen = QPen(QColor(T.ACCENT), 2, Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawRect(r)

    def mousePressEvent(self, e):
        self.start = self.end = e.position().toPoint()
        self.update()

    def mouseMoveEvent(self, e):
        if self.start:
            self.end = e.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, e):
        if not self.start:
            return
        r = QRect(self.start, e.position().toPoint()).normalized()
        self.hide()
        if r.width() > 20 and r.height() > 10:
            self.selected.emit(r.translated(self.geometry().topLeft()))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.hide()
