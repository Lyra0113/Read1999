"""免费在线翻译：Google 为主，MyMemory 备用。"""
import json, urllib.parse, urllib.request

_cache = {}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def _get(url, timeout=6):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _google(text):
    url = ("https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=zh-CN&dt=t&q="
           + urllib.parse.quote(text))
    data = _get(url)
    return "".join(seg[0] for seg in data[0] if seg and seg[0])


def _mymemory(text):
    url = ("https://api.mymemory.translated.net/get?langpair=en|zh-CN&q=" + urllib.parse.quote(text[:480]))
    data = _get(url)
    return data["responseData"]["translatedText"]


ENGINES = [("Google", _google), ("MyMemory", _mymemory)]


def translate(text):
    """返回 (译文, 引擎名)；全部失败时抛出最后一个错误。"""
    if text in _cache:
        return _cache[text]
    err = None
    for name, fn in ENGINES:
        try:
            out = fn(text).strip()
            if out:
                if len(_cache) > 3000:
                    _cache.clear()
                _cache[text] = (out, name)
                return out, name
        except Exception as e:
            err = e
    raise RuntimeError(f"翻译失败（网络或服务暂时不可用）：{err}")
