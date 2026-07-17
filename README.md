# FASIH BPS Scraper — Desktop GUI Application

Aplikasi desktop GUI berbasis Python (menggunakan CustomTkinter dan `curl_cffi`) untuk melakukan scraping data secara massal dan aman dari internal dashboard survei BPS FASIH. 

Aplikasi ini menggunakan teknik impersonasi TLS handshake Chrome (`chrome136`) untuk melewati proteksi Anti-Bot/WAF F5 Shape Security pada portal FASIH.

---

## 🖥️ Fitur Utama
- **Tampilan Modern**: GUI berbasis CustomTkinter dengan dark-mode yang elegan.
- **Bypass Proteksi F5**: Menggunakan TLS fingerprint spoofing untuk menghindari blokir koneksi (`ConnectionResetError`).
- **Fitur Resume (Auto-Recovery)**: Jika scraping terhenti di tengah jalan, aplikasi akan otomatis melanjutkan dari halaman terakhir saat dijalankan kembali.
- **Penyimpanan Bertahap (Incremental Save)**: Data Excel disimpan otomatis setiap kelipatan $N$ halaman agar progress tidak hilang.
- **Rate-Limiter Dinamis**: Jeda acak antar request (0.3s - 0.7s) agar tidak membebani server BPS.

---

## 🛠️ Cara Instalasi di Windows 11 / 10

### 1. Install Python
1. Download installer Python resmi di [python.org/downloads](https://www.python.org/downloads/).
2. Jalankan installer.
3. ⚠️ **WAJIB:** Centang opsi **"Add Python to PATH"** sebelum mengklik *Install Now*.

### 2. Pasang Source Code & Dependencies
1. Unduh repositori ini dan letakkan di folder komputer Anda (misal: `C:\FASIH-Scraper`).
2. Buka terminal (CMD / PowerShell) di folder tersebut.
3. Install seluruh library yang dibutuhkan dengan menjalankan:
   ```cmd
   pip install -r requirements.txt
   ```
   *Tunggu hingga proses instalasi berhasil.*

---

## 🚀 Cara Menggunakan Aplikasi

### 1. Jalankan Aplikasi
Ketik perintah berikut di CMD dalam folder aplikasi:
```cmd
python app.py
```

### 2. Dapatkan Cookie Aktif (Versi Terbaru)
1. Buka browser, lalu login ke BPS FASIH.
2. Jika masuk ke halaman versi lama, klik banner kuning bertuliskan **"beralih ke versi terbaru"**.
3. Pastikan URL Anda sudah mengarah ke versi baru, misalnya:
   `https://fasih-sm.bps.go.id/app/surveys/.../data`
4. Gunakan ekstensi Chrome seperti **EditThisCookie** untuk mengekspor cookie Anda, atau cari request `datatable-all-user-survey-periode` di tab **Network DevTools** (F12).
5. Salin nilai cookie dan isi ke kolom input di aplikasi:
   - **Cookie**: Salin seluruh baris string cookie yang didapat.
   - **X-XSRF-TOKEN**: Ambil kode token unik dari cookie Anda.
   - **Authorization**: *(Kosongkan apabila tidak menggunakan authorization)*.

### 3. Konfigurasi Parameter Paging (PENTING)
Sesuaikan input konfigurasi paging pada panel kiri agar sesuai dengan parameter API FASIH terbaru:
- **Field Halaman**: `start`
- **Field Size**: `length`
- **Ukuran Per Halaman**: `100`

### 4. Mulai Scraping
1. Masukkan payload dasar (JSON) jika ingin memfilter data tertentu (bisa disalin dari tab *Payload* di DevTools).
2. Klik **💾 Simpan Konfigurasi** agar Anda tidak perlu mengisi ulang cookie lain kali.
3. Klik **▶ Mulai Scraping**.
4. Log progress akan ter-update di panel kanan secara real-time. Jika sudah selesai, klik **📊 Buka Excel** untuk langsung membuka berkas output.
