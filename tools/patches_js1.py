# Infrastruktur: login server, akun, withLoading, tanggal, data demo
def fn(name, indent='  '):
    """regex untuk satu fungsi bertingkat 2 spasi sampai kurung penutupnya"""
    return 're:' + indent + r'(?:async )?function ' + name + r'\(.*?\n' + indent + '}\n'

PATCHES_JS1 = [
  # --- withLoading: cegah klik ganda, tangkap error, dukung fungsi async ---
  ("""    if(opts.button){
      opts.button.classList.add('is-loading');
    }
""", """    if(opts.button && opts.button.classList.contains('is-loading')) return; // cegah klik ganda (transaksi ganda)
    if(opts.button){
      opts.button.classList.add('is-loading');
    }
"""),
  ("""        actionFn();
        if(opts.button){ opts.button.classList.remove('is-loading'); }
""", """        const selesai = ()=>{
          if(opts.button){ opts.button.classList.remove('is-loading'); }
          try { if(window.SB) SB.touch(300); } catch(e){}
        };
        try {
          const hasil = actionFn();
          if(hasil && typeof hasil.then === 'function'){
            hasil.then(selesai, e=>{ console.error(e); showToast('⚠ Terjadi kesalahan: ' + (e && e.message || e)); selesai(); });
          } else selesai();
        } catch(e){
          console.error(e);
          showToast('⚠ Terjadi kesalahan: ' + (e && e.message || e));
          selesai();
        }
"""),

  # --- tombol Ya pada konfirmasi: modal selalu tertutup walau callback gagal ---
  ("""  document.getElementById('confirm-yes-btn').addEventListener('click', ()=>{
    if(confirmCallback) confirmCallback();
    tutupConfirmModal();
  });""", """  document.getElementById('confirm-yes-btn').addEventListener('click', ()=>{
    const cb = confirmCallback;
    tutupConfirmModal();
    if(cb){
      try { const h = cb(); if(h && typeof h.catch === 'function') h.catch(e=>{ console.error(e); showToast('⚠ ' + (e && e.message || e)); }); }
      catch(e){ console.error(e); showToast('⚠ Terjadi kesalahan: ' + (e && e.message || e)); }
    }
  });
  (function(){
    const n = document.querySelector('.nav-item[data-tab="user"]');
    if(n) n.addEventListener('click', ()=>{ SB.muatUser().then(()=>{ try{ renderTabelUser(); }catch(e){} }).catch(()=>{}); });
  })();
  SB.start();"""),

  # --- tanggal: ikuti hari ini (sebelumnya konstanta yang basi setelah lewat tengah malam) ---
  ("  const TODAY_SIMULASI = getTodayString(); // otomatis mengikuti tanggal & waktu perangkat saat halaman dibuka",
   "  function _todaySim(){ return getTodayString(); } // selalu tanggal hari ini (tidak basi setelah lewat tengah malam)"),
  (r're:\bTODAY_SIMULASI\b', '_todaySim()', -1),

  # --- data demo dibuang (sistem produksi mulai dari kosong) ---
  (r're:  let masterBarang = \[\n.*?\n  \];\n', '  let masterBarang = [];\n'),
  (r're:  let masterSupplier = \[\n.*?\n  \];\n  let supplierCounter = 3;', '  let masterSupplier = [];\n  let supplierCounter = 1;'),
  ("  let stokSekamHalus = 180;", "  let stokSekamHalus = 0;"),
  ("  let stokBeras = 32;", "  let stokBeras = 0;"),

  # --- akun: tidak ada lagi password tertanam di kode ---
  (r're:  let daftarAkun = \[\n.*?\n  \];\n', '  let daftarAkun = []; // dimuat dari server (hanya Owner), tanpa password\n'),

  # --- login / logout lewat server ---
  (r're:  function doLogin\(\)\{.*?\n  \}\n\n  function bukaModalShift', """  async function doLogin(){
    const username = (getVal('login-username') || '').trim().toLowerCase();
    const password = getVal('login-password');
    const errEl = document.getElementById('login-error');
    if(!username || !password){ errEl.textContent = 'Username dan password wajib diisi.'; return; }
    errEl.textContent = '';
    const btn = document.querySelector('#login-form-box .login-btn');
    if(btn) btn.disabled = true;
    try {
      await SB.login(username, password);
      setVal('login-username', ''); setVal('login-password', '');
    } catch(e){
      errEl.textContent = e.message || 'Login gagal.';
    } finally { if(btn) btn.disabled = false; }
  }

  async function doSetup(){
    const nama = getVal('setup-nama').trim();
    const username = getVal('setup-username').trim().toLowerCase();
    const pw = getVal('setup-password'), pw2 = getVal('setup-password2');
    const errEl = document.getElementById('setup-error');
    errEl.textContent = '';
    if(!nama){ errEl.textContent = 'Nama lengkap wajib diisi.'; return; }
    if(!/^[a-z0-9._-]{3,32}$/.test(username)){ errEl.textContent = 'Username 3–32 karakter: huruf kecil, angka, titik, strip, garis bawah.'; return; }
    if(pw.length < 8){ errEl.textContent = 'Password minimal 8 karakter.'; return; }
    if(pw !== pw2){ errEl.textContent = 'Ulangi password tidak cocok.'; return; }
    const btn = document.querySelector('#setup-box .login-btn');
    if(btn) btn.disabled = true;
    try { await SB.setup(nama, username, pw); setVal('setup-password',''); setVal('setup-password2',''); }
    catch(e){ errEl.textContent = e.message || 'Gagal membuat akun.'; }
    finally { if(btn) btn.disabled = false; }
  }

  function bukaModalShift"""),
  (r're:  function doLogout\(\)\{.*?\n  \}\n', """  function doLogout(){
    bukaConfirmModal('Logout dari sistem? Perubahan yang belum terkirim akan disimpan dulu.', function(){
      return SB.logout();
    });
  }
"""),

  # --- manajemen akun lewat API ---
  (fn('simpanResetPassword'), """  function simpanResetPassword(btn){
    const pw = getVal('reset-pw-input');
    const pw2 = getVal('reset-pw-konfirm');
    const errEl = document.getElementById('reset-pw-error');
    if(!pw || pw.length < 8){ errEl.textContent = 'Password minimal 8 karakter.'; return; }
    if(pw !== pw2){ errEl.textContent = 'Konfirmasi password tidak cocok.'; return; }
    const akun = daftarAkun[resetTargetIdx];
    if(!akun) return;
    withLoading(async ()=>{
      try {
        await SB.userApi('PATCH', akun.username, { password: pw });
        tutupResetPassword();
        renderTabelUser();
        showToast('Password berhasil diubah.');
      } catch(e){ errEl.textContent = e.message || 'Gagal mengubah password.'; }
    }, { button: btn });
  }
"""),
  (fn('simpanAkunModal'), """  function simpanAkunModal(btn){
    const mode = getVal('modal-akun-mode');
    const errEl = document.getElementById('ua-error');
    const showErr = msg => { errEl.textContent=msg; errEl.style.display='block'; };
    errEl.style.display = 'none';

    const nama = cleanText(getVal('ua-nama').trim());
    const username = getVal('ua-username').trim().toLowerCase().replace(/\\s+/g,'');
    const role = getVal('ua-role');
    const password = getVal('ua-password');

    if(!nama){ showErr('Nama lengkap wajib diisi.'); return; }

    if(mode === 'new'){
      if(!username){ showErr('Username wajib diisi.'); return; }
      if(!/^[a-z0-9._-]{3,32}$/.test(username)){ showErr('Username 3–32 karakter, hanya huruf kecil, angka, titik, strip, garis bawah.'); return; }
      if(daftarAkun.some(u=>u.username.toLowerCase()===username)){ showErr('Username "@'+username+'" sudah dipakai.'); return; }
      if(!password || password.length < 8){ showErr('Password minimal 8 karakter.'); return; }
      withLoading(async ()=>{
        try {
          await SB.userApi('POST', null, { username, nama, password, role });
          renderTabelUser(); tutupModalAkun();
          showToast('✓ Akun @'+username+' ('+role+') berhasil dibuat');
        } catch(e){ showErr(e.message || 'Gagal membuat akun.'); }
      }, { button: btn });
    } else {
      const idx = parseInt(getVal('modal-akun-idx'), 10);
      const u = daftarAkun[idx];
      if(!u) return;
      if(password && password.length < 8){ showErr('Password baru minimal 8 karakter.'); return; }
      withLoading(async ()=>{
        try {
          const body = { nama, role };
          if(password) body.password = password;
          await SB.userApi('PATCH', u.username, body);
          if(currentUser.username === u.username){
            currentUser.nama = nama; currentUser.role = role;
            applyUserAccess();
          }
          renderTabelUser(); tutupModalAkun();
          showToast('✓ Akun @'+u.username+' diperbarui');
        } catch(e){ showErr(e.message || 'Gagal menyimpan akun.'); }
      }, { button: btn });
    }
  }
"""),
  (fn('toggleStatusAkun'), """  function toggleStatusAkun(idx){
    const u = daftarAkun[idx];
    if(!u) return;
    if(currentUser.username === u.username){ showToast('⚠ Tidak bisa menonaktifkan akun sendiri.'); return; }
    const targetStatus = u.status === 'Aktif' ? 'Nonaktif' : 'Aktif';
    bukaConfirmModal(
      (u.status==='Aktif' ? 'Nonaktifkan' : 'Aktifkan') + ' akun @' + u.username + '?',
      async ()=>{
        try {
          await SB.userApi('PATCH', u.username, { status: targetStatus });
          renderTabelUser();
          showToast('Akun @'+u.username+' '+(targetStatus==='Aktif'?'diaktifkan ✓':'dinonaktifkan'));
        } catch(e){ showToast('⚠ ' + (e.message || 'Gagal mengubah status.')); }
      }
    );
  }
"""),
  (fn('hapusAkun'), """  function hapusAkun(idx){
    const u = daftarAkun[idx];
    if(!u) return;
    if(u.role === 'Owner'){ showToast('⚠ Akun Owner tidak bisa dihapus.'); return; }
    if(currentUser.username === u.username){ showToast('⚠ Tidak bisa menghapus akun yang sedang login.'); return; }
    bukaConfirmModal(
      'Hapus akun @' + u.username + ' (' + u.role + ')? Tindakan ini tidak bisa dibatalkan.',
      async ()=>{
        try {
          await SB.userApi('DELETE', u.username);
          renderTabelUser();
          showToast('Akun @'+u.username+' dihapus.');
        } catch(e){ showToast('⚠ ' + (e.message || 'Gagal menghapus akun.')); }
      }
    );
  }
"""),
  ('placeholder="Minimal 6 karakter"', 'placeholder="Minimal 8 karakter"', -1),
]
