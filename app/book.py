"""单词本窗口：今日复习 / 全部单词 / 只看雅思词 / 翻译历史，以及导出。"""
import os, time, html
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (QMainWindow, QWidget, QSizePolicy, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QStackedWidget,
                               QHeaderView, QAbstractItemView, QMessageBox, QFrame,
                               QCheckBox, QLineEdit)

import theme as T
import srs
from config import ROOT
from wordbook import export_excel, export_anki, export_sentences_excel, export_sentences_anki

EXPORT_DIR = os.path.join(ROOT, "导出")


def search_icon():
    from PySide6.QtGui import QPixmap, QPainter, QPen, QColor, QIcon
    pm = QPixmap(32, 32)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(T.MUTED), 3))
    p.drawEllipse(5, 5, 15, 15)
    p.drawLine(18, 18, 27, 27)
    p.end()
    return QIcon(pm)


def make_search(placeholder):
    """圆角搜索框：左边放大镜，右边一键清空。Ctrl+F 可以直接跳到这里。"""
    e = QLineEdit()
    e.setPlaceholderText(placeholder)
    e.setClearButtonEnabled(True)
    e.addAction(search_icon(), QLineEdit.ActionPosition.LeadingPosition)
    e.setMinimumWidth(260)
    e.setStyleSheet(f"QLineEdit {{ background: white; border: 1px solid {T.LAVENDER}; border-radius: 15px;"
                    f" padding: 5px 10px; min-height: 20px; }} QLineEdit:focus {{ border: 1px solid {T.PURPLE}; }}")
    return e


def book_qss():
    from icons import ui_image
    return f"""
QPushButton {{ border-radius: 16px; padding: 7px 18px; border: 1px solid {T.LAVENDER}; color: {T.PURPLE}; background: white; }}
QPushButton:hover {{ background: {T.SIDEBAR}; border-color: {T.PURPLE}; }}
QPushButton:disabled {{ color: {T.LAVENDER}; border-color: {T.SIDEBAR}; background: transparent; }}
QPushButton[kind="primary"] {{ background: {T.ACCENT}; border: 1px solid {T.ACCENT}; border-radius: 16px; padding: 7px 18px; color: white; }}
QPushButton[kind="primary"]:hover {{ background: #a8420f; border-color: #a8420f; }}
QPushButton[kind="dark"] {{ background: {T.NAV}; border: 1px solid {T.NAV}; border-radius: 16px; padding: 7px 18px; color: white; }}
QPushButton[kind="dark"]:hover {{ background: {T.PURPLE}; }}
QPushButton[kind="soft"] {{ background: {T.LAVENDER}; border: 1px solid {T.LAVENDER}; border-radius: 16px; padding: 7px 18px; color: {T.NAV}; }}
QPushButton[kind="soft"]:hover {{ background: #b7b0c9; }}
QPushButton[kind="ghost"] {{ background: transparent; }}
QPushButton#say {{ border: 0; background: transparent; padding: 0; border-radius: 14px; }}
QPushButton#say:hover {{ background: {T.SIDEBAR}; }}
QCheckBox {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 5px; border: 1px solid {T.LAVENDER}; background: white; }}
QCheckBox::indicator:checked {{ background: {T.PURPLE}; border-color: {T.PURPLE}; image: url({ui_image("check")}); }}
QCheckBox::indicator:indeterminate {{ background: {T.LAVENDER}; border-color: {T.LAVENDER}; }}
QListWidget#cards {{ background: transparent; border: 0; outline: 0; }}
QListWidget#cards::item {{ background: transparent; border: 0; }}
QListWidget#cards::item:selected {{ background: transparent; }}
QFrame#wcard {{ background: white; border: 1px solid #e2dde0; border-radius: 14px; }}
QFrame#wcard:hover {{ border-color: {T.LAVENDER}; }}
QFrame#wcard[sel="true"] {{ background: #f3f0f8; border: 2px solid {T.PURPLE}; }}
QFrame#wcard QLabel {{ background: transparent; border: 0; }}
QLabel#quote {{ font-family: 'Noto Serif', Georgia, serif; font-style: italic; font-size: 13px; color: {T.MUTED};
    background: {T.PAPER}; border-radius: 8px; padding: 6px 10px; }}
QTreeWidget {{ background: white; border: 1px solid #e2dde0; border-radius: 14px; padding: 6px; outline: 0; }}
QTreeWidget::item {{ padding: 5px 2px; border: 0; }}
QTreeWidget::indicator {{ width: 15px; height: 15px; border-radius: 5px; border: 1px solid {T.LAVENDER}; background: white; }}
QTreeWidget::indicator:checked {{ background: {T.PURPLE}; border-color: {T.PURPLE}; image: url({ui_image("check")}); }}
QTreeWidget::indicator:indeterminate {{ background: {T.LAVENDER}; border-color: {T.LAVENDER}; }}
QTreeWidget::item:selected {{ background: #ece8f3; color: {T.INK}; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; color: {T.MUTED}; border: 0; border-bottom: 1px solid {T.SIDEBAR};
    padding: 6px 8px; font-weight: normal; font-size: 12px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px 2px; }}
QScrollBar::handle:vertical {{ background: {T.LAVENDER}; border-radius: 3px; min-height: 40px; }}
QScrollBar::handle:vertical:hover {{ background: {T.PURPLE}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; width: 0; background: none; }}
QScrollBar:horizontal {{ height: 0; }}
"""




class ReviewPage(QWidget):
    speak = Signal(str)

    def __init__(self, book):
        super().__init__()
        self.book = book
        self.queue = []
        self.done = 0
        self.ielts_only = False
        self.setObjectName("review")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet(f"QWidget#review {{ background: {T.PAPER}; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(40, 24, 40, 30)
        lay.setSpacing(16)
        top = QHBoxLayout()
        self.progress = QLabel()
        self.progress.setStyleSheet(f"color: {T.MUTED}; font-size: 13px;")
        self.chk = QCheckBox("只复习雅思词")
        self.chk.toggled.connect(self._toggle_ielts)
        self.spell_mode = False
        self.mode_btns = []
        mode_box = QHBoxLayout()
        mode_box.setSpacing(4)
        for i, name in enumerate(("认词", "拼写")):
            b = QPushButton(name)
            b.setCheckable(True)
            b.setChecked(i == 0)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setStyleSheet(f"QPushButton {{ border: 0; border-radius: 13px; padding: 4px 14px; background: {T.SIDEBAR}; color: {T.INK}; }}"
                            f"QPushButton:hover {{ background: {T.LAVENDER}; }}"
                            f"QPushButton:checked {{ background: {T.PURPLE}; color: white; }}")
            b.clicked.connect(lambda _=False, x=i: self.set_mode(x == 1))
            mode_box.addWidget(b)
            self.mode_btns.append(b)
        top.addWidget(self.progress, 1)
        top.addLayout(mode_box)
        top.addSpacing(16)
        top.addWidget(self.chk)
        lay.addLayout(top)
        lay.addStretch(1)

        self.card = QFrame()
        self.card.setStyleSheet("QFrame#card { background: white; border: 1px solid #e2dde0; border-radius: 20px; } QLabel { background: transparent; }")
        self.card.setObjectName("card")
        from PySide6.QtWidgets import QGraphicsDropShadowEffect
        from PySide6.QtGui import QColor
        sh = QGraphicsDropShadowEffect(self.card)
        sh.setBlurRadius(36)
        sh.setOffset(0, 6)
        sh.setColor(QColor(19, 9, 45, 40))
        self.card.setGraphicsEffect(sh)
        self.card.setFixedWidth(600)
        cl = QVBoxLayout(self.card)
        cl.setContentsMargins(36, 26, 36, 28)
        cl.setSpacing(12)
        row = QHBoxLayout()
        self.word = QLabel()
        self.word.setStyleSheet(f"font-family: 'Noto Serif', Georgia, serif; font-size: 40px; color: {T.INK};")
        self.phon = QLabel()
        self.phon.setStyleSheet(f"color: {T.MUTED}; font-size: 15px;")
        self.tags = QWidget()           # 每个标签一个小胶囊（雅思高频 / 雅思 / 四级…分开显示）
        self.tags_lay = QHBoxLayout(self.tags)
        self.tags_lay.setContentsMargins(0, 0, 0, 0)
        self.tags_lay.setSpacing(6)
        from icons import speaker_icon
        from PySide6.QtCore import QSize
        self.say = QPushButton()
        self.say.setIcon(speaker_icon(T.PURPLE))
        self.say.setIconSize(QSize(22, 22))
        self.say.setFixedSize(34, 34)
        self.say.setToolTip("听发音")
        self.say.setObjectName("say")
        self.say.clicked.connect(lambda: self.speak.emit(self.cur["word"]) if getattr(self, "cur", None) else None)
        row.addWidget(self.word)
        row.addWidget(self.phon)
        row.addWidget(self.say, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch(1)
        cl.addLayout(row)
        trow = QHBoxLayout()            # 标签单独一行，放在单词下面，不挤单词
        trow.setContentsMargins(0, 0, 0, 0)
        trow.addWidget(self.tags)
        trow.addStretch(1)
        cl.addLayout(trow)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setTextFormat(Qt.TextFormat.RichText)
        self.hint.setStyleSheet(f"font-family: 'Noto Serif', Georgia, serif; font-size: 15px; color: {T.INK}; background: {T.PAPER}; border-left: 3px solid {T.LAVENDER}; border-radius: 10px; padding: 12px 16px;")
        cl.addWidget(self.hint)
        self.answer = QWidget()
        al = QVBoxLayout(self.answer)
        al.setContentsMargins(0, 4, 0, 0)
        al.setSpacing(8)
        self.trans = QLabel()
        self.trans.setWordWrap(True)
        self.trans.setStyleSheet(f"font-size: 16px; color: {T.INK};")
        self.sent_zh = QLabel()
        self.sent_zh.setWordWrap(True)
        self.sent_zh.setStyleSheet(f"font-size: 14px; color: {T.MUTED};")
        al.addWidget(self.trans)
        al.addWidget(self.sent_zh)
        cl.addWidget(self.answer)
        # 拼写模式：看中文和音标，把单词拼出来
        self.spell = QWidget()
        sl = QVBoxLayout(self.spell)
        sl.setContentsMargins(0, 6, 0, 0)
        sl.setSpacing(8)
        self.spell_in = QLineEdit()
        self.spell_in.setPlaceholderText("")
        self.spell_in.setStyleSheet(f"QLineEdit {{ background: white; border: 1px solid {T.LAVENDER}; border-radius: 20px;"
                                    f" padding: 8px 18px; font-family: 'Noto Serif', Georgia, serif; font-size: 22px; }}"
                                    f"QLineEdit:focus {{ border: 1px solid {T.PURPLE}; }}")
        self.spell_in.returnPressed.connect(self.spell_enter)
        self.spell_fb = QLabel()
        self.spell_fb.setTextFormat(Qt.TextFormat.RichText)
        self.spell_fb.setWordWrap(True)
        self.spell_fb.setStyleSheet("font-size: 15px;")
        sl.addWidget(self.spell_in)
        sl.addWidget(self.spell_fb)
        cl.addWidget(self.spell)
        self.spell.hide()
        lay.addWidget(self.card, 0, Qt.AlignmentFlag.AlignHCenter)

        self.btn_show = QPushButton("显示答案（空格）")
        self.btn_show.setProperty("kind", "dark")
        self.btn_show.setFixedSize(220, 44)
        self.btn_show.setStyleSheet("border-radius: 22px; font-size: 15px;")
        self.btn_show.clicked.connect(self.reveal)
        self.grades = QWidget()
        gl = QHBoxLayout(self.grades)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setSpacing(12)
        self.btn_grade = []
        for i, (txt, kind) in enumerate((("忘了 (1)", "dark"), ("模糊 (2)", "soft"), ("记得 (3)", "primary"))):
            b = QPushButton(txt)
            b.setProperty("kind", kind)
            b.setFixedSize(160, 44)
            b.setStyleSheet("border-radius: 22px; font-size: 14px;")
            b.clicked.connect(lambda _=False, g=i: self.grade(g))
            gl.addWidget(b)
            self.btn_grade.append(b)
        self.btn_spell = QPushButton("检查（回车）")
        self.btn_spell.setProperty("kind", "dark")
        self.btn_spell.setFixedSize(220, 44)
        self.btn_spell.setStyleSheet("border-radius: 22px; font-size: 15px;")
        self.btn_spell.clicked.connect(self.spell_enter)
        self.btn_spell.hide()
        lay.addWidget(self.btn_show, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(self.btn_spell, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(self.grades, 0, Qt.AlignmentFlag.AlignHCenter)
        self.empty = QLabel()
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setStyleSheet(f"font-size: 16px; color: {T.MUTED};")
        lay.addWidget(self.empty)
        lay.addStretch(2)

    def _toggle_ielts(self, on):
        self.ielts_only = on
        self.reload()

    def reload(self):
        self.queue = self.book.due_words(self.ielts_only)
        self.done = 0
        self.show_next()

    def show_next(self):
        total = self.done + len(self.queue)
        if not self.queue:
            self.card.hide()
            self.btn_show.hide()
            self.btn_spell.hide()
            self.grades.hide()
            n = self.book.count(self.ielts_only)
            self.empty.setText("单词本还是空的。玩游戏时点一下生词，再点「收藏」就会出现在这里。" if n == 0
                               else f"今天要复习的都复习完了（本轮 {self.done} 个）。明天再来！")
            self.empty.show()
            self.progress.setText("")
            return
        w = self.book.get(self.queue[0])
        if w is None:                 # 这个词刚被删掉了：跳过
            self.queue.pop(0)
            return self.show_next()
        self.empty.hide()
        self.card.show()
        self.cur = w
        self.progress.setText(f"第 {self.done + 1} / {total} 个" + ("" if self.spell_mode else "　·　先回想意思，再点显示答案"))
        self.word.setText(w["word"])
        self.word.show()
        self.phon.setText(f"/{w['phonetic']}/" if w["phonetic"] else "")
        self.phon.show()
        from dictionary import tag_names
        while self.tags_lay.count():
            it = self.tags_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        names = tag_names(w["tags"] or "")[:4]
        for t in names:
            b = QLabel(t)
            orange = t == "雅思高频"
            b.setFixedHeight(22)
            b.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            b.setStyleSheet(f"background: {T.ACCENT if orange else T.SIDEBAR}; color: {'white' if orange else T.NAV}; "
                            "padding: 0 10px; font-size: 12px; border-radius: 11px;")
            self.tags_lay.addWidget(b)
        self.tags.setVisible(bool(names))
        sen = w["sentence"] or ""
        if sen:
            import re
            pat = re.compile(r"\b(" + re.escape(w["word"]) + r"\w*)", re.I)
            self.hint.setText(pat.sub(r"<b>\1</b>", html.escape(sen)))
            self.hint.show()
        else:
            self.hint.hide()
        self.trans.setText("\n".join(l for l in (w["translation"] or "").splitlines()[:5]))
        self.sent_zh.setText(w["sentence_zh"] or "")
        for lab in (self.hint, self.trans, self.sent_zh):
            lab.setFixedHeight(lab.heightForWidth(528) if lab.text() else 0)
        self.answer.hide()
        self.grades.hide()
        if self.spell_mode:
            self._setup_spell(w)
        else:
            self.spell.hide()
            self.btn_spell.hide()
            self.btn_show.show()

    def reveal(self):
        if not self.queue:
            return
        self.answer.show()
        self.btn_show.hide()
        self.grades.show()
        now = time.time()
        for g, b, base in zip(range(3), self.btn_grade, ("忘了", "模糊", "记得")):
            nxt = srs.schedule(self.cur, g, now)
            b.setText(f"{base}　{srs.describe(nxt['due'] - now)}")

    def grade(self, g):
        if not self.queue:
            return
        if self.book.get(self.cur["word"]) is None:   # 复习途中这个词被删了
            self.queue.pop(0)
            return self.show_next()
        fields = srs.schedule(self.cur, g)
        self.book.update_schedule(self.cur["word"], fields)
        word = self.queue.pop(0)
        if g == 0:
            self.queue.append(word)   # 忘了的这一轮末尾再考一次
        else:
            self.done += 1
        self.show_next()

    # ---------- 拼写模式 ----------
    def set_mode(self, spell):
        self.spell_mode = spell
        for i, b in enumerate(self.mode_btns):
            b.setChecked((i == 1) == spell)
        self.reload()

    def _setup_spell(self, w):
        """题目：中文意思 + 挖空的原句（不给首字母、不给音标）；答案先藏起来。"""
        import re
        word = w["word"]
        self._spell_answer = word
        self._spell_done = False
        self.word.setText("")           # 不显示横线（不暴露字母个数），检查后才出现单词
        self.word.hide()
        self.phon.hide()
        self.say.setVisible(True)
        sen = w["sentence"] or ""
        if sen:
            pat = re.compile(r"\b(" + re.escape(word) + r"\w*)", re.I)
            self.hint.setText(pat.sub("<b>_____</b>", html.escape(sen)))
            self.hint.setFixedHeight(self.hint.heightForWidth(528))
            self.hint.show()
        else:
            self.hint.hide()
        self.answer.show()
        self.sent_zh.hide()
        self.spell_in.clear()
        self.spell_in.setReadOnly(False)
        self.spell_fb.setText("")
        self.spell.show()
        self.btn_show.hide()
        self.btn_spell.setText("检查（回车）")
        self.btn_spell.show()
        self.spell_in.setFocus()

    def spell_enter(self):
        if not self.spell_mode or not self.queue:
            return
        if self._spell_done:            # 已经检查过：回车进入下一个
            self.grade(self._spell_grade)
            return
        ans = self._spell_answer
        got = self.spell_in.text().strip()
        ok = got.lower() == ans.lower()
        if ok:                          # 拼对了：什么都不显示，直接下一个
            self.grade(2)
            return
        self._spell_grade = 0
        self._spell_done = True
        self.spell_in.setReadOnly(True)
        self.word.setText(html.escape(ans))
        self.word.show()
        self.phon.show()
        self.hint.setText(self.hint.text().replace("<b>_____</b>", f"<b>{html.escape(ans)}</b>"))
        if self.hint.isVisible():
            self.hint.setFixedHeight(self.hint.heightForWidth(528))
        self.sent_zh.setVisible(bool(self.sent_zh.text()))
        if got:
            marked = "".join(
                (html.escape(c) if i < len(ans) and c.lower() == ans[i].lower()
                 else f"<span style='color:{T.ACCENT}; text-decoration: underline'>{html.escape(c)}</span>")
                for i, c in enumerate(got))
            self.spell_fb.setText(f"{marked}　→　<b>{html.escape(ans)}</b>")
        else:
            self.spell_fb.setText("")
        self.btn_spell.setText("下一个（回车）")

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key.Key_Space and self.btn_show.isVisible():
            self.reveal()
        elif self.grades.isVisible() and k in (Qt.Key.Key_1, Qt.Key.Key_2, Qt.Key.Key_3):
            self.grade(k - Qt.Key.Key_1)
        else:
            super().keyPressEvent(e)


class WordCard(QFrame):
    """单词本里的一张卡片：单词、音标、发音、标签、释义、游戏原句。"""
    speak = Signal(str)

    def __init__(self, row):
        super().__init__()
        from icons import speaker_icon
        from PySide6.QtCore import QSize
        w, ph, tr, tags, sen, sen_zh, at = row
        self.word = w
        self.setObjectName("wcard")
        self.setProperty("sel", "false")
        hi = "ielts_hi" in (tags or "")
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 14, 20, 14)
        v.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(10)
        lw = QLabel(html.escape(w))
        lw.setStyleSheet(f"font-family: 'Noto Serif', Georgia, serif; font-size: 22px; color: {T.ACCENT if hi else T.INK};"
                         + (" font-weight: bold;" if hi else ""))
        top.addWidget(lw)
        if ph:
            lp = QLabel(f"/{ph}/")
            lp.setStyleSheet(f"color: {T.MUTED}; font-size: 13px;")
            top.addWidget(lp)
        say = QPushButton()
        say.setObjectName("say")
        say.setIcon(speaker_icon(T.PURPLE))
        say.setIconSize(QSize(18, 18))
        say.setFixedSize(28, 28)
        say.setToolTip("听发音")
        say.clicked.connect(lambda: self.speak.emit(w))
        top.addWidget(say)
        top.addStretch(1)
        from dictionary import tag_names
        for t in tag_names(tags or "")[:4]:
            b = QLabel(t)
            orange = t == "雅思高频"
            b.setStyleSheet(f"background: {T.ACCENT if orange else T.SIDEBAR}; color: {'white' if orange else T.NAV};"
                            " border-radius: 10px; padding: 2px 9px; font-size: 11px;")
            top.addWidget(b)
        when = QLabel(time.strftime("%m-%d", time.localtime(at or 0)))
        when.setStyleSheet(f"color: {T.LAVENDER}; font-size: 12px; padding-left: 6px;")
        top.addWidget(when)
        v.addLayout(top)
        mean = QLabel(html.escape("；".join(l for l in (tr or "").splitlines()[:3])))
        mean.setWordWrap(True)
        mean.setStyleSheet(f"color: {T.INK}; font-size: 14px;")
        v.addWidget(mean)
        if sen:
            import re
            pat = re.compile(r"\b(" + re.escape(w) + r"\w*)", re.I)
            q = QLabel(pat.sub(rf"<b style='color:{T.PURPLE}'>\1</b>", html.escape(sen)))
            q.setTextFormat(Qt.TextFormat.RichText)
            q.setWordWrap(True)
            q.setObjectName("quote")
            q.setToolTip(sen_zh or "")
            v.addWidget(q)

    def set_selected(self, on):
        self.setProperty("sel", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)


class ListPage(QWidget):
    speak = Signal(str)
    unit = "个"

    def __init__(self, book, ielts_only=False):
        super().__init__()
        from PySide6.QtWidgets import QListWidget
        self.book, self.ielts_only = book, ielts_only
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 20, 32, 20)
        lay.setSpacing(14)
        bar = QHBoxLayout()
        self.search = make_search("搜索单词、中文意思或原句…")
        self.search.textChanged.connect(self.reload)
        self.count = QLabel()
        self.count.setStyleSheet(f"color: {T.MUTED};")
        self.btn_del = QPushButton("删除选中")
        self.btn_del.setProperty("kind", "ghost")
        self.btn_del.clicked.connect(self.delete)
        bar.addWidget(self.search, 1)
        self.hi_only = False
        if ielts_only:
            # 「只看雅思词」页：可以切换 全部雅思 / 只看高频
            for i, name in enumerate(("全部雅思", "只看高频")):
                b = QPushButton(name)
                b.setCheckable(True)
                b.setChecked(i == 0)
                b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                b.setStyleSheet(f"QPushButton {{ border: 0; border-radius: 13px; padding: 4px 14px; background: {T.SIDEBAR}; color: {T.INK}; }}"
                                f"QPushButton:hover {{ background: {T.LAVENDER}; }}"
                                f"QPushButton:checked {{ background: {T.ACCENT if i else T.PURPLE}; color: white; }}")
                b.clicked.connect(lambda _=False, x=i: self._set_hi(x == 1))
                bar.addWidget(b)
                setattr(self, f"_hi_btn{i}", b)
        bar.addSpacing(8)
        bar.addWidget(self.count)
        bar.addWidget(self.btn_del)
        lay.addLayout(bar)
        self.list = QListWidget()
        self.list.setObjectName("cards")
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.list.setSpacing(5)
        self.list.itemSelectionChanged.connect(self._sel_changed)
        self.list.installEventFilter(self)
        lay.addWidget(self.list, 1)
        self.empty = QLabel()
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setStyleSheet(f"color: {T.MUTED}; font-size: 15px;")
        lay.addWidget(self.empty, 1)

    def _set_hi(self, on):
        self.hi_only = on
        self._hi_btn0.setChecked(not on)
        self._hi_btn1.setChecked(on)
        self.reload()

    def rows(self):
        rows = self.book.all(self.ielts_only)
        if self.hi_only:
            rows = [r for r in rows if "ielts_hi" in (r[3] or "")]
        q = self.search.text().strip().lower()
        if q:
            rows = [r for r in rows if q in r[0].lower() or q in (r[2] or "") or q in (r[4] or "").lower()]
        return rows

    def reload(self):
        from PySide6.QtWidgets import QListWidgetItem
        rows = self.rows()
        self.list.clear()
        width = self._card_width()
        for r in rows:
            it = QListWidgetItem()
            it.setData(Qt.ItemDataRole.UserRole, r[0])
            card = self.make_card(r)
            self._fit(it, card, width)
            self.list.addItem(it)
            self.list.setItemWidget(it, card)
        has = bool(rows)
        self.list.setVisible(has)
        self.empty.setVisible(not has)
        if not has:
            self.empty.setText(self.empty_text())
        self.count.setText(f"共 {len(rows)} {self.unit}")
        self._sel_changed()
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, self._refit)

    def _refit(self):
        width = self._card_width()
        for i in range(self.list.count()):
            it = self.list.item(i)
            card = self.list.itemWidget(it)
            if card:
                self._fit(it, card, width)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        width = self._card_width()
        for i in range(self.list.count()):
            it = self.list.item(i)
            card = self.list.itemWidget(it)
            if card:
                self._fit(it, card, width)

    def _card_width(self):
        vw = self.list.viewport().width() if self.list.isVisible() else self.width() - 64
        return max(300, vw - 2 * self.list.spacing() - 2)

    @staticmethod
    def _fit(it, card, width):
        from PySide6.QtCore import QSize
        card.setFixedWidth(width)
        card.ensurePolished()
        for ch in card.findChildren(QWidget):
            ch.ensurePolished()
        lay = card.layout()
        lay.invalidate()
        lay.activate()
        h = lay.totalHeightForWidth(width) if lay.hasHeightForWidth() else lay.sizeHint().height()
        card.setFixedHeight(h)
        it.setSizeHint(QSize(width, h))

    def make_card(self, r):
        card = WordCard(r)
        card.speak.connect(self.speak)
        return card

    def empty_text(self):
        return ("没找到包含这个词的单词。" if self.search.text().strip() else
                "这里还没有单词。玩游戏时点一下生词，再点「收藏单词」就会出现在这里。")

    def _sel_changed(self):
        n = 0
        for i in range(self.list.count()):
            it = self.list.item(i)
            sel = it.isSelected()
            n += sel
            card = self.list.itemWidget(it)
            if card:
                card.set_selected(sel)
        self.btn_del.setText(f"删除选中（{n}）" if n else "删除选中")
        self.btn_del.setEnabled(bool(n))

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if obj is self.list and e.type() == QEvent.Type.KeyPress and e.key() == Qt.Key.Key_Delete:
            self.delete()
            return True
        return False

    def delete(self):
        words = {it.data(Qt.ItemDataRole.UserRole) for it in self.list.selectedItems()}
        if not words:
            return
        if QMessageBox.question(self, "删除", f"确定从单词本删除这 {len(words)} 个词吗？") == QMessageBox.StandardButton.Yes:
            for w in words:
                self.book.remove(w)
            self.reload()


class SentenceCard(QFrame):
    """收藏句子的一张卡片：说话人、英文、中文、日期。"""

    def __init__(self, row):
        super().__init__()
        en, zh, sp, at = row
        self.setObjectName("wcard")
        self.setProperty("sel", "false")
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 14, 20, 14)
        v.setSpacing(6)
        top = QHBoxLayout()
        who = QLabel(html.escape(sp.upper()) if sp else "")
        who.setStyleSheet(f"color: {T.MUTED}; font-size: 11px; letter-spacing: 1px;")
        when = QLabel(time.strftime("%m-%d %H:%M", time.localtime(at or 0)))
        when.setStyleSheet(f"color: {T.LAVENDER}; font-size: 12px;")
        top.addWidget(who)
        top.addStretch(1)
        top.addWidget(when)
        v.addLayout(top)
        e = QLabel(html.escape(en))
        e.setWordWrap(True)
        e.setStyleSheet(f"font-family: 'Noto Serif', Georgia, serif; font-size: 17px; color: {T.INK};")
        v.addWidget(e)
        z = QLabel(html.escape(zh or ""))
        z.setWordWrap(True)
        z.setStyleSheet(f"font-size: 14px; color: {T.MUTED};")
        v.addWidget(z)

    def set_selected(self, on):
        self.setProperty("sel", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)


class SentencePage(ListPage):
    """收藏的句子：和单词页一样的卡片、搜索、删除。"""
    unit = "句"

    def __init__(self, book):
        super().__init__(book)
        self.search.setPlaceholderText("搜索英文、中文或说话人…")

    def rows(self):
        rows = self.book.sentences()
        q = self.search.text().strip().lower()
        if q:
            rows = [r for r in rows if q in (r[0] + " " + (r[1] or "") + " " + (r[2] or "")).lower()]
        return rows

    def make_card(self, r):
        return SentenceCard(r)

    def empty_text(self):
        return ("没找到包含这个词的句子。" if self.search.text().strip() else
                "这里还没有句子。查词时点「收藏这句」，或者在小窗上点右键选「收藏这句」，就会出现在这里。")

    def delete(self):
        keys = {it.data(Qt.ItemDataRole.UserRole) for it in self.list.selectedItems()}
        if not keys:
            return
        if QMessageBox.question(self, "删除", f"确定删除这 {len(keys)} 句收藏吗？") == QMessageBox.StandardButton.Yes:
            for k in keys:
                self.book.remove_sentence(k)
            self.reload()


class HistoryPage(QWidget):
    showLine = Signal(dict)
    saveSentence = Signal(dict)
    WEEK = "一二三四五六日"

    def __init__(self, history):
        super().__init__()
        from PySide6.QtWidgets import QTreeWidget
        self.history = history
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 16)
        bar = QHBoxLayout()
        tip = QLabel("按天分组，点日期左边的小三角展开。勾选想要的天或句子，再点下面的「导出勾选的」或「删除勾选的」。双击一句可以放回翻译小窗查词。")
        tip.setWordWrap(True)
        tip.setStyleSheet(f"color: {T.MUTED};")
        bar.addWidget(tip, 1)
        self.search = make_search("搜索英文、中文或说话人…")
        self.search.textChanged.connect(self.reload)
        bar.addWidget(self.search)
        lay.addLayout(bar)
        bar2 = QHBoxLayout()
        self.sel_all = QCheckBox("全选")
        self.sel_all.toggled.connect(self._check_all)
        self.count = QLabel()
        self.count.setStyleSheet(f"color: {T.MUTED};")
        b0 = QPushButton("导出勾选的")
        b0.setProperty("kind", "primary")
        b0.clicked.connect(self.export_selected)
        b3 = QPushButton("全部导出")
        b3.clicked.connect(lambda: self.export(self.history.items, "全部"))
        b1 = QPushButton("删除勾选的")
        b1.clicked.connect(self.delete)
        b2 = QPushButton("清空全部")
        b2.clicked.connect(self.clear)
        bar2.addWidget(self.sel_all)
        bar2.addWidget(self.count, 1)
        for x in (b0, b3, b1, b2):
            bar2.addWidget(x)
        self.tree = QTreeWidget()
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._context)
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["时间", "英文原文", "中文翻译"])
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.setWordWrap(True)
        self.tree.setUniformRowHeights(False)
        self.tree.setAlternatingRowColors(False)
        h = self.tree.header()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        h.resizeSection(0, 170)
        h.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        h.setStretchLastSection(True)
        self.tree.itemDoubleClicked.connect(self._pick)
        self.tree.installEventFilter(self)
        self.tree.itemChanged.connect(lambda *_: self._update_count())
        lay.addWidget(self.tree)
        lay.addLayout(bar2)

    def _check_all(self, on):
        st = Qt.CheckState.Checked if on else Qt.CheckState.Unchecked
        for i in range(self.tree.topLevelItemCount()):
            self.tree.topLevelItem(i).setCheckState(0, st)
        self._update_count()

    def _update_count(self):
        n = len(self._checked())
        self.count.setText(f"已勾选 {n} 句" if n else "勾选某一天 = 选中这一天全部；也可以只勾其中几句")

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if obj is self.tree and e.type() == QEvent.Type.KeyPress and e.key() == Qt.Key.Key_Delete:
            self.delete()
            return True
        return False

    def reload(self):
        from PySide6.QtWidgets import QTreeWidgetItem
        from PySide6.QtGui import QColor
        self.tree.blockSignals(True)
        self.tree.clear()
        days = {}
        order = []
        q = self.search.text().strip().lower()
        for it in reversed(self.history.items):
            if q and q not in (it["en"] + " " + it.get("zh", "") + " " + (it.get("speaker") or "")).lower():
                continue
            d = time.strftime("%Y-%m-%d", time.localtime(it["t"]))
            if d not in days:
                days[d] = []
                order.append(d)
            days[d].append(it)
        today = time.strftime("%Y-%m-%d")
        yest = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
        for i, d in enumerate(order):
            lt = time.strptime(d, "%Y-%m-%d")
            name = "今天" if d == today else "昨天" if d == yest else f"{lt.tm_mon}月{lt.tm_mday}日"
            top = QTreeWidgetItem([f"{name}（星期{self.WEEK[lt.tm_wday]}）", f"{len(days[d])} 句", ""])
            f = top.font(0)
            f.setBold(True)
            for c in range(3):
                top.setFont(c, f)
                top.setBackground(c, QColor("#f1eef3"))
            top.setData(0, Qt.ItemDataRole.UserRole, ("day", d))
            top.setFlags(top.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsAutoTristate)
            top.setCheckState(0, Qt.CheckState.Unchecked)
            self.tree.addTopLevelItem(top)
            for it in days[d]:
                en = (f"{it['speaker']}：" if it.get("speaker") else "") + it["en"]
                ch = QTreeWidgetItem([time.strftime("%H:%M", time.localtime(it["t"])), en, it["zh"]])
                ch.setData(0, Qt.ItemDataRole.UserRole, ("line", it))
                ch.setFlags(ch.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                ch.setCheckState(0, Qt.CheckState.Unchecked)
                ch.setToolTip(1, en)
                ch.setToolTip(2, it["zh"])
                top.addChild(ch)
            top.setExpanded(i == 0 or bool(q))      # 只展开最近一天；搜索时全部展开
        self.tree.blockSignals(False)
        self.sel_all.blockSignals(True)
        self.sel_all.setChecked(False)
        self.sel_all.blockSignals(False)
        self._update_count()
        if q and not order:
            self.count.setText("没找到包含这个词的句子")

    def _day_items(self, d):
        return [it for it in self.history.items if time.strftime("%Y-%m-%d", time.localtime(it["t"])) == d]

    def _checked(self):
        out = []
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            for j in range(top.childCount()):
                ch = top.child(j)
                if ch.checkState(0) == Qt.CheckState.Checked:
                    out.append(ch.data(0, Qt.ItemDataRole.UserRole)[1])
        return sorted(out, key=lambda it: it["t"])

    def _selected(self):
        items, seen = [], set()
        for sel in self.tree.selectedItems():
            kind, val = sel.data(0, Qt.ItemDataRole.UserRole)
            group = ([sel.child(i).data(0, Qt.ItemDataRole.UserRole)[1] for i in range(sel.childCount())]
                     if kind == "day" else [val])
            for it in group:
                if id(it) not in seen:
                    seen.add(id(it))
                    items.append(it)
        return sorted(items, key=lambda it: it["t"])

    def _context(self, pos):
        from PySide6.QtWidgets import QMenu
        item = self.tree.itemAt(pos)
        if not item:
            return
        if not item.isSelected():
            self.tree.clearSelection()
            item.setSelected(True)
        kind, val = item.data(0, Qt.ItemDataRole.UserRole)
        m = QMenu(self)
        if kind == "line":
            m.addAction("收藏这句").triggered.connect(lambda: self.saveSentence.emit(val))
            m.addSeparator()
        if kind == "day":
            m.addAction("导出这一天").triggered.connect(lambda: self.export(self._day_items(val), val))
        m.addAction("导出勾选的").triggered.connect(self.export_selected)
        m.addAction("删除勾选的").triggered.connect(self.delete)
        m.exec(self.tree.viewport().mapToGlobal(pos))

    def export_selected(self):
        items = self._checked() or self._selected()
        if not items:
            QMessageBox.information(self, "导出", "先勾选要导出的某几天或某几句。")
            return
        days = sorted({time.strftime("%m%d", time.localtime(it["t"])) for it in items})
        label = days[0] if len(days) == 1 else f"{days[0]}-{days[-1]}"
        self.export(items, label)

    def export(self, items, label):
        if not items:
            QMessageBox.information(self, "导出", "没有可以导出的记录。")
            return
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        os.makedirs(EXPORT_DIR, exist_ok=True)
        path = os.path.join(EXPORT_DIR, f"翻译历史_{label}_{time.strftime('%Y%m%d_%H%M')}.xlsx")
        wb = Workbook()
        ws = wb.active
        ws.title = "翻译历史"
        ws.append(["日期", "时间", "说话人", "英文原文", "中文翻译"])
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="5E4E8C")
        for it in sorted(items, key=lambda x: x["t"]):
            lt = time.localtime(it["t"])
            ws.append([time.strftime("%Y-%m-%d", lt), time.strftime("%H:%M", lt), it.get("speaker", ""), it["en"], it["zh"]])
        for col, wdt in zip("ABCDE", (12, 8, 14, 60, 50)):
            ws.column_dimensions[col].width = wdt
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "A2"
        try:
            wb.save(path)
        except Exception as e:
            QMessageBox.warning(self, "导出失败", str(e))
            return
        QMessageBox.information(self, "导出完成", f"已导出 {len(items)} 句到 Excel：\n{path}")
        QDesktopServices.openUrl(QUrl.fromLocalFile(EXPORT_DIR))

    def delete(self):
        items = self._checked() or self._selected()
        if not items:
            return
        if len(items) > 5 and QMessageBox.question(self, "删除", f"确定删除这 {len(items)} 条记录吗？") != QMessageBox.StandardButton.Yes:
            return
        self.history.remove(items)
        self.reload()

    def clear(self):
        if QMessageBox.question(self, "清空", "确定清空全部翻译历史吗？（单词本不受影响）") == QMessageBox.StandardButton.Yes:
            self.history.clear()
            self.reload()

    def _toggle_day(self, item, col):
        if item.data(0, Qt.ItemDataRole.UserRole)[0] == "day":
            item.setExpanded(not item.isExpanded())

    def _pick(self, item, col):
        kind, val = item.data(0, Qt.ItemDataRole.UserRole)
        if kind == "line":
            self.showLine.emit(val)


class BookWindow(QMainWindow):
    speak = Signal(str)
    showLine = Signal(dict)

    def __init__(self, book, history):
        super().__init__()
        self.book, self.history = book, history
        self.setWindowTitle("Read 1999 · 单词本")
        self.resize(1080, 700)
        central = QWidget()
        central.setObjectName("central")
        central.setStyleSheet(f"QWidget#central {{ background: {T.PAPER}; }}" + book_qss())
        v = QVBoxLayout(central)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        head = QFrame()
        head.setFixedHeight(68)
        head.setStyleSheet(f"QFrame {{ background: {T.PURPLE}; }} QLabel {{ color: white; background: transparent; }}"
                           f"QPushButton {{ color: white; background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.35); border-radius: 16px; padding: 7px 16px; }}"
                           f"QPushButton:hover {{ background: rgba(255,255,255,.18); border-color: white; }}")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(28, 0, 28, 0)
        title = QLabel("Word Book · 单词本")
        title.setStyleSheet("font-family: 'Noto Serif', Georgia, serif; font-size: 24px;")
        hl.addWidget(title, 1)
        b1 = QPushButton("导出 Excel")
        b1.clicked.connect(lambda: self.export("xlsx"))
        b2 = QPushButton("导出到 Anki")
        b2.clicked.connect(lambda: self.export("anki"))
        hl.addWidget(b1)
        hl.addWidget(b2)
        v.addWidget(head)

        nav = QFrame()
        nav.setFixedHeight(44)
        nav.setStyleSheet(f"QFrame {{ background: {T.NAV}; }}"
                          f"QPushButton {{ color: {T.LAVENDER}; background: transparent; border: 0; border-radius: 0;"
                          f" border-bottom: 2px solid transparent; padding: 10px 2px; font-size: 14px; }}"
                          f"QPushButton:hover {{ color: white; background: transparent; }}"
                          f"QPushButton[on=\"true\"] {{ color: white; border-bottom: 2px solid {T.ACCENT}; }}")
        nl = QHBoxLayout(nav)
        nl.setContentsMargins(28, 0, 28, 0)
        nl.setSpacing(16)
        nl.addStretch(1)                 # 标签放在右边
        self.tabs = []
        for i, name in enumerate(("今日复习", "全部单词", "只看雅思词", "收藏句子", "翻译历史")):
            b = QPushButton(name)
            b.clicked.connect(lambda _=False, k=i: self.go(k))
            nl.addWidget(b)
            self.tabs.append(b)
        v.addWidget(nav)

        self.stack = QStackedWidget()
        self.review = ReviewPage(book)
        self.review.speak.connect(self.speak)
        self.all = ListPage(book)
        self.ielts = ListPage(book, ielts_only=True)
        self.all.speak.connect(self.speak)
        self.ielts.speak.connect(self.speak)
        self.sents = SentencePage(book)
        self.hist = HistoryPage(history)
        self.hist.showLine.connect(self.showLine)
        self.hist.saveSentence.connect(self.save_history_line)
        for w in (self.review, self.all, self.ielts, self.sents, self.hist):
            self.stack.addWidget(w)
        v.addWidget(self.stack, 1)
        self.setCentralWidget(central)
        from PySide6.QtGui import QShortcut, QKeySequence
        QShortcut(QKeySequence.StandardKey.Find, self, activated=self.focus_search)
        self.go(0)

    def focus_search(self):
        page = self.stack.currentWidget()
        if page is self.review:
            self.go(1)
            page = self.all
        if hasattr(page, "search"):
            page.search.setFocus()
            page.search.selectAll()

    def go(self, k):
        self.stack.setCurrentIndex(k)
        for i, b in enumerate(self.tabs):
            b.setProperty("on", "true" if i == k else "false")
            b.style().unpolish(b)
            b.style().polish(b)
        self.refresh_tabs()
        [self.review.reload, self.all.reload, self.ielts.reload, self.sents.reload, self.hist.reload][k]()
        if k == 0:
            self.review.setFocus()

    def refresh_tabs(self):
        due = len(self.book.due_words())
        self.tabs[0].setText(f"今日复习 · {due}")
        self.tabs[1].setText(f"全部单词 · {self.book.count()}")
        self.tabs[2].setText(f"只看雅思词 · {self.book.count(True)}")
        self.tabs[3].setText(f"收藏句子 · {self.book.count_sentences()}")

    def reload_current(self):
        """小窗里收藏了东西时，正在看的列表页跟着更新（复习页不打断）。"""
        page = self.stack.currentWidget()
        if page in (self.all, self.ielts, self.sents):
            page.reload()

    def save_history_line(self, item):
        if self.book.has_sentence(item["en"]):
            QMessageBox.information(self, "收藏这句", "这句已经收藏过了。")
            return
        self.book.add_sentence(item["en"], item.get("zh", ""), item.get("speaker", ""))
        self.refresh_tabs()

    def open_at(self, k=0):
        """打开单词本；已经开着但被别的窗口挡住或最小化了，就把它拉到最前面。"""
        was_open = self.isVisible()
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()
        import winutil
        winutil.bring_to_front(int(self.winId()))
        if was_open:
            self.refresh_tabs()          # 已经开着：停在你正在看的那页，不跳回复习
        else:
            self.go(k)

    def export(self, kind):
        if self.stack.currentWidget() is self.sents:
            return self.export_sentences(kind)
        ielts = self.stack.currentIndex() == 2
        rows = self.book.all(ielts)
        if ielts and self.ielts.hi_only:
            rows = [r for r in rows if "ielts_hi" in (r[3] or "")]
        if not rows:
            QMessageBox.information(self, "导出", "这一页没有可以导出的单词。" if ielts else "单词本是空的，先收藏几个词吧。")
            return
        os.makedirs(EXPORT_DIR, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M")
        suffix = "_雅思" if ielts else ""
        try:
            if kind == "xlsx":
                path = os.path.join(EXPORT_DIR, f"单词本{suffix}_{stamp}.xlsx")
                export_excel(rows, path)
                msg = f"已导出 {len(rows)} 个词到 Excel：\n{path}"
            else:
                path = os.path.join(EXPORT_DIR, f"Anki导入{suffix}_{stamp}.txt")
                export_anki(rows, path)
                msg = (f"已导出 {len(rows)} 个词：\n{path}\n\n导入方法：打开 Anki →「文件」→「导入」→ 选这个文件，"
                       "笔记类型选「Basic（基础）」，点导入就行。")
        except Exception as e:
            QMessageBox.warning(self, "导出失败", str(e))
            return
        QMessageBox.information(self, "导出完成", msg)
        QDesktopServices.openUrl(QUrl.fromLocalFile(EXPORT_DIR))

    def export_sentences(self, kind):
        rows = self.book.sentences()
        if not rows:
            QMessageBox.information(self, "导出", "还没有收藏句子。")
            return
        os.makedirs(EXPORT_DIR, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M")
        try:
            if kind == "xlsx":
                path = os.path.join(EXPORT_DIR, f"收藏句子_{stamp}.xlsx")
                export_sentences_excel(rows, path)
                msg = f"已导出 {len(rows)} 句到 Excel：\n{path}"
            else:
                path = os.path.join(EXPORT_DIR, f"Anki导入_句子_{stamp}.txt")
                export_sentences_anki(rows, path)
                msg = (f"已导出 {len(rows)} 句：\n{path}\n\n导入方法：打开 Anki →「文件」→「导入」→ 选这个文件，"
                       "笔记类型选「Basic（基础）」，点导入就行。")
        except Exception as e:
            QMessageBox.warning(self, "导出失败", str(e))
            return
        QMessageBox.information(self, "导出完成", msg)
        QDesktopServices.openUrl(QUrl.fromLocalFile(EXPORT_DIR))
