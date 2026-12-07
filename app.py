"""Controller Flask. Semua query master/riwayat diserahkan ke repository."""
from datetime import date
import io
import os
import re
import secrets
from flask import (
    Flask, abort, flash, redirect, render_template,
    request, send_file, session, url_for,
)
from dotenv import load_dotenv
from werkzeug.security import check_password_hash, generate_password_hash
from database import Database, DB_INTEGRITY_ERRORS
from models import Barang, Pelanggan, Supplier, User
from pdf_service import buat_kwitansi_pdf, buat_laporan_penjualan_pdf
from repositories import (
    BarangRepository, PelangganRepository, SupplierRepository,
    LaporanRepository, UserRepository,
)
from services import TransaksiService

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'khusus-lokal-ganti-dengan-kunci-acak')
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0
db = Database()
barang_repo = BarangRepository(db)
pelanggan_repo = PelangganRepository(db)
supplier_repo = SupplierRepository(db)
laporan_repo = LaporanRepository(db)
user_repo = UserRepository(db)
transaksi = TransaksiService(db)


def _safe_next_url(target: str) -> str:
    if target and target.startswith('/') and not target.startswith('//'):
        return target
    return url_for('index')


def _is_admin() -> bool:
    return session.get('role') == 'admin'


def _tolak_non_admin():
    flash('Akses ditolak. Fitur ini hanya tersedia untuk Administrator.', 'danger')
    return redirect(url_for('index'))


@app.before_request
def periksa_csrf_dan_auth():
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(32)
    if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
        token = request.form.get('_csrf_token', '')
        if not secrets.compare_digest(token, session['_csrf_token']):
            abort(400, description='Token formulir tidak valid. Muat ulang halaman.')

    endpoint_publik = {'login', 'register', 'static'}
    if request.endpoint not in endpoint_publik and 'user_id' not in session:
        return redirect(url_for('login', next=request.path))


@app.context_processor
def helper_template():
    user_aktif = None
    if 'user_id' in session:
        user_aktif = {
            'id': session.get('user_id'),
            'username': session.get('username'),
            'nama_lengkap': session.get('nama_lengkap'),
            'role': session.get('role', 'kasir'),
        }
    return {
        'csrf_token': lambda: session['_csrf_token'],
        'current_user': user_aktif,
        'is_admin': _is_admin(),
    }


def _validasi_dan_simpan_user(nama_lengkap: str, username: str, password: str,
                              konfirmasi: str, role: str = 'kasir'):
    if not nama_lengkap or not username or not password:
        raise ValueError('Nama lengkap, username, dan kata sandi wajib diisi.')
    if not re.match(r'^[a-zA-Z0-9_.-]{3,50}$', username):
        raise ValueError('Username harus 3-50 karakter (huruf, angka, titik, garis bawah, atau hubung).')
    if len(password) < 6:
        raise ValueError('Kata sandi minimal 6 karakter.')
    if password != konfirmasi:
        raise ValueError('Konfirmasi kata sandi tidak cocok.')
    if user_repo.cari_username(username) is not None:
        raise ValueError('Username sudah terdaftar. Silakan gunakan username lain.')
    user_baru = User(
        username=username,
        password_hash=generate_password_hash(password, method='pbkdf2:sha256'),
        nama_lengkap=nama_lengkap,
        role=role,
    )
    user_repo.simpan(user_baru)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        next_url = _safe_next_url(request.form.get('next', ''))
        try:
            user = user_repo.cari_username(username)
        except Exception as error:
            flash(f'Gagal terhubung ke database akun: {error}', 'danger')
            return render_template('login.html', next_url=next_url)

        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['nama_lengkap'] = user['nama_lengkap']
            session['role'] = user['role']
            flash(f"Selamat datang kembali, {user['nama_lengkap']}.", 'success')
            return redirect(next_url)

        flash('Username atau kata sandi tidak sesuai. Silakan periksa kembali.', 'danger')
        return render_template('login.html', next_url=next_url, last_username=username)

    next_url = _safe_next_url(request.args.get('next', ''))
    return render_template('login.html', next_url=next_url)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        nama_lengkap = request.form.get('nama_lengkap', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        konfirmasi = request.form.get('konfirmasi_password', '')
        try:
            _validasi_dan_simpan_user(nama_lengkap, username, password, konfirmasi, role='kasir')
            flash('Pendaftaran berhasil. Silakan masuk menggunakan akun baru Anda.', 'success')
            return redirect(url_for('login'))
        except (ValueError, *DB_INTEGRITY_ERRORS) as error:
            flash(f'Pendaftaran gagal: {error}', 'danger')
            return render_template('register.html', last_nama=nama_lengkap, last_username=username)

    return render_template('register.html')


@app.route('/pengguna', methods=['GET', 'POST'])
def pengguna_page():
    if not _is_admin():
        return _tolak_non_admin()
    if request.method == 'POST':
        nama_lengkap = request.form.get('nama_lengkap', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        konfirmasi = request.form.get('konfirmasi_password', '')
        role = request.form.get('role', 'kasir').strip()
        try:
            _validasi_dan_simpan_user(nama_lengkap, username, password, konfirmasi, role=role)
            flash(f'Akun {username} ({role}) berhasil ditambahkan.', 'success')
        except (ValueError, *DB_INTEGRITY_ERRORS) as error:
            flash(f'Gagal menambah akun: {error}', 'danger')
        return redirect(url_for('pengguna_page'))
    return render_template('pengguna.html', pengguna=user_repo.semua())


@app.post('/logout')
def logout():
    nama = session.get('nama_lengkap', 'Petugas')
    session.clear()
    session['_csrf_token'] = secrets.token_hex(32)
    flash(f'Anda telah keluar dari sistem, {nama}. Sesi telah ditutup dengan aman.', 'success')
    return redirect(url_for('login'))


def buat_barang(form):
    return Barang(form['kode_barang'].strip(), form['nama'].strip(),
                  form['merk'].strip(), int(form['harga_beli']),
                  int(form['harga_jual']), int(form['stok']))


def buat_kontak(form, model):
    return model(form.get('nama', '').strip(),
                 form.get('telepon', '').strip(),
                 form.get('alamat', '').strip())


@app.get('/')
def index():
    data = laporan_repo.dashboard()
    if not _is_admin():
        data['riwayat_terbaru'] = [
            item for item in data['riwayat_terbaru'] if item['jenis'] == 'penjualan'
        ]
    return render_template('index.html', **data)


@app.route('/masterbarang', methods=['GET', 'POST'])
def masterbarang():
    if request.method == 'POST':
        if not _is_admin():
            return _tolak_non_admin()
        try:
            barang_repo.simpan(buat_barang(request.form))
            flash('Data barang berhasil ditambahkan.', 'success')
        except (ValueError, KeyError, *DB_INTEGRITY_ERRORS) as error:
            flash(f'Gagal menambah barang: {error}', 'danger')
        return redirect(url_for('masterbarang'))
    return render_template('barang.html', barang=barang_repo.semua())


@app.post('/masterbarang/<int:id_barang>/ubah')
def ubah_barang(id_barang):
    if not _is_admin():
        return _tolak_non_admin()
    try:
        barang_repo.ubah(id_barang, buat_barang(request.form))
        flash('Data barang berhasil diperbarui.', 'success')
    except (ValueError, KeyError, *DB_INTEGRITY_ERRORS) as error:
        flash(f'Gagal mengubah barang: {error}', 'danger')
    return redirect(url_for('masterbarang'))


@app.post('/masterbarang/<int:id_barang>/hapus')
def hapus_barang(id_barang):
    if not _is_admin():
        return _tolak_non_admin()
    try:
        barang_repo.hapus(id_barang)
        flash('Data barang berhasil dihapus.', 'success')
    except (ValueError, *DB_INTEGRITY_ERRORS) as error:
        flash(f'Gagal menghapus barang: {error}', 'danger')
    return redirect(url_for('masterbarang'))


KONTAK = {
    'pelanggan': (pelanggan_repo, Pelanggan),
    'supplier': (supplier_repo, Supplier),
}


def halaman_kontak(jenis):
    repo, model = KONTAK[jenis]
    if request.method == 'POST':
        try:
            repo.simpan(buat_kontak(request.form, model))
            flash(f'Data {jenis} berhasil ditambahkan.', 'success')
        except (ValueError, KeyError, *DB_INTEGRITY_ERRORS) as error:
            flash(f'Gagal menambah {jenis}: {error}', 'danger')
        return redirect(url_for(f'master{jenis}'))
    return render_template('kontak.html', data=repo.semua(), label=jenis)


@app.route('/masterpelanggan', methods=['GET', 'POST'])
def masterpelanggan():
    return halaman_kontak('pelanggan')


@app.route('/mastersupplier', methods=['GET', 'POST'])
def mastersupplier():
    if not _is_admin():
        return _tolak_non_admin()
    return halaman_kontak('supplier')


@app.post('/master<jenis>/<int:id_kontak>/ubah')
def ubah_kontak(jenis, id_kontak):
    if jenis not in KONTAK:
        abort(404)
    if jenis == 'supplier' and not _is_admin():
        return _tolak_non_admin()
    repo, model = KONTAK[jenis]
    try:
        repo.ubah(id_kontak, buat_kontak(request.form, model))
        flash(f'Data {jenis} berhasil diperbarui.', 'success')
    except (ValueError, *DB_INTEGRITY_ERRORS) as error:
        flash(f'Gagal mengubah {jenis}: {error}', 'danger')
    return redirect(url_for(f'master{jenis}'))


@app.post('/master<jenis>/<int:id_kontak>/hapus')
def hapus_kontak(jenis, id_kontak):
    if jenis not in KONTAK:
        abort(404)
    if jenis == 'supplier' and not _is_admin():
        return _tolak_non_admin()
    repo, _ = KONTAK[jenis]
    try:
        repo.hapus(id_kontak)
        flash(f'Data {jenis} berhasil dihapus.', 'success')
    except DB_INTEGRITY_ERRORS:
        flash(f'{jenis.title()} masih dipakai dalam transaksi dan tidak dapat dihapus.', 'danger')
    except ValueError as error:
        flash(str(error), 'danger')
    return redirect(url_for(f'master{jenis}'))


@app.route('/transaksi/<jenis>', methods=['GET', 'POST'])
def transaksi_page(jenis):
    if jenis not in ('pembelian', 'penjualan'):
        abort(404)
    if jenis == 'pembelian' and not _is_admin():
        return _tolak_non_admin()
    if request.method == 'POST':
        try:
            hasil = getattr(transaksi, jenis)(
                int(request.form['orang_id']), int(request.form['barang_id']),
                int(request.form['jumlah']), int(request.form['bayar']))
            session['last_kwitansi'] = {
                'jenis': jenis,
                'id': hasil['id'],
                'total': hasil['total'],
                'kembalian': hasil['kembalian'],
            }
            flash(
                f"Transaksi berhasil disimpan. Total Rp {hasil['total']:,}, Kembalian Rp {hasil['kembalian']:,}. Kwitansi PDF tersedia untuk dicetak.",
                'success',
            )
        except (ValueError, KeyError, *DB_INTEGRITY_ERRORS) as error:
            flash(f'Gagal transaksi: {error}', 'danger')
        return redirect(url_for('transaksi_page', jenis=jenis))

    last_kwitansi = session.pop('last_kwitansi', None)
    if last_kwitansi and last_kwitansi.get('jenis') != jenis:
        last_kwitansi = None

    repo_orang = pelanggan_repo if jenis == 'penjualan' else supplier_repo
    return render_template(
        'transaksi.html',
        jenis=jenis,
        orang=repo_orang.semua(),
        barang=barang_repo.semua(),
        riwayat=laporan_repo.riwayat(jenis),
        last_kwitansi=last_kwitansi,
    )


@app.get('/transaksi/<jenis>/<int:id_transaksi>/kwitansi')
def kwitansi_pdf(jenis, id_transaksi):
    if jenis not in ('pembelian', 'penjualan'):
        abort(404)
    if jenis == 'pembelian' and not _is_admin():
        abort(403, description='Akses ditolak. Hanya Administrator yang dapat mengakses kwitansi pembelian.')
    detail = laporan_repo.detail_transaksi(jenis, id_transaksi)
    if detail is None:
        abort(404)

    nama_kasir = session.get('nama_lengkap', 'Admin')
    pdf_bytes = buat_kwitansi_pdf(detail, nama_kasir=nama_kasir)
    unduh = request.args.get('download') == '1'
    nama_file = f"kwitansi_{jenis}_{id_transaksi:05d}.pdf"
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype='application/pdf',
        as_attachment=unduh,
        download_name=nama_file,
    )


@app.get('/laporan/penjualan')
def laporan_penjualan_page():
    if not _is_admin():
        return _tolak_non_admin()
    hari_ini = date.today()
    periode = request.args.get('periode') or 'harian'
    tanggal = request.args.get('tanggal') or hari_ini.strftime('%Y-%m-%d')
    bulan = request.args.get('bulan') or hari_ini.strftime('%Y-%m')
    tahun = request.args.get('tahun') or str(hari_ini.year)

    try:
        data_laporan = laporan_repo.laporan_penjualan(
            periode=periode, tanggal=tanggal, bulan=bulan, tahun=tahun
        )
    except ValueError as error:
        flash(f'Filter laporan tidak valid: {error}', 'danger')
        periode = 'harian'
        tanggal = hari_ini.strftime('%Y-%m-%d')
        data_laporan = laporan_repo.laporan_penjualan(periode='harian', tanggal=tanggal)

    return render_template(
        'laporan.html',
        laporan=data_laporan,
        filter_tanggal=tanggal,
        filter_bulan=bulan,
        filter_tahun=tahun,
    )


@app.get('/laporan/penjualan/pdf')
def laporan_penjualan_pdf():
    if not _is_admin():
        abort(403, description='Akses ditolak. Hanya Administrator yang dapat mengunduh laporan penjualan.')
    hari_ini = date.today()
    periode = request.args.get('periode') or 'harian'
    tanggal = request.args.get('tanggal') or hari_ini.strftime('%Y-%m-%d')
    bulan = request.args.get('bulan') or hari_ini.strftime('%Y-%m')
    tahun = request.args.get('tahun') or str(hari_ini.year)

    try:
        data_laporan = laporan_repo.laporan_penjualan(
            periode=periode, tanggal=tanggal, bulan=bulan, tahun=tahun
        )
    except ValueError as error:
        abort(400, description=str(error))

    nama_pencetak = session.get('nama_lengkap', 'Admin')
    pdf_bytes = buat_laporan_penjualan_pdf(data_laporan, nama_pencetak=nama_pencetak)
    unduh = request.args.get('download') == '1'
    nama_file = f"laporan_penjualan_{data_laporan['periode']}_{data_laporan['nilai_filter']}.pdf"
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype='application/pdf',
        as_attachment=unduh,
        download_name=nama_file,
    )


if __name__ == '__main__':
    app.run(debug=os.getenv('FLASK_DEBUG', '0') == '1')
