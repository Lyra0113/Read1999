"""Windows 专用：全局快捷键、不抢游戏焦点、截图时隐藏自己。"""
import ctypes, sys
from ctypes import wintypes

IS_WIN = sys.platform == "win32"
VK = {f"F{i}": 0x6F + i for i in range(1, 13)}
VK.update({"`": 0xC0, "~": 0xC0, "TAB": 0x09, "SPACE": 0x20, "CAPSLOCK": 0x14, "INSERT": 0x2D, "DELETE": 0x2E,
           "HOME": 0x24, "END": 0x23, "PAGEUP": 0x21, "PAGEDOWN": 0x22, "-": 0xBD, "=": 0xBB, "[": 0xDB, "]": 0xDD,
           ";": 0xBA, "'": 0xDE, ",": 0xBC, ".": 0xBE, "/": 0xBF, "\\": 0xDC})
VK.update({"MOUSE4": 0x05, "MOUSE5": 0x06})   # 鼠标侧键：后退 / 前进
MODS = {"ALT": 0x1, "CTRL": 0x2, "SHIFT": 0x4}

if IS_WIN:
    user32 = ctypes.windll.user32
    user32.SetWindowLongPtrW.restype = ctypes.c_void_p
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
    user32.GetWindowLongPtrW.restype = ctypes.c_void_p
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]


def parse_hotkey(text):
    parts = [p.strip().upper() for p in text.split("+")]
    mods, key = 0, parts[-1]
    for p in parts[:-1]:
        mods |= MODS.get(p, 0)
    if key in VK:
        vk = VK[key]
    elif len(key) == 1 and key.isalnum():
        vk = ord(key)
    else:
        return None
    return mods, vk


CAPTURE_HIDDEN = True   # 截图/录屏时看不到翻译小窗和查词弹窗（设置里可以关掉）


def set_capture_hidden(hwnd, hidden):
    if not IS_WIN:
        return
    try:
        user32.SetWindowDisplayAffinity(wintypes.HWND(hwnd), 0x11 if hidden else 0)
    except Exception:
        pass


def make_overlay(hwnd, taskbar=False):
    """不抢焦点（点小窗时游戏不会失去焦点），并且截图时看不到这个窗口。
    taskbar=True 时在任务栏上也显示一个按钮。"""
    if not IS_WIN:
        return
    GWL_EXSTYLE, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW = -20, 0x08000000, 0x80, 0x40000
    ex = (user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE) or 0) | WS_EX_NOACTIVATE
    if taskbar:
        ex = (ex | WS_EX_APPWINDOW) & ~WS_EX_TOOLWINDOW
    else:
        ex = (ex | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
    user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex)
    set_capture_hidden(hwnd, CAPTURE_HIDDEN)   # WDA_EXCLUDEFROMCAPTURE


def exclude_capture(hwnd):
    """只让截图看不到这个窗口（不改别的），框选用的半透明遮罩用它。"""
    if not IS_WIN:
        return
    try:
        user32.SetWindowDisplayAffinity(wintypes.HWND(hwnd), 0x11)
    except Exception:
        pass


def round_corners(hwnd):
    """Windows 11：让窗口用系统的圆角和阴影（和右键菜单一样）。"""
    if not IS_WIN:
        return
    try:
        pref = ctypes.c_int(3)    # DWMWCP_ROUNDSMALL：和菜单一样的小圆角
        ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd), 33, ctypes.byref(pref), 4)
    except Exception:
        pass


def bring_to_front(hwnd):
    """把窗口拉到最前面。Windows 不让后台程序直接抢前台，所以先借用当前前台窗口的输入线程，
    再临时置顶一下又取消，保证窗口一定露出来（不会只在任务栏上闪）。"""
    if not IS_WIN:
        return
    try:
        h = wintypes.HWND(hwnd)
        if user32.IsIconic(h):
            user32.ShowWindow(h, 9)                       # SW_RESTORE
        fg = user32.GetForegroundWindow()
        cur = ctypes.windll.kernel32.GetCurrentThreadId()
        other = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        attached = bool(other and other != cur and user32.AttachThreadInput(other, cur, True))
        try:
            flags = 0x0001 | 0x0002 | 0x0040              # SWP_NOSIZE | SWP_NOMOVE | SWP_SHOWWINDOW
            user32.SetWindowPos(h, wintypes.HWND(-1), 0, 0, 0, 0, flags)   # HWND_TOPMOST
            user32.SetWindowPos(h, wintypes.HWND(-2), 0, 0, 0, 0, flags)   # HWND_NOTOPMOST
            user32.BringWindowToTop(h)
            user32.SetForegroundWindow(h)
        finally:
            if attached:
                user32.AttachThreadInput(other, cur, False)
    except Exception:
        pass


def foreground_info():
    """当前最前面窗口的标题和程序名，用来判断是不是在游戏里。"""
    if not IS_WIN:
        return "", ""
    hwnd = user32.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, buf, 512)
    title = buf.value
    exe = ""
    try:
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        kernel32 = ctypes.windll.kernel32
        h = kernel32.OpenProcess(0x1000, False, pid.value)   # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            n = wintypes.DWORD(1024)
            pbuf = ctypes.create_unicode_buffer(1024)
            if kernel32.QueryFullProcessImageNameW(h, 0, pbuf, ctypes.byref(n)):
                exe = pbuf.value.split("\\")[-1]
            kernel32.CloseHandle(h)
    except Exception:
        pass
    return title, exe


def is_game(title, exe):
    if title.startswith("Read 1999") or exe.lower().startswith("python"):
        return False          # 是 Read 1999 自己的窗口，不算游戏
    s = (title + " " + exe).lower()
    return any(k in s for k in ("1999", "reverse"))


def current_mods():
    g = user32.GetAsyncKeyState
    m = 0
    if g(0x12) & 0x8000:
        m |= MODS["ALT"]
    if g(0x11) & 0x8000:
        m |= MODS["CTRL"]
    if g(0x10) & 0x8000:
        m |= MODS["SHIFT"]
    return m


class InputHooks:
    """监听快捷键和鼠标点击，但不拦截：按键照样传给游戏和别的软件。
    用后台线程每 15 毫秒查一次按键状态（不用系统钩子）：
    系统钩子在电脑忙的时候（比如加载识别模型时）会被 Windows 悄悄撤掉，快捷键就失灵了；轮询不会。
    watch: 要监听的 {(mods, vk)}；callback((mods, vk), 窗口标题, 程序名) 在后台线程里调用。"""

    def __init__(self, callback, on_click=None):
        self.callback = callback
        self.on_click = on_click
        self.watch = set()
        self._down = set()
        self._stop = False
        if IS_WIN:
            import threading
            threading.Thread(target=self._run, daemon=True).start()

    def _fire(self, mods, vk):
        if (mods, vk) in self.watch:
            title, exe = foreground_info()
            self.callback((mods, vk), title, exe)

    def _run(self):
        import time
        g = user32.GetAsyncKeyState
        g.restype = ctypes.c_short
        pt = wintypes.POINT()
        while not self._stop:
            try:
                keys = {vk for _, vk in self.watch}
                if self.on_click:
                    keys |= {0x01, 0x02}
                for vk in keys:
                    down = bool(g(vk) & 0x8000)
                    if down and vk not in self._down:
                        self._down.add(vk)
                        if vk in (0x01, 0x02):
                            if self.on_click and user32.GetCursorPos(ctypes.byref(pt)):
                                self.on_click(pt.x, pt.y)
                            if not any(v == vk for _, v in self.watch):
                                continue
                        self._fire(current_mods(), vk)
                    elif not down:
                        self._down.discard(vk)
            except Exception:
                pass
            time.sleep(0.015)

    def stop(self):
        self._stop = True
