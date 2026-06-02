"""
Aplikasi Web Sistem Peringkasan Teks Otomatis
Menggunakan Metode TextRank untuk Teks Bahasa Indonesia

Fitur:
- Peringkasan teks otomatis (TextRank)
- Upload file PDF & DOCX
- Riwayat ringkasan (server-side session, filesystem)
- Evaluasi ROUGE Score (Manual & Otomatis)
- 8 Metrik ROUGE dengan stemming dan relevant sentences
- Halaman panduan lengkap

Session: Menggunakan flask-session dengan penyimpanan filesystem
         (tidak terbatas cookie 4KB seperti default Flask)

@author: SumariKu
@version: 2.0.0
"""

import os
import uuid
import traceback
from datetime import datetime
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from werkzeug.utils import secure_filename

# ============================================================
# BARU: Import flask-session untuk server-side session
# ============================================================
from flask_session import Session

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

# ============================================================
# KONFIGURASI SERVER-SIDE SESSION (FILESYSTEM)
# Mengganti cookie-based session default Flask
# ============================================================
app.config['SESSION_TYPE'] = 'filesystem'
app.config['SESSION_FILE_DIR'] = os.path.join(os.path.dirname(__file__), 'flask_sessions')
app.config['SESSION_PERMANENT'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = 7 * 24 * 60 * 60  # 7 hari
app.config['SESSION_USE_SIGNER'] = True
app.config['SESSION_FILE_THRESHOLD'] = 100

# Inisialisasi server-side session
Session(app)

# ============================================================
# BUAT FOLDER YANG DIPERLUKAN
# ============================================================
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['SESSION_FILE_DIR'], exist_ok=True)

# ============================================================
# INISIALISASI MODUL
# ============================================================
summarizer = TextRankSummarizer()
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
    """
    Halaman riwayat ringkasan
    
    Data history disimpan di server-side session (filesystem),
    tidak terbatas cookie 4KB. Field dalam format lengkap.
    """
    history_data = session.get('history', [])
    
    print(f"📋 History: {len(history_data)} item dalam session")
    for i, item in enumerate(history_data):
        sumber = item.get('sumber', 'Teks Manual')
        ts = item.get('timestamp', '')
        print(f"   {i+1}. [{item.get('source_label', '')}] {sumber[:30]}... | {ts}")
    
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
    """
    try:
        data = request.get_json()
        
        if not data or 'text' not in data:
            return jsonify({'error': True, 'message': 'Teks tidak boleh kosong'}), 400
        
        text = data['text'].strip()
        mode = data.get('mode', 'ratio')
        sumber = data.get('sumber', 'Teks Manual')
        
        if not text:
            return jsonify({'error': True, 'message': 'Teks tidak boleh kosong'}), 400
        
        print(f"📥 Summarize request: mode={mode}, sumber='{sumber}', panjang_teks={len(text)}")
        
        # Proses peringkasan
        if mode == 'sentences':
            num_sentences = data.get('num_sentences', 5)
            result = summarizer.summarize(text, num_sentences=num_sentences)
            mode_string = f"{num_sentences} Kalimat"
        else:
            ratio = data.get('ratio', 0.3)
            result = summarizer.summarize(text, ratio=ratio)
            mode_string = f"Persentase {int(ratio * 100)}%"
        
        # ============================================
        # SIMPAN KE SESSION HISTORY (SERVER-SIDE, TIDAK TERBATAS)
        # ============================================
        if 'history' not in session:
            session['history'] = []
        
        # Tentukan tipe sumber
        if sumber.startswith('PDF:'):
            source_type = 'pdf'
            source_icon = 'fa-file-pdf'
            source_color = 'teal'
            source_label = 'Upload PDF'
            file_name = sumber.replace('PDF: ', '')
        elif sumber.startswith('DOCX:'):
            source_type = 'docx'
            source_icon = 'fa-file-word'
            source_color = 'orange'
            source_label = 'Upload DOCX'
            file_name = sumber.replace('DOCX: ', '')
        else:
            source_type = 'manual'
            source_icon = 'fa-keyboard'
            source_color = 'indigo'
            source_label = 'Teks Manual'
            file_name = None
        
        # Preview teks (120 karakter - tidak perlu dibatasi karena server-side)
        original_preview = text[:120].replace('\n', ' ').strip()
        if len(text) > 120:
            original_preview += "..."
        
        summary_preview = result['summary'][:120].replace('\n', ' ').strip()
        if len(result['summary']) > 120:
            summary_preview += "..."
        
        # History item dengan field lengkap
        history_item = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now().strftime("%d %b %Y, %H:%M"),
            "sumber": sumber,
            "source_type": source_type,
            "source_icon": source_icon,
            "source_color": source_color,
            "source_label": source_label,
            "file_name": file_name,
            "original_preview": original_preview,
            "summary_preview": summary_preview,
            "original_wc": result['original_word_count'],
            "summary_wc": result['summary_word_count'],
            "compression": result['compression_ratio'],
            "mode": mode_string,
            "selected_count": len(result['selected_sentences'])
        }
        
        session['history'].insert(0, history_item)
        session['history'] = session['history'][:20]
        
        print(f"💾 History item dibuat: id={history_item['id'][:8]}..., "
              f"st={source_type}, src={sumber[:30]}...")
        print(f"📊 Total history: {len(session['history'])} item")
        
        # ============================================
        # SIMPAN UNTUK AUTO-EVALUASI ROUGE (TEKS LENGKAP)
        # ============================================
        session['last_original_text'] = text  # Teks LENGKAP (tidak dibatasi)
        session['last_summary_text'] = result['summary']  # Ringkasan LENGKAP
        
        session.modified = True
        
        return jsonify({'error': False, 'data': result})
        
    except ValueError as e:
        return jsonify({'error': True, 'message': str(e)}), 400
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': True, 'message': f'Terjadi kesalahan internal: {str(e)}'}), 500


# ============================================================
# ROUTE API - UPLOAD FILE
# ============================================================

@app.route('/upload', methods=['POST'])
def upload():
    """API endpoint untuk upload dan ekstrak teks dari file"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': True, 'message': 'Tidak ada file yang diunggah'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'error': True, 'message': 'Tidak ada file yang dipilih'}), 400
        
        allowed_extensions = {'pdf', 'docx'}
        file_ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
        
        if file_ext not in allowed_extensions:
            return jsonify({'error': True, 'message': f'Format file tidak didukung. Gunakan PDF atau DOCX.'}), 400
        
        file_bytes = file.read()
        result = extract_text_from_file(file_bytes, file.filename)
        
        print(f"📄 File diupload: {file.filename}, "
              f"halaman={result.get('page_count', 0)}, "
              f"karakter={len(result['extracted_text'])}")
        
        return jsonify({
            'error': False,
            'data': {
                'extracted_text': result['extracted_text'],
                'page_count': result.get('page_count', 0),
                'filename': file.filename
            }
        })
        
    except ValueError as e:
        return jsonify({'error': True, 'message': str(e)}), 400
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': True, 'message': f'Gagal memproses file: {str(e)}'}), 500


# ============================================================
# ROUTE API - EVALUASI ROUGE
# ============================================================

@app.route('/evaluate', methods=['POST'])
def evaluate_rouge():
    """API endpoint untuk evaluasi ROUGE score (MANUAL)"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': True, 'message': 'Data request tidak valid'}), 400
        
        reference = data.get('reference_summary', '').strip()
        hypothesis = data.get('system_summary', '').strip()
        
        if not reference:
            return jsonify({'error': True, 'message': 'Ringkasan referensi tidak boleh kosong'}), 400
        if not hypothesis:
            return jsonify({'error': True, 'message': 'Ringkasan sistem tidak boleh kosong'}), 400
        
        results = rouge_evaluator.evaluate_all(reference, hypothesis, source_type='manual')
        
        return jsonify({'error': False, 'data': {**results, 'source_type': 'Manual (Referensi vs Sistem)'}})
        
    except ValueError as e:
        return jsonify({'error': True, 'message': str(e)}), 400
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': True, 'message': f'Terjadi kesalahan internal: {str(e)}'}), 500


@app.route('/auto-evaluate', methods=['POST'])
def auto_evaluate():
    """
    API endpoint untuk evaluasi ROUGE score (OTOMATIS)
    Membandingkan teks asli LENGKAP dengan ringkasan sistem
    """
    try:
        original_text = session.get('last_original_text', '')
        summary_text = session.get('last_summary_text', '')
        
        if not original_text:
            return jsonify({'error': True, 'message': 'Tidak ada teks asli. Lakukan peringkasan terlebih dahulu.'}), 400
        if not summary_text:
            return jsonify({'error': True, 'message': 'Tidak ada ringkasan. Lakukan peringkasan terlebih dahulu.'}), 400
        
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
        return jsonify({'error': True, 'message': str(e)}), 400
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': True, 'message': f'Terjadi kesalahan: {str(e)}'}), 500


@app.route('/check-auto-data', methods=['GET'])
def check_auto_data():
    """API endpoint untuk mengecek ketersediaan data auto-evaluasi"""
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
            }
        })
    else:
        return jsonify({'error': False, 'has_data': False, 'data': None})


# ============================================================
# ROUTE - RIWAYAT
# ============================================================

@app.route('/history/delete/<string:item_id>', methods=['POST'])
def delete_history_item(item_id):
    """Menghapus satu item dari riwayat berdasarkan ID"""
    if 'history' in session:
        sebelum = len(session['history'])
        session['history'] = [item for item in session['history'] if item.get('id') != item_id]
        sesudah = len(session['history'])
        session.modified = True
        print(f"🗑️ History item {item_id[:8]}... dihapus. {sebelum} → {sesudah} item")
    return redirect(url_for('history'))


@app.route('/history/clear', methods=['POST'])
def clear_history():
    """Menghapus semua riwayat ringkasan dari session"""
    if 'history' in session:
        jumlah = len(session['history'])
        session.pop('history', None)
        session.modified = True
        print(f"🗑️ Semua history dihapus ({jumlah} item)")
    return redirect(url_for('history'))


# ============================================================
# ERROR HANDLER
# ============================================================

@app.errorhandler(413)
def request_entity_too_large(error):
    return jsonify({'error': True, 'message': 'Ukuran file terlalu besar. Maksimal 10 MB.'}), 413

@app.errorhandler(404)
def page_not_found(error):
    return jsonify({'error': True, 'message': 'Halaman tidak ditemukan.'}), 404

@app.errorhandler(500)
def internal_server_error(error):
    return jsonify({'error': True, 'message': 'Terjadi kesalahan internal server.'}), 500


# ============================================================
# MAIN
# ============================================================

if __name__ == '__main__':
    print("=" * 60)
    print("  SumariKu v2.0 - Sistem Peringkasan Teks Otomatis")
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
    print("  💾 Session: Server-side (filesystem)")
    print("     - Tidak terbatas cookie 4KB")
    print("     - History 20 item dengan field lengkap")
    print("     - Teks auto-evaluate disimpan LENGKAP")
    print()
    print("  📊 ROUGE: Stemming + Relevant Sentences + Fixed Sentence Recall")
    print()
    print("  Tekan CTRL+C untuk berhenti")
    print("=" * 60)
    print()
    
    app.run(debug=True, host='0.0.0.0', port=5000)