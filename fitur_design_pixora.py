import os
import sys
import math
import queue
import threading
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox

from PIL import Image, ImageDraw, ImageOps, ImageTk

# ------------------------------------------------------------------
# UKURAN & WARNA (palet krem - kuning - peach - cokelat)
# ------------------------------------------------------------------
W, H = 900, 540
CREAM = "#FFF9E8"
YELLOW = "#FFD77A"
PEACH = "#EBB07A"
ORANGE = "#E8985E"
LOGO = "#EE8E73"
BROWN = "#5A4636"
MUTED = "#B79F86"
GRAY = "#CFC4B6"
SOFT = "#FFF1C9"
SL_X1, SL_X2 = 430, 870   # rentang slider kualitas
EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
FONT = "Segoe UI"

RESIZES = [("Asli", 0), ("1920 px", 1920), ("1280 px", 1280), ("800 px", 800)]
FORMATS = ["Asli", "JPEG", "WEBP", "PNG"]


# ------------------------------------------------------------------
# FUNGSI BANTU
# ------------------------------------------------------------------
def fmt_size(b):
    for unit in ("B", "KB", "MB", "GB"):
        if b < 1024:
            return f"{b:.0f} {unit}" if unit == "B" else f"{b:.1f} {unit}"
        b /= 1024
    return f"{b:.1f} TB"


def wave_path(ya, yb, amp, phase):
    """Jalur gelombang S dari kiri ke kanan (melewati tepi layar)."""
    pts = []
    for i in range(101):
        t = i / 100
        x = -60 + (W + 120) * t
        y = ya + (yb - ya) * t + amp * math.sin(2 * math.pi * t + phase)
        pts.append((x, y))
    return pts


def make_bg(kind):
    """Background krem dengan pita gelombang kuning + peach (anti-aliasing 3x)."""
    s = 3
    img = Image.new("RGB", (W * s, H * s), CREAM)
    d = ImageDraw.Draw(img)

    def band(pts):
        for dy, width, col in ((0, 52, YELLOW), (34, 28, PEACH)):
            top = [(x * s, (y + dy - width / 2) * s) for x, y in pts]
            bot = [(x * s, (y + dy + width / 2) * s) for x, y in reversed(pts)]
            d.polygon(top + bot, fill=col)

    if kind in ("top", "both"):
        band(wave_path(150, -10, 22, 0.0))
    if kind in ("bottom", "both"):
        band(wave_path(H - 10, H - 110, 22, 3.0))
    return img.resize((W, H), Image.LANCZOS)


def make_thumb(path, size=40):
    """Thumbnail foto berbentuk lingkaran."""
    k = 3
    im = Image.open(path)
    im.draft("RGB", (size * 4, size * 4))
    im = ImageOps.exif_transpose(im).convert("RGB")
    im = ImageOps.fit(im, (size * k, size * k))
    mask = Image.new("L", (size * k, size * k), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size * k - 1, size * k - 1], fill=255)
    im.putalpha(mask)
    return ImageTk.PhotoImage(im.resize((size, size), Image.LANCZOS))


def rrect(cv, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, **kw)


def draw_icon(cv, name, cx, cy, s, color, tag):
    lw = max(2, int(s / 5))
    ln = dict(fill=color, width=lw, capstyle="round", joinstyle="round", tags=tag)
    if name == "back":
        cv.create_line(cx + s * .4, cy - s, cx - s * .5, cy, cx + s * .4, cy + s, **ln)
    elif name == "trash":
        cv.create_line(cx - s, cy - s * .6, cx + s, cy - s * .6, **ln)
        cv.create_line(cx - s * .3, cy - s * .9, cx + s * .3, cy - s * .9, **ln)
        cv.create_line(cx - s * .7, cy - s * .4, cx - s * .55, cy + s, cx + s * .55, cy + s,
                       cx + s * .7, cy - s * .4, **ln)
    elif name == "folder":
        cv.create_line(cx - s, cy - s * .7, cx - s * .2, cy - s * .7, cx + s * .1, cy - s * .35,
                       cx + s, cy - s * .35, cx + s, cy + s * .7, cx - s, cy + s * .7, cx - s, cy - s * .7, **ln)
    elif name == "play":
        cv.create_polygon(cx - s * .55, cy - s * .9, cx + s * .95, cy, cx - s * .55, cy + s * .9,
                          fill=color, outline=color, joinstyle="round", tags=tag)
    elif name == "check":
        cv.create_line(cx - s, cy, cx - s * .3, cy + s * .7, cx + s, cy - s * .7, **ln)
    elif name == "help":
        cv.create_text(cx, cy, text="?", fill=color, font=(FONT, int(s * 1.6), "bold"), tags=tag)


def draw_vinyl(cv, cx, cy, r, tag):
    """Piringan hitam. Mengembalikan id dua busur kilau agar bisa diputar."""
    cv.create_oval(cx - r, cy - r, cx + r, cy + r, fill=BROWN, outline="#3d2f24", width=2, tags=tag)
    for k in (.88, .76, .64, .52):
        cv.create_oval(cx - r * k, cy - r * k, cx + r * k, cy + r * k, outline="#6c5744", tags=tag)
    arcs = []
    for st in (30, 210):
        arcs.append(cv.create_arc(cx - r * .82, cy - r * .82, cx + r * .82, cy + r * .82, start=st,
                                  extent=40, style="arc", outline="#9a7f66", width=3, tags=tag))
    lr = r * .36
    cv.create_oval(cx - lr, cy - lr, cx + lr, cy + lr, fill="#C4AA94", outline="", tags=tag)
    hr = r * .09
    cv.create_oval(cx - hr, cy - hr, cx + hr, cy + hr, fill=CREAM, outline="", tags=tag)
    return arcs


def draw_logo(cv, cx, cy, size, tag):
    """Logo retro: teks dengan bayangan berlapis + piringan kecil."""
    r = size * .17
    ay = cy - size * .78
    cv.create_oval(cx - r, ay - r, cx + r, ay + r, outline=LOGO, width=3, tags=tag)
    cv.create_oval(cx - r * .35, ay - r * .35, cx + r * .35, ay + r * .35, fill=LOGO, outline="", tags=tag)
    f = (FONT, int(size * .55), "bold")
    for off, col in ((5, YELLOW), (2.5, PEACH)):
        cv.create_text(cx + off, cy + off, text="PIXORA", fill=col, font=f, tags=tag)
    cv.create_text(cx, cy, text="PIXORA", fill=LOGO, font=f, tags=tag)
    cv.create_text(cx, cy + size * .6, text="PHOTO COMPRESSOR", fill=BROWN,
                   font=(FONT, max(8, int(size * .22))), tags=tag)


# ------------------------------------------------------------------
# APLIKASI
# ------------------------------------------------------------------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Pixora")
        self.resizable(False, False)
        x = (self.winfo_screenwidth() - W) // 2
        y = max((self.winfo_screenheight() - H) // 2 - 20, 0)
        self.geometry(f"{W}x{H}+{x}+{y}")

        self.bg = {k: ImageTk.PhotoImage(make_bg(k)) for k in ("both", "top", "bottom", "none")}

        self.cv = tk.Canvas(self, width=W, height=H, highlightthickness=0, bd=0, bg=CREAM)
        self.cv.pack()

        # state
        self.image_path = None
        self.image_thumb = None
        self.out_dir = ""
        self.q = 70
        self.resize_i, self.fmt_i = 0, 0
        self.dragging = False
        self.page = ""
        self.anim_job = self.spin_job = None
        self.msg_queue = queue.Queue()
        self.last_out = ""
        self.bc = 0

        # event global
        self.cv.bind("<B1-Motion>", lambda e: self.slide(e) if self.dragging else None)
        self.cv.bind("<ButtonRelease-1>", lambda e: setattr(self, "dragging", False))

        self.show_splash()

    

    # ---------- util ----------
    def clear(self):
        for job in (self.anim_job, self.spin_job):
            if job:
                self.after_cancel(job)
        self.anim_job = self.spin_job = None
        self.dragging = False
        self.cv.delete("all")
        self.cv.config(cursor="")

    def clear_files(self):
        self.image_path = None
        self.image_thumb = None

        if hasattr(self, "core"):
            self.core.image_path = None
            self.core.original_image = None
            self.core.compressed_data = None
            self.core.compressed_size = 0
            self.core.original_size = 0
            self.core.image_format = None

        self.draw_rows()

    def set_bg(self, kind):
        self.cv.create_image(0, 0, image=self.bg[kind], anchor="nw")

    def click(self, tag, cmd):
        cv = self.cv
        cv.tag_bind(tag, "<Enter>", lambda e: cv.config(cursor="hand2"))
        cv.tag_bind(tag, "<Leave>", lambda e: cv.config(cursor=""))
        cv.tag_bind(tag, "<ButtonRelease-1>", lambda e: cmd())

    def hit(self, x1, y1, x2, y2, tag, color=CREAM):
        """Area klik tak terlihat (harus berisi warna agar bisa diklik)."""
        self.cv.create_rectangle(x1, y1, x2, y2, fill=color, outline="", tags=tag)

    def button(self, x, y, w, h, text, cmd, primary=True):
        cv = self.cv
        self.bc += 1
        tag = f"btn{self.bc}"
        rrect(cv, x, y + 4, x + w, y + h + 4, 10, fill="#C98A55" if primary else "#EAD9B0", outline="", tags=tag)
        body = rrect(cv, x, y, x + w, y + h, 10, fill=PEACH if primary else "#FFFDF4",
                     outline="" if primary else "#E5CDA0", width=1, tags=tag)
        cv.create_text(x + w / 2, y + h / 2, text=text, fill=BROWN, font=(FONT, 11, "bold"), tags=tag)
        normal, hover = (PEACH, "#F2BE8E") if primary else ("#FFFDF4", "#FFF3D1")
        cv.tag_bind(tag, "<Enter>", lambda e: (cv.itemconfig(body, fill=hover), cv.config(cursor="hand2")))
        cv.tag_bind(tag, "<Leave>", lambda e: (cv.itemconfig(body, fill=normal), cv.config(cursor="")))
        cv.tag_bind(tag, "<ButtonRelease-1>", lambda e: cmd())

    # ==============================================================
    # 1. SPLASH
    # ==============================================================
    def show_splash(self):
        self.clear()
        self.page = "splash"
        self.set_bg("both")
        draw_logo(self.cv, W / 2, 255, 92, "logo")
        self.cv.create_text(W / 2, 345, text="KOMPRESS FOTO  •  HEMAT RUANG  •  GAMBAR TAJAM",
                            fill=MUTED, font=(FONT, 9))
        self.cv.bind("<Button-1>", lambda e: self.show_welcome() if self.page == "splash" else None)
        self.anim_job = self.after(2200, self.show_welcome)

    # ==============================================================
    # 2. WELCOME
    # ==============================================================
    def show_welcome(self):
        self.clear()
        self.page = "welcome"
        self.set_bg("bottom")
        cv = self.cv
        draw_logo(cv, 270, 235, 80, "logo")
        cv.create_text(270, 330, text="KOMPRES FOTO  •  HEMAT RUANG  •  GAMBAR TAJAM", fill=MUTED, font=(FONT, 9))

        # panel kuning di sisi kanan
        rrect(cv, 540, -50, W + 60, H + 50, 40, fill=YELLOW, outline="")
        cv.create_text(585, 150, text="Selamat Datang!", anchor="w", fill=BROWN, font=(FONT, 24, "bold"))
        cv.create_text(585, 195, anchor="nw", width=270, fill="#8A6A4A", font=(FONT, 11),
                       text="Putar ulang kenangan tanpa bikin memori penuh. ")
        self.button(585, 320, 230, 50, "START", self.show_main, True)
        self.button(585, 390, 230, 50, "HOW TO USE", self.show_help, False)

    def show_help(self):
        messagebox.showinfo(
            "Cara Pakai",
            "1. Ketuk piringan hitam untuk menambah foto.\n"
            "2. Geser slider bergelombang untuk mengatur kualitas.\n"
            "3. Pilih ukuran dan format (ketuk chip untuk mengganti).\n"
            "4. Tekan tombol Play untuk mulai mengompres.")

    # ==============================================================
    # 3. FOTO SAYA (halaman utama)
    # ==============================================================
    def show_main(self):
        self.clear()
        self.page = "main"
        self.set_bg("none")
        cv = self.cv

        # header
        self.hit(8, 16, 56, 64, "back")
        draw_icon(cv, "back", 32, 40, 9, BROWN, "back")
        self.click("back", self.show_welcome)
        cv.create_text(W / 2, 40, text="Foto Saya", fill=BROWN, font=(FONT, 13, "bold"))
        cv.create_line(405, 85, 405, 505, fill="#EBD9AE", width=2)

        # ---- kolom kiri: piringan + kontrol ----
        draw_vinyl(cv, 205, 195, 100, "disc")
        self.click("disc", self.add_files)
        self.hint = cv.create_text(205, 328, fill=MUTED, font=(FONT, 9), justify="center")

        y = 440
        for cx, ic, tag, cmd, label in ((95, "folder", "c_dir", self.choose_folder, ""),
                                        (285, "trash", "c_clr", self.reset_image, "Reset Image"),
                                        (350, "help", "c_help", self.show_help, "Bantuan")):
            self.hit(cx - 28, y - 28, cx + 28, y + 28, tag)
            draw_icon(cv, ic, cx, y, 11, BROWN, tag)
            lbl = cv.create_text(cx, y + 40, text=label, fill=MUTED, font=(FONT, 8), tags=tag)
            if tag == "c_dir":
                self.dir_lbl = lbl
            self.click(tag, cmd)
        self.update_dir_label()

        play_oval = cv.create_oval(205 - 34, y - 34, 205 + 34, y + 34, fill=CREAM, outline=ORANGE, width=3, tags="play")
        draw_icon(cv, "play", 208, y, 15, ORANGE, "play")
        cv.create_text(205, y + 50, text="Kompres", fill=ORANGE, font=(FONT, 8, "bold"))
        cv.tag_bind("play", "<Enter>", lambda e: (cv.itemconfig(play_oval, fill=SOFT), cv.config(cursor="hand2")))
        cv.tag_bind("play", "<Leave>", lambda e: (cv.itemconfig(play_oval, fill=CREAM), cv.config(cursor="")))
        cv.tag_bind("play", "<ButtonRelease-1>", lambda e: self.start_compress())

        # ---- kolom kanan: daftar foto + pengaturan ----
        cv.create_text(430, 423, text="Kualitas", anchor="w", fill=BROWN, font=(FONT, 10, "bold"))
        self.qval = cv.create_text(SL_X2, 423, text=f"{self.q}%", anchor="e", fill=ORANGE, font=(FONT, 10, "bold"))
        self.draw_slider()

        self.chip_text = {}
        for x1, x2, name in ((430, 640, "resize"), (660, 870, "fmt")):
            tag = f"chip_{name}"
            rrect(cv, x1, 486, x2, 518, 16, fill=SOFT, outline=PEACH, width=2, tags=tag)
            self.chip_text[name] = cv.create_text((x1 + x2) / 2, 502, fill=BROWN, font=(FONT, 9, "bold"), tags=tag)
            self.click(tag, self.cycle_resize if name == "resize" else self.cycle_fmt)
        self.update_chips()

    # ---- pilih gambar ----
    def add_files(self):
        path = filedialog.askopenfilename(
            title="Pilih Satu Gambar",
            filetypes=[
                ("Image Files", "*.jpg *.jpeg *.png *.webp *.bmp")
            ]
        )

        if not path:
            return

        self.image_path = path

        try:
            self.image_thumb = make_thumb(path, 80)
        except Exception as e:
            messagebox.showerror("Error", f"Gagal membuka gambar: {e}")
            self.image_path = None
            self.image_thumb = None
            return

        if hasattr(self, "core"):
            if not self.core.load_image(path):
                self.clear_files()
                return

        self.draw_rows()

    def open_folder(self):
        if not self.out_dir:
            messagebox.showwarning("Peringatan", "Pilih folder terlebih dahulu!")
            return

        os.startfile(self.out_dir)

    #--- compress ---
    def start_compress(self):
        if not self.image_path:
            messagebox.showwarning("Peringatan", "Pilih gambar terlebih dahulu!")
            return

        if not hasattr(self, "core"):
            return

        result = self.core.compress_image()

        if result is None:
            return

        self.show_result()

    # ----- daftar foto (scroll dengan mouse wheel) -----
    def draw_rows(self):
        cv = self.cv
        cv.delete("row")

        if self.image_path is None:
            cv.create_text(650, 230, text="Belum ada gambar", fill=GRAY, font=(FONT, 11), tags="row")
            cv.itemconfig(self.hint, text="Ketuk piringan untuk memilih gambar")
            return

        name = os.path.basename(self.image_path)
        size = fmt_size(os.path.getsize(self.image_path))

        if self.image_thumb:
            cv.create_image(470, 220, image=self.image_thumb, tags="row")

        cv.create_text(570, 210, text=name, anchor="w", fill=BROWN, font=(FONT, 10, "bold"), tags="row")

        cv.create_text(570, 235, text=size, anchor="w", fill=MUTED, font=(FONT, 9), tags="row")

        cv.itemconfig(self.hint, text="1 gambar dipilih")

    #---- download image ----

    def download_image(self):
        if not self.image_path:
            messagebox.showwarning("Peringatan", "Pilih gambar terlebih dahulu!")
            return

        if not hasattr(self, "core") or self.core.compressed_data is None:
            messagebox.showwarning("Peringatan", "Kompres gambar terlebih dahulu!")
            return

        if not self.out_dir:
            messagebox.showwarning("Peringatan", "Pilih folder penyimpanan terlebih dahulu!")
            return

        format_pil = self.core.output_format

        if format_pil == "Asli":
            format_pil = self.core.image_format

        extension = {
            "JPEG": ".jpg",
            "WEBP": ".webp",
            "PNG": ".png"
        }[format_pil]

        filename = os.path.splitext(os.path.basename(self.image_path))[0]
        save_path = os.path.join(
            self.out_dir,
            filename + "_compressed" + extension
        )

        self.core.download_image(save_path)

    def reset_image(self):
    
        if hasattr(self, "core"):
            self.core.image_path = None
            self.core.original_image = None
            self.core.compressed_data = None
            self.core.compressed_size = 0
            self.core.original_size = 0
            self.core.image_format = None
            self.core.compression_level = self.core.DEFAULT_LEVEL

        self.image_path = None
        self.image_thumb = None
        self.q = 60

        self.draw_rows()
        self.draw_slider()

    #---- folder penyimpanan ----
    def choose_folder(self):
        folder = filedialog.askdirectory(title="Pilih Folder Penyimpanan")

        if folder:
            self.out_dir = folder
            self.update_dir_label()

    # ----- slider kualitas bergelombang -----
    def draw_slider(self):
        cv = self.cv
        cv.delete("qs")
        x1, x2, y = SL_X1, SL_X2, 452
        kx = x1 + (x2 - x1) * (self.q - 10) / 85
        cv.create_rectangle(x1 - 14, y - 18, x2 + 14, y + 18, fill=CREAM, outline="", tags=("qs", "qhit"))

        def pts(xa, xb):
            out = []
            for x in range(int(xa), int(xb) + 1, 3):
                out += [x, y + 4 * math.sin((x - x1) / 16)]
            return out

        right, left = pts(kx, x2), pts(x1, kx)
        if len(right) >= 4:
            cv.create_line(*right, fill=GRAY, width=4, smooth=True, capstyle="round", tags="qs")
        if len(left) >= 4:
            cv.create_line(*left, fill=ORANGE, width=4, smooth=True, capstyle="round", tags="qs")
        ky = y + 4 * math.sin((kx - x1) / 16)
        cv.create_oval(kx - 8, ky - 8, kx + 8, ky + 8, fill=ORANGE, outline=CREAM, width=2, tags="qs")
        cv.tag_bind("qs", "<ButtonPress-1>", self.slide_start)
        cv.tag_bind("qs", "<Enter>", lambda e: cv.config(cursor="hand2"))
        cv.tag_bind("qs", "<Leave>", lambda e: cv.config(cursor=""))

    def slide_start(self, e):
        self.dragging = True
        self.slide(e)

    def slide(self, e):
        frac = min(1, max(0, (e.x - SL_X1) / (SL_X2 - SL_X1)))
        self.q = int(round(10 + 85 * frac))
        self.cv.itemconfig(self.qval, text=f"{self.q}%")
        self.draw_slider()

        if hasattr(self, "core"):
            self.core.on_level_change(self.q)

    # ----- chip & folder -----
    def update_chips(self):
        self.cv.itemconfig(self.chip_text["resize"], text=f"Ukuran: {RESIZES[self.resize_i][0]}")
        self.cv.itemconfig(self.chip_text["fmt"], text=f"Format: {FORMATS[self.fmt_i]}")

    def cycle_resize(self):
        self.resize_i = (self.resize_i + 1) % len(RESIZES)
        self.update_chips()

    def cycle_fmt(self):
        self.fmt_i = (self.fmt_i + 1) % len(FORMATS)

        if hasattr(self, "core"):
            self.core.output_format = FORMATS[self.fmt_i]

        self.update_chips()
    def update_dir_label(self):
        txt = os.path.basename(self.out_dir.rstrip("/\\")) if self.out_dir else "Otomatis"
        self.cv.itemconfig(self.dir_lbl, text=txt[:18])

    # ==============================================================
    # 4. LOADING (piringan hitam berputar + progress bergelombang)
    # ==============================================================

    def show_loading(self):
        self.clear()
        self.page = "loading"
        self.set_bg("bottom")
        cv = self.cv
        self.arcs = draw_vinyl(cv, 270, 255, 135, "disc")
        cv.create_text(650, 205, text="Mengompres foto...", fill=BROWN, font=(FONT, 22, "bold"))
        self.sub = cv.create_text(650, 242, text="Mempersiapkan...", fill=MUTED, font=(FONT, 10))
        self.pct = cv.create_text(650, 352, text="0%", fill=ORANGE, font=(FONT, 14, "bold"))
        self.frac, self.angle, self.phase = 0.0, 90, 0.0
        self.spin_step()

    def spin_step(self):
        self.angle = (self.angle - 9) % 360
        for k, a in enumerate(self.arcs):
            self.cv.itemconfig(a, start=(self.angle + 180 * k) % 360)
        self.phase += 0.3
        self.draw_progress()
        self.spin_job = self.after(35, self.spin_step)

    def draw_progress(self):
        cv = self.cv
        cv.delete("pbar")
        x1, x2, y = 480, 820, 302
        kx = x1 + (x2 - x1) * self.frac

        def pts(xa, xb):
            out = []
            for x in range(int(xa), int(xb) + 1, 3):
                out += [x, y + 5 * math.sin((x - x1) / 14 - self.phase)]
            return out

        right, left = pts(kx, x2), pts(x1, kx)
        if len(right) >= 4:
            cv.create_line(*right, fill=GRAY, width=4, smooth=True, capstyle="round", tags="pbar")
        if len(left) >= 4:
            cv.create_line(*left, fill=ORANGE, width=4, smooth=True, capstyle="round", tags="pbar")
        ky = y + 5 * math.sin((kx - x1) / 14 - self.phase)
        cv.create_oval(kx - 8, ky - 8, kx + 8, ky + 8, fill=ORANGE, outline=CREAM, width=2, tags="pbar")

    def poll(self):
        try:
            while True:
                msg = self.msg_queue.get_nowait()
                if msg[0] == "progress":
                    _, i, n, name = msg
                    self.frac = i / n
                    self.cv.itemconfig(self.sub, text=f"{i}/{n}  •  {name[:28]}")
                    self.cv.itemconfig(self.pct, text=f"{int(self.frac * 100)}%")
                else:
                    self.show_result(msg[1])
                    return
        except queue.Empty:
            pass
        self.after(50, self.poll)

    # ==============================================================
    # 5. SELESAI
    # ==============================================================
    def show_result(self):
        self.clear()
        self.page = "result"
        self.set_bg("both")
        cv = self.cv

        old = self.core.original_size
        new = self.core.compressed_size
        saved = old - new
        pct = (saved / old * 100) if old else 0

        cv.create_oval(
            270 - 85, 270 - 85, 270 + 85, 270 + 85,
            fill=ORANGE, outline=CREAM, width=5
        )
        draw_icon(cv, "check", 270, 270, 36, "white", "chk")

        cv.create_text(650, 185, text="Selesai!", fill=BROWN,
                    font=(FONT, 28, "bold"))
        cv.create_text(650, 233, text="Gambar berhasil dikompresi",
                    fill="#8A6A4A", font=(FONT, 12))
        cv.create_text(650, 278,
                    text=f"{fmt_size(old)} → {fmt_size(new)}",
                    fill=BROWN, font=(FONT, 17, "bold"))

        if pct >= 0:
            text_result = f"Hemat {pct:.2f}%"
        else:
            text_result = f"Ukuran bertambah {abs(pct):.2f}%"

        cv.create_text(650, 314, text=text_result,
                    fill=ORANGE, font=(FONT, 13, "bold"))

        self.button(430, 385, 140, 50, "Download", self.download_image, True)
        self.button(580, 385, 140, 50, "Buka Folder", self.open_folder, False)
        self.button(730, 385, 140, 50, "Kembali", self.show_main, False)