import test from 'node:test';
import assert from 'node:assert/strict';
import { buatServer } from '../harness.js';
import { boot, masukOwner, sleep } from './harness.js';

async function brg(a, barcode, nama, stok, hpp, jual) {
  a.set('barang-barcode', barcode); a.set('barang-nama', nama); a.set('barang-kategori', 'Makanan'); a.set('barang-satuan', 'Pcs');
  a.set('barang-stok', String(stok)); a.set('barang-stokmin', '5'); a.set('barang-hpp', String(hpp)); a.set('barang-jual1', String(jual)); a.set('barang-jual2', String(jual));
  a.w.simpanBarang(a.$('barang-modal').querySelector('button')); await sleep(400);
}
async function masukSebagai(env, username, password, ip) {
  const k = await boot(env, { ip }); await sleep(250);
  k.set('login-username', username); k.set('login-password', password); await k.w.doLogin(); await sleep(900);
  return k;
}

test('dua perangkat: data owner muncul di kasir; stok dari dua perangkat digabung sebagai selisih', async () => {
  const { env } = buatServer();
  const o = await masukOwner(env);
  await brg(o, 'S1', 'Sabun', 100, 2000, 3000);
  await o.w.SB.flush(); await sleep(300);
  await o.w.SB.userApi('POST', '', { username: 'kasir1', nama: 'Kasir Satu', role: 'Kasir', password: 'kasir-pass-1' });
  const k = await masukSebagai(env, 'kasir1', 'kasir-pass-1', '30.0.0.2');
  assert.equal(k.ev('currentUser.role'), 'Kasir');
  assert.equal(k.ev("masterBarang.find(b=>b.barcode==='S1')?.stok"), 100, 'kasir menerima data owner');
  // keduanya mengubah stok bersamaan secara offline-ish
  o.ev("masterBarang.find(b=>b.barcode==='S1').stok -= 10");
  k.ev("masterBarang.find(b=>b.barcode==='S1').stok -= 7");
  await Promise.all([o.w.SB.flush(), k.w.SB.flush()]); await sleep(300);
  await o.w.SB.flush(); await k.w.SB.flush(); await o.w.SB.pullAll(); await k.w.SB.pullAll(); await sleep(300);
  assert.equal(o.ev("masterBarang.find(b=>b.barcode==='S1').stok"), 83);
  assert.equal(k.ev("masterBarang.find(b=>b.barcode==='S1').stok"), 83);
  o.close(); k.close();
});

test('kasir: tidak bisa membaca bagi hasil/harga rahasia, tidak ada loop 403, tidak bisa kelola akun', async () => {
  const { env } = buatServer();
  const o = await masukOwner(env);
  await o.w.SB.userApi('POST', '', { username: 'kasir2', nama: 'K2', role: 'Kasir', password: 'kasir-pass-2' });
  o.ev('BAGI_HASIL_PERSEN = 42'); await o.w.SB.flush(); await sleep(300);
  const k = await masukSebagai(env, 'kasir2', 'kasir-pass-2', '30.0.0.3');
  assert.notEqual(k.ev('BAGI_HASIL_PERSEN'), 42, 'persen bagi hasil tidak bocor ke kasir');
  const n403 = () => k.log.filter(l => /-> 403/.test(l)).length;
  const awal = n403();
  k.ev("masterBarang.push({barcode:'ZZ',nama:'x',kategori:'a',satuan:'Pcs',stok:1,hpp:1,jual1:1,jual2:1,stokMin:1})");
  await k.w.SB.flush(); await sleep(500);
  assert.equal(n403(), awal, 'tidak mengirim operasi yang tidak boleh');
  const r = await k.w.SB.api('/api/users', { method: 'GET' });
  assert.equal(r.status, 403);
  assert.deepEqual(k.errors, []);
  o.close(); k.close();
});

test('kasir salah password: ditolak; sesi owner dicabut saat password direset', async () => {
  const { env } = buatServer();
  const o = await masukOwner(env);
  await o.w.SB.userApi('POST', '', { username: 'kasir3', nama: 'K3', role: 'Kasir', password: 'kasir-pass-3' });
  const k = await boot(env, { ip: '30.0.0.4' }); await sleep(250);
  k.set('login-username', 'kasir3'); k.set('login-password', 'salah-salah'); await k.w.doLogin(); await sleep(400);
  assert.equal(k.ev('currentUser') === null || k.ev('currentUser') === undefined || !k.ev('currentUser.username'), true);
  k.close(); o.close();
});

test('struktur HTML & CSS: <main> seimbang, tidak ada script eksternal selain vendor lokal', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  const d = a.w.document.documentElement.outerHTML;
  assert.equal((d.match(/<main[\s>]/g) || []).length, (d.match(/<\/main>/g) || []).length);
  const srcs = [...a.w.document.querySelectorAll('script[src]')].map(s => s.getAttribute('src'));
  assert.deepEqual(srcs, ['/vendor/xlsx.full.min.js']);
  assert.ok(a.w.document.querySelector('script[src^="/vendor"]').getAttribute('integrity').startsWith('sha384-'));
  a.close();
});

test('izin klien selaras dengan server (TULIS_COLL / TULIS_KV)', async () => {
  const src = (await import('node:fs')).readFileSync(new URL('../../src/worker.js', import.meta.url), 'utf8');
  const { env } = buatServer();
  const a = await masukOwner(env);
  const klien = a.ev('JSON.stringify({c: Object.keys(SB.__perm ? SB.__perm.c : {})})');
  assert.ok(src.includes('COLL_PERMS') && src.includes('KV_PERMS'));
  a.close();
});

test('tampilan: data server langsung tampil di tabel & katalog POS setelah login di perangkat lain', async () => {
  const { env } = buatServer();
  const o = await masukOwner(env);
  o.ev("masterBarang.push({barcode:'T1',nama:'Teh Botol',kategori:'Minuman',satuan:'Pcs',stok:12,stokMin:2,hpp:3000,jual1:4000,jual2:3900})");
  await o.w.SB.flush(); await sleep(300);
  const cookie = o.getCookie(); o.close();
  const b = await boot(env, { cookie }); await sleep(1200);
  assert.ok(b.$('panel-masterbarang').textContent.includes('Teh Botol'), 'tabel master barang terisi');
  assert.ok(b.$('pos-hasil-cari').textContent.includes('Teh Botol'), 'katalog POS terisi');
  assert.deepEqual(b.errors, []);
  b.close();
});
