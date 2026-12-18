NAV = "#13092d"
PURPLE = "#5e4e8c"
LAVENDER = "#a49cba"
PAPER = "#ebe8e4"
SIDEBAR = "#d6d0d1"
INK = "#211c20"
MUTED = "#6e666b"
ACCENT = "#c54e12"
PAGE = "#8c8680"

THEMES = {
    "paper": "纸张白底 · 黑字",
    "clear_white": "透明 · 白字（暗画面）",
    "clear_black": "透明 · 黑字（亮画面）",
    "auto": "自动（按画面亮度切换）",
}

APP_QSS = f"""
QWidget {{ font-family: "Microsoft YaHei", "PingFang SC", sans-serif; font-size: 14px; color: {INK}; }}
QMainWindow, QDialog {{ background: {PAPER}; }}
QPushButton {{ background: white; border: 1px solid {LAVENDER}; color: {PURPLE}; padding: 6px 16px; border-radius: 14px; }}
QPushButton:hover {{ background: {SIDEBAR}; }}
QPushButton[kind="primary"] {{ background: {ACCENT}; border: 1px solid {ACCENT}; color: white; }}
QPushButton[kind="primary"]:hover {{ background: #a8420f; }}
QPushButton[kind="dark"] {{ background: {INK}; border: 0; color: white; }}
QPushButton[kind="soft"] {{ background: {LAVENDER}; border: 0; color: {NAV}; }}
QTableWidget {{ background: white; gridline-color: {SIDEBAR}; selection-background-color: {LAVENDER}; selection-color: {INK}; }}
QHeaderView::section {{ background: {SIDEBAR}; border: 0; padding: 6px; font-weight: bold; }}
QLineEdit, QComboBox, QSpinBox, QKeySequenceEdit {{ background: white; border: 1px solid {LAVENDER}; padding: 4px 10px; border-radius: 12px; }}
QCheckBox::indicator:checked {{ background: {PURPLE}; border: 1px solid {PURPLE}; }}
QCheckBox::indicator {{ width: 15px; height: 15px; border: 1px solid {LAVENDER}; border-radius: 5px; background: white; }}
QToolTip {{ background: {NAV}; color: white; border: 0; padding: 4px; }}
QMenu {{ background: {PAPER}; border: 1px solid {LAVENDER}; }}
QMenu::item {{ padding: 6px 22px; }}
QMenu::item:selected {{ background: {LAVENDER}; }}
"""
