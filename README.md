# MalikaEvent — Pendaftaran Acara, E-Ticket QR, & Check-in

Produk **MalikaEvent** milik MalikaTech (dibangun di atas `malika-starter` · Django 5.2 LTS). Mengelola pendaftaran acara online, penerbitan E-Ticket berkode QR SVG otomatis, check-in panitia di lokasi, dan rekap kehadiran ke Excel.

## Fitur Utama
- **Katalog Acara Publik (`/`):** filter kategori, sisa kursi real-time, agenda, pembicara, dan form pendaftaran anti-spam (honeypot + rate limit + cegah duplikasi email per acara).
- **E-Ticket QR Instan (`/tiket/<kode>/`):** kode QR SVG asli (`segno`), tampilan siap cetak/simpan PDF, dan halaman `/cek-tiket/`.
- **Panel Panitia (`/panel/`):** dashboard 4 KPI, CRUD acara (termasuk status Draf/Buka/Tutup/Selesai), daftar peserta + filter + ekspor Excel, dan **Meja Check-in QR** (`/panel/checkin/`).
- **Keamanan & Multi-Tenant:** CSP ketat (nol skrip/gaya inline), isolasi data per organisasi (`TenantModel`), hak akses peran, dan log audit.

## Menjalankan Lokal
```powershell
cd malikaevent
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py seed_demo --sandi "DemoEvent2026!"
.venv\Scripts\python.exe manage.py seed_acara
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8011
```
- **Situs publik:** http://127.0.0.1:8011/
- **Panel Panitia:** http://127.0.0.1:8011/panel/ (`admin@demo.test` / `DemoEvent2026!`)
