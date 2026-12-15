# Patch HTML/CSS: format (old, new[, jumlah_cocok])
PATCHES_HTML = [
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
