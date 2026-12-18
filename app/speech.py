"""单词发音：优先用有道词典的真人发音（美音或英音，免费），其次 Google 发音，都连不上时才用 Windows 自带语音。
下载过的发音存在 data/audio 里，下次不用联网。"""
import hashlib, os, re, sys, threading, urllib.parse, urllib.request
from config import DATA

AUDIO = os.path.join(DATA, "audio")
_lock = threading.Lock()
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def _fetch(url):
    req = urllib.request.Request(url, headers=UA)
    data = urllib.request.urlopen(req, timeout=6).read()
    if len(data) < 800:          # 太小说明不是正常音频
        raise RuntimeError("audio too small")
    return data


def _sources(text, accent):
    q = urllib.parse.quote(text)
    uk = accent == "uk"
    return [
        ("youdao", f"https://dict.youdao.com/dictvoice?audio={q}&type={1 if uk else 2}"),
        ("google", f"https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl={'en-GB' if uk else 'en-US'}&q={q}"),
    ]


def _audio_file(text, accent):
    os.makedirs(AUDIO, exist_ok=True)
    safe = re.sub(r"[^a-z0-9]+", "_", text.lower())[:40]
    tag = "" if accent != "uk" else "_uk"      # 美音沿用以前的缓存文件名
    name = f"{safe}_{hashlib.md5(text.lower().encode()).hexdigest()[:6]}{tag}.mp3"
    path = os.path.join(AUDIO, name)
    if os.path.exists(path) and os.path.getsize(path) > 800:
        return path
    last = None
    for _, url in _sources(text, accent):
        try:
            data = _fetch(url)
            with open(path, "wb") as f:
                f.write(data)
            return path
        except Exception as e:
            last = e
    raise RuntimeError(last)


def _play(path):
    import ctypes
    mci = ctypes.windll.winmm.mciSendStringW
    mci("close r1999tts", None, 0, None)
    mci(f'open "{path}" type mpegvideo alias r1999tts', None, 0, None)
    mci("play r1999tts wait", None, 0, None)
    mci("close r1999tts", None, 0, None)


def _sapi(text, accent):
    import comtypes
    from comtypes.client import CreateObject
    comtypes.CoInitialize()
    try:
        v = CreateObject("SAPI.SpVoice")
        voices = v.GetVoices()
        want = "United Kingdom" if accent == "uk" else "United States"
        pick = None
        for i in range(voices.Count):
            tok = voices.Item(i)
            desc = tok.GetDescription()
            if "English" in desc and (pick is None or want in desc):
                pick = tok
        if pick is not None:
            v.Voice = pick
        v.Rate = -1
        v.Speak(text)
    finally:
        comtypes.CoUninitialize()


def speak(text, accent="us", on_error=None):
    text = text.strip()
    if not text:
        return

    def run():
        with _lock:
            if sys.platform != "win32":
                return
            try:
                _play(_audio_file(text, accent))
                return
            except Exception:
                pass
            try:
                _sapi(text, accent)
            except Exception as e:
                if on_error:
                    on_error(f"发音失败：{e}")
    threading.Thread(target=run, daemon=True).start()
