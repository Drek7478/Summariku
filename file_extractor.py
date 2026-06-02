"""
Modul Ekstraksi Teks dari File PDF dan DOCX
Dilengkapi pembersihan teks untuk PDF jurnal ilmiah 2 kolom

Fitur Pembersihan:
- Perbaikan kata terpotong (hyphenation)
- Filter baris kotor (header, footer, caption, data tabel)
- Penggabungan baris terpotong karena wrapping kolom
- Pemotongan bagian daftar pustaka dan referensi
- Normalisasi spasi dan karakter

Library:
- PyMuPDF (fitz) untuk ekstraksi PDF
- python-docx untuk ekstraksi DOCX

@author: SumariKu
@version: 4.0.0
"""

import io
import re
import traceback


# ============================================================
# FUNGSI PEMBERSIHAN TEKS PDF
# ============================================================

def bersihkan_teks_pdf(text):
    """
    Fungsi utama pembersihan teks hasil ekstraksi PDF.
    Memanggil semua fungsi helper secara berurutan untuk
    menghasilkan teks narasi yang bersih dan siap diringkas.
    
    Urutan pemrosesan:
    1. Perbaiki kata terpotong karena hyphenation
    2. Split menjadi baris-baris
    3. Filter baris kotor (header, footer, caption, dll.)
    4. Gabungkan baris yang terpotong karena wrapping kolom
    5. Potong bagian daftar pustaka dan referensi
    6. Normalisasi spasi dan karakter
    
    Args:
        text (str): Teks mentah hasil ekstraksi PDF
        
    Returns:
        str: Teks bersih yang sudah siap diringkas
    """
    if not text or not text.strip():
        return ""
    
    # Langkah 1: Perbaiki kata terpotong (hyphenation)
    text = perbaiki_kata_terpotong(text)
    
    # Langkah 2: Split menjadi baris-baris
    lines = text.split('\n')
    
    # Langkah 3: Filter baris kotor
    lines = filter_baris_kotor(lines)
    
    # Langkah 4: Gabungkan baris yang terpotong
    text = gabungkan_baris_terpotong(lines)
    
    # Langkah 5: Potong bagian daftar pustaka
    text = potong_daftar_pustaka(text)
    
    # Langkah 6: Normalisasi spasi
    text = normalisasi_spasi(text)
    
    return text


def perbaiki_kata_terpotong(text):
    """
    Memperbaiki kata yang terpotong karena tanda hubung di akhir baris.
    Ini terjadi karena layout kolom PDF yang sempit memaksa kata
    dipotong dengan tanda hubung.
    
    Contoh:
    - "pember-\ndayaan" → "pemberdayaan"
    - "biokon-\nversi" → "biokonversi"
    - "pengelola-\nan" → "pengelolaan"
    - "masya-\nrakat" → "masyarakat"
    
    Args:
        text (str): Teks dengan kata terpotong
        
    Returns:
        str: Teks dengan kata yang sudah diperbaiki
    """
    # Pattern: huruf + "-" + newline + huruf
    # Menangkap kata yang dipotong dengan tanda hubung di akhir baris
    text = re.sub(r'(\w+)-\n(\w+)', r'\1\2', text)
    
    # Pattern: huruf + "- " + newline + huruf (dengan spasi setelah dash)
    text = re.sub(r'(\w+)-\s*\n\s*(\w+)', r'\1\2', text)
    
    return text


def filter_baris_kotor(lines):
    """
    Memfilter baris-baris teks kotor dari hasil ekstraksi PDF jurnal ilmiah.
    
    Baris yang dibuang:
    - Nomor halaman berdiri sendiri (94, 95, 96)
    - Baris copyright (© 2023...)
    - Baris ISSN dan DOI
    - Info volume jurnal (Volume 21 Issue 1)
    - Caption gambar dan tabel (Gambar 1., Tabel 2.)
    - Data angka dari tabel (70,35 74,94 79,54...)
    - Baris sitasi penulis (Zahra, Afifah...)
    - Nama jurnal di header
    - URL
    
    Args:
        lines (list): Daftar baris teks
        
    Returns:
        list: Daftar baris yang sudah difilter
    """
    # ============================================
    # Pola regex untuk baris yang harus dibuang
    # ============================================
    POLA_BUANG = [
        r"^\s*\d{1,3}\s*$",                              # nomor halaman berdiri sendiri
        r"©\s*\d{4}",                                     # baris copyright
        r"ISSN\s*\d{4}",                                  # baris ISSN
        r"^(Volume|Issue|Vol\.?)\s+\d+",                  # info volume jurnal
        r"^\d{1,3}\s*\(\d{1,2}\)\s*:\s*\d+",              # format "21(1): 94-105"
        r"doi\s*[:\.]?\s*10\.\d{4,}",                    # baris mengandung DOI
        r"^(Gambar|Tabel|Figure|Table)\s+\d+[\.\:]",      # caption gambar dan tabel
        r"^(\s*\d+[,\.]\d+\s*){4,}",                      # 4+ angka desimal berturutan
        r"^([A-Z][a-z]+,\s+[A-Z].*\(\d{4}\))",           # sitasi penulis "Nama, A. (tahun)"
        r"^(Jurnal|Journal)\s+[A-Z]",                      # nama jurnal di header
        r"^\s*https?://",                                  # URL
        r"^e-?mail\s*:",                                  # baris email
        r"^\d+[A-Z][a-z]+.*\d+[A-Z][a-z]+",              # afiliasi dengan superscript
        r"^[A-Z][a-z]+,\s+[A-Z]\.",                       # nama penulis singkat
        r"^Sumber\s*:",                                    # sumber data
        r"^(Hasil|Uji)\s+(Analisis|Validitas)",            # header analisis
        r"^Kata kunci\s*:",                                # baris kata kunci
        r"^Keywords\s*:",                                  # baris keywords
        r"^Citation\s*:",                                  # baris citation
    ]
    
    # Kompilasi semua pola untuk performa
    pola_terkompilasi = [re.compile(p, re.IGNORECASE) for p in POLA_BUANG]
    
    hasil = []
    total_dibuang = 0
    
    for baris in lines:
        baris_stripped = baris.strip()
        
        # Lewati baris kosong (tetap dipertahankan)
        if not baris_stripped:
            hasil.append(baris)
            continue
        
        # Buang baris terlalu pendek tanpa huruf
        if len(baris_stripped) < 3 and not any(c.isalpha() for c in baris_stripped):
            total_dibuang += 1
            continue
        
        # Cek apakah cocok dengan salah satu pola
        harus_dibuang = False
        for pola in pola_terkompilasi:
            if pola.search(baris_stripped):
                harus_dibuang = True
                total_dibuang += 1
                break
        
        if not harus_dibuang:
            hasil.append(baris)
    
    if total_dibuang > 0:
        print(f"🧹 filter_baris_kotor: {total_dibuang} baris dibuang")
    
    return hasil


def gabungkan_baris_terpotong(lines):
    """
    Menggabungkan baris-baris yang terpotong karena wrapping kolom PDF.
    
    Logika penggabungan:
    1. Jika baris TIDAK diakhiri . ? ! : ; dan baris berikutnya dimulai huruf KECIL
       → gabungkan dengan spasi (kalimat terpotong)
    2. Jika baris diakhiri huruf biasa dan baris berikutnya dimulai huruf KAPITAL
       dengan panjang > 15 karakter → tambahkan spasi (lanjutan paragraf)
    3. Jika baris diakhiri . ! ? dan baris berikutnya dimulai huruf KAPITAL
       → tambahkan newline ganda (paragraf baru)
    
    Args:
        lines (list): Daftar baris teks
        
    Returns:
        str: Teks dengan baris yang sudah digabungkan
    """
    if not lines:
        return ""
    
    hasil = []
    i = 0
    
    while i < len(lines):
        baris = lines[i].strip()
        
        # Lewati baris kosong
        if not baris:
            # Baris kosong menandakan paragraf baru
            if hasil and not hasil[-1].endswith('\n\n'):
                hasil.append('\n\n')
            i += 1
            continue
        
        # Cek baris berikutnya
        if i + 1 < len(lines):
            baris_berikutnya = lines[i + 1].strip()
            
            if baris_berikutnya:
                # Kondisi 1: Baris tidak diakhiri tanda baca akhir dan
                # baris berikutnya dimulai huruf kecil → gabungkan
                tidak_akhir_kalimat = not baris.endswith(('.', '!', '?', ':', ';'))
                mulai_huruf_kecil = baris_berikutnya[0].islower()
                
                if tidak_akhir_kalimat and mulai_huruf_kecil:
                    hasil.append(baris + ' ')
                    i += 1
                    continue
                
                # Kondisi 2: Baris diakhiri koma dan baris berikutnya
                # dimulai huruf kecil → gabungkan
                if baris.endswith(',') and mulai_huruf_kecil:
                    hasil.append(baris + ' ')
                    i += 1
                    continue
                
                # Kondisi 3: Baris diakhiri titik dan baris berikutnya
                # dimulai huruf kapital → paragraf baru
                if baris.endswith(('.', '!', '?')) and baris_berikutnya[0].isupper():
                    hasil.append(baris + '\n\n')
                    i += 1
                    continue
                
                # Kondisi 4: Baris tidak diakhiri tanda baca dan
                # baris berikutnya dimulai huruf kapital dengan panjang > 15
                # → lanjutan paragraf yang sama
                if (tidak_akhir_kalimat and 
                    baris_berikutnya[0].isupper() and 
                    len(baris_berikutnya) > 15):
                    hasil.append(baris + ' ')
                    i += 1
                    continue
        
        # Default: tambahkan baris dengan spasi di akhir
        hasil.append(baris + ' ')
        i += 1
    
    # Gabungkan semua menjadi string
    teks_gabung = ''.join(hasil)
    
    # Hapus spasi sebelum newline
    teks_gabung = re.sub(r' +\n', '\n', teks_gabung)
    
    # Hapus spasi di akhir teks
    teks_gabung = teks_gabung.rstrip()
    
    return teks_gabung


def potong_daftar_pustaka(text):
    """
    Memotong teks pada penanda bagian tidak relevan seperti
    Daftar Pustaka, References, atau Ucapan Terima Kasih.
    
    Semua teks setelah penanda tersebut dihapus karena
    tidak relevan untuk diringkas.
    
    Bagian yang dipertahankan:
    - Abstrak
    - Pendahuluan
    - Metode Penelitian
    - Hasil dan Pembahasan
    - Kesimpulan
    
    Bagian yang dipotong:
    - Daftar Pustaka
    - Referensi
    - Ucapan Terima Kasih
    - Lampiran
    
    Args:
        text (str): Teks lengkap hasil ekstraksi
        
    Returns:
        str: Teks yang sudah dipotong pada bagian tidak relevan
    """
    PENANDA_POTONG = [
        "daftar pustaka",
        "references",
        "referensi",
        "bibliography",
        "daftar acuan",
        "daftar referensi",
        "reference list",
        "ucapan terima kasih",
        "acknowledgement",
        "acknowledgment",
        "acknowledgements",
        "ucapan terimakasih",
        "penghargaan",
        "lampiran",
        "appendix",
        "appendices",
    ]
    
    baris_list = text.split('\n')
    indeks_potong = None
    
    for i, baris in enumerate(baris_list):
        baris_lower = baris.strip().lower()
        
        # Hapus tanda baca dan spasi di awal/akhir
        baris_bersih = re.sub(r'^[\s\W]+|[\s\W]+$', '', baris_lower)
        
        for penanda in PENANDA_POTONG:
            # Cocokkan jika baris sama persis atau diawali penanda
            if baris_bersih == penanda or baris_bersih.startswith(penanda):
                indeks_potong = i
                print(f"✂️ Ditemukan penanda '{baris.strip()}' di baris {i+1}, "
                      f"memotong {len(baris_list) - i} baris setelahnya")
                break
        
        if indeks_potong is not None:
            break
    
    if indeks_potong is not None:
        teks_dipotong = '\n'.join(baris_list[:indeks_potong])
        return teks_dipotong.strip()
    
    return text


def normalisasi_spasi(text):
    """
    Membersihkan karakter dan spasi tidak perlu dari teks.
    
    Operasi:
    - Ganti form feed (\x0c) dengan spasi (pemisah halaman PDF)
    - Ganti tab (\t) dengan spasi
    - Ganti carriage return (\r) dengan newline
    - Ganti 2+ spasi berturutan dengan 1 spasi
    - Ganti 3+ newline berturutan dengan 2 newline (maks 1 baris kosong)
    - Strip whitespace di awal dan akhir teks
    
    Args:
        text (str): Teks yang akan dinormalisasi
        
    Returns:
        str: Teks yang sudah dinormalisasi
    """
    if not text:
        return ""
    
    # Ganti karakter khusus
    text = text.replace('\x0c', ' ')   # Form feed → spasi
    text = text.replace('\t', ' ')     # Tab → spasi
    text = text.replace('\r', '\n')    # Carriage return → newline
    
    # Hapus spasi ganda atau lebih
    text = re.sub(r' {2,}', ' ', text)
    
    # Hapus newline berlebih (maks 2 newline = 1 baris kosong)
    text = re.sub(r'\n{3,}', '\n\n', text)
    
    # Hapus spasi sebelum newline
    text = re.sub(r' +\n', '\n', text)
    
    # Hapus newline sebelum spasi
    text = re.sub(r'\n +', '\n', text)
    
    # Strip whitespace di awal dan akhir
    text = text.strip()
    
    # Hapus baris yang hanya berisi spasi
    lines = text.split('\n')
    lines = [l for l in lines if l.strip()]
    text = '\n'.join(lines)
    
    return text


# ============================================================
# FUNGSI EKSTRAKSI PDF
# ============================================================

def extract_text_from_pdf(file_bytes):
    """
    Mengekstrak teks dari file PDF dan membersihkannya.
    
    Menggunakan PyMuPDF (fitz) untuk ekstraksi teks,
    kemudian membersihkan hasilnya dengan bersihkan_teks_pdf().
    
    Args:
        file_bytes (bytes): Byte content dari file PDF
        
    Returns:
        dict: {
            'extracted_text': str,   # Teks bersih hasil ekstraksi
            'page_count': int,       # Jumlah halaman PDF
            'success': bool          # Status keberhasilan
        }
        
    Raises:
        ValueError: Jika PDF terenkripsi atau tidak ada teks
        Exception: Jika terjadi error saat ekstraksi
    """
    try:
        import fitz  # PyMuPDF
        
        # Buka PDF dari bytes
        pdf_document = fitz.open(stream=io.BytesIO(file_bytes), filetype="pdf")
        
        # Cek apakah PDF terenkripsi
        if pdf_document.is_encrypted:
            raise ValueError("File PDF terenkripsi dan tidak dapat dibaca")
        
        # Ekstrak teks dari setiap halaman
        extracted_text = []
        page_count = pdf_document.page_count
        
        for page_num in range(page_count):
            page = pdf_document[page_num]
            page_text = page.get_text("text")
            
            if page_text.strip():
                extracted_text.append(page_text)
        
        pdf_document.close()
        
        if not extracted_text:
            raise ValueError("Tidak ada teks yang dapat diekstrak dari PDF")
        
        # Gabungkan semua halaman
        full_text = '\n'.join(extracted_text)
        
        # ============================================
        # PANGGIL FUNGSI PEMBERSIHAN
        # ============================================
        full_text = bersihkan_teks_pdf(full_text)
        
        # Validasi hasil
        if len(full_text.strip()) < 50:
            raise ValueError(
                "Teks yang berhasil diekstrak terlalu sedikit. "
                "PDF mungkin berisi gambar/scan. "
                "Sistem hanya memproses PDF dengan teks digital."
            )
        
        print(f"📄 PDF berhasil diekstrak: {page_count} halaman, "
              f"{len(full_text.split())} kata")
        
        return {
            'extracted_text': full_text,
            'page_count': page_count,
            'success': True
        }
        
    except Exception as e:
        traceback.print_exc()
        raise Exception(f"Gagal mengekstrak teks dari PDF: {str(e)}")


# ============================================================
# FUNGSI EKSTRAKSI DOCX
# ============================================================

def extract_text_from_docx(file_bytes):
    """
    Mengekstrak teks dari file DOCX.
    
    Menangani:
    - Paragraf normal
    - Heading (ditandai dengan UPPERCASE)
    - Tabel (teks sel digabung dengan pemisah |)
    
    Args:
        file_bytes (bytes): Byte content dari file DOCX
        
    Returns:
        dict: {
            'extracted_text': str,
            'paragraph_count': int,
            'table_count': int,
            'success': bool
        }
        
    Raises:
        ValueError: Jika tidak ada teks yang dapat diekstrak
        Exception: Jika file DOCX rusak
    """
    try:
        from docx import Document
        
        # Buka DOCX dari bytes
        doc = Document(io.BytesIO(file_bytes))
        
        # Ekstrak teks dari setiap paragraf
        extracted_text = []
        paragraph_count = 0
        
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                extracted_text.append(paragraph.text)
                paragraph_count += 1
        
        # Ekstrak teks dari tabel jika ada
        table_count = 0
        for table in doc.tables:
            for row in table.rows:
                row_text = []
                for cell in row.cells:
                    if cell.text.strip():
                        row_text.append(cell.text.strip())
                if row_text:
                    extracted_text.append(' | '.join(row_text))
            table_count += 1
        
        if not extracted_text:
            raise ValueError("Tidak ada teks yang dapat diekstrak dari DOCX")
        
        full_text = '\n'.join(extracted_text)
        
        return {
            'extracted_text': full_text,
            'paragraph_count': paragraph_count,
            'table_count': table_count,
            'success': True
        }
        
    except Exception as e:
        traceback.print_exc()
        raise Exception(f"Gagal mengekstrak teks dari DOCX: {str(e)}")


# ============================================================
# FUNGSI ENTRY POINT
# ============================================================

def extract_text_from_file(file_bytes, filename):
    """
    Fungsi entry point untuk ekstraksi teks dari file.
    Dipanggil dari app.py.
    
    Mendeteksi tipe file berdasarkan ekstensi dan
    memanggil fungsi ekstraksi yang sesuai.
    
    Args:
        file_bytes (bytes): Byte content dari file
        filename (str): Nama file asli (untuk deteksi ekstensi)
        
    Returns:
        dict: {
            'extracted_text': str,
            'page_count': int,      # untuk PDF
            'paragraph_count': int, # untuk DOCX
            'table_count': int,     # untuk DOCX
            'success': bool
        }
        
    Raises:
        ValueError: Jika format tidak didukung atau file terlalu besar
    """
    filename_lower = filename.lower()
    
    # Validasi ukuran file (maks 10 MB)
    max_size = 10 * 1024 * 1024  # 10 MB dalam bytes
    if len(file_bytes) > max_size:
        raise ValueError("Ukuran file terlalu besar. Maksimal 10 MB")
    
    # Ekstrak berdasarkan ekstensi
    if filename_lower.endswith('.pdf'):
        return extract_text_from_pdf(file_bytes)
    elif filename_lower.endswith('.docx'):
        return extract_text_from_docx(file_bytes)
    else:
        raise ValueError("Format file tidak didukung. Gunakan file PDF atau DOCX")


# ============================================================
# TESTING MANDIRI
# ============================================================

if __name__ == '__main__':
    import sys
    import os
    
    if len(sys.argv) > 1:
        filepath = sys.argv[1]
        
        if not os.path.exists(filepath):
            print(f"❌ File tidak ditemukan: {filepath}")
            sys.exit(1)
        
        with open(filepath, 'rb') as f:
            file_bytes = f.read()
        
        nama_file = os.path.basename(filepath)
        
        try:
            result = extract_text_from_file(file_bytes, nama_file)
            
            teks = result['extracted_text']
            page_count = result.get('page_count', 0)
            
            jumlah_karakter = len(teks)
            jumlah_kata = len(teks.split())
            jumlah_kalimat = teks.count('.') + teks.count('!') + teks.count('?')
            
            print(f"\n{'='*60}")
            print(f"📊 HASIL EKSTRAKSI")
            print(f"{'='*60}")
            print(f"📄 Nama File    : {nama_file}")
            print(f"📑 Jumlah Hal   : {page_count}")
            print(f"📝 Karakter     : {jumlah_karakter:,}")
            print(f"📝 Kata         : {jumlah_kata:,}")
            print(f"📝 Kalimat      : {jumlah_kalimat:,}")
            print(f"{'='*60}")
            
            print(f"\n📖 500 KARAKTER PERTAMA:")
            print(f"{'─'*40}")
            print(teks[:500])
            
            print(f"\n📖 500 KARAKTER TERAKHIR:")
            print(f"{'─'*40}")
            print(teks[-500:] if len(teks) > 500 else teks)
            
            # Simpan hasil ke file
            nama_output = nama_file.rsplit('.', 1)[0] + '_hasil_ekstraksi.txt'
            with open(nama_output, 'w', encoding='utf-8') as f:
                f.write(teks)
            
            print(f"\n✅ Hasil ekstraksi disimpan ke: {nama_output}")
            
        except ValueError as e:
            print(f"❌ Error validasi: {e}")
            sys.exit(1)
        except Exception as e:
            print(f"❌ Error: {e}")
            traceback.print_exc()
            sys.exit(1)
    else:
        print("=" * 60)
        print("  File Extractor - SumariKu v4.0")
        print("  Ekstraksi & Pembersihan Teks PDF/DOCX")
        print("=" * 60)
        print()
        print("  Penggunaan:")
        print("    python file_extractor.py <path/to/file.pdf>")
        print()
        print("  Contoh:")
        print("    python file_extractor.py jurnal.pdf")
        print("    python file_extractor.py \"D:\\Documents\\paper.pdf\"")
        print()
        print("  Fitur Pembersihan:")
        print("    ✅ Perbaikan kata terpotong (hyphenation)")
        print("    ✅ Filter baris kotor (header, caption, data tabel)")
        print("    ✅ Penggabungan baris terpotong (wrapping kolom)")
        print("    ✅ Pemotongan daftar pustaka & referensi")
        print("    ✅ Normalisasi spasi & karakter")
        print("=" * 60)