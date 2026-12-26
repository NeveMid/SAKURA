import io, json, os, queue, ssl, sys, threading, time, urllib.error, urllib.request
import tkinter as tk
from tkinter import filedialog
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageTk

API = "https://qqcljsnwdeyybwxanuzu.supabase.co/functions/v1/api"
OD = "https://api.opendota.com/api/players/"
ICONS = "https://www.opendota.com/assets/images/dota2/rank_icons/"
CFG = os.path.join(os.getenv("APPDATA", os.path.expanduser("~")), "SakuraOverlay.json")
MEDALS = ["Без ранга", "Herald", "Guardian", "Crusader", "Archon", "Legend", "Ancient", "Divine", "Immortal"]
THEMES = {"Сакура": ("#120d1f", "#f3eefe", "#8b5cf6"), "Аметист": ("#1b0f30", "#f1e9ff", "#a855f7"),
          "Цветение": ("#1c0c18", "#ffeaf4", "#e0529c"), "Полночь": ("#090d1d", "#e6ebff", "#5b6cf0")}
KEY, GREEN, RED = "#010203", "#4ade80", "#fb7185"
STARTED = time.time()

s = {"id": None, "scale": 1.0, "alpha": 0.95, "bg": "#120d1f", "fg": "#f3eefe",
     "accent": "#8b5cf6", "image": "", "x": 20, "y": 120}
try:
    with open(CFG, encoding="utf-8") as f:
        s.update(json.load(f))
except (OSError, ValueError):
    pass

data = {"rank": 0, "mmr": None, "delta": None, "status": "Загрузка…"}
session = {}  # id матча -> (победа, рейтинговый)
icons, jobs = {}, queue.Queue()
busy = False
asked_at = 0
ranks = {}  # id -> (когда спросили, ранг)


def save():
    try:
        with open(CFG, "w", encoding="utf-8") as f:
            json.dump(s, f)
    except OSError:
        pass


SSL = ssl.create_default_context()
try:
    import certifi
    SSL.load_verify_locations(certifi.where())  # свой набор сертификатов на случай, если в Windows их не хватает
except ImportError:
    pass


def reason(e):
    text = str(getattr(e, "reason", e))
    if "CERTIFICATE" in text:
        return "сертификат"
    if "timed out" in text:
        return "долгий ответ"
    if "getaddrinfo" in text:
        return "нет интернета"
    return f"код {e.code}" if hasattr(e, "code") else text[:22]


def get(url, post=False):
    req = urllib.request.Request(url, headers={"User-Agent": "SakuraOverlay/2.0"},
                                 data=b"" if post else None)
    with urllib.request.urlopen(req, timeout=30, context=SSL) as r:
        return r.read()


def medal(rank):
    """Скачивает медаль и звёзды и склеивает в одну картинку."""
    if rank not in icons:
        major, star = rank // 10, rank % 10
        img = Image.open(io.BytesIO(get(f"{ICONS}rank_icon_{major}.png"))).convert("RGBA")
        if star and major < 8:
            top = Image.open(io.BytesIO(get(f"{ICONS}rank_star_{star}.png"))).convert("RGBA")
            img.alpha_composite(top.resize(img.size))
        icons[rank] = img
    return icons[rank]


def fetch(uid):
    result = {"uid": uid, "status": ""}
    try:
        global asked_at
        if time.time() - asked_at > 60:  # не чаще раза в минуту просим OpenDota найти новые матчи
            asked_at = time.time()
            try:
                get(f"{OD}{uid}/refresh", post=True)
            except OSError:
                pass
        if time.time() - ranks.get(uid, (0, 0))[0] > 600:  # ранг меняется редко
            ranks[uid] = (time.time(), json.loads(get(f"{OD}{uid}")).get("rank_tier") or 0)
        result["rank"] = ranks[uid][1]
        result["matches"] = json.loads(get(f"{OD}{uid}/matches?limit=20"))
        try:
            medal(result["rank"])
        except OSError:
            result["status"] = "Медаль не загрузилась"
    except (OSError, ValueError) as e:
        result["status"] = "OpenDota: " + reason(e)
    try:
        site = json.loads(get(f"{API}/overlay?id={uid}"))
        result["mmr"], result["delta"] = site.get("mmr"), site.get("delta")
    except urllib.error.HTTPError as e:
        result["status"] = "Войдите на сайте" if e.code == 404 else f"Сайт: ошибка {e.code}"
    except (OSError, ValueError) as e:
        result["status"] = "Сайт: " + reason(e)
    jobs.put(result)


def medal_mmr(rank):
    """Примерный MMR по медали, пока свой не введён на сайте."""
    major, star = rank // 10, rank % 10
    if not 1 <= major <= 7 or not star:
        return None
    return (major - 1) * 770 + (star - 1) * 154 + 77 if major < 7 else 4620 + (star - 1) * 200 + 100


def font(size):
    for path in ("C:/Windows/Fonts/segoeuib.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default()


def signed(n):
    return f"{n:+d}" if n else "0"


def color_of(n):
    return GREEN if n > 0 else RED if n < 0 else s["fg"]


def render():
    k = s["scale"] * 2  # рисуем вдвое крупнее и уменьшаем: края получаются гладкими
    w, h = int(290 * k), int(128 * k)
    img = Image.new("RGBA", (w, h), s["bg"])
    if s["image"]:
        try:
            back = ImageOps.fit(Image.open(s["image"]).convert("RGBA"), (w, h))
            img = Image.blend(back, img, 0.6)
        except OSError:
            pass
    d = ImageDraw.Draw(img)

    def box(x1, y1, x2, y2):
        return [x1 * k, y1 * k, x2 * k, y2 * k]

    def text(x, y, value, size, fill=None, anchor="lm"):
        d.text((x * k, y * k), value, font=font(int(size * k)), fill=fill or s["fg"], anchor=anchor)

    d.rounded_rectangle(box(1, 1, 289, 127), radius=22 * k, outline=s["accent"], width=max(int(1.5 * k), 1))
    rank = data["rank"]
    if rank in icons:
        icon = icons[rank].resize((int(72 * k), int(72 * k)), Image.LANCZOS)
        img.alpha_composite(icon, (int(10 * k), int(8 * k)))
    else:
        d.ellipse(box(20, 18, 72, 70), outline=s["accent"], width=int(3 * k))
        text(46, 44, "?", 24, anchor="mm")

    mmr = data["mmr"]
    guess = medal_mmr(rank)
    text(92, 33, str(mmr) if mmr is not None else f"≈{guess}" if guess else "MMR ?", 32)
    name = MEDALS[min(rank // 10, 8)] + (f" {rank % 10}" if rank % 10 else "")
    text(93, 62, data["status"] or name, 12, RED if data["status"] else s["accent"])
    last = data["delta"]
    if last is not None:
        d.rounded_rectangle(box(218, 20, 276, 48), radius=14 * k, outline=color_of(last), width=int(1.5 * k))
        text(247, 34, signed(last), 16, color_of(last), "mm")

    d.line(box(16, 82, 274, 82), fill=s["accent"], width=max(int(k), 1))
    wins = sum(win for win, _ in session.values())
    total = sum((25 if win else -25) for win, ranked in session.values() if ranked)
    text(18, 98, f"Матчей: {len(session)}", 13)
    text(18, 114, f"Win {wins}  ·  Lose {len(session) - wins}", 11)
    text(272, 96, "≈" + signed(total) if total else "0", 20, color_of(total), "rm")
    text(272, 115, "за сессию", 10, anchor="rm")

    return rounded(img, 23 * k)


def rounded(img, radius):
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    img = img.resize((w // 2, h // 2), Image.LANCZOS)
    mask = mask.resize(img.size, Image.LANCZOS).point(lambda a: 255 if a > 127 else 0)
    out = Image.new("RGB", img.size, KEY)  # этот цвет станет прозрачным
    out.paste(img, (0, 0), mask)
    return out


def draw():
    img = render()
    label.img = ImageTk.PhotoImage(img)
    label.config(image=label.img)
    root.geometry(f"{img.width}x{img.height}+{s['x']}+{s['y']}")
    root.attributes("-alpha", s["alpha"], "-topmost", True)


def refresh():
    global busy
    if s["id"] and not busy:
        busy = True
        threading.Thread(target=fetch, args=(s["id"],), daemon=True).start()


def tick():
    refresh()
    root.after(30000, tick)


def poll():
    global busy
    while not jobs.empty():
        new = jobs.get()
        busy = False
        if new.pop("uid") != s["id"]:
            refresh()
            continue
        for m in new.pop("matches", []):
            ended = m["start_time"] + m.get("duration", 0)
            if ended > STARTED and m.get("radiant_win") is not None:
                win = (m["player_slot"] < 128) == m["radiant_win"]
                session[m["match_id"]] = (win, m.get("lobby_type") == 7)
        data.update(new)
        draw()
    root.after(200, poll)


def put(**values):
    if all(v not in (None, (None, None)) for v in values.values()):
        s.update(values)
        save()
        draw()


def reset_session():
    global STARTED
    STARTED = time.time()
    session.clear()
    draw()


# ---------- пока открыта Dota 2, оверлей не ловит мышь ----------
def game_guard():
    """Клики проходят сквозь оверлей в игру; вне игры его снова можно двигать и настраивать."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = user32.GetParent.restype = wintypes.HWND
    user32.GetParent.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
    GWL_EXSTYLE, LAYERED, TRANSPARENT = -20, 0x80000, 0x20

    def check():
        title = ctypes.create_unicode_buffer(64)
        user32.GetWindowTextW(user32.GetForegroundWindow(), title, 64)
        playing = title.value == "Dota 2"
        if playing:
            close_panel()
        hwnd = user32.GetParent(root.winfo_id())
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        wanted = style | LAYERED | TRANSPARENT if playing else style & ~TRANSPARENT
        if wanted != style:
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, wanted)
        root.after(300, check)

    check()


# ---------- меню в стиле карточки ----------
panel = None
MW = 248
DOTS = ["#8b5cf6", "#a855f7", "#e0529c", "#5b6cf0", "#e11d48", "#14b8a6"]


def layout(mode, typed=""):
    """Элементы меню: (рамка, вид, текст, цвет, выбран, действие)."""
    items, y = [], 12

    def row(kind, label, action=None, height=32):
        nonlocal y
        items.append(((12, y, MW - 12, y + height), kind, label, None, False, action))
        y += height + 2

    def chips(options):
        nonlocal y
        width = (MW - 24) / len(options)
        for i, (label, color, selected, action) in enumerate(options):
            items.append(((12 + i * width + 2, y, 12 + (i + 1) * width - 2, y + 28),
                          "dot" if color else "chip", label, color, selected, action))
        y += 36

    if mode == "id":
        row("title", "Ваш ID с сайта")
        row("input", typed or "Введите цифры")
        row("main", "Готово", "ok")
        row("button", "Отмена", "close")
        return items, y + 10
    row("button", "Ввести ID", "id")
    row("button", "Обновить", "refresh")
    row("button", "Обнулить сессию", "reset")
    row("head", "Тема", height=20)
    chips([("", accent, s["bg"] == bg, {"bg": bg, "fg": fg, "accent": accent})
           for bg, fg, accent in THEMES.values()])
    row("head", "Цвет рамки", height=20)
    chips([("", color, s["accent"] == color, {"accent": color}) for color in DOTS])
    row("head", "Размер", height=20)
    chips([(f"{int(v * 100)}%", None, s["scale"] == v, {"scale": v}) for v in (0.8, 1.0, 1.3, 1.6)])
    row("head", "Прозрачность", height=20)
    chips([(f"{int(v * 100)}%", None, s["alpha"] == v, {"alpha": v}) for v in (0.6, 0.8, 0.95, 1.0)])
    row("button", "Картинка фона", "image")
    row("button", "Убрать картинку", "noimage")
    row("danger", "Закрыть программу", "quit")
    return items, y + 10


def panel_image(items, height, hover):
    img = Image.new("RGBA", (MW * 2, height * 2), s["bg"])
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([2, 2, MW * 2 - 3, height * 2 - 3], radius=34, outline=s["accent"], width=3)
    for i, (rect, kind, label, color, selected, action) in enumerate(items):
        x1, y1, x2, y2 = (v * 2 for v in rect)
        cx, cy, hot = (x1 + x2) / 2, (y1 + y2) / 2, i == hover and action is not None
        if kind == "dot":
            r = 24 if hot or selected else 20
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color,
                      outline="#ffffff" if selected else None, width=4)
            continue
        if kind in ("main", "input", "chip") or hot:
            fill = s["accent"] if kind == "main" or selected or (hot and kind != "input") else None
            d.rounded_rectangle([x1, y1, x2, y2], radius=20, fill=fill,
                                outline=s["accent"] if kind in ("input", "chip") else None, width=2)
        ink = "#ffffff" if kind == "main" or selected or (hot and kind != "input") else s["fg"]
        if kind == "head":
            ink = s["accent"]
        if kind == "danger" and not hot:
            ink = RED
        if kind == "chip":
            d.text((cx, cy), label, font=font(22), fill=ink, anchor="mm")
        else:
            d.text((x1 + 20, cy), label, font=font(22 if kind == "head" else 26), fill=ink, anchor="lm")
    return rounded(img, 36)


def close_panel():
    global panel
    if panel:
        panel.destroy()
        panel = None


def open_panel(x, y, mode="menu"):
    global panel
    close_panel()
    win = panel = tk.Toplevel(root)
    win.overrideredirect(True)
    win.attributes("-topmost", True)
    if sys.platform == "win32":
        win.attributes("-transparentcolor", KEY)
    view = tk.Label(win, bd=0, bg=KEY, cursor="hand2")
    view.pack()
    typed, hover, items = "", None, []

    def paint():
        nonlocal items
        items, height = layout(mode, typed)
        view.img = ImageTk.PhotoImage(panel_image(items, height, hover))
        view.config(image=view.img)
        left = min(x, win.winfo_screenwidth() - MW - 8)
        top = max(min(y, win.winfo_screenheight() - height - 48), 8)
        win.geometry(f"{MW}x{height}+{left}+{top}")

    def find(e):
        for i, (r, *_) in enumerate(items):
            if r[0] <= e.x <= r[2] and r[1] <= e.y <= r[3]:
                return i

    def move(e):
        nonlocal hover
        i = find(e)
        if i != hover:
            hover = i
            paint()

    def confirm():
        if typed:
            uid = int(typed)
            if uid != s["id"]:
                session.clear()
                data.update(rank=0, mmr=None, delta=None, status="Загрузка…")
                put(id=uid)
            close_panel()
            refresh()

    def click(e):
        i = find(e)
        if i is None or items[i][5] is None:
            return
        action = items[i][5]
        if isinstance(action, dict):
            put(**action)
            paint()
        elif action == "id":
            open_panel(x, y, "id")
        elif action == "ok":
            confirm()
        elif action == "quit":
            root.destroy()
        else:
            close_panel()
            if action == "refresh":
                data["status"] = "Загрузка…"
                draw()
                refresh()
            elif action == "reset":
                reset_session()
            elif action == "image":
                put(image=filedialog.askopenfilename(
                    parent=root, filetypes=[("Картинки", "*.png *.jpg *.jpeg *.bmp *.gif")]) or None)
            elif action == "noimage":
                put(image="")

    def key(e):
        nonlocal typed
        if e.keysym == "Escape":
            close_panel()
        elif mode != "id":
            return
        elif e.keysym in ("Return", "KP_Enter"):
            confirm()
        else:
            if e.keysym == "BackSpace":
                typed = typed[:-1]
            elif e.state & 4 and e.keycode == 86:  # Ctrl+V при любой раскладке
                try:
                    typed = "".join(ch for ch in root.clipboard_get() if ch in "0123456789")[:12]
                except tk.TclError:
                    pass
            elif e.char and e.char in "0123456789":
                typed = (typed + e.char)[:12]
            paint()

    def lost(_):
        if panel is win and win.focus_displayof() is None:
            close_panel()

    view.bind("<Motion>", move)
    view.bind("<Button-1>", click)
    win.bind("<Key>", key)
    paint()
    win.focus_force()
    win.after(300, lambda: panel is win and win.bind("<FocusOut>", lambda e: win.after(100, lambda: lost(e))))


def main():
    global root, label
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    root.title("Sakura")
    root.overrideredirect(True)
    if sys.platform == "win32":
        root.attributes("-transparentcolor", KEY)
    label = tk.Label(root, bd=0, bg=KEY)
    label.pack()

    start = [0, 0]

    def press(e):
        start[:] = e.x, e.y

    def drag(e):
        s["x"], s["y"] = e.x_root - start[0], e.y_root - start[1]
        root.geometry(f"+{s['x']}+{s['y']}")

    label.bind("<Button-1>", press)
    label.bind("<B1-Motion>", drag)
    label.bind("<ButtonRelease-1>", lambda e: save())
    label.bind("<Button-3>", lambda e: open_panel(e.x_root, e.y_root))
    draw()
    poll()
    tick()
    if sys.platform == "win32":
        game_guard()
    if not s["id"]:
        root.after(300, lambda: open_panel(s["x"] + 40, s["y"] + 80, "id"))
    root.mainloop()


if __name__ == "__main__":
    main()
