import math
import os
import sys
import tkinter as tk


def resource_path(relative_path: str) -> str:
    """Resolve path for both dev scripts and PyInstaller one-file bundles."""
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


class PangYaPCCompass:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("PangYaXlab Wind Compass")
        self.root.attributes("-topmost", True)
        self.root.overrideredirect(True)

        # Load window icon if available
        try:
            ico_path = resource_path("pangya_compass.ico")
            if os.path.exists(ico_path):
                self.root.iconbitmap(ico_path)
        except tk.TclError:
            pass

        # Transparent key color for Windows overlay
        self.transparent_color = "#010203"
        self.root.configure(bg=self.transparent_color)
        try:
            self.root.wm_attributes("-transparentcolor", self.transparent_color)
        except tk.TclError:
            pass

        # State
        self.angle_deg = 0.0
        self.compass_size = 360
        self.center_offset_x = 0.0
        self.center_offset_y = 0.0
        self.is_locked = False
        self.is_collapsed = False
        self.numpad_open = False
        self.numpad_buffer = ""
        self.fresh_input = True

        # Drag state
        self._drag_start_x = 0
        self._drag_start_y = 0
        self._win_start_x = 0
        self._win_start_y = 0

        # Position near top-right
        self.root.geometry("+900+80")

        # Main container
        self.container = tk.Frame(self.root, bg=self.transparent_color)
        self.container.pack(fill="both", expand=True)

        # --- Top Bar ---
        self.top_bar = tk.Frame(self.container, bg="#0f172a")
        self.top_bar.pack(anchor="center", pady=(0, 2))

        self.drag_lbl = tk.Label(
            self.top_bar,
            text=" ⠿ ลาก ",
            bg="#0f172a",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            cursor="fleur",
        )
        self.drag_lbl.pack(side="left", padx=1, pady=2)
        self.drag_lbl.bind("<ButtonPress-1>", self._start_drag)
        self.drag_lbl.bind("<B1-Motion>", self._do_drag)

        self.lock_btn = tk.Button(
            self.top_bar,
            text="🔒 ล็อก",
            bg="#475569",
            fg="#ffffff",
            font=("Segoe UI", 8),
            relief="flat",
            command=self.toggle_lock,
            padx=5,
            pady=1,
        )
        self.lock_btn.pack(side="left", padx=1, pady=2)

        tk.Button(
            self.top_bar,
            text=" - ",
            bg="#334155",
            fg="#ffffff",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            command=lambda: self.resize_compass(-20),
            padx=3,
            pady=1,
        ).pack(side="left", padx=1, pady=2)

        tk.Button(
            self.top_bar,
            text=" + ",
            bg="#334155",
            fg="#ffffff",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            command=lambda: self.resize_compass(20),
            padx=3,
            pady=1,
        ).pack(side="left", padx=1, pady=2)

        self.collapse_btn = tk.Button(
            self.top_bar,
            text="ย่อ",
            bg="#2563eb",
            fg="#ffffff",
            font=("Segoe UI", 8),
            relief="flat",
            command=self.toggle_collapse,
            padx=5,
            pady=1,
        )
        self.collapse_btn.pack(side="left", padx=1, pady=2)

        tk.Button(
            self.top_bar,
            text=" ✕ ",
            bg="#dc2626",
            fg="#ffffff",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            command=self.root.destroy,
            padx=3,
            pady=1,
        ).pack(side="left", padx=1, pady=2)

        # --- Body Container ---
        self.body = tk.Frame(self.container, bg=self.transparent_color)
        self.body.pack()

        # Crosshair Canvas
        self.canvas = tk.Canvas(
            self.body,
            width=self.compass_size,
            height=self.compass_size,
            bg=self.transparent_color,
            highlightthickness=0,
            cursor="crosshair",
        )
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._on_canvas_pointer)
        self.canvas.bind("<B1-Motion>", self._on_canvas_pointer)

        # Center Nudge Row
        nudge_row = tk.Frame(self.body, bg=self.transparent_color)
        nudge_row.pack(pady=(2, 2))
        for label, dx, dy in [("←", -1, 0), ("↑", 0, -1), ("↓", 0, 1), ("→", 1, 0)]:
            tk.Button(
                nudge_row,
                text=label,
                bg="#1e293b",
                fg="#e2e8f0",
                font=("Segoe UI", 8),
                relief="flat",
                width=3,
                command=lambda ox=dx, oy=dy: self.nudge_center(ox, oy),
            ).pack(side="left", padx=1)

        # Angle Button (opens Numpad)
        self.angle_btn = tk.Button(
            self.body,
            text="0.00° ✎",
            bg="#0f172a",
            fg="#ffffff",
            font=("Consolas", 11, "bold"),
            relief="solid",
            bd=1,
            highlightbackground="#38bdf8",
            padx=12,
            pady=2,
            command=self.toggle_numpad,
        )
        self.angle_btn.pack(pady=(2, 2))

        # Numpad Panel (hidden by default)
        self.numpad_frame = tk.Frame(self.body, bg="#0f172a", padx=6, pady=6)
        self.numpad_display = tk.Label(
            self.numpad_frame,
            text="",
            bg="#1e293b",
            fg="#facc15",
            font=("Consolas", 12, "bold"),
            anchor="e",
            padx=6,
            pady=3,
            width=12,
        )
        self.numpad_display.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 4))

        keys = [
            ("7", 1, 0), ("8", 1, 1), ("9", 1, 2),
            ("4", 2, 0), ("5", 2, 1), ("6", 2, 2),
            ("1", 3, 0), ("2", 3, 1), ("3", 3, 2),
            (".", 4, 0), ("0", 4, 1), ("⌫", 4, 2),
            ("ล้าง", 5, 0), ("ยกเลิก", 5, 1), ("ตกลง", 5, 2),
        ]
        for k, r, c in keys:
            bg_col = "#1e293b"
            if k == "ตกลง":
                bg_col = "#16a34a"
            elif k == "ยกเลิก":
                bg_col = "#b91c1c"
            elif k in ("ล้าง", "⌫"):
                bg_col = "#475569"
            tk.Button(
                self.numpad_frame,
                text=k,
                bg=bg_col,
                fg="#ffffff",
                font=("Segoe UI", 9, "bold"),
                relief="flat",
                width=5,
                command=lambda val=k: self.handle_numpad(val),
            ).grid(row=r, column=c, padx=1, pady=1, sticky="ew")

        # Flip 180 Button
        tk.Button(
            self.body,
            text="⇄ 180°",
            bg="#1e293b",
            fg="#facc15",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            width=10,
            command=lambda: self.set_angle(self.angle_deg + 180.0),
        ).pack(pady=(2, 2))

        # Fine-step buttons
        step_row = tk.Frame(self.body, bg=self.transparent_color)
        step_row.pack(pady=(1, 0))
        for step in (-1.0, -0.5, -0.1, 0.1, 0.5, 1.0):
            lbl = f"+{step}°" if step > 0 else f"{step}°"
            tk.Button(
                step_row,
                text=lbl,
                bg="#1e293b",
                fg="#ffffff",
                font=("Segoe UI", 8),
                relief="flat",
                command=lambda s=step: self.set_angle(self.angle_deg + s),
                padx=4,
                pady=1,
            ).pack(side="left", padx=1)

        # Keyboard bindings
        self.root.bind("<Return>", self._on_enter_key)
        self.root.bind("<Escape>", lambda e: self.close_numpad())

        self.draw_compass()

    def _start_drag(self, event: tk.Event) -> None:
        if self.is_locked:
            return
        self._drag_start_x = event.x_root
        self._drag_start_y = event.y_root
        self._win_start_x = self.root.winfo_x()
        self._win_start_y = self.root.winfo_y()

    def _do_drag(self, event: tk.Event) -> None:
        if self.is_locked:
            return
        dx = event.x_root - self._drag_start_x
        dy = event.y_root - self._drag_start_y
        self.root.geometry(f"+{self._win_start_x + dx}+{self._win_start_y + dy}")

    def toggle_lock(self) -> None:
        self.is_locked = not self.is_locked
        if self.is_locked:
            self.lock_btn.config(text="🔓 ปลด", bg="#ca8a04", fg="#0f172a")
            self.drag_lbl.config(text=" 📌 ล็อก ", fg="#facc15", cursor="arrow")
        else:
            self.lock_btn.config(text="🔒 ล็อก", bg="#475569", fg="#ffffff")
            self.drag_lbl.config(text=" ⠿ ลาก ", fg="#ffffff", cursor="fleur")

    def toggle_collapse(self) -> None:
        self.is_collapsed = not self.is_collapsed
        if self.is_collapsed:
            self.body.pack_forget()
            self.collapse_btn.config(text="ขยาย")
        else:
            self.body.pack()
            self.collapse_btn.config(text="ย่อ")

    def resize_compass(self, delta: int) -> None:
        self.compass_size = max(180, min(720, self.compass_size + delta))
        self.canvas.config(width=self.compass_size, height=self.compass_size)
        self.draw_compass()

    def nudge_center(self, ox: float, oy: float) -> None:
        self.center_offset_x += ox
        self.center_offset_y += oy
        self.draw_compass()

    def _geometry(self):
        w = float(self.compass_size)
        h = float(self.compass_size)
        cx = (w / 2.0) + self.center_offset_x
        cy = (h / 2.0) + self.center_offset_y
        r = max(20.0, min(cx, cy, w - cx, h - cy) - 6.0)
        return cx, cy, r

    def draw_compass(self) -> None:
        self.canvas.delete("all")
        cx, cy, r = self._geometry()

        # Red crosshair
        self.canvas.create_line(cx - r, cy, cx + r, cy, fill="#ef4444", width=1.5)
        self.canvas.create_line(cx, cy - r, cx, cy + r, fill="#ef4444", width=1.5)

        # Center dot indicator
        self.canvas.create_oval(
            cx - 3, cy - 3, cx + 3, cy + 3, fill="#ffffff", outline="#ef4444", width=1.5
        )

        # 0.5px yellow wind-angle needle
        rad = math.radians(self.angle_deg - 90.0)
        end_x = cx + math.cos(rad) * r
        end_y = cy + math.sin(rad) * r
        self.canvas.create_line(cx, cy, end_x, end_y, fill="#facc15", width=0.5)

    def _on_canvas_pointer(self, event: tk.Event) -> None:
        cx, cy, _ = self._geometry()
        dx = event.x - cx
        dy = event.y - cy
        if abs(dx) < 1e-4 and abs(dy) < 1e-4:
            return
        deg = math.degrees(math.atan2(dy, dx)) + 90.0
        self.set_angle(deg)

    def set_angle(self, raw_deg: float) -> None:
        self.angle_deg = raw_deg % 360.0
        self.angle_btn.config(text=f"{self.angle_deg:.2f}° ✎")
        self.draw_compass()

    def toggle_numpad(self) -> None:
        if self.numpad_open:
            self.close_numpad()
        else:
            self.numpad_open = True
            self.numpad_buffer = ""
            self.fresh_input = True
            self.numpad_display.config(text="")
            self.numpad_frame.pack(after=self.angle_btn, pady=(2, 2))

    def close_numpad(self) -> None:
        self.numpad_open = False
        self.numpad_buffer = ""
        self.fresh_input = True
        self.numpad_frame.pack_forget()

    def _on_enter_key(self, event: tk.Event) -> None:
        if self.numpad_open:
            self.handle_numpad("ตกลง")

    def handle_numpad(self, key: str) -> None:
        if key == "ยกเลิก":
            self.close_numpad()
        elif key == "ตกลง":
            if self.numpad_buffer and self.numpad_buffer != ".":
                try:
                    self.set_angle(float(self.numpad_buffer))
                except ValueError:
                    pass
            self.close_numpad()
        elif key == "ล้าง":
            self.numpad_buffer = ""
            self.fresh_input = True
            self.numpad_display.config(text="")
        elif key == "⌫":
            self.numpad_buffer = self.numpad_buffer[:-1]
            self.numpad_display.config(text=self.numpad_buffer)
        elif key == ".":
            if self.fresh_input or not self.numpad_buffer:
                self.numpad_buffer = "0."
                self.fresh_input = False
            elif "." not in self.numpad_buffer:
                self.numpad_buffer += "."
            self.numpad_display.config(text=self.numpad_buffer)
        else:
            if self.fresh_input:
                self.numpad_buffer = key
                self.fresh_input = False
            elif len(self.numpad_buffer) < 7:
                self.numpad_buffer += key
            self.numpad_display.config(text=self.numpad_buffer)


if __name__ == "__main__":
    root = tk.Tk()
    app = PangYaPCCompass(root)
    root.mainloop()
