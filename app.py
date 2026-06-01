"""
Aplikasi Web Sistem Peringkasan Teks Otomatis
Menggunakan Metode TextRank untuk Teks Bahasa Indonesia
"""

import os
import uuid
import traceback
from datetime import datetime
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from werkzeug.utils import secure_filename
from textrank import TextRankSummarizer, calculate_rouge
from file_extractor import extract_text_from_file

# Inisialisasi Flask
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024  # Maks 10 MB
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['SECRET_KEY'] = 'textrank-summarizer-2024-secret-key-ubah-ini'

# Buat folder upload jika belum ada
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Inisialisasi TextRank Summarizer (global)
summarizer = TextRankSummarizer()

@app.route('/')
def index():
    """Halaman utama aplikasi"""
    return render_template('index.html')

@app.route('/history')
def history():
    """Halaman riwayat ringkasan"""
    history_data = session.get('history', [])
    return render_template('history.html', history=history_data)

@app.route('/history/delete/<string:item_id>', methods=['POST'])
def delete_history_item(item_id):
    """Menghapus satu item dari riwayat"""
    if 'history' in session:
        session['history'] = [item for item in session['history'] if item.get('id') != item_id]
        session.modified = True
    return redirect(url_for('history'))

@app.route('/history/clear', methods=['POST'])
def clear_history():
    """Menghapus semua riwayat"""
    session.pop('history', None)
    session.modified = True
    return redirect(url_for('history'))

@app.route('/guide')
def guide():
    """Halaman panduan penggunaan"""
    return render_template('guide.html')

@app.route('/summarize', methods=['POST'])
def summarize():
    """
    API endpoint untuk meringkas teks
    
    Request JSON:
        - text: string (teks yang akan diringkas)
        - mode: string ("ratio" atau "sentences")
        - ratio: float (rasio ringkasan, untuk mode "ratio")
        - num_sentences: int (jumlah kalimat, untuk mode "sentences")
        - sumber: string (opsional, "Teks Manual", "PDF: nama.pdf", "DOCX: nama.docx")
    
    Response JSON:
        - summary: string (ringkasan)
        - selected_sentences: list (indeks kalimat terpilih)
        - original_word_count: int
        - summary_word_count: int
        - compression_ratio: float
        - sentence_scores: list (skor setiap kalimat)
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
        
        # === SIMPAN KE SESSION HISTORY ===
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

@app.route('/upload', methods=['POST'])
def upload():
    """
    API endpoint untuk upload dan ekstrak teks dari file
    
    Request: multipart/form-data dengan field "file"
    
    Response JSON:
        - extracted_text: string
        - page_count: int (untuk PDF)
        - filename: string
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

@app.errorhandler(413)
def request_entity_too_large(error):
    """Handle error file terlalu besar"""
    return jsonify({
        'error': True,
        'message': 'Ukuran file terlalu besar. Maksimal 10 MB'
    }), 413

if __name__ == '__main__':
    print("=" * 60)
    print("SumariKu - Sistem Peringkasan Teks Otomatis Bahasa Indonesia")
    print("Metode TextRank Berbasis Website")
    print("=" * 60)
    print("\nAkses aplikasi di: http://localhost:5000")
    print("Halaman:")
    print("  /          - Beranda (Peringkasan)")
    print("  /history   - Riwayat Ringkasan")
    print("  /guide     - Panduan Penggunaan")
    print("\nUntuk berhenti, tekan CTRL+C\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)