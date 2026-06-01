"""
Modul TextRank untuk Peringkasan Teks Bahasa Indonesia
Mengimplementasikan algoritma graph-based extractive summarization
"""

import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from Sastrawi.Stemmer.StemmerFactory import StemmerFactory
from Sastrawi.StopWordRemover.StopWordRemoverFactory import StopWordRemoverFactory

class TextRankSummarizer:
    """
    Kelas utama untuk peringkasan teks menggunakan algoritma TextRank
    """
    
    def __init__(self):
        """Inisialisasi stemmer dan stopword remover bahasa Indonesia"""
        # Inisialisasi stemmer Sastrawi
        factory = StemmerFactory()
        self.stemmer = factory.create_stemmer()
        
        # Inisialisasi stopword remover
        stopword_factory = StopWordRemoverFactory()
        self.stopwords = stopword_factory.get_stop_words()
        
        # Tambahan stopwords khusus
        additional_stopwords = [
            'yg', 'dg', 'rt', 'dgn', 'ny', 'd', 'k', 'nya', 'utk', 'pd',
            'u', 'tp', 'gk', 'ga', 'krn', 'tsb', 'jd', 'jgn', 'sdh', 'aja',
            'n', 't', 's', 'si', 'lah', 'pun', 'kah', 'tah', 'deh', 'dong',
            'sih', 'nih', 'tuh', 'ya', 'wah', 'nah', 'hai', 'halo'
        ]
        self.stopwords.extend(additional_stopwords)
        
        self.original_sentences = []
    
    def _safe_int(self, value):
        """Konversi numpy integer ke Python int secara aman"""
        try:
            return int(value)
        except:
            return 0
    
    def _safe_float(self, value):
        """Konversi numpy float ke Python float secara aman"""
        try:
            return float(value)
        except:
            return 0.0
    
    def _safe_list(self, arr):
        """Konversi numpy array ke Python list secara aman"""
        if arr is None:
            return []
        try:
            return [self._safe_float(x) for x in arr]
        except:
            return list(arr)
    
    def split_sentences(self, text):
        """
        Memisah teks menjadi kalimat-kalimat
        
        Args:
            text (str): Teks input
            
        Returns:
            list: Daftar kalimat
        """
        # Bersihkan teks dari newline berlebih dan spasi ganda
        text = re.sub(r'\n+', '. ', text)
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()
        
        # Pattern untuk memisah kalimat berdasarkan tanda baca akhir
        pattern = r'(?<=[.!?])\s+(?=[A-Z])'
        
        try:
            sentences = re.split(pattern, text)
        except Exception:
            sentences = re.split(r'[.!?]+', text)
        
        # Jika hanya dapat 1 kalimat, coba pisah dengan cara lain
        if len(sentences) <= 1:
            parts = re.split(r'(?<=[.!?])\s+', text)
            sentences = []
            for part in parts:
                part = part.strip()
                if part:
                    sentences.append(part)
        
        # Filter kalimat kosong dan bersihkan
        cleaned_sentences = []
        for s in sentences:
            s = s.strip()
            s = re.sub(r'^[.!?\s]+', '', s)
            if len(s) > 0:
                cleaned_sentences.append(s)
        
        # Jika masih terlalu sedikit, coba pisahkan manual
        if len(cleaned_sentences) < 1:
            cleaned_sentences = self._manual_split_sentences(text)
        
        return cleaned_sentences
    
    def _manual_split_sentences(self, text):
        """
        Metode alternatif untuk memisah kalimat secara manual
        
        Args:
            text (str): Teks input
            
        Returns:
            list: Daftar kalimat
        """
        sentences = []
        current = ""
        
        abbreviations = [
            'dr.', 'prof.', 'mr.', 'mrs.', 'ms.', 'sr.', 'jr.', 'st.',
            'a.m.', 'p.m.', 'etc.', 'dll.', 'dsb.', 'tsb.', 'yg.', 'no.',
            'vol.', 'hlm.', 'hal.', 'bab.', 'pas.', 'ayat.'
        ]
        
        text_lower = text.lower()
        i = 0
        text_length = len(text)
        
        while i < text_length:
            char = text[i]
            current += char
            
            if char in '.!?':
                is_end = True
                
                for abbr in abbreviations:
                    start_check = max(0, i - len(abbr) + 1)
                    if start_check <= i:
                        check_text = text_lower[start_check:i+1]
                        if check_text.startswith(abbr.lower()):
                            is_end = False
                            break
                
                if is_end and i + 1 < text_length:
                    next_char = text[i + 1]
                    if next_char == ' ' and i + 2 < text_length:
                        next_next_char = text[i + 2]
                        if not (next_next_char.isupper() or next_next_char.isdigit()):
                            is_end = False
                    elif next_char != '\n':
                        is_end = False
                
                if is_end:
                    sentences.append(current.strip())
                    current = ""
                    i += 1
                    while i < text_length and text[i] == ' ':
                        i += 1
                    continue
            
            i += 1
        
        if current.strip():
            sentences.append(current.strip())
        
        sentences = [s for s in sentences if len(s.split()) >= 2]
        
        if not sentences:
            fallback = re.split(r'[.!?]+', text)
            sentences = [s.strip() for s in fallback if len(s.strip()) > 0]
        
        if not sentences:
            sentences = [text.strip()]
        
        return sentences
    
    def preprocess_text(self, text):
        """
        Melakukan preprocessing pada teks: case folding, hapus stopwords, stemming
        
        Args:
            text (str): Kalimat input
            
        Returns:
            str: Kalimat yang sudah dipreprocessing
        """
        # Case folding: ubah ke huruf kecil
        text = text.lower()
        
        # Hapus karakter spesial (tapi pertahankan spasi)
        text = re.sub(r'[^\w\s]', ' ', text)
        
        # Hapus angka
        text = re.sub(r'\d+', '', text)
        
        # Hapus spasi berlebih
        text = re.sub(r'\s+', ' ', text).strip()
        
        # Hapus stopwords
        words = text.split()
        words = [w for w in words if w not in self.stopwords and len(w) > 2]
        
        # Gabung kembali menjadi string
        text = ' '.join(words)
        
        # Stemming menggunakan Sastrawi
        try:
            if text.strip():
                text = self.stemmer.stem(text)
        except Exception as e:
            print(f"Peringatan: Stemming gagal - {str(e)}")
            pass
        
        return text
    
    def build_similarity_matrix(self, sentences):
        """
        Membangun similarity matrix menggunakan TF-IDF dan cosine similarity
        
        Args:
            sentences (list): Daftar kalimat yang sudah dipreprocessing
            
        Returns:
            numpy.ndarray: Similarity matrix
        """
        n_sentences = len(sentences)
        
        if n_sentences < 2:
            return np.array([[1.0]])
        
        # Filter kalimat kosong
        valid_sentences = []
        valid_indices = []
        for i, sent in enumerate(sentences):
            if sent and sent.strip():
                valid_sentences.append(sent)
                valid_indices.append(i)
        
        if not valid_sentences:
            return np.eye(n_sentences)
        
        if len(valid_sentences) < 2:
            return np.eye(n_sentences)
        
        # TF-IDF Vectorization
        try:
            vectorizer = TfidfVectorizer(
                max_features=1000,
                sublinear_tf=True,
                norm='l2',
                min_df=1,
                max_df=0.95
            )
            
            tfidf_matrix = vectorizer.fit_transform(valid_sentences)
            
            # Hitung cosine similarity
            similarity_matrix = cosine_similarity(tfidf_matrix)
            
            # === PENINGKATAN: Perkuat similarity yang tinggi, lemahkan yang rendah ===
            # Gunakan power untuk mempertegas perbedaan
            similarity_matrix = np.power(similarity_matrix, 2)
            
            # Normalisasi ke range [0, 1]
            similarity_matrix = (similarity_matrix + 1) / 2
            
            # Buat matrix penuh dengan ukuran sesuai jumlah kalimat asli
            full_matrix = np.eye(n_sentences)
            for i, idx_i in enumerate(valid_indices):
                for j, idx_j in enumerate(valid_indices):
                    full_matrix[idx_i, idx_j] = similarity_matrix[i, j]
            
            return full_matrix
            
        except Exception as e:
            print(f"Peringatan: TF-IDF gagal - {str(e)}")
            return np.eye(n_sentences)
    
    def textrank(self, similarity_matrix, damping=0.85, max_iter=100, tol=1e-6):
        """
        Implementasi algoritma PageRank/TextRank
        
        Args:
            similarity_matrix (numpy.ndarray): Matriks similarity
            damping (float): Damping factor untuk PageRank (default 0.85)
            max_iter (int): Maksimum iterasi
            tol (float): Toleransi konvergensi
            
        Returns:
            numpy.ndarray: Skor untuk setiap node (ternormalisasi 0-1)
        """
        n = similarity_matrix.shape[0]
        
        if n == 0:
            return np.array([])
        
        if n == 1:
            return np.array([1.0])
        
        # Set diagonal ke 0 (kalimat tidak similar dengan dirinya sendiri)
        np.fill_diagonal(similarity_matrix, 0)
        
        # Normalisasi similarity matrix (ubah ke transition matrix)
        row_sums = similarity_matrix.sum(axis=1, keepdims=True)
        # Jika row_sum = 0, beri nilai seragam
        row_sums = np.where(row_sums == 0, 1, row_sums)
        transition_matrix = similarity_matrix / row_sums
        
        # Inisialisasi skor (uniform distribution)
        scores = np.ones(n) / n
        
        # Konstanta teleportation
        teleport = np.ones(n) / n
        
        # Iterasi PageRank
        for iteration in range(max_iter):
            prev_scores = scores.copy()
            
            # Update skor: scores = (1-d)/n + d * M^T * scores
            scores = (1 - damping) * teleport + damping * transition_matrix.T.dot(scores)
            
            # Normalisasi agar jumlah = 1
            score_sum = scores.sum()
            if score_sum > 0:
                scores = scores / score_sum
            
            # Cek konvergensi
            diff = np.abs(scores - prev_scores).sum()
            if diff < tol:
                break
        
        # === NORMALISASI KE RANGE 0-1 ===
        # Skor tertinggi = 1.0, skor terendah = 0.0
        min_score = scores.min()
        max_score = scores.max()
        
        if max_score - min_score > 1e-10:
            # Normalisasi min-max ke range [0, 1]
            normalized_scores = (scores - min_score) / (max_score - min_score)
        else:
            # Jika semua skor sama, beri nilai 1.0 untuk semua
            normalized_scores = np.ones(n)
        
        return normalized_scores
    
    def summarize(self, text, ratio=0.3, num_sentences=None):
        """
        Fungsi utama untuk meringkas teks
        
        Args:
            text (str): Teks input
            ratio (float): Rasio ringkasan (0.1 - 0.5)
            num_sentences (int): Jumlah kalimat output (opsional)
            
        Returns:
            dict: Hasil ringkasan dengan metadata (semua nilai Python native)
        """
        # Validasi input
        if not text or len(text.strip()) == 0:
            raise ValueError("Teks tidak boleh kosong")
        
        # Bersihkan teks
        text = text.strip()
        text = re.sub(r'\s+', ' ', text)
        
        # Split menjadi kalimat
        self.original_sentences = self.split_sentences(text)
        
        print(f"Jumlah kalimat terdeteksi: {len(self.original_sentences)}")
        
        # === VALIDASI MINIMAL 1 KALIMAT ===
        if len(self.original_sentences) < 1:
            raise ValueError(
                f"Teks harus memiliki minimal 1 kalimat untuk diringkas. "
                f"Tidak ada kalimat yang terdeteksi. "
                f"Pastikan teks memiliki tanda baca (titik, tanda seru, tanda tanya) yang jelas."
            )
        
        # Preprocessing setiap kalimat
        processed_sentences = []
        for i, sentence in enumerate(self.original_sentences):
            processed = self.preprocess_text(sentence)
            if processed.strip():
                processed_sentences.append(processed)
            else:
                processed_sentences.append(f"sentence_{i}")
        
        # Build similarity matrix
        similarity_matrix = self.build_similarity_matrix(processed_sentences)
        
        # Jalankan TextRank dengan damping factor lebih tinggi
        scores = self.textrank(similarity_matrix, damping=0.85)
        
        # Debug: print skor
        print(f"Skor PageRank (min={scores.min():.4f}, max={scores.max():.4f})")
        for i, score in enumerate(scores):
            print(f"  Kalimat {i+1}: {score:.4f}")
        
        # Urutkan kalimat berdasarkan skor (descending)
        ranked_indices = np.argsort(scores)[::-1]
        
        # Tentukan jumlah kalimat untuk ringkasan
        total_sentences = len(self.original_sentences)
        
        if num_sentences is not None:
            num_selected = min(num_sentences, total_sentences)
            num_selected = max(1, num_selected)
        else:
            num_selected = max(1, int(total_sentences * ratio))
            num_selected = min(num_selected, total_sentences)
        
        # Pilih kalimat teratas dan urutkan berdasarkan urutan asli
        selected_indices = [self._safe_int(i) for i in sorted(ranked_indices[:num_selected])]
        
        # Buat ringkasan
        summary_sentences = []
        for i in selected_indices:
            if i < len(self.original_sentences):
                summary_sentences.append(self.original_sentences[i])
        
        summary = ' '.join(summary_sentences)
        
        # Hitung statistik
        original_words = text.split()
        summary_words = summary.split()
        original_word_count = len(original_words)
        summary_word_count = len(summary_words)
        
        if original_word_count > 0:
            compression_ratio = (1 - summary_word_count / original_word_count) * 100
        else:
            compression_ratio = 0
        
        # Konversi semua nilai ke Python native types
        result = {
            'summary': str(summary),
            'selected_sentences': selected_indices,
            'original_word_count': self._safe_int(original_word_count),
            'summary_word_count': self._safe_int(summary_word_count),
            'compression_ratio': round(self._safe_float(compression_ratio), 1),
            'sentence_scores': self._safe_list(scores)  # Skor sudah ternormalisasi 0-1
        }
        
        return result


# Fungsi helper untuk evaluasi ROUGE (disimpan untuk kompatibilitas)
def calculate_rouge(reference, candidate):
    """
    Menghitung skor ROUGE secara sederhana
    
    Args:
        reference (str): Ringkasan referensi
        candidate (str): Ringkasan hasil sistem
        
    Returns:
        dict: Skor ROUGE-1, ROUGE-2, ROUGE-L
    """
    def get_ngrams(text, n):
        words = text.lower().split()
        if len(words) < n:
            return []
        return [' '.join(words[i:i+n]) for i in range(len(words)-n+1)]
    
    def rouge_n(ref, cand, n):
        ref_ngrams = get_ngrams(ref, n)
        cand_ngrams = get_ngrams(cand, n)
        
        if not ref_ngrams or not cand_ngrams:
            return {'recall': 0.0, 'precision': 0.0, 'f1': 0.0}
        
        ref_counts = {}
        for ng in ref_ngrams:
            ref_counts[ng] = ref_counts.get(ng, 0) + 1
        
        overlap = 0
        for ng in cand_ngrams:
            if ng in ref_counts and ref_counts[ng] > 0:
                overlap += 1
                ref_counts[ng] -= 1
        
        recall = overlap / len(ref_ngrams) if len(ref_ngrams) > 0 else 0
        precision = overlap / len(cand_ngrams) if len(cand_ngrams) > 0 else 0
        
        if recall + precision > 0:
            f1 = 2 * recall * precision / (recall + precision)
        else:
            f1 = 0
        
        return {
            'recall': round(float(recall), 4),
            'precision': round(float(precision), 4),
            'f1': round(float(f1), 4)
        }
    
    def lcs_length(x, y):
        m, n = len(x), len(y)
        prev = [0] * (n + 1)
        curr = [0] * (n + 1)
        
        for i in range(m):
            for j in range(n):
                if x[i] == y[j]:
                    curr[j+1] = prev[j] + 1
                else:
                    curr[j+1] = max(curr[j], prev[j+1])
            prev, curr = curr, prev
        
        return prev[n]
    
    def rouge_l(ref, cand):
        ref_words = ref.lower().split()
        cand_words = cand.lower().split()
        
        if not ref_words or not cand_words:
            return {'recall': 0.0, 'precision': 0.0, 'f1': 0.0}
        
        lcs = lcs_length(ref_words, cand_words)
        
        recall = lcs / len(ref_words) if len(ref_words) > 0 else 0
        precision = lcs / len(cand_words) if len(cand_words) > 0 else 0
        
        if recall + precision > 0:
            f1 = 2 * recall * precision / (recall + precision)
        else:
            f1 = 0
        
        return {
            'recall': round(float(recall), 4),
            'precision': round(float(precision), 4),
            'f1': round(float(f1), 4)
        }
    
    return {
        'rouge_1': rouge_n(reference, candidate, 1),
        'rouge_2': rouge_n(reference, candidate, 2),
        'rouge_l': rouge_l(reference, candidate)
    }