from datetime import datetime
import os
import re
import unittest
from unittest.mock import patch
from werkzeug.security import generate_password_hash

import app as app_module
from models import User
from pdf_service import buat_kwitansi_pdf, buat_laporan_penjualan_pdf


class TestUserModel(unittest.TestCase):
    def test_user_valid(self):
        u = User('kasir1', 'hash123', 'Kasir Satu', 'kasir')
        self.assertEqual(u.username, 'kasir1')
        self.assertEqual(u.role, 'kasir')

    def test_user_role_invalid_gagal(self):
        with self.assertRaises(ValueError):
            User('kasir1', 'hash123', 'Kasir Satu', 'superadmin')

    def test_user_kosong_gagal(self):
        with self.assertRaises(ValueError):
            User('   ', 'hash123', 'Nama')


class TestPdfService(unittest.TestCase):
    def test_kwitansi_penjualan_pdf_valid(self):
        data = {
            'jenis': 'penjualan',
            'id': 12,
            'tanggal': datetime(2026, 12, 6, 14, 30),
            'jumlah': 3,
            'harga_satuan': 5000,
            'total': 15000,
            'bayar': 20000,
            'kembalian': 5000,
            'kode_barang': 'BRG01',
            'nama_barang': 'Pulpen Gel',
            'merk': 'Snowman',
            'nama_orang': 'Budi Santoso',
            'telepon_orang': '08123456789',
            'alamat_orang': 'Jl. Merdeka No. 10',
        }
        pdf_bytes = buat_kwitansi_pdf(data, nama_kasir='Bos Admin')
        self.assertTrue(pdf_bytes.startswith(b'%PDF'))
        self.assertGreater(len(pdf_bytes), 1000)

    def test_kwitansi_pembelian_pdf_valid(self):
        data = {
            'jenis': 'pembelian',
            'id': 7,
            'tanggal': datetime(2026, 12, 6, 10, 0),
            'jumlah': 20,
            'harga_satuan': 2500,
            'total': 50000,
            'bayar': 50000,
            'kembalian': 0,
            'kode_barang': 'BRG02',
            'nama_barang': 'Buku Tulis',
            'merk': 'Sidu',
            'nama_orang': 'PT Sumber Jaya',
            'telepon_orang': '021555000',
            'alamat_orang': 'Kawasan Industri',
        }
        pdf_bytes = buat_kwitansi_pdf(data, nama_kasir='Kasir Andalan')
        self.assertTrue(pdf_bytes.startswith(b'%PDF'))

    def test_laporan_penjualan_pdf_harian_bulanan_tahunan(self):
        sample_items = [
            {
                'id': 1,
                'tanggal': datetime(2026, 12, 6, 9, 15),
                'kode_barang': 'BRG01',
                'nama_barang': 'Pulpen Gel',
                'harga_beli': 2000,
                'nama_orang': 'Budi',
                'jumlah': 4,
                'harga_satuan': 3500,
                'total': 14000,
                'bayar': 15000,
                'kembalian': 1000,
            }
        ]
        for periode, label, nilai in [
            ('harian', '06 Desember 2026', '2026-12-06'),
            ('bulanan', 'Desember 2026', '2026-12'),
            ('tahunan', 'Tahun 2026', '2026'),
        ]:
            laporan = {
                'periode': periode,
                'nilai_filter': nilai,
                'label_periode': label,
                'ringkasan': {
                    'total_transaksi': 1,
                    'total_unit': 4,
                    'total_omzet': 14000,
                    'total_modal': 8000,
                    'estimasi_laba': 6000,
                    'rata_rata': 14000,
                },
                'rekap': [
                    {'label': 'Rekap 1', 'total_transaksi': 1, 'total_unit': 4, 'total_omzet': 14000}
                ],
                'produk_terlaris': [
                    {'kode_barang': 'BRG01', 'nama_barang': 'Pulpen Gel', 'total_unit': 4, 'total_omzet': 14000}
                ],
                'items': sample_items,
            }
            pdf_bytes = buat_laporan_penjualan_pdf(laporan, nama_pencetak='Bos Admin')
            self.assertTrue(pdf_bytes.startswith(b'%PDF'))


class TestFlaskAuthAndRoutes(unittest.TestCase):
    def setUp(self):
        app_module.app.config['TESTING'] = True
        self.client = app_module.app.test_client()

    def _get_csrf(self, path='/login'):
        res = self.client.get(path)
        html = res.get_data(as_text=True)
        match = re.search(r'name="_csrf_token"\s+value="([^"]+)"', html)
        return match.group(1) if match else ''

    def test_redirect_to_login_when_unauthenticated(self):
        res = self.client.get('/')
        self.assertEqual(res.status_code, 302)
        self.assertIn('/login', res.headers['Location'])

    def test_login_logout_dan_dashboard(self):
        fake_user = {
            'id': 1,
            'username': 'admin',
            'password_hash': generate_password_hash('admin123', method='pbkdf2:sha256'),
            'nama_lengkap': 'Bos Admin',
            'role': 'admin',
        }
        fake_dashboard = {
            'total_barang': 2,
            'total_stok': 15,
            'nilai_persediaan': 30000,
            'total_pelanggan': 1,
            'total_supplier': 1,
            'total_penjualan': 1,
            'omzet_penjualan': 14000,
            'total_pembelian': 0,
            'total_belanja': 0,
            'riwayat_terbaru': [],
        }
        csrf = self._get_csrf('/login')
        with patch.object(app_module.user_repo, 'cari_username', return_value=fake_user), \
             patch.object(app_module.laporan_repo, 'dashboard', return_value=fake_dashboard):
            res = self.client.post(
                '/login',
                data={'_csrf_token': csrf, 'username': 'admin', 'password': 'admin123'},
                follow_redirects=True,
            )
            self.assertEqual(res.status_code, 200)
            self.assertIn('Dashboard Administrator', res.get_data(as_text=True))

        # Logout requires CSRF
        csrf_dash = self._get_csrf('/') if False else csrf
        with self.client.session_transaction() as sess:
            csrf_sess = sess['_csrf_token']
        res_out = self.client.post('/logout', data={'_csrf_token': csrf_sess}, follow_redirects=False)
        self.assertEqual(res_out.status_code, 302)
        self.assertIn('/login', res_out.headers['Location'])

    def test_route_kwitansi_dan_laporan_pdf(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['username'] = 'admin'
            sess['nama_lengkap'] = 'Bos Admin'
            sess['role'] = 'admin'
            sess['_csrf_token'] = 'token-uji'

        fake_detail = {
            'jenis': 'penjualan',
            'id': 5,
            'tanggal': datetime(2026, 12, 6, 15, 0),
            'jumlah': 2,
            'harga_satuan': 5000,
            'total': 10000,
            'bayar': 10000,
            'kembalian': 0,
            'kode_barang': 'BRG01',
            'nama_barang': 'Pulpen',
            'merk': 'Snowman',
            'nama_orang': 'Budi',
            'telepon_orang': '0812',
            'alamat_orang': 'Jl. A',
        }
        fake_laporan = {
            'periode': 'bulanan',
            'nilai_filter': '2026-12',
            'label_periode': 'Desember 2026',
            'ringkasan': {
                'total_transaksi': 0, 'total_unit': 0, 'total_omzet': 0,
                'total_modal': 0, 'estimasi_laba': 0, 'rata_rata': 0,
            },
            'rekap': [],
            'produk_terlaris': [],
            'items': [],
        }

        with patch.object(app_module.laporan_repo, 'detail_transaksi', return_value=fake_detail):
            res_kw = self.client.get('/transaksi/penjualan/5/kwitansi')
            self.assertEqual(res_kw.status_code, 200)
            self.assertEqual(res_kw.mimetype, 'application/pdf')
            self.assertTrue(res_kw.data.startswith(b'%PDF'))

        with patch.object(app_module.laporan_repo, 'laporan_penjualan', return_value=fake_laporan):
            res_html = self.client.get('/laporan/penjualan?periode=bulanan&bulan=2026-12')
            self.assertEqual(res_html.status_code, 200)
            self.assertIn('Desember 2026', res_html.get_data(as_text=True))

            res_pdf = self.client.get('/laporan/penjualan/pdf?periode=bulanan&bulan=2026-12&download=1')
            self.assertEqual(res_pdf.status_code, 200)
            self.assertEqual(res_pdf.mimetype, 'application/pdf')
            self.assertTrue(res_pdf.data.startswith(b'%PDF'))

    def test_render_semua_halaman_utama(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['username'] = 'admin'
            sess['nama_lengkap'] = 'Bos Admin'
            sess['role'] = 'admin'
            sess['_csrf_token'] = 'token-uji'

        sample_barang = [{
            'id': 1, 'kode_barang': 'BRG01', 'nama': 'Pulpen', 'merk': 'Snowman',
            'harga_beli': 2000, 'harga_jual': 3500, 'stok': 10,
        }]
        sample_orang = [{'id': 1, 'nama': 'Budi', 'telepon': '0812', 'alamat': 'Jl. A'}]
        sample_riwayat = [{
            'id': 1, 'tanggal': datetime(2026, 12, 6, 10, 0),
            'kode_barang': 'BRG01', 'nama_barang': 'Pulpen', 'nama_orang': 'Budi',
            'jumlah': 2, 'harga_satuan': 3500, 'total': 7000, 'bayar': 10000, 'kembalian': 3000,
        }]
        sample_dash = {
            'total_barang': 1, 'total_stok': 10, 'nilai_persediaan': 20000,
            'total_pelanggan': 1, 'total_supplier': 1, 'total_penjualan': 1,
            'omzet_penjualan': 7000, 'total_pembelian': 0, 'total_belanja': 0,
            'riwayat_terbaru': [{
                'jenis': 'penjualan', 'id': 1, 'tanggal': datetime(2026, 12, 6, 10, 0),
                'nama_barang': 'Pulpen', 'nama_orang': 'Budi', 'jumlah': 2, 'total': 7000,
            }],
        }
        sample_laporan = {
            'periode': 'tahunan', 'nilai_filter': '2026', 'label_periode': 'Tahun 2026',
            'ringkasan': {
                'total_transaksi': 1, 'total_unit': 2, 'total_omzet': 7000,
                'total_modal': 4000, 'estimasi_laba': 3000, 'rata_rata': 7000,
            },
            'rekap': [{'label': 'Desember', 'total_transaksi': 1, 'total_unit': 2, 'total_omzet': 7000}],
            'produk_terlaris': [{'kode_barang': 'BRG01', 'nama_barang': 'Pulpen', 'total_unit': 2, 'total_omzet': 7000}],
            'items': sample_riwayat,
        }

        with patch.object(app_module.laporan_repo, 'dashboard', return_value=sample_dash), \
             patch.object(app_module.barang_repo, 'semua', return_value=sample_barang), \
             patch.object(app_module.pelanggan_repo, 'semua', return_value=sample_orang), \
             patch.object(app_module.supplier_repo, 'semua', return_value=sample_orang), \
             patch.object(app_module.laporan_repo, 'riwayat', return_value=sample_riwayat), \
             patch.object(app_module.laporan_repo, 'laporan_penjualan', return_value=sample_laporan):
            for path in (
                '/', '/masterbarang', '/masterpelanggan', '/mastersupplier',
                '/transaksi/penjualan', '/transaksi/pembelian',
                '/laporan/penjualan?periode=tahunan&tahun=2026',
            ):
                res = self.client.get(path)
                self.assertEqual(res.status_code, 200, f'Gagal render {path}')
                self.assertIn('<svg', res.get_data(as_text=True))

    def test_register_akun_baru_dan_validasi(self):
        csrf = self._get_csrf('/register')
        with patch.object(app_module.user_repo, 'cari_username', return_value=None), \
             patch.object(app_module.user_repo, 'simpan', return_value=3) as mock_simpan:
            res = self.client.post(
                '/register',
                data={
                    '_csrf_token': csrf,
                    'nama_lengkap': 'Siti Kasir',
                    'username': 'sitikasir',
                    'password': 'password123',
                    'konfirmasi_password': 'password123',
                },
                follow_redirects=True,
            )
            self.assertEqual(res.status_code, 200)
            mock_simpan.assert_called_once()
            saved_user = mock_simpan.call_args[0][0]
            self.assertEqual(saved_user.role, 'kasir')
            self.assertIn('alert nb-alert', res.get_data(as_text=True))
            self.assertIn('nb-alert-close', res.get_data(as_text=True))

    def test_rbac_menu_dan_akses_kasir_vs_admin(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'kasir'
            sess['nama_lengkap'] = 'Petugas Kasir'
            sess['role'] = 'kasir'
            sess['_csrf_token'] = 'token-kasir'

        sample_dash = {
            'total_barang': 1, 'total_stok': 5, 'nilai_persediaan': 10000,
            'total_pelanggan': 1, 'total_supplier': 1, 'total_penjualan': 1,
            'omzet_penjualan': 7000, 'total_pembelian': 1, 'total_belanja': 5000,
            'riwayat_terbaru': [],
        }
        with patch.object(app_module.laporan_repo, 'dashboard', return_value=sample_dash), \
             patch.object(app_module.barang_repo, 'semua', return_value=[]):
            res_dash = self.client.get('/')
            html_dash = res_dash.get_data(as_text=True)
            self.assertEqual(res_dash.status_code, 200)
            self.assertIn('Cek Stok', html_dash)
            self.assertNotIn('href="/mastersupplier"', html_dash)
            self.assertNotIn('href="/transaksi/pembelian"', html_dash)
            self.assertNotIn('href="/laporan/penjualan"', html_dash)
            self.assertNotIn('href="/pengguna"', html_dash)

            res_brg = self.client.get('/masterbarang')
            self.assertNotIn('Tambah Barang Baru', res_brg.get_data(as_text=True))

        # Kasir ditolak saat mencoba fitur khusus Admin
        for admin_only in ('/mastersupplier', '/transaksi/pembelian', '/laporan/penjualan', '/pengguna'):
            res_block = self.client.get(admin_only, follow_redirects=False)
            self.assertEqual(res_block.status_code, 302)

        res_post_brg = self.client.post('/masterbarang', data={'_csrf_token': 'token-kasir'})
        self.assertEqual(res_post_brg.status_code, 302)

        res_pdf_block = self.client.get('/laporan/penjualan/pdf')
        self.assertEqual(res_pdf_block.status_code, 403)

    def test_no_emojis_in_templates_or_static(self):
        emoji_re = re.compile(r'[\U0001F300-\U0001FAFF\u2600-\u27BF]')
        base_dir = os.path.dirname(os.path.dirname(__file__))
        for folder in ('templates', 'static'):
            root_path = os.path.join(base_dir, folder)
            for dirpath, _, filenames in os.walk(root_path):
                for fn in filenames:
                    full = os.path.join(dirpath, fn)
                    with open(full, 'r', encoding='utf-8') as f:
                        content = f.read()
                    self.assertIsNone(
                        emoji_re.search(content),
                        f'Emoji ditemukan di {full}',
                    )


if __name__ == '__main__':
    unittest.main()
