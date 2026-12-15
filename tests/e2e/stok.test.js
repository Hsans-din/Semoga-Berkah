import test from 'node:test';
import assert from 'node:assert/strict';
import { buatServer } from '../harness.js';
import { masukOwner, sleep } from './harness.js';

async function brg(a, barcode, nama, stok, hpp, jual) {
  a.set('barang-barcode', barcode); a.set('barang-nama', nama); a.set('barang-kategori', 'Makanan'); a.set('barang-satuan', 'Pcs');
  a.set('barang-stok', String(stok)); a.set('barang-stokmin', '5'); a.set('barang-hpp', String(hpp)); a.set('barang-jual1', String(jual)); a.set('barang-jual2', String(jual));
  a.w.simpanBarang(a.$('barang-modal').querySelector('button')); await sleep(400);
}
async function supplier(a, nama) {
  a.set('sup-nama', nama); a.set('sup-telp', '0812'); a.set('sup-alamat', 'x');
  try { a.w.simpanSupplier(null); } catch (e) {} await sleep(400);
}

test('pembelian hutang: stok & HPP naik, tercatat di log, bayar utang bertahap, kelebihan ditolak', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  await brg(a, 'B1', 'Minyak', 10, 12000, 15000);
  if (!a.ev('masterSupplier.length')) a.ev("masterSupplier.push({id:'SUP-0001', nama:'CV Maju', telp:'', alamat:''})");
  const sup = a.ev('masterSupplier[0].id'); a.w.updatePbSupplierDropdown();
  a.w.tambahItemPembelian('B1'); a.w.tambahItemPembelian('B1');
  a.ev("keranjangPembelian[0].qty = 10; keranjangPembelian[0].hargaBeli = 13000");
  a.set('pb-tanggal', a.ev('_todaySim()')); a.set('pb-supplier', sup); a.set('pb-status', 'Hutang'); a.set('pb-jatuhtempo-hari', '5');
  a.w.simpanPembelian(null); await sleep(600);
  assert.equal(a.ev("masterBarang.find(b=>b.barcode==='B1').stok"), 20);
  assert.equal(a.ev("masterBarang.find(b=>b.barcode==='B1').hpp"), 13000);
  const p = a.ev('JSON.parse(JSON.stringify(riwayatPembelian[0]))');
  assert.equal(p.total, 130000); assert.equal(p.sisa, 130000); assert.equal(p.status, 'Hutang'); assert.equal(p.jatuhTempoHari, 5);
  assert.ok(a.ev("stokLog.some(l=>l.tipe==='Pembelian' && l.jumlah===10)"));
  a.set('bu-id', p.id); a.set('bu-nominal', '200.000'); a.w.simpanBayarUtang(null); await sleep(300);
  assert.ok(a.w.__alerts.some(m => /melebihi sisa/.test(m)));
  assert.equal(a.ev('riwayatPembelian[0].sisa'), 130000);
  a.set('bu-nominal', '30.000'); a.w.simpanBayarUtang(null); await sleep(500);
  assert.equal(a.ev('riwayatPembelian[0].sisa'), 100000);
  a.set('bu-nominal', '100.000'); a.w.simpanBayarUtang(null); await sleep(500);
  assert.equal(a.ev('riwayatPembelian[0].status'), 'Lunas');
  assert.deepEqual(a.errors, []);
  a.close();
});

test('opname: stok disesuaikan, selisih dihitung dari stok sistem, tercatat di log', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  await brg(a, 'O1', 'Telur', 30, 1500, 2000);
  await brg(a, 'O2', 'Mie', 10, 2500, 3000);
  a.w.renderStockOpname();
  const set = (bc, v) => { const i = a.$('x') || null; const el = a.w.document.querySelector('.opname-input[data-barcode="' + bc + '"]'); el.value = v; el.dispatchEvent(new a.w.Event('input', { bubbles: true })); };
  set('O1', '25'); set('O2', '10');
  a.w.simpanOpname(null); a.$('confirm-yes-btn').click(); await sleep(600);
  assert.equal(a.ev("masterBarang.find(b=>b.barcode==='O1').stok"), 25);
  assert.equal(a.ev('riwayatOpname.length'), 1);
  assert.equal(a.ev('riwayatOpname[0].jumlahDisesuaikan'), 1);
  assert.equal(a.ev('riwayatOpname[0].totalSelisihHPP'), -5 * 1500);
  assert.ok(a.ev("stokLog.some(l=>l.tipe==='Opname' && l.jumlah===-5)"));
  assert.deepEqual(a.errors, []);
  a.close();
});

test('impor angka Indonesia / internasional', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  const c = [['15.000', 15000], ['1.500.000', 1500000], ['12,5', 12.5], ['1,234.50', 1234.5], ['Rp 2.500', 2500], ['', 0], [3000, 3000], ['abc', 0]];
  for (const [i, o] of c) assert.equal(a.w._angkaImport(i), o, String(i));
  a.close();
});

test('XSS: payload di nama barang disanitasi di klien dan server', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  assert.equal(a.w.cleanText('<img src=x onerror=alert(1)>'), 'img src=x onerror=alert(1)');
  assert.equal(a.w.cleanText('"><script>alert(1)</script>'), '”scriptalert(1)/script');
  assert.equal(a.w.cleanText('A&amp;B & C'), 'A＆amp;B & C');
  a.set('barang-barcode', 'X1'); a.set('barang-nama', '<b onclick="x()">Gula</b>'); a.set('barang-kategori', 'Makanan'); a.set('barang-satuan', 'Pcs');
  a.set('barang-stok', '5'); a.set('barang-stokmin', '1'); a.set('barang-hpp', '1'); a.set('barang-jual1', '2'); a.set('barang-jual2', '2');
  const btn = [...a.$('barang-modal').querySelectorAll('button')].find(b => /simpanBarang/.test(b.getAttribute('onclick') || ''));
  btn.click(); await sleep(1500);
  const nama = a.ev("masterBarang.find(b=>b.barcode==='X1')?.nama");
  assert.ok(nama && !/[<>"]/.test(nama), String(nama));
  a.w.renderMasterBarang();
  assert.equal(a.w.document.querySelectorAll('b[onclick]').length, 0);
  a.close();
});
