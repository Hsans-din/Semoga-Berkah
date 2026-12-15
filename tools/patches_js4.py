# Perbaikan bug hasil audit — bagian 3: POS, diskon, split, retur, shift
PATCHES_JS4 = [
  # --- helper satuan desimal & kas shift & transaksi bersih (setelah retur) ---
  ("""  function _hitungDiskonPOS(subtotal){
    const val = parseFloat(getVal('pos-diskon-val')) || 0;
    const tipe = getVal('pos-diskon-type');
    if(val <= 0) return 0;
    if(tipe === 'persen') return Math.min(subtotal * val / 100, subtotal);
    return Math.min(val, subtotal);
  }""", r"""  /* Diskon: tipe Rupiah memakai format akuntansi ("15.000" = 15000), tipe Persen memakai angka biasa. */
  function _hitungDiskonPOS(subtotal){
    const raw = String(getVal('pos-diskon-val') || '').trim();
    const tipe = getVal('pos-diskon-type');
    if(!raw) return 0;
    if(tipe === 'persen'){
      const p = parseFloat(raw.replace(',', '.'));
      if(!(p > 0)) return 0;
      return Math.round(Math.min(subtotal * Math.min(p, 100) / 100, subtotal));
    }
    const val = parseFloat(raw.replace(/[^\d]/g, '')) || 0;
    if(val <= 0) return 0;
    return Math.min(val, subtotal);
  }

  /* Satuan yang boleh pecahan (Kg, Liter, dst.) */
  function _satuanDesimal(b){ return !!b && /^(kg|gram|liter|ml|l)$/i.test(String(b.satuan||'').trim()); }
  function _qtyBersih(b, v){
    let q = parseFloat(String(v).replace(',', '.'));
    if(isNaN(q)) return NaN;
    q = Math.round(q * 1000) / 1000;
    if(!_satuanDesimal(b)) q = Math.round(q);
    return q;
  }

  /* Transaksi POS setelah dikurangi retur (parsial maupun penuh) — dasar semua laporan penjualan */
  function _netTrx(t){
    if(!t || !t.retur) return t;
    const rmap = {};
    (t.retur.items || []).forEach(ri=>{ rmap[ri.barcode] = (rmap[ri.barcode] || 0) + (ri.qtyRetur || 0); });
    const items = [];
    (t.items || []).forEach(it=>{
      const q = Math.round((it.qty - (rmap[it.barcode] || 0)) * 1000) / 1000;
      if(q > 0) items.push(Object.assign({}, it, { qty: q, subtotal: Math.round(q * it.harga) }));
    });
    const refund = typeof t.retur.refund === 'number' ? t.retur.refund : (t.retur.totalRetur || 0);
    const total = Math.max(t.total - refund, 0);
    const subtotal = items.reduce((s,i)=>s+i.subtotal, 0);
    return Object.assign({}, t, { items: items, subtotal: subtotal, total: total, diskon: Math.max(subtotal - total, 0) });
  }
  function _posNet(){
    return semuaTransaksiPOS.map(_netTrx).filter(t=> t.total > 0 || (t.items && t.items.length > 0));
  }

  /* Kas tunai yang seharusnya ada di laci untuk satu shift: penjualan tunai (termasuk bagian tunai
     dari pembayaran Split) dikurangi uang retur yang dikembalikan tunai selama shift itu. */
  function _kasTunaiShift(shiftId){
    let masuk = 0, keluar = 0;
    semuaTransaksiPOS.forEach(t=>{
      if(t.shiftId === shiftId){
        if(t.metode === 'Tunai') masuk += t.total;
        else if(t.metode === 'Split') masuk += Math.min(t.splitTunai || 0, t.total);
      }
      if(t.retur && t.retur.shiftId === shiftId) keluar += (t.retur.refundTunai || 0);
    });
    return masuk - keluar;
  }
"""),

  # --- Kuantitas: dukung pecahan untuk satuan Kg/Liter ---
  ("""    const qtyBaru = item.qty + delta;
    if(qtyBaru <= 0){
      keranjangPOS = keranjangPOS.filter(x=>x.barcode !== barcode);""",
   """    const qtyBaru = Math.round((item.qty + delta) * 1000) / 1000;
    if(qtyBaru <= 0){
      keranjangPOS = keranjangPOS.filter(x=>x.barcode !== barcode);"""),
  ("""    const qty = parseInt(nilaiBaru, 10);
    if(isNaN(qty) || qty <= 0){
      keranjangPOS = keranjangPOS.filter(x=>x.barcode !== barcode);""",
   """    const qty = _qtyBersih(b, nilaiBaru);
    if(isNaN(qty) || qty <= 0){
      keranjangPOS = keranjangPOS.filter(x=>x.barcode !== barcode);"""),
  ("""'<input type="number" min="1" value="' + item.qty + '" class="qty-input" onchange="setQtyPOS(""",
   """'<input type="number" min="0" step="any" value="' + item.qty + '" class="qty-input" onchange="setQtyPOS("""),

  # --- Bayar POS: validasi Split, cek ulang stok, simpan rincian, kasir sebenarnya ---
  ("""      bukaConfirmModal('Belum ada shift aktif. Klik OK untuk menuju Shift Kasir, atau lanjutkan dari sana.', ()=>{
        document.querySelector('[data-tab="riwayatpos"]').click();
      });
      return;""",
   """      bukaConfirmModal('Belum ada shift aktif. Buka shift sekarang?', ()=>{ bukaModalShift(currentUser); });
      return;"""),
  ("""    const diskon = _hitungDiskonPOS(subtotal);
    const total = Math.round(subtotal - diskon);

    let diterima = 0, kembalian = 0;
    if(metode === 'Tunai'){
      diterima = getAkuntansiVal('pos-uangditerima');
      if(diterima < total){
        showToast('⚠ Uang diterima kurang dari total belanja.');
        return;
      }
      kembalian = diterima - total;
    }
""", """    // Cek ulang stok saat bayar (stok bisa berubah karena transaksi dari perangkat lain)
    const bermasalah = items.find(it=>{ const b = masterBarang.find(x=>x.barcode === it.barcode); return !b || !(it.qty > 0) || it.qty > b.stok; });
    if(bermasalah){
      showToast('⚠ Stok "' + bermasalah.nama + '" tidak cukup atau barang sudah tidak ada. Periksa keranjang.');
      renderKeranjangPOS();
      return;
    }

    const diskon = _hitungDiskonPOS(subtotal);
    const total = Math.round(subtotal - diskon);
    if(total <= 0){ showToast('⚠ Total belanja harus lebih dari 0.'); return; }

    let diterima = 0, kembalian = 0, splitTunai = 0, splitNonTunai = 0;
    if(metode === 'Tunai'){
      diterima = getAkuntansiVal('pos-uangditerima');
      if(diterima < total){
        showToast('⚠ Uang diterima kurang dari total belanja.');
        return;
      }
      kembalian = diterima - total;
    } else if(metode === 'Split'){
      const sp = _getSplitTotal();
      if(sp.nontunai > total){ showToast('⚠ Pembayaran non-tunai melebihi total belanja.'); return; }
      splitNonTunai = sp.nontunai;
      splitTunai = total - splitNonTunai;          // bagian yang harus dibayar tunai
      if(sp.tunai < splitTunai){ showToast('⚠ Pembayaran kurang ' + fmtRp(splitTunai - sp.tunai) + '.'); return; }
      diterima = sp.tunai;
      kembalian = sp.tunai - splitTunai;
    }
"""),
  ("""          b.stok = Math.max(b.stok - it.qty, 0);
        }
      });

      const noTransaksi = 'POS-' + String(posCounter).padStart(4, '0');""",
   """          b.stok = Math.round((b.stok - it.qty) * 1000) / 1000;
        }
      });

      const noTransaksi = 'POS-' + String(posCounter).padStart(4, '0');"""),
  ("""        metode: metode, uangDiterima: diterima, kembalian: kembalian,
        shiftId: shiftAktif.id, catatan: catatan,
        kasir: currentUser ? currentUser.role : '—'
      };""", """        metode: metode, uangDiterima: diterima, kembalian: kembalian,
        splitTunai: splitTunai, splitNonTunai: splitNonTunai,
        shiftId: shiftAktif.id, catatan: catatan,
        kasir: currentUser ? (currentUser.nama || currentUser.username) : '—',
        kasirUser: currentUser ? currentUser.username : ''
      };"""),
  ("""      const cashBlock = document.getElementById('pos-rc-cash-block');
      if(metode === 'Tunai'){""", """      const cashBlock = document.getElementById('pos-rc-cash-block');
      if(metode === 'Tunai' || metode === 'Split'){"""),

  # --- Retur: nilai mengikuti diskon, partial tidak menghapus seluruh omzet, kas laci ikut berkurang ---
  ("""      const qty = parseInt((document.getElementById('retur-qty-'+i)||{}).value)||0;""",
   """      const qty = parseFloat((document.getElementById('retur-qty-'+i)||{}).value)||0;""", 2),
  ("""          t.retur = {
            waktu: waktuRetur,
            alasan: alasan || 'Tidak disebutkan',
            oleh: currentUser ? currentUser.username : '—',
            items: partial.returItems,
            totalRetur: partial.totalRetur,
            isPartial
          };""", """          // Uang kembali mengikuti diskon transaksi asli (diskon dibagi proporsional)
          const rasio = t.subtotal > 0 ? (t.total / t.subtotal) : 1;
          const refund = isPartial ? Math.min(Math.round(partial.totalRetur * rasio), t.total) : t.total;
          let refundTunai = 0;
          if(t.metode === 'Tunai') refundTunai = refund;
          else if(t.metode === 'Split' && t.total > 0) refundTunai = Math.round(refund * Math.min(t.splitTunai || 0, t.total) / t.total);
          t.retur = {
            waktu: waktuRetur,
            alasan: alasan || 'Tidak disebutkan',
            oleh: currentUser ? currentUser.username : '—',
            items: partial.returItems,
            totalRetur: partial.totalRetur,
            refund: refund,
            refundTunai: refundTunai,
            shiftId: shiftAktif ? shiftAktif.id : null,
            isPartial
          };"""),
  # laporan: gunakan transaksi bersih
  ("""    const txHariIni = semuaTransaksiPOS.filter(t => t.tanggal === _todaySim() && !t.retur);
    const bulanIni = _todaySim().slice(0,7);
    const txBulanIni = semuaTransaksiPOS.filter(t => t.tanggal.slice(0,7) === bulanIni && !t.retur);""",
   """    const posBersih = _posNet();
    const txHariIni = posBersih.filter(t => t.tanggal === _todaySim());
    const bulanIni = _todaySim().slice(0,7);
    const txBulanIni = posBersih.filter(t => t.tanggal.slice(0,7) === bulanIni);"""),
  ("""    let txList = semuaTransaksiPOS.filter(t=>!t.retur);""", """    let txList = _posNet();""", 2),
  ("""semuaTransaksiPOS.filter(t=>t.tanggal===tgl&&!t.retur).reduce((s,t)=>s+t.total,0)""",
   """_posNet().filter(t=>t.tanggal===tgl).reduce((s,t)=>s+t.total,0)"""),
  ("""      list.filter(t=>!t.retur).forEach(t=>{""", """      list.map(_netTrx).filter(t=>t.items && t.items.length).forEach(t=>{"""),
  ("""    const posHariIni = (typeof semuaTransaksiPOS !== 'undefined') ? semuaTransaksiPOS.filter(p => p.tanggal === _todaySim() && !p.retur) : [];
    const posBulanIni = (typeof semuaTransaksiPOS !== 'undefined') ? semuaTransaksiPOS.filter(p => p.tanggal.slice(0,7) === bulanIni && !p.retur) : [];""",
   """    const _posB = _posNet();
    const posHariIni = _posB.filter(p => p.tanggal === _todaySim());
    const posBulanIni = _posB.filter(p => p.tanggal.slice(0,7) === bulanIni);"""),

  # --- Shift: kas laci memperhitungkan Split & retur; validasi kas fisik; cegah buka ganda ---
  (r"""re:semuaTransaksiPOS\s*\.filter\(t => t\.shiftId === shiftAktif\.id && t\.metode === 'Tunai'\)\s*\.reduce\(\(s,t\)=>s\+t\.total, 0\)""",
   "_kasTunaiShift(shiftAktif.id)", -1),
  ("""    const kasAktual = getAkuntansiVal('shift-kas-aktual-v2');
    const kasAktualRaw = String(kasAktual);
    if(!kasAktualRaw || isNaN(kasAktual)){
      alert('Isi jumlah Kas Fisik Dihitung terlebih dahulu.'); return;
    }""", """    const kasAktualEl = document.getElementById('shift-kas-aktual-v2');
    const kasAktual = getAkuntansiVal('shift-kas-aktual-v2');
    if(!kasAktualEl || !String(kasAktualEl.value).trim()){
      alert('Isi jumlah Kas Fisik Dihitung terlebih dahulu (isi 0 jika laci kosong).'); return;
    }"""),
  ("""    const modalAwal = getAkuntansiVal('shift-modal-input');

    shiftAktif = {
      id: 'SHIFT-' + String(shiftCounter).padStart(4,'0'),
      kasir: currentUser.username,""", """    const modalAwal = getAkuntansiVal('shift-modal-input');
    if(shiftAktif){
      document.getElementById('modal-buka-shift').style.display = 'none';
      showToast('Shift ' + shiftAktif.id + ' masih terbuka (kasir @' + shiftAktif.kasir + ').');
      return;
    }

    shiftAktif = {
      id: 'SHIFT-' + String(shiftCounter).padStart(4,'0'),
      kasir: currentUser.username,"""),
  ("""        infoEl.textContent = 'Belum ada shift aktif.';""",
   """        infoEl.innerHTML = 'Belum ada shift aktif. <button class="btn-tiny" onclick="bukaModalShift(currentUser)">Buka Shift</button>';"""),
  ("""    const modal = document.getElementById('modal-buka-shift');
    const sub = document.getElementById('shift-modal-sub');""", """    if(shiftAktif){ showToast('Shift ' + shiftAktif.id + ' masih terbuka (kasir @' + shiftAktif.kasir + ').'); return; }
    const modal = document.getElementById('modal-buka-shift');
    const sub = document.getElementById('shift-modal-sub');"""),
]
