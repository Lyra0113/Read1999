"""Read 1999 —— 玩《重返未来：1999》国际服时的实时翻译 + 查词 + 单词本。"""
import os, sys, time, threading, traceback, difflib, html

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
LOG = os.path.join(config.DATA, "log.txt")


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("[%Y-%m-%d %H:%M:%S] ") + msg + "\n")
    except Exception:
        pass


def excepthook(t, v, tb):
    text = "".join(traceback.format_exception(t, v, tb))
    log(text)
    sys.__excepthook__(t, v, tb)


sys.excepthook = excepthook

import numpy as np
from PySide6.QtCore import Qt, QObject, Signal, QTimer, QRect
from PySide6.QtGui import QGuiApplication, QImage, QFontDatabase, QIcon, QPixmap, QPainter, QColor, QFont, QAction
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu

import theme as T
import winutil
import ocr
import translate
import speech
from dictionary import Dictionary, clean
from wordbook import WordBook
from history import History
from overlay import Overlay, LookupPopup, RegionSelector, hotkey_label
from book import BookWindow
from settings import SettingsPanel

HK_TRANSLATE, HK_AUTO, HK_WINDOW = 1, 2, 3


class Bridge(QObject):
    result = Signal(object)
    message = Signal(str)
    key = Signal(object, str, str)
    click = Signal(int, int)


def grab(rect):
    """截取屏幕区域（逻辑坐标），返回 RGB numpy 数组。"""
    scr = QGuiApplication.screenAt(rect.center()) or QGuiApplication.primaryScreen()
    g = scr.geometry()
    pix = scr.grabWindow(0, rect.x() - g.x(), rect.y() - g.y(), rect.width(), rect.height())
    img = pix.toImage().convertToFormat(QImage.Format.Format_RGB888)
    w, h, bpl = img.width(), img.height(), img.bytesPerLine()
    arr = np.frombuffer(img.constBits(), np.uint8, count=bpl * h).reshape(h, bpl)[:, : w * 3]
    return arr.reshape(h, w, 3).copy()


def thumb(arr):
    import cv2
    g = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    return cv2.resize(g, (96, max(8, int(96 * g.shape[0] / max(1, g.shape[1]))))).astype(np.int16)


def make_icon():
    pm = QPixmap(64, 64)
    pm.fill(QColor(T.NAV))
    p = QPainter(pm)
    p.setPen(QColor(T.ACCENT))
    f = QFont("Georgia")
    f.setPixelSize(30)
    f.setBold(True)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, "R")
    p.end()
    return QIcon(pm)


class App(QObject):
    def __init__(self, qapp):
        super().__init__()
        self.qapp = qapp
        self.cfg = config.load()
        winutil.CAPTURE_HIDDEN = self.cfg.get("capture_hidden", True)
        self.dict = Dictionary()
        self._word_cache = {}
        self.book = WordBook()
        try:
            self.book.refresh_tags(self.dict)
        except Exception as e:
            log("refresh_tags: " + repr(e))
        self.history = History()
        self.known_speakers = {h["speaker"] for h in self.history.items if h.get("speaker")}
        self.bridge = Bridge()
        self.bridge.result.connect(self.on_result)
        self.bridge.message.connect(lambda m: self.overlay.set_status(m))
        self.busy = False
        self._job_running = False
        self.ocr_ready = False
        self.last_thumb = None
        self.changed = True
        self.stable = 0
        self.last_text = ""
        self.cur = {"speaker": "", "en": "", "zh": ""}

        self.overlay = Overlay(self.cfg)
        self.overlay.setWindowTitle("Read 1999")
        self.overlay.setWindowIcon(make_icon())      # 任务栏按钮用这个图标
        self.overlay.action.connect(self.on_action)
        self.overlay.wordClicked.connect(self.on_word)
        self.overlay.rangeSelected.connect(self.on_range)
        self.popup = LookupPopup()
        self.popup.collect.connect(self.on_collect)
        self.popup.collectSentence.connect(self.toggle_sentence)
        self.popup.withExample.connect(lambda on: self.set_cfg_quiet("with_example", on))
        self.popup.speak.connect(self.say)
        self.selector = RegionSelector()
        self.selector.selected.connect(self.on_region)
        self.bookwin = None

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

        self.tray = QSystemTrayIcon(make_icon(), self)
        self.tray.setToolTip("Read 1999")
        self.tray.setContextMenu(self.build_menu())
        self.tray.activated.connect(lambda r: self.toggle_window() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.tray.show()

        if "--tray" in sys.argv:
            self.overlay.hide()
            self.tray.showMessage("Read 1999", "已在后台待命。按显示/隐藏小窗的快捷键，或点这个图标打开翻译小窗。")
        else:
            self.overlay.show()
        self.overlay.set_auto_state(self.cfg["auto"])
        self.bridge.key.connect(self.on_key)
        self.hooks = winutil.InputHooks(lambda combo, title, exe: self.bridge.key.emit(combo, title, exe),
                                        on_click=lambda x, y: self.bridge.click.emit(x, y))
        self.bridge.click.connect(self.on_global_click)
        self.register_hotkeys()
        self.overlay.show_hint("正在加载文字识别模型，第一次大约需要几秒…")
        threading.Thread(target=self._warmup, daemon=True).start()

    # ---------- 启动 ----------
    def _warmup(self):
        try:
            ocr.load()
            self.ocr_ready = True
            self.bridge.result.emit({"kind": "ready"})
            ocr.warmup()        # 准备好以后再在后台预热一次，让第一句也快
        except Exception as e:
            log(traceback.format_exc())
            self.bridge.result.emit({"kind": "error", "msg": f"文字识别组件加载失败：{e}"})

    def register_hotkeys(self):
        """用键盘钩子监听快捷键：按键不会被“吃掉”，Ctrl+Z 之类在别的软件里照常能用。"""
        self.hk_map = {}
        bad = []
        for hid, key in ((HK_TRANSLATE, "translate"), (HK_AUTO, "toggle_auto"), (HK_WINDOW, "toggle_window")):
            combo = winutil.parse_hotkey(self.cfg["hotkeys"][key])
            if combo:
                self.hk_map[combo] = hid
            else:
                bad.append(self.cfg["hotkeys"][key])
        self.hooks.watch = set(self.hk_map)
        if bad:
            self.tray.showMessage("Read 1999", f"快捷键 {', '.join(bad)} 认不出来，请在设置里重新设一下。")

    def on_key(self, combo, title, exe):
        hid = self.hk_map.get(tuple(combo))
        if hid is None:
            return
        if self.cfg.get("hotkeys_game_only", True) and not winutil.is_game(title, exe):
            log(f"快捷键被忽略（当前窗口不是游戏）：{title} / {exe}")
            return
        log(f"快捷键触发：{combo} 前台窗口：{title} / {exe}")
        self.on_hotkey(hid)

    def build_menu(self):
        m = QMenu()
        m.setStyleSheet(T.APP_QSS)
        for text, act in (("显示/隐藏翻译小窗", "toggle_window"), ("框选识别区域", "select_region"),
                          ("单词本 / 复习", "open_book"), ("设置", "open_settings")):
            a = m.addAction(text)
            a.triggered.connect(lambda _=False, x=act: self.on_action(x))
        tm = m.addMenu("小窗外观")
        for k, v in T.THEMES.items():
            a = tm.addAction(v)
            a.triggered.connect(lambda _=False, x=k: self.set_theme(x))
        self.add_view_items(m)
        m.addSeparator()
        q = m.addAction("退出")
        q.triggered.connect(self.quit)
        return m

    # ---------- 动作 ----------
    def on_action(self, act):
        if act == "toggle_auto":
            self.set_auto(not self.cfg["auto"])
        elif act == "translate":
            self.translate_now()
        elif act == "select_region":
            self.popup.hide()
            self.selector.begin()
        elif act in ("theme_menu", "context_menu"):
            menu = self.build_menu() if act == "context_menu" else QMenu()
            if act == "context_menu" and self.cur.get("en"):
                saved = self.book.has_sentence(self.cur["en"])
                first = menu.actions()[0] if menu.actions() else None
                a = QAction("取消收藏这句" if saved else "收藏这句", menu)
                a.triggered.connect(self.toggle_sentence)
                menu.insertAction(first, a)
                menu.insertSeparator(first)
            if act == "theme_menu":
                menu.setStyleSheet(T.APP_QSS)
                for k, v in T.THEMES.items():
                    a = menu.addAction(("● " if self.cfg["theme"] == k else "　") + v)
                    a.triggered.connect(lambda _=False, x=k: self.set_theme(x))
                menu.addSeparator()
                om = menu.addMenu("白底不透明度")
                for pct in (100, 90, 75, 60, 40, 20, 0):
                    a = om.addAction(f"{pct}%")
                    a.triggered.connect(lambda _=False, x=pct: self.set_opacity(x / 100))
                self.add_view_items(menu)
            from PySide6.QtGui import QCursor
            menu.exec(QCursor.pos())
        elif act == "open_book":
            self.open_book()
        elif act == "open_settings":
            self.open_settings()
        elif act == "toggle_window":
            self.toggle_window()
        elif act == "quit":
            self.quit()
        elif act == "toggle_lock":
            self.cfg["locked"] = not self.cfg.get("locked", False)
            config.save(self.cfg)
            self.overlay.set_locked(self.cfg["locked"])
            self.overlay.toast("位置已锁定" if self.cfg["locked"] else "已解锁，可以拖动了", 1600, "info")
        elif act == "save_geometry":
            self.cfg["window"] = self.overlay.body_geometry()
            config.save(self.cfg)

    def add_view_items(self, menu):
        hm = menu.addMenu("标题栏（紫色那条）")
        for k, v in (("always", "一直显示"), ("hover", "鼠标移上去才显示"), ("never", "隐藏（右键小窗打开菜单）")):
            a = hm.addAction(("● " if self.cfg.get("header", "always") == k else "　") + v)
            a.triggered.connect(lambda _=False, x=k: self.set_cfg("header", x))
        a = menu.addAction("解锁位置" if self.cfg.get("locked") else "锁定位置")
        a.triggered.connect(lambda: self.on_action("toggle_lock"))
        a = menu.addAction("字大一点")
        a.triggered.connect(lambda: self.bump_size(2))
        a = menu.addAction("字小一点")
        a.triggered.connect(lambda: self.bump_size(-2))

    def set_cfg(self, key, value):
        self.cfg[key] = value
        config.save(self.cfg)
        self.overlay.apply_style()

    def bump_size(self, d):
        self.cfg["size_en"] = max(10, min(48, self.cfg["size_en"] + d))
        self.cfg["size_zh"] = max(10, min(48, self.cfg["size_zh"] + d))
        config.save(self.cfg)
        self.overlay.apply_style()

    def on_global_click(self, px, py):
        """点到查词弹窗和翻译小窗以外的地方，查词弹窗自动收起。"""
        if not self.popup.isVisible():
            return
        if not self.cfg.get("capture_hidden", True):
            # 「可以截到」模式：截图工具要先点一下屏幕，这时不收起弹窗，点弹窗右上角 × 关
            return
        from PySide6.QtCore import QPoint
        scr = QGuiApplication.primaryScreen()
        dpr = scr.devicePixelRatio() or 1.0
        pt = QPoint(int(px / dpr), int(py / dpr))
        if self.popup.frameGeometry().contains(pt) or self.overlay.frameGeometry().contains(pt):
            return
        self.popup.hide()
        self.overlay.en.clearSelection()

    def on_hotkey(self, hid):
        if hid == HK_TRANSLATE:
            self.translate_now()
        elif hid == HK_AUTO:
            self.set_auto(not self.cfg["auto"])
        elif hid == HK_WINDOW:
            self.toggle_window()

    def toggle_window(self):
        if self.overlay.isVisible():
            self.popup.hide()
            self.overlay.hide()
        else:
            self.overlay.show()

    def set_auto(self, on):
        self.cfg["auto"] = on
        config.save(self.cfg)
        self.overlay.set_auto_state(on)
        self.update_timer()

    def set_theme(self, k):
        self.cfg["theme"] = k
        config.save(self.cfg)
        self.overlay.apply_style()

    def set_opacity(self, v):
        self.cfg["paper_opacity"] = v
        config.save(self.cfg)
        self.overlay.update()

    def update_timer(self):
        if self.cfg["auto"] and self.cfg["region"] and self.ocr_ready:
            self.changed, self.stable = True, 0
            self.timer.start(self.cfg["interval_ms"])
            self.overlay.set_status("自动翻译中")
        else:
            self.timer.stop()
            if not self.cfg["region"]:
                self.overlay.set_status("还没框选区域")
            elif self.ocr_ready:
                self.overlay.set_status(f"按 {hotkey_label(self.cfg['hotkeys']['translate'])} 翻译")

    def on_region(self, rect):
        self.cfg["region"] = [rect.x(), rect.y(), rect.width(), rect.height()]
        config.save(self.cfg)
        self.last_text = ""
        self.update_timer()
        self.translate_now()

    def region(self):
        r = self.cfg["region"]
        return QRect(*r) if r else None

    # ---------- 识别 + 翻译 ----------
    def tick(self):
        rect = self.region()
        if not rect or self.busy:
            return
        try:
            arr = grab(rect)
        except Exception as e:
            log("grab: " + repr(e))
            return
        t = thumb(arr)
        if self.last_thumb is not None and self.last_thumb.shape == t.shape:
            diff = float(np.abs(t - self.last_thumb).mean())
        else:
            diff = 999
        self.last_thumb = t
        if diff > 2.5:
            self.changed, self.stable = True, 0
            return
        self.stable += 1
        if self.changed and self.stable >= 1:   # 画面变了，并且已经停稳（打字机效果放完）
            self.changed = False
            self.run_job(arr, manual=False)

    def translate_now(self):
        rect = self.region()
        if not rect:
            self.overlay.show_hint("请先点小窗上的「框选」，框住游戏里显示英文对话的地方。")
            return
        if not self.ocr_ready:
            self.overlay.set_status("识别模型还在加载…")
            self.overlay.toast("识别模型还在加载，稍等一下")
            return
        if self.busy:
            self.overlay.toast("还在识别上一句…", 1600, "busy")
            return
        try:
            arr = grab(rect)
        except Exception as e:
            log("grab: " + repr(e))
            self.overlay.toast("截图失败，再按一次试试", 2500)
            return
        self.overlay.toast("识别中…", 8000)
        self.run_job(arr, manual=True)

    def run_job(self, arr, manual):
        self.busy = self._job_running = True
        if manual:
            self.overlay.set_status("识别中…")
        threading.Thread(target=self._job, args=(arr, manual), daemon=True).start()

    def _job(self, arr, manual):
        try:
            lum = ocr.luminance(arr)
            lines = ocr.recognize(arr, self.is_word)
            speaker, body = ocr.split_speaker(lines, self.is_word, self.known_speakers)
            en = ocr.join_lines(body)
            res = {"kind": "text", "speaker": speaker, "en": en, "lum": lum, "manual": manual}
            if en and (manual or difflib.SequenceMatcher(None, en, self.last_text).ratio() < 0.9):
                try:
                    res["zh"], res["engine"] = translate.translate(en)
                except Exception as e:
                    res["zh"], res["engine"] = f"（{e}）", ""
            else:
                res["skip"] = True
            self.bridge.result.emit(res)
        except Exception as e:
            log(traceback.format_exc())
            self.bridge.result.emit({"kind": "error", "msg": f"识别出错：{e}"})

    def is_word(self, w):
        w = w.lower()
        if w in self._word_cache:
            return self._word_cache[w]
        ok = self.dict.lookup(w) is not None
        if len(self._word_cache) > 20000:
            self._word_cache.clear()
        self._word_cache[w] = ok
        return ok

    def on_result(self, res):
        self._job_running = False if res["kind"] != "phrase" else self._job_running
        self.busy = self._job_running
        kind = res["kind"]
        if kind == "ready":
            if self.cfg["region"]:
                self.overlay.show_hint("准备好了。对话出现后会自动翻译；点英文单词可以查意思，拖过几个词可以查词组。")
            else:
                self.overlay.show_hint("准备好了！先点上面的「框选」，框住游戏里显示英文对话的地方。")
            self.update_timer()
            return
        if kind == "error":
            self.overlay.set_status(res["msg"])
            return
        if kind == "phrase":
            self.busy = self._job_running
            entry = {"word": res["raw"].strip(".,!?;:\"'"), "phonetic": "", "translation": res["zh"], "tags": []}
            self.show_popup(entry, res["sent"], [], collected=self.book.has(entry["word"]), at=res["at"])
            return
        if self.cfg["theme"] == "auto":
            self.overlay.set_effective_theme("clear_white" if res["lum"] < 128 else "clear_black")
        if res.get("skip"):
            if res["manual"] and not res["en"]:
                self.overlay.set_status("框里没认出英文")
                self.overlay.toast("框里没认出英文，换一句或重新框选试试", 2500, "warn")
            else:
                self.update_timer() if self.cfg["auto"] else self.overlay.set_status("")
            return
        if res.get("engine"):
            self.last_text = res["en"]      # 翻译失败的句子不记下来，下次还会重新翻
        self.cur = {"speaker": res["speaker"], "en": res["en"], "zh": res["zh"]}
        self.popup.hide()
        self.overlay.show_text(res["speaker"], res["en"], res["zh"])
        if res.get("engine"):
            self.history.add(res["speaker"], res["en"], res["zh"])
        if res["speaker"]:
            self.known_speakers.add(res["speaker"])
        if res["manual"]:
            self.overlay.toast("已翻译" if res.get("engine") else "翻译失败，检查一下网络", 1400 if res.get("engine") else 2500)
        if self.cfg["auto"]:
            self.overlay.set_status("自动翻译中")
        else:
            self.overlay.set_status(f"按 {hotkey_label(self.cfg['hotkeys']['translate'])} 翻译")

    def show_line(self, item):
        self.cur = {"speaker": item.get("speaker", ""), "en": item["en"], "zh": item["zh"]}
        self.overlay.show()
        self.overlay.show_text(self.cur["speaker"], item["en"], item["zh"])

    # ---------- 查词 ----------
    def sentence_html(self, words, a, b):
        out = ""
        for i, (w, sp, _) in enumerate(self.overlay.en.tokens):
            piece = html.escape(w)
            out += (f"<b style='color:{T.ACCENT}'>{piece}</b>" if a <= i <= b else piece) + (" " if sp else "")
        return out

    def on_word(self, i, gpos):
        words = self.overlay.en.words()
        if not 0 <= i < len(words):     # 点击的同时文字刚好换了
            return
        raw = words[i]
        e = self.dict.lookup(raw)
        phrase = self.dict.phrase_at(words, i)
        if e is None and phrase:
            e, phrase = phrase, None
        if e is None:
            self.show_popup(None, "", [], not_found=clean(raw) or raw, at=gpos)
            return
        self._pending_sentence = self.cur
        self.show_popup(e, self.sentence_html(words, i, i), self.dict.tag_names(e["tags"]),
                              phrase=phrase, collected=self.book.has(e["word"]), at=gpos)

    def on_range(self, a, b, gpos):
        words = self.overlay.en.words()
        text = " ".join(clean(w) or w for w in words[a:b + 1])
        e = None
        if b - a <= 5:
            e = self.dict._entry(text) or self.dict.phrase_at(words, a)
        if e:
            self.show_popup(e, self.sentence_html(words, a, b), self.dict.tag_names(e["tags"]),
                                  collected=self.book.has(e["word"]), at=gpos)
            return
        # 词典里没有这个词组：用在线翻译翻这一小段（在后台翻，不卡界面）
        raw = "".join(w + (" " if sp else "") for w, sp, _ in self.overlay.en.tokens[a:b + 1]).strip()
        sent = self.sentence_html(words, a, b)

        def work():
            try:
                zh, _ = translate.translate(raw)
            except Exception as ex:
                zh = str(ex)
            self.bridge.result.emit({"kind": "phrase", "raw": raw, "zh": zh, "sent": sent, "at": gpos})
        threading.Thread(target=work, daemon=True).start()

    def show_popup(self, *a, **k):
        self.popup.show_entry(*a, **k)
        en = self.cur.get("en", "")
        self.popup.set_sentence_saved(self.book.has_sentence(en), bool(en))
        self.popup.set_with_example(self.cfg.get("with_example", True))

    def set_cfg_quiet(self, key, value):
        self.cfg[key] = value
        config.save(self.cfg)

    def on_collect(self, entry):
        if self.book.has(entry["word"]):
            self.book.remove(entry["word"])
            self.popup.set_collected(False)
        else:
            ex = self.cfg.get("with_example", True)
            self.book.add(entry, self.cur["en"] if ex else "", self.cur["zh"] if ex else "")
            self.popup.set_collected(True)
        self._refresh_book()

    def toggle_sentence(self):
        """收藏 / 取消收藏小窗里当前这句话。"""
        en = self.cur.get("en", "")
        if not en:
            return
        if self.book.has_sentence(en):
            self.book.remove_sentence(en)
            saved = False
            self.overlay.toast("已取消收藏这句", 1400, "info")
        else:
            self.book.add_sentence(en, self.cur.get("zh", ""), self.cur.get("speaker", ""))
            saved = True
            self.overlay.toast("已收藏这句", 1400, "ok")
        if self.popup.isVisible():
            self.popup.set_sentence_saved(saved)
        self._refresh_book()

    def _refresh_book(self):
        if self.bookwin and self.bookwin.isVisible():
            self.bookwin.refresh_tabs()
            self.bookwin.reload_current()

    def say(self, text):
        speech.speak(text, self.cfg.get("accent", "us"), on_error=lambda m: self.bridge.message.emit(m))

    # ---------- 窗口 ----------
    def open_book(self, tab=0):
        if self.bookwin is None:
            self.bookwin = BookWindow(self.book, self.history)
            self.bookwin.setWindowIcon(make_icon())
            self.bookwin.speak.connect(self.say)
            self.bookwin.showLine.connect(self.show_line)
        self.bookwin.open_at(tab)

    def set_autostart(self, on):
        if sys.platform != "win32":
            return
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                             winreg.KEY_SET_VALUE)
        try:
            if on:
                if config.FROZEN:
                    cmd = f'"{sys.executable}" --tray'
                else:
                    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                    cmd = f'"{pyw}" "{os.path.abspath(__file__)}" --tray'
                winreg.SetValueEx(key, "Read1999", 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, "Read1999")
                except FileNotFoundError:
                    pass
        finally:
            winreg.CloseKey(key)

    def open_settings(self):
        self.panel = SettingsPanel(self.cfg)
        self.panel.changed.connect(self.apply_setting)
        b = self.overlay.btn_set
        if self.overlay.header.isVisible():
            anchor = b.mapToGlobal(b.rect().bottomRight())
        else:
            from PySide6.QtGui import QCursor
            anchor = QCursor.pos()
        self.panel.popup_at(anchor)

    def apply_setting(self, kw):
        old_auto = self.cfg.get("autostart", False)
        if "taskbar_mode" in kw:
            kw = dict(kw)
            kw["taskbar"] = kw.pop("taskbar_mode") == "taskbar"
        if "capture_mode" in kw:
            kw = dict(kw)
            kw["capture_hidden"] = kw.pop("capture_mode") == "hide"
        if "height_mode" in kw:
            kw = dict(kw)
            kw["auto_height"] = kw.pop("height_mode") == "auto"
        self.cfg.update(kw)
        config.save(self.cfg)
        if "autostart" in kw and kw["autostart"] != old_auto:
            try:
                self.set_autostart(kw["autostart"])
            except Exception as e:
                log("autostart: " + repr(e))
        if "hotkeys" in kw:
            self.register_hotkeys()
            self.overlay.set_hotkey_tips()
        if "interval_ms" in kw:
            self.update_timer()
        if "taskbar" in kw:
            self.overlay.apply_taskbar()
        if "capture_hidden" in kw:
            winutil.CAPTURE_HIDDEN = kw["capture_hidden"]
            for w in (self.overlay, self.popup):
                winutil.set_capture_hidden(int(w.winId()), kw["capture_hidden"])
        self.overlay.apply_style()

    def quit(self):
        self.cfg["window"] = self.overlay.body_geometry()
        config.save(self.cfg)
        self.tray.hide()
        self.qapp.quit()


def load_fonts():
    fdir = os.path.join(config.RES, "app", "fonts")
    fams = set()
    for f in os.listdir(fdir) if os.path.isdir(fdir) else []:
        if f.lower().endswith((".ttf", ".otf")):
            fid = QFontDatabase.addApplicationFont(os.path.join(fdir, f))
            fams.update(QFontDatabase.applicationFontFamilies(fid))
    return fams


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Read1999")
        except Exception:
            pass
    qapp = QApplication(sys.argv)
    # 只允许开一个：已经在运行时，再双击启动只会把原来的小窗叫出来
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    name = "Read1999-single-instance"
    sock = QLocalSocket()
    sock.connectToServer(name)
    if sock.waitForConnected(500):
        sock.write(b"tray" if "--tray" in sys.argv else b"show")
        sock.flush()
        sock.waitForBytesWritten(500)
        sock.disconnectFromServer()
        return
    QLocalServer.removeServer(name)
    server = QLocalServer()
    server.listen(name)
    qapp.setQuitOnLastWindowClosed(False)
    qapp.setApplicationName("Read 1999")
    qapp.setStyleSheet(T.APP_QSS)
    fams = load_fonts()
    log("fonts: " + ", ".join(sorted(fams)))
    cfg = config.load()
    if "Noto Serif" not in fams and cfg["font_en"] == "Noto Serif":
        cfg["font_en"] = "Georgia"
        config.save(cfg)
    app = App(qapp)  # noqa: 保持引用，防止被回收

    def on_second_launch():
        c = server.nextPendingConnection()
        if c is None:
            return

        # 消息可能已经到了（readyRead 不会再触发），所以这里直接等着读
        if not c.bytesAvailable():
            c.waitForReadyRead(500)
        if bytes(c.readAll()) != b"tray":
            app.overlay.show()
            app.overlay.raise_()
            app.overlay.toast("Read 1999 已经在运行了", 2000, "info")
        c.disconnectFromServer()
    server.newConnection.connect(on_second_launch)
    sys.exit(qapp.exec())


if __name__ == "__main__":
    main()
