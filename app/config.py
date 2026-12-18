import json, os, sys

# 打包成 exe（PyInstaller）时：用户数据放在 exe 旁边，自带的字体、词典从打包目录里读
FROZEN = getattr(sys, "frozen", False)
ROOT = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = getattr(sys, "_MEIPASS", ROOT) if FROZEN else ROOT
DATA = os.path.join(ROOT, "data")
os.makedirs(DATA, exist_ok=True)
CONFIG_PATH = os.path.join(DATA, "config.json")

DEFAULTS = {
    "region": None,            # [x, y, w, h]，逻辑坐标（已考虑 125% 缩放）
    "auto": True,              # 自动翻译
    "theme": "paper",          # paper / clear_white / clear_black / auto
    "paper_opacity": 0.95,
    "window": [480, 60, 760, 220],
    "font_en": "Noto Serif",
    "font_zh": "Microsoft YaHei",
    "size_en": 20,
    "size_zh": 16,
    "interval_ms": 400,
    "hotkeys": {"translate": "`", "toggle_auto": "Alt+`", "toggle_window": "Ctrl+`"},
    "hotkey_version": 2,
    "hotkeys_game_only": True,   # 快捷键只在游戏窗口在最前面时生效
    "autostart": False,
    "locked": False,             # 锁定小窗位置
    "header": "always",          # 标题栏：always 一直显示 / hover 鼠标移上去才显示 / never 隐藏
    "line_en": 1.25,             # 英文行距
    "line_zh": 1.35,             # 中文行距
    "spacing_en": 0.0,           # 英文字间距（像素）
    "spacing_zh": 0.0,           # 中文字间距（像素）
    "gap": 6,                    # 英文和中文之间的距离
    "auto_height": True,         # 小窗高度跟着文字变（否则用自己拖出来的高度）
    "taskbar": False,            # 小窗在任务栏里也显示按钮（否则只在右下角托盘）
    "with_example": True,        # 收藏单词时带上游戏原句当例句
    "accent": "us",
    "capture_hidden": True,      # 截图时看不到小窗（关掉后可以截图、录屏，方便分享）              # 单词发音：us 美音 / uk 英音
}


def load():
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            user = json.load(f)
        user.pop("detect_speaker", None)
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
        if cfg.get("hotkey_version", 1) < 2 and cfg["hotkeys"] == {"translate": "F8", "toggle_auto": "F9", "toggle_window": "F10"}:
            cfg["hotkeys"] = dict(DEFAULTS["hotkeys"])
        cfg["hotkey_version"] = 2
    except FileNotFoundError:
        pass
    except Exception as e:
        print("config.json 读取失败，使用默认设置：", e, file=sys.stderr)
    return cfg


def save(cfg):
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, CONFIG_PATH)
