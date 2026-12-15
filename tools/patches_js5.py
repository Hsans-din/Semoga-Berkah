# Perbaikan bug hasil audit — bagian 4: giling, harga berlaku, bagi hasil, dashboard, log, laporan
PATCHES_JS5 = [
  # --- menu samping: variabel chev tidak terdefinisi (akordeon error saat dibuka) ---
  ("""      if(l !== labelEl){
        l.classList.add('collapsed');
          if(chev) chev.textContent = '▸';""", """      if(l !== labelEl){
        l.classList.add('collapsed');
        const chev = l.querySelector('.nav-group-chevron');
        if(chev) chev.textContent = '▸';"""),

  # --- helper tanggal lokal ---
  ("""  function addDays(dateStr, days){""", """  function _ymd(d){
    return d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0');
  }
  function _totalGiling(kg, tarif){ return Math.round(kg * tarif); }

  function addDays(dateStr, days){"""),

  # --- Harga: tanggal berlaku dihormati & riwayat tersimpan di server (bukan baris HTML sesaat) ---
  ("""    withLoading(()=>{
      // Hanya jenis "giling" yang punya riwayat harga & tabel histori terpisah.
      if(jenis === 'giling'){
        HARGA_GILING_PER_KG = nominal;
        const tbody = document.getElementById('tabel-riwayat-giling');
        const row = document.createElement('tr');
        row.innerHTML = '<td>' + formatTanggalID(tanggal) + '</td>' +
                         '<td class="right money">' + fmtRp(nominal) + '</td>' +
                         '<td>Owner</td>';
        tbody.appendChild(row);
        updateGilingTotal();
      } else if(HARGA.hasOwnProperty(jenis)){
        HARGA[jenis] = nominal;
        // Sinkronkan ke tampilan harga otomatis di form Sekam Halus, Sekam Kasar & Beras jika sedang terbuka
        if(typeof updateShHargaDisplay === 'function') updateShHargaDisplay();
        if(typeof updateSkTotal === 'function') updateSkTotal();
        if(typeof updateBrHargaDisplay === 'function') updateBrHargaDisplay();
        const skHargaEl = document.getElementById('sk-harga-display');
        if(skHargaEl) skHargaEl.value = fmtRp(HARGA.sekam_kasar);
      }

      const confirmEl = document.getElementById('harga-confirm');
      confirmEl.style.display = 'block';
      confirmEl.textContent = '✓ Harga baru tersimpan, berlaku mulai ' + formatTanggalID(tanggal) + '.';
      setVal('harga-nominal', '');
    }, { button: btn });
  }""", """    withLoading(()=>{
      if(jenis !== 'giling' && !HARGA.hasOwnProperty(jenis)){ showToast('⚠ Jenis harga tidak dikenal.'); return; }
      jadwalHarga.push({ jenis: jenis, tanggal: tanggal, nominal: nominal, oleh: currentUser.nama || currentUser.username, dicatat: _todaySim() });
      terapkanJadwalHarga();
      renderRiwayatHarga();
      const confirmEl = document.getElementById('harga-confirm');
      confirmEl.style.display = 'block';
      confirmEl.textContent = tanggal <= _todaySim()
        ? '✓ Harga baru tersimpan dan berlaku sekarang.'
        : '✓ Harga baru dijadwalkan, berlaku mulai ' + formatTanggalID(tanggal) + '.';
      tambahLog('Harga', 'Harga ' + jenis + ' → ' + fmtRp(nominal), 'berlaku ' + tanggal);
      setVal('harga-nominal', '');
    }, { button: btn });
  }

  /* Riwayat/jadwal harga. Harga yang berlaku = entri terbaru dengan tanggal berlaku <= hari ini. */
  let jadwalHarga = []; // { jenis, tanggal, nominal, oleh, dicatat }
  function terapkanJadwalHarga(){
    const hariIni = _todaySim();
    const terbaru = {};
    jadwalHarga.forEach(j=>{
      if(!j || j.tanggal > hariIni) return;
      const k = j.jenis, cur = terbaru[k];
      if(!cur || j.tanggal > cur.tanggal || (j.tanggal === cur.tanggal && (j._o||0) >= (cur._o||0))) terbaru[k] = j;
    });
    Object.keys(terbaru).forEach(k=>{
      const n = terbaru[k].nominal;
      if(k === 'giling'){ if(HARGA_GILING_PER_KG !== n) HARGA_GILING_PER_KG = n; }
      else if(HARGA.hasOwnProperty(k) && HARGA[k] !== n){ HARGA[k] = n; }
    });
    try { if(typeof updateGilingTotal === 'function') updateGilingTotal(); } catch(e){}
    try { if(typeof updateShHargaDisplay === 'function') updateShHargaDisplay(); } catch(e){}
    try { if(typeof updateSkTotal === 'function') updateSkTotal(); } catch(e){}
    try { if(typeof updateBrHargaDisplay === 'function') updateBrHargaDisplay(); } catch(e){}
    const skHargaEl = document.getElementById('sk-harga-display');
    if(skHargaEl) skHargaEl.value = fmtRp(HARGA.sekam_kasar);
  }
  function renderRiwayatHarga(){
    const table = document.getElementById('tabel-riwayat-giling');
    if(!table) return;
    while(table.rows.length > 1) table.deleteRow(1);
    const hariIni = _todaySim();
    jadwalHarga.filter(j=>j.jenis === 'giling').slice().sort((a,b)=> a.tanggal < b.tanggal ? -1 : a.tanggal > b.tanggal ? 1 : (a._o||0)-(b._o||0)).forEach(j=>{
      const row = table.insertRow();
      row.innerHTML = '<td>' + formatTanggalID(j.tanggal) + (j.tanggal > hariIni ? ' <span class="status-tag status-partial">terjadwal</span>' : '') + '</td>' +
        '<td class="right money">' + fmtRp(j.nominal) + '</td><td>' + esc(j.oleh || '—') + '</td>';
    });
    if(table.rows.length === 1){
      const row = table.insertRow();
      row.innerHTML = '<td colspan="3" style="color:var(--muted);">Belum ada perubahan harga tercatat. Tarif saat ini: ' + fmtRp(HARGA_GILING_PER_KG) + '/kg.</td>';
    }
  }
  setInterval(()=>{ try { terapkanJadwalHarga(); } catch(e){} }, 60000);"""),

  # --- Giling: pembulatan total, simpan tarif per transaksi, kasir, cicilan tidak hilang ---
  ("""    const totalCek = kg * HARGA_GILING_PER_KG;
    const diterimaInput = getAkuntansiVal('giling-uangditerima');""", """    const totalCek = _totalGiling(kg, HARGA_GILING_PER_KG);
    const diterimaInput = getAkuntansiVal('giling-uangditerima');
    if(!getVal('giling-tanggal')){ alert('Tanggal transaksi wajib diisi.'); return; }"""),
  ("""    withLoading(()=>{
      const total = kg * HARGA_GILING_PER_KG;
      const tanggal = getVal('giling-tanggal');""", """    withLoading(()=>{
      const total = _totalGiling(kg, HARGA_GILING_PER_KG);
      const tanggal = getVal('giling-tanggal');"""),
  ("""        kg: kg, total: total, metode: metode, status: status,
        dibayar: dibayar, sisa: sisa,
        jatuhTempoHari: (status === 'Piutang' || status === 'Kurang Bayar')""", """        kg: kg, tarif: HARGA_GILING_PER_KG, total: total, metode: metode, status: status,
        dibayar: dibayar, sisa: sisa,
        kasir: currentUser ? (currentUser.nama || currentUser.username) : '—',
        jatuhTempoHari: (status === 'Piutang' || status === 'Kurang Bayar')"""),
  ("""    const total = kg * HARGA_GILING_PER_KG;
    totalEl.textContent = fmtRp(total);

    const status = getVal('edit-status');""", """    const tEdit = semuaTransaksiGiling.find(x=>x.id === getVal('edit-id'));
    const total = _totalGiling(kg, (tEdit && tEdit.tarif) || HARGA_GILING_PER_KG);
    totalEl.textContent = fmtRp(total);

    const status = getVal('edit-status');"""),
  ("""    withLoading(()=>{
      const t = semuaTransaksiGiling.find(x=>x.id === id);
      if(t){
        const total = kg * HARGA_GILING_PER_KG;
        const { dibayar, sisa } = hitungDibayarSisa(status, total, dibayarInput);""", """    const tCek = semuaTransaksiGiling.find(x=>x.id === id);
    if(!tCek){ alert('Transaksi tidak ditemukan.'); return; }
    const cicilan = riwayatPembayaran.filter(r=>r.id === id).reduce((s,r)=>s+r.bayar, 0);
    if(cicilan > 0 && status === 'Piutang'){ alert('Transaksi ini sudah menerima pembayaran cicilan (' + fmtRp(cicilan) + '). Gunakan status Kurang Bayar atau Lunas.'); return; }
    if(cicilan > 0 && status === 'Kurang Bayar' && dibayarInput < cicilan){ alert('Jumlah dibayar tidak boleh lebih kecil dari cicilan yang sudah diterima (' + fmtRp(cicilan) + ').'); return; }
    withLoading(()=>{
      const t = semuaTransaksiGiling.find(x=>x.id === id);
      if(t){
        if(!t.tarif) t.tarif = HARGA_GILING_PER_KG;   // transaksi lama: kunci tarif agar edit tidak mengubah harga
        const total = _totalGiling(kg, t.tarif);
        const { dibayar, sisa } = hitungDibayarSisa(status, total, dibayarInput);"""),
  ("""      harga: fmtRp(HARGA_GILING_PER_KG),
      total: fmtRp(t.total),
      metode: t.metode,""", """      harga: fmtRp(t.tarif || (t.kg > 0 ? Math.round(t.total / t.kg) : HARGA_GILING_PER_KG)),
      total: fmtRp(t.total),
      metode: t.metode,"""),
  # hapus transaksi giling: kembalikan stok sekam kasar otomatis & hapus catatannya
  ("""        semuaTransaksiGiling = semuaTransaksiGiling.filter(x=>x.id !== id);
        renderRiwayatTable();""", """        const sisaCicilan = riwayatPembayaran.filter(r=>r.id === id).length;
        if(sisaCicilan > 0){
          showToast('⚠ Transaksi ini punya riwayat pembayaran cicilan; tidak bisa dihapus.');
          return;
        }
        // Batalkan efek otomatis ke stok sekam kasar (mode otomatis mencatat "dari giling <id>")
        const logOto = sekamKasarLog.filter(l=>l.tipe === 'Masuk (otomatis)' && typeof l.ket === 'string' && l.ket.endsWith('dari giling ' + id));
        logOto.forEach(l=>{
          stokSekamKasar = Math.max(Math.round((stokSekamKasar - l.kg) * 100) / 100, 0);
          const produkSK = masterBarang.find(b=>(b.kategori||'').toLowerCase().includes('sekam') && (b.nama||'').toLowerCase().includes('kasar'));
          if(produkSK) produkSK.stok = Math.max(Math.round((produkSK.stok - l.kg) * 100) / 100, 0);
        });
        sekamKasarLog = sekamKasarLog.filter(l=>logOto.indexOf(l) < 0);
        semuaTransaksiGiling = semuaTransaksiGiling.filter(x=>x.id !== id);
        tambahLog('Hapus Giling', 'Transaksi ' + id + ' dihapus (' + t.nama + ')', fmtRp(t.total));
        renderRiwayatTable();"""),

  # --- Bagi hasil: tidak lagi menulis ke Pengeluaran sebagai efek samping tampilan ---
  ("""    // ── Auto-sync ke Pengeluaran Operasional ──
    // Upsert per tanggal: satu baris "Gaji & Honor – Bagi Hasil Karyawan" per hari dalam periode
    Object.keys(revenueByDate).sort().forEach(tgl=>{
      const poolHariItu = Math.round(revenueByDate[tgl] * (persen / 100));
      if(poolHariItu <= 0) return;
      const idBH = 'BH-' + tgl;
      const existing = semuaPengeluaran.find(p=>p.id === idBH);
      if(existing){
        existing.nominal = poolHariItu; // update kalau angkanya berubah
      } else {
        semuaPengeluaran.push({
          id: idBH, tanggal: tgl,
          kategori: 'Gaji & Honor',
          keterangan: 'Bagi Hasil Karyawan (' + persen + '% dari Jasa Giling)',
          nominal: poolHariItu, catatan: 'Otomatis dari modul Bagi Hasil',
          dicatatOleh: 'Sistem'
        });
      }
    });
    if(typeof renderPengeluaran === 'function') renderPengeluaran();
    hitungDashboardStats();
""", """    // Catatan: baris "Bagi Hasil" di Pengeluaran disinkronkan terpisah (_sinkronBHPengeluaran) dan
    // tidak bergantung pada rentang tanggal / basis yang sedang dipilih di layar ini.
    _sinkronBHPengeluaran();
    if(typeof renderPengeluaran === 'function') renderPengeluaran();
    hitungDashboardStats();
"""),
  ("""  function hitungBagiHasil(){""", """  /* Sinkron satu baris pengeluaran "BH-<tanggal>" per hari berdasarkan omzet Jasa Giling.
     - Hanya Owner (satu-satunya yang boleh membaca persentase dan menulis pengeluaran).
     - Persen disimpan di baris itu sendiri: mengubah persentase TIDAK menulis ulang hari-hari lampau.
     - Baris hari yang omzetnya sudah nol (transaksi dihapus/diedit) ikut dibersihkan. */
  let _bhBusy = false;
  function _sinkronBHPengeluaran(){
    if(_bhBusy || !currentUser || currentUser.role !== 'Owner') return false;
    _bhBusy = true;
    try {
      const rev = {};
      semuaTransaksiGiling.forEach(t=>{ rev[t.tanggal] = (rev[t.tanggal] || 0) + t.total; });
      let berubah = false;
      Object.keys(rev).forEach(tgl=>{
        const idBH = 'BH-' + tgl;
        const ada = semuaPengeluaran.find(p=>p.id === idBH);
        const persen = ada && typeof ada.persen === 'number' ? ada.persen : BAGI_HASIL_PERSEN;
        const nominal = Math.round(rev[tgl] * persen / 100);
        if(nominal <= 0) return;
        if(ada){
          if(ada.nominal !== nominal){ ada.nominal = nominal; berubah = true; }
          if(typeof ada.persen !== 'number'){ ada.persen = persen; berubah = true; }
        } else {
          semuaPengeluaran.push({
            id: idBH, tanggal: tgl, kategori: 'Gaji & Honor',
            keterangan: 'Bagi Hasil Karyawan (' + persen + '% dari Jasa Giling)',
            nominal: nominal, persen: persen, catatan: 'Otomatis dari modul Bagi Hasil', dicatatOleh: 'Sistem'
          });
          berubah = true;
        }
      });
      const sebelum = semuaPengeluaran.length;
      semuaPengeluaran = semuaPengeluaran.filter(p=>!(typeof p.id === 'string' && p.id.indexOf('BH-') === 0 && Math.round((rev[p.tanggal] || 0) * (typeof p.persen === 'number' ? p.persen : BAGI_HASIL_PERSEN) / 100) <= 0));
      if(semuaPengeluaran.length !== sebelum) berubah = true;
      return berubah;
    } finally { _bhBusy = false; }
  }

  function hitungBagiHasil(){"""),
  ("""      const d = new Date(TODAY_SIMULASI + 'T00:00:00');
      const awalBulan = new Date(d.getFullYear(), d.getMonth(), 1);
      dariEl.value = awalBulan.toISOString().slice(0,10);""".replace('TODAY_SIMULASI','_todaySim()'),
   """      const d = new Date(_todaySim() + 'T00:00:00');
      const awalBulan = new Date(d.getFullYear(), d.getMonth(), 1);
      dariEl.value = _ymd(awalBulan);"""),

  # --- Dashboard: laba bersih memperhitungkan HPP barang POS (margin), diskon & retur ---
  ("""  function hitungDashboardStats(){
    const persen = BAGI_HASIL_PERSEN;
""", """  function hitungDashboardStats(){
    if(currentUser && currentUser.role === 'Owner' && !_bhBusy) _sinkronBHPengeluaran();
    const persen = BAGI_HASIL_PERSEN;
"""),
  ("""    function hitungMarginPOS(list){
      return list.reduce((s,p)=>{
        const marginTrx = p.items.reduce((si,it)=>{
          const b = (typeof masterBarang !== 'undefined') ? masterBarang.find(x=>x.barcode === it.barcode) : null;
          const hpp = b ? b.hpp : 0;
          return si + (it.subtotal - (hpp * it.qty));
        }, 0);
        return s + marginTrx;
      }, 0);
    }
""", """    function hitungMarginPOS(list){
      // margin = uang yang benar-benar diterima (setelah diskon & retur) − HPP barang yang terjual
      return list.reduce((s,p)=>{
        const hppTrx = p.items.reduce((si,it)=>{
          const b = (typeof masterBarang !== 'undefined') ? masterBarang.find(x=>x.barcode === it.barcode) : null;
          const hpp = typeof it.hpp === 'number' ? it.hpp : (b ? b.hpp : 0);
          return si + hpp * it.qty;
        }, 0);
        return s + (p.total - hppTrx);
      }, 0);
    }
"""),
  ("""    const posPendapatanBulan = hitungPendapatanPOS(posBulanIni);
""", """    const posPendapatanBulan = hitungPendapatanPOS(posBulanIni);
    const posMarginBulan = hitungMarginPOS(posBulanIni);
"""),
  ("""      const labaBersihHari  = totalPendapatanHari - pgHari;
      const labaBersihBulan = (pendapatanBulan + posPendapatanBulan) - pgBulan;""", """      const labaBersihHari  = pendapatanHari + posMarginHari - pgHari;
      const labaBersihBulan = pendapatanBulan + posMarginBulan - pgBulan;"""),
  ("""'Laba Bersih = Total Pendapatan − Pengeluaran Ops (termasuk Bagi Hasil karyawan yang otomatis tercatat). Margin POS = Harga Jual − HPP per barang.'""",
   """'Laba Bersih = Pendapatan Jasa Giling + Margin POS − Pengeluaran Ops (termasuk Bagi Hasil karyawan yang otomatis tercatat). Margin POS = uang diterima (setelah diskon & retur) − HPP barang.'"""),
  # simpan HPP saat jual agar margin lama tidak berubah ketika HPP barang berubah
  ("""      return { barcode: item.barcode, nama: item.nama, qty: item.qty, harga: harga, subtotal: sub };""",
   """      return { barcode: item.barcode, nama: item.nama, qty: item.qty, harga: harga, subtotal: sub, hpp: b ? (b.hpp || 0) : 0 };"""),

  # --- Arus kas harian: tanggal lokal & penjualan POS bersih ---
  ("""      const d = new Date();
      d.setDate(d.getDate()-i);
      hari.push(d.toISOString().slice(0,10));""", """      const d = new Date();
      d.setDate(d.getDate()-i);
      hari.push(_ymd(d));"""),

  # --- Log stok: tampilkan yang TERBARU & stok sesudah 0 tidak jadi "—" ---
  ("""    list.slice(0,200).forEach(l=>{
      const delta = l.jumlah || l.delta || 0;""", """    list.slice().reverse().slice(0,200).forEach(l=>{
      const delta = l.jumlah || l.delta || 0;"""),
  ("""'<td class="right num">'+(l.stokSesudah||'—')+'</td>'+""", """'<td class="right num">'+(l.stokSesudah == null ? '—' : l.stokSesudah)+'</td>'+"""),

  # --- Riwayat POS: filter metode bayar sebelumnya tidak dipakai ---
  ("""      if(cari && !t.id.toLowerCase().includes(cari)) return false;
      return true;
    });
    hasil = hasil.slice().reverse();""", """      if(cari && !t.id.toLowerCase().includes(cari)) return false;
      const fm = getVal('rp-metode');
      if(fm && t.metode !== fm) return false;
      return true;
    });
    hasil = hasil.slice().reverse();"""),
  ("""    setVal('rp-cari', '');
    renderRiwayatPOS();""", """    setVal('rp-cari', '');
    setVal('rp-metode', '');
    renderRiwayatPOS();"""),
  ("""<option>Tunai</option><option>Transfer</option><option>QRIS</option><option>E-Wallet</option>
            </select>
          </div>
        </div>
        <div class="btn-row" style="margin-bottom:14px;"><button class="btn secondary" onclick="resetFilterRiwayatPOS()">""",
   """<option>Tunai</option><option>Transfer</option><option>QRIS</option><option>E-Wallet</option><option>Split</option>
            </select>
          </div>
        </div>
        <div class="btn-row" style="margin-bottom:14px;"><button class="btn secondary" onclick="resetFilterRiwayatPOS()">"""),

  # --- Hold: jumlah item pada log dihitung sebelum keranjang dikosongkan ---
  ("""    keranjangPOS = [];
    setVal('pos-diskon-val',''); setVal('pos-note','');
    renderKeranjangPOS();
    renderHoldList();
    tambahLog('Hold','Keranjang ditahan: '+label, keranjangPOS.length+' item');""", """    const jumlahItemHold = keranjangPOS.length;
    keranjangPOS = [];
    setVal('pos-diskon-val',''); setVal('pos-note','');
    renderKeranjangPOS();
    renderHoldList();
    tambahLog('Hold','Keranjang ditahan: '+label, jumlahItemHold+' item');"""),
  # tabel riwayat harga bawaan (data contoh) dikosongkan; diisi dari server
  ("""          <tr><td>1 Jul 2026</td><td class="right money">Rp1.100</td><td>Owner</td></tr>
          <tr><td>1 Agu 2026</td><td class="right money">Rp1.200</td><td>Owner</td></tr>
""", ""),
]
