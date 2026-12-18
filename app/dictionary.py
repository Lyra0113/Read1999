"""离线英汉词典（ECDICT 精简版）+ 词形还原。"""
import os, re, sqlite3, threading, zipfile
from config import DATA, RES

DB = os.path.join(DATA, "dict.db")
ZIP = os.path.join(DATA, "dict.zip")
if not os.path.exists(ZIP):                 # exe 版：词典压缩包在打包目录里
    ZIP = os.path.join(RES, "data", "dict.zip")
KIND = {"p": "过去式", "d": "过去分词", "i": "现在分词", "3": "第三人称单数",
        "r": "比较级", "t": "最高级", "s": "复数"}
DICT_VERSION = "2"
TAG = {"ielts_hi": "雅思高频", "ielts": "雅思", "toefl": "托福", "cet4": "四级", "cet6": "六级", "gre": "GRE", "ky": "考研"}


class Dictionary:
    def __init__(self):
        ver = os.path.join(DATA, "dict.version")
        cur = open(ver).read().strip() if os.path.exists(ver) else ""
        if (not os.path.exists(DB) or cur != DICT_VERSION) and os.path.exists(ZIP):
            with zipfile.ZipFile(ZIP) as z:
                z.extract("dict.db", DATA)
            with open(ver, "w") as f:
                f.write(DICT_VERSION)
        self.db = sqlite3.connect(DB, check_same_thread=False)
        self._lock = threading.Lock()     # 识别线程和界面会同时查词，同一个连接要排队用

    def _entry(self, word):
        with self._lock:
            row = self.db.execute("select word, phonetic, translation, tag from dict where word=? collate nocase",
                                  (word,)).fetchone()
        if not row:
            return None
        return {"word": row[0], "phonetic": row[1] or "", "translation": row[2] or "", "tags": (row[3] or "").split()}

    def lemmas(self, word):
        with self._lock:
            return self.db.execute("select lemma, kind from forms where form=? collate nocase", (word,)).fetchall()

    def lookup(self, raw):
        """返回 {word, phonetic, translation, tags, from_form, form_kind} 或 None。"""
        w = clean(raw)
        if not w:
            return None
        # 1) 先看是不是变形（went → go），是的话以原形为主
        rows = self.lemmas(w)
        for lemma, _ in rows:
            e = self._entry(lemma)
            if e:
                kinds = []
                for l2, k in rows:
                    if l2 == lemma and KIND.get(k) and KIND[k] not in kinds:
                        kinds.append(KIND[k])
                if "复数" in kinds and "第三人称单数" in kinds:
                    kinds.remove("第三人称单数")
                e["from_form"], e["form_kind"] = w, " / ".join(kinds)
                return e
        e = self._entry(w)
        if e:
            return e
        # 2) 简单规则兜底
        for suf, rep in (("'s", ""), ("ies", "y"), ("es", ""), ("s", ""), ("ied", "y"), ("ed", ""), ("ed", "e"),
                         ("ing", ""), ("ing", "e"), ("ly", ""), ("er", ""), ("est", "")):
            if w.endswith(suf) and len(w) > len(suf) + 2:
                e = self._entry(w[: -len(suf)] + rep)
                if e:
                    e["from_form"], e["form_kind"] = w, "变形"
                    return e
        return None

    def phrase_at(self, tokens, i):
        """从第 i 个词开始，找最长的词组（如 give up / gave up → give up）。"""
        words = [clean(t) for t in tokens]
        firsts = [words[i]] + [l for l, _ in self.lemmas(words[i])] if i < len(words) and words[i] else []
        for n in (4, 3, 2):
            if i + n > len(words) or not all(words[i:i + n]):
                continue
            for first in firsts:
                cand = " ".join([first] + words[i + 1:i + n])
                e = self._entry(cand)
                if e:
                    return e
        return None

    @staticmethod
    def tag_names(tags):
        return tag_names(tags)


def tag_names(tags):
    """雅思高频 / 雅思 排最前。高频词两个都显示：橙色「雅思高频」+ 灰色「雅思」。"""
    tags = list(tags.split() if isinstance(tags, str) else tags)
    if "ielts_hi" in tags and "ielts" not in tags:
        tags.append("ielts")
    order = ["ielts_hi", "ielts", "toefl", "cet4", "cet6", "ky", "gre"]
    return [TAG[t] for t in sorted(tags, key=lambda t: order.index(t) if t in order else 99) if t in TAG]


def clean(raw):
    w = raw.strip().strip("\"'“”‘’()[]{}<>.,!?;:…—-*").replace("’", "'")
    w = re.sub(r"'(s|re|ve|ll|d|m)$", "", w, flags=re.I) if not w.lower().endswith("n't") else w
    return w.lower() if re.fullmatch(r"[A-Za-z][A-Za-z'\-]*", w or "") else ""
