"""截图文字识别：RapidOCR（离线），并把零散的识别框拼成整行。"""
import re
import numpy as np

_engine = None


def _get():
    global _engine
    if _engine is None:
        from rapidocr import RapidOCR
        _engine = RapidOCR(params={"Global.use_cls": False, "Global.log_level": "error",
                                   # 不把小图强行放大到 736 像素以上：速度快 6 倍，准确度一样
                                   "Det.limit_type": "max", "Det.limit_side_len": 960})
    return _engine


def load():
    _get()


def warmup():
    _get()(np.full((64, 256, 3), 255, np.uint8))


CJK = re.compile(r"[\u3000-\u9fff\uff00-\uffef]+")
KEEP_SHORT = {"i", "a", "ok", "oh", "ah", "no", "hm", "eh", "uh"}


def _clean_piece(txt):
    txt = CJK.sub(" ", txt)                      # 游戏界面里的中文图标字、按钮字
    txt = re.sub(r"\s+", " ", txt).strip()
    letters = re.sub(r"[^A-Za-z]", "", txt)
    if not letters:
        return ""
    if len(txt) <= 2 and txt.lower().strip(".,!?") not in KEEP_SHORT:
        return ""                                # 单个乱码字母，多半是图标
    return txt


def _junk_line(s, is_word):
    """一行里大部分“词”都不是真单词（乱码、按钮、版本号），就当垃圾丢掉。"""
    toks = re.findall(r"[A-Za-z0-9'\-]+", s)
    if not toks:
        return True
    good = 0
    for t in toks:
        if re.search(r"\d", t) and re.search(r"[A-Za-z]", t):
            continue                             # 字母数字混在一起：Nggk-888、V3.9.0
        if t.isdigit():
            good += 0.5
            continue
        core = t.strip("'-")
        if not core:
            continue
        if is_word is None or is_word(core) or (core[0].isupper() and core[1:].islower() and len(core) > 1):
            good += 1                            # 真单词，或者像人名/地名的首字母大写词
    return good / len(toks) < 0.6


def fix_spacing(s, is_word):
    """补上识别时漏掉的空格：ScientificComputing → Scientific Computing，inanswering → in answering。"""
    s = re.sub(r"(?<=[a-z])(?=[A-Z][a-z])", " ", s)
    if is_word is None:
        return s

    def split(tok):
        core = re.sub(r"[^A-Za-z]", "", tok)
        if len(core) < 5 or not core.islower() or core != tok.strip(".,!?;:\"'") or is_word(core):
            return tok
        for i in range(len(core) - 2, 1, -1):
            a, b = core[:i], core[i:]
            if (len(a) > 1 or a.lower() in ("a", "i")) and len(b) > 1 and is_word(a) and is_word(b):
                return tok.replace(core, a + " " + b)
        return tok
    return " ".join(split(t) for t in s.split(" "))


def recognize(rgb, is_word=None):
    """rgb: HxWx3 uint8。返回整理过的文字行列表（去掉乱码/图标字，按阅读顺序排好）。"""
    h, w = rgb.shape[:2]
    scale = 2 if h < 40 else 1      # 只有特别矮的框才放大
    img = rgb
    if scale != 1:
        import cv2
        img = cv2.resize(rgb, (w * scale, h * scale), interpolation=cv2.INTER_CUBIC)
    r = _get()(img)
    if r is None or r.boxes is None or r.txts is None:
        return []
    items = []
    for box, txt, score in zip(r.boxes, r.txts, r.scores):
        txt = _clean_piece(txt.strip())
        if not txt or score < 0.6:
            continue
        ys, xs = box[:, 1], box[:, 0]
        items.append({"cy": float(ys.mean()), "h": float(ys.max() - ys.min()), "x0": float(xs.min()),
                      "x1": float(xs.max()), "txt": txt})
    if not items:
        return []

    # 1) 按高度分成一行一行（看上下重叠，而不是只看中心）
    items.sort(key=lambda it: it["cy"])
    lines = []
    for it in items:
        if lines and abs(it["cy"] - lines[-1]["cy"]) < 0.5 * max(it["h"], lines[-1]["h"]):
            ln = lines[-1]
            ln["parts"].append(it)
            ln["cy"] = sum(p["cy"] for p in ln["parts"]) / len(ln["parts"])
            ln["h"] = max(ln["h"], it["h"])
        else:
            lines.append({"cy": it["cy"], "h": it["h"], "parts": [it]})

    # 2) 一行里左右离得特别远的块，多半是别的按钮：只留字最多的那一段
    for ln in lines:
        parts = sorted(ln["parts"], key=lambda p: p["x0"])
        groups = [[parts[0]]]
        for p in parts[1:]:
            if p["x0"] - groups[-1][-1]["x1"] > 3 * ln["h"]:
                groups.append([p])
            else:
                groups[-1].append(p)
        best = max(groups, key=lambda g: sum(len(p["txt"]) for p in g))
        ln["parts"] = best
        ln["x0"], ln["x1"] = best[0]["x0"], best[-1]["x1"]

    # 3) 字号明显比正文小的行（版本号、角标、按钮小字）丢掉
    hs = sorted(ln["h"] for ln in lines)
    med = hs[len(hs) // 2]
    if len(lines) > 1:
        lines = [ln for ln in lines if ln["h"] >= 0.6 * med]

    # 4) 上下离得很远的分成不同段落，只留字最多的那一段（真正的对话）
    blocks = [[lines[0]]]
    for ln in lines[1:]:
        if ln["cy"] - blocks[-1][-1]["cy"] > 2.6 * max(ln["h"], blocks[-1][-1]["h"]):
            blocks.append([ln])
        else:
            blocks[-1].append(ln)

    def text_of(ln):
        s = " ".join(p["txt"] for p in ln["parts"])
        s = re.sub(r"\s+", " ", s)
        s = re.sub(r"\s+([,.!?;:…’”)])", r"\1", s)
        return s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').strip()

    def is_menu_row(ln):
        # 一排分开的短标签（Atlas  Friends  Settings…），是游戏菜单，不是对话
        ps = ln["parts"]
        if len(ps) < 3:
            return False
        return all(len(p["txt"].split()) <= 2 and not re.search(r"[.,!?…]", p["txt"]) for p in ps)

    cleaned = []
    for b in blocks:
        ls = [fix_spacing(text_of(ln), is_word) for ln in b if not is_menu_row(ln)]
        ls = [s for s in ls if s and not _junk_line(s, is_word)]
        if ls:
            cleaned.append(ls)
    if not cleaned:
        return []
    return max(cleaned, key=lambda ls: sum(len(s) for s in ls))


COMMON_SHORT = {"yes", "no", "okay", "ok", "well", "hello", "hey", "hi", "what", "why", "who", "oh", "ah",
                "sorry", "thanks", "thank you", "wait", "right", "sure", "good", "fine", "really", "huh", "hmm"}


def split_speaker(lines, is_word=None, known=()):
    """自动判断第一行是不是说话人名字。
    是名字的条件：后面还有对话；第一行很短（≤3 个词）、没有句子标点、每个词首字母大写，
    而且要么以前当过名字，要么全大写，要么至少有一个词不是普通英文单词（Vertin、Sonetto 这种）。
    只有一行、或第一行本身像一句话时，就当作没有名字。"""
    if len(lines) < 2:
        return "", lines
    first = lines[0].strip()
    words = first.split()
    if not (1 <= len(words) <= 3) or re.search(r"[.,!?…\"'—:;]", first):
        return "", lines
    if not all(w[:1].isupper() for w in words if w[:1].isalpha()):
        return "", lines
    if first.lower() in COMMON_SHORT:
        return "", lines
    if first in known or first.isupper():
        return first, lines[1:]
    if is_word is None or any(not is_word(w) for w in words):
        return first, lines[1:]
    return "", lines


def join_lines(lines):
    text = ""
    for ln in lines:
        if text.endswith("-") and not text.endswith(" -"):
            text = text[:-1] + ln
        else:
            text = (text + " " + ln).strip()
    return text


def luminance(rgb):
    small = rgb[::8, ::8].astype(np.float32)
    return float((small[..., 0] * 0.299 + small[..., 1] * 0.587 + small[..., 2] * 0.114).mean())
