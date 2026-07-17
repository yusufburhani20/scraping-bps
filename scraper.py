"""
scraper.py — FASIH BPS Scraping Engine
Handles pagination, retry, resume, incremental Excel save, dan logging callback ke GUI.
"""

import json
import os
import time
import random
import logging
import threading
from datetime import datetime
from pathlib import Path

from curl_cffi import requests as requests
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

# ─── Default Config (di-override dari GUI) ────────────────────────────────────
DEFAULT_CONFIG = {
    "endpoint": "https://fasih-sm.bps.go.id/api/analytic/api/v2/assignment/datatable-all-user-survey-periode",
    "cookie": "",
    "authorization": "",
    "xsrf_token": "",
    "page_size": 200,
    "page_field": "page",          # nama field paging di payload (page / pageNumber / from / offset)
    "size_field": "size",          # nama field ukuran per halaman di payload
    "delay_min": 0.3,
    "delay_max": 0.7,
    "retry_max": 3,
    "save_every": 10,              # simpan ke Excel tiap N halaman
    "output_path": "output/fasih_data.xlsx",
    "progress_path": "progress.json",
    # Kolom yang ingin diambil: {nama_kolom_excel: nama_field_json}
    "columns": {
        "No": "__nomor__",
        "Kode Identitas": "identityCode",
        "ID Pelanggan": "customerId",
        "No. Meter": "meterNumber",
        "Kddk": "kddk",
        "Hasil Pendataan": "dataCollectionResult",
        "Status": "status",
    },
    # Payload dasar — field paging akan ditambahkan/diganti otomatis saat looping
    "base_payload": {},
}


class FasihScraper:
    """
    Engine scraping FASIH BPS.
    Gunakan start() / stop() dari thread luar (misal GUI thread).
    """

    def __init__(self, config: dict, log_callback=None, progress_callback=None):
        """
        :param config: dict konfigurasi (lihat DEFAULT_CONFIG)
        :param log_callback: fn(level: str, msg: str) → dipanggil tiap ada log
        :param progress_callback: fn(current: int, total: int, page: int) → update progress bar
        """
        self.config = {**DEFAULT_CONFIG, **config}
        self.log_callback = log_callback or (lambda lvl, msg: print(f"[{lvl}] {msg}"))
        self.progress_callback = progress_callback or (lambda cur, tot, pg: None)

        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()  # set = not paused

        self.total_rows = 0
        self.total_errors = 0
        self.start_time = None

    # ─── Public Controls ──────────────────────────────────────────────────────

    def stop(self):
        self._stop_event.set()

    def pause(self):
        self._pause_event.clear()

    def resume(self):
        self._pause_event.set()

    def is_stopped(self):
        return self._stop_event.is_set()

    # ─── Logging Helper ───────────────────────────────────────────────────────

    def _log(self, level: str, msg: str):
        self.log_callback(level, msg)

    # ─── Session & Headers ────────────────────────────────────────────────────

    def _build_session(self):
        """Buat session curl_cffi dengan impersonasi Chrome agar lolos WAF F5."""
        s = requests.Session(impersonate="chrome136")
        headers = {
            "Accept": "application/json, text/plain, */*",
            "Accept-Encoding": "gzip, deflate, br",
            "Accept-Language": "en-US,en;q=0.9,id;q=0.8",
            "Content-Type": "application/json",
            "Origin": "https://fasih-sm.bps.go.id",
            "Referer": "https://fasih-sm.bps.go.id/",
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
        }
        if self.config.get("cookie"):
            headers["Cookie"] = self.config["cookie"]
        if self.config.get("authorization"):
            headers["Authorization"] = self.config["authorization"]
        if self.config.get("xsrf_token"):
            headers["X-XSRF-TOKEN"] = self.config["xsrf_token"]
        s.headers.update(headers)
        return s

    # ─── Progress (Resume) ────────────────────────────────────────────────────

    def _load_progress(self) -> dict:
        path = self.config["progress_path"]
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    data = json.load(f)
                self._log("INFO", f"Resume dari halaman {data.get('next_page', 0)}, total baris sebelumnya: {data.get('total_rows', 0)}")
                return data
            except Exception:
                pass
        return {"next_page": 0, "total_rows": 0, "nomor_urut": 0}

    def _save_progress(self, next_page: int, total_rows: int, nomor_urut: int):
        path = self.config["progress_path"]
        os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)
        with open(path, "w") as f:
            json.dump({
                "next_page": next_page,
                "total_rows": total_rows,
                "nomor_urut": nomor_urut,
                "last_update": datetime.now().isoformat(),
            }, f, indent=2)

    def _clear_progress(self):
        path = self.config["progress_path"]
        if os.path.exists(path):
            os.remove(path)

    # ─── Excel ────────────────────────────────────────────────────────────────

    def _init_excel(self, output_path: str, resume_mode: bool) -> openpyxl.Workbook:
        """Load workbook existing (resume) atau buat baru."""
        os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)
        if resume_mode and os.path.exists(output_path):
            wb = openpyxl.load_workbook(output_path)
            ws = wb.active
            self._log("INFO", f"Melanjutkan file Excel yang ada: {output_path}")
        else:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Data FASIH"
            self._write_header(ws)
        return wb

    def _write_header(self, ws):
        columns = list(self.config["columns"].keys())
        header_fill = PatternFill("solid", fgColor="1A237E")
        header_font = Font(bold=True, color="FFFFFF", size=11)
        for col_idx, col_name in enumerate(columns, start=1):
            cell = ws.cell(row=1, column=col_idx, value=col_name)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 22

    def _append_rows(self, ws, rows: list, start_nomor: int) -> int:
        """Tulis baris data ke worksheet, return nomor urut terakhir."""
        columns = self.config["columns"]
        col_keys = list(columns.keys())
        col_fields = list(columns.values())

        current_row = ws.max_row + 1
        nomor = start_nomor

        for row_data in rows:
            nomor += 1
            for col_idx, (col_name, field) in enumerate(zip(col_keys, col_fields), start=1):
                if field == "__nomor__":
                    value = nomor
                else:
                    # Support dot-notation: "a.b.c"
                    value = self._get_nested(row_data, field)
                ws.cell(row=current_row, column=col_idx, value=value)
            current_row += 1

        return nomor

    @staticmethod
    def _get_nested(data: dict, field: str):
        """Ambil nilai dari field nested (dot-notation: 'a.b.c')."""
        keys = field.split(".")
        val = data
        for k in keys:
            if isinstance(val, dict):
                val = val.get(k)
            else:
                return None
        return val

    # ─── Request with Retry ───────────────────────────────────────────────────

    def _request_with_retry(self, session, payload: dict) -> list | None:
        """
        POST ke endpoint, retry maks 3x.
        Return: list searchData atau None kalau gagal semua.
        """
        endpoint = self.config["endpoint"]
        max_retry = self.config["retry_max"]

        for attempt in range(1, max_retry + 1):
            try:
                resp = session.post(endpoint, json=payload, timeout=30)
                if resp.status_code == 200:
                    data = resp.json()
                    return data.get("searchData", [])
                else:
                    self._log("WARNING", f"  HTTP {resp.status_code} (attempt {attempt}/{max_retry})")
            except Exception as e:
                err_msg = str(e)
                if "Timeout" in err_msg or "timed out" in err_msg.lower():
                    self._log("WARNING", f"  Timeout (attempt {attempt}/{max_retry})")
                else:
                    self._log("WARNING", f"  Request error: {e} (attempt {attempt}/{max_retry})")

            if attempt < max_retry:
                backoff = 2 ** attempt + random.uniform(0, 1)
                self._log("INFO", f"  Backoff {backoff:.1f}s sebelum retry...")
                time.sleep(backoff)

        self.total_errors += 1
        self._log("ERROR", f"  Gagal setelah {max_retry}x retry — halaman dilewati.")
        return None

    # ─── Main Scraping Loop ───────────────────────────────────────────────────

    def run(self):
        """
        Jalankan scraping. Harus dipanggil dari thread terpisah (bukan GUI thread).
        """
        self.start_time = time.time()
        self._stop_event.clear()

        cfg = self.config
        output_path = cfg["output_path"]
        page_size = cfg["page_size"]
        page_field = cfg["page_field"]
        size_field = cfg["size_field"]
        delay_min = cfg["delay_min"]
        delay_max = cfg["delay_max"]
        save_every = cfg["save_every"]
        base_payload = dict(cfg.get("base_payload") or {})

        # Resume check
        progress = self._load_progress()
        current_page = progress["next_page"]
        self.total_rows = progress["total_rows"]
        nomor_urut = progress["nomor_urut"]
        resume_mode = current_page > 0

        # Init Excel
        wb = self._init_excel(output_path, resume_mode)
        ws = wb.active

        # Session
        session = self._build_session()

        self._log("INFO", f"═══════════════════════════════════════")
        self._log("INFO", f"  FASIH Scraper mulai — {datetime.now().strftime('%H:%M:%S')}")
        self._log("INFO", f"  Mulai dari halaman: {current_page}")
        self._log("INFO", f"═══════════════════════════════════════")

        buffer = []  # buffer baris sebelum di-flush ke Excel

        while not self._stop_event.is_set():
            # Pause support
            self._pause_event.wait()

            if self._stop_event.is_set():
                break

            # Build payload
            payload = {**base_payload, page_field: current_page, size_field: page_size}

            rows = self._request_with_retry(session, payload)

            if rows is None:
                # Sudah di-retry, skip halaman ini
                current_page += 1
                self._save_progress(current_page, self.total_rows, nomor_urut)
                continue

            if len(rows) == 0:
                self._log("SUCCESS", "✔ searchData kosong — semua data sudah diambil.")
                break

            # Append ke buffer
            buffer.extend(rows)
            page_rows = len(rows)
            self.total_rows += page_rows
            elapsed = time.time() - self.start_time

            self._log("INFO",
                f"Halaman {current_page + 1} — {page_rows} baris diambil "
                f"— total: {self.total_rows:,} — elapsed: {elapsed:.0f}s"
            )

            # Update progress bar (total unknown karena totalHit tidak reliable)
            self.progress_callback(self.total_rows, -1, current_page + 1)

            current_page += 1

            # Flush ke Excel tiap save_every halaman
            if current_page % save_every == 0:
                nomor_urut = self._append_rows(ws, buffer, nomor_urut)
                buffer = []
                wb.save(output_path)
                self._save_progress(current_page, self.total_rows, nomor_urut)
                self._log("SUCCESS", f"  💾 Disimpan ke {output_path} ({self.total_rows:,} baris total)")

            # Rate limiting
            delay = random.uniform(delay_min, delay_max)
            time.sleep(delay)

        # Flush sisa buffer
        if buffer:
            nomor_urut = self._append_rows(ws, buffer, nomor_urut)
            wb.save(output_path)
            self._save_progress(current_page, self.total_rows, nomor_urut)
            self._log("SUCCESS", f"  💾 Final save: {output_path}")

        elapsed_total = time.time() - self.start_time
        self._log("INFO", f"═══════════════════════════════════════")
        self._log("SUCCESS", f"  SELESAI!")
        self._log("INFO", f"  Total baris   : {self.total_rows:,}")
        self._log("INFO", f"  Total error   : {self.total_errors}")
        self._log("INFO", f"  Waktu proses  : {elapsed_total:.0f}s ({elapsed_total/60:.1f} menit)")
        self._log("INFO", f"  Output        : {output_path}")
        self._log("INFO", f"═══════════════════════════════════════")

        # Hapus progress.json kalau selesai normal (bukan di-stop)
        if not self._stop_event.is_set():
            self._clear_progress()
            self.progress_callback(self.total_rows, self.total_rows, current_page)
