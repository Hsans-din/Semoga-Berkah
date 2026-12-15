import test from 'node:test';
import assert from 'node:assert/strict';
import { buatServer } from '../harness.js';
import { masukOwner, sleep } from './harness.js';

async function giling(a, { nama = 'Pak Slamet', kg = '250', status = 'Lunas', metode = 'Tunai', dibayar = '', tanggal } = {}) {
  a.set('giling-nama', nama); a.set('giling-tanggal', tanggal || a.ev('_todaySim()'));
  a.set('giling-kg', kg); a.set('giling-metode', metode); a.set('giling-status', status);
  a.w.onGilingFieldsChange && a.w.onGilingFieldsChange();
  if (dibayar) a.set('giling-dibayar', dibayar);
  a.w.simpanGiling(a.$('giling-nama').closest('.box').querySelector('button.btn')); await sleep(700);
}

test('giling: total dibulatkan, tarif dikunci, desimal koma', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  assert.equal(a.ev('HARGA_GILING_PER_KG'), 1200);
  await giling(a, { kg: '12,3' });
  const t = a.ev('JSON.parse(JSON.stringify(semuaTransaksiGiling[0]))');
  assert.equal(t.kg, 12.3); assert.equal(t.total, 14760, 'tanpa derau floating 14760.000000000002'); assert.equal(t.tarif, 1200);
  assert.equal(t.kasir, 'Pak Haji');
  // tarif berubah → edit transaksi lama tidak ikut berubah harganya
  a.ev('HARGA_GILING_PER_KG = 2000');
  a.set('edit-id', t.id); a.set('edit-nama', 'Pak Slamet'); a.set('edit-kg', '20'); a.set('edit-metode', 'Tunai'); a.set('edit-status', 'Lunas');
  a.w.simpanEditTransaksi(null); await sleep(700);
  assert.equal(a.ev('semuaTransaksiGiling[0].total'), 24000, '20kg × tarif asli 1200');
  assert.deepEqual(a.errors, []);
  a.close();
});

test('giling: piutang → bayar sebagian → lunas, kelebihan bayar ditolak, tidak bisa edit ke Piutang setelah cicilan', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  await giling(a, { kg: '100', status: 'Piutang' }); // 120.000
  const id = a.ev('semuaTransaksiGiling[0].id');
  assert.equal(a.ev('semuaTransaksiGiling[0].sisa'), 120000);
  a.set('bayar-id', id); a.set('bayar-nominal', '200.000');
  a.w.simpanPembayaran(null); await sleep(300);
  assert.ok(a.w.__alerts.some(m => /melebihi sisa/.test(m)));
  assert.equal(a.ev('riwayatPembayaran.length'), 0);
  a.set('bayar-nominal', '50.000'); a.w.simpanPembayaran(null); await sleep(700);
  assert.equal(a.ev('semuaTransaksiGiling[0].sisa'), 70000);
  assert.equal(a.ev('semuaTransaksiGiling[0].status'), 'Kurang Bayar');
  // edit ke Piutang ditolak karena cicilan sudah ada
  a.set('edit-id', id); a.set('edit-nama', 'X'); a.set('edit-kg', '100'); a.set('edit-metode', 'Tunai'); a.set('edit-status', 'Piutang');
  a.w.simpanEditTransaksi(null); await sleep(300);
  assert.ok(a.w.__alerts.some(m => /cicilan/.test(m)));
  assert.equal(a.ev('semuaTransaksiGiling[0].dibayar'), 50000);
  // hapus ditolak bila ada cicilan
  a.w.hapusTransaksi(id); a.$('confirm-yes-btn').click(); await sleep(300);
  assert.equal(a.ev('semuaTransaksiGiling.length'), 1);
  a.set('bayar-nominal', '70.000'); a.w.simpanPembayaran(null); await sleep(700);
  assert.equal(a.ev('semuaTransaksiGiling[0].status'), 'Lunas');
  assert.equal(a.ev('semuaTransaksiGiling[0].sisa'), 0);
  a.close();
});

test('giling mode sekam otomatis: stok ikut bertambah, hapus transaksi mengembalikannya', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  a.ev("skMode = 'otomatis'; skRasio = 10;");
  await giling(a, { kg: '200' });
  assert.equal(a.ev('stokSekamKasar'), 20);
  const id = a.ev('semuaTransaksiGiling[0].id');
  a.w.hapusTransaksi(id); a.$('confirm-yes-btn').click(); await sleep(500);
  assert.equal(a.ev('semuaTransaksiGiling.length'), 0);
  assert.equal(a.ev('stokSekamKasar'), 0, 'efek otomatis dibatalkan');
  assert.equal(a.ev('sekamKasarLog.length'), 0);
  a.close();
});

test('bagi hasil: baris pengeluaran dibuat otomatis, persen lama tidak ditulis ulang, baris basi dibersihkan', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  await giling(a, { kg: '1000' }); // 1.200.000 × 35% = 420.000
  a.w.hitungDashboardStats();
  const bh = () => a.ev("JSON.parse(JSON.stringify(semuaPengeluaran.filter(p=>p.id.startsWith('BH-'))))");
  assert.equal(bh().length, 1);
  assert.equal(bh()[0].nominal, 420000); assert.equal(bh()[0].persen, 35);
  // ubah persen → hari lampau tetap 35%
  a.ev('BAGI_HASIL_PERSEN = 50'); a.w.hitungDashboardStats();
  assert.equal(bh()[0].nominal, 420000);
  // basis tampilan tidak mengubah pengeluaran
  a.set('bh-dari', '2020-01-01'); a.set('bh-sampai', '2099-12-31'); a.set('bh-basis', 'kas'); a.w.hitungBagiHasil();
  assert.equal(bh()[0].nominal, 420000);
  // hapus transaksi → baris BH hilang
  const id = a.ev('semuaTransaksiGiling[0].id');
  a.w.hapusTransaksi(id); a.$('confirm-yes-btn').click(); await sleep(400);
  assert.equal(bh().length, 0);
  a.close();
});

test('harga berjadwal: berlaku mulai tanggalnya, riwayat tersimpan, tarif lama tetap sampai hari H', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env, { fakeNow: Date.now() });
  const hariIni = a.ev('_todaySim()');
  const besok = a.ev('addDays(_todaySim(), 1)');
  a.set('harga-jenis', 'giling'); a.set('harga-tanggal', besok); a.set('harga-nominal', '1.500');
  a.w.simpanHarga(null); await sleep(700);
  assert.equal(a.ev('HARGA_GILING_PER_KG'), 1200, 'belum berlaku');
  assert.equal(a.ev('jadwalHarga.length'), 1);
  a.set('harga-tanggal', hariIni); a.set('harga-nominal', '1.300'); a.w.simpanHarga(null); await sleep(700);
  assert.equal(a.ev('HARGA_GILING_PER_KG'), 1300, 'tarif yang berlaku hari ini');
  // maju satu hari → tarif besok otomatis berlaku
  a.w.__shift = 86400000; a.w.terapkanJadwalHarga();
  assert.equal(a.ev('HARGA_GILING_PER_KG'), 1500);
  a.w.renderRiwayatHarga();
  assert.equal(a.$('tabel-riwayat-giling').rows.length, 3, 'header + 2 riwayat');
  // sekam & beras: jenis lain juga mengikuti
  a.set('harga-jenis', 'beras_jual'); a.set('harga-tanggal', hariIni); a.set('harga-nominal', '12.000'); a.w.simpanHarga(null); await sleep(500);
  assert.equal(a.ev('HARGA.beras_jual'), 12000);
  a.close();
});

test('tanggal & zona waktu: addDays tidak mundur sehari di WIB', async () => {
  const { env } = buatServer();
  const a = await masukOwner(env);
  assert.equal(a.ev("addDays('2026-12-15', 0)"), '2026-12-15');
  assert.equal(a.ev("addDays('2026-12-15', 3)"), '2026-12-18');
  assert.equal(a.ev("addDays('2026-12-31', 1)"), '2027-01-01');
  assert.equal(a.ev("addDays('2026-03-01', -1)"), '2026-02-28');
  a.close();
});
