import test from 'node:test';
import assert from 'node:assert/strict';
import { buatServer } from '../harness.js';
import { masukOwner, boot, sleep } from './harness.js';

async function tambahBarang(app, b) {
  app.set('barang-modal-mode-barcode', '');
  app.set('barang-barcode', b.barcode); app.set('barang-nama', b.nama);
  app.set('barang-kategori', b.kategori || 'Makanan'); app.set('barang-satuan', b.satuan || 'Pcs');
  app.set('barang-stok', String(b.stok)); app.set('barang-stokmin', '5');
  app.set('barang-hpp', String(b.hpp)); app.set('barang-jual1', String(b.jual1)); app.set('barang-jual2', String(b.jual2 || b.jual1));
  app.w.simpanBarang(app.$('barang-modal').querySelector('button'));
  await sleep(500);
}
const bukaShift = async (app, modal = 100000) => {
  app.set('shift-modal-input', String(modal));
  app.w.konfirmasiBukaShift();
  await sleep(100);
};

test('barang: tambah → tersimpan ke server → muncul lagi setelah halaman dimuat ulang', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  await tambahBarang(a, { barcode: '8991', nama: 'Indomie Goreng', stok: 50, hpp: 2500, jual1: 3000 });
  assert.equal(a.ev('masterBarang.length'), 1);
  assert.equal(a.ev('stokLog.length'), 1, 'stok awal tercatat');
  await sleep(1500); // beri waktu sinkron
  assert.equal(a.ev('SB.diff().length'), 0, 'tidak ada perubahan tertunda');
  const cookie = a.getCookie(); a.close();
  const b = await boot(env, { cookie });
  await sleep(900);
  assert.equal(b.ev('masterBarang.length'), 1);
  assert.equal(b.ev('masterBarang[0].nama'), 'Indomie Goreng');
  assert.equal(b.ev('masterBarang[0].stok'), 50);
  assert.equal(b.ev('currentUser.username'), 'owner', 'sesi cookie dipulihkan');
  assert.deepEqual(b.errors, []);
  b.close();
});

test('POS tunai: stok berkurang, shift kas benar, struk, sinkron', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  await tambahBarang(a, { barcode: '111', nama: 'Aqua', stok: 10, hpp: 2000, jual1: 3000 });
  await bukaShift(a, 100000);
  assert.equal(a.ev('shiftAktif.modalAwal'), 100000);
  a.w.tambahItemPOS('111'); a.w.tambahItemPOS('111'); a.w.tambahItemPOS('111');
  assert.equal(a.ev('keranjangPOS[0].qty'), 3);
  a.set('pos-uangditerima', '10.000');
  a.w.bayarPOS(a.$('pos-bayar-btn')); await sleep(700);
  assert.equal(a.ev('semuaTransaksiPOS.length'), 1);
  const t = a.ev('JSON.parse(JSON.stringify(semuaTransaksiPOS[0]))');
  assert.equal(t.total, 9000); assert.equal(t.kembalian, 1000); assert.equal(t.items[0].hpp, 2000);
  assert.equal(a.ev("masterBarang[0].stok"), 7);
  assert.equal(a.ev('_kasTunaiShift(shiftAktif.id)'), 9000);
  assert.deepEqual(a.errors, []);
  a.close();
});

test('POS: diskon rupiah "15.000" dihitung 15000 (bukan 15), diskon persen desimal', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  a.set('pos-diskon-type', 'rupiah'); a.set('pos-diskon-val', '15.000');
  assert.equal(a.ev('_hitungDiskonPOS(100000)'), 15000);
  a.set('pos-diskon-type', 'persen'); a.set('pos-diskon-val', '7,5');
  assert.equal(a.ev('_hitungDiskonPOS(100000)'), 7500);
  a.set('pos-diskon-val', '150');
  assert.equal(a.ev('_hitungDiskonPOS(100000)'), 100000, 'persen dibatasi 100%');
  a.set('pos-diskon-type', 'rupiah'); a.set('pos-diskon-val', '999.999');
  assert.equal(a.ev('_hitungDiskonPOS(100000)'), 100000, 'rupiah tidak melebihi subtotal');
  a.close();
});

test('POS: stok dicek ulang saat bayar, tidak bisa lewat stok, qty desimal untuk Kg', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  await tambahBarang(a, { barcode: '222', nama: 'Gula', satuan: 'Kg', stok: 5, hpp: 13000, jual1: 15000 });
  await tambahBarang(a, { barcode: '333', nama: 'Teh', satuan: 'Pcs', stok: 2, hpp: 1000, jual1: 2000 });
  await bukaShift(a);
  a.w.tambahItemPOS('222'); a.w.setQtyPOS('222', '1,5');
  assert.equal(a.ev('keranjangPOS[0].qty'), 1.5);
  a.w.setQtyPOS('222', '9');
  assert.equal(a.ev('keranjangPOS[0].qty'), 1.5, 'melebihi stok ditolak');
  a.w.tambahItemPOS('333'); a.w.setQtyPOS('333', '1,6');
  assert.equal(a.ev("keranjangPOS.find(x=>x.barcode==='333').qty"), 2, 'Pcs dibulatkan ke bilangan bulat');
  // stok berubah dari perangkat lain setelah masuk keranjang
  a.ev("masterBarang.find(b=>b.barcode==='333').stok = 0");
  a.set('pos-metode', 'Tunai'); a.set('pos-uangditerima', '100000');
  a.w.bayarPOS(a.$('pos-bayar-btn')); await sleep(600);
  assert.equal(a.ev('semuaTransaksiPOS.length'), 0, 'transaksi ditolak karena stok kurang');
  assert.match(a.$('toast').textContent, /Stok/);
  a.close();
});

test('POS Split: harus lunas, rincian disimpan, kas shift hanya bagian tunai', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  await tambahBarang(a, { barcode: '444', nama: 'Beras 5kg', stok: 10, hpp: 50000, jual1: 60000 });
  await bukaShift(a, 0);
  a.w.tambahItemPOS('444'); a.w.tambahItemPOS('444'); // total 120000
  a.set('pos-metode', 'Split');
  a.set('pos-split-tunai', '20.000'); a.set('pos-split-nontunai', '50.000');
  a.w.bayarPOS(a.$('pos-bayar-btn')); await sleep(500);
  assert.equal(a.ev('semuaTransaksiPOS.length'), 0, 'kurang bayar ditolak');
  a.set('pos-split-tunai', '80.000'); a.set('pos-split-nontunai', '50.000'); // tunai dipakai 70.000, kembalian 10.000
  a.w.bayarPOS(a.$('pos-bayar-btn')); await sleep(700);
  const t = a.ev('JSON.parse(JSON.stringify(semuaTransaksiPOS[0]))');
  assert.equal(t.total, 120000); assert.equal(t.splitNonTunai, 50000); assert.equal(t.splitTunai, 70000); assert.equal(t.kembalian, 10000);
  assert.equal(a.ev('_kasTunaiShift(shiftAktif.id)'), 70000);
  a.close();
});

test('Retur sebagian: omzet sisa tetap, refund ikut diskon, kas laci berkurang', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  await tambahBarang(a, { barcode: '555', nama: 'Kopi', stok: 20, hpp: 1000, jual1: 2000 });
  await tambahBarang(a, { barcode: '556', nama: 'Gula', stok: 20, hpp: 1000, jual1: 2000 });
  await bukaShift(a, 50000);
  a.w.tambahItemPOS('555'); a.w.tambahItemPOS('555'); a.w.tambahItemPOS('556'); a.w.tambahItemPOS('556'); // subtotal 8000
  a.set('pos-diskon-type', 'rupiah'); a.set('pos-diskon-val', '2.000'); // total 6000
  a.set('pos-metode', 'Tunai'); a.set('pos-uangditerima', '6.000');
  a.w.bayarPOS(a.$('pos-bayar-btn')); await sleep(700);
  const id = a.ev('semuaTransaksiPOS[0].id');
  assert.equal(a.ev('semuaTransaksiPOS[0].total'), 6000);
  a.w.bukaPosDetailModal(id);
  // retur hanya Kopi x2 (4000 sebelum diskon → refund 3000)
  a.$('retur-chk-1').checked = false;
  a.w.updateReturTotal();
  a.w.konfirmasiRetur(); await sleep(100);
  a.$('confirm-yes-btn').click(); await sleep(700);
  const retur = a.ev('JSON.parse(JSON.stringify(semuaTransaksiPOS[0].retur))');
  assert.equal(retur.refund, 3000); assert.equal(retur.refundTunai, 3000); assert.equal(retur.isPartial, true);
  assert.equal(a.ev("masterBarang.find(b=>b.barcode==='555').stok"), 20, 'stok kopi kembali');
  assert.equal(a.ev('_posNet().reduce((s,t)=>s+t.total,0)'), 3000, 'omzet bersih = 6000-3000');
  assert.equal(a.ev('_posNet()[0].items.length'), 1);
  assert.equal(a.ev('_kasTunaiShift(shiftAktif.id)'), 6000 - 3000);
  a.close();
});

test('Shift: tidak bisa dibuka ganda; tutup shift menolak isian kosong', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  await bukaShift(a, 100000);
  const id = a.ev('shiftAktif.id');
  a.set('shift-modal-input', '5.000'); a.w.konfirmasiBukaShift();
  assert.equal(a.ev('shiftAktif.id'), id);
  assert.equal(a.ev('shiftAktif.modalAwal'), 100000);
  a.set('shift-kas-aktual-v2', '');
  a.w.tutupShiftDariRiwayat(null); await sleep(100);
  assert.ok((a.w.__alerts || []).some(m => /Kas Fisik/.test(m)));
  assert.equal(a.ev('shiftAktif !== null'), true);
  a.close();
});
