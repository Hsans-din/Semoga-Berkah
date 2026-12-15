# Perbaikan bug hasil audit — bagian 5: master barang, impor Excel/CSV
PATCHES_JS6 = [
  # --- Edit/Hapus barang: catat perubahan stok & validasi ---
  ("""    if(!barcode){ alert('Barcode barang wajib diisi.'); return; }
    if(!nama){ alert('Nama barang wajib diisi.'); return; }
    if(!modeBarcode && masterBarang.some""", """    if(!barcode){ alert('Barcode barang wajib diisi.'); return; }
    if(!nama){ alert('Nama barang wajib diisi.'); return; }
    if(stok < 0 || stokMin < 0 || hpp < 0 || jual1 < 0 || jual2 < 0){ alert('Stok, stok minimum, HPP, dan harga tidak boleh negatif.'); return; }
    if(modeBarcode && !masterBarang.some(x=>x.barcode === modeBarcode)){ alert('Barang yang diedit sudah tidak ada (mungkin dihapus pengguna lain).'); return; }
    if(!modeBarcode && masterBarang.some"""),
  ("""        const b = masterBarang.find(x=>x.barcode === modeBarcode);
        Object.assign(b, { barcode, nama, kategori, satuan, stok, stokMin, hpp, jual1, jual2 });
      } else {
        masterBarang.push({ barcode, nama, kategori, satuan, stok, stokMin, hpp, jual1, jual2 });
      }""", """        const b = masterBarang.find(x=>x.barcode === modeBarcode);
        if(b.stok !== stok) _logStok(b.barcode, Math.round((stok - b.stok) * 1000) / 1000, 'Koreksi', 'Edit master barang (stok ' + b.stok + ' → ' + stok + ')');
        Object.assign(b, { barcode, nama, kategori, satuan, stok, stokMin, hpp, jual1, jual2 });
      } else {
        masterBarang.push({ barcode, nama, kategori, satuan, stok: 0, stokMin, hpp, jual1, jual2 });
        if(stok !== 0){
          _logStok(barcode, stok, 'Stok Awal', 'Barang baru ditambahkan');
          masterBarang[masterBarang.length - 1].stok = stok;
        }
      }"""),
  ("""        masterBarang = masterBarang.filter(x=>x.barcode !== barcode);
        renderMasterBarang();
      }
    );""", """        masterBarang = masterBarang.filter(x=>x.barcode !== barcode);
        tambahLog('Master', 'Hapus barang: ' + b.nama, 'Barcode ' + b.barcode + ', sisa stok ' + b.stok);
        renderMasterBarang();
      }
    );"""),

  # --- Impor: angka format Indonesia (15.000 / 1,5 / Rp 15.000), batas ukuran, pembersihan teks ---
  ("""  function mbTampilkanPreview(rows){""", r"""  /* Angka dari file: sel numerik dipakai apa adanya; teks diurai dengan format Indonesia
     ("15.000", "Rp 15.000,50", "1,5") maupun format internasional ("1500.5"). Negatif → 0. */
  function _angkaImport(v){
    if(typeof v === 'number') return isFinite(v) && v > 0 ? v : 0;
    let s = String(v == null ? '' : v).trim().replace(/rp\.?/ig, '').replace(/\s+/g, '');
    if(!s) return 0;
    const adaTitik = s.indexOf('.') >= 0, adaKoma = s.indexOf(',') >= 0;
    if(adaTitik && adaKoma){
      s = s.lastIndexOf(',') > s.lastIndexOf('.') ? s.replace(/\./g, '').replace(',', '.') : s.replace(/,/g, '');
    } else if(adaKoma){
      s = /^\d{1,3}(,\d{3})+$/.test(s) ? s.replace(/,/g, '') : s.replace(',', '.');
    } else if(adaTitik){
      if(/^\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, '');
    }
    const n = parseFloat(s.replace(/[^\d.]/g, ''));
    return isFinite(n) && n > 0 ? n : 0;
  }

  function mbTampilkanPreview(rows){"""),
  ('re:parseFloat\\(String\\((r\\[[^\\]]+\\]\\?\\?r\\[[^\\]]+\\]\\?\\?\'0\')\\)\\.replace\\(/\\[\\^\\\\d\\.\\]/g,\'\'\\)\\)\\s*\\|\\|\\s*0',
   '\x00T:_angkaImport(\\1)', -1),
  ("""        if(rows.length===0) throw new Error('Tidak ada data');
        progBar.style.width='90%';""", """        if(rows.length===0) throw new Error('Tidak ada data');
        if(rows.length > 5000) throw new Error('Terlalu banyak baris (maksimal 5.000 per file)');
        rows = sanitizeDeep(rows);
        progBar.style.width='90%';"""),
  ("""    const namaFile = file.name.toLowerCase();
    // Progress bar""", """    const namaFile = file.name.toLowerCase();
    if(file.size > 5 * 1024 * 1024){ mbTampilkanError('Ukuran file terlalu besar (maksimal 5 MB).'); return; }
    if(!/\\.(xlsx|xls|csv)$/.test(namaFile)){ mbTampilkanError('Format file tidak didukung. Gunakan .xlsx, .xls, atau .csv.'); return; }
    // Progress bar"""),
  ("""          const headers = parseCSVLine(lines[0]).map(h=>h.trim());
          for(let i=1;i<lines.length;i++){
            const cols = parseCSVLine(lines[i]);""", """          const delim = lines[0].split(';').length > lines[0].split(',').length ? ';' : ','; // Excel Indonesia memakai titik koma
          const headers = parseCSVLine(lines[0], delim).map(h=>h.trim());
          for(let i=1;i<lines.length;i++){
            const cols = parseCSVLine(lines[i], delim);"""),
  ("""  function parseCSVLine(line){
    const result = [];""", """  function parseCSVLine(line, delim){
    delim = delim || ',';
    const result = [];"""),
  ("""        else if(c === ','){ result.push(cur); cur = ''; }""", """        else if(c === delim){ result.push(cur); cur = ''; }"""),
  # impor memperbarui stok → catat di log stok
  ("""        const existing = masterBarang.find(b=>b.barcode.toLowerCase()===barcode.toLowerCase());
        if(existing){ Object.assign(existing,data); diupdate++; }
        else { masterBarang.push(data); ditambah++; }""", """        const existing = masterBarang.find(b=>b.barcode.toLowerCase()===barcode.toLowerCase());
        if(existing){
          if(existing.stok !== data.stok) _logStok(existing.barcode, Math.round((data.stok - existing.stok) * 1000) / 1000, 'Koreksi', 'Import Excel');
          data.barcode = existing.barcode;
          Object.assign(existing,data); diupdate++;
        } else {
          const stokAwal = data.stok;
          data.stok = 0;
          masterBarang.push(data);
          if(stokAwal !== 0){ _logStok(data.barcode, stokAwal, 'Stok Awal', 'Import Excel'); data.stok = stokAwal; }
          ditambah++;
        }"""),

  # --- Giling: kg boleh desimal dengan koma ("1,5"), total dibulatkan ---
  ("""  function updateGilingTotal(){
    const kg = parseFloat(getVal('giling-kg')) || 0;""", """  function _kgVal(id){
    const v = parseFloat(String(getVal(id) || '').replace(',', '.'));
    return isFinite(v) && v > 0 ? Math.round(v * 1000) / 1000 : 0;
  }

  function updateGilingTotal(){
    const kg = _kgVal('giling-kg');"""),
  ("""    const total = kg * HARGA_GILING_PER_KG;
    totalEl.textContent = fmtRp(total);

    const status = getVal('giling-status');""", """    const total = _totalGiling(kg, HARGA_GILING_PER_KG);
    totalEl.textContent = fmtRp(total);

    const status = getVal('giling-status');"""),
  ("""    const kg = parseFloat(getVal('giling-kg')) || 0;
    if(kg <= 0){
      alert('Jumlah kg wajib diisi dan tidak boleh 0.');""", """    const kg = _kgVal('giling-kg');
    if(kg <= 0){
      alert('Jumlah kg wajib diisi dan tidak boleh 0.');"""),
  ("""    const kg = parseFloat(getVal('edit-kg')) || 0;
    const totalEl = document.getElementById('edit-total');""", """    const kg = _kgVal('edit-kg');
    const totalEl = document.getElementById('edit-total');"""),
  ("""    const kg = parseFloat(getVal('edit-kg')) || 0;
    if(kg <= 0){
      alert('Jumlah kg wajib diisi dan tidak boleh 0.');""", """    const kg = _kgVal('edit-kg');
    if(kg <= 0){
      alert('Jumlah kg wajib diisi dan tidak boleh 0.');"""),

  # --- Bayar piutang: tolak kelebihan bayar, catat petugas ---
  ("""    withLoading(()=>{
      const t = semuaTransaksiGiling.find(x=>x.id === id);
      if(!t) return;

      const bayarAktual = Math.min(bayarInput, t.sisa); // tidak boleh melebihi sisa""", """    const tPiutang = semuaTransaksiGiling.find(x=>x.id === id);
    if(!tPiutang){ alert('Transaksi tidak ditemukan.'); return; }
    if(bayarInput > tPiutang.sisa){ alert('Pembayaran (' + fmtRp(bayarInput) + ') melebihi sisa piutang (' + fmtRp(tPiutang.sisa) + ').'); return; }
    withLoading(()=>{
      const t = semuaTransaksiGiling.find(x=>x.id === id);
      if(!t) return;

      const bayarAktual = Math.min(bayarInput, t.sisa);"""),
  ("""        sisaSetelah: t.sisa, total: t.total, lunas: t.sisa <= 0
      };""", """        sisaSetelah: t.sisa, total: t.total, lunas: t.sisa <= 0,
        oleh: currentUser ? currentUser.username : ''
      };"""),

  # --- POS: empty state ringkas di atas, dengan tombol ke Master Barang (tanpa ruang kosong besar) ---
  ("""      el.innerHTML = '<div style="text-align:center;padding:48px 20px;color:var(--muted);">' +
        '<div style="font-size:32px;margin-bottom:12px;">📦</div>' +
        '<div style="font-weight:700;font-size:14px;">Belum ada produk</div>' +
        '<div style="font-size:12px;margin-top:4px;">Tambah produk di menu Master Data Barang</div></div>';""",
   """      const adaBarang = masterBarang.length > 0;
      el.innerHTML = '<div class="pos-empty">' +
        '<div class="pos-empty-ic">' + (adaBarang ? '🔍' : '📦') + '</div>' +
        '<div class="pos-empty-t">' + (adaBarang ? 'Produk tidak ditemukan' : 'Belum ada produk') + '</div>' +
        '<div class="pos-empty-s">' + (adaBarang ? 'Coba kata kunci atau kategori lain.' : 'Tambahkan produk dulu di Master Data Barang.') + '</div>' +
        (!adaBarang && bolehAkses('masterbarang') ? '<button class="btn" style="margin-top:12px;" onclick="navigateTo(\\'masterbarang\\')">+ Tambah Barang</button>' : '') +
        '</div>';"""),

  # --- POS HP: lembar keranjang menciut saat kosong agar katalog tidak tertutup ---
  ("""  function renderKeranjangPOS(){
    const modeHarga = getVal('pos-mode-harga');""", """  function renderKeranjangPOS(){
    const _pr = document.querySelector('.pos-right');
    if(_pr) _pr.classList.toggle('kosong', keranjangPOS.length === 0);
    const modeHarga = getVal('pos-mode-harga');"""),

  # --- Pindah menu: gambar ulang dari data terbaru (data server tampil setelah login/sinkron) ---
  ("""        item.classList.add('active');
        bukaGrupUntukTab(item.dataset.tab);""", """        item.classList.add('active');
        try { if(window.SB && SB.renderSemua) SB.renderSemua(); } catch(e){ console.warn(e); }
        bukaGrupUntukTab(item.dataset.tab);"""),
]
