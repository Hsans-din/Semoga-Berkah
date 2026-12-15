/**
 * Giling Padi Semoga Berkah — backend Cloudflare Worker + D1
 *
 * - Menyajikan aplikasi (public/) lewat Workers Static Assets, ditambah header keamanan.
 * - Autentikasi server: password di-hash PBKDF2-SHA256, sesi lewat cookie HttpOnly.
 * - Sinkronisasi data per-record dengan optimistic locking (versi) + nomor urut global (seq).
 * - Hak akses dicek di server berdasarkan role dan matriks permission yang disimpan Owner.
 */

const SESSION_COOKIE = 'sb_sess';
const SESSION_TTL_MS = 7 * 24 * 60 * 60 * 1000;     // 7 hari
const PBKDF2_ITER = 100000;                          // batas maksimum PBKDF2 di Workers
const LOGIN_WINDOW_MS = 15 * 60 * 1000;
const LOGIN_MAX_FAILS = 8;
const MAX_OPS_PER_PUSH = 200;
const MAX_ITEM_BYTES = 90 * 1024;
const PULL_LIMIT_MAX = 2000;

// ── Peta hak akses: koleksi → permission (cukup salah satu). Owner selalu boleh. ──
export const COLL_PERMS = {
  masterBarang:         ['masterbarang', 'pos', 'riwayatpos', 'opname', 'pembelian', 'giling', 'riwayat'],
  stokLog:              ['masterbarang', 'pos', 'riwayatpos', 'opname', 'pembelian', 'giling', 'riwayat'],
  semuaTransaksiPOS:    ['pos', 'riwayatpos'],
  holdList:             ['pos'],
  riwayatShift:         ['pos', 'riwayatpos'],
  riwayatOpname:        ['opname'],
  masterSupplier:       ['supplier'],
  riwayatPembelian:     ['pembelian', 'utangsupplier'],
  riwayatBayarUtang:    ['utangsupplier'],
  semuaTransaksiGiling: ['giling', 'riwayat', 'piutang'],
  riwayatPembayaran:    ['piutang'],
  antrianGiling:        ['giling'],
  karyawanPerHari:      ['bagihasil'],
  semuaPengeluaran:     ['pengeluaran'],
  sekamHalusLog:        ['sekamhalus'],
  sekamKasarLog:        ['sekamkasar', 'giling', 'riwayat'],
  berasLog:             ['beras'],
  jadwalHarga:          ['harga'],
  logAktivitas:         ['*'],
};

// Kunci pengaturan/angka tunggal (disimpan di koleksi khusus "_kv")
export const KV_PERMS = {
  permissionMatrix:     ['OWNER'],
  HARGA:                ['harga'],
  HARGA_GILING_PER_KG:  ['harga'],
  BAGI_HASIL_PERSEN:    ['harga'],
  BAGI_HASIL_BASIS:     ['bagihasil', 'harga'],
  JATUH_TEMPO_HARI:     ['piutang'],
  BATAS_MENIPIS_BERAS:  ['beras'],
  stokBeras:            ['beras'],
  hargaPokokBeras:      ['beras'],
  stokSekamHalus:       ['sekamhalus'],
  hargaPokokSekamHalus: ['sekamhalus'],
  stokSekamKasar:       ['sekamkasar', 'giling', 'riwayat'],
  skMode:               ['sekamkasar'],
  skRasio:              ['sekamkasar'],
  namaKaryawanKanonis:  ['bagihasil'],
  karyawanNamaSet:      ['bagihasil'],
  gilingNamaSet:        ['giling', 'riwayat'],
  masterKategori:       ['masterbarang'],
  masterSatuan:         ['masterbarang'],
  shiftAktif:           ['pos', 'riwayatpos'],
  posCounter:           ['*'], antrianCounter: ['*'], shiftCounter: ['*'], supplierCounter: ['*'],
  pembelianCounter:     ['*'], gilingCounter: ['*'], pgCounter: ['*'], holdCounter: ['*'],
};

const DEFAULT_MATRIX = {
  Admin: { dashboard:true, giling:true, riwayat:true, piutang:true, sekamhalus:true, sekamkasar:true, beras:true, bagihasil:true, pos:true, riwayatpos:true, masterbarang:true, opname:true, supplier:true, pembelian:true, utangsupplier:true, pengeluaran:true, harga:false, user:false },
  Kasir: { dashboard:true, giling:true, riwayat:true, piutang:true, sekamhalus:false, sekamkasar:false, beras:false, bagihasil:false, pos:true, riwayatpos:true, masterbarang:false, opname:false, supplier:false, pembelian:false, utangsupplier:false, pengeluaran:false, harga:false, user:false },
};
const OWNER_ONLY_PERMS = new Set(['harga', 'user']);

// Data yang tidak boleh dibaca role tanpa izin (mis. persentase bagi hasil karyawan dirahasiakan)
const SECRET_READ_KV = {
  BAGI_HASIL_PERSEN: ['harga'], BAGI_HASIL_BASIS: ['bagihasil', 'harga'],
  namaKaryawanKanonis: ['bagihasil'], karyawanNamaSet: ['bagihasil'],
};
const SECRET_READ_COLL = { karyawanPerHari: ['bagihasil'] };

// ── Utilitas ──
const enc = new TextEncoder();

function b64(buf) {
  let s = '';
  const bytes = new Uint8Array(buf);
  for (let i = 0; i < bytes.length; i++) s += String.fromCharCode(bytes[i]);
  return btoa(s);
}
function fromB64(str) {
  const bin = atob(str);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}
function randomB64(n) {
  const a = new Uint8Array(n);
  crypto.getRandomValues(a);
  return b64(a).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
async function sha256Hex(text) {
  const d = await crypto.subtle.digest('SHA-256', enc.encode(text));
  return [...new Uint8Array(d)].map(x => x.toString(16).padStart(2, '0')).join('');
}
async function hashPassword(password, saltB64, iter) {
  const key = await crypto.subtle.importKey('raw', enc.encode(password), 'PBKDF2', false, ['deriveBits']);
  const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt: fromB64(saltB64), iterations: iter }, key, 256);
  return b64(bits);
}
function timingSafeEqual(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || a.length !== b.length) return false;
  let r = 0;
  for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return r === 0;
}

/** Normalisasi teks: buang karakter yang bisa dipakai menyuntik HTML/JS. Harus identik dengan versi klien. */
export function cleanText(s) {
  return String(s)
    .replace(/[<>]/g, '')
    .replace(/&(?=[#A-Za-z0-9])/g, '＆')
    .replace(/'/g, '’')
    .replace(/"/g, '”')
    .replace(/`/g, '‘')
    .replace(/\\/g, '/');
}
export function sanitizeDeep(v, depth = 0) {
  if (depth > 12) return null;
  if (typeof v === 'string') return cleanText(v);
  if (Array.isArray(v)) return v.map(x => sanitizeDeep(x, depth + 1));
  if (v && typeof v === 'object') {
    const o = {};
    for (const k of Object.keys(v)) {
      if (k === '__proto__' || k === 'constructor' || k === 'prototype') continue;
      o[cleanText(k)] = sanitizeDeep(v[k], depth + 1);
    }
    return o;
  }
  if (typeof v === 'number' && !Number.isFinite(v)) return 0;
  return v;
}

function json(data, status = 200, extra = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...extra },
  });
}
function err(status, pesan) { return json({ ok: false, error: pesan }, status); }

function getCookie(req, name) {
  const c = req.headers.get('Cookie') || '';
  for (const part of c.split(/;\s*/)) {
    const i = part.indexOf('=');
    if (i > 0 && part.slice(0, i) === name) return part.slice(i + 1);
  }
  return null;
}
function sessionCookie(token, maxAgeSec) {
  return `${SESSION_COOKIE}=${token}; Path=/; HttpOnly; Secure; SameSite=None; Partitioned; Max-Age=${maxAgeSec}`;
}

async function readJson(req) {
  const len = Number(req.headers.get('Content-Length') || 0);
  if (len > 4 * 1024 * 1024) throw new HttpError(413, 'Permintaan terlalu besar.');
  try { return await req.json(); } catch { throw new HttpError(400, 'Format data tidak valid.'); }
}
class HttpError extends Error { constructor(status, msg) { super(msg); this.status = status; } }

const USERNAME_RE = /^[a-z0-9._-]{3,32}$/;
const COLL_RE = /^[A-Za-z_]{1,40}$/;
const UID_RE = /^[A-Za-z0-9_.:-]{1,80}$/;

function validPassword(p) { return typeof p === 'string' && p.length >= 8 && p.length <= 200; }
function validNama(n) { return typeof n === 'string' && n.trim().length >= 1 && n.trim().length <= 80; }

// ── Sesi & otorisasi ──
async function getSessionUser(env, req) {
  // Cookie (normal) atau header Authorization (saat dibuka di dalam halaman GitHub Pages, mis. Safari memblokir cookie pihak ketiga)
  const auth = req.headers.get('Authorization') || '';
  const token = auth.startsWith('Bearer ') ? auth.slice(7).trim() : getCookie(req, SESSION_COOKIE);
  if (!token || token.length < 20 || token.length > 100) return null;
  const th = await sha256Hex(token);
  const row = await env.DB.prepare(
    `SELECT u.username, u.nama, u.role, u.status, s.expires_at
       FROM sessions s JOIN users u ON u.username = s.username
      WHERE s.token_hash = ?`).bind(th).first();
  if (!row) return null;
  if (row.status !== 'Aktif' || row.expires_at < Date.now()) {
    await env.DB.prepare('DELETE FROM sessions WHERE token_hash = ?').bind(th).run();
    return null;
  }
  return { username: row.username, nama: row.nama, role: row.role, tokenHash: th };
}

async function loadMatrix(env) {
  const row = await env.DB.prepare(`SELECT data FROM items WHERE coll='_kv' AND uid='permissionMatrix' AND deleted=0`).first();
  let m = null;
  if (row && row.data) { try { m = JSON.parse(row.data).v; } catch { m = null; } }
  return m && typeof m === 'object' ? m : DEFAULT_MATRIX;
}

function allowed(user, matrix, perms) {
  if (user.role === 'Owner') return true;
  if (perms.includes('*')) return true;
  if (perms.includes('OWNER')) return false;
  const izin = matrix[user.role] || {};
  return perms.some(p => !OWNER_ONLY_PERMS.has(p) && izin[p] === true);
}

function permsFor(coll, uid) {
  if (coll === '_kv') return KV_PERMS[uid] || ['OWNER'];
  return COLL_PERMS[coll] || null;
}

async function audit(env, username, aksi, detail) {
  try {
    await env.DB.prepare('INSERT INTO audit(ts, username, aksi, detail) VALUES (?,?,?,?)')
      .bind(Date.now(), username || null, aksi, detail ? String(detail).slice(0, 500) : null).run();
  } catch { /* audit tidak boleh menggagalkan aksi */ }
}

// ── Rate limit login ──
async function cekLimit(env, keys) {
  const now = Date.now();
  for (const k of keys) {
    const r = await env.DB.prepare('SELECT fails, window_start FROM login_attempts WHERE k = ?').bind(k).first();
    if (r && now - r.window_start < LOGIN_WINDOW_MS && r.fails >= LOGIN_MAX_FAILS) return false;
  }
  return true;
}
async function catatGagal(env, keys) {
  const now = Date.now();
  const stmts = keys.map(k => env.DB.prepare(
    `INSERT INTO login_attempts(k, fails, window_start) VALUES (?, 1, ?)
     ON CONFLICT(k) DO UPDATE SET
       fails = CASE WHEN ? - login_attempts.window_start > ? THEN 1 ELSE login_attempts.fails + 1 END,
       window_start = CASE WHEN ? - login_attempts.window_start > ? THEN ? ELSE login_attempts.window_start END`)
    .bind(k, now, now, LOGIN_WINDOW_MS, now, LOGIN_WINDOW_MS, now));
  await env.DB.batch(stmts);
}
async function resetGagal(env, keys) {
  await env.DB.batch(keys.map(k => env.DB.prepare('DELETE FROM login_attempts WHERE k = ?').bind(k)));
}

async function buatSesi(env, username) {
  const token = randomB64(32);
  const th = await sha256Hex(token);
  const now = Date.now();
  await env.DB.batch([
    env.DB.prepare('DELETE FROM sessions WHERE expires_at < ?').bind(now),
    env.DB.prepare('INSERT INTO sessions(token_hash, username, created_at, expires_at) VALUES (?,?,?,?)')
      .bind(th, username, now, now + SESSION_TTL_MS),
  ]);
  return token;
}

function publicUser(u) { return { username: u.username, nama: u.nama, role: u.role }; }

// ── Handler API ──
async function apiStatus(env, req) {
  const c = await env.DB.prepare('SELECT COUNT(*) AS n FROM users').first();
  const user = await getSessionUser(env, req);
  return json({ ok: true, setupNeeded: (c?.n || 0) === 0, user: user ? publicUser(user) : null });
}

async function apiSetup(env, req) {
  const body = await readJson(req);
  const username = String(body.username || '').trim().toLowerCase();
  const nama = cleanText(String(body.nama || '').trim());
  const password = body.password;
  if (!USERNAME_RE.test(username)) return err(400, 'Username 3–32 karakter: huruf kecil, angka, titik, strip, garis bawah.');
  if (!validNama(nama)) return err(400, 'Nama wajib diisi (maks. 80 karakter).');
  if (!validPassword(password)) return err(400, 'Password minimal 8 karakter.');
  const saltStd = b64(crypto.getRandomValues(new Uint8Array(16)));
  const hash = await hashPassword(password, saltStd, PBKDF2_ITER);
  const now = Date.now();
  // Hanya berhasil kalau tabel users masih kosong (atomik).
  const res = await env.DB.prepare(
    `INSERT INTO users(username, nama, role, status, pw_hash, pw_salt, pw_iter, created_at, updated_at)
     SELECT ?, ?, 'Owner', 'Aktif', ?, ?, ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM users)`)
    .bind(username, nama, hash, saltStd, PBKDF2_ITER, now, now).run();
  if (!res.meta || res.meta.changes !== 1) return err(409, 'Akun Owner sudah pernah dibuat. Silakan login.');
  await audit(env, username, 'setup', 'Akun Owner pertama dibuat');
  const token = await buatSesi(env, username);
  return json({ ok: true, user: { username, nama, role: 'Owner' }, token }, 200, { 'Set-Cookie': sessionCookie(token, SESSION_TTL_MS / 1000) });
}

async function apiLogin(env, req) {
  const body = await readJson(req);
  const username = String(body.username || '').trim().toLowerCase();
  const password = String(body.password || '');
  const ip = req.headers.get('CF-Connecting-IP') || 'unknown';
  const keys = ['ip:' + ip, 'user:' + username.slice(0, 40)];
  if (!(await cekLimit(env, keys))) return err(429, 'Terlalu banyak percobaan login. Coba lagi 15 menit lagi.');
  const gagal = async () => { await catatGagal(env, keys); return err(401, 'Username atau password salah.'); };
  if (!username || !password) return err(400, 'Username dan password wajib diisi.');
  const u = await env.DB.prepare('SELECT * FROM users WHERE username = ?').bind(username).first();
  if (!u) { await hashPassword(password, 'AAAAAAAAAAAAAAAAAAAAAA==', PBKDF2_ITER); return gagal(); }
  const h = await hashPassword(password, u.pw_salt, u.pw_iter);
  if (!timingSafeEqual(h, u.pw_hash)) return gagal();
  if (u.status !== 'Aktif') { await catatGagal(env, keys); return err(403, 'Akun ini dinonaktifkan. Hubungi Owner.'); }
  await resetGagal(env, keys);
  const token = await buatSesi(env, u.username);
  await audit(env, u.username, 'login', ip);
  return json({ ok: true, user: publicUser(u), token }, 200, { 'Set-Cookie': sessionCookie(token, SESSION_TTL_MS / 1000) });
}

async function apiLogout(env, req, user) {
  if (user) await env.DB.prepare('DELETE FROM sessions WHERE token_hash = ?').bind(user.tokenHash).run();
  return json({ ok: true }, 200, { 'Set-Cookie': sessionCookie('x', 0) });
}

async function apiUsers(env, req, user, method, target) {
  if (user.role !== 'Owner') return err(403, 'Hanya Owner yang bisa mengelola akun.');
  if (method === 'GET' && !target) {
    const r = await env.DB.prepare('SELECT username, nama, role, status FROM users ORDER BY created_at').all();
    return json({ ok: true, users: r.results });
  }
  if (method === 'POST' && !target) {
    const b = await readJson(req);
    const username = String(b.username || '').trim().toLowerCase();
    const nama = cleanText(String(b.nama || '').trim());
    const role = String(b.role || '');
    if (!USERNAME_RE.test(username)) return err(400, 'Username 3–32 karakter: huruf kecil, angka, titik, strip, garis bawah.');
    if (!validNama(nama)) return err(400, 'Nama wajib diisi.');
    if (!['Owner', 'Admin', 'Kasir'].includes(role)) return err(400, 'Role tidak dikenal.');
    if (!validPassword(b.password)) return err(400, 'Password minimal 8 karakter.');
    const exist = await env.DB.prepare('SELECT 1 FROM users WHERE username = ?').bind(username).first();
    if (exist) return err(409, 'Username "@' + username + '" sudah dipakai.');
    const salt = b64(crypto.getRandomValues(new Uint8Array(16)));
    const hash = await hashPassword(b.password, salt, PBKDF2_ITER);
    const now = Date.now();
    await env.DB.prepare(`INSERT INTO users(username, nama, role, status, pw_hash, pw_salt, pw_iter, created_at, updated_at)
      VALUES (?,?,?,'Aktif',?,?,?,?,?)`).bind(username, nama, role, hash, salt, PBKDF2_ITER, now, now).run();
    await audit(env, user.username, 'user.create', username + ' (' + role + ')');
    return json({ ok: true });
  }
  if (!target || !USERNAME_RE.test(target)) return err(404, 'Akun tidak ditemukan.');
  const u = await env.DB.prepare('SELECT * FROM users WHERE username = ?').bind(target).first();
  if (!u) return err(404, 'Akun tidak ditemukan.');
  const ownerAktif = await env.DB.prepare(`SELECT COUNT(*) AS n FROM users WHERE role='Owner' AND status='Aktif'`).first();

  if (method === 'PATCH') {
    const b = await readJson(req);
    const sets = [], vals = [];
    if (b.nama !== undefined) {
      const nama = cleanText(String(b.nama).trim());
      if (!validNama(nama)) return err(400, 'Nama wajib diisi.');
      sets.push('nama = ?'); vals.push(nama);
    }
    if (b.role !== undefined) {
      if (!['Owner', 'Admin', 'Kasir'].includes(b.role)) return err(400, 'Role tidak dikenal.');
      if (u.role === 'Owner' && b.role !== 'Owner' && u.status === 'Aktif' && ownerAktif.n <= 1) return err(400, 'Minimal harus ada satu Owner aktif.');
      if (target === user.username && b.role !== 'Owner') return err(400, 'Tidak bisa menurunkan role akun sendiri.');
      sets.push('role = ?'); vals.push(b.role);
    }
    if (b.status !== undefined) {
      if (!['Aktif', 'Nonaktif'].includes(b.status)) return err(400, 'Status tidak dikenal.');
      if (target === user.username && b.status !== 'Aktif') return err(400, 'Tidak bisa menonaktifkan akun sendiri.');
      if (u.role === 'Owner' && b.status !== 'Aktif' && ownerAktif.n <= 1) return err(400, 'Minimal harus ada satu Owner aktif.');
      sets.push('status = ?'); vals.push(b.status);
    }
    let gantiPw = false;
    if (b.password !== undefined && b.password !== '') {
      if (!validPassword(b.password)) return err(400, 'Password minimal 8 karakter.');
      const salt = b64(crypto.getRandomValues(new Uint8Array(16)));
      sets.push('pw_hash = ?', 'pw_salt = ?', 'pw_iter = ?');
      vals.push(await hashPassword(b.password, salt, PBKDF2_ITER), salt, PBKDF2_ITER);
      gantiPw = true;
    }
    if (!sets.length) return err(400, 'Tidak ada perubahan.');
    sets.push('updated_at = ?'); vals.push(Date.now());
    const stmts = [env.DB.prepare(`UPDATE users SET ${sets.join(', ')} WHERE username = ?`).bind(...vals, target)];
    // Ganti password / nonaktif → semua sesi akun itu dicabut (kecuali sesi Owner yang sedang mengubah dirinya sendiri)
    if (gantiPw || b.status === 'Nonaktif' || b.role !== undefined) {
      if (target === user.username) stmts.push(env.DB.prepare('DELETE FROM sessions WHERE username = ? AND token_hash <> ?').bind(target, user.tokenHash));
      else stmts.push(env.DB.prepare('DELETE FROM sessions WHERE username = ?').bind(target));
    }
    await env.DB.batch(stmts);
    await audit(env, user.username, 'user.update', target + ' ' + JSON.stringify({ nama: b.nama !== undefined, role: b.role, status: b.status, password: gantiPw }));
    return json({ ok: true });
  }
  if (method === 'DELETE') {
    if (target === user.username) return err(400, 'Tidak bisa menghapus akun yang sedang login.');
    if (u.role === 'Owner' && ownerAktif.n <= 1 && u.status === 'Aktif') return err(400, 'Owner terakhir tidak bisa dihapus.');
    await env.DB.batch([
      env.DB.prepare('DELETE FROM sessions WHERE username = ?').bind(target),
      env.DB.prepare('DELETE FROM users WHERE username = ?').bind(target),
    ]);
    await audit(env, user.username, 'user.delete', target);
    return json({ ok: true });
  }
  return err(405, 'Metode tidak didukung.');
}

async function apiPull(env, req, url, user) {
  const since = Math.max(0, parseInt(url.searchParams.get('since') || '0', 10) || 0);
  const limit = Math.min(PULL_LIMIT_MAX, Math.max(1, parseInt(url.searchParams.get('limit') || '1000', 10) || 1000));
  const r = await env.DB.prepare(
    'SELECT coll, uid, data, ver, seq, deleted FROM items WHERE seq > ? ORDER BY seq LIMIT ?').bind(since, limit).all();
  const raw = r.results || [];
  const matrix = await loadMatrix(env);
  const boleh = x => {
    const rahasia = x.coll === '_kv' ? SECRET_READ_KV[x.uid] : SECRET_READ_COLL[x.coll];
    return !rahasia || allowed(user, matrix, rahasia);
  };
  const items = raw.filter(boleh).map(x => ({ coll: x.coll, uid: x.uid, ver: x.ver, seq: x.seq, deleted: !!x.deleted, data: x.data ? JSON.parse(x.data) : null }));
  // seq terbesar yang sudah diproses (termasuk yang disaring) supaya klien tidak mengulang dari awal
  const lastSeq = raw.length ? raw[raw.length - 1].seq : since;
  const m = await env.DB.prepare(`SELECT v FROM meta WHERE k='seq'`).first();
  return json({ ok: true, items, maxSeq: m ? m.v : 0, lastSeq, more: raw.length === limit });
}

async function apiPush(env, req, user) {
  const body = await readJson(req);
  const ops = Array.isArray(body.ops) ? body.ops : null;
  if (!ops || ops.length === 0) return err(400, 'Tidak ada data yang dikirim.');
  if (ops.length > MAX_OPS_PER_PUSH) return err(413, 'Terlalu banyak perubahan dalam satu kiriman.');
  const matrix = await loadMatrix(env);
  const seen = new Set();
  const clean = [];
  for (const op of ops) {
    const coll = String(op.coll || ''), uid = String(op.uid || '');
    if (!COLL_RE.test(coll) || !UID_RE.test(uid)) return err(400, 'Kunci data tidak valid.');
    const key = coll + '|' + uid;
    if (seen.has(key)) return err(400, 'Data ganda dalam satu kiriman: ' + key);
    seen.add(key);
    const perms = permsFor(coll, uid);
    if (!perms) return err(400, 'Koleksi tidak dikenal: ' + coll);
    if (!allowed(user, matrix, perms)) return err(403, 'Akun Anda tidak punya izin untuk mengubah data "' + (coll === '_kv' ? uid : coll) + '".');
    const base = Number.isInteger(op.base) && op.base >= 0 ? op.base : 0;
    let dataStr = null;
    if (!op.del) {
      if (op.data === undefined) return err(400, 'Data kosong.');
      let data = sanitizeDeep(op.data);
      if (coll === '_kv' && uid === 'permissionMatrix') data = sanitizeMatrix(data);
      dataStr = JSON.stringify(data);
      if (dataStr.length > MAX_ITEM_BYTES) return err(413, 'Satu record terlalu besar (' + coll + ').');
    }
    clean.push({ coll, uid, base, del: !!op.del, dataStr });
  }

  const db = env.DB;
  const now = Date.now();
  const stmts = [db.prepare(`UPDATE meta SET v = v + 1 WHERE k = 'seq'`)];
  for (const c of clean) {
    stmts.push(db.prepare(
      `INSERT INTO sync_guard(ok) SELECT CASE WHEN COALESCE((SELECT ver FROM items WHERE coll = ? AND uid = ?), 0) = ? THEN 1 ELSE 0 END`)
      .bind(c.coll, c.uid, c.base));
    if (c.del) {
      stmts.push(db.prepare(
        `UPDATE items SET deleted = 1, data = NULL, ver = ver + 1, seq = (SELECT v FROM meta WHERE k='seq'), updated_by = ?, updated_at = ?
          WHERE coll = ? AND uid = ?`).bind(user.username, now, c.coll, c.uid));
    } else {
      stmts.push(db.prepare(
        `INSERT INTO items(coll, uid, data, ver, seq, deleted, updated_by, updated_at)
         VALUES (?, ?, ?, 1, (SELECT v FROM meta WHERE k='seq'), 0, ?, ?)
         ON CONFLICT(coll, uid) DO UPDATE SET data = excluded.data, ver = items.ver + 1, seq = excluded.seq,
           deleted = 0, updated_by = excluded.updated_by, updated_at = excluded.updated_at`)
        .bind(c.coll, c.uid, c.dataStr, user.username, now));
    }
  }
  stmts.push(db.prepare('DELETE FROM sync_guard'));
  try {
    await db.batch(stmts);
  } catch (e) {
    const msg = String(e && e.message || e);
    if (/CHECK constraint failed/i.test(msg)) {
      // Konflik versi: kirim kondisi terbaru record yang bentrok agar klien bisa menggabungkan
      const conflicts = [];
      for (const c of clean) {
        const row = await db.prepare('SELECT coll, uid, data, ver, seq, deleted FROM items WHERE coll = ? AND uid = ?').bind(c.coll, c.uid).first();
        const ver = row ? row.ver : 0;
        if (ver !== c.base) conflicts.push(row
          ? { coll: row.coll, uid: row.uid, ver: row.ver, seq: row.seq, deleted: !!row.deleted, data: row.data ? JSON.parse(row.data) : null }
          : { coll: c.coll, uid: c.uid, ver: 0, seq: 0, deleted: true, data: null });
      }
      return json({ ok: false, conflict: true, conflicts }, 409);
    }
    throw e;
  }
  const m = await db.prepare(`SELECT v FROM meta WHERE k='seq'`).first();
  const seq = m.v;
  const vers = {};
  const r = await db.prepare('SELECT coll, uid, ver FROM items WHERE seq = ?').bind(seq).all();
  for (const x of r.results || []) vers[x.coll + '|' + x.uid] = x.ver;
  return json({ ok: true, seq, vers });
}

function sanitizeMatrix(data) {
  const v = data && data.v;
  const out = { Admin: {}, Kasir: {} };
  for (const role of ['Admin', 'Kasir']) {
    const src = (v && v[role]) || {};
    for (const k of Object.keys(DEFAULT_MATRIX[role])) out[role][k] = OWNER_ONLY_PERMS.has(k) ? false : src[k] === true;
  }
  return { v: out };
}

function securityHeaders(h, isHtml) {
  h.set('X-Content-Type-Options', 'nosniff');
  h.set('Referrer-Policy', 'same-origin');
  h.set('Permissions-Policy', 'camera=(), microphone=(), geolocation=()');
  h.set('Strict-Transport-Security', 'max-age=31536000');
  if (isHtml) {
    h.set('Content-Security-Policy', [
      "default-src 'self'",
      "script-src 'self' 'unsafe-inline'",
      "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
      "font-src 'self' https://fonts.gstatic.com",
      "img-src 'self' data: blob:",
      "connect-src 'self'",
      "frame-ancestors 'self' https://hsans-din.github.io",
      "base-uri 'none'",
      "form-action 'self'",
      "object-src 'none'",
    ].join('; '));
    h.set('Cache-Control', 'no-cache');
  }
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const path = url.pathname;
    try {
      if (path.startsWith('/api/')) {
        const method = req.method;
        if (method !== 'GET' && method !== 'HEAD') {
          // Perlindungan CSRF: wajib header khusus + Origin harus sama
          if (req.headers.get('X-SB-Request') !== '1') return err(403, 'Permintaan ditolak.');
          const origin = req.headers.get('Origin');
          if (origin && origin !== url.origin) return err(403, 'Asal permintaan tidak diizinkan.');
        }
        if (path === '/api/health') return json({ ok: true });
        if (path === '/api/status' && method === 'GET') return apiStatus(env, req);
        if (path === '/api/setup' && method === 'POST') return apiSetup(env, req);
        if (path === '/api/login' && method === 'POST') return apiLogin(env, req);

        const user = await getSessionUser(env, req);
        if (path === '/api/logout' && method === 'POST') return apiLogout(env, req, user);
        if (!user) return err(401, 'Sesi berakhir. Silakan login kembali.');

        if (path === '/api/me' && method === 'GET') return json({ ok: true, user: publicUser(user) });
        if (path === '/api/sync' && method === 'GET') return apiPull(env, req, url, user);
        if (path === '/api/sync' && method === 'POST') return apiPush(env, req, user);
        const um = path.match(/^\/api\/users(?:\/([^/]+))?$/);
        if (um) return apiUsers(env, req, user, method, um[1] ? decodeURIComponent(um[1]).toLowerCase() : null);
        return err(404, 'Endpoint tidak ditemukan.');
      }

      // Aset statis (index.html, vendor/) + header keamanan
      const res = await env.ASSETS.fetch(req);
      const out = new Response(res.body, res);
      const ct = out.headers.get('Content-Type') || '';
      securityHeaders(out.headers, ct.includes('text/html'));
      return out;
    } catch (e) {
      if (e instanceof HttpError) return err(e.status, e.message);
      console.error('Unhandled', e && e.stack || e);
      return err(500, 'Terjadi kesalahan di server. Coba lagi.');
    }
  },
};
