"""
Modul untuk ekstraksi teks dari file PDF dan DOCX
"""

import io
import traceback

def extract_text_from_pdf(file_bytes):
    """
    Mengekstrak teks dari file PDF
    
    Args:
        file_bytes (bytes): Byte content dari file PDF
        
    Returns:
        dict: Teks yang diekstrak dan metadata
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
        
        full_text = '\n'.join(extracted_text)
        
        return {
            'extracted_text': full_text,
            'page_count': page_count,
            'success': True
        }
        
    except Exception as e:
        traceback.print_exc()
        raise Exception(f"Gagal mengekstrak teks dari PDF: {str(e)}")

def extract_text_from_docx(file_bytes):
    """
    Mengekstrak teks dari file DOCX
    
    Args:
        file_bytes (bytes): Byte content dari file DOCX
        
    Returns:
        dict: Teks yang diekstrak dan metadata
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

def extract_text_from_file(file_bytes, filename):
    """
    Router untuk mengekstrak teks berdasarkan tipe file
    
    Args:
        file_bytes (bytes): Byte content dari file
        filename (str): Nama file asli
        
    Returns:
        dict: Teks yang diekstrak dan metadata
    """
    filename_lower = filename.lower()
    
    # Validasi ukuran file (maks 10 MB)
    max_size = 10 * 1024 * 1024  # 10 MB in bytes
    if len(file_bytes) > max_size:
        raise ValueError("Ukuran file terlalu besar. Maksimal 10 MB")
    
    # Ekstrak berdasarkan ekstensi
    if filename_lower.endswith('.pdf'):
        return extract_text_from_pdf(file_bytes)
    elif filename_lower.endswith('.docx'):
        return extract_text_from_docx(file_bytes)
    else:
        raise ValueError("Format file tidak didukung. Gunakan file PDF atau DOCX")