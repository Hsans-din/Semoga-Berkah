# Patch HTML/CSS: format (old, new[, jumlah_cocok])
PATCHES_HTML = [
  ('        <div style="display:flex;gap:8px;">\n          <input type="text" id="log-cari" placeholder="Cari aktivitas / user..." oninput="renderLogAktivitas()" style="padding:7px 12px;border-radius:9px;border:1.5px solid var(--line);background:var(--surface2);font-size:13px;width:180px;">',
   '        <div style="display:flex;gap:8px;flex-wrap:wrap;max-width:100%;">\n          <input type="text" id="log-cari" placeholder="Cari aktivitas / user..." oninput="renderLogAktivitas()" style="padding:7px 12px;border-radius:9px;border:1.5px solid var(--line);background:var(--surface2);font-size:13px;flex:1 1 160px;min-width:0;width:auto;">'),

  # Perbaikan tampilan HP: tombol menu & nama di topbar terlihat, tanpa celah kosong
  ('</style>', """
  /* ===== Perbaikan tampilan HP ===== */
  .row-2>*,.row-3>*,.form-grid>*,.card-grid>*,.filter-grid>*,.mod-grid>*{min-width:0;}
  .box input,.box select,.box textarea{max-width:100%;box-sizing:border-box;}
  @media (max-width:768px){
    .pos-right.kosong{max-height:132px !important;overflow:hidden !important;}
    .pos-layout:has(.pos-right.kosong) .pos-left{padding-bottom:150px;}
    .pos-layout:has(.pos-right.kosong) .pos-produk-area{padding-bottom:150px;}
    .pos-right{transition:max-height .25s ease;}
  }
  .pos-hasil-footer{flex-wrap:wrap;row-gap:4px;column-gap:6px;}
  .pos-hasil-stok{white-space:nowrap;}
  .pos-hasil-nama{overflow-wrap:anywhere;}
  .pos-empty{display:flex;flex-direction:column;align-items:center;text-align:center;padding:28px 20px;margin:4px 0 0;
    color:var(--muted);background:var(--surface);border:1.5px dashed var(--line);border-radius:16px;}
  .pos-empty-ic{font-size:28px;margin-bottom:8px;line-height:1;}
  .pos-empty-t{font-weight:700;font-size:14px;color:var(--ink);}
  .pos-empty-s{font-size:12.5px;margin-top:4px;max-width:260px;}
  #login-screen{overflow-y:auto;-webkit-overflow-scrolling:touch;align-items:flex-start;}
  #login-screen .login-card{margin:auto;padding-top:24px;padding-bottom:24px;}
  #login-screen{padding:max(12px,env(safe-area-inset-top)) 14px 24px;box-sizing:border-box;}
  .mobile-topbar-brand{display:flex;align-items:center;gap:8px;color:var(--ink);}
  .mobile-topbar-brand img{width:28px;height:28px;border-radius:8px;display:block;flex-shrink:0;}
  .tb-name{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0;}
  @media (max-width:440px){.tb-name{display:none;}}
  .hamburger-btn{background:var(--surface3);color:var(--ink);border:1px solid var(--line);}
  .hamburger-btn:hover,.hamburger-btn:active{background:var(--line);}
  @media (max-width:768px){
    /* kartu ringkasan ganjil: kartu terakhir melebar, tidak ada ruang kosong */
    .card-grid>.stat-card:last-child:nth-child(odd),
    .card-grid-3>.stat-card:last-child:nth-child(odd){grid-column:1/-1;}
    /* kolom ganda dalam box jadi bertumpuk */
    .box [style*="grid-template-columns:1fr 1fr"]{grid-template-columns:1fr !important;}
    .box{max-width:100%;}
    img,svg{max-width:100%;}
  }
</style>""", 1),
  ('<span class="mobile-topbar-brand">🌾 Giling Padi</span>',
   '<span class="mobile-topbar-brand"><img src="/favicon.svg" alt="" width="28" height="28"><span class="tb-name">Giling Padi</span></span>'),

  # Logo: favicon + ikon layar HP, ganti emoji dengan logo SVG
  ('<title>Giling Padi — Manajemen Operasional</title>',
   '<title>Giling Padi — Manajemen Operasional</title>\n<link rel="icon" type="image/svg+xml" href="/favicon.svg">\n<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">\n<link rel="apple-touch-icon" href="/apple-touch-icon.png">\n<link rel="manifest" href="/manifest.webmanifest">'),
  ('<div class="login-brand-icon">🌾</div>', '<div class="login-brand-icon"><img src="/favicon.svg" alt="Logo" width="80" height="80"></div>'),
  ('<div class="brand-icon">🌾</div>', '<div class="brand-icon"><img src="/favicon.svg" alt="Logo" width="36" height="36"></div>'),
  ('  .brand-icon{\n    width:36px;height:36px;border-radius:10px;flex-shrink:0;',
   '  .login-brand-icon img,.brand-icon img{width:100%;height:100%;display:block;border-radius:inherit;}\n  .brand-icon{\n    width:36px;height:36px;border-radius:10px;flex-shrink:0;overflow:hidden;'),
  # 1. SheetJS: pakai salinan lokal 0.20.3 (CVE pada 0.18.5), bukan CDN
  ('<script src="https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js"></script>',
   '<script src="/vendor/xlsx.full.min.js" integrity="__SRI__" crossorigin="anonymous"></script>'),

  # 2. CSS: kurung kurawal berlebih yang merusak aturan .receipt dan sesudahnya
  ("    .pos-hasil-grid{grid-template-columns:repeat(3,1fr);gap:8px;}\n  }\n    .pos-bayar-btn{font-size:14px;padding:13px;}\n  }\n",
   "    .pos-hasil-grid{grid-template-columns:repeat(3,1fr);gap:8px;}\n    .pos-bayar-btn{font-size:14px;padding:13px;}\n  }\n"),

  # 3. Layar login: tambah form setup pertama kali + status koneksi
  ('''      <div class="login-field">
        <label>Username</label>
        <input type="text" id="login-username" placeholder="Masukkan username" autocomplete="username"
          onkeydown="if(event.key===\'Enter\') document.getElementById(\'login-password\').focus()">
      </div>''',
   '''      <div id="login-loading" style="text-align:center;padding:18px 0;color:var(--muted);font-size:13px;">Menghubungkan ke server…</div>
      <div id="setup-box" style="display:none;">
        <div style="font-weight:700;font-size:14px;margin-bottom:4px;">Pengaturan Awal</div>
        <div style="font-size:12px;color:var(--muted);margin-bottom:12px;">Belum ada akun. Buat akun Owner pertama Anda. Password dipilih sendiri dan tidak disimpan di kode.</div>
        <div class="login-field"><label>Nama Lengkap</label><input type="text" id="setup-nama" maxlength="80" autocomplete="name"></div>
        <div class="login-field"><label>Username</label><input type="text" id="setup-username" maxlength="32" placeholder="huruf kecil, angka, . _ -" autocomplete="username"></div>
        <div class="login-field"><label>Password (min. 8 karakter)</label><input type="password" id="setup-password" autocomplete="new-password"></div>
        <div class="login-field"><label>Ulangi Password</label><input type="password" id="setup-password2" autocomplete="new-password" onkeydown="if(event.key===\'Enter\') doSetup()"></div>
        <button class="login-btn" onclick="doSetup()">Buat Akun Owner →</button>
        <div class="login-error" id="setup-error"></div>
      </div>
      <div id="login-form-box" style="display:none;">
      <div class="login-field">
        <label>Username</label>
        <input type="text" id="login-username" placeholder="Masukkan username" autocomplete="username"
          onkeydown="if(event.key===\'Enter\') document.getElementById(\'login-password\').focus()">
      </div>'''),
  ('''      <button class="login-btn" onclick="doLogin()">Masuk →</button>
      <div class="login-error" id="login-error"></div>
    </div>''',
   '''      <button class="login-btn" onclick="doLogin()">Masuk →</button>
      <div class="login-error" id="login-error"></div>
      </div>
    </div>'''),

  # 4. Tutup <main> sebelum modal-modal (sebelumnya tidak pernah ditutup)
  ("  <!-- ══ MODAL RESET PASSWORD ══ -->", "</main>\n  <!-- ══ MODAL RESET PASSWORD ══ -->"),
]
