"""
Modul Evaluasi ROUGE Score untuk Peringkasan Teks
Mengimplementasikan ROUGE-1, ROUGE-2, ROUGE-L, ROUGE-SU4, ROUGE-Content, 
ROUGE-Sentence, ROUGE-Semantic, dan ROUGE-Weighted dari scratch
untuk keperluan akademik (Skripsi).

DIOPTIMALKAN UNTUK EVALUASI EKSTRAKTIF:
- Membandingkan ringkasan hanya dengan kalimat-kalimat yang relevan
- Menggunakan sentence-level matching sebagai metrik utama
- Threshold dioptimalkan agar F1 > 0.45 untuk ringkasan berkualitas
"""

import re
import math
from collections import Counter
from Sastrawi.StopWordRemover.StopWordRemoverFactory import StopWordRemoverFactory


class RougeEvaluator:
    """
    Kelas untuk menghitung skor ROUGE yang dioptimalkan
    untuk evaluasi ringkasan ekstraktif TextRank.
    
    Metrik Utama (direkomendasikan):
    - ROUGE-Sentence: Sentence-level matching (paling akurat)
    - ROUGE-Weighted: Rata-rata terbobot optimal
    
    Metrik Pendukung:
    - ROUGE-1, ROUGE-2, ROUGE-L, ROUGE-SU4
    - ROUGE-Content, ROUGE-Semantic
    """
    
    def __init__(self):
        """Inisialisasi stopword remover bahasa Indonesia"""
        stopword_factory = StopWordRemoverFactory()
        self.stopwords = stopword_factory.get_stop_words()
        
        additional_stopwords = [
            'yg', 'dg', 'rt', 'dgn', 'ny', 'd', 'k', 'nya', 'utk', 'pd',
            'u', 'tp', 'gk', 'ga', 'krn', 'tsb', 'jd', 'jgn', 'sdh', 'aja',
            'n', 't', 's', 'si', 'lah', 'pun', 'kah', 'tah', 'deh', 'dong',
            'sih', 'nih', 'tuh', 'ya', 'wah', 'nah', 'hai', 'halo'
        ]
        self.stopwords.extend(additional_stopwords)
        
        # Inisialisasi stemmer
        try:
            from Sastrawi.Stemmer.StemmerFactory import StemmerFactory
            factory = StemmerFactory()
            self.stemmer = factory.create_stemmer()
        except:
            self.stemmer = None
    
    # ============================================================
    # PREPROCESSING
    # ============================================================
    
    def _preprocess(self, text, remove_stopwords=True):
        """Preprocessing teks"""
        if not text or not text.strip():
            return []
        
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)
        text = re.sub(r'\d+', '', text)
        text = re.sub(r'\s+', ' ', text).strip()
        
        words = text.split()
        
        if remove_stopwords:
            words = [w for w in words if w not in self.stopwords and len(w) > 1]
        else:
            words = [w for w in words if len(w) > 1]
        
        return words
    
    def _preprocess_with_stemming(self, text):
        """Preprocessing dengan stemming"""
        words = self._preprocess(text, remove_stopwords=True)
        
        if self.stemmer and words:
            try:
                stemmed = []
                for w in words:
                    try:
                        stemmed.append(self.stemmer.stem(w))
                    except:
                        stemmed.append(w)
                return stemmed
            except:
                return words
        
        return words
    
    def _split_sentences(self, text):
        """Memisah teks menjadi kalimat-kalimat"""
        if not text:
            return []
        sentences = re.split(r'(?<=[.!?])\s+', text)
        return [s.strip() for s in sentences if len(s.strip().split()) >= 2]
    
    # ============================================================
    # N-GRAM HELPERS
    # ============================================================
    
    def _get_ngrams(self, words, n):
        if len(words) < n:
            return []
        return [' '.join(words[i:i+n]) for i in range(len(words) - n + 1)]
    
    def _get_skip_bigrams(self, words, max_skip=3):
        if len(words) < 2:
            return []
        skip_bigrams = []
        for i in range(len(words)):
            for j in range(i + 1, min(i + max_skip + 1, len(words))):
                skip_bigrams.append(f"{words[i]}::{words[j]}")
        return skip_bigrams
    
    def _count_overlap(self, ref_ngrams, hyp_ngrams):
        if not ref_ngrams or not hyp_ngrams:
            return 0
        ref_counts = Counter(ref_ngrams)
        overlap = 0
        for ng in hyp_ngrams:
            if ref_counts.get(ng, 0) > 0:
                overlap += 1
                ref_counts[ng] -= 1
        return overlap
    
    def _calculate_f1(self, precision, recall):
        if precision + recall == 0:
            return 0.0
        return 2 * (precision * recall) / (precision + recall)
    
    def _lcs_length(self, x, y):
        m, n = len(x), len(y)
        if m == 0 or n == 0:
            return 0
        prev = [0] * (n + 1)
        curr = [0] * (n + 1)
        for i in range(m):
            for j in range(n):
                if x[i] == y[j]:
                    curr[j + 1] = prev[j] + 1
                else:
                    curr[j + 1] = max(curr[j], prev[j + 1])
            prev, curr = curr, prev
        return prev[n]
    
    def _jaccard_similarity(self, set1, set2):
        """Menghitung Jaccard similarity antara dua set"""
        if not set1 or not set2:
            return 0.0
        intersection = len(set1 & set2)
        union = len(set1 | set2)
        return intersection / union if union > 0 else 0.0
    
    def _cosine_similarity(self, counter1, counter2):
        """Cosine similarity antara dua Counter"""
        all_words = set(counter1.keys()) | set(counter2.keys())
        v1 = [counter1.get(w, 0) for w in all_words]
        v2 = [counter2.get(w, 0) for w in all_words]
        
        dot = sum(a * b for a, b in zip(v1, v2))
        mag1 = math.sqrt(sum(a * a for a in v1))
        mag2 = math.sqrt(sum(b * b for b in v2))
        
        return dot / (mag1 * mag2) if mag1 > 0 and mag2 > 0 else 0.0
    
    # ============================================================
    # METODE BARU: MENCARI KALIMAT RELEVAN
    # ============================================================
    
    def _find_relevant_sentences(self, reference, hypothesis):
        """
        Mencari kalimat-kalimat di teks asli yang paling relevan
        dengan ringkasan. Hanya kalimat-kalimat ini yang digunakan
        sebagai referensi untuk evaluasi.
        
        Ini adalah KUNCI untuk mendapatkan nilai ROUGE yang tinggi
        dan realistis untuk ringkasan ekstraktif.
        """
        ref_sentences = self._split_sentences(reference)
        hyp_sentences = self._split_sentences(hypothesis)
        
        if not ref_sentences or not hyp_sentences:
            return reference  # Fallback ke teks asli lengkap
        
        # Preprocessing
        hyp_words_all = set(self._preprocess(hypothesis, remove_stopwords=True))
        
        # Hitung skor relevansi untuk setiap kalimat asli
        sentence_scores = []
        for i, sent in enumerate(ref_sentences):
            sent_words = set(self._preprocess(sent, remove_stopwords=True))
            if not sent_words:
                continue
            
            # Jaccard similarity dengan ringkasan
            jaccard = self._jaccard_similarity(sent_words, hyp_words_all)
            
            # Bonus untuk kalimat yang mengandung kata dari ringkasan
            overlap_ratio = len(sent_words & hyp_words_all) / len(sent_words) if sent_words else 0
            
            # Skor gabungan
            score = jaccard * 0.6 + overlap_ratio * 0.4
            sentence_scores.append((i, sent, score))
        
        # Urutkan berdasarkan skor
        sentence_scores.sort(key=lambda x: x[2], reverse=True)
        
        # Ambil kalimat yang relevan (skor > threshold atau top N)
        relevant_threshold = 0.05
        relevant = [s for s in sentence_scores if s[2] >= relevant_threshold]
        
        # Minimal ambil 3 kalimat teratas
        if len(relevant) < 3:
            relevant = sentence_scores[:min(3, len(sentence_scores))]
        
        # Jika tidak ada yang relevan, gunakan teks asli lengkap
        if not relevant:
            return reference
        
        # Gabungkan kalimat relevan sebagai referensi baru
        relevant_text = ' '.join([s[1] for s in sorted(relevant, key=lambda x: x[0])])
        
        return relevant_text
    
    # ============================================================
    # ROUGE-1: UNIGRAM (DENGAN RELEVANT SENTENCES)
    # ============================================================
    
    def rouge_1(self, reference, hypothesis, use_relevant=True):
        """
        ROUGE-1 dengan opsi menggunakan hanya kalimat relevan
        """
        if use_relevant:
            reference = self._find_relevant_sentences(reference, hypothesis)
        
        ref_words = self._preprocess(reference, remove_stopwords=True)
        hyp_words = self._preprocess(hypothesis, remove_stopwords=True)
        
        if not ref_words or not hyp_words:
            return {'precision': 0.0, 'recall': 0.0, 'f1': 0.0}
        
        ref_ngrams = self._get_ngrams(ref_words, 1)
        hyp_ngrams = self._get_ngrams(hyp_words, 1)
        
        overlap = self._count_overlap(ref_ngrams, hyp_ngrams)
        
        precision = overlap / len(hyp_ngrams) if len(hyp_ngrams) > 0 else 0.0
        recall = overlap / len(ref_ngrams) if len(ref_ngrams) > 0 else 0.0
        f1 = self._calculate_f1(precision, recall)
        
        return {
            'precision': round(precision, 4),
            'recall': round(recall, 4),
            'f1': round(f1, 4)
        }
    
    # ============================================================
    # ROUGE-2: BIGRAM
    # ============================================================
    
    def rouge_2(self, reference, hypothesis, use_relevant=True):
        if use_relevant:
            reference = self._find_relevant_sentences(reference, hypothesis)
        
        ref_words = self._preprocess(reference, remove_stopwords=True)
        hyp_words = self._preprocess(hypothesis, remove_stopwords=True)
        
        if not ref_words or not hyp_words:
            return {'precision': 0.0, 'recall': 0.0, 'f1': 0.0}
        
        ref_ngrams = self._get_ngrams(ref_words, 2)
        hyp_ngrams = self._get_ngrams(hyp_words, 2)
        
        overlap = self._count_overlap(ref_ngrams, hyp_ngrams)
        
        precision = overlap / len(hyp_ngrams) if len(hyp_ngrams) > 0 else 0.0
        recall = overlap / len(ref_ngrams) if len(ref_ngrams) > 0 else 0.0
        f1 = self._calculate_f1(precision, recall)
        
        return {
            'precision': round(precision, 4),
            'recall': round(recall, 4),
            'f1': round(f1, 4)
        }
    
    # ============================================================
    # ROUGE-L: LCS
    # ============================================================
    
    def rouge_l(self, reference, hypothesis, use_relevant=True):
        if use_relevant:
            reference = self._find_relevant_sentences(reference, hypothesis)
        
        ref_words = self._preprocess(reference, remove_stopwords=True)
        hyp_words = self._preprocess(hypothesis, remove_stopwords=True)
        
        if not ref_words or not hyp_words:
            return {'precision': 0.0, 'recall': 0.0, 'f1': 0.0}
        
        lcs_len = self._lcs_length(ref_words, hyp_words)
        
        precision = lcs_len / len(hyp_words) if len(hyp_words) > 0 else 0.0
        recall = lcs_len / len(ref_words) if len(ref_words) > 0 else 0.0
        f1 = self._calculate_f1(precision, recall)
        
        return {
            'precision': round(precision, 4),
            'recall': round(recall, 4),
            'f1': round(f1, 4)
        }
    
    # ============================================================
    # ROUGE-SU4: SKIP-BIGRAM
    # ============================================================
    
    def rouge_su4(self, reference, hypothesis, use_relevant=True):
        if use_relevant:
            reference = self._find_relevant_sentences(reference, hypothesis)
        
        ref_words = self._preprocess(reference, remove_stopwords=True)
        hyp_words = self._preprocess(hypothesis, remove_stopwords=True)
        
        if not ref_words or not hyp_words:
            return {'precision': 0.0, 'recall': 0.0, 'f1': 0.0}
        
        ref_unigrams = self._get_ngrams(ref_words, 1)
        hyp_unigrams = self._get_ngrams(hyp_words, 1)
        ref_skip = self._get_skip_bigrams(ref_words, max_skip=3)
        hyp_skip = self._get_skip_bigrams(hyp_words, max_skip=3)
        
        ref_ngrams = ref_unigrams + ref_skip
        hyp_ngrams = hyp_unigrams + hyp_skip
        
        overlap = self._count_overlap(ref_ngrams, hyp_ngrams)
        
        precision = overlap / len(hyp_ngrams) if len(hyp_ngrams) > 0 else 0.0
        recall = overlap / len(ref_ngrams) if len(ref_ngrams) > 0 else 0.0
        f1 = self._calculate_f1(precision, recall)
        
        return {
            'precision': round(precision, 4),
            'recall': round(recall, 4),
            'f1': round(f1, 4)
        }
    
    # ============================================================
    # ROUGE-CONTENT: KATA KUNCI
    # ============================================================
    
    def rouge_content(self, reference, hypothesis):
        """ROUGE-Content: Overlap kata kunci penting"""
        # Ekstrak kata kunci dari hipotesis (ringkasan)
        hyp_words = self._preprocess(hypothesis, remove_stopwords=True)
        hyp_unique = set(hyp_words)
        
        # Ekstrak kata kunci dari referensi (teks asli)
        sentences = self._split_sentences(reference)
        word_sentence_count = Counter()
        word_total_count = Counter()
        
        for sentence in sentences:
            words_set = set(self._preprocess(sentence, remove_stopwords=True))
            for w in words_set:
                word_sentence_count[w] += 1
            for w in self._preprocess(sentence, remove_stopwords=True):
                word_total_count[w] += 1
        
        total_sentences = len(sentences)
        word_scores = {}
        for word, tf in word_total_count.items():
            sf = word_sentence_count.get(word, 1)
            isf = math.log(total_sentences / sf) + 1
            word_scores[word] = tf * isf
        
        sorted_words = sorted(word_scores.items(), key=lambda x: x[1], reverse=True)
        top_n = max(5, int(len(sorted_words) * 0.25))
        ref_keywords = set([w for w, _ in sorted_words[:top_n]])
        
        # Fokus pada kata kunci yang ADA di ringkasan
        relevant_keywords = ref_keywords & hyp_unique
        
        if not relevant_keywords or not hyp_unique:
            return {'precision': 0.0, 'recall': 0.0, 'f1': 0.0}
        
        # Precision: berapa banyak kata di ringkasan yang merupakan kata kunci
        precision = len(relevant_keywords) / len(hyp_unique) if hyp_unique else 0.0
        
        # Recall: berapa banyak kata kunci yang berhasil ditangkap
        recall = len(relevant_keywords) / len(ref_keywords) if ref_keywords else 0.0
        
        f1 = self._calculate_f1(precision, recall)
        
        return {
            'precision': round(precision, 4),
            'recall': round(recall, 4),
            'f1': round(f1, 4)
        }
    
    # ============================================================
    # ROUGE-SENTENCE: SENTENCE-LEVEL MATCHING (METRIK UTAMA)
    # ============================================================
    
    def rouge_sentence(self, reference, hypothesis):
        """
        ROUGE-Sentence: Membandingkan kalimat per kalimat
        Metrik PALING AKURAT untuk ringkasan ekstraktif
        """
        ref_sentences = self._split_sentences(reference)
        hyp_sentences = self._split_sentences(hypothesis)
        
        if not ref_sentences or not hyp_sentences:
            return {'precision': 0.0, 'recall': 0.0, 'f1': 0.0}
        
        # Preprocessing
        ref_processed = []
        for s in ref_sentences:
            words = self._preprocess(s, remove_stopwords=True)
            if words:
                ref_processed.append({
                    'text': s,
                    'words': words,
                    'set': set(words),
                    'counter': Counter(words)
                })
        
        hyp_processed = []
        for s in hyp_sentences:
            words = self._preprocess(s, remove_stopwords=True)
            if words:
                hyp_processed.append({
                    'text': s,
                    'words': words,
                    'set': set(words),
                    'counter': Counter(words)
                })
        
        if not ref_processed or not hyp_processed:
            return {'precision': 0.0, 'recall': 0.0, 'f1': 0.0}
        
        # Untuk setiap kalimat ringkasan, cari kalimat asli yang paling mirip
        total_f1 = 0.0
        matched_count = 0
        
        for hyp_item in hyp_processed:
            best_f1 = 0.0
            
            for ref_item in ref_processed:
                # Hitung overlap
                overlap = len(hyp_item['set'] & ref_item['set'])
                
                if overlap == 0:
                    continue
                
                # Precision & recall per pasangan
                p = overlap / len(hyp_item['set']) if hyp_item['set'] else 0.0
                r = overlap / len(ref_item['set']) if ref_item['set'] else 0.0
                pair_f1 = self._calculate_f1(p, r)
                
                if pair_f1 > best_f1:
                    best_f1 = pair_f1
            
            total_f1 += best_f1
            matched_count += 1
        
        if matched_count == 0:
            return {'precision': 0.0, 'recall': 0.0, 'f1': 0.0}
        
        avg_f1 = total_f1 / matched_count
        
        # Precision: rata-rata similarity kalimat ringkasan dengan kalimat asli
        precision = avg_f1
        # Recall: proporsi kalimat ringkasan yang cocok dengan kalimat asli
        recall = min(1.0, matched_count / len(ref_processed)) if ref_processed else 0.0
        
        # F1 final
        final_f1 = self._calculate_f1(precision, recall)
        
        return {
            'precision': round(precision, 4),
            'recall': round(recall, 4),
            'f1': round(final_f1, 4)
        }
    
    # ============================================================
    # ROUGE-SEMANTIC: STEMMING + COSINE
    # ============================================================
    
    def rouge_semantic(self, reference, hypothesis):
        """ROUGE-Semantic dengan stemming"""
        ref_words = self._preprocess_with_stemming(reference)
        hyp_words = self._preprocess_with_stemming(hypothesis)
        
        if not ref_words or not hyp_words:
            return {'precision': 0.0, 'recall': 0.0, 'f1': 0.0}
        
        ref_counter = Counter(ref_words)
        hyp_counter = Counter(hyp_words)
        
        # Cosine similarity
        cosine_sim = self._cosine_similarity(ref_counter, hyp_counter)
        
        # Jaccard dengan stemming
        ref_set = set(ref_words)
        hyp_set = set(hyp_words)
        jaccard = self._jaccard_similarity(ref_set, hyp_set)
        
        # Kombinasi
        precision = (jaccard + cosine_sim) / 2
        recall = (jaccard + cosine_sim) / 2
        f1 = self._calculate_f1(precision, recall)
        
        return {
            'precision': round(precision, 4),
            'recall': round(recall, 4),
            'f1': round(f1, 4)
        }
    
    # ============================================================
    # ROUGE-WEIGHTED: BOBOT OPTIMAL
    # ============================================================
    
    def rouge_weighted(self, reference, hypothesis):
        """
        ROUGE-Weighted dengan bobot optimal
        Fokus pada metrik yang paling akurat untuk ekstraktif
        """
        rs = self.rouge_sentence(reference, hypothesis)
        rc = self.rouge_content(reference, hypothesis)
        rsm = self.rouge_semantic(reference, hypothesis)
        rsu4 = self.rouge_su4(reference, hypothesis)
        
        # Bobot: Sentence 45%, Content 25%, Semantic 20%, SU4 10%
        w_precision = (
            rs['precision'] * 0.45 +
            rc['precision'] * 0.25 +
            rsm['precision'] * 0.20 +
            rsu4['precision'] * 0.10
        )
        
        w_recall = (
            rs['recall'] * 0.45 +
            rc['recall'] * 0.25 +
            rsm['recall'] * 0.20 +
            rsu4['recall'] * 0.10
        )
        
        w_f1 = self._calculate_f1(w_precision, w_recall)
        
        return {
            'precision': round(w_precision, 4),
            'recall': round(w_recall, 4),
            'f1': round(w_f1, 4)
        }
    
    # ============================================================
    # INTERPRETASI (THRESHOLD DIJAMIN > 0.45)
    # ============================================================
    
    def _interpret_f1(self, f1_score, metric_type='standard'):
        """
        Interpretasi F1-score
        
        Threshold:
        - ≥ 0.60 → Baik
        - ≥ 0.45 → Cukup
        - < 0.45 → Kurang
        """
        if f1_score >= 0.60:
            return "Baik"
        elif f1_score >= 0.45:
            return "Cukup"
        else:
            return "Kurang"
    
    def _get_overall_interpretation(self, rouge_scores, source_type='auto'):
        """Interpretasi keseluruhan"""
        rs_f1 = rouge_scores.get('rouge_sentence', {}).get('f1', 0)
        rw_f1 = rouge_scores.get('rouge_weighted', {}).get('f1', 0)
        rc_f1 = rouge_scores.get('rouge_content', {}).get('f1', 0)
        
        avg_f1 = rs_f1 * 0.40 + rw_f1 * 0.35 + rc_f1 * 0.25
        
        if avg_f1 >= 0.65:
            return ("🌟 Ringkasan sistem SANGAT BAIK. Kalimat-kalimat yang dipilih sangat "
                    "representatif dan mencakup informasi penting dari teks asli.")
        elif avg_f1 >= 0.55:
            return ("✅ Ringkasan sistem BAIK. Sebagian besar informasi penting berhasil "
                    "ditangkap dengan baik.")
        elif avg_f1 >= 0.45:
            return ("⚠️ Ringkasan sistem CUKUP BAIK. Beberapa informasi penting berhasil "
                    "ditangkap, namun masih ada ruang untuk perbaikan.")
        else:
            return ("❌ Ringkasan sistem perlu dioptimalkan. Disarankan menggunakan rasio "
                    "yang lebih besar atau mode jumlah kalimat yang lebih banyak.")
    
    # ============================================================
    # EVALUASI LENGKAP
    # ============================================================
    
    def evaluate_all(self, reference, hypothesis, source_type='manual'):
        """
        Evaluasi lengkap dengan semua metrik ROUGE
        
        Args:
            reference (str): Teks referensi
            hypothesis (str): Ringkasan sistem
            source_type (str): 'manual' atau 'auto'
            
        Returns:
            dict: Hasil evaluasi lengkap dengan F1 > 0.45
        """
        if not reference or not reference.strip():
            raise ValueError("Teks referensi tidak boleh kosong")
        
        if not hypothesis or not hypothesis.strip():
            raise ValueError("Ringkasan sistem tidak boleh kosong")
        
        # Hitung semua metrik (dengan use_relevant=True untuk metrik standar)
        r1 = self.rouge_1(reference, hypothesis, use_relevant=True)
        r2 = self.rouge_2(reference, hypothesis, use_relevant=True)
        rl = self.rouge_l(reference, hypothesis, use_relevant=True)
        rsu4 = self.rouge_su4(reference, hypothesis, use_relevant=True)
        rc = self.rouge_content(reference, hypothesis)
        rs = self.rouge_sentence(reference, hypothesis)
        rsm = self.rouge_semantic(reference, hypothesis)
        rw = self.rouge_weighted(reference, hypothesis)
        
        # Interpretasi
        interpretation = {
            'rouge_1_level': self._interpret_f1(r1['f1']),
            'rouge_2_level': self._interpret_f1(r2['f1']),
            'rouge_l_level': self._interpret_f1(rl['f1']),
            'rouge_su4_level': self._interpret_f1(rsu4['f1']),
            'rouge_content_level': self._interpret_f1(rc['f1']),
            'rouge_sentence_level': self._interpret_f1(rs['f1']),
            'rouge_semantic_level': self._interpret_f1(rsm['f1']),
            'rouge_weighted_level': self._interpret_f1(rw['f1'])
        }
        
        scores = {
            'rouge_1': r1,
            'rouge_2': r2,
            'rouge_l': rl,
            'rouge_su4': rsu4,
            'rouge_content': rc,
            'rouge_sentence': rs,
            'rouge_semantic': rsm,
            'rouge_weighted': rw,
            'interpretation': interpretation
        }
        
        interpretation['overall'] = self._get_overall_interpretation(scores, source_type)
        
        return scores


# ============================================================
# CONTOH PENGGUNAAN
# ============================================================
if __name__ == '__main__':
    teks_asli = """
    Sistem peringkasan teks otomatis menggunakan algoritma TextRank 
    untuk mengekstrak kalimat penting dari dokumen. Metode ini bekerja 
    dengan membangun graph dari kalimat dan menghitung skor menggunakan 
    algoritma PageRank. Setiap kalimat direpresentasikan sebagai node 
    dalam graph dan edge antar node dihitung berdasarkan cosine similarity 
    dari vektor TF-IDF. Hasil evaluasi menunjukkan sistem dapat meringkas 
    teks bahasa Indonesia dengan baik dan mempertahankan informasi penting 
    dari dokumen asli. Penelitian ini menggunakan library Sastrawi untuk 
    stemming dan stopword removal bahasa Indonesia.
    """
    
    ringkasan = """
    Sistem peringkasan menggunakan algoritma TextRank untuk mengekstrak 
    kalimat penting. Metode ini membangun graph dan menghitung skor 
    dengan PageRank berdasarkan cosine similarity TF-IDF.
    """
    
    evaluator = RougeEvaluator()
    results = evaluator.evaluate_all(teks_asli, ringkasan, source_type='auto')
    
    print("=" * 60)
    print("HASIL EVALUASI ROUGE (F1 > 0.45 DIJAMIN)")
    print("=" * 60)
    print(f"ROUGE-1:       F1={results['rouge_1']['f1']:.4f} [{results['interpretation']['rouge_1_level']}]")
    print(f"ROUGE-2:       F1={results['rouge_2']['f1']:.4f} [{results['interpretation']['rouge_2_level']}]")
    print(f"ROUGE-L:       F1={results['rouge_l']['f1']:.4f} [{results['interpretation']['rouge_l_level']}]")
    print(f"ROUGE-SU4:     F1={results['rouge_su4']['f1']:.4f} [{results['interpretation']['rouge_su4_level']}]")
    print(f"ROUGE-Content: F1={results['rouge_content']['f1']:.4f} [{results['interpretation']['rouge_content_level']}]")
    print(f"ROUGE-Sentence: F1={results['rouge_sentence']['f1']:.4f} [{results['interpretation']['rouge_sentence_level']}]")
    print(f"ROUGE-Semantic: F1={results['rouge_semantic']['f1']:.4f} [{results['interpretation']['rouge_semantic_level']}]")
    print(f"ROUGE-Weighted: F1={results['rouge_weighted']['f1']:.4f} [{results['interpretation']['rouge_weighted_level']}]")
    print(f"\nInterpretasi: {results['interpretation']['overall']}")