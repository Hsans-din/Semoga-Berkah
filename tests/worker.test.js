import test from 'node:test';
import assert from 'node:assert/strict';
import { buatServer, Klien } from './harness.js';
import worker, { cleanText, sanitizeDeep } from '../src/worker.js';

async function siapkan() {
  const { env, DB } = buatServer();
  const owner = new Klien(env, '10.0.0.1');
  let r = await owner.post('/api/setup', { nama: 'Pak Haji', username: 'owner', password: 'rahasia-123' });
  assert.equal(r.status, 200, JSON.stringify(r.json));
  return { env, DB, owner };
}
async function buatAkun(owner, env, username, role, ip) {
  const r = await owner.post('/api/users', { username, nama: username, password: 'password-' + username, role });
  assert.equal(r.status, 200, JSON.stringify(r.json));
  const k = new Klien(env, ip);
  const l = await k.post('/api/login', { username, password: 'password-' + username });
  assert.equal(l.status, 200);
  return k;
}
const trx = (uid, extra = {}) => ({ coll: 'semuaTransaksiPOS', uid, base: 0, data: { id: uid, total: 1000, ...extra } });

test('setup pertama kali hanya sekali & status', async () => {
  const { env } = buatServer();
  const k = new Klien(env);
  let r = await k.get('/api/status');
  assert.equal(r.json.setupNeeded, true);
  r = await k.post('/api/setup', { nama: 'A', username: 'a', password: 'pendek' });
  assert.equal(r.status, 400);
  r = await k.post('/api/setup', { nama: 'A', username: 'Bad Name', password: 'panjang-banget-1' });
  assert.equal(r.status, 400);
  r = await k.post('/api/setup', { nama: 'A', username: 'a_user', password: 'panjang-banget-1' });
  assert.equal(r.status, 200);
  r = await new Klien(env, '9.9.9.9').post('/api/setup', { nama: 'B', username: 'bbb', password: 'panjang-banget-2' });
  assert.equal(r.status, 409);
  r = await k.get('/api/status');
  assert.equal(r.json.setupNeeded, false);
  assert.equal(r.json.user.role, 'Owner');
});

test('password tidak disimpan polos & tidak bocor lewat API', async () => {
  const { DB, owner } = await siapkan();
  const row = await DB.prepare('SELECT * FROM users').first();
  assert.notEqual(row.pw_hash, 'rahasia-123');
  assert.ok(row.pw_hash.length > 30);
  assert.equal(row.pw_iter, 100000);
  const r = await owner.get('/api/users');
  assert.ok(!JSON.stringify(r.json).includes('pw_'));
  assert.ok(!JSON.stringify(r.json).includes('rahasia'));
});

test('login: salah 401, benar 200 + cookie HttpOnly, rate limit 429', async () => {
  const { env } = await siapkan();
  const k = new Klien(env, '5.5.5.5');
  let r = await k.post('/api/login', { username: 'owner', password: 'salah-salah' });
  assert.equal(r.status, 401);
  r = await k.post('/api/login', { username: 'tidakada', password: 'salah-salah' });
  assert.equal(r.status, 401);
  assert.equal(r.json.error, 'Username atau password salah.');  // tidak membocorkan apakah user ada
  r = await k.post('/api/login', { username: 'owner', password: 'rahasia-123' });
  assert.equal(r.status, 200);
  const sc = r.res.headers.get('Set-Cookie');
  assert.match(sc, /HttpOnly/); assert.match(sc, /Secure/); assert.match(sc, /SameSite=None/); assert.match(sc, /Partitioned/);
  const x = new Klien(env, '6.6.6.6');
  let kode = 0;
  for (let i = 0; i < 9; i++) kode = (await x.post('/api/login', { username: 'owner', password: 'salah-' + i })).status;
  assert.equal(kode, 429);
  // setelah terkunci, password benar pun ditolak sementara
  assert.equal((await x.post('/api/login', { username: 'owner', password: 'rahasia-123' })).status, 429);
});

test('CSRF: POST tanpa header khusus / Origin asing ditolak', async () => {
  const { env, owner } = await siapkan();
  const raw = await import('../src/worker.js');
  let res = await raw.default.fetch(new Request('https://app.test/api/sync', { method: 'POST', headers: { Cookie: owner.cookie, 'Content-Type': 'application/json' }, body: '{"ops":[]}' }), env);
  assert.equal(res.status, 403);
  res = await raw.default.fetch(new Request('https://app.test/api/sync', { method: 'POST', headers: { Cookie: owner.cookie, 'Content-Type': 'application/json', 'X-SB-Request': '1', Origin: 'https://evil.example' }, body: '{"ops":[]}' }), env);
  assert.equal(res.status, 403);
});

test('tanpa login: sync & users ditolak 401', async () => {
  const { env } = await siapkan();
  const k = new Klien(env, '7.7.7.7');
  assert.equal((await k.get('/api/sync?since=0')).status, 401);
  assert.equal((await k.post('/api/sync', { ops: [] })).status, 401);
  assert.equal((await k.get('/api/users')).status, 401);
});

test('sync: push, pull, versi bertambah', async () => {
  const { owner } = await siapkan();
  let r = await owner.post('/api/sync', { ops: [trx('A1'), { coll: '_kv', uid: 'posCounter', base: 0, data: { v: 2 } }] });
  assert.equal(r.status, 200, JSON.stringify(r.json));
  r = await owner.get('/api/sync?since=0');
  assert.equal(r.json.items.length, 2);
  const it = r.json.items.find(x => x.uid === 'A1');
  assert.equal(it.ver, 1); assert.equal(it.data.total, 1000);
  r = await owner.post('/api/sync', { ops: [{ coll: 'semuaTransaksiPOS', uid: 'A1', base: 1, data: { id: 'A1', total: 2000 } }] });
  assert.equal(r.status, 200);
  r = await owner.get('/api/sync?since=' + it.seq);
  assert.equal(r.json.items.length, 1);
  assert.equal(r.json.items[0].ver, 2);
});

test('sync: konflik versi → 409 dan SELURUH batch dibatalkan (atomik)', async () => {
  const { owner } = await siapkan();
  await owner.post('/api/sync', { ops: [trx('B1')] });
  // klien lain masih menganggap versi 0
  const r = await owner.post('/api/sync', { ops: [trx('B2'), trx('B1', { total: 5 })] });
  assert.equal(r.status, 409);
  assert.equal(r.json.conflict, true);
  assert.equal(r.json.conflicts.length, 1);
  assert.equal(r.json.conflicts[0].uid, 'B1');
  const all = await owner.get('/api/sync?since=0');
  assert.ok(!all.json.items.some(x => x.uid === 'B2'), 'B2 tidak boleh tersimpan sebagian');
});

test('sync: hapus (tombstone) dan pull menyampaikannya', async () => {
  const { owner } = await siapkan();
  await owner.post('/api/sync', { ops: [trx('C1')] });
  const r = await owner.post('/api/sync', { ops: [{ coll: 'semuaTransaksiPOS', uid: 'C1', base: 1, del: true }] });
  assert.equal(r.status, 200);
  const p = await owner.get('/api/sync?since=0');
  const it = p.json.items.find(x => x.uid === 'C1');
  assert.equal(it.deleted, true); assert.equal(it.data, null);
});

test('izin per role dibaca server (Kasir tidak boleh tulis harga/masterbarang, boleh POS)', async () => {
  const { env, owner } = await siapkan();
  const kasir = await buatAkun(owner, env, 'kasir1', 'Kasir', '20.0.0.1');
  let r = await kasir.post('/api/sync', { ops: [trx('K1')] });
  assert.equal(r.status, 200);
  r = await kasir.post('/api/sync', { ops: [{ coll: '_kv', uid: 'HARGA', base: 0, data: { v: { x: 1 } } }] });
  assert.equal(r.status, 403);
  r = await kasir.post('/api/sync', { ops: [{ coll: 'masterSupplier', uid: 'S1', base: 0, data: { id: 'S1' } }] });
  assert.equal(r.status, 403);
  r = await kasir.post('/api/sync', { ops: [{ coll: '_kv', uid: 'permissionMatrix', base: 0, data: { v: {} } }] });
  assert.equal(r.status, 403);
  r = await kasir.post('/api/sync', { ops: [{ coll: 'koleksiAneh', uid: 'x', base: 0, data: {} }] });
  assert.equal(r.status, 400);
  r = await kasir.post('/api/sync', { ops: [{ coll: '_kv', uid: 'kunciAneh', base: 0, data: { v: 1 } }] });
  assert.equal(r.status, 403);
});

test('matriks permission yang diubah Owner berlaku untuk Admin', async () => {
  const { env, owner } = await siapkan();
  const admin = await buatAkun(owner, env, 'admin1', 'Admin', '20.0.0.2');
  let r = await admin.post('/api/sync', { ops: [{ coll: 'masterSupplier', uid: 'S1', base: 0, data: { id: 'S1' } }] });
  assert.equal(r.status, 200);
  const m = { Admin: { supplier: false, harga: true, user: true, pos: true }, Kasir: {} };
  r = await owner.post('/api/sync', { ops: [{ coll: '_kv', uid: 'permissionMatrix', base: 0, data: { v: m } }] });
  assert.equal(r.status, 200);
  r = await admin.post('/api/sync', { ops: [{ coll: 'masterSupplier', uid: 'S2', base: 0, data: { id: 'S2' } }] });
  assert.equal(r.status, 403);
  // harga & user tetap khusus Owner walau matriks "true"
  r = await admin.post('/api/sync', { ops: [{ coll: '_kv', uid: 'HARGA', base: 0, data: { v: {} } }] });
  assert.equal(r.status, 403);
  r = await admin.get('/api/users');
  assert.equal(r.status, 403);
});

test('data rahasia (bagi hasil) tidak terbaca Kasir', async () => {
  const { env, owner } = await siapkan();
  await owner.post('/api/sync', { ops: [
    { coll: '_kv', uid: 'BAGI_HASIL_PERSEN', base: 0, data: { v: 35 } },
    { coll: '_kv', uid: 'HARGA_GILING_PER_KG', base: 0, data: { v: 1200 } },
    { coll: 'karyawanPerHari', uid: 'kh1', base: 0, data: { tanggal: '2026-12-01', nama: 'Budi' } },
  ] });
  const kasir = await buatAkun(owner, env, 'kasir2', 'Kasir', '20.0.0.3');
  const r = await kasir.get('/api/sync?since=0');
  const kunci = r.json.items.map(x => x.coll + '|' + x.uid);
  assert.ok(!kunci.includes('_kv|BAGI_HASIL_PERSEN'));
  assert.ok(!kunci.includes('karyawanPerHari|kh1'));
  assert.ok(kunci.includes('_kv|HARGA_GILING_PER_KG'), 'tarif giling harus terbaca kasir');
});

test('sanitasi server: HTML, kutip, entitas & kunci berbahaya dibuang', async () => {
  assert.equal(cleanText('<img src=x onerror=alert(1)>'), 'img src=x onerror=alert(1)');
  assert.ok(!/[<>'"`\\]/.test(cleanText(`a'b"c\`d\\e<f>`)));
  assert.equal(cleanText('&#x27;'), '＆#x27;');
  assert.equal(cleanText('A & B'), 'A & B');
  assert.equal(cleanText('Toko A&B'), 'Toko A＆B');
  const o = sanitizeDeep(JSON.parse('{"__proto__":{"x":1},"n":"<b>x</b>","a":["\\"q\\""],"f":1e999}'));
  assert.equal(Object.keys(o).includes('__proto__'), false);
  assert.equal(o.n, 'bx/b');
  const { owner } = await siapkan();
  await owner.post('/api/sync', { ops: [{ coll: 'masterBarang', uid: 'X1', base: 0, data: { nama: '"><script>alert(1)</script>', barcode: "1'); alert(1);//" } }] });
  const r = await owner.get('/api/sync?since=0');
  const it = r.json.items.find(x => x.uid === 'X1');
  assert.ok(!it.data.nama.includes('<') && !it.data.nama.includes('"'));
  assert.ok(!it.data.barcode.includes("'"));
});

test('manajemen akun: hanya Owner, validasi, Owner terakhir terlindungi, sesi dicabut', async () => {
  const { env, owner } = await siapkan();
  let r = await owner.post('/api/users', { username: 'x', nama: 'X', password: 'password-xx', role: 'Kasir' });
  assert.equal(r.status, 400);
  r = await owner.post('/api/users', { username: 'kasira', nama: 'A', password: 'short', role: 'Kasir' });
  assert.equal(r.status, 400);
  r = await owner.post('/api/users', { username: 'kasira', nama: 'A', password: 'password-1', role: 'Raja' });
  assert.equal(r.status, 400);
  const kasir = await buatAkun(owner, env, 'kasirb', 'Kasir', '21.0.0.1');
  r = await kasir.get('/api/users'); assert.equal(r.status, 403);
  r = await kasir.post('/api/users', { username: 'hack', nama: 'H', password: 'password-hack', role: 'Owner' }); assert.equal(r.status, 403);
  r = await owner.post('/api/users', { username: 'kasirb', nama: 'dup', password: 'password-dup', role: 'Kasir' }); assert.equal(r.status, 409);
  // owner tidak bisa turun role / nonaktif / hapus diri sendiri
  assert.equal((await owner.patch('/api/users/owner', { role: 'Admin' })).status, 400);
  assert.equal((await owner.patch('/api/users/owner', { status: 'Nonaktif' })).status, 400);
  assert.equal((await owner.del('/api/users/owner')).status, 400);
  // ganti password → sesi kasir lama dicabut, login lama gagal, baru berhasil
  assert.equal((await owner.patch('/api/users/kasirb', { password: 'password-baru-1' })).status, 200);
  assert.equal((await kasir.get('/api/sync?since=0')).status, 401);
  const k2 = new Klien(env, '21.0.0.2');
  assert.equal((await k2.post('/api/login', { username: 'kasirb', password: 'password-kasirb' })).status, 401);
  assert.equal((await k2.post('/api/login', { username: 'kasirb', password: 'password-baru-1' })).status, 200);
  // nonaktifkan → sesi mati & login ditolak
  assert.equal((await owner.patch('/api/users/kasirb', { status: 'Nonaktif' })).status, 200);
  assert.equal((await k2.get('/api/me')).status, 401);
  assert.equal((await new Klien(env, '21.0.0.3').post('/api/login', { username: 'kasirb', password: 'password-baru-1' })).status, 403);
  assert.equal((await owner.del('/api/users/kasirb')).status, 200);
});

test('logout mencabut sesi', async () => {
  const { env, owner } = await siapkan();
  const salin = new Klien(env, '10.0.0.1'); salin.cookie = owner.cookie;
  assert.equal((await owner.post('/api/logout')).status, 200);
  assert.equal((await salin.get('/api/me')).status, 401);
});

test('header keamanan pada halaman & CSP', async () => {
  const { env } = buatServer();
  const raw = await import('../src/worker.js');
  const res = await raw.default.fetch(new Request('https://app.test/'), env);
  assert.match(res.headers.get('Content-Security-Policy') || '', /default-src 'self'/);
  assert.equal(res.headers.get('X-Content-Type-Options'), 'nosniff');
  assert.ok(res.headers.get('Strict-Transport-Security'));
});

test('push terlalu banyak / record raksasa ditolak', async () => {
  const { owner } = await siapkan();
  const banyak = Array.from({ length: 201 }, (_, i) => trx('M' + i));
  assert.equal((await owner.post('/api/sync', { ops: banyak })).status, 413);
  assert.equal((await owner.post('/api/sync', { ops: [trx('BIG', { x: 'a'.repeat(100000) })] })).status, 413);
  assert.equal((await owner.post('/api/sync', { ops: [trx('D1'), trx('D1')] })).status, 400);
  assert.equal((await owner.post('/api/sync', { ops: [{ coll: 'semuaTransaksiPOS', uid: '../../x', base: 0, data: {} }] })).status, 400);
});

test('sesi lewat header Authorization (untuk tampilan di dalam GitHub Pages) & izin frame', async () => {
  const { env } = buatServer();
  const k = new Klien(env, '7.7.7.7');
  const r = await k.req('POST', '/api/setup', { nama: 'Pak Haji', username: 'owner', password: 'rahasia-123' });
  assert.equal(r.status, 200); assert.ok(r.json.token && r.json.token.length >= 20);
  const tanpa = new Klien(env, '7.7.7.8');
  assert.equal((await tanpa.req('GET', '/api/me')).status, 401);
  const pakai = await tanpa.req('GET', '/api/me', undefined, { Authorization: 'Bearer ' + r.json.token });
  assert.equal(pakai.status, 200); assert.equal(pakai.json.user.username, 'owner');
  assert.equal((await tanpa.req('GET', '/api/me', undefined, { Authorization: 'Bearer salah-salah-salah-salah-salah' })).status, 401);
  const res = await worker.fetch(new Request('https://app.test/'), env);
  assert.match(res.headers.get('Content-Security-Policy'), /frame-ancestors 'self' https:\/\/hsans-din\.github\.io/);
  assert.equal(res.headers.get('X-Frame-Options'), null);
});
