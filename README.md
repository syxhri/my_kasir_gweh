# Aplikasi Kasir Toko OOP (Python + Flask + MySQL / PostgreSQL)

Aplikasi kasir & inventaris toko berbasis **Python + Flask** yang mendukung **Neon / Supabase PostgreSQL** (untuk deploy di Vercel) maupun **MySQL** (XAMPP lokal), dengan tampilan **Neobrutalism Goofy** bertema plushie Sylus, ikon SVG penuh, sidebar kiri collapsible, serta cetak kwitansi & laporan penjualan PDF.

## Fitur Utama
- **Autentikasi Login, Register & Logout**: Proteksi sesi dan CSRF dengan pembagian peran (`admin` dan `kasir`). Akun bawaan otomatis tersedia:
  - `admin` / `admin123` (Administrator: akses penuh master data, pembelian, laporan, dan kelola pengguna)
  - `kasir` / `kasir123` (Petugas Kasir: transaksi penjualan, data pelanggan, dan cek stok barang)
- **Pendaftaran Akun (`/register`) & Kelola Pengguna (`/pengguna`)**: Registrasi akun petugas baru serta pengelolaan akun oleh Administrator.
- **Transaksi Penjualan & Pembelian**: Update stok otomatis secara atomik, hitung kembalian otomatis, dan cetak **Kwitansi PDF** langsung setelah transaksi maupun dari riwayat.
- **Laporan Penjualan (PDF)**: Filter laporan **Harian**, **Bulanan**, dan **Tahunan** lengkap dengan ringkasan omzet, estimasi laba kotor, grafik rekap, 5 barang terlaris, serta pratinjau/unduh PDF.

## Persiapan Database
### Opsi A: Cloud PostgreSQL (Neon / Supabase untuk Vercel)
1. Buat database PostgreSQL di **Neon** atau **Supabase**, lalu salin Connection String (`postgresql://...`).
2. (Opsional) Jalankan [`sql/schema_postgres.sql`](sql/schema_postgres.sql) di SQL Editor (aplikasi juga akan membuat tabel otomatis saat pertama diakses).
3. Isi Environment Variable `DATABASE_URL` dan `FLASK_SECRET_KEY`.

### Opsi B: Lokal (XAMPP MySQL)
1. Jalankan **Apache** dan **MySQL** di XAMPP Control Panel.
2. Buka phpMyAdmin (`http://localhost/phpmyadmin`) atau MySQL CLI, lalu impor `sql/schema.sql` untuk membuat database `pos_oop` beserta tabel-tabelnya.
3. Salin `.env.example` menjadi `.env` dan sesuaikan konfigurasi bila diperlukan.

## Instalasi & Menjalankan Lokal
```bash
pip install -r requirements.txt
python app.py
```
Lalu buka `http://127.0.0.1:5000` di browser.

## Pengujian
```bash
pytest -v
```
