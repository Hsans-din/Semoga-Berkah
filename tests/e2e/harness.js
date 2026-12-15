// Menjalankan index.html hasil build di jsdom, terhubung ke Worker sungguhan (D1 tiruan SQLite).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { JSDOM, VirtualConsole } from 'jsdom';
import worker from '../../src/worker.js';

const here = path.dirname(fileURLToPath(import.meta.url));
export const HTML = path.join(here, '..', '..', 'public', 'index.html');
export const sleep = ms => new Promise(r => setTimeout(r, ms));

export async function boot(env, opts = {}) {
  const html = fs.readFileSync(HTML, 'utf8');
  const errors = [];
  const vc = new VirtualConsole();
  vc.on('jsdomError', e => { const m = (e.detail && e.detail.message) || e.message; if (/Not implemented: navigation/.test(m)) { errors.__nav = (errors.__nav || 0) + 1; return; } errors.push(m); });
  vc.on('error', (...a) => errors.push('console.error: ' + a.join(' ')));
  let cookie = opts.cookie || '';
  const ip = opts.ip || '30.0.0.1';
  const log = [];
  const dom = new JSDOM(html, {
    runScripts: 'dangerously', pretendToBeVisual: true, virtualConsole: vc, url: 'https://app.test/',
    beforeParse(window) {
      // SheetJS dipalsukan: kode vendor tidak dieksekusi di tes
      window.XLSX = {
        utils: {
          book_new: () => ({ SheetNames: [], Sheets: {} }), json_to_sheet: () => ({}), aoa_to_sheet: () => ({}),
          book_append_sheet: (wb, ws, n) => { wb.SheetNames.push(n); wb.Sheets[n] = ws; },
          sheet_to_json: () => (window.__xlsxRows || []), decode_range: () => ({ s: { r: 0, c: 0 }, e: { r: 0, c: 0 } }),
        },
        writeFile: (wb, name) => { (window.__exports = window.__exports || []).push({ name, wb }); },
        read: () => ({ SheetNames: ['S'], Sheets: { S: {} } }),
      };
      if (opts.fakeNow) {
        const Real = window.Date; const off = new Real(opts.fakeNow).getTime() - Real.now();
        window.__shift = 0;
        class FD extends Real {
          constructor(...a) { if (a.length === 0) super(Real.now() + off + window.__shift); else super(...a); }
          static now() { return Real.now() + off + window.__shift; }
        }
        window.Date = FD;
      }
      window.fetch = async (p, init = {}) => {
        const method = (init.method || 'GET').toUpperCase();
        const h = { 'CF-Connecting-IP': ip, ...(init.headers || {}) };
        if (cookie) h.Cookie = cookie;
        if (method !== 'GET') h.Origin = 'https://app.test';
        const res = await worker.fetch(new Request('https://app.test' + p, { method, headers: h, body: init.body }), env);
        const sc = res.headers.get('Set-Cookie');
        if (sc) { const m = /sb_sess=([^;]*)/.exec(sc); if (m) cookie = m[1] ? 'sb_sess=' + m[1] : ''; }
        log.push(method + ' ' + p + ' -> ' + res.status);
        return res;
      };
      window.Element.prototype.scrollIntoView = function () {};
      window.alert = m => { (window.__alerts = window.__alerts || []).push(String(m)); };
      window.prompt = () => null;
      window.confirm = () => true;
      window.print = () => {};
      window.addEventListener('error', e => errors.push('window.error: ' + e.message));
      window.addEventListener('unhandledrejection', e => errors.push('unhandledrejection: ' + (e.reason && e.reason.message || e.reason)));
    },
  });
  const w = dom.window;
  const ev = code => w.eval(code);
  const $ = id => w.document.getElementById(id);
  const set = (id, v) => { const el = $(id); if (!el) throw new Error('tidak ada elemen #' + id); el.value = v; };
  const klik = async (id, ms = 450) => { $(id).click(); await sleep(ms); };
  return { w, dom, ev, $, set, klik, errors, log, sleep, getCookie: () => cookie, close: () => { try { w.close(); } catch (e) {} } };
}

/** Siapkan app terlogin sebagai Owner (setup pertama kali). */
export async function masukOwner(env, opts = {}) {
  const app = await boot(env, opts);
  await sleep(250);
  if (app.$('setup-box').style.display !== 'none') {
    app.set('setup-nama', 'Pak Haji'); app.set('setup-username', 'owner');
    app.set('setup-password', 'rahasia-123'); app.set('setup-password2', 'rahasia-123');
    app.w.doSetup();
  } else {
    app.set('login-username', 'owner'); app.set('login-password', 'rahasia-123'); app.w.doLogin();
  }
  await sleep(700);
  return app;
}
