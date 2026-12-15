"""
saber_gui.py - desktop app for Gamepower Saber RGB keyboards (SONiX 0C45:8006).
EXPERIMENTAL and unofficial. See README.md.
"""
import os
import queue
import sys
import threading
from tkinter import colorchooser, messagebox

import customtkinter as ctk

import saber_core as core

VERSION = "0.2.0"
COOLDOWN_S = 3  # every write is stored in the keyboard: no rapid re-applies
PRESETS = ["#ff2d2d", "#ff8a00", "#ffd400", "#22d34a", "#00d1ff",
           "#2d6bff", "#a24bff", "#ff4bd8", "#ffffff"]
GREEN, RED, GRAY = "#22c55e", "#ef4444", "#9ca3af"

STR = {
    "en": {
        "title": "Saber RGB",
        "subtitle": "Unofficial lighting control for Gamepower Saber RGB",
        "connected": "Keyboard connected",
        "disconnected": "Keyboard not found",
        "effect": "EFFECT",
        "color": "COLOR",
        "custom": "Custom...",
        "spectrum": "Full spectrum (ignore color)",
        "brightness": "BRIGHTNESS  (0 = off)",
        "speed": "SPEED",
        "apply": "Apply to keyboard",
        "writing": "Writing to the keyboard...",
        "ok": "Done: the keyboard accepted the setting.",
        "fail": ("The keyboard did not confirm the write. Try again; if the lighting "
                 "looks wrong, unplug and replug the keyboard."),
        "err": "Error: {}",
        "warn_title": "Before you continue",
        "warn_body": ("This writes the lighting setting into the keyboard's own "
                      "(persistent) memory.\n\nExperimental software, tested on a "
                      "single keyboard model. Use at your own risk.\n\nContinue?"),
        "note": ("Settings are stored in the keyboard, so Apply is limited to one "
                 "write every few seconds.\n"
                 "The edge light strip is not controlled by this app: change its "
                 "pattern with Fn + PgDn on the keyboard."),
    },
    "tr": {
        "title": "Saber RGB",
        "subtitle": "Gamepower Saber RGB için resmi olmayan ışık kontrolü",
        "connected": "Klavye bağlı",
        "disconnected": "Klavye bulunamadı",
        "effect": "EFEKT",
        "color": "RENK",
        "custom": "Özel...",
        "spectrum": "Tüm spektrum (rengi yoksay)",
        "brightness": "PARLAKLIK  (0 = kapalı)",
        "speed": "HIZ",
        "apply": "Klavyeye uygula",
        "writing": "Klavyeye yazılıyor...",
        "ok": "Tamam: klavye ayarı kabul etti.",
        "fail": ("Klavye yazmayı onaylamadı. Tekrar deneyin; ışık garip görünüyorsa "
                 "USB'yi çıkarıp takın."),
        "err": "Hata: {}",
        "warn_title": "Devam etmeden önce",
        "warn_body": ("Bu işlem ışık ayarını klavyenin kendi (kalıcı) belleğine "
                      "yazar.\n\nDeneysel yazılım, tek bir klavye modelinde test "
                      "edildi. Sorumluluk size aittir.\n\nDevam edilsin mi?"),
        "note": ("Ayarlar klavyenin içinde saklanır, bu yüzden Uygula birkaç saniyede "
                 "bir kullanılabilir.\n"
                 "Kenar ışık şeridi bu uygulamayla kontrol edilmez: desenini "
                 "klavyede Fn + PgDn ile değiştirin."),
    },
}


def detect_lang():
    """English by default; set the environment variable SABER_LANG=tr for Turkish."""
    return "tr" if os.environ.get("SABER_LANG", "en").lower().startswith("tr") else "en"


def resource_path(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.s = STR[detect_lang()]
        self.title(f"{self.s['title']}  v{VERSION}")
        self.geometry("460x760")
        self.resizable(False, False)
        self.rgb = hex_to_rgb(PRESETS[3])
        self.results = queue.Queue()
        self.confirmed = False
        self.busy = False

        self._build()
        self._refresh_connection()
        self.after(100, self._poll)
        self.after(3000, self._watch_connection)
        if sys.platform == "win32":  # CTk resets the icon shortly after start-up
            self.after(250, self._set_icon)

    # ---------------------------------------------------------------- layout
    def _set_icon(self):
        try:
            self.iconbitmap(resource_path(os.path.join("assets", "icon.ico")))
        except Exception:
            pass

    def _card(self, title):
        f = ctk.CTkFrame(self, corner_radius=14)
        f.pack(fill="x", padx=20, pady=6)
        ctk.CTkLabel(f, text=title, text_color=GRAY,
                     font=ctk.CTkFont(size=11, weight="bold")).pack(
            anchor="w", padx=16, pady=(12, 4))
        return f

    def _build(self):
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=22, pady=(18, 4))
        ctk.CTkLabel(head, text=self.s["title"],
                     font=ctk.CTkFont(size=26, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(head, text=self.s["subtitle"], text_color=GRAY,
                     font=ctk.CTkFont(size=12)).pack(anchor="w")
        self.conn = ctk.CTkLabel(head, text="", font=ctk.CTkFont(size=12, weight="bold"))
        self.conn.pack(anchor="w", pady=(6, 0))

        # effect
        c = self._card(self.s["effect"])
        self.mode_names = [f"{k}.  {v}" for k, v in core.MODES.items()]
        self.mode_var = ctk.StringVar(value=self.mode_names[0])
        ctk.CTkOptionMenu(c, values=self.mode_names, variable=self.mode_var,
                          height=34).pack(fill="x", padx=16, pady=(0, 14))

        # colour
        c = self._card(self.s["color"])
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=14)
        self.swatches = []
        for h in PRESETS:
            b = ctk.CTkButton(row, text="", width=34, height=34, corner_radius=17,
                              fg_color=h, hover_color=h, border_width=2,
                              border_color=("gray65", "gray30"),
                              command=lambda h=h: self.set_color(hex_to_rgb(h)))
            b.pack(side="left", padx=2)
            self.swatches.append(b)
        row2 = ctk.CTkFrame(c, fg_color="transparent")
        row2.pack(fill="x", padx=16, pady=(10, 4))
        self.preview = ctk.CTkFrame(row2, width=64, height=30, corner_radius=8,
                                    fg_color="#%02x%02x%02x" % self.rgb)
        self.preview.pack(side="left")
        self.hex_lbl = ctk.CTkLabel(row2, text="#%02X%02X%02X" % self.rgb,
                                    font=ctk.CTkFont(family="Consolas", size=13))
        self.hex_lbl.pack(side="left", padx=10)
        self.custom_btn = ctk.CTkButton(row2, text=self.s["custom"], width=90, height=30,
                                        command=self.pick_color)
        self.custom_btn.pack(side="right")
        self.spec = ctk.BooleanVar(value=False)
        ctk.CTkSwitch(c, text=self.s["spectrum"], variable=self.spec,
                      command=self._toggle_spec).pack(anchor="w", padx=16, pady=(8, 14))

        # brightness / speed
        c = self._card(self.s["brightness"])
        self.bright = self._slider_row_inline(c, 0, 5, 5)
        c = self._card(self.s["speed"])
        self.speed = self._slider_row_inline(c, 1, 9, 5)

        self.apply_btn = ctk.CTkButton(self, text=self.s["apply"], height=46,
                                       font=ctk.CTkFont(size=15, weight="bold"),
                                       command=self.on_apply)
        self.apply_btn.pack(fill="x", padx=20, pady=(12, 6))
        self.status = ctk.CTkLabel(self, text="", wraplength=410, justify="left")
        self.status.pack(fill="x", padx=22, pady=2)
        ctk.CTkLabel(self, text=self.s["note"], text_color=GRAY, wraplength=410,
                     justify="left", font=ctk.CTkFont(size=11)).pack(
            fill="x", padx=22, pady=(6, 12))

    def _slider_row_inline(self, card, lo, hi, init):
        value = ctk.CTkLabel(card, text=str(init), font=ctk.CTkFont(size=13, weight="bold"))
        value.place(relx=1.0, x=-16, y=11, anchor="ne")
        slider = ctk.CTkSlider(card, from_=lo, to=hi, number_of_steps=hi - lo,
                               command=lambda v: value.configure(text=str(int(round(v)))))
        slider.set(init)
        slider.pack(fill="x", padx=16, pady=(2, 14))
        return slider

    # ------------------------------------------------------------- behaviour
    def set_color(self, rgb):
        self.rgb = tuple(int(c) for c in rgb)
        self.preview.configure(fg_color="#%02x%02x%02x" % self.rgb)
        self.hex_lbl.configure(text="#%02X%02X%02X" % self.rgb)

    def pick_color(self):
        rgb, _ = colorchooser.askcolor(color="#%02x%02x%02x" % self.rgb, parent=self)
        if rgb:
            self.set_color(rgb)

    def _toggle_spec(self):
        state = "disabled" if self.spec.get() else "normal"
        for b in self.swatches + [self.custom_btn]:
            b.configure(state=state)

    def _refresh_connection(self):
        try:
            ok = core.keyboard_present()
            self.conn.configure(
                text="● " + (self.s["connected"] if ok else self.s["disconnected"]),
                text_color=GREEN if ok else RED)
        except core.SaberError as e:
            self.conn.configure(text="● " + self.s["err"].format(e), text_color=RED)

    def _watch_connection(self):
        if not self.busy:
            self._refresh_connection()
        self.after(3000, self._watch_connection)

    def on_apply(self):
        if self.busy:
            return
        if not self.confirmed:
            if not messagebox.askokcancel(self.s["warn_title"], self.s["warn_body"],
                                          parent=self):
                return
            self.confirmed = True
        mode = self.mode_names.index(self.mode_var.get()) + 1
        args = (mode, self.rgb, bool(self.spec.get()),
                int(round(self.bright.get())), int(round(self.speed.get())))
        self.busy = True
        self.apply_btn.configure(state="disabled")
        self.status.configure(text=self.s["writing"], text_color=GRAY)
        threading.Thread(target=self._worker, args=args, daemon=True).start()

    def _worker(self, *args):
        log = []
        try:
            ok = core.apply_settings(*args, log=log.append)
            self.results.put(("done", ok))
        except core.SaberError as e:
            self.results.put(("error", str(e)))
        except Exception as e:  # keep the GUI alive whatever happens
            self.results.put(("error", repr(e)))

    def _poll(self):
        try:
            while True:
                kind, value = self.results.get_nowait()
                if kind == "done":
                    self.status.configure(text=self.s["ok"] if value else self.s["fail"],
                                          text_color=GREEN if value else RED)
                else:
                    self.status.configure(text=self.s["err"].format(value), text_color=RED)
                self._cooldown(COOLDOWN_S)
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _cooldown(self, n):
        if n <= 0:
            self.apply_btn.configure(state="normal", text=self.s["apply"])
            self.busy = False
            return
        self.apply_btn.configure(text=f"{self.s['apply']}  ({n})")
        self.after(1000, lambda: self._cooldown(n - 1))


def main():
    try:  # sharper text on Windows high-DPI screens
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    App().mainloop()


if __name__ == "__main__":
    main()
