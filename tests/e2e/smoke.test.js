import test from 'node:test';
import assert from 'node:assert/strict';
import { buatServer } from '../harness.js';
import { boot, masukOwner, sleep } from './harness.js';

test('halaman termuat tanpa error runtime & tampil form setup', async () => {
  const { env } = buatServer();
  const app = await boot(env);
  await sleep(300);
  assert.deepEqual(app.errors, []);
  assert.notEqual(app.$('setup-box').style.display, 'none');
  assert.equal(app.$('login-form-box').style.display, 'none');
  assert.ok(app.ev('typeof daftarAkun') === 'object');
  assert.equal(app.ev('daftarAkun.some(a=>a.password)'), false, 'tidak boleh ada password tertanam');
  app.close();
});

test('setup Owner → masuk aplikasi, tidak ada error', async () => {
  const { env } = buatServer();
  const app = await masukOwner(env);
  assert.deepEqual(app.errors, []);
  assert.equal(app.ev('currentUser.role'), 'Owner');
  assert.equal(app.$('login-screen').style.display, 'none');
  assert.match(app.$('app-user-name').textContent, /Pak Haji/);
  app.close();
});
