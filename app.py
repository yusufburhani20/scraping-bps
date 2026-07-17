"""
app.py — FASIH BPS Scraper Desktop App
GUI menggunakan CustomTkinter dengan tampilan modern.

Cara pakai:
  python app.py

Cara mendapatkan Cookie/token baru:
  1. Login ke https://fasih-sm.bps.go.id
  2. Buka DevTools (F12) → tab Network
  3. Lakukan request di dashboard (filter data, dsb)
  4. Klik request ke endpoint "datatable-all-user-survey-periode"
  5. Buka tab "Headers" → scroll ke "Request Headers"
  6. Copy nilai: Cookie, Authorization, X-XSRF-TOKEN
  7. Paste ke form di app ini
"""

import os
import sys
import json
import threading
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox
from datetime import datetime
from pathlib import Path

import customtkinter as ctk

# Tambahkan direktori ini ke path agar bisa import scraper.py
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scraper import FasihScraper

# ─── Tema & Warna ──────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

COLORS = {
    "bg_dark": "#0F0F1A",
    "bg_card": "#1A1A2E",
    "bg_input": "#16213E",
    "accent": "#4F8EF7",
    "accent_dark": "#3A6FD8",
    "success": "#2ECC71",
    "warning": "#F39C12",
    "error": "#E74C3C",
    "text_main": "#E8EAF6",
    "text_dim": "#9FA8DA",
    "border": "#2D2D4E",
}

LOG_COLORS = {
    "INFO":    "#E8EAF6",
    "SUCCESS": "#2ECC71",
    "WARNING": "#F39C12",
    "ERROR":   "#E74C3C",
}


# ─── App Utama ────────────────────────────────────────────────────────────────
class FasihApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("FASIH BPS Scraper")
        self.geometry("1180x780")
        self.minsize(1000, 680)
        self.configure(fg_color=COLORS["bg_dark"])

        self._scraper: FasihScraper | None = None
        self._scraper_thread: threading.Thread | None = None
        self._is_running = False
        self._is_paused = False

        self._build_ui()
        self._load_config()

    # ─── UI Builder ───────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Top bar ──
        top_bar = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], corner_radius=0, height=56)
        top_bar.pack(fill="x", side="top")
        top_bar.pack_propagate(False)

        ctk.CTkLabel(
            top_bar,
            text="  ⚡ FASIH BPS Scraper",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color=COLORS["text_main"],
        ).pack(side="left", padx=20, pady=10)

        self._status_badge = ctk.CTkLabel(
            top_bar,
            text="● IDLE",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#888",
            fg_color=COLORS["bg_input"],
            corner_radius=8,
            padx=12, pady=4,
        )
        self._status_badge.pack(side="right", padx=20, pady=12)

        # ── Main body ──
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=(12, 0))

        # Left panel (config)
        left = ctk.CTkScrollableFrame(
            body,
            fg_color=COLORS["bg_card"],
            corner_radius=12,
            width=380,
            label_text="⚙ Konfigurasi",
            label_font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            label_fg_color=COLORS["bg_card"],
            label_text_color=COLORS["accent"],
        )
        left.pack(side="left", fill="y", padx=(0, 10))

        # Right panel (control + log)
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.pack(side="left", fill="both", expand=True)

        self._build_config_panel(left)
        self._build_control_panel(right)
        self._build_log_panel(right)

    def _section_label(self, parent, text):
        ctk.CTkLabel(
            parent,
            text=text,
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            text_color=COLORS["text_dim"],
        ).pack(anchor="w", padx=4, pady=(14, 2))

    def _field(self, parent, label, var, placeholder="", show=None, height=36):
        """Buat label + entry, return entry widget."""
        ctk.CTkLabel(
            parent,
            text=label,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_dim"],
        ).pack(anchor="w", padx=4, pady=(6, 0))
        entry = ctk.CTkEntry(
            parent,
            textvariable=var,
            placeholder_text=placeholder,
            fg_color=COLORS["bg_input"],
            border_color=COLORS["border"],
            text_color=COLORS["text_main"],
            height=height,
            show=show,
        )
        entry.pack(fill="x", padx=4, pady=(2, 0))
        return entry

    def _build_config_panel(self, parent):
        # ── Auth ──
        self._section_label(parent, "🔐 AUTENTIKASI")

        self._var_cookie = ctk.StringVar()
        self._field(parent, "Cookie", self._var_cookie, "Paste dari DevTools → Request Headers")

        self._var_auth = ctk.StringVar()
        self._field(parent, "Authorization", self._var_auth, "Bearer eyJ...")

        self._var_xsrf = ctk.StringVar()
        self._field(parent, "X-XSRF-TOKEN", self._var_xsrf, "Token XSRF dari cookie")

        # ── Endpoint ──
        self._section_label(parent, "🌐 ENDPOINT")

        self._var_endpoint = ctk.StringVar(value="https://fasih-sm.bps.go.id/api/analytic/api/v2/assignment/datatable-all-user-survey-periode")
        self._field(parent, "URL Endpoint", self._var_endpoint)

        # ── Paging ──
        self._section_label(parent, "📄 PAGING")

        row_paging = ctk.CTkFrame(parent, fg_color="transparent")
        row_paging.pack(fill="x", pady=(2, 0))

        frame_pf = ctk.CTkFrame(row_paging, fg_color="transparent")
        frame_pf.pack(side="left", expand=True, fill="x", padx=(0, 4))
        ctk.CTkLabel(frame_pf, text="Field Halaman", font=ctk.CTkFont(size=12), text_color=COLORS["text_dim"]).pack(anchor="w", padx=4)
        self._var_page_field = ctk.StringVar(value="page")
        ctk.CTkEntry(frame_pf, textvariable=self._var_page_field, fg_color=COLORS["bg_input"],
                     border_color=COLORS["border"], text_color=COLORS["text_main"], height=34
                     ).pack(fill="x", padx=4)

        frame_sf = ctk.CTkFrame(row_paging, fg_color="transparent")
        frame_sf.pack(side="left", expand=True, fill="x", padx=(4, 0))
        ctk.CTkLabel(frame_sf, text="Field Size", font=ctk.CTkFont(size=12), text_color=COLORS["text_dim"]).pack(anchor="w", padx=4)
        self._var_size_field = ctk.StringVar(value="size")
        ctk.CTkEntry(frame_sf, textvariable=self._var_size_field, fg_color=COLORS["bg_input"],
                     border_color=COLORS["border"], text_color=COLORS["text_main"], height=34
                     ).pack(fill="x", padx=4)

        ctk.CTkLabel(parent, text="Ukuran Per Halaman", font=ctk.CTkFont(size=12), text_color=COLORS["text_dim"]).pack(anchor="w", padx=8, pady=(8, 0))
        self._var_page_size = ctk.IntVar(value=200)
        ctk.CTkEntry(parent, textvariable=self._var_page_size, fg_color=COLORS["bg_input"],
                     border_color=COLORS["border"], text_color=COLORS["text_main"], height=34
                     ).pack(fill="x", padx=8, pady=(2, 0))

        # ── Payload ──
        self._section_label(parent, "📦 PAYLOAD JSON (opsional)")
        ctk.CTkLabel(
            parent,
            text="Body POST tambahan (selain field paging). Format JSON.",
            font=ctk.CTkFont(size=11),
            text_color="#666",
            wraplength=340,
        ).pack(anchor="w", padx=8)
        self._txt_payload = ctk.CTkTextbox(
            parent,
            height=90,
            fg_color=COLORS["bg_input"],
            border_color=COLORS["border"],
            text_color=COLORS["text_main"],
            font=ctk.CTkFont(family="Consolas", size=11),
        )
        self._txt_payload.pack(fill="x", padx=4, pady=(4, 0))
        self._txt_payload.insert("0.0", "{}")

        # ── Delay & Retry ──
        self._section_label(parent, "⏱ DELAY & RETRY")

        row_delay = ctk.CTkFrame(parent, fg_color="transparent")
        row_delay.pack(fill="x", pady=(2, 0))

        for label, var_name, default in [("Min (detik)", "_var_delay_min", "0.3"), ("Max (detik)", "_var_delay_max", "0.7")]:
            fr = ctk.CTkFrame(row_delay, fg_color="transparent")
            fr.pack(side="left", expand=True, fill="x", padx=4)
            ctk.CTkLabel(fr, text=label, font=ctk.CTkFont(size=12), text_color=COLORS["text_dim"]).pack(anchor="w")
            setattr(self, var_name, ctk.StringVar(value=default))
            ctk.CTkEntry(fr, textvariable=getattr(self, var_name), fg_color=COLORS["bg_input"],
                         border_color=COLORS["border"], text_color=COLORS["text_main"], height=34).pack(fill="x")

        ctk.CTkLabel(parent, text="Maks Retry", font=ctk.CTkFont(size=12), text_color=COLORS["text_dim"]).pack(anchor="w", padx=8, pady=(8, 0))
        self._var_retry = ctk.IntVar(value=3)
        ctk.CTkEntry(parent, textvariable=self._var_retry, fg_color=COLORS["bg_input"],
                     border_color=COLORS["border"], text_color=COLORS["text_main"], height=34
                     ).pack(fill="x", padx=8, pady=(2, 0))

        # ── Output ──
        self._section_label(parent, "📁 OUTPUT")

        ctk.CTkLabel(parent, text="Path File Excel (.xlsx)", font=ctk.CTkFont(size=12), text_color=COLORS["text_dim"]).pack(anchor="w", padx=8, pady=(6, 0))
        row_out = ctk.CTkFrame(parent, fg_color="transparent")
        row_out.pack(fill="x", padx=8, pady=(2, 0))
        self._var_output = ctk.StringVar(value="output/fasih_data.xlsx")
        ctk.CTkEntry(row_out, textvariable=self._var_output, fg_color=COLORS["bg_input"],
                     border_color=COLORS["border"], text_color=COLORS["text_main"], height=34
                     ).pack(side="left", fill="x", expand=True, padx=(0, 4))
        ctk.CTkButton(row_out, text="📂", width=40, height=34,
                      fg_color=COLORS["bg_input"], hover_color=COLORS["accent_dark"],
                      command=self._browse_output).pack(side="left")

        ctk.CTkLabel(parent, text="Simpan ke Excel tiap N halaman", font=ctk.CTkFont(size=12), text_color=COLORS["text_dim"]).pack(anchor="w", padx=8, pady=(8, 0))
        self._var_save_every = ctk.IntVar(value=10)
        ctk.CTkEntry(parent, textvariable=self._var_save_every, fg_color=COLORS["bg_input"],
                     border_color=COLORS["border"], text_color=COLORS["text_main"], height=34
                     ).pack(fill="x", padx=8, pady=(2, 8))

        # ── Save Config Button ──
        ctk.CTkButton(
            parent,
            text="💾 Simpan Konfigurasi",
            height=36,
            fg_color=COLORS["bg_input"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_dim"],
            font=ctk.CTkFont(size=12),
            command=self._save_config,
        ).pack(fill="x", padx=4, pady=(4, 12))

    def _build_control_panel(self, parent):
        ctrl = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=12, height=140)
        ctrl.pack(fill="x", pady=(0, 10))
        ctrl.pack_propagate(False)

        # Progress bar row
        pb_frame = ctk.CTkFrame(ctrl, fg_color="transparent")
        pb_frame.pack(fill="x", padx=20, pady=(18, 4))

        ctk.CTkLabel(pb_frame, text="Progress:", font=ctk.CTkFont(size=12), text_color=COLORS["text_dim"]).pack(side="left")
        self._lbl_rows = ctk.CTkLabel(pb_frame, text="0 baris", font=ctk.CTkFont(size=12, weight="bold"), text_color=COLORS["accent"])
        self._lbl_rows.pack(side="right")

        self._progress_bar = ctk.CTkProgressBar(ctrl, mode="indeterminate", height=8, fg_color=COLORS["bg_input"], progress_color=COLORS["accent"])
        self._progress_bar.pack(fill="x", padx=20, pady=(0, 12))

        self._lbl_page = ctk.CTkLabel(ctrl, text="", font=ctk.CTkFont(size=11), text_color=COLORS["text_dim"])
        self._lbl_page.pack(anchor="w", padx=20)

        # Button row
        btn_frame = ctk.CTkFrame(ctrl, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=(8, 16))

        self._btn_start = ctk.CTkButton(
            btn_frame, text="▶  Mulai Scraping",
            height=44, font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=COLORS["accent"], hover_color=COLORS["accent_dark"],
            command=self._on_start,
        )
        self._btn_start.pack(side="left", expand=True, fill="x", padx=(0, 6))

        self._btn_pause = ctk.CTkButton(
            btn_frame, text="⏸  Pause",
            height=44, font=ctk.CTkFont(size=13),
            fg_color=COLORS["bg_input"], hover_color=COLORS["border"],
            text_color=COLORS["warning"],
            command=self._on_pause, state="disabled",
        )
        self._btn_pause.pack(side="left", expand=True, fill="x", padx=(0, 6))

        self._btn_stop = ctk.CTkButton(
            btn_frame, text="⏹  Stop",
            height=44, font=ctk.CTkFont(size=13),
            fg_color=COLORS["bg_input"], hover_color=COLORS["border"],
            text_color=COLORS["error"],
            command=self._on_stop, state="disabled",
        )
        self._btn_stop.pack(side="left", expand=True, fill="x", padx=(0, 6))

        self._btn_open = ctk.CTkButton(
            btn_frame, text="📊  Buka Excel",
            height=44, font=ctk.CTkFont(size=13),
            fg_color=COLORS["bg_input"], hover_color=COLORS["border"],
            text_color=COLORS["success"],
            command=self._on_open_excel,
        )
        self._btn_open.pack(side="left", expand=True, fill="x")

    def _build_log_panel(self, parent):
        log_frame = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=12)
        log_frame.pack(fill="both", expand=True)

        header = ctk.CTkFrame(log_frame, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(12, 0))

        ctk.CTkLabel(
            header, text="📋 Log",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=COLORS["accent"],
        ).pack(side="left")

        ctk.CTkButton(
            header, text="🗑 Bersihkan",
            width=90, height=26,
            font=ctk.CTkFont(size=11),
            fg_color=COLORS["bg_input"], hover_color=COLORS["border"],
            text_color=COLORS["text_dim"],
            command=self._clear_log,
        ).pack(side="right")

        self._log_box = ctk.CTkTextbox(
            log_frame,
            fg_color=COLORS["bg_input"],
            text_color=COLORS["text_main"],
            font=ctk.CTkFont(family="Consolas", size=12),
            corner_radius=8,
            wrap="word",
        )
        self._log_box.pack(fill="both", expand=True, padx=12, pady=(6, 12))
        self._log_box.configure(state="disabled")

        # Configure tags untuk warna (pakai tag_config via underlying Text widget)
        self._log_box._textbox.tag_config("INFO",    foreground=LOG_COLORS["INFO"])
        self._log_box._textbox.tag_config("SUCCESS", foreground=LOG_COLORS["SUCCESS"])
        self._log_box._textbox.tag_config("WARNING", foreground=LOG_COLORS["WARNING"])
        self._log_box._textbox.tag_config("ERROR",   foreground=LOG_COLORS["ERROR"])

    # ─── Config Persistence ───────────────────────────────────────────────────

    def _get_config_dict(self) -> dict:
        """Kumpulkan semua nilai dari form."""
        try:
            payload = json.loads(self._txt_payload.get("0.0", "end").strip() or "{}")
        except json.JSONDecodeError:
            payload = {}

        return {
            "endpoint": self._var_endpoint.get(),
            "cookie": self._var_cookie.get(),
            "authorization": self._var_auth.get(),
            "xsrf_token": self._var_xsrf.get(),
            "page_size": int(self._var_page_size.get()),
            "page_field": self._var_page_field.get(),
            "size_field": self._var_size_field.get(),
            "delay_min": float(self._var_delay_min.get()),
            "delay_max": float(self._var_delay_max.get()),
            "retry_max": int(self._var_retry.get()),
            "save_every": int(self._var_save_every.get()),
            "output_path": self._var_output.get(),
            "progress_path": "progress.json",
            "base_payload": payload,
        }

    def _save_config(self):
        try:
            with open(CONFIG_FILE, "w") as f:
                json.dump(self._get_config_dict(), f, indent=2)
            self._append_log("SUCCESS", "✔ Konfigurasi disimpan.")
        except Exception as e:
            self._append_log("ERROR", f"Gagal simpan config: {e}")

    def _load_config(self):
        if not os.path.exists(CONFIG_FILE):
            return
        try:
            with open(CONFIG_FILE, "r") as f:
                cfg = json.load(f)
            self._var_endpoint.set(cfg.get("endpoint", self._var_endpoint.get()))
            self._var_cookie.set(cfg.get("cookie", ""))
            self._var_auth.set(cfg.get("authorization", ""))
            self._var_xsrf.set(cfg.get("xsrf_token", ""))
            self._var_page_size.set(cfg.get("page_size", 200))
            self._var_page_field.set(cfg.get("page_field", "page"))
            self._var_size_field.set(cfg.get("size_field", "size"))
            self._var_delay_min.set(str(cfg.get("delay_min", "0.3")))
            self._var_delay_max.set(str(cfg.get("delay_max", "0.7")))
            self._var_retry.set(cfg.get("retry_max", 3))
            self._var_save_every.set(cfg.get("save_every", 10))
            self._var_output.set(cfg.get("output_path", "output/fasih_data.xlsx"))
            payload = cfg.get("base_payload", {})
            self._txt_payload.delete("0.0", "end")
            self._txt_payload.insert("0.0", json.dumps(payload, indent=2))
            self._append_log("INFO", "✔ Konfigurasi sebelumnya dimuat.")
        except Exception as e:
            self._append_log("WARNING", f"Gagal load config: {e}")

    # ─── Controls ─────────────────────────────────────────────────────────────

    def _on_start(self):
        if self._is_running:
            return

        cfg = self._get_config_dict()

        if not cfg["cookie"] and not cfg["authorization"]:
            messagebox.showwarning(
                "Konfigurasi Kurang",
                "Harap isi minimal Cookie atau Authorization sebelum memulai scraping."
            )
            return

        self._is_running = True
        self._is_paused = False
        self._set_status("RUNNING", COLORS["success"])
        self._btn_start.configure(state="disabled")
        self._btn_pause.configure(state="normal")
        self._btn_stop.configure(state="normal")
        self._progress_bar.start()

        self._scraper = FasihScraper(
            config=cfg,
            log_callback=self._thread_safe_log,
            progress_callback=self._thread_safe_progress,
        )
        self._scraper_thread = threading.Thread(target=self._run_scraper, daemon=True)
        self._scraper_thread.start()

    def _run_scraper(self):
        try:
            self._scraper.run()
        except Exception as e:
            self._thread_safe_log("ERROR", f"Error tidak terduga: {e}")
        finally:
            self.after(0, self._on_scraper_done)

    def _on_scraper_done(self):
        self._is_running = False
        self._is_paused = False
        self._progress_bar.stop()
        self._progress_bar.set(1.0)
        self._btn_start.configure(state="normal")
        self._btn_pause.configure(state="disabled", text="⏸  Pause")
        self._btn_stop.configure(state="disabled")
        if self._scraper and self._scraper.is_stopped():
            self._set_status("STOPPED", COLORS["warning"])
        else:
            self._set_status("SELESAI ✓", COLORS["success"])

    def _on_pause(self):
        if not self._scraper:
            return
        if not self._is_paused:
            self._scraper.pause()
            self._is_paused = True
            self._btn_pause.configure(text="▶  Lanjutkan")
            self._set_status("PAUSED", COLORS["warning"])
            self._append_log("WARNING", "⏸ Scraping dijeda. Klik 'Lanjutkan' untuk melanjutkan.")
        else:
            self._scraper.resume()
            self._is_paused = False
            self._btn_pause.configure(text="⏸  Pause")
            self._set_status("RUNNING", COLORS["success"])
            self._append_log("INFO", "▶ Scraping dilanjutkan.")

    def _on_stop(self):
        if self._scraper:
            self._scraper.stop()
            if self._is_paused:
                self._scraper.resume()  # Resume dulu agar thread bisa berhenti
            self._append_log("WARNING", "⏹ Permintaan stop dikirim — menunggu halaman selesai...")

    def _on_open_excel(self):
        path = self._var_output.get()
        if os.path.exists(path):
            os.startfile(os.path.abspath(path))
        else:
            messagebox.showinfo("File Tidak Ditemukan", f"File belum ada:\n{os.path.abspath(path)}")

    def _browse_output(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel Files", "*.xlsx")],
            initialfile="fasih_data.xlsx",
        )
        if path:
            self._var_output.set(path)

    # ─── Log ──────────────────────────────────────────────────────────────────

    def _append_log(self, level: str, msg: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] {msg}\n"
        self._log_box.configure(state="normal")
        self._log_box._textbox.insert("end", line, level)
        self._log_box._textbox.see("end")
        self._log_box.configure(state="disabled")

    def _clear_log(self):
        self._log_box.configure(state="normal")
        self._log_box.delete("0.0", "end")
        self._log_box.configure(state="disabled")

    def _thread_safe_log(self, level: str, msg: str):
        """Dipanggil dari scraper thread — schedule ke GUI thread."""
        self.after(0, lambda: self._append_log(level, msg))

    # ─── Progress ─────────────────────────────────────────────────────────────

    def _thread_safe_progress(self, current: int, total: int, page: int):
        self.after(0, lambda: self._update_progress(current, total, page))

    def _update_progress(self, current: int, total: int, page: int):
        self._lbl_rows.configure(text=f"{current:,} baris")
        self._lbl_page.configure(text=f"Halaman ke-{page}")
        if total > 0:
            self._progress_bar.stop()
            self._progress_bar.set(min(current / total, 1.0))

    # ─── Status Badge ─────────────────────────────────────────────────────────

    def _set_status(self, text: str, color: str):
        self._status_badge.configure(text=f"● {text}", text_color=color)


# ─── Entry Point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = FasihApp()
    app.mainloop()
