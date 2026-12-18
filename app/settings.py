"""设置面板：像「外观」菜单一样从小窗上直接展开，改了立刻生效，点别处就收起。"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QCheckBox,
                               QLineEdit, QFontComboBox, QTabWidget, QWidget, QGridLayout, QButtonGroup)
import theme as T

QT_KEYNAMES = {Qt.Key.Key_QuoteLeft: "`", Qt.Key.Key_AsciiTilde: "`", Qt.Key.Key_Space: "Space", Qt.Key.Key_Tab: "Tab",
               Qt.Key.Key_CapsLock: "CapsLock", Qt.Key.Key_Insert: "Insert", Qt.Key.Key_Delete: "Delete",
               Qt.Key.Key_Home: "Home", Qt.Key.Key_End: "End", Qt.Key.Key_PageUp: "PageUp", Qt.Key.Key_PageDown: "PageDown"}

def panel_qss():
    from icons import ui_image
    return f"""
QLabel {{ background: transparent; color: {T.INK}; font-size: 13px; }}
QLabel[role="hint"] {{ color: {T.MUTED}; font-size: 12px; }}
QLabel[role="value"] {{ min-width: 58px; qproperty-alignment: AlignCenter; color: {T.INK}; font-size: 13px; }}
QTabWidget::pane {{ border: 0; }}
QTabWidget::tab-bar {{ alignment: left; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{ background: transparent; color: {T.MUTED}; padding: 5px 14px; margin-right: 4px;
    border-radius: 13px; font-size: 13px; }}
QTabBar::tab:hover {{ background: {T.SIDEBAR}; color: {T.INK}; }}
QTabBar::tab:selected {{ background: {T.LAVENDER}; color: {T.NAV}; }}
QPushButton[role="step"] {{ min-width: 26px; max-width: 26px; min-height: 26px; max-height: 26px; padding: 0;
    border: 0; border-radius: 13px; color: {T.NAV}; background: {T.SIDEBAR}; font-size: 15px; }}
QPushButton[role="step"]:hover {{ background: {T.LAVENDER}; }}
QPushButton[role="step"]:pressed {{ background: {T.PURPLE}; color: white; }}
QPushButton[role="seg"] {{ border: 0; border-radius: 12px; background: {T.SIDEBAR}; color: {T.INK};
    padding: 4px 11px; font-size: 12px; }}
QPushButton[role="seg"]:hover {{ background: {T.LAVENDER}; }}
QPushButton[role="seg"]:checked {{ background: {T.PURPLE}; color: white; }}
QLineEdit {{ background: white; border: 1px solid {T.LAVENDER}; border-radius: 14px; padding: 4px 12px; min-height: 20px; }}
QLineEdit:focus {{ border: 1px solid {T.ACCENT}; }}
QComboBox {{ background: white; border: 1px solid {T.LAVENDER}; border-radius: 14px; padding: 4px 12px;
    min-height: 20px; color: {T.INK}; }}
QComboBox:hover {{ border: 1px solid {T.PURPLE}; }}
QComboBox:on {{ border: 1px solid {T.PURPLE}; }}
QComboBox::drop-down {{ border: 0; width: 26px; background: transparent; }}
QComboBox::down-arrow {{ image: url({ui_image("arrow")}); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background: {T.PAPER}; border: 1px solid {T.LAVENDER}; border-radius: 10px;
    padding: 4px; outline: 0; selection-background-color: {T.LAVENDER}; selection-color: {T.NAV}; }}
QComboBox QScrollBar:vertical {{ background: transparent; width: 8px; margin: 6px 2px; }}
QComboBox QScrollBar::handle:vertical {{ background: {T.LAVENDER}; border-radius: 3px; min-height: 30px; }}
QComboBox QScrollBar::add-line, QComboBox QScrollBar::sub-line, QComboBox QScrollBar::add-page, QComboBox QScrollBar::sub-page {{ height: 0; background: none; }}
QComboBox QAbstractItemView::item {{ min-height: 24px; padding: 0 8px; border-radius: 8px; }}
QCheckBox {{ background: transparent; font-size: 13px; spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {T.LAVENDER}; background: white; }}
QCheckBox::indicator:checked {{ background: {T.PURPLE}; border: 1px solid {T.PURPLE}; image: url({ui_image("check")}); }}
QSlider::groove:horizontal {{ height: 4px; border-radius: 2px; background: {T.SIDEBAR}; }}
QSlider::sub-page:horizontal {{ height: 4px; border-radius: 2px; background: {T.LAVENDER}; }}
QSlider::handle:horizontal {{ width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; background: {T.PURPLE}; }}
QWidget#page {{ background: transparent; }}
"""


def round_combo(cb):
    """下拉列表也做成圆角：去掉系统的方框，背景透明，由样式表画圆角。"""
    cb.setMaxVisibleItems(12)
    pop = cb.view().window()
    pop.setWindowFlags(pop.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
    pop.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    pop.setStyleSheet("QComboBoxPrivateContainer { background: transparent; border: 0; }")
    return cb


class HotkeyEdit(QLineEdit):
    """点一下，然后按想要的键（或鼠标侧键）就记录下来。"""
    changed = Signal(str)

    def __init__(self, value):
        super().__init__(value)
        self.setReadOnly(True)
        self.setPlaceholderText("点这里，然后按键")

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self._old = self.text()
        self.setText("请按键…")

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if self.text() in ("请按键…", "这个键不能用，换一个"):
            self.setText(getattr(self, "_old", ""))

    def _set(self, name):
        self.setText(name)
        self.changed.emit(name)
        self.clearFocus()

    def keyPressEvent(self, e):
        k = e.key()
        if k in (Qt.Key.Key_Control, Qt.Key.Key_Alt, Qt.Key.Key_Shift, Qt.Key.Key_Meta):
            return
        if k == Qt.Key.Key_Escape:
            self.clearFocus()
            return
        name = QT_KEYNAMES.get(k)
        if name is None:
            if Qt.Key.Key_F1 <= k <= Qt.Key.Key_F12:
                name = f"F{k - Qt.Key.Key_F1 + 1}"
            elif 32 < k < 127:
                name = chr(k).upper()
            else:
                return
        mods = []
        m = e.modifiers()
        if m & Qt.KeyboardModifier.ControlModifier:
            mods.append("Ctrl")
        if m & Qt.KeyboardModifier.AltModifier:
            mods.append("Alt")
        if m & Qt.KeyboardModifier.ShiftModifier and len(name) > 1:
            mods.append("Shift")
        combo = "+".join(mods + [name])
        import winutil
        if winutil.parse_hotkey(combo) is None:      # 比如 Shift+1 打出来的「!」，系统认不出来
            self.setText("这个键不能用，换一个")
            return
        self._set(combo)

    def mousePressEvent(self, e):
        b = e.button()
        if b == Qt.MouseButton.BackButton and self.hasFocus():
            self._set("Mouse4")
        elif b == Qt.MouseButton.ForwardButton and self.hasFocus():
            self._set("Mouse5")
        else:
            super().mousePressEvent(e)


class Stepper(QWidget):
    """[ − ]  数值  [ + ]"""

    def __init__(self, value, lo, hi, step, fmt, on_change):
        super().__init__()
        self.v, self.lo, self.hi, self.step, self.fmt, self.on_change = value, lo, hi, step, fmt, on_change
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(4)
        minus = QPushButton("−")
        plus = QPushButton("+")
        for b in (minus, plus):
            b.setProperty("role", "step")
            b.setAutoRepeat(True)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.label = QLabel()
        self.label.setProperty("role", "value")
        minus.clicked.connect(lambda: self.bump(-1))
        plus.clicked.connect(lambda: self.bump(1))
        h.addWidget(minus)
        h.addWidget(self.label)
        h.addWidget(plus)
        self._show()

    def bump(self, d):
        nv = round(min(self.hi, max(self.lo, self.v + d * self.step)), 2)
        if nv != self.v:
            self.v = nv
            self._show()
            self.on_change(nv)

    def _show(self):
        self.label.setText(self.fmt(self.v))


class SettingsPanel(QFrame):
    """和「外观」菜单一样：米白底、浅紫细边、圆角，点别处就收起，改了立刻生效。"""
    changed = Signal(dict)
    RADIUS = 10

    def __init__(self, cfg):
        super().__init__(None, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(panel_qss())
        self.cfg = cfg
        self.setFixedWidth(380)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(4)
        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.addTab(self._page_look(), "外观")
        tabs.addTab(self._page_text(), "文字")
        tabs.addTab(self._page_keys(), "快捷键")
        tabs.addTab(self._page_other(), "其他")
        v.addWidget(tabs)

    # ---- 小工具 ----
    def _emit(self, **kw):
        self.changed.emit(kw)

    def _grid(self):
        w = QWidget()
        w.setObjectName("page")
        g = QGridLayout(w)
        g.setContentsMargins(4, 12, 4, 2)
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(10)
        g.setColumnStretch(1, 1)
        g.setRowStretch(20, 1)          # 内容靠上排，不散开
        return w, g

    def _seg(self, options, current, key):
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(4)
        grp = QButtonGroup(box)
        for k, text in options:
            b = QPushButton(text)
            b.setProperty("role", "seg")
            b.setCheckable(True)
            b.setChecked(k == current)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, x=k: self._emit(**{key: x}))
            grp.addButton(b)
            h.addWidget(b)
        box._grp = grp
        return box

    def _row(self, g, r, label, widget):
        lab = QLabel(label)
        lab.setStyleSheet(f"color: {T.MUTED};")
        g.addWidget(lab, r, 0)
        g.addWidget(widget, r, 1, Qt.AlignmentFlag.AlignLeft)

    # ---- 页面 ----
    def _page_look(self):
        w, g = self._grid()
        c = self.cfg
        self._row(g, 0, "样式", self._seg([("paper", "白底"), ("clear_white", "透明白字"), ("clear_black", "透明黑字"),
                                          ("auto", "自动")], c["theme"], "theme"))
        op = QSlider(Qt.Orientation.Horizontal)
        op.setRange(0, 100)
        op.setValue(int(c["paper_opacity"] * 100))
        op.setFixedWidth(180)
        lab = QLabel(f"{op.value()}%")
        op.valueChanged.connect(lambda x: (lab.setText(f"{x}%"), self._emit(paper_opacity=x / 100)))
        box = QWidget()
        hb = QHBoxLayout(box)
        hb.setContentsMargins(0, 0, 0, 0)
        hb.addWidget(op)
        hb.addWidget(lab)
        self._row(g, 1, "白底浓淡", box)
        self._row(g, 2, "标题栏", self._seg([("always", "一直显示"), ("hover", "移上才显示"), ("never", "隐藏")],
                                            c.get("header", "always"), "header"))
        hint = QLabel("隐藏标题栏后，在小窗上点右键打开菜单")
        hint.setProperty("role", "hint")
        g.addWidget(hint, 3, 0, 1, 2)
        self._row(g, 4, "小窗高度", self._seg([("auto", "跟着文字变"), ("fixed", "自己拖")],
                                              "auto" if c.get("auto_height", True) else "fixed", "height_mode"))
        hint2 = QLabel("跟着文字变：字多自动变高，最高到屏幕一半，再多就滚动\n自己拖：拖小窗的上下边调高度，字多了就滚动\n小窗宽度随时都能拖左右两边调")
        hint2.setProperty("role", "hint")
        g.addWidget(hint2, 5, 0, 1, 2)
        return w

    def _page_text(self):
        w, g = self._grid()
        c = self.cfg
        px = lambda v: f"{v:g} 像素"
        times = lambda v: f"{v:.2f} 倍"
        self._row(g, 0, "英文字号", Stepper(c["size_en"], 10, 48, 1, lambda v: f"{v:g}", lambda v: self._emit(size_en=int(v))))
        self._row(g, 1, "中文字号", Stepper(c["size_zh"], 10, 48, 1, lambda v: f"{v:g}", lambda v: self._emit(size_zh=int(v))))
        self._row(g, 2, "英文行距", Stepper(c.get("line_en", 1.25), 1.0, 2.5, 0.05, times, lambda v: self._emit(line_en=v)))
        self._row(g, 3, "中文行距", Stepper(c.get("line_zh", 1.35), 1.0, 2.5, 0.05, times, lambda v: self._emit(line_zh=v)))
        self._row(g, 4, "英文字间距", Stepper(c.get("spacing_en", 0), -2, 10, 0.5, px, lambda v: self._emit(spacing_en=v)))
        self._row(g, 5, "中文字间距", Stepper(c.get("spacing_zh", 0), -2, 10, 0.5, px, lambda v: self._emit(spacing_zh=v)))
        self._row(g, 6, "中英之间距离", Stepper(c.get("gap", 6), 0, 40, 2, px, lambda v: self._emit(gap=int(v))))
        fe = round_combo(QFontComboBox())
        fe.setCurrentFont(c["font_en"])
        fe.setFixedWidth(190)
        fe.currentFontChanged.connect(lambda f: self._emit(font_en=f.family()))
        fz = round_combo(QFontComboBox())
        fz.setCurrentFont(c["font_zh"])
        fz.setFixedWidth(190)
        fz.currentFontChanged.connect(lambda f: self._emit(font_zh=f.family()))
        self._row(g, 7, "英文字体", fe)
        self._row(g, 8, "中文字体", fz)
        return w

    def _page_keys(self):
        w, g = self._grid()
        c = self.cfg
        for r, (key, label) in enumerate((("translate", "立刻翻译一次"), ("toggle_auto", "自动翻译 开/关"),
                                          ("toggle_window", "隐藏/显示小窗"))):
            e = HotkeyEdit(c["hotkeys"][key])
            e.setFixedWidth(160)
            e.changed.connect(lambda name, k=key: self._emit(hotkeys={**self.cfg["hotkeys"], k: name}))
            self._row(g, r, label, e)
        hint = QLabel("点框，再按想用的键；可加 Alt / Ctrl，也支持鼠标侧键")
        hint.setProperty("role", "hint")
        hint.setWordWrap(True)
        g.addWidget(hint, 3, 0, 1, 2)
        go = QCheckBox("只在游戏画面里生效（推荐）")
        go.setChecked(c.get("hotkeys_game_only", True))
        go.toggled.connect(lambda x: self._emit(hotkeys_game_only=x))
        g.addWidget(go, 4, 0, 1, 2)
        return w

    def _page_other(self):
        w, g = self._grid()
        c = self.cfg
        sec = lambda v: f"{v:.1f} 秒"
        self._row(g, 0, "自动检查间隔",
                  Stepper(c["interval_ms"] / 1000, 0.2, 3.0, 0.1, sec, lambda v: self._emit(interval_ms=int(v * 1000))))
        hint = QLabel("越短反应越快，越长越省电，0.4 秒左右刚好")
        hint.setProperty("role", "hint")
        g.addWidget(hint, 1, 0, 1, 2)
        auto = QCheckBox("开机自动启动，在后台待命")
        auto.setChecked(c.get("autostart", False))
        auto.toggled.connect(lambda x: self._emit(autostart=x))
        g.addWidget(auto, 3, 0, 1, 2)
        self._row(g, 6, "小窗按钮", self._seg([("tray", "只在右下角托盘"), ("taskbar", "任务栏也显示")],
                                             "taskbar" if c.get("taskbar") else "tray", "taskbar_mode"))
        self._row(g, 7, "截图", self._seg([("hide", "截不到小窗"), ("show", "可以截到")],
                                         "hide" if c.get("capture_hidden", True) else "show", "capture_mode"))
        self._row(g, 4, "单词发音", self._seg([("us", "美音"), ("uk", "英音")], c.get("accent", "us"), "accent"))
        return w

    def paintEvent(self, e):
        from PySide6.QtGui import QPainter, QColor, QPen
        from PySide6.QtCore import QRectF
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(T.LAVENDER), 1))
        p.setBrush(QColor(T.PAPER))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), self.RADIUS, self.RADIUS)

    def showEvent(self, e):
        super().showEvent(e)
        try:
            import winutil
            winutil.round_corners(int(self.winId()))
        except Exception:
            pass

    def popup_at(self, anchor):
        """在设置按钮下方展开；靠近屏幕底边就往上展开，保证整个面板都在屏幕里。"""
        self.adjustSize()
        scr = QGuiApplication.screenAt(anchor) or QGuiApplication.primaryScreen()
        a = scr.availableGeometry()
        x = min(max(a.left() + 4, anchor.x() - self.width() + 40), a.right() - self.width() - 4)
        y = anchor.y()
        if y + self.height() > a.bottom() - 4:
            y = max(a.top() + 4, anchor.y() - self.height() - 40)
        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()
