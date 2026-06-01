"""
Aplikasi Web Sistem Peringkasan Teks Otomatis
Menggunakan Metode TextRank untuk Teks Bahasa Indonesia

Fitur:
- Peringkasan teks otomatis (TextRank)
- Upload file PDF & DOCX
- Riwayat ringkasan (session-based)
- Evaluasi ROUGE Score (Manual & Otomatis)
- 6 Metrik ROUGE: ROUGE-1, ROUGE-2, ROUGE-L, ROUGE-SU4, ROUGE-Content, ROUGE-Weighted
- Halaman panduan lengkap

@author: SumariKu
@version: 1.0.0
"""

import os
import uuid
import traceback
from datetime import datetime
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from werkzeug.utils import secure_filename
from textrank import TextRankSummarizer
from file_extractor import extract_text_from_file
from rouge_evaluator import RougeEvaluator

# ============================================================
# INISIALISASI FLASK
# ============================================================
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024  # Maks 10 MB
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['SECRET_KEY'] = 'textrank-summarizer-2024-secret-key-ubah-ini-12345'

# Buat folder upload jika belum ada
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# ============================================================
# INISIALISASI MODUL
# ============================================================

# TextRank Summarizer (global)
summarizer = TextRankSummarizer()

# RougeEvaluator (global)
rouge_evaluator = RougeEvaluator()

# ============================================================
# ROUTE HALAMAN
# ============================================================

@app.route('/')
def index():
    """Halaman utama - Peringkasan teks"""
    return render_template('index.html')


@app.route('/history')
def history():
    """Halaman riwayat ringkasan"""
    history_data = session.get('history', [])
    return render_template('history.html', history=history_data)


@app.route('/guide')
def guide():
    """Halaman panduan penggunaan"""
    return render_template('guide.html')


@app.route('/evaluation')
def evaluation_page():
    """Halaman evaluasi ROUGE Score"""
    return render_template('evaluation.html')


# ============================================================
# ROUTE API - PERINGKASAN
# ============================================================

@app.route('/summarize', methods=['POST'])
def summarize():
    """
    API endpoint untuk meringkas teks
    
    Request JSON:
        {
            "text": "teks yang akan diringkas...",
            "mode": "ratio" | "sentences",
            "ratio": 0.3,          // untuk mode "ratio" (10-50%)
            "num_sentences": 5,    // untuk mode "sentences" (1-15)
            "sumber": "Teks Manual" // opsional, untuk history
        }
    
    Response JSON:
        {
            "error": false,
            "data": {
                "summary": "ringkasan teks...",
                "selected_sentences": [0, 2, 4],
                "original_word_count": 350,
                "summary_word_count": 105,
                "compression_ratio": 70.0,
                "sentence_scores": [1.0, 0.85, 0.42, ...]
            }
        }
    """
    try:
        # Parse request
        data = request.get_json()
        
        if not data or 'text' not in data:
            return jsonify({
                'error': True,
                'message': 'Teks tidak boleh kosong'
            }), 400
        
        text = data['text'].strip()
        mode = data.get('mode', 'ratio')
        sumber = data.get('sumber', 'Teks Manual')
        
        # Validasi teks
        if not text:
            return jsonify({
                'error': True,
                'message': 'Teks tidak boleh kosong'
            }), 400
        
        # Proses peringkasan berdasarkan mode
        if mode == 'sentences':
            num_sentences = data.get('num_sentences', 5)
            result = summarizer.summarize(text, num_sentences=num_sentences)
            mode_string = f"{num_sentences} Kalimat"
        else:
            ratio = data.get('ratio', 0.3)
            result = summarizer.summarize(text, ratio=ratio)
            mode_string = f"Persentase {int(ratio * 100)}%"
        
        # ============================================
        # SIMPAN KE SESSION HISTORY
        # ============================================
        if 'history' not in session:
            session['history'] = []
        
        # Buat preview teks (120 karakter pertama)
        original_preview = text[:120]
        if len(text) > 120:
            original_preview += "..."
        
        summary_preview = result['summary'][:120]
        if len(result['summary']) > 120:
            summary_preview += "..."
        
        history_item = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now().strftime("%d %b %Y, %H:%M"),
            "sumber": sumber,
            "original_preview": original_preview,
            "summary_preview": summary_preview,
            "original_wc": result['original_word_count'],
            "summary_wc": result['summary_word_count'],
            "compression": result['compression_ratio'],
            "mode": mode_string,
            "selected_count": len(result['selected_sentences'])
        }
        
        # Insert di awal (terbaru di atas)
        session['history'].insert(0, history_item)
        
        # Batasi maksimal 20 item
        session['history'] = session['history'][:20]
        
        # ============================================
        # SIMPAN UNTUK AUTO-EVALUASI ROUGE
        # ============================================
        session['last_original_text'] = text[:10000]  # Maks 10000 karakter
        session['last_summary_text'] = result['summary']
        
        session.modified = True
        
        return jsonify({
            'error': False,
            'data': result
        })
        
    except ValueError as e:
        return jsonify({
            'error': True,
            'message': str(e)
        }), 400
        
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            'error': True,
            'message': f'Terjadi kesalahan internal: {str(e)}'
        }), 500


# ============================================================
# ROUTE API - UPLOAD FILE
# ============================================================

@app.route('/upload', methods=['POST'])
def upload():
    """
    API endpoint untuk upload dan ekstrak teks dari file
    
    Request: multipart/form-data dengan field "file"
    Mendukung: .pdf dan .docx (maks 10 MB)
    
    Response JSON:
        {
            "error": false,
            "data": {
                "extracted_text": "teks yang diekstrak...",
                "page_count": 5,
                "filename": "dokumen.pdf"
            }
        }
    """
    try:
        # Cek apakah file ada dalam request
        if 'file' not in request.files:
            return jsonify({
                'error': True,
                'message': 'Tidak ada file yang diunggah'
            }), 400
        
        file = request.files['file']
        
        # Cek apakah user memilih file
        if file.filename == '':
            return jsonify({
                'error': True,
                'message': 'Tidak ada file yang dipilih'
            }), 400
        
        # Validasi ekstensi file
        allowed_extensions = {'pdf', 'docx'}
        file_ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
        
        if file_ext not in allowed_extensions:
            return jsonify({
                'error': True,
                'message': f'Format file tidak didukung. Gunakan PDF atau DOCX. Format saat ini: .{file_ext}'
            }), 400
        
        # Baca file
        file_bytes = file.read()
        
        # Ekstrak teks dari file
        result = extract_text_from_file(file_bytes, file.filename)
        
        # Tambahkan nama file ke response
        result['filename'] = file.filename
        
        return jsonify({
            'error': False,
            'data': result
        })
        
    except ValueError as e:
        return jsonify({
            'error': True,
            'message': str(e)
        }), 400
        
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            'error': True,
            'message': f'Gagal memproses file: {str(e)}'
        }), 500


# ============================================================
# ROUTE API - EVALUASI ROUGE (MANUAL)
# ============================================================

@app.route('/evaluate', methods=['POST'])
def evaluate_rouge():
    """
    API endpoint untuk evaluasi ROUGE score (MANUAL)
    User memasukkan ringkasan referensi dan ringkasan sistem secara manual
    
    Request JSON:
        {
            "reference_summary": "ringkasan referensi dari manusia...",
            "system_summary": "ringkasan hasil sistem TextRank..."
        }
    
    Response JSON:
        {
            "error": false,
            "data": {
                "rouge_1": {"precision": 0.75, "recall": 0.68, "f1": 0.71},
                "rouge_2": {"precision": 0.50, "recall": 0.45, "f1": 0.47},
                "rouge_l": {"precision": 0.70, "recall": 0.63, "f1": 0.66},
                "rouge_su4": {"precision": ..., "recall": ..., "f1": ...},
                "rouge_content": {"precision": ..., "recall": ..., "f1": ...},
                "rouge_weighted": {"precision": ..., "recall": ..., "f1": ...},
                "interpretation": {
                    "rouge_1_level": "Baik",
                    "rouge_2_level": "Cukup",
                    "rouge_l_level": "Baik",
                    "rouge_su4_level": "...",
                    "rouge_content_level": "...",
                    "rouge_weighted_level": "...",
                    "overall": "Ringkasan sistem memiliki kualitas..."
                },
                "source_type": "Manual (Referensi vs Sistem)"
            }
        }
    """
    try:
        # Parse request
        data = request.get_json()
        
        if not data:
            return jsonify({
                'error': True,
                'message': 'Data request tidak valid'
            }), 400
        
        reference = data.get('reference_summary', '').strip()
        hypothesis = data.get('system_summary', '').strip()
        
        # Validasi input
        if not reference:
            return jsonify({
                'error': True,
                'message': 'Ringkasan referensi tidak boleh kosong'
            }), 400
        
        if not hypothesis:
            return jsonify({
                'error': True,
                'message': 'Ringkasan sistem tidak boleh kosong'
            }), 400
        
        # Evaluasi menggunakan RougeEvaluator (mode manual)
        results = rouge_evaluator.evaluate_all(reference, hypothesis, source_type='manual')
        
        return jsonify({
            'error': False,
            'data': {
                **results,
                'source_type': 'Manual (Referensi vs Sistem)'
            }
        })
        
    except ValueError as e:
        return jsonify({
            'error': True,
            'message': str(e)
        }), 400
        
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            'error': True,
            'message': f'Terjadi kesalahan internal: {str(e)}'
        }), 500


# ============================================================
# ROUTE API - EVALUASI ROUGE (OTOMATIS)
# ============================================================

@app.route('/auto-evaluate', methods=['POST'])
def auto_evaluate():
    """
    API endpoint untuk evaluasi ROUGE score (OTOMATIS)
    Membandingkan teks asli (dari session) dengan ringkasan sistem
    
    Tidak memerlukan input JSON - menggunakan data dari session
    yang disimpan saat peringkasan terakhir
    
    Response JSON:
        {
            "error": false,
            "data": {
                "rouge_1": {...},
                "rouge_2": {...},
                "rouge_l": {...},
                "rouge_su4": {...},
                "rouge_content": {...},
                "rouge_weighted": {...},
                "interpretation": {...},
                "source_type": "Otomatis (Teks Asli vs Ringkasan Sistem)",
                "original_word_count": 350,
                "summary_word_count": 105
            }
        }
    """
    try:
        # Ambil data dari session
        original_text = session.get('last_original_text', '')
        summary_text = session.get('last_summary_text', '')
        
        # Validasi ketersediaan data
        if not original_text:
            return jsonify({
                'error': True,
                'message': 'Tidak ada teks asli. Silakan lakukan peringkasan terlebih dahulu di halaman Beranda.'
            }), 400
        
        if not summary_text:
            return jsonify({
                'error': True,
                'message': 'Tidak ada ringkasan sistem. Silakan lakukan peringkasan terlebih dahulu di halaman Beranda.'
            }), 400
        
        # Gunakan teks asli sebagai "referensi" untuk evaluasi
        # source_type='auto' untuk interpretasi dan threshold yang disesuaikan
        results = rouge_evaluator.evaluate_all(original_text, summary_text, source_type='auto')
        
        return jsonify({
            'error': False,
            'data': {
                **results,
                'source_type': 'Otomatis (Teks Asli vs Ringkasan Sistem)',
                'original_word_count': len(original_text.split()),
                'summary_word_count': len(summary_text.split())
            }
        })
        
    except ValueError as e:
        return jsonify({
            'error': True,
            'message': str(e)
        }), 400
        
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            'error': True,
            'message': f'Terjadi kesalahan: {str(e)}'
        }), 500


# ============================================================
# ROUTE API - CEK DATA AUTO-EVALUASI
# ============================================================

@app.route('/check-auto-data', methods=['GET'])
def check_auto_data():
    """
    API endpoint untuk mengecek ketersediaan data auto-evaluasi
    Dipanggil saat user membuka tab "Otomatis" di halaman evaluasi
    
    Response JSON:
        {
            "error": false,
            "has_data": true,
            "data": {
                "original_word_count": 350,
                "summary_word_count": 105,
                "original_preview": "...",
                "summary_preview": "..."
            }
        }
    """
    original_text = session.get('last_original_text', '')
    summary_text = session.get('last_summary_text', '')
    
    has_data = bool(original_text and summary_text)
    
    if has_data:
        return jsonify({
            'error': False,
            'has_data': True,
            'data': {
                'original_word_count': len(original_text.split()),
                'summary_word_count': len(summary_text.split()),
                'original_preview': original_text[:100] + '...' if len(original_text) > 100 else original_text,
                'summary_preview': summary_text[:100] + '...' if len(summary_text) > 100 else summary_text
            }
        })
    else:
        return jsonify({
            'error': False,
            'has_data': False,
            'data': None
        })


# ============================================================
# ROUTE - RIWAYAT
# ============================================================

@app.route('/history/delete/<string:item_id>', methods=['POST'])
def delete_history_item(item_id):
    """
    Menghapus satu item dari riwayat berdasarkan ID
    
    Args:
        item_id (str): UUID dari item yang akan dihapus
    """
    if 'history' in session:
        session['history'] = [
            item for item in session['history'] 
            if item.get('id') != item_id
        ]
        session.modified = True
    return redirect(url_for('history'))


@app.route('/history/clear', methods=['POST'])
def clear_history():
    """Menghapus semua riwayat ringkasan dari session"""
    session.pop('history', None)
    session.modified = True
    return redirect(url_for('history'))


# ============================================================
# ERROR HANDLER
# ============================================================

@app.errorhandler(413)
def request_entity_too_large(error):
    """
    Handle error file terlalu besar (melebihi MAX_CONTENT_LENGTH)
    """
    return jsonify({
        'error': True,
        'message': 'Ukuran file terlalu besar. Maksimal 10 MB.'
    }), 413


@app.errorhandler(404)
def page_not_found(error):
    """Handle error halaman tidak ditemukan"""
    return jsonify({
        'error': True,
        'message': 'Halaman tidak ditemukan.'
    }), 404


@app.errorhandler(500)
def internal_server_error(error):
    """Handle error server internal"""
    return jsonify({
        'error': True,
        'message': 'Terjadi kesalahan internal server. Silakan coba lagi.'
    }), 500


# ============================================================
# MAIN
# ============================================================

if __name__ == '__main__':
    print("=" * 60)
    print("  SumariKu - Sistem Peringkasan Teks Otomatis")
    print("  Bahasa Indonesia | Metode TextRank")
    print("=" * 60)
    print()
    print("  🌐 Akses aplikasi di: http://localhost:5000")
    print()
    print("  📄 Halaman:")
    print("     /              - Beranda (Peringkasan Teks)")
    print("     /history       - Riwayat Ringkasan")
    print("     /guide         - Panduan Penggunaan")
    print("     /evaluation    - Evaluasi ROUGE Score")
    print()
    print("  🔧 API Endpoints:")
    print("     POST /summarize       - Ringkas teks")
    print("     POST /upload          - Upload & ekstrak file")
    print("     POST /evaluate        - Evaluasi ROUGE (Manual)")
    print("     POST /auto-evaluate   - Evaluasi ROUGE (Otomatis)")
    print("     GET  /check-auto-data - Cek data auto-evaluasi")
    print()
    print("  📊 Metrik ROUGE:")
    print("     - ROUGE-1, ROUGE-2, ROUGE-L")
    print("     - ROUGE-SU4 (Skip-bigram)")
    print("     - ROUGE-Content (Kata Kunci)")
    print("     - ROUGE-Weighted (Terbobot)")
    print()
    print("  Tekan CTRL+C untuk berhenti")
    print("=" * 60)
    print()
    
    # Jalankan aplikasi
    app.run(
        debug=True,       # Mode debug (auto-reload saat ada perubahan)
        host='0.0.0.0',   # Bisa diakses dari jaringan lokal
        port=5000         # Port default
    )