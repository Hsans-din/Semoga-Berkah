# Perbaikan bug hasil audit — bagian 1: helper, stok opname, pembelian, supplier
PATCHES_JS2 = [
  # --- helper keamanan & angka (cleanText HARUS identik dengan versi server) ---
  ("""  function getAkuntansiVal(id){
    const el = document.getElementById(id);
    if(!el) return 0;
    return parseFloat(el.value.replace(/[^\\d]/g,'')) || 0;
  }
""", r"""  function getAkuntansiVal(id){
    const el = document.getElementById(id);
    if(!el) return 0;
    return parseFloat(String(el.value).replace(/[^\d]/g,'')) || 0;
  }

  /* Normalisasi teks — identik dengan cleanText di server (src/worker.js). Membuang karakter yang
     bisa dipakai menyuntik HTML/JS (termasuk entitas &#..; yang bisa lolos dari atribut onclick). */
  function cleanText(s){
    return String(s == null ? '' : s)
      .replace(/[<>]/g, '')
      .replace(/&(?=[#A-Za-z0-9])/g, '＆')
      .replace(/'/g, '’')
      .replace(/"/g, '”')
      .replace(/`/g, '‘')
      .replace(/\\/g, '/');
  }
  function sanitizeDeep(v, depth){
    depth = depth || 0;
    if(depth > 12) return null;
    if(typeof v === 'string') return cleanText(v);
    if(Array.isArray(v)) return v.map(x=>sanitizeDeep(x, depth+1));
    if(v && typeof v === 'object'){
      const o = {};
      Object.keys(v).forEach(k=>{
        if(k === '__proto__' || k === 'constructor' || k === 'prototype') return;
        o[cleanText(k)] = sanitizeDeep(v[k], depth+1);
      });
      return o;
    }
    if(typeof v === 'number' && !isFinite(v)) return 0;
    return v;
  }
  function esc(s){
    return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
  }
  // Semua teks yang diketik dibersihkan SEBELUM tombol/handler membacanya (fase capture),
  // kecuali kolom password. Hasil impor Excel dibersihkan lewat pembungkus sheet_to_json.
  (function(){
    function bersihkanInput(){
      document.querySelectorAll('input[type="text"], input:not([type]), input[type="search"], textarea').forEach(el=>{
        if(el.closest('#login-screen')) return;
        const v = el.value;
        if(typeof v === 'string' && /[<>`'"\\]|&(?=[#A-Za-z0-9])/.test(v)) el.value = cleanText(v);
      });
    }
    ['click','keydown','change','submit'].forEach(ev=>document.addEventListener(ev, bersihkanInput, true));
    if(typeof XLSX !== 'undefined' && XLSX.utils && XLSX.utils.sheet_to_json){
      const asli = XLSX.utils.sheet_to_json;
      XLSX.utils.sheet_to_json = function(){ return sanitizeDeep(asli.apply(this, arguments)); };
    }
  })();
"""),

  # --- Stok Opname: atribut HTML rusak (tanda kutip \" di dalam atribut) ---
  ("""          'oninput="updateSelisihOpname(\\"' + b.barcode + '\\") " ' +
          'onfocus="this.select();this.style.borderColor=\\"var(--accent)\\"" ' +
          'onblur="this.style.borderColor=\\"var(--line)\\""></td>' +""",
   """          'oninput="updateSelisihOpname(this.dataset.barcode)" ' +
          'onfocus="this.select();this.style.borderColor=\\'var(--accent)\\'" ' +
          'onblur="this.style.borderColor=\\'var(--line)\\'"></td>' +"""),

  # --- Simpan Opname: struktur fungsi rusak (kepala loop hilang, variabel tak terdefinisi) ---
  ("""        withLoading(()=>{
            if(b){
              _logStok(b.barcode, p.stokFisik - b.stok, 'Opname', 'Stok fisik: ' + p.stokFisik + ', sistem: ' + b.stok);
              b.stok = p.stokFisik;
            }
          perubahan.forEach(p=>{
            const b = masterBarang.find(x=>x.barcode === p.barcode);
            if(b) b.stok = p.stokFisik;
            totalSelisihNilai += p.selisih * p.hpp;
            if(p.selisih < 0) kurang++; else lebih++;
          });""",
   """        withLoading(()=>{
          let totalSelisihNilai = 0, kurang = 0, lebih = 0;
          perubahan.forEach(p=>{
            const b = masterBarang.find(x=>x.barcode === p.barcode);
            if(!b) return;
            // selisih dihitung ulang terhadap stok saat ini (bisa berubah sejak layar dibuka)
            const selisih = p.stokFisik - b.stok;
            if(selisih === 0) return;
            _logStok(b.barcode, selisih, 'Opname', 'Stok fisik: ' + p.stokFisik + ', sistem: ' + b.stok);
            p.stokSistem = b.stok; p.selisih = selisih;
            b.stok = p.stokFisik;
            totalSelisihNilai += selisih * p.hpp;
            if(selisih < 0) kurang++; else lebih++;
          });"""),

  # --- Pembelian: blok yatim (variabel b/it tak ada) membuat simpan pembelian selalu gagal ---
  ("""      const total = items.reduce((s,it)=>s+it.subtotal, 0);

        if(b){
          _logStok(b.barcode, it.qty, 'Pembelian', 'PO dari ' + (keranjangPembelian[0]?.supplier||'supplier'));
          b.stok += it.qty;
          b.hpp = it.hargaBeli;
        }
      items.forEach(it=>{
        const b = masterBarang.find(x=>x.barcode === it.barcode);
        if(b){ b.stok += it.qty; b.hpp = it.hargaBeli; }
      });
""", """      const total = items.reduce((s,it)=>s+it.subtotal, 0);

      items.forEach(it=>{
        const b = masterBarang.find(x=>x.barcode === it.barcode);
        if(b){
          _logStok(b.barcode, it.qty, 'Pembelian', 'PO dari ' + supplier.nama);
          b.stok += it.qty;
          b.hpp = it.hargaBeli;
        }
      });
"""),
  ("""    const jatuhTempoHari = status === 'Hutang' ? (parseInt(getVal('pb-jatuhtempo-hari'), 10) || BATAS_JATUH_TEMPO_SUPPLIER_DEFAULT) : 0;
""", """    const jatuhTempoHari = status === 'Hutang' ? (parseInt(getVal('pb-jatuhtempo-hari'), 10) || BATAS_JATUH_TEMPO_SUPPLIER_DEFAULT) : 0;
    if(!tanggal){ alert('Tanggal pembelian wajib diisi.'); return; }
    if(keranjangPembelian.some(it=>!(it.qty > 0) || !(it.hargaBeli > 0))){ alert('Jumlah dan harga beli setiap barang harus lebih dari 0.'); return; }
"""),
  # input harga beli: jangan render ulang tiap ketikan (fokus hilang)
  ("""    item.hargaBeli = parseFloat(String(nilai).replace(/[^\\d]/g,'')) || 0;
    renderKeranjangPembelian();
  }""", """    item.hargaBeli = parseFloat(String(nilai).replace(/[^\\d]/g,'')) || 0;
    let total = 0;
    keranjangPembelian.forEach(i=>{ total += i.qty * i.hargaBeli; });
    const totEl = document.getElementById('pb-total-display');
    if(totEl) totEl.textContent = fmtRp(total);
    const a = document.activeElement;
    const row = a && a.closest ? a.closest('tr') : null;
    const sel = row ? row.querySelector('td.money') : null;
    if(sel) sel.textContent = fmtRp(item.qty * item.hargaBeli);
  }"""),
]
