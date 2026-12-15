# Semoga Berkah — Manajemen Operasional (Giling Padi + Minimarket)

Aplikasi satu halaman (POS minimarket, jasa giling padi, stok, pembelian, piutang/utang, bagi hasil, laporan)
yang berjalan di **Cloudflare Workers + D1**. Data tersimpan di database, bukan lagi di memori browser.

**Alamat aplikasi:** https://hsans-din.github.io/Semoga-Berkah/ (mengarah ke https://semoga-berkah.hsansstore.workers.dev/)

## Struktur
- `source/original.html` — berkas asli dari pengguna (tidak diubah).
- `tools/` — `build.py` menerapkan patch perbaikan + lapisan sinkronisasi ke berkas asli → `public/index.html` (hasil build, jangan diedit tangan).
- `src/worker.js` — API (`/api/*`): login, sesi, hak akses per role, sinkronisasi data, manajemen akun.
- `migrations/` — skema D1.
- `tests/` — tes Worker dan tes end-to-end (jsdom + Worker sungguhan).

## Menjalankan tes
```
npm install
npm test
```

## Deploy
1. Buat database: `npx wrangler d1 create semoga-berkah` → salin `database_id` ke `wrangler.jsonc`.
2. `npm run deploy` (build, migrasi D1, deploy Worker).
3. Buka URL Worker. Pada kunjungan pertama muncul layar **Buat Akun Owner**: isi nama, username, dan password (min. 8 karakter) pilihan sendiri.
   Tidak ada akun/password bawaan.

## Keamanan
Password di-hash PBKDF2-SHA256; sesi cookie HttpOnly/Secure/SameSite=Strict; batas percobaan login; proteksi CSRF;
hak akses ditegakkan di server; teks input dibersihkan di klien dan server; CSP ketat; SheetJS dilayani lokal dengan SRI.

## Batasan yang perlu diketahui
- Validasi logika bisnis (stok, diskon, split bayar) berjalan di klien; server menegakkan login, role, dan penguncian versi data.
- Shift kasir adalah satu laci global; kas giling tidak dihitung dalam kas shift.
- Dua perangkat yang bertransaksi bersamaan digabung otomatis (stok sebagai selisih), tetapi bukan jaminan transaksional penuh.
- Impor CSV belum mendukung baris baru di dalam tanda kutip.
