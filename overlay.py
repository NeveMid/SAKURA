import json, os, queue, threading, urllib.request
import tkinter as tk
from tkinter import colorchooser, filedialog, simpledialog
from PIL import Image, ImageOps, ImageTk

API = "https://qqcljsnwdeyybwxanuzu.supabase.co/functions/v1/api"
CFG = os.path.join(os.getenv("APPDATA", os.path.expanduser("~")), "SakuraOverlay.json")
MEDALS = ["#59636f", "#7d8b5a", "#8f9aa6", "#4fa39a", "#6fae55",
          "#d0a043", "#8f6fd1", "#4f8fe0", "#d9574a"]
s = {"id": None, "scale": 1.0, "alpha": 0.9, "bg": "#0d0818", "fg": "#c4a8ff", "image": "", "x": 20, "y": 120}
try:
    with open(CFG, encoding="utf-8") as f:
        s.update(json.load(f))
except (OSError, ValueError):
    pass
data, jobs = {}, queue.Queue()

def save():
    try:
        with open(CFG, "w", encoding="utf-8") as f:
            json.dump(s, f)
    except OSError:
        pass

def draw():
    k = s["scale"]
    w, h = int(220 * k), int(80 * k)
    root.geometry(f"{w}x{h}+{s['x']}+{s['y']}")
    root.attributes("-alpha", s["alpha"], "-topmost", True)
    c.delete("all")
    c.config(width=w, height=h, bg=s["bg"])
    if s["image"]:
        try:
            c.img = ImageTk.PhotoImage(ImageOps.fit(Image.open(s["image"]).convert("RGB"), (w, h)))
            c.create_image(0, 0, image=c.img, anchor="nw")
        except OSError:
            pass
    def text(x, y, t, size, color=None):
        c.create_text(x * k, y * k, text=t, fill=color or s["fg"], font=("Segoe UI", -int(size * k), "bold"))
    rank = data.get("rank") or 0
    shield = [(40, 8), (68, 20), (62, 56), (40, 72), (18, 56), (12, 20)]
    c.create_polygon([v * k for p in shield for v in p], fill=MEDALS[min(rank // 10, 8)])
    text(40, 38, "★" * (rank % 10), 9)
    mmr = data.get("mmr")
    text(140, 30, "—" if mmr is None else str(mmr), 30)
    d = data.get("delta")
    if data.get("error"):
        text(140, 62, data["error"], 10, "#ff6b6b")
    elif d is not None:
        text(140, 60, f"{d:+d}", 18, "#5fd38a" if d > 0 else "#ff6b6b")

def fetch(uid):
    try:
        with urllib.request.urlopen(f"{API}/overlay?id={uid}", timeout=30) as r:
            jobs.put(json.load(r))
    except urllib.error.HTTPError as e:
        jobs.put({"error": "Войдите на сайте" if e.code == 404 else f"Ошибка {e.code}"})
    except Exception:
        jobs.put({"error": "Нет связи"})

def refresh():
    if s["id"]:
        threading.Thread(target=fetch, args=(s["id"],), daemon=True).start()

def tick():
    refresh()
    root.after(60000, tick)

def poll():
    while not jobs.empty():
        new = jobs.get()
        if "error" not in new:
            data.clear()
        else:
            data.pop("error", None)
        data.update(new)
        draw()
    root.after(200, poll)

def put(key, value):
    if value not in (None, (None, None)):
        s[key] = value
        save(); draw()
        if key == "id":
            refresh()

def ask_id():
    put("id", simpledialog.askinteger("ID", "Ваш ID с сайта:", parent=root))

root = tk.Tk()
root.title("Sakura")
root.overrideredirect(True)
c = tk.Canvas(root, highlightthickness=0)
c.pack()
menu = tk.Menu(root, tearoff=0)
menu.add_command(label="Ввести ID", command=ask_id)
menu.add_command(label="Обновить", command=refresh)
for name, key, values in (("Размер", "scale", (0.8, 1.0, 1.3, 1.6)), ("Прозрачность", "alpha", (0.5, 0.7, 0.9, 1.0))):
    sub = tk.Menu(menu, tearoff=0)
    for v in values:
        sub.add_command(label=f"{int(v * 100)}%", command=lambda key=key, v=v: put(key, v))
    menu.add_cascade(label=name, menu=sub)
menu.add_command(label="Цвет фона", command=lambda: put("bg", colorchooser.askcolor(parent=root)[1]))
menu.add_command(label="Цвет цифр", command=lambda: put("fg", colorchooser.askcolor(parent=root)[1]))
menu.add_command(label="Картинка фона", command=lambda: put("image", filedialog.askopenfilename(parent=root) or None))
menu.add_command(label="Убрать картинку", command=lambda: put("image", ""))
menu.add_command(label="Закрыть", command=root.destroy)
start = [0, 0]
def press(e):
    start[:] = e.x, e.y
def drag(e):
    s["x"], s["y"] = e.x_root - start[0], e.y_root - start[1]
    root.geometry(f"+{s['x']}+{s['y']}")
c.bind("<Button-1>", press)
c.bind("<B1-Motion>", drag)
c.bind("<ButtonRelease-1>", lambda e: save())
c.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))
draw(); poll(); tick()
if not s["id"]:
    root.after(300, ask_id)
root.mainloop()
