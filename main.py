import customtkinter as ctk
import tkinter as tk
import threading
from speedtest_backend import SpeedTestBackend

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BG_DARK = "#1a1a2e"
BG_CARD = "#16213e"
GAUGE_BG = "#0f3460"
GAUGE_TRACK = "#2a2a4a"
ACCENT_CYAN = "#00d4ff"
ACCENT_GREEN = "#00e676"
ACCENT_PURPLE = "#7c4dff"
ACCENT_ORANGE = "#ff9100"
TEXT_PRIMARY = "#ffffff"
TEXT_SECONDARY = "#8892b0"
TEXT_DIM = "#5a6580"


class CircularGauge(tk.Canvas):
    """Simple arc gauge for showing live speed results."""

    ARC_SWEEP = 270
    ARC_START = 225

    def __init__(self, parent, size=320, **kwargs):
        super().__init__(
            parent,
            width=size,
            height=size,
            bg=BG_DARK,
            highlightthickness=0,
            **kwargs,
        )
        self.size = size
        self.center = size / 2
        self.value = 0.0
        self.max_value = 1.0
        self.unit_label = "MB/s"
        self.phase_label = ""
        self._draw()

    def _draw(self):
        self.delete("all")
        pad = 30
        x0, y0 = pad, pad
        x1, y1 = self.size - pad, self.size - pad

        self.create_arc(
            x0, y0, x1, y1,
            start=self.ARC_START,
            extent=-self.ARC_SWEEP,
            style=tk.ARC,
            outline=GAUGE_TRACK,
            width=14,
        )

        ratio = min(self.value / self.max_value, 1.0) if self.max_value > 0 else 0
        extent = -self.ARC_SWEEP * ratio
        if self.phase_label == "UPLOAD":
            color = ACCENT_GREEN
        elif self.phase_label == "PING":
            color = ACCENT_ORANGE
        else:
            color = ACCENT_CYAN
        if ratio > 0:
            self.create_arc(
                x0, y0, x1, y1,
                start=self.ARC_START,
                extent=extent,
                style=tk.ARC,
                outline=color,
                width=14,
            )

        self.create_text(
            self.center, self.center - 12,
            text=f"{self.value:.2f}",
            fill=TEXT_PRIMARY,
            font=("Segoe UI", 38, "bold"),
        )

        self.create_text(
            self.center, self.center + 28,
            text=self.unit_label,
            fill=TEXT_SECONDARY,
            font=("Segoe UI", 14),
        )

        if self.phase_label:
            self.create_text(
                self.center, self.size - 12,
                text=self.phase_label,
                fill=TEXT_DIM,
                font=("Segoe UI", 11, "bold"),
            )

    def set_value(self, val):
        self.value = val
        if self.value > self.max_value:
            self.max_value = self.value * 1.5
        self._draw()

    def reset(self, max_value=1.0, phase=""):
        self.value = 0.0
        self.max_value = max_value
        self.phase_label = phase
        self._draw()


class SpeedTestApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Speed Test")
        self.geometry("520x820")
        self.resizable(False, False)
        self.configure(fg_color=BG_DARK)

        self.backend = SpeedTestBackend()
        self.unit_multiplier = 1_000_000
        self.unit_name = "MB/s"
        self._testing = False

        self._build_ui()
        threading.Thread(target=self._init_backend, daemon=True).start()

    def _build_ui(self):
        ctk.CTkLabel(
            self, text="SPEED TEST",
            font=("Segoe UI", 26, "bold"),
            text_color=TEXT_PRIMARY,
        ).pack(pady=(28, 4))

        self.server_label = ctk.CTkLabel(
            self, text="Connecting to server…",
            font=("Segoe UI", 13),
            text_color=TEXT_SECONDARY,
        )
        self.server_label.pack(pady=(0, 16))

        self.gauge = CircularGauge(self, size=320)
        self.gauge.pack(pady=(0, 16))

        results = ctk.CTkFrame(self, fg_color="transparent")
        results.pack(pady=4, fill="x", padx=50)
        results.columnconfigure((0, 1, 2), weight=1)

        self.ping_label = self._stat_label(results, "PING", "—", "ms", 0)
        self.dl_label = self._stat_label(results, "DOWNLOAD", "—", "", 1)
        self.ul_label = self._stat_label(results, "UPLOAD", "—", "", 2)

        self.ping_stats_frame = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=10)
        self.ping_stats_frame.pack(pady=(8, 0), fill="x", padx=50)
        self.ping_stats_frame.columnconfigure((0, 1, 2, 3), weight=1)

        ctk.CTkLabel(
            self.ping_stats_frame, text="PING DETAILS",
            font=("Segoe UI", 11, "bold"), text_color=TEXT_DIM,
        ).grid(row=0, column=0, columnspan=4, pady=(6, 2))

        self.ping_min_label = self._stat_label(self.ping_stats_frame, "MIN", "—", "ms", 0, row=1)
        self.ping_avg_label = self._stat_label(self.ping_stats_frame, "AVG", "—", "ms", 1, row=1)
        self.ping_max_label = self._stat_label(self.ping_stats_frame, "MAX", "—", "ms", 2, row=1)
        self.ping_jit_label = self._stat_label(self.ping_stats_frame, "JITTER", "—", "ms", 3, row=1)

        unit_frame = ctk.CTkFrame(self, fg_color="transparent")
        unit_frame.pack(pady=10)
        ctk.CTkLabel(
            unit_frame, text="Unit:",
            font=("Segoe UI", 13),
            text_color=TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 8))

        self.unit_var = ctk.StringVar(value="MB/s")
        self.unit_dropdown = ctk.CTkOptionMenu(
            unit_frame,
            values=["KB/s", "MB/s", "GB/s"],
            variable=self.unit_var,
            command=self._change_unit,
            width=100,
            fg_color=BG_CARD,
            button_color=GAUGE_BG,
            button_hover_color=ACCENT_PURPLE,
        )
        self.unit_dropdown.pack(side="left")

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=(16, 24))

        self.go_button = ctk.CTkButton(
            btn_frame, text="RUN TEST", width=150, height=52,
            font=("Segoe UI", 22, "bold"),
            corner_radius=26,
            fg_color=ACCENT_CYAN,
            hover_color=ACCENT_PURPLE,
            text_color="#000000",
            command=self._start_test,
        )
        self.go_button.pack(side="left", padx=8)

        self.ping_button = ctk.CTkButton(
            btn_frame, text="PING ONLY", width=120, height=52,
            font=("Segoe UI", 18, "bold"),
            corner_radius=26,
            fg_color=ACCENT_ORANGE,
            hover_color=ACCENT_PURPLE,
            text_color="#000000",
            command=self._start_ping_test,
        )
        self.ping_button.pack(side="left", padx=8)

    def _stat_label(self, parent, title, value, suffix, col, row=0):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=row, column=col, padx=6, pady=2)

        ctk.CTkLabel(
            frame, text=title,
            font=("Segoe UI", 11, "bold"),
            text_color=TEXT_DIM,
        ).pack()

        val_label = ctk.CTkLabel(
            frame, text=f"{value} {suffix}".strip(),
            font=("Segoe UI", 18, "bold"),
            text_color=TEXT_PRIMARY,
        )
        val_label.pack()
        return val_label

    def _change_unit(self, choice):
        self.unit_name = choice
        if choice == "KB/s":
            self.unit_multiplier = 1_000
        elif choice == "MB/s":
            self.unit_multiplier = 1_000_000
        elif choice == "GB/s":
            self.unit_multiplier = 1_000_000_000

        self.gauge.unit_label = choice
        self.gauge._draw()

        dl = self.backend.download_speed
        ul = self.backend.upload_speed
        if dl > 0:
            self.dl_label.configure(text=f"{dl / self.unit_multiplier:.2f} {self.unit_name}")
        if ul > 0:
            self.ul_label.configure(text=f"{ul / self.unit_multiplier:.2f} {self.unit_name}")

    def _init_backend(self):
        self.after(0, lambda: self.go_button.configure(state="disabled"))

        ok = self.backend.get_config() and self.backend.get_servers() and self.backend.test_latency()

        if ok:
            srv = self.backend.best_server
            ping_ms = self.backend.ping
            self.after(0, lambda: self.server_label.configure(
                text=f"{srv['sponsor']} ({srv['name']}) — {ping_ms:.0f} ms"
            ))
            self.after(0, lambda: self.ping_label.configure(text=f"{ping_ms:.0f} ms"))
        else:
            self.after(0, lambda: self.server_label.configure(
                text="Could not reach the test server"
            ))

        self.after(0, lambda: self.go_button.configure(state="normal"))
        self.after(0, lambda: self.ping_button.configure(state="normal"))

    def _update_gauge_from_thread(self, speed_bytes):
        val = speed_bytes / self.unit_multiplier
        self.after(0, lambda v=val: self.gauge.set_value(v))

    def _run_test(self):
        self.after(0, lambda: self.go_button.configure(state="disabled"))
        self.after(0, lambda: self.ping_button.configure(state="disabled"))
        self.after(0, lambda: self.unit_dropdown.configure(state="disabled"))

        self.backend.test_latency()
        ping_ms = self.backend.ping
        self.after(0, lambda: self.ping_label.configure(text=f"{ping_ms:.0f} ms"))

        self.after(0, lambda: self.dl_label.configure(text="testing…"))
        self.after(0, lambda: self.ul_label.configure(text="—"))
        self.after(0, lambda: self.gauge.reset(max_value=1.0, phase="DOWNLOAD"))

        self.backend.test_download(progress_callback=self._update_gauge_from_thread)

        final_dl = self.backend.download_speed / self.unit_multiplier
        self.after(0, lambda: self.dl_label.configure(
            text=f"{final_dl:.2f} {self.unit_name}"
        ))

        self.after(0, lambda: self.ul_label.configure(text="testing…"))
        self.after(0, lambda: self.gauge.reset(max_value=1.0, phase="UPLOAD"))

        self.backend.test_upload(progress_callback=self._update_gauge_from_thread)

        final_ul = self.backend.upload_speed / self.unit_multiplier
        self.after(0, lambda: self.ul_label.configure(
            text=f"{final_ul:.2f} {self.unit_name}"
        ))

        self.after(0, lambda: self.gauge.reset(phase=""))
        self.after(0, lambda: self.go_button.configure(state="normal", text="RUN AGAIN"))
        self.after(0, lambda: self.ping_button.configure(state="normal"))
        self.after(0, lambda: self.unit_dropdown.configure(state="normal"))
        self._testing = False

    def _start_test(self):
        if self._testing:
            return
        self._testing = True
        threading.Thread(target=self._run_test, daemon=True).start()

    def _update_ping_progress(self, stats):
        def _update():
            self.ping_label.configure(text=f"{stats['avg']:.0f} ms")
            self.ping_min_label.configure(text=f"{stats['min']:.1f} ms")
            self.ping_avg_label.configure(text=f"{stats['avg']:.1f} ms")
            self.ping_max_label.configure(text=f"{stats['max']:.1f} ms")
            self.ping_jit_label.configure(text=f"{stats['jitter']:.1f} ms")
            progress = stats['samples'] / stats['total']
            self.gauge.set_value(progress * 100)
            self.gauge.max_value = 100
        self.after(0, _update)

    def _run_ping_test(self):
        self.after(0, lambda: self.go_button.configure(state="disabled"))
        self.after(0, lambda: self.ping_button.configure(state="disabled"))
        self.after(0, lambda: self.gauge.reset(max_value=100, phase="PING"))

        self.after(0, lambda: self.ping_min_label.configure(text="… ms"))
        self.after(0, lambda: self.ping_avg_label.configure(text="… ms"))
        self.after(0, lambda: self.ping_max_label.configure(text="… ms"))
        self.after(0, lambda: self.ping_jit_label.configure(text="… ms"))

        self.backend.cancel_test = False
        self.backend.test_ping(count=20, progress_callback=self._update_ping_progress)

        if self.backend.ping_stats:
            s = self.backend.ping_stats
            self.after(0, lambda: self.ping_label.configure(text=f"{s['avg']:.0f} ms"))
            self.after(0, lambda: self.ping_min_label.configure(text=f"{s['min']:.1f} ms"))
            self.after(0, lambda: self.ping_avg_label.configure(text=f"{s['avg']:.1f} ms"))
            self.after(0, lambda: self.ping_max_label.configure(text=f"{s['max']:.1f} ms"))
            self.after(0, lambda: self.ping_jit_label.configure(text=f"{s['jitter']:.1f} ms"))

        self.after(0, lambda: self.gauge.reset(phase=""))
        self.after(0, lambda: self.go_button.configure(state="normal"))
        self.after(0, lambda: self.ping_button.configure(state="normal"))
        self._testing = False

    def _start_ping_test(self):
        if self._testing:
            return
        self._testing = True
        threading.Thread(target=self._run_ping_test, daemon=True).start()


if __name__ == "__main__":
    app = SpeedTestApp()
    app.mainloop()
