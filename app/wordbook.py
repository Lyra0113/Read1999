"""本地单词本（SQLite），预留复习字段给第二批。"""
import os, re, sqlite3, time
from config import DATA

PATH = os.path.join(DATA, "wordbook.db")


class WordBook:
    def __init__(self):
        self.db = sqlite3.connect(PATH, check_same_thread=False)
        self.db.execute("""create table if not exists words(
            word text primary key collate nocase, phonetic text, translation text, tags text,
            sentence text, sentence_zh text, added_at real,
            due real default 0, interval real default 0, ease real default 2.5, reps integer default 0, lapses integer default 0)""")
        self.db.execute("""create table if not exists sentences(
            en text primary key, zh text, speaker text, added_at real)""")
        self.db.commit()

    # ---- 收藏的句子 ----
    # 同一句话只存一次：比较时忽略大小写、空格和标点（识别偶尔多个空格或逗号也算同一句）
    @staticmethod
    def _skey(en):
        return re.sub(r"[^a-z0-9]", "", (en or "").lower())

    def _same_sentences(self, en):
        k = self._skey(en)
        if not k:
            return []
        return [r[0] for r in self.db.execute("select en from sentences") if self._skey(r[0]) == k]

    def has_sentence(self, en):
        return bool(self._same_sentences(en))

    def add_sentence(self, en, zh, speaker=""):
        en = " ".join((en or "").split())
        for old in self._same_sentences(en):
            self.db.execute("delete from sentences where en=?", (old,))
        self.db.execute("insert or replace into sentences(en, zh, speaker, added_at) values(?,?,?,?)",
                        (en, zh, speaker or "", time.time()))
        self.db.commit()

    def remove_sentence(self, en):
        for old in self._same_sentences(en) or [en]:
            self.db.execute("delete from sentences where en=?", (old,))
        self.db.commit()

    def sentences(self):
        return self.db.execute("select en, zh, speaker, added_at from sentences order by added_at desc").fetchall()

    def count_sentences(self):
        return self.db.execute("select count(*) from sentences").fetchone()[0]

    def refresh_tags(self, dictionary):
        """词典更新后，把单词本里旧词的标签（比如新加的“雅思高频”）也更新一下。"""
        for (word,) in self.db.execute("select word from words").fetchall():
            e = dictionary._entry(word)
            if e:
                self.db.execute("update words set tags=? where word=?", (" ".join(e["tags"]), word))
        self.db.commit()

    def has(self, word):
        return self.db.execute("select 1 from words where word=?", (word,)).fetchone() is not None

    def add(self, entry, sentence, sentence_zh):
        self.db.execute("""insert or replace into words(word, phonetic, translation, tags, sentence, sentence_zh, added_at, due)
                           values(?,?,?,?,?,?,?,?)""",
                        (entry["word"], entry["phonetic"], entry["translation"], " ".join(entry["tags"]),
                         sentence, sentence_zh, time.time(), time.time()))
        self.db.commit()

    def remove(self, word):
        self.db.execute("delete from words where word=?", (word,))
        self.db.commit()

    def get(self, word):
        r = self.db.execute("select word, phonetic, translation, tags, sentence, sentence_zh, added_at, due, interval, ease, reps, lapses "
                            "from words where word=?", (word,)).fetchone()
        if not r:
            return None
        keys = ["word", "phonetic", "translation", "tags", "sentence", "sentence_zh", "added_at", "due", "interval", "ease", "reps", "lapses"]
        return dict(zip(keys, r))

    def due_words(self, ielts_only=False, now=None):
        now = now or time.time()
        q = "select word from words where due<=?"
        if ielts_only:
            q += " and tags like '%ielts%'"
        return [r[0] for r in self.db.execute(q + " order by due", (now,))]

    def count(self, ielts_only=False):
        q = "select count(*) from words" + (" where tags like '%ielts%'" if ielts_only else "")
        return self.db.execute(q).fetchone()[0]

    def update_schedule(self, word, fields):
        self.db.execute("update words set due=?, interval=?, ease=?, reps=?, lapses=? where word=?",
                        (fields["due"], fields["interval"], fields["ease"], fields["reps"], fields["lapses"], word))
        self.db.commit()

    def all(self, ielts_only=False):
        if ielts_only:
            return self.db.execute("select word, phonetic, translation, tags, sentence, sentence_zh, added_at "
                                   "from words where tags like '%ielts%' order by (tags like '%ielts_hi%') desc, added_at desc").fetchall()
        return self.all_words()

    def all_words(self):
        return self.db.execute("select word, phonetic, translation, tags, sentence, sentence_zh, added_at "
                               "from words order by added_at desc").fetchall()


def _tag_names(tags):
    from dictionary import tag_names
    return tag_names(tags or "")


TAG_CN = {"ielts_hi": "雅思高频", "ielts": "雅思", "toefl": "托福", "cet4": "四级", "cet6": "六级", "gre": "GRE", "ky": "考研"}


def export_excel(rows, path):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "单词本"
    head = ["单词", "音标", "中文释义", "标签", "游戏原句", "原句翻译", "收藏时间"]
    ws.append(head)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="5E4E8C")
    for w, ph, tr, tags, sen, sen_zh, at in rows:
        ws.append([w, f"/{ph}/" if ph else "", tr, " ".join(_tag_names(tags)),
                   sen or "", sen_zh or "", time.strftime("%Y-%m-%d %H:%M", time.localtime(at or 0))])
    for col, width in zip("ABCDEFG", (16, 16, 40, 16, 50, 40, 18)):
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    wb.save(path)


def export_anki(rows, path):
    """Anki 可导入的文本：正面=单词+音标，背面=释义+原句。"""
    import html
    with open(path, "w", encoding="utf-8") as f:
        f.write("#separator:tab\n#html:true\n#columns:Front\tBack\tTags\n")
        for w, ph, tr, tags, sen, sen_zh, at in rows:
            front = f"<b>{html.escape(w)}</b>" + (f"<br>/{html.escape(ph)}/" if ph else "")
            back = html.escape(tr or "").replace("\n", "<br>")
            if sen:
                back += f"<br><br><i>{html.escape(sen)}</i>"
            if sen_zh:
                back += f"<br>{html.escape(sen_zh)}"
            tag = " ".join(["Read1999"] + [("雅思高频" if t == "ielts_hi" else t) for t in (tags or "").split()])
            f.write(f"{front}\t{back}\t{tag}\n".replace("\r", ""))


def export_sentences_excel(rows, path):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "收藏句子"
    ws.append(["说话人", "英文", "中文", "收藏时间"])
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="5E4E8C")
    for en, zh, sp, at in rows:
        ws.append([sp or "", en, zh or "", time.strftime("%Y-%m-%d %H:%M", time.localtime(at or 0))])
    for col, width in zip("ABCD", (14, 60, 50, 18)):
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    wb.save(path)


def export_sentences_anki(rows, path):
    """正面=英文句子，背面=中文。"""
    import html
    with open(path, "w", encoding="utf-8") as f:
        f.write("#separator:tab\n#html:true\n#columns:Front\tBack\tTags\n")
        for en, zh, sp, at in rows:
            front = (f"<small>{html.escape(sp)}</small><br>" if sp else "") + html.escape(en)
            f.write(f"{front}\t{html.escape(zh or '')}\tRead1999 句子\n".replace("\r", ""))
