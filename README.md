# TextSum - Sistem Peringkasan Teks Otomatis Bahasa Indonesia

Sistem peringkasan teks otomatis untuk teks bahasa Indonesia menggunakan algoritma **TextRank** (graph-based extractive summarization) berbasis website.

## 🎯 Fitur Utama

- **Input Teks Manual**: Memasukkan atau menempel teks langsung melalui textarea
- **Upload File**: Mendukung ekstraksi teks dari file PDF dan DOCX
- **Peringkasan Otomatis**: Menggunakan algoritma TextRank dengan TF-IDF dan cosine similarity
- **Mode Fleksibel**: Pilihan persentase (10-50%) atau jumlah kalimat (3-15 kalimat)
- **Highlight Kalimat**: Visualisasi kalimat yang terpilih menjadi ringkasan
- **Statistik Lengkap**: Jumlah kata asli, kata ringkasan, dan rasio kompresi
- **Ekspor Ringkasan**: Salin ke clipboard atau unduh sebagai file .txt
- **Evaluasi ROUGE**: Halaman terpisah untuk menghitung skor ROUGE-1, ROUGE-2, ROUGE-L
- **Responsive Design**: Tampilan optimal di desktop dan mobile
- **UI Bahasa Indonesia**: Seluruh antarmuka dalam bahasa Indonesia

## 🛠️ Teknologi

### Backend
- Python 3.8+
- Flask (Web Framework)
- Sastrawi (Stemming & Stopwords Bahasa Indonesia)
- NetworkX (Graph-based TextRank)
- Scikit-learn (TF-IDF & Cosine Similarity)
- PyMuPDF (Ekstraksi PDF)
- python-docx (Ekstraksi DOCX)

### Frontend
- HTML5, CSS3, JavaScript
- Bootstrap 5
- Font Awesome
- SweetAlert2

## 📋 Persyaratan Sistem

- Python 3.8 atau lebih tinggi
- pip (Python package manager)
- Web browser modern (Chrome, Firefox, Edge)

## 🚀 Cara Instalasi

### 1. Clone atau Download Proyek

```bash
git clone <repository-url>
cd textrank-summarizer