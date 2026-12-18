"""简化版间隔重复（类似 Anki）：忘了 / 模糊 / 记得。"""
import time

DAY = 86400


def schedule(card, grade, now=None):
    """card: dict(interval, ease, reps, lapses)；grade: 0 忘了 1 模糊 2 记得。返回新字段。"""
    now = now or time.time()
    interval, ease, reps, lapses = card["interval"], card["ease"], card["reps"], card["lapses"]
    if grade == 0:
        reps, lapses = 0, lapses + 1
        ease = max(1.3, ease - 0.2)
        interval = 0
        due = now + 10 * 60          # 10 分钟后再考
    elif grade == 1:
        ease = max(1.3, ease - 0.15)
        interval = max(1.0, interval * 1.2)
        due = now + interval * DAY
    else:
        reps += 1
        if reps == 1:
            interval = 1.0
        elif reps == 2:
            interval = 3.0
        else:
            interval = max(interval + 1, interval * ease)
        due = now + interval * DAY
    return {"interval": interval, "ease": ease, "reps": reps, "lapses": lapses, "due": due}


def describe(seconds):
    if seconds < 3600:
        return f"{max(1, int(seconds // 60))} 分钟后"
    if seconds < DAY:
        return f"{int(seconds // 3600)} 小时后"
    return f"{round(seconds / DAY)} 天后"
