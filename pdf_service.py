"""Layanan pembuatan PDF untuk kwitansi transaksi dan laporan penjualan."""
from datetime import datetime
from fpdf import FPDF
from fpdf.enums import XPos, YPos


def _teks_aman(nilai) -> str:
    """Pastikan teks kompatibel dengan font Latin-1 bawaan FPDF."""
    if nilai is None:
        return '-'
    teks = str(nilai).strip() or '-'
    return teks.encode('latin-1', 'replace').decode('latin-1')


def _format_rp(nominal) -> str:
    angka = int(nominal or 0)
    tanda = '-' if angka < 0 else ''
    return f"{tanda}Rp {abs(angka):,}".replace(',', '.')


def _format_waktu(nilai) -> str:
    if isinstance(nilai, datetime):
        return nilai.strftime('%d/%m/%Y %H:%M')
    return _teks_aman(nilai)


class _BrutalPDF(FPDF):
    """Subclass FPDF dengan helper kotak bergaya neobrutalism bersih."""

    def kotak_shadow(self, x: float, y: float, w: float, h: float,
                     fill_rgb=(255, 255, 255), shadow: float = 1.2):
        # Bayangan keras warna hitam
        self.set_fill_color(17, 17, 17)
        self.rect(x + shadow, y + shadow, w, h, style='F')
        # Kotak utama dengan border tebal
        self.set_fill_color(*fill_rgb)
        self.set_draw_color(17, 17, 17)
        self.set_line_width(0.6)
        self.rect(x, y, w, h, style='FD')

    def baris_cell(self, w: float, h: float, text: str = '', border=0,
                   align: str = 'L', fill: bool = False, turun: bool = False):
        nx = XPos.LMARGIN if turun else XPos.RIGHT
        ny = YPos.NEXT if turun else YPos.TOP
        self.cell(w, h, text, border=border, align=align, fill=fill, new_x=nx, new_y=ny)


class _LaporanPDF(_BrutalPDF):
    def __init__(self, judul_periode: str, nama_pencetak: str):
        super().__init__(orientation='P', unit='mm', format='A4')
        self.judul_periode = judul_periode
        self.nama_pencetak = nama_pencetak
        self.alias_nb_pages()
        self.set_auto_page_break(auto=True, margin=18)

    def footer(self):
        self.set_y(-13)
        self.set_draw_color(17, 17, 17)
        self.set_line_width(0.3)
        self.line(12, self.get_y(), 198, self.get_y())
        self.ln(2)
        self.set_font('Helvetica', '', 8)
        self.set_text_color(60, 60, 60)
        self.baris_cell(
            95, 5,
            _teks_aman(f"Kasir Toko OOP | {self.judul_periode} | Pencetak: {self.nama_pencetak}"),
            align='L',
        )
        self.baris_cell(91, 5, f"Halaman {self.page_no()}/{{nb}}", align='R')


def buat_kwitansi_pdf(data: dict, nama_kasir: str = 'Admin') -> bytes:
    """Generate PDF kwitansi transaksi penjualan atau pembelian (A5 Landscape)."""
    jenis = data['jenis']
    is_jual = jenis == 'penjualan'
    kode_prefix = 'KW-PJ' if is_jual else 'KW-PB'
    nomor_kwitansi = f"#{kode_prefix}-{int(data['id']):05d}"
    judul = 'KWITANSI PENJUALAN' if is_jual else 'KWITANSI PEMBELIAN'
    subjudul = 'BUKTI PEMBAYARAN RESMI PELANGGAN' if is_jual else 'BUKTI PENERIMAAN & BELANJA STOK'
    label_pihak = 'Pelanggan' if is_jual else 'Supplier'
    aksen_rgb = (255, 179, 193) if is_jual else (155, 193, 250)

    # A5 ukuran standar (148 x 210 mm), orientasi Landscape -> 210 x 148 mm
    pdf = _BrutalPDF(orientation='L', unit='mm', format=(148, 210))
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()

    # Bingkai luar halaman
    pdf.set_draw_color(17, 17, 17)
    pdf.set_line_width(0.7)
    pdf.rect(8, 8, 194, 132)

    # Header banner neobrutal
    pdf.kotak_shadow(12, 12, 186, 22, fill_rgb=aksen_rgb, shadow=1.3)
    pdf.set_xy(16, 14.5)
    pdf.set_font('Helvetica', 'B', 15)
    pdf.set_text_color(17, 17, 17)
    pdf.baris_cell(110, 7, 'KASIR TOKO OOP')

    pdf.set_font('Helvetica', 'B', 12)
    pdf.baris_cell(68, 7, judul, align='R', turun=True)

    pdf.set_x(16)
    pdf.set_font('Helvetica', '', 8.5)
    pdf.baris_cell(110, 5, _teks_aman(subjudul))
    pdf.set_font('Courier', 'B', 10)
    pdf.baris_cell(68, 5, nomor_kwitansi, align='R', turun=True)

    # Info transaksi & pihak terkait (2 kolom)
    y_info = 39
    pdf.kotak_shadow(12, y_info, 91, 27, fill_rgb=(255, 253, 245), shadow=1.0)
    pdf.kotak_shadow(107, y_info, 91, 27, fill_rgb=(245, 251, 255), shadow=1.0)

    pdf.set_xy(15, y_info + 3)
    pdf.set_font('Helvetica', 'B', 8.5)
    pdf.baris_cell(85, 4.5, f"DATA {label_pihak.upper()}", turun=True)
    pdf.set_x(15)
    pdf.set_font('Helvetica', 'B', 10)
    pdf.baris_cell(85, 5.5, _teks_aman(data.get('nama_orang')), turun=True)
    pdf.set_x(15)
    pdf.set_font('Helvetica', '', 8.5)
    pdf.baris_cell(85, 4.5, _teks_aman(f"Telp: {data.get('telepon_orang') or '-'}"), turun=True)
    pdf.set_x(15)
    alamat = _teks_aman(data.get('alamat_orang') or '-')
    pdf.baris_cell(85, 4.5, alamat[:48] + ('...' if len(alamat) > 48 else ''), turun=True)

    pdf.set_xy(110, y_info + 3)
    pdf.set_font('Helvetica', 'B', 8.5)
    pdf.baris_cell(85, 4.5, 'DETAIL KWITANSI', turun=True)
    pdf.set_x(110)
    pdf.set_font('Helvetica', '', 9)
    pdf.baris_cell(30, 5, 'Tanggal')
    pdf.set_font('Helvetica', 'B', 9)
    pdf.baris_cell(55, 5, f": {_format_waktu(data.get('tanggal'))}", turun=True)
    pdf.set_x(110)
    pdf.set_font('Helvetica', '', 9)
    pdf.baris_cell(30, 5, 'Petugas')
    pdf.set_font('Helvetica', 'B', 9)
    pdf.baris_cell(55, 5, _teks_aman(f": {nama_kasir}"), turun=True)
    pdf.set_x(110)
    pdf.set_font('Helvetica', '', 9)
    pdf.baris_cell(30, 5, 'Jenis')
    pdf.set_font('Helvetica', 'B', 9)
    pdf.baris_cell(55, 5, f": {'Penjualan Keluar' if is_jual else 'Pembelian Masuk'}", turun=True)

    # Tabel item transaksi
    y_tabel = 72
    pdf.set_xy(12, y_tabel)
    pdf.set_fill_color(17, 17, 17)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font('Helvetica', 'B', 8.5)
    pdf.baris_cell(26, 7.5, 'KODE', border=1, fill=True, align='C')
    pdf.baris_cell(66, 7.5, 'NAMA BARANG', border=1, fill=True, align='L')
    pdf.baris_cell(28, 7.5, 'MERK', border=1, fill=True, align='L')
    pdf.baris_cell(16, 7.5, 'QTY', border=1, fill=True, align='C')
    pdf.baris_cell(25, 7.5, 'HARGA', border=1, fill=True, align='R')
    pdf.baris_cell(25, 7.5, 'SUBTOTAL', border=1, fill=True, align='R', turun=True)

    pdf.set_x(12)
    pdf.set_fill_color(255, 255, 255)
    pdf.set_text_color(17, 17, 17)
    pdf.set_draw_color(17, 17, 17)
    pdf.set_line_width(0.45)
    pdf.set_font('Courier', 'B', 9)
    pdf.baris_cell(26, 10, _teks_aman(data.get('kode_barang')), border=1, align='C')
    pdf.set_font('Helvetica', 'B', 9)
    nama_brg = _teks_aman(data.get('nama_barang'))
    pdf.baris_cell(66, 10, nama_brg[:33], border=1, align='L')
    pdf.set_font('Helvetica', '', 8.5)
    merk_brg = _teks_aman(data.get('merk') or '-')
    pdf.baris_cell(28, 10, merk_brg[:15], border=1, align='L')
    pdf.set_font('Helvetica', 'B', 9)
    pdf.baris_cell(16, 10, str(int(data.get('jumlah', 0))), border=1, align='C')
    pdf.set_font('Helvetica', '', 8.5)
    pdf.baris_cell(25, 10, _format_rp(data.get('harga_satuan')), border=1, align='R')
    pdf.set_font('Helvetica', 'B', 9)
    pdf.baris_cell(25, 10, _format_rp(data.get('total')), border=1, align='R', turun=True)

    # Ringkasan pembayaran & stempel LUNAS
    y_bawah = 95
    pdf.kotak_shadow(12, y_bawah, 44, 18, fill_rgb=(188, 230, 255), shadow=1.0)
    pdf.set_xy(12, y_bawah + 3)
    pdf.set_font('Helvetica', 'B', 13)
    pdf.baris_cell(44, 6, 'LUNAS', align='C', turun=True)
    pdf.set_x(12)
    pdf.set_font('Helvetica', '', 7.5)
    pdf.baris_cell(44, 5, 'Pembayaran Terverifikasi', align='C')

    # Catatan & tanda tangan
    pdf.set_xy(60, y_bawah + 1)
    pdf.set_font('Helvetica', 'I', 8)
    pdf.set_text_color(70, 70, 70)
    pdf.multi_cell(
        52, 4,
        _teks_aman('Simpan kwitansi ini sebagai bukti transaksi resmi Kasir Toko OOP.'),
    )

    # Box Total, Bayar, Kembalian
    pdf.kotak_shadow(116, y_bawah, 82, 27, fill_rgb=(255, 255, 255), shadow=1.2)
    pdf.set_text_color(17, 17, 17)
    pdf.set_xy(119, y_bawah + 2.5)
    pdf.set_font('Helvetica', 'B', 9.5)
    pdf.baris_cell(34, 6.5, 'TOTAL')
    pdf.baris_cell(42, 6.5, _format_rp(data.get('total')), align='R', turun=True)

    pdf.set_x(119)
    pdf.set_font('Helvetica', '', 9)
    pdf.baris_cell(34, 6, 'BAYAR')
    pdf.baris_cell(42, 6, _format_rp(data.get('bayar')), align='R', turun=True)

    pdf.set_draw_color(17, 17, 17)
    pdf.set_line_width(0.35)
    pdf.line(119, y_bawah + 16, 195, y_bawah + 16)

    pdf.set_xy(119, y_bawah + 17.5)
    pdf.set_font('Helvetica', 'B', 10)
    pdf.baris_cell(34, 6.5, 'KEMBALIAN')
    pdf.baris_cell(42, 6.5, _format_rp(data.get('kembalian')), align='R', turun=True)

    # Footer kwitansi
    pdf.set_xy(12, 128)
    pdf.set_font('Helvetica', '', 7.5)
    pdf.set_text_color(80, 80, 80)
    waktu_cetak = datetime.now().strftime('%d/%m/%Y %H:%M:%S')
    pdf.baris_cell(100, 5, f"Dicetak pada {waktu_cetak} oleh {_teks_aman(nama_kasir)}", align='L')
    pdf.baris_cell(86, 5, 'Kasir Toko OOP - Sistem Penjualan & Pembelian', align='R')

    return bytes(pdf.output())


def buat_laporan_penjualan_pdf(laporan: dict, nama_pencetak: str = 'Admin') -> bytes:
    """Generate PDF Laporan Penjualan (harian, bulanan, tahunan) ukuran A4 Portrait."""
    periode = laporan['periode']
    label_periode = laporan['label_periode']
    ringkasan = laporan['ringkasan']
    rekap = laporan.get('rekap', [])
    produk_terlaris = laporan.get('produk_terlaris', [])
    items = laporan.get('items', [])

    judul_periode = f"Laporan Penjualan {periode.title()} - {label_periode}"
    pdf = _LaporanPDF(judul_periode=judul_periode, nama_pencetak=nama_pencetak)
    pdf.add_page()

    # Banner Header
    pdf.kotak_shadow(12, 12, 186, 24, fill_rgb=(255, 179, 193), shadow=1.4)
    pdf.set_xy(16, 14.5)
    pdf.set_font('Helvetica', 'B', 15)
    pdf.set_text_color(17, 17, 17)
    pdf.baris_cell(115, 7, 'LAPORAN PENJUALAN TOKO')
    pdf.set_font('Helvetica', 'B', 10)
    pdf.baris_cell(63, 7, f"PERIODE: {periode.upper()}", align='R', turun=True)

    pdf.set_x(16)
    pdf.set_font('Helvetica', 'B', 10.5)
    pdf.baris_cell(115, 6, _teks_aman(f"Rentang Waktu: {label_periode}"))
    pdf.set_font('Helvetica', '', 8.5)
    pdf.baris_cell(63, 6, f"Dicetak: {datetime.now().strftime('%d/%m/%Y %H:%M')}", align='R', turun=True)

    # 4 Kartu KPI Ringkasan
    y_kpi = 42
    kartu = [
        ('TOTAL TRANSAKSI', f"{ringkasan['total_transaksi']} nota", (226, 230, 243)),
        ('UNIT TERJUAL', f"{ringkasan['total_unit']} pcs", (255, 179, 193)),
        ('TOTAL OMZET', _format_rp(ringkasan['total_omzet']), (155, 193, 250)),
        ('ESTIMASI LABA', _format_rp(ringkasan['estimasi_laba']), (188, 230, 255)),
    ]
    lebar_k = 44.2
    gap_k = 3.0
    for idx, (label, nilai, warna) in enumerate(kartu):
        x_k = 12 + idx * (lebar_k + gap_k)
        pdf.kotak_shadow(x_k, y_kpi, lebar_k, 19, fill_rgb=warna, shadow=1.0)
        pdf.set_xy(x_k + 2.5, y_kpi + 3)
        pdf.set_font('Helvetica', 'B', 7.5)
        pdf.set_text_color(17, 17, 17)
        pdf.baris_cell(lebar_k - 5, 4.5, label, turun=True)
        pdf.set_x(x_k + 2.5)
        pdf.set_font('Helvetica', 'B', 10.5)
        pdf.baris_cell(lebar_k - 5, 7, _teks_aman(nilai), turun=True)

    pdf.set_y(67)

    # Rekapitulasi per periode (Jam / Tanggal / Bulan)
    if rekap:
        label_grup = {'harian': 'Jam', 'bulanan': 'Tanggal', 'tahunan': 'Bulan'}[periode]
        pdf.set_font('Helvetica', 'B', 10.5)
        pdf.baris_cell(186, 7, f"Rekapitulasi Penjualan per {label_grup}", turun=True)

        pdf.set_fill_color(17, 17, 17)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font('Helvetica', 'B', 8.5)
        pdf.baris_cell(62, 7, label_grup.upper(), border=1, fill=True, align='L')
        pdf.baris_cell(38, 7, 'TRANSAKSI', border=1, fill=True, align='C')
        pdf.baris_cell(36, 7, 'UNIT TERJUAL', border=1, fill=True, align='C')
        pdf.baris_cell(50, 7, 'OMZET', border=1, fill=True, align='R', turun=True)

        pdf.set_text_color(17, 17, 17)
        pdf.set_font('Helvetica', '', 8.5)
        for idx, row in enumerate(rekap):
            fill = (idx % 2 == 1)
            pdf.set_fill_color(246, 245, 238) if fill else pdf.set_fill_color(255, 255, 255)
            pdf.baris_cell(62, 6.5, _teks_aman(row['label']), border=1, fill=fill)
            pdf.baris_cell(38, 6.5, str(int(row['total_transaksi'])), border=1, fill=fill, align='C')
            pdf.baris_cell(36, 6.5, str(int(row['total_unit'])), border=1, fill=fill, align='C')
            pdf.baris_cell(50, 6.5, _format_rp(row['total_omzet']), border=1, fill=fill, align='R', turun=True)
        pdf.ln(4)

    # Produk Terlaris
    if produk_terlaris:
        pdf.set_font('Helvetica', 'B', 10.5)
        pdf.set_text_color(17, 17, 17)
        pdf.baris_cell(186, 7, 'Top 5 Barang Terlaris', turun=True)

        pdf.set_fill_color(17, 17, 17)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font('Helvetica', 'B', 8.5)
        pdf.baris_cell(28, 7, 'KODE', border=1, fill=True, align='C')
        pdf.baris_cell(82, 7, 'NAMA BARANG', border=1, fill=True, align='L')
        pdf.baris_cell(28, 7, 'TERJUAL', border=1, fill=True, align='C')
        pdf.baris_cell(48, 7, 'OMZET', border=1, fill=True, align='R', turun=True)

        pdf.set_text_color(17, 17, 17)
        pdf.set_font('Helvetica', '', 8.5)
        for idx, p in enumerate(produk_terlaris):
            fill = (idx % 2 == 1)
            pdf.set_fill_color(246, 245, 238) if fill else pdf.set_fill_color(255, 255, 255)
            pdf.baris_cell(28, 6.5, _teks_aman(p['kode_barang']), border=1, fill=fill, align='C')
            pdf.baris_cell(82, 6.5, _teks_aman(p['nama_barang'])[:42], border=1, fill=fill)
            pdf.baris_cell(28, 6.5, f"{int(p['total_unit'])} pcs", border=1, fill=fill, align='C')
            pdf.baris_cell(48, 6.5, _format_rp(p['total_omzet']), border=1, fill=fill, align='R', turun=True)
        pdf.ln(4)

    # Tabel Rincian Transaksi
    pdf.set_font('Helvetica', 'B', 10.5)
    pdf.set_text_color(17, 17, 17)
    pdf.baris_cell(186, 7, 'Rincian Transaksi Penjualan', turun=True)

    if not items:
        pdf.kotak_shadow(12, pdf.get_y() + 1, 186, 16, fill_rgb=(255, 245, 245), shadow=1.0)
        pdf.set_xy(15, pdf.get_y() + 6)
        pdf.set_font('Helvetica', 'B', 9.5)
        pdf.baris_cell(180, 6, _teks_aman(f"Belum ada transaksi penjualan pada periode {label_periode}."), align='C')
        return bytes(pdf.output())

    def cetak_header_rincian():
        pdf.set_fill_color(17, 17, 17)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font('Helvetica', 'B', 8)
        pdf.baris_cell(10, 7, 'NO', border=1, fill=True, align='C')
        pdf.baris_cell(14, 7, 'ID', border=1, fill=True, align='C')
        pdf.baris_cell(28, 7, 'TANGGAL', border=1, fill=True, align='C')
        pdf.baris_cell(34, 7, 'PELANGGAN', border=1, fill=True, align='L')
        pdf.baris_cell(44, 7, 'BARANG', border=1, fill=True, align='L')
        pdf.baris_cell(12, 7, 'QTY', border=1, fill=True, align='C')
        pdf.baris_cell(21, 7, 'HARGA', border=1, fill=True, align='R')
        pdf.baris_cell(23, 7, 'TOTAL', border=1, fill=True, align='R', turun=True)

    cetak_header_rincian()
    pdf.set_font('Helvetica', '', 8)
    pdf.set_text_color(17, 17, 17)

    for idx, item in enumerate(items, start=1):
        if pdf.get_y() > 266:
            pdf.add_page()
            cetak_header_rincian()
            pdf.set_font('Helvetica', '', 8)
            pdf.set_text_color(17, 17, 17)

        fill = (idx % 2 == 0)
        pdf.set_fill_color(246, 245, 238) if fill else pdf.set_fill_color(255, 255, 255)
        pdf.baris_cell(10, 6.2, str(idx), border=1, fill=fill, align='C')
        pdf.baris_cell(14, 6.2, f"#{int(item['id'])}", border=1, fill=fill, align='C')
        pdf.baris_cell(28, 6.2, _format_waktu(item['tanggal']), border=1, fill=fill, align='C')
        pdf.baris_cell(34, 6.2, _teks_aman(item['nama_orang'])[:18], border=1, fill=fill)
        pdf.baris_cell(44, 6.2, _teks_aman(item['nama_barang'])[:23], border=1, fill=fill)
        pdf.baris_cell(12, 6.2, str(int(item['jumlah'])), border=1, fill=fill, align='C')
        pdf.baris_cell(21, 6.2, _format_rp(item['harga_satuan']), border=1, fill=fill, align='R')
        pdf.baris_cell(23, 6.2, _format_rp(item['total']), border=1, fill=fill, align='R', turun=True)

    # Baris Total Akhir
    pdf.set_fill_color(255, 179, 193)
    pdf.set_font('Helvetica', 'B', 8.5)
    pdf.baris_cell(130, 7.5, 'GRAND TOTAL PENJUALAN', border=1, fill=True, align='R')
    pdf.baris_cell(12, 7.5, str(ringkasan['total_unit']), border=1, fill=True, align='C')
    pdf.baris_cell(21, 7.5, '-', border=1, fill=True, align='C')
    pdf.baris_cell(23, 7.5, _format_rp(ringkasan['total_omzet']), border=1, fill=True, align='R', turun=True)

    return bytes(pdf.output())
