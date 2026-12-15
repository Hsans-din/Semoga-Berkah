# Perbaikan bug hasil audit — bagian 2: tanggal, supplier/utang, notifikasi, ekspor
PATCHES_JS3 = [
  # addDays: toISOString menggeser tanggal mundur 1 hari di zona waktu WIB (UTC+7)
  ("""    d.setDate(d.getDate() + days);
    return d.toISOString().slice(0,10);""",
   """    d.setDate(d.getDate() + days);
    return d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0');"""),

  # Reorder alert: nama variabel salah (semuaPembelian/daftarSupplier tidak ada)
  ("""      const supPO = semuaPembelian.find(p=>p.items&&p.items.some(it=>it.barcode===b.barcode));
      const supNama = supPO ? (daftarSupplier.find(s=>s.id===supPO.supplierId)||{}).nama : null;""",
   """      const supPO = riwayatPembelian.slice().reverse().find(p=>p.items&&p.items.some(it=>it.barcode===b.barcode));
      const supNama = supPO ? (masterSupplier.find(s=>s.id===supPO.supplierId)||{}).nama || supPO.supplierNama : null;"""),

  # Notifikasi utang supplier overdue: field yang dipakai tidak sesuai data
  ("""    if(typeof semuaPembelian !== 'undefined'){
      semuaPembelian.filter(p=>p.statusBayar!=='Lunas').forEach(p=>{
        if(!p.jatuhTempo) return;
        const sisaHari = daysBetween(TODAY_SIMULASI, p.jatuhTempo);
        if(sisaHari < 0){
          items.push({
            level:'danger', icon:'📦',
            judul: 'Utang Supplier Overdue: ' + (p.supplierNama||'—'),
            sub: fmtRp(p.sisaBayar||0) + ' — lewat ' + Math.abs(sisaHari) + ' hari',
            aksi: 'utangsupplier'
          });
        }
      });
    }""".replace('TODAY_SIMULASI', '_todaySim()'),
   """    {
      riwayatPembelian.filter(p=>p.sisa > 0).forEach(p=>{
        const jt = addDays(p.tanggal, p.jatuhTempoHari || BATAS_JATUH_TEMPO_SUPPLIER_DEFAULT);
        const sisaHari = daysBetween(_todaySim(), jt);
        if(sisaHari < 0){
          items.push({
            level:'danger', icon:'📦',
            judul: 'Utang Supplier Overdue: ' + (p.supplierNama||'—'),
            sub: fmtRp(p.sisa||0) + ' — lewat ' + Math.abs(sisaHari) + ' hari',
            aksi: 'utangsupplier'
          });
        }
      });
    }"""),

  # Ekspor utang supplier & supplier
  ("""      const utang = riwayatPembelian.filter(p=>p.statusBayar!=='Lunas');""",
   """      const utang = riwayatPembelian.filter(p=>p.sisa > 0);"""),
  ("""        utang.map(p=>[p.id, p.tanggal, p.supplierNama||'', p.total, (p.total-(p.sisa||p.total)), p.sisa||0, p.statusBayar||''])""",
   """        utang.map(p=>[p.id, p.tanggal, p.supplierNama||'', p.total, p.dibayar||0, p.sisa||0, p.status||''])"""),
  ("""        daftarSupplier.map(s=>[s.id, s.nama, s.kontak||'', s.alamat||'', s.kategori||''])""",
   """        masterSupplier.map(s=>[s.id, s.nama, s.kontak||'', s.alamat||'', s.kategori||''])"""),
  ("""      showToast('✓ Export ' + daftarSupplier.length + ' supplier');""",
   """      showToast('✓ Export ' + masterSupplier.length + ' supplier');"""),

  # Bayar utang supplier: tolak kelebihan bayar (sebelumnya dipotong diam-diam) dan catat riwayat
  ("""    if(bayar <= 0){ alert('Jumlah pembayaran wajib diisi dan tidak boleh 0.'); return; }
    withLoading(()=>{
      const p = riwayatPembelian.find(x=>x.id === id);
      if(p){
        p.dibayar = Math.min(p.dibayar + bayar, p.total);
        p.sisa = Math.max(p.total - p.dibayar, 0);
        p.status = p.sisa <= 0 ? 'Lunas' : 'Hutang';
      }""",
   """    if(bayar <= 0){ alert('Jumlah pembayaran wajib diisi dan tidak boleh 0.'); return; }
    const pCek = riwayatPembelian.find(x=>x.id === id);
    if(!pCek){ alert('Pembelian tidak ditemukan.'); return; }
    if(bayar > pCek.sisa){ alert('Pembayaran (' + fmtRp(bayar) + ') melebihi sisa utang (' + fmtRp(pCek.sisa) + ').'); return; }
    withLoading(()=>{
      const p = riwayatPembelian.find(x=>x.id === id);
      if(p){
        p.dibayar = p.dibayar + bayar;
        p.sisa = Math.max(p.total - p.dibayar, 0);
        p.status = p.sisa <= 0 ? 'Lunas' : 'Hutang';
        p.pembayaran = (p.pembayaran || []).concat([{ tanggal: _todaySim(), nominal: bayar, oleh: currentUser.username }]);
        tambahLog('Bayar Utang', 'Bayar utang ' + p.id + ' ' + fmtRp(bayar) + ' (sisa ' + fmtRp(p.sisa) + ')', p.supplierNama);
      }"""),
]
