SYNC_JS = r"""
  /* ================================================================
     LAPISAN SERVER — login, sesi, dan sinkronisasi data ke Cloudflare D1
     Semua data aplikasi disimpan di database server; browser hanya menyimpan cookie sesi.
  ================================================================ */
  const SB = (function(){
    const COLLS = {
      masterBarang:        [()=>masterBarang,        v=>{masterBarang=v;},        'asc'],
      stokLog:             [()=>stokLog,             v=>{stokLog=v;},             'asc'],
      semuaTransaksiPOS:   [()=>semuaTransaksiPOS,   v=>{semuaTransaksiPOS=v;},   'asc'],
      holdList:            [()=>holdList,            v=>{holdList=v;},            'asc'],
      riwayatShift:        [()=>riwayatShift,        v=>{riwayatShift=v;},        'asc'],
      riwayatOpname:       [()=>riwayatOpname,       v=>{riwayatOpname=v;},       'asc'],
      masterSupplier:      [()=>masterSupplier,      v=>{masterSupplier=v;},      'asc'],
      riwayatPembelian:    [()=>riwayatPembelian,    v=>{riwayatPembelian=v;},    'asc'],
      semuaTransaksiGiling:[()=>semuaTransaksiGiling,v=>{semuaTransaksiGiling=v;},'asc'],
      riwayatPembayaran:   [()=>riwayatPembayaran,   v=>{riwayatPembayaran=v;},   'asc'],
      antrianGiling:       [()=>antrianGiling,       v=>{antrianGiling=v;},       'asc'],
      karyawanPerHari:     [()=>karyawanPerHari,     v=>{karyawanPerHari=v;},     'asc'],
      semuaPengeluaran:    [()=>semuaPengeluaran,    v=>{semuaPengeluaran=v;},    'asc'],
      sekamHalusLog:       [()=>sekamHalusLog,       v=>{sekamHalusLog=v;},       'asc'],
      sekamKasarLog:       [()=>sekamKasarLog,       v=>{sekamKasarLog=v;},       'asc'],
      berasLog:            [()=>berasLog,            v=>{berasLog=v;},            'asc'],
      jadwalHarga:         [()=>jadwalHarga,         v=>{jadwalHarga=v;},         'asc'],
      logAktivitas:        [()=>logAktivitas,        v=>{logAktivitas=v;},        'desc']
    };
    const KV = {
      permissionMatrix:    [()=>permissionMatrix,    v=>{ if(v && typeof v==='object') permissionMatrix=v; }],
      HARGA:               [()=>HARGA,               v=>{HARGA=v;}],
      HARGA_GILING_PER_KG: [()=>HARGA_GILING_PER_KG, v=>{HARGA_GILING_PER_KG=v;}],
      BAGI_HASIL_PERSEN:   [()=>BAGI_HASIL_PERSEN,   v=>{BAGI_HASIL_PERSEN=v;}],
      JATUH_TEMPO_HARI:    [()=>JATUH_TEMPO_HARI,    v=>{JATUH_TEMPO_HARI=v;}],
      BATAS_MENIPIS_BERAS: [()=>BATAS_MENIPIS_BERAS, v=>{BATAS_MENIPIS_BERAS=v;}],
      stokBeras:           [()=>stokBeras,           v=>{stokBeras=v;}],
      hargaPokokSekamHalus:[()=>hargaPokokSekamHalus,v=>{hargaPokokSekamHalus=v;}],
      stokSekamHalus:      [()=>stokSekamHalus,      v=>{stokSekamHalus=v;}],
      stokSekamKasar:      [()=>stokSekamKasar,      v=>{stokSekamKasar=v;}],
      skMode:              [()=>skMode,              v=>{skMode=v;}],
      skRasio:             [()=>skRasio,             v=>{skRasio=v;}],
      namaKaryawanKanonis: [()=>namaKaryawanKanonis, v=>{namaKaryawanKanonis=v||{};}],
      karyawanNamaSet:     [()=>Array.from(karyawanNamaSet), v=>{karyawanNamaSet=new Set(v||[]);}],
      gilingNamaSet:       [()=>Array.from(gilingNamaSet),   v=>{gilingNamaSet=new Set(v||[]);}],
      masterKategori:      [()=>masterKategori,      v=>{masterKategori=v;}],
      masterSatuan:        [()=>masterSatuan,        v=>{masterSatuan=v;}],
      shiftAktif:          [()=>shiftAktif,          v=>{shiftAktif=v;}],
      posCounter:          [()=>posCounter,          v=>{posCounter=v;}],
      antrianCounter:      [()=>antrianCounter,      v=>{antrianCounter=v;}],
      shiftCounter:        [()=>shiftCounter,        v=>{shiftCounter=v;}],
      supplierCounter:     [()=>supplierCounter,     v=>{supplierCounter=v;}],
      pembelianCounter:    [()=>pembelianCounter,    v=>{pembelianCounter=v;}],
      gilingCounter:       [()=>gilingCounter,       v=>{gilingCounter=v;}],
      pgCounter:           [()=>pgCounter,           v=>{pgCounter=v;}],
      holdCounter:         [()=>holdCounter,         v=>{holdCounter=v;}]
    };
    // BAGI_HASIL_BASIS & hargaPokokBeras dibaca/ditulis lewat getter yang aman jika variabelnya ada

    // Salinan peta izin server (server tetap memeriksa ulang; ini hanya mencegah permintaan yang pasti ditolak)
    const TULIS_COLL = {
      masterBarang:['masterbarang','pos','riwayatpos','opname','pembelian','giling','riwayat'],
      stokLog:['masterbarang','pos','riwayatpos','opname','pembelian','giling','riwayat'],
      semuaTransaksiPOS:['pos','riwayatpos'], holdList:['pos'], riwayatShift:['pos','riwayatpos'],
      riwayatOpname:['opname'], masterSupplier:['supplier'], riwayatPembelian:['pembelian','utangsupplier'],
      riwayatBayarUtang:['utangsupplier'], semuaTransaksiGiling:['giling','riwayat','piutang'],
      riwayatPembayaran:['piutang'], antrianGiling:['giling'], karyawanPerHari:['bagihasil'],
      semuaPengeluaran:['pengeluaran'], sekamHalusLog:['sekamhalus'], sekamKasarLog:['sekamkasar','giling','riwayat'],
      berasLog:['beras'], jadwalHarga:['harga'], logAktivitas:['*']
    };
    const TULIS_KV = {
      permissionMatrix:['OWNER'], HARGA:['harga'], HARGA_GILING_PER_KG:['harga'], BAGI_HASIL_PERSEN:['harga'],
      BAGI_HASIL_BASIS:['bagihasil','harga'], JATUH_TEMPO_HARI:['piutang'], BATAS_MENIPIS_BERAS:['beras'],
      stokBeras:['beras'], hargaPokokBeras:['beras'], stokSekamHalus:['sekamhalus'], hargaPokokSekamHalus:['sekamhalus'],
      stokSekamKasar:['sekamkasar','giling','riwayat'], skMode:['sekamkasar'], skRasio:['sekamkasar'],
      namaKaryawanKanonis:['bagihasil'], karyawanNamaSet:['bagihasil'], gilingNamaSet:['giling','riwayat'],
      masterKategori:['masterbarang'], masterSatuan:['masterbarang'], shiftAktif:['pos','riwayatpos'],
      posCounter:['*'], antrianCounter:['*'], shiftCounter:['*'], supplierCounter:['*'],
      pembelianCounter:['*'], gilingCounter:['*'], pgCounter:['*'], holdCounter:['*']
    };
    function bolehTulis(coll, uid){
      if(!currentUser) return false;
      if(currentUser.role === 'Owner') return true;
      const perms = coll === '_kv' ? (TULIS_KV[uid] || ['OWNER']) : TULIS_COLL[coll];
      if(!perms) return false;
      if(perms.indexOf('*') >= 0) return true;
      if(perms.indexOf('OWNER') >= 0) return false;
      return perms.some(p=>p !== 'harga' && p !== 'user' && bolehAkses(p));
    }

    let snap = {};            // 'coll|uid' -> { s: json, ver }
    let maxSeq = 0;
    let pushing = false, again = false, timer = null, retryTimer = null, pollTimer = null;
    let aktif = false;        // true setelah login berhasil
    let pendingRefresh = false;
    let oCounter = 0;

    function newUid(){
      const a = new Uint8Array(9); crypto.getRandomValues(a);
      return Array.from(a, b=>b.toString(36).padStart(2,'0')).join('').slice(0,14);
    }
    function nextO(){ oCounter = (oCounter + 1) % 1000; return Date.now() + oCounter/1000; }

    // Token sesi cadangan: dipakai bila cookie diblokir (aplikasi dibuka di dalam halaman GitHub Pages)
    function tokenSimpan(v){
      try {
        if(v === undefined) return sessionStorage.getItem('sb_tok') || localStorage.getItem('sb_tok') || '';
        if(v){ localStorage.setItem('sb_tok', v); } else { localStorage.removeItem('sb_tok'); sessionStorage.removeItem('sb_tok'); }
      } catch(e){ return ''; }
    }
    async function api(path, opt){
      opt = opt || {};
      const init = { method: opt.method || 'GET', credentials: 'same-origin', headers: { 'X-SB-Request':'1' } };
      const tok = tokenSimpan();
      if(tok) init.headers['Authorization'] = 'Bearer ' + tok;
      if(opt.body !== undefined){ init.headers['Content-Type']='application/json'; init.body = JSON.stringify(opt.body); }
      let res;
      try { res = await fetch(path, init); }
      catch(e){ const er = new Error('Tidak bisa terhubung ke server.'); er.network = true; throw er; }
      let body = null;
      try { body = await res.json(); } catch(e){ body = null; }
      return { status: res.status, ok: res.ok, body: body || {} };
    }

    // ---------- status indikator ----------
    let chip = null;
    function setStatus(kind, text){
      if(!chip){
        chip = document.createElement('div');
        chip.id = 'sync-status';
        chip.setAttribute('role','status');
        chip.style.cssText = 'position:fixed;left:12px;bottom:max(12px, env(safe-area-inset-bottom));z-index:7000;padding:5px 11px;border-radius:100px;font-size:11.5px;font-weight:700;background:var(--surface);border:1px solid var(--line);box-shadow:var(--shadow);pointer-events:none;display:none;';
        document.body.appendChild(chip);
      }
      if(!aktif){ chip.style.display='none'; return; }
      clearTimeout(setStatus._t);
      chip.style.display = 'block'; chip.style.opacity = '1'; chip.style.transition = 'opacity .4s';
      if(kind === 'ok') setStatus._t = setTimeout(()=>{ chip.style.opacity = '0'; setTimeout(()=>{ if(chip.style.opacity==='0') chip.style.display='none'; }, 450); }, 2200);
      const warna = { ok:'var(--green)', saving:'var(--muted)', error:'var(--red)' }[kind] || 'var(--muted)';
      chip.style.color = warna;
      chip.textContent = text;
    }

    // ---------- metadata record ----------
    function ensureMeta(coll, arr, mode){
      const baru = [];
      for(const r of arr){
        if(!r || typeof r !== 'object') continue;
        if(!r._uid || typeof r._o !== 'number') baru.push(r);
      }
      if(!baru.length) return;
      const n = baru.length;
      baru.forEach((r, i)=>{
        if(!r._uid) r._uid = newUid();
        if(typeof r._o !== 'number'){
          const o = nextO();
          r._o = mode === 'desc' ? o + (n - 1 - i) * 0.0001 : o + i * 0.0001;
        }
      });
    }
    function urut(arr, mode){
      arr.sort((a,b)=>{
        const d = (a._o||0) - (b._o||0);
        if(d) return mode === 'desc' ? -d : d;
        return String(a._uid).localeCompare(String(b._uid));
      });
    }

    // ---------- diff lokal vs snapshot ----------
    function diff(){
      const ops = [], cur = {};
      for(const coll in COLLS){
        const arr = COLLS[coll][0]();
        ensureMeta(coll, arr, COLLS[coll][2]);
        for(const r of arr){
          if(!r || typeof r !== 'object') continue;
          const key = coll + '|' + r._uid;
          const s = JSON.stringify(r);
          cur[key] = 1;
          const sn = snap[key];
          if(!sn || sn.s !== s) ops.push({ coll, uid:r._uid, data:r, base: sn ? sn.ver : 0, _s:s, _k:key });
        }
      }
      for(const k in KV){
        let val; try { val = KV[k][0](); } catch(e){ continue; }
        const s = JSON.stringify({ v: val === undefined ? null : val });
        const key = '_kv|' + k; cur[key] = 1;
        const sn = snap[key];
        if(!sn || sn.s !== s) ops.push({ coll:'_kv', uid:k, data:{ v: val === undefined ? null : val }, base: sn ? sn.ver : 0, _s:s, _k:key });
      }
      for(const key in snap){
        if(cur[key]) continue;
        const i = key.indexOf('|');
        ops.push({ coll:key.slice(0,i), uid:key.slice(i+1), del:true, base:snap[key].ver, _k:key });
      }
      // Perubahan pada data yang tidak boleh ditulis role ini tetap lokal (tidak dikirim, tidak diulang)
      return ops.filter(o=>{
        if(bolehTulis(o.coll, o.uid)) return true;
        if(o.del) delete snap[o._k];
        else snap[o._k] = { s:o._s, ver: snap[o._k] ? snap[o._k].ver : 0 };
        return false;
      });
    }

    // ---------- penggabungan 3 arah saat dua perangkat mengubah record yang sama ----------
    const DELTA_FIELDS = { stok:1 };            // angka stok digabung sebagai selisih, bukan ditimpa
    const DELTA_KV = { stokBeras:1, stokSekamHalus:1, stokSekamKasar:1 };
    function samaJson(a, b){ return JSON.stringify(a) === JSON.stringify(b); }
    function merge3(base, lokal, server){
      if(!base || typeof base !== 'object' || typeof lokal !== 'object' || typeof server !== 'object') return server;
      const out = {};
      const keys = new Set([...Object.keys(server), ...Object.keys(lokal), ...Object.keys(base)]);
      keys.forEach(k=>{
        const b = base[k], l = lokal[k], sv = server[k];
        if(samaJson(l, b)) { if(sv !== undefined) out[k] = sv; }
        else if(samaJson(sv, b)) { if(l !== undefined) out[k] = l; }
        else if(DELTA_FIELDS[k] && typeof b === 'number' && typeof l === 'number' && typeof sv === 'number'){
          out[k] = Math.round((sv + (l - b)) * 1000) / 1000;
        } else if(Array.isArray(l) && Array.isArray(sv) && Array.isArray(b)){
          // array (mis. daftar pembayaran): gabungkan elemen baru dari kedua sisi
          const kunci = x=>JSON.stringify(x);
          const ada = new Set(sv.map(kunci));
          out[k] = sv.concat(l.filter(x=>!ada.has(kunci(x)) && !b.some(y=>kunci(y)===kunci(x))));
        } else {
          out[k] = sv; // sama-sama diubah: versi server menang
        }
      });
      return out;
    }

    // ---------- nomor urut (POS-0001 dst.) agar tidak bentrok antar perangkat ----------
    const IDSPEC = [
      ['semuaTransaksiPOS','posCounter','POS-'],
      ['riwayatPembelian','pembelianCounter','PB-'],
      ['masterSupplier','supplierCounter','SUP-'],
      ['semuaTransaksiGiling','gilingCounter','GL-'],
      ['semuaPengeluaran','pgCounter','PG-'],
      ['riwayatShift','shiftCounter','SHIFT-']
    ];
    function reconcileIds(){
      IDSPEC.forEach(([coll, cname, prefix])=>{
        const arr = COLLS[coll][0]();
        const re = new RegExp('^' + prefix.replace(/[-]/g,'\\-') + '(\\d+)$');
        let max = 0;
        const dikenal = new Map();
        arr.forEach(r=>{
          const m = r && typeof r.id === 'string' ? re.exec(r.id) : null;
          if(m) max = Math.max(max, parseInt(m[1], 10));
          if(r && r._uid && snap[coll + '|' + r._uid]) dikenal.set(r.id, r);
        });
        let counter = Number(KV[cname][0]()) || 1;
        if(counter <= max) counter = max + 1;
        arr.forEach(r=>{
          if(!r || !r._uid || snap[coll + '|' + r._uid]) return;
          const lain = dikenal.get(r.id);
          if(lain && lain !== r){
            r.id = prefix + String(counter).padStart(4, '0');
            counter++;
          }
          dikenal.set(r.id, r);
        });
        if(counter !== Number(KV[cname][0]())) KV[cname][1](counter);
      });
    }

    // ---------- menerapkan data dari server ke variabel aplikasi ----------
    function terapkan(items, paksa){
      const perubahan = [];
      const perColl = {};
      for(const it of items){
        const key = it.coll + '|' + it.uid;
        if(it.coll === '_kv'){
          const def = KV[it.uid]; if(!def) continue;
          if(!paksa && snap[key]){
            let skrg; try { skrg = JSON.stringify({ v: def[0]() }); } catch(e){ skrg = null; }
            if(skrg !== null && skrg !== snap[key].s) continue; // ada perubahan lokal belum terkirim
          }
          const before = snap[key] ? snap[key].s : null;
          if(!it.deleted && it.data){
            let nilai = it.data.v;
            if(paksa && snap[key]){
              let skrg; try { skrg = def[0](); } catch(e){ skrg = undefined; }
              let basis; try { basis = JSON.parse(snap[key].s).v; } catch(e){ basis = undefined; }
              if(typeof nilai === 'number' && typeof skrg === 'number' && typeof basis === 'number' && !samaJson(skrg, basis)){
                nilai = DELTA_KV[it.uid] ? Math.round((nilai + (skrg - basis)) * 1000) / 1000 : Math.max(nilai, skrg);
              } else if(nilai && skrg && typeof nilai === 'object' && typeof skrg === 'object' && !Array.isArray(nilai) && !samaJson(skrg, basis)){
                nilai = merge3(basis, skrg, nilai);
              }
            }
            def[1](nilai);
          }
          // snapshot = keadaan SERVER; bila ada hasil gabungan, ia akan terkirim pada putaran berikutnya
          snap[key] = { s: JSON.stringify(it.data ? { v: it.data.v } : { v: null }), ver: it.ver };
          if(before !== snap[key].s) perubahan.push(key);
          continue;
        }
        if(!COLLS[it.coll]) continue;
        (perColl[it.coll] = perColl[it.coll] || []).push(it);
      }
      for(const coll in perColl){
        const map = new Map();
        for(const r of COLLS[coll][0]()){ if(r && r._uid) map.set(r._uid, r); }
        for(const it of perColl[coll]){
          const key = coll + '|' + it.uid;
          const lokal = map.get(it.uid);
          if(!paksa && lokal && snap[key] && JSON.stringify(lokal) !== snap[key].s) continue; // dirty lokal
          if(it.deleted){
            if(map.delete(it.uid)) perubahan.push(key);
            delete snap[key];
            continue;
          }
          let data = it.data;
          const s = JSON.stringify(data);
          if(!lokal || JSON.stringify(lokal) !== s) perubahan.push(key);
          if(paksa && lokal && snap[key] && JSON.stringify(lokal) !== snap[key].s){
            let basis = null; try { basis = JSON.parse(snap[key].s); } catch(e){}
            data = merge3(basis, lokal, data);   // simpan perubahan lokal di atas versi server
          }
          map.set(it.uid, data);
          snap[key] = { s, ver: it.ver };
        }
        const arr = Array.from(map.values());
        urut(arr, COLLS[coll][2]);
        COLLS[coll][1](arr);
      }
      return perubahan;
    }

    function tampilkanKonflik(){ showToast('⚠ Data diubah pengguna lain — tampilan diperbarui dengan versi terbaru.'); }

    async function pullAll(initial){
      let guard = 0;
      for(;;){
        const r = await api('/api/sync?since=' + maxSeq + '&limit=1000');
        if(r.status === 401){ sesiBerakhir(); return []; }
        if(!r.ok) throw new Error(r.body.error || 'Gagal memuat data.');
        const ch = terapkan(r.body.items || [], false);
        if(!initial && ch.length) refreshUI();
        const adv = typeof r.body.lastSeq === 'number' ? r.body.lastSeq : r.body.maxSeq;
        maxSeq = Math.max(maxSeq, adv || 0);
        if(!r.body.more || ++guard > 500) break;
      }
      if(initial){
        // nilai bawaan aplikasi yang belum ada di server dianggap baseline (tidak langsung dikirim)
        for(const k in KV){
          const key = '_kv|' + k;
          if(!snap[key]){ try { snap[key] = { s: JSON.stringify({ v: KV[k][0]() === undefined ? null : KV[k][0]() }), ver: 0 }; } catch(e){} }
        }
      }
    }

    function sesiBerakhir(){
      aktif = false;
      tokenSimpan(null);
      alert('Sesi Anda berakhir. Silakan login kembali.');
      location.reload();
    }

    // ---------- kirim perubahan ----------
    async function flush(){
      if(!aktif) return;
      if(pushing){ again = true; return; }
      pushing = true;
      try {
        for(let putaran = 0; putaran < 6; putaran++){
          let ops = diff();
          if(ops.some(o=>o.coll === '_kv' && /Counter$/.test(o.uid))){
            try { await pullAll(false); } catch(e){}
            reconcileIds();
            ops = diff();
          }
          if(!ops.length){ setStatus('ok', '✓ Tersimpan di server'); break; }
          setStatus('saving', '⏳ Menyimpan…');
          let konflik = false;
          for(let i = 0; i < ops.length && !konflik; i += 150){
            const chunk = ops.slice(i, i + 150);
            const payload = chunk.map(o=>{ const x = { coll:o.coll, uid:o.uid, base:o.base }; if(o.del) x.del = true; else x.data = o.data; return x; });
            const r = await api('/api/sync', { method:'POST', body:{ ops: payload } });
            if(r.status === 401){ sesiBerakhir(); return; }
            if(r.status === 409 && r.body.conflict){
              terapkan(r.body.conflicts || [], true);
              reconcileIds();
              tampilkanKonflik(); refreshUI(true);
              konflik = true; break;
            }
            if(!r.ok){
              aktif = false;
              alert('Perubahan ditolak server: ' + (r.body.error || ('kode ' + r.status)) + '\nHalaman akan dimuat ulang dengan data terakhir dari server.');
              location.reload();
              return;
            }
            for(const o of chunk){
              if(o.del){ delete snap[o._k]; }
              else snap[o._k] = { s:o._s, ver: (r.body.vers && r.body.vers[o._k]) || (o.base + 1) };
            }
          }
          if(!konflik && ops.length <= 150) { /* lanjut putaran berikutnya untuk memastikan tidak ada perubahan susulan */ }
        }
      } catch(e){
        setStatus('error', '⚠ Belum tersimpan — mencoba lagi…');
        clearTimeout(retryTimer);
        retryTimer = setTimeout(flush, 5000);
      } finally {
        pushing = false;
        if(again){ again = false; touch(); }
      }
    }

    function touch(delay){
      if(!aktif) return;
      clearTimeout(timer);
      timer = setTimeout(flush, delay === undefined ? 700 : delay);
    }

    function adaModalTerbuka(){
      if(document.querySelector('.open, .pos-struk-overlay.open, #modal-buka-shift[style*="flex"]')) return true;
      const a = document.activeElement;
      return !!(a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName));
    }

    // Gambar ulang semua tampilan dari data terbaru (dipakai setelah login, sinkron, dan pindah menu)
    const RENDER = [
      ['renderRiwayatTable', ()=>renderRiwayatTable()],
      ['renderPiutangTable', ()=>renderPiutangTable()],
      ['renderRiwayatPembayaran', ()=>renderRiwayatPembayaran()],
      ['renderKaryawanHariIniList', ()=>renderKaryawanHariIniList()],
      ['onBagiHasilPeriodeChange', ()=>onBagiHasilPeriodeChange()],
      ['updateShHargaDisplay', ()=>updateShHargaDisplay()],
      ['renderSekamHalus', ()=>renderSekamHalus()],
      ['renderSekamKasar', ()=>renderSekamKasar()],
      ['updateBrHargaDisplay', ()=>updateBrHargaDisplay()],
      ['renderBeras', ()=>renderBeras()],
      ['renderGilingSummary', ()=>renderGilingSummary()],
      ['renderAntrian', ()=>renderAntrian()],
      ['renderTabelPermission', ()=>renderTabelPermission()],
      ['renderTabelUser', ()=>renderTabelUser()],
      ['renderUserStats', ()=>renderUserStats()],
      ['renderMasterBarang', ()=>renderMasterBarang()],
      ['renderMasterKategoriSatuan', ()=>renderMasterKategoriSatuan()],
      ['renderKelolaMasterKS', ()=>renderKelolaMasterKS()],
      ['renderPengeluaran', ()=>renderPengeluaran()],
      ['renderPengeluaranStats', ()=>renderPengeluaranStats()],
      ['renderKeranjangPOS', ()=>renderKeranjangPOS()],
      ['renderHoldList', ()=>renderHoldList()],
      ['renderRiwayatPOS', ()=>renderRiwayatPOS()],
      ['renderRiwayatShift', ()=>renderRiwayatShift()],
      ['renderShiftPanel', ()=>renderShiftPanel()],
      ['renderPosShiftBanner', ()=>renderPosShiftBanner()],
      ['posUpdateShiftChip', ()=>posUpdateShiftChip()],
      ['renderLapPenjualan', ()=>renderLapPenjualan()],
      ['renderLaporanProduk', ()=>renderLaporanProduk()],
      ['renderStockOpname', ()=>renderStockOpname()],
      ['renderRiwayatOpname', ()=>renderRiwayatOpname()],
      ['renderStokLog', ()=>renderStokLog()],
      ['renderSupplier', ()=>renderSupplier()],
      ['updatePbSupplierDropdown', ()=>updatePbSupplierDropdown()],
      ['renderKeranjangPembelian', ()=>renderKeranjangPembelian()],
      ['renderRiwayatPembelian', ()=>renderRiwayatPembelian()],
      ['renderUtangSupplier', ()=>renderUtangSupplier()],
      ['renderReorderAlert', ()=>renderReorderAlert()],
      ['renderArusKas', ()=>renderArusKas()],
      ['renderLogAktivitas', ()=>renderLogAktivitas()],
      ['renderRiwayatHarga', ()=>renderRiwayatHarga()],
      ['updateMasterBarangDatalist', ()=>updateMasterBarangDatalist()],
      ['updateKaryawanNamaDatalist', ()=>updateKaryawanNamaDatalist()],
      ['updateDashboardStok', ()=>updateDashboardStok()],
      ['renderDashHero', ()=>renderDashHero()],
      ['hitungDashboardStats', ()=>hitungDashboardStats()],
      ['hitungBagiHasil', ()=>hitungBagiHasil()],
      ['updateNotifikasi', ()=>updateNotifikasi()]];
    function renderSemua(){
      RENDER.forEach(([n, f])=>{ try { f(); } catch(e){ if(!(e instanceof ReferenceError)) console.warn('render', n, e); } });
      try {
        posBangunKategori();
        const q = (document.getElementById('pos-scan-input') || {}).value || '';
        const kat = typeof _posKategoriAktif === 'string' ? _posKategoriAktif : '';
        const base = kat === '' ? masterBarang : masterBarang.filter(b=>b.kategori === kat);
        tampilkanHasilCariPOS(q.trim() ? cariBarang(q.trim()) : base);
      } catch(e){ console.warn('render pos', e); }
      if(window.rapikanGrid) setTimeout(window.rapikanGrid, 50);
    }
    function refreshUI(tunda){
      if(adaModalTerbuka()){ pendingRefresh = true; return; }
      pendingRefresh = false;
      try {
        terapkanJadwalHarga();
        renderSemua();
      } catch(e){ console.error(e); }
    }

    async function poll(){
      if(!aktif || pushing) return;
      try {
        if(!diff().length){ await pullAll(false); }
        if(pendingRefresh && !adaModalTerbuka()) refreshUI();
      } catch(e){ /* diam: coba lagi pada siklus berikutnya */ }
    }

    function mulaiSinkron(){
      aktif = true;
      clearInterval(pollTimer);
      pollTimer = setInterval(poll, 12000);
      setInterval(()=>{ if(aktif && !pushing) touch(0); }, 10000);
      ['click','change','keyup'].forEach(ev=>document.addEventListener(ev, ()=>touch(), true));
      window.addEventListener('beforeunload', e=>{
        if(aktif && (pushing || diff().length)){ e.preventDefault(); e.returnValue = ''; }
      });
      window.addEventListener('online', ()=>touch(0));
      setStatus('ok', '✓ Tersimpan di server');
    }

    // ---------- autentikasi ----------
    function tampilForm(which){
      const set = (id, on)=>{ const el = document.getElementById(id); if(el) el.style.display = on ? '' : 'none'; };
      set('login-loading', which === 'loading'); set('setup-box', which === 'setup'); set('login-form-box', which === 'login');
    }
    async function start(){
      tampilForm('loading');
      try {
        const r = await api('/api/status');
        if(!r.ok) throw new Error('status');
        if(r.body.setupNeeded){ tampilForm('setup'); return; }
        if(r.body.user){ await masukSebagai(r.body.user, true); return; }
        tampilForm('login');
      } catch(e){
        const el = document.getElementById('login-loading');
        if(el){ el.style.display=''; el.innerHTML = 'Tidak bisa terhubung ke server. <a href="#" onclick="location.reload();return false;">Coba lagi</a>'; }
      }
    }
    async function masukSebagai(user, otomatis){
      currentUser = { username:user.username, nama:user.nama || user.username, role:user.role };
      await pullAll(true);
      try { terapkanJadwalHarga(); } catch(e){ console.error(e); }
      if(user.role === 'Owner'){ try { await muatUser(); } catch(e){} }
      renderSemua();
      const loginScreen = document.getElementById('login-screen');
      loginScreen.classList.add('fade-out');
      setTimeout(()=>{ loginScreen.style.display = 'none'; }, 360);
      const setT = (id, val)=>{ const el = document.getElementById(id); if(el) el.textContent = val; };
      setT('app-user-name', currentUser.nama);
      setT('app-user-role', currentUser.role + ' · @' + currentUser.username);
      setT('app-user-avatar', currentUser.nama.charAt(0).toUpperCase());
      applyUserAccess();
      mulaiSinkron();
      if(!otomatis) tambahLog('Login', 'Login: ' + user.username + ' (' + user.role + ')', '');
      if(currentUser.role === 'Kasir' || currentUser.role === 'Admin'){
        if(shiftAktif){ showToast('Shift ' + shiftAktif.id + ' (kasir @' + shiftAktif.kasir + ') masih terbuka.'); }
        else setTimeout(()=>bukaModalShift(currentUser), 400);
      } else {
        showToast('Selamat datang, ' + currentUser.nama + ' 👋');
      }
      try { updateNotifikasi(); } catch(e){}
      touch(1500);
    }
    async function login(username, password){
      const r = await api('/api/login', { method:'POST', body:{ username, password } });
      if(!r.ok) throw new Error(r.body.error || 'Login gagal.');
      if(r.body.token) tokenSimpan(r.body.token);
      await masukSebagai(r.body.user, false);
    }
    async function setup(nama, username, password){
      const r = await api('/api/setup', { method:'POST', body:{ nama, username, password } });
      if(!r.ok) throw new Error(r.body.error || 'Gagal membuat akun.');
      if(r.body.token) tokenSimpan(r.body.token);
      await masukSebagai(r.body.user, false);
    }
    async function logout(){
      try { await flush(); } catch(e){}
      try { await api('/api/logout', { method:'POST', body:{} }); } catch(e){}
      tokenSimpan(null);
      aktif = false;
      location.reload();
    }

    // ---------- manajemen akun ----------
    async function muatUser(){
      const r = await api('/api/users');
      if(r.status === 401){ sesiBerakhir(); return; }
      if(!r.ok) throw new Error(r.body.error || 'Gagal memuat akun.');
      daftarAkun = r.body.users || [];
    }
    async function userApi(method, target, body){
      const r = await api('/api/users' + (target ? '/' + encodeURIComponent(target) : ''), { method, body });
      if(r.status === 401){ sesiBerakhir(); throw new Error('Sesi berakhir.'); }
      if(!r.ok) throw new Error(r.body.error || 'Permintaan gagal.');
      await muatUser();
      return r.body;
    }

    return { renderSemua, start, login, setup, logout, flush, touch, muatUser, userApi, pullAll, diff, api, _snap:()=>snap };
  })();
  window.SB = SB;

  /* ===== Tata letak rapi: baris terakhir grid selalu penuh (tanpa celah kosong) ===== */
  (function(){
    const SEL = '.card-grid,.form-grid,.filter-grid,.row-2,.row-3,.mod-grid';
    let rapikan = function(){
      document.querySelectorAll(SEL).forEach(g=>{
        g.querySelectorAll(':scope > [data-rapi]').forEach(k=>{ k.style.gridColumn = ''; k.removeAttribute('data-rapi'); });
        if(!g.offsetParent && getComputedStyle(g).position !== 'fixed') return;
        const kids = [...g.children].filter(k=>{
          const cs = getComputedStyle(k);
          return cs.display !== 'none' && cs.position !== 'absolute' && cs.position !== 'fixed';
        });
        if(kids.length < 2) return;
        if(kids.some(k=>k.style.gridColumn || getComputedStyle(k).gridColumnStart.indexOf('span') === 0)) return;
        const cols = getComputedStyle(g).gridTemplateColumns.split(' ').filter(Boolean).length;
        if(cols < 2) return;
        const sisa = kids.length % cols;
        if(sisa === 0) return;
        const last = kids[kids.length - 1];
        last.style.gridColumn = 'span ' + (cols - sisa + 1);
        last.setAttribute('data-rapi', '1');
      });
    };
    let t = 0;
    const jadwal = ()=>{ cancelAnimationFrame(t); t = requestAnimationFrame(()=>rapikan()); };
    window.addEventListener('resize', jadwal);
    const beruntun = ()=>{ [60, 350, 800].forEach(ms=>setTimeout(jadwal, ms)); };
    document.addEventListener('click', beruntun, true);
    document.addEventListener('change', beruntun, true);
    if(window.ResizeObserver){
      const ro = new ResizeObserver(jadwal);
      const amati = ()=>document.querySelectorAll(SEL).forEach(g=>{ if(!g.__ro){ g.__ro = 1; ro.observe(g); } });
      amati(); setInterval(amati, 3000);
    }
    const mo = new MutationObserver(muts=>{
      if(muts.some(m=>m.target && m.target.closest && m.target.closest(SEL))) jadwal();
    });
    mo.observe(document.documentElement, { childList:true, subtree:true, attributes:true, attributeFilter:['style','class'] });
    const asli = rapikan;
    rapikan = function(){ asli(); mo.takeRecords(); };
    window.rapikanGrid = ()=>rapikan();
    jadwal();
  })();
"""
