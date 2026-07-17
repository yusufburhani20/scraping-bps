# Prompt untuk Vibecoding — Scraper API FASIH BPS

> Cara pakai: copy-paste seluruh isi di bawah ini ke tool vibecoding kamu
> (Claude Code, Cursor, dsb). Sebelum kirim, **lengkapi dulu bagian
> `[ISI DI SINI]`** dengan data dari DevTools (Payload & Request Headers)
> yang kamu screenshot tadi.

---

## PROMPT

Saya ingin membuat script Python untuk scraping data dari internal dashboard
survei BPS bernama FASIH. Saya sudah reverse-engineer API-nya lewat
DevTools browser (bukan reverse-engineering ilegal — ini akun resmi saya
sendiri untuk keperluan kerja/dinas, datanya memang milik institusi saya).

### Detail API yang sudah saya temukan:

- **Endpoint**: `POST https://fasih-sm.bps.go.id/api/analytic/api/v2/assignment/datatable-all-user-survey-periode`
- **Response Content-Type**: `application/json`
- **Struktur response JSON**:
  ```json
  {
    "searchAggregation": [
      {"docCount": 646882, "keyAggregation": "SUBMITTED BY Pencacah"},
      {"docCount": 592, "keyAggregation": "REJECTED BY Admin Kabupaten"},
      {"docCount": 434, "keyAggregation": "OPEN"},
      {"docCount": 39, "keyAggregation": "DRAFT"}
    ],
    "searchData": [
      {
        "approvedByCreator": false,
        "assignmentErrorStatusType": 4,
        "assignmentResponsibility": [ ... ],
        "...": "field lain, saya lampirkan contoh lengkap 1 baris di bawah"
      }
    ],
    "totalHit": 10000
  }
  ```
- **Request Payload (body POST)**:
  ```json
  [ISI DI SINI — paste isi tab "Payload" dari DevTools]
  ```
- **Request Headers penting** (selain header standar seperti
  `Content-Type: application/json`):
  ```
  [ISI DI SINI — paste header seperti Cookie / Authorization / X-XSRF-TOKEN,
  dari tab Headers > Request Headers di DevTools]
  ```
- Catatan: `totalHit` di response tampaknya dibatasi/di-cap di angka 10000
  meskipun jumlah data asli lebih banyak (di UI tertulis total 647.947
  baris) — tolong tangani kemungkinan ini di logika paging (lihat poin di
  bawah).
- Kolom yang saya butuhkan dari tiap baris data (ambil dari field yang
  sesuai di `searchData`, sesuaikan nama field JSON sebenarnya):
  - Kode Identitas
  - ID Pelanggan
  - No. Meter
  - Kddk
  - Hasil Pendataan
  - Status

### Yang saya butuhkan dari kamu:

Buatkan **script Python** (bisa pakai `requests` — tidak perlu Selenium/
Playwright karena ini API JSON langsung) dengan spesifikasi berikut:

1. **Autentikasi**: pakai Cookie/token yang saya isi manual di bagian
   config di awal script (saya akan copy dari DevTools tiap kali sesi
   login expired). Buat variabel/config terpisah di bagian atas file agar
   gampang saya update.

2. **Looping data**: request ke endpoint di atas dengan mengganti
   parameter page/offset sesuai payload asli (sesuaikan nama field
   paging-nya, misal `page`, `pageNumber`, `from`, `skip`, dll — cek di
   payload yang saya kasih). Loop sampai semua data (± 647.947 baris)
   habis diambil, TERMASUK menangani kemungkinan `totalHit` di response
   di-cap/salah, dengan cara berhenti ketika `searchData` yang
   dikembalikan kosong (bukan cuma mengandalkan angka `totalHit`).

3. **Rate limiting**: kasih jeda kecil (0.3–0.7 detik, random) antar
   request supaya tidak membebani server / tidak dianggap serangan.

4. **Retry & resume**:
   - Kalau satu request gagal (timeout / status bukan 200), retry
     otomatis maksimal 3x dengan backoff, lalu skip & catat di log kalau
     tetap gagal.
   - Simpan progress (halaman/offset terakhir yang berhasil) ke file
     kecil (misal `progress.json`) supaya kalau script berhenti di
     tengah, saya bisa jalankan ulang dan otomatis lanjut dari titik
     terakhir, bukan dari awal.

5. **Output**: simpan hasil ke file **Excel (.xlsx)** dengan kolom persis
   seperti daftar di atas, plus kolom nomor urut. Simpan secara
   **incremental** (append & save tiap N halaman, misal tiap 10 halaman)
   supaya data yang sudah ditarik tidak hilang kalau terputus di tengah.

6. **Logging**: print progress ke terminal setiap halaman selesai
   (contoh: `Halaman 12 - 200 baris diambil - total: 2400`), dan tampilkan
   ringkasan di akhir (total baris, waktu proses, jumlah error).

7. Buat scriptnya **mudah disesuaikan** — taruh semua hal yang mungkin
   perlu saya ubah (URL, headers, payload dasar, nama field paging, ukuran
   per halaman, path file output) di bagian `CONFIG` paling atas file,
   terpisah dari logika utama.

8. Tolong jelaskan juga secara singkat di komentar/README kecil:
   bagaimana cara saya mendapatkan Cookie/token baru dari browser kalau
   sesi saya expired (langkah manual: buka DevTools > Network > cari
   request ke endpoint ini > copy value header terkait).

Tuliskan scriptnya lengkap, siap jalan, dengan penanganan error yang
wajar (jangan sampai crash total hanya karena satu halaman gagal).
