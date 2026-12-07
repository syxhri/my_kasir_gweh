"""Semua akses baca/tulis master data disimpan dalam repository, bukan route Flask."""
from datetime import date, datetime
from werkzeug.security import generate_password_hash
from database import Database
from models import Barang, Pelanggan, Supplier, User

NAMA_BULAN_ID = (
    '', 'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
    'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'
)

POSTGRES_SCHEMA_DDL = (
    """CREATE TABLE IF NOT EXISTS masterbarang (
        id SERIAL PRIMARY KEY,
        kode_barang VARCHAR(15) NOT NULL UNIQUE,
        nama VARCHAR(100) NOT NULL,
        merk VARCHAR(100) NOT NULL DEFAULT '',
        harga_beli BIGINT NOT NULL DEFAULT 0,
        harga_jual BIGINT NOT NULL DEFAULT 0,
        stok INTEGER NOT NULL DEFAULT 0,
        created_at TIMESTAMP(0) DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS masterpelanggan (
        id SERIAL PRIMARY KEY,
        nama VARCHAR(100) NOT NULL,
        telepon VARCHAR(25) NOT NULL DEFAULT '',
        alamat VARCHAR(255) NOT NULL DEFAULT '',
        created_at TIMESTAMP(0) DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS mastersupplier (
        id SERIAL PRIMARY KEY,
        nama VARCHAR(100) NOT NULL,
        telepon VARCHAR(25) NOT NULL DEFAULT '',
        alamat VARCHAR(255) NOT NULL DEFAULT '',
        created_at TIMESTAMP(0) DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS penjualan (
        id SERIAL PRIMARY KEY,
        pelanggan_id INTEGER NOT NULL REFERENCES masterpelanggan(id) ON UPDATE CASCADE ON DELETE RESTRICT,
        barang_id INTEGER NOT NULL REFERENCES masterbarang(id) ON UPDATE CASCADE ON DELETE RESTRICT,
        jumlah INTEGER NOT NULL,
        harga_satuan BIGINT NOT NULL,
        total BIGINT NOT NULL,
        bayar BIGINT NOT NULL,
        kembalian BIGINT NOT NULL,
        tanggal TIMESTAMP(0) NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS pembelian (
        id SERIAL PRIMARY KEY,
        supplier_id INTEGER NOT NULL REFERENCES mastersupplier(id) ON UPDATE CASCADE ON DELETE RESTRICT,
        barang_id INTEGER NOT NULL REFERENCES masterbarang(id) ON UPDATE CASCADE ON DELETE RESTRICT,
        jumlah INTEGER NOT NULL,
        harga_satuan BIGINT NOT NULL,
        total BIGINT NOT NULL,
        bayar BIGINT NOT NULL,
        kembalian BIGINT NOT NULL,
        tanggal TIMESTAMP(0) NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS users (
        id SERIAL PRIMARY KEY,
        username VARCHAR(50) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        nama_lengkap VARCHAR(100) NOT NULL,
        role VARCHAR(20) NOT NULL DEFAULT 'kasir',
        created_at TIMESTAMP(0) DEFAULT CURRENT_TIMESTAMP
    )""",
)


def _insert_get_id(cur, sql_insert: str, params: tuple, is_postgres: bool) -> int:
    if is_postgres:
        cur.execute(f'{sql_insert} RETURNING id', params)
        return int(cur.fetchone()['id'])
    cur.execute(sql_insert, params)
    return cur.lastrowid


class BarangRepository:
    def __init__(self, db: Database):
        self.db = db

    def semua(self):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute('SELECT * FROM masterbarang ORDER BY id DESC')
                return cur.fetchall()
        finally:
            conn.close()

    def cari(self, id_barang: int):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute('SELECT * FROM masterbarang WHERE id=%s', (id_barang,))
                return cur.fetchone()
        finally:
            conn.close()

    def simpan(self, barang: Barang):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                id_baru = _insert_get_id(
                    cur,
                    """INSERT INTO masterbarang
                        (kode_barang,nama,merk,harga_beli,harga_jual,stok)
                        VALUES (%s,%s,%s,%s,%s,%s)""",
                    (barang.kode_barang, barang.nama, barang.merk,
                     barang.harga_beli, barang.harga_jual, barang.stok),
                    self.db.is_postgres,
                )
            conn.commit()
            return id_baru
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def ubah(self, id_barang: int, barang: Barang):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute("""UPDATE masterbarang SET kode_barang=%s,nama=%s,
                    merk=%s,harga_beli=%s,harga_jual=%s,stok=%s WHERE id=%s""",
                    (barang.kode_barang,barang.nama,barang.merk,
                     barang.harga_beli,barang.harga_jual,barang.stok,id_barang))
                if cur.rowcount == 0:
                    raise ValueError('Barang tidak ditemukan')
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def hapus(self, id_barang: int):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute('DELETE FROM masterbarang WHERE id=%s', (id_barang,))
                if cur.rowcount == 0:
                    raise ValueError('Barang tidak ditemukan')
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class KontakRepository:
    """Perilaku CRUD umum; nama tabel tetap (tidak berasal dari input pengguna)."""
    NAMA_TABEL = None
    MODEL = None

    def __init__(self, db: Database):
        self.db = db
        if self.NAMA_TABEL not in ('masterpelanggan', 'mastersupplier'):
            raise ValueError('Repository kontak tidak valid')

    def semua(self):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(f'SELECT * FROM {self.NAMA_TABEL} ORDER BY id DESC')
                return cur.fetchall()
        finally:
            conn.close()

    def cari(self, id_kontak: int):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(f'SELECT * FROM {self.NAMA_TABEL} WHERE id=%s', (id_kontak,))
                return cur.fetchone()
        finally:
            conn.close()

    def simpan(self, kontak):
        if not isinstance(kontak, self.MODEL):
            raise TypeError(f'Data harus berupa objek {self.MODEL.__name__}')
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                id_baru = _insert_get_id(
                    cur,
                    f'INSERT INTO {self.NAMA_TABEL} (nama,telepon,alamat) VALUES (%s,%s,%s)',
                    (kontak.nama, kontak.telepon, kontak.alamat),
                    self.db.is_postgres,
                )
            conn.commit()
            return id_baru
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def ubah(self, id_kontak: int, kontak):
        if not isinstance(kontak, self.MODEL):
            raise TypeError(f'Data harus berupa objek {self.MODEL.__name__}')
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f'UPDATE {self.NAMA_TABEL} SET nama=%s,telepon=%s,alamat=%s WHERE id=%s',
                    (kontak.nama,kontak.telepon,kontak.alamat,id_kontak))
                if cur.rowcount == 0 and self.cari_terkoneksi(cur, id_kontak) is None:
                    raise ValueError('Data tidak ditemukan')
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def cari_terkoneksi(self, cur, id_kontak):
        cur.execute(f'SELECT id FROM {self.NAMA_TABEL} WHERE id=%s', (id_kontak,))
        return cur.fetchone()

    def hapus(self, id_kontak: int):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(f'DELETE FROM {self.NAMA_TABEL} WHERE id=%s', (id_kontak,))
                if cur.rowcount == 0:
                    raise ValueError('Data tidak ditemukan')
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class PelangganRepository(KontakRepository):
    NAMA_TABEL = 'masterpelanggan'
    MODEL = Pelanggan


class SupplierRepository(KontakRepository):
    NAMA_TABEL = 'mastersupplier'
    MODEL = Supplier


class LaporanRepository:
    """Repository untuk ringkasan dashboard dan riwayat transaksi."""

    def __init__(self, db: Database):
        self.db = db
        self._schema_ready = False

    def ensure_schema(self):
        """Pastikan tabel database siap digunakan pada PostgreSQL maupun MySQL."""
        if self._schema_ready:
            return
        if self.db.is_postgres:
            conn = self.db.connect()
            try:
                with conn.cursor() as cur:
                    for stmt in POSTGRES_SCHEMA_DDL:
                        cur.execute(stmt)
                conn.commit()
                self._schema_ready = True
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
            return

        ddl = {
            'penjualan': """CREATE TABLE IF NOT EXISTS penjualan (
                id INT AUTO_INCREMENT PRIMARY KEY,
                pelanggan_id INT NOT NULL,
                barang_id INT NOT NULL,
                jumlah INT NOT NULL,
                harga_satuan BIGINT NOT NULL,
                total BIGINT NOT NULL,
                bayar BIGINT NOT NULL,
                kembalian BIGINT NOT NULL,
                tanggal DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_penjualan_pelanggan FOREIGN KEY (pelanggan_id)
                    REFERENCES masterpelanggan(id) ON UPDATE CASCADE ON DELETE RESTRICT,
                CONSTRAINT fk_penjualan_barang FOREIGN KEY (barang_id)
                    REFERENCES masterbarang(id) ON UPDATE CASCADE ON DELETE RESTRICT
            ) ENGINE=InnoDB""",
            'pembelian': """CREATE TABLE IF NOT EXISTS pembelian (
                id INT AUTO_INCREMENT PRIMARY KEY,
                supplier_id INT NOT NULL,
                barang_id INT NOT NULL,
                jumlah INT NOT NULL,
                harga_satuan BIGINT NOT NULL,
                total BIGINT NOT NULL,
                bayar BIGINT NOT NULL,
                kembalian BIGINT NOT NULL,
                tanggal DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_pembelian_supplier FOREIGN KEY (supplier_id)
                    REFERENCES mastersupplier(id) ON UPDATE CASCADE ON DELETE RESTRICT,
                CONSTRAINT fk_pembelian_barang FOREIGN KEY (barang_id)
                    REFERENCES masterbarang(id) ON UPDATE CASCADE ON DELETE RESTRICT
            ) ENGINE=InnoDB""",
        }
        kolom_wajib = {
            'penjualan': {'pelanggan_id', 'barang_id', 'jumlah', 'harga_satuan', 'total', 'bayar', 'kembalian', 'tanggal'},
            'pembelian': {'supplier_id', 'barang_id', 'jumlah', 'harga_satuan', 'total', 'bayar', 'kembalian', 'tanggal'},
        }

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                for tabel, create_sql in ddl.items():
                    cur.execute(create_sql)
                    cur.execute(f'SHOW COLUMNS FROM {tabel}')
                    kolom_ada = {row['Field'] for row in cur.fetchall()}
                    if not kolom_wajib[tabel].issubset(kolom_ada):
                        cur.execute(f'SELECT COUNT(*) AS cnt FROM {tabel}')
                        if int(cur.fetchone()['cnt']) == 0:
                            cur.execute(f'DROP TABLE {tabel}')
                            cur.execute(create_sql)
                        else:
                            raise RuntimeError(
                                f'Skema tabel {tabel} tidak sesuai dengan sql/schema.sql. '
                                'Silakan perbarui struktur tabel terlebih dahulu.'
                            )
            conn.commit()
            self._schema_ready = True
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def dashboard(self) -> dict:
        self.ensure_schema()
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT COUNT(*) AS total_barang,
                              COALESCE(SUM(stok), 0) AS total_stok,
                              COALESCE(SUM(harga_beli * stok), 0) AS nilai_persediaan
                       FROM masterbarang"""
                )
                stat_barang = cur.fetchone()

                cur.execute('SELECT COUNT(*) AS total_pelanggan FROM masterpelanggan')
                stat_pelanggan = cur.fetchone()

                cur.execute('SELECT COUNT(*) AS total_supplier FROM mastersupplier')
                stat_supplier = cur.fetchone()

                cur.execute(
                    """SELECT COUNT(*) AS total_penjualan,
                              COALESCE(SUM(total), 0) AS omzet_penjualan
                       FROM penjualan"""
                )
                stat_penjualan = cur.fetchone()

                cur.execute(
                    """SELECT COUNT(*) AS total_pembelian,
                              COALESCE(SUM(total), 0) AS total_belanja
                       FROM pembelian"""
                )
                stat_pembelian = cur.fetchone()

                cur.execute(
                    """SELECT 'penjualan' AS jenis, p.id, p.tanggal, b.nama AS nama_barang,
                              pl.nama AS nama_orang, p.jumlah, p.total
                       FROM penjualan p
                       JOIN masterbarang b ON b.id = p.barang_id
                       JOIN masterpelanggan pl ON pl.id = p.pelanggan_id
                       UNION ALL
                       SELECT 'pembelian' AS jenis, pb.id, pb.tanggal, b.nama AS nama_barang,
                              s.nama AS nama_orang, pb.jumlah, pb.total
                       FROM pembelian pb
                       JOIN masterbarang b ON b.id = pb.barang_id
                       JOIN mastersupplier s ON s.id = pb.supplier_id
                       ORDER BY tanggal DESC, id DESC
                       LIMIT 10"""
                )
                riwayat_terbaru = cur.fetchall()

            return {
                'total_barang': int(stat_barang['total_barang']),
                'total_stok': int(stat_barang['total_stok']),
                'nilai_persediaan': int(stat_barang['nilai_persediaan']),
                'total_pelanggan': int(stat_pelanggan['total_pelanggan']),
                'total_supplier': int(stat_supplier['total_supplier']),
                'total_penjualan': int(stat_penjualan['total_penjualan']),
                'omzet_penjualan': int(stat_penjualan['omzet_penjualan']),
                'total_pembelian': int(stat_pembelian['total_pembelian']),
                'total_belanja': int(stat_pembelian['total_belanja']),
                'riwayat_terbaru': riwayat_terbaru,
            }
        finally:
            conn.close()

    def riwayat(self, jenis: str):
        self.ensure_schema()
        if jenis == 'penjualan':
            query = """
                SELECT p.id, p.tanggal, b.kode_barang, b.nama AS nama_barang,
                       pl.nama AS nama_orang, p.jumlah, p.harga_satuan,
                       p.total, p.bayar, p.kembalian
                FROM penjualan p
                JOIN masterbarang b ON b.id = p.barang_id
                JOIN masterpelanggan pl ON pl.id = p.pelanggan_id
                ORDER BY p.id DESC
            """
        elif jenis == 'pembelian':
            query = """
                SELECT pb.id, pb.tanggal, b.kode_barang, b.nama AS nama_barang,
                       s.nama AS nama_orang, pb.jumlah, pb.harga_satuan,
                       pb.total, pb.bayar, pb.kembalian
                FROM pembelian pb
                JOIN masterbarang b ON b.id = pb.barang_id
                JOIN mastersupplier s ON s.id = pb.supplier_id
                ORDER BY pb.id DESC
            """
        else:
            raise ValueError('Jenis transaksi tidak valid')

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(query)
                return cur.fetchall()
        finally:
            conn.close()

    def detail_transaksi(self, jenis: str, id_transaksi: int):
        """Ambil detail lengkap satu transaksi untuk cetak kwitansi PDF."""
        self.ensure_schema()
        if jenis == 'penjualan':
            query = """
                SELECT 'penjualan' AS jenis, p.id, p.tanggal, p.jumlah,
                       p.harga_satuan, p.total, p.bayar, p.kembalian,
                       b.kode_barang, b.nama AS nama_barang, b.merk,
                       pl.nama AS nama_orang, pl.telepon AS telepon_orang,
                       pl.alamat AS alamat_orang
                FROM penjualan p
                JOIN masterbarang b ON b.id = p.barang_id
                JOIN masterpelanggan pl ON pl.id = p.pelanggan_id
                WHERE p.id = %s
            """
        elif jenis == 'pembelian':
            query = """
                SELECT 'pembelian' AS jenis, pb.id, pb.tanggal, pb.jumlah,
                       pb.harga_satuan, pb.total, pb.bayar, pb.kembalian,
                       b.kode_barang, b.nama AS nama_barang, b.merk,
                       s.nama AS nama_orang, s.telepon AS telepon_orang,
                       s.alamat AS alamat_orang
                FROM pembelian pb
                JOIN masterbarang b ON b.id = pb.barang_id
                JOIN mastersupplier s ON s.id = pb.supplier_id
                WHERE pb.id = %s
            """
        else:
            raise ValueError('Jenis transaksi tidak valid')

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(query, (id_transaksi,))
                return cur.fetchone()
        finally:
            conn.close()

    def laporan_penjualan(self, periode: str = 'harian', tanggal: str = '',
                          bulan: str = '', tahun: str = '') -> dict:
        """Ambil data laporan penjualan harian, bulanan, atau tahunan."""
        self.ensure_schema()
        hari_ini = date.today()
        if periode not in ('harian', 'bulanan', 'tahunan'):
            raise ValueError('Periode laporan harus harian, bulanan, atau tahunan')

        is_pg = self.db.is_postgres
        if periode == 'harian':
            nilai_tanggal = (tanggal or hari_ini.strftime('%Y-%m-%d')).strip()
            try:
                tgl_obj = datetime.strptime(nilai_tanggal, '%Y-%m-%d').date()
            except ValueError as err:
                raise ValueError('Format tanggal harus YYYY-MM-DD') from err
            where_sql = 'p.tanggal::date = %s' if is_pg else 'DATE(p.tanggal) = %s'
            params = (tgl_obj.strftime('%Y-%m-%d'),)
            label_periode = f"{tgl_obj.day:02d} {NAMA_BULAN_ID[tgl_obj.month]} {tgl_obj.year}"
            nilai_filter = tgl_obj.strftime('%Y-%m-%d')
        elif periode == 'bulanan':
            nilai_bulan = (bulan or hari_ini.strftime('%Y-%m')).strip()
            try:
                bln_obj = datetime.strptime(nilai_bulan, '%Y-%m').date()
            except ValueError as err:
                raise ValueError('Format bulan harus YYYY-MM') from err
            where_sql = (
                'EXTRACT(YEAR FROM p.tanggal)::int = %s AND EXTRACT(MONTH FROM p.tanggal)::int = %s'
                if is_pg else 'YEAR(p.tanggal) = %s AND MONTH(p.tanggal) = %s'
            )
            params = (bln_obj.year, bln_obj.month)
            label_periode = f"{NAMA_BULAN_ID[bln_obj.month]} {bln_obj.year}"
            nilai_filter = bln_obj.strftime('%Y-%m')
        else:
            nilai_tahun_str = str(tahun or hari_ini.year).strip()
            try:
                tahun_int = int(nilai_tahun_str)
                if tahun_int < 1900 or tahun_int > 2100:
                    raise ValueError('Tahun di luar rentang valid')
            except ValueError as err:
                raise ValueError('Format tahun tidak valid') from err
            where_sql = 'EXTRACT(YEAR FROM p.tanggal)::int = %s' if is_pg else 'YEAR(p.tanggal) = %s'
            params = (tahun_int,)
            label_periode = f"Tahun {tahun_int}"
            nilai_filter = str(tahun_int)

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"""SELECT p.id, p.tanggal, b.kode_barang, b.nama AS nama_barang,
                               b.harga_beli, pl.nama AS nama_orang, p.jumlah,
                               p.harga_satuan, p.total, p.bayar, p.kembalian
                        FROM penjualan p
                        JOIN masterbarang b ON b.id = p.barang_id
                        JOIN masterpelanggan pl ON pl.id = p.pelanggan_id
                        WHERE {where_sql}
                        ORDER BY p.tanggal DESC, p.id DESC""",
                    params,
                )
                items = cur.fetchall()

                cur.execute(
                    f"""SELECT COUNT(*) AS total_transaksi,
                               COALESCE(SUM(p.jumlah), 0) AS total_unit,
                               COALESCE(SUM(p.total), 0) AS total_omzet,
                               COALESCE(SUM(b.harga_beli * p.jumlah), 0) AS total_modal
                        FROM penjualan p
                        JOIN masterbarang b ON b.id = p.barang_id
                        WHERE {where_sql}""",
                    params,
                )
                stat = cur.fetchone()

                cur.execute(
                    f"""SELECT b.kode_barang, b.nama AS nama_barang,
                               SUM(p.jumlah) AS total_unit,
                               SUM(p.total) AS total_omzet
                        FROM penjualan p
                        JOIN masterbarang b ON b.id = p.barang_id
                        WHERE {where_sql}
                        GROUP BY b.id, b.kode_barang, b.nama
                        ORDER BY total_unit DESC, total_omzet DESC
                        LIMIT 5""",
                    params,
                )
                produk_terlaris = [
                    {
                        'kode_barang': r['kode_barang'],
                        'nama_barang': r['nama_barang'],
                        'total_unit': int(r['total_unit']),
                        'total_omzet': int(r['total_omzet']),
                    }
                    for r in cur.fetchall()
                ]

                rekap = []
                if periode == 'harian':
                    sql_harian = (
                        f"""SELECT EXTRACT(HOUR FROM p.tanggal)::int AS grup_angka,
                                   TO_CHAR(p.tanggal, 'HH24:00') AS label,
                                   COUNT(*) AS total_transaksi,
                                   COALESCE(SUM(p.jumlah), 0) AS total_unit,
                                   COALESCE(SUM(p.total), 0) AS total_omzet
                            FROM penjualan p
                            WHERE {where_sql}
                            GROUP BY EXTRACT(HOUR FROM p.tanggal), TO_CHAR(p.tanggal, 'HH24:00')
                            ORDER BY grup_angka ASC"""
                        if is_pg else
                        f"""SELECT HOUR(p.tanggal) AS grup_angka,
                                   CONCAT(LPAD(HOUR(p.tanggal), 2, '0'), ':00') AS label,
                                   COUNT(*) AS total_transaksi,
                                   COALESCE(SUM(p.jumlah), 0) AS total_unit,
                                   COALESCE(SUM(p.total), 0) AS total_omzet
                            FROM penjualan p
                            WHERE {where_sql}
                            GROUP BY HOUR(p.tanggal)
                            ORDER BY grup_angka ASC"""
                    )
                    cur.execute(sql_harian, params)
                    rekap = [
                        {
                            'label': r['label'],
                            'total_transaksi': int(r['total_transaksi']),
                            'total_unit': int(r['total_unit']),
                            'total_omzet': int(r['total_omzet']),
                        }
                        for r in cur.fetchall()
                    ]
                elif periode == 'bulanan':
                    sql_bulanan = (
                        f"""SELECT p.tanggal::date AS grup_tanggal,
                                   TO_CHAR(p.tanggal, 'DD/MM/YYYY') AS label,
                                   COUNT(*) AS total_transaksi,
                                   COALESCE(SUM(p.jumlah), 0) AS total_unit,
                                   COALESCE(SUM(p.total), 0) AS total_omzet
                            FROM penjualan p
                            WHERE {where_sql}
                            GROUP BY p.tanggal::date, TO_CHAR(p.tanggal, 'DD/MM/YYYY')
                            ORDER BY grup_tanggal ASC"""
                        if is_pg else
                        f"""SELECT DATE(p.tanggal) AS grup_tanggal,
                                   DATE_FORMAT(p.tanggal, '%%d/%%m/%%Y') AS label,
                                   COUNT(*) AS total_transaksi,
                                   COALESCE(SUM(p.jumlah), 0) AS total_unit,
                                   COALESCE(SUM(p.total), 0) AS total_omzet
                            FROM penjualan p
                            WHERE {where_sql}
                            GROUP BY DATE(p.tanggal)
                            ORDER BY grup_tanggal ASC"""
                    )
                    cur.execute(sql_bulanan, params)
                    rekap = [
                        {
                            'label': r['label'],
                            'total_transaksi': int(r['total_transaksi']),
                            'total_unit': int(r['total_unit']),
                            'total_omzet': int(r['total_omzet']),
                        }
                        for r in cur.fetchall()
                    ]
                else:
                    sql_tahunan = (
                        f"""SELECT EXTRACT(MONTH FROM p.tanggal)::int AS bulan_angka,
                                   COUNT(*) AS total_transaksi,
                                   COALESCE(SUM(p.jumlah), 0) AS total_unit,
                                   COALESCE(SUM(p.total), 0) AS total_omzet
                            FROM penjualan p
                            WHERE {where_sql}
                            GROUP BY EXTRACT(MONTH FROM p.tanggal)
                            ORDER BY bulan_angka ASC"""
                        if is_pg else
                        f"""SELECT MONTH(p.tanggal) AS bulan_angka,
                                   COUNT(*) AS total_transaksi,
                                   COALESCE(SUM(p.jumlah), 0) AS total_unit,
                                   COALESCE(SUM(p.total), 0) AS total_omzet
                            FROM penjualan p
                            WHERE {where_sql}
                            GROUP BY MONTH(p.tanggal)
                            ORDER BY bulan_angka ASC"""
                    )
                    cur.execute(sql_tahunan, params)
                    rows_bulan = cur.fetchall()
                    for r in rows_bulan:
                        rekap.append({
                            'bulan_angka': int(r['bulan_angka']),
                            'label': NAMA_BULAN_ID[int(r['bulan_angka'])],
                            'total_transaksi': int(r['total_transaksi']),
                            'total_unit': int(r['total_unit']),
                            'total_omzet': int(r['total_omzet']),
                        })

            total_transaksi = int(stat['total_transaksi'])
            total_unit = int(stat['total_unit'])
            total_omzet = int(stat['total_omzet'])
            total_modal = int(stat['total_modal'])
            estimasi_laba = total_omzet - total_modal
            rata_rata = total_omzet // total_transaksi if total_transaksi > 0 else 0

            return {
                'periode': periode,
                'nilai_filter': nilai_filter,
                'label_periode': label_periode,
                'ringkasan': {
                    'total_transaksi': total_transaksi,
                    'total_unit': total_unit,
                    'total_omzet': total_omzet,
                    'total_modal': total_modal,
                    'estimasi_laba': estimasi_laba,
                    'rata_rata': rata_rata,
                },
                'rekap': rekap,
                'produk_terlaris': produk_terlaris,
                'items': items,
            }
        finally:
            conn.close()


class UserRepository:
    """Repository untuk autentikasi dan pengelolaan pengguna aplikasi."""

    def __init__(self, db: Database):
        self.db = db
        self._table_ready = False

    def ensure_table(self):
        if self._table_ready:
            return
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                if self.db.is_postgres:
                    for stmt in POSTGRES_SCHEMA_DDL:
                        cur.execute(stmt)
                else:
                    cur.execute(
                        """CREATE TABLE IF NOT EXISTS users (
                            id INT AUTO_INCREMENT PRIMARY KEY,
                            username VARCHAR(50) NOT NULL UNIQUE,
                            password_hash VARCHAR(255) NOT NULL,
                            nama_lengkap VARCHAR(100) NOT NULL,
                            role VARCHAR(20) NOT NULL DEFAULT 'kasir',
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        ) ENGINE=InnoDB"""
                    )
                cur.execute('SELECT COUNT(*) AS total FROM users')
                row = cur.fetchone()
                if int(row['total']) == 0:
                    akun_default = [
                        ('admin', generate_password_hash('admin123', method='pbkdf2:sha256'),
                         'Administrator Toko', 'admin'),
                        ('kasir', generate_password_hash('kasir123', method='pbkdf2:sha256'),
                         'Petugas Kasir', 'kasir'),
                    ]
                    cur.executemany(
                        """INSERT INTO users (username, password_hash, nama_lengkap, role)
                           VALUES (%s, %s, %s, %s)""",
                        akun_default,
                    )
            conn.commit()
            self._table_ready = True
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def semua(self):
        self.ensure_table()
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    'SELECT id, username, nama_lengkap, role, created_at FROM users ORDER BY id DESC'
                )
                return cur.fetchall()
        finally:
            conn.close()

    def cari_username(self, username: str):
        self.ensure_table()
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute('SELECT * FROM users WHERE username=%s', (username,))
                return cur.fetchone()
        finally:
            conn.close()

    def cari_id(self, user_id: int):
        self.ensure_table()
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    'SELECT id, username, nama_lengkap, role, created_at FROM users WHERE id=%s',
                    (user_id,),
                )
                return cur.fetchone()
        finally:
            conn.close()

    def simpan(self, user: User):
        self.ensure_table()
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                id_baru = _insert_get_id(
                    cur,
                    """INSERT INTO users (username, password_hash, nama_lengkap, role)
                       VALUES (%s, %s, %s, %s)""",
                    (user.username, user.password_hash, user.nama_lengkap, user.role),
                    self.db.is_postgres,
                )
            conn.commit()
            return id_baru
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
