"""翻译历史：存在 data/history.jsonl，最多保留 2000 条。"""
import json, os, time
from config import DATA

PATH = os.path.join(DATA, "history.jsonl")
MAX = 2000


class History:
    def __init__(self):
        self.items = []
        try:
            with open(PATH, encoding="utf-8") as f:
                for line in f:
                    try:
                        self.items.append(json.loads(line))
                    except Exception:
                        pass
        except FileNotFoundError:
            pass
        self.items = self.items[-MAX:]

    def add(self, speaker, en, zh):
        if self.items and self.items[-1]["en"] == en:
            return
        item = {"t": time.time(), "speaker": speaker, "en": en, "zh": zh}
        self.items.append(item)
        with open(PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
        if len(self.items) > MAX * 1.5:
            self.items = self.items[-MAX:]
            with open(PATH, "w", encoding="utf-8") as f:
                for it in self.items:
                    f.write(json.dumps(it, ensure_ascii=False) + "\n")

    def _rewrite(self):
        with open(PATH, "w", encoding="utf-8") as f:
            for it in self.items:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")

    def remove(self, items):
        ids = {id(i) for i in items}
        self.items = [i for i in self.items if id(i) not in ids]
        self._rewrite()

    def clear(self):
        self.items = []
        self._rewrite()
