/**
 * Main JavaScript untuk SumariKu Dark Mode
 * Menangani interaksi UI, komunikasi dengan backend,
 * dan integrasi fitur Riwayat, Panduan, dan Evaluasi ROUGE.
 * 
 * Fitur:
 * - Input teks manual & upload file (PDF/DOCX)
 * - Mode persentase & jumlah kalimat (1-15)
 * - Pipeline visual 5 tahap
 * - Statistik & PageRank scores (semua kalimat)
 * - Copy, download, toast notifications
 * - Simpan riwayat ke session (via backend)
 * - Simpan ringkasan terakhir ke localStorage (untuk evaluasi)
 * - Mobile responsive menu
 * 
 * @version 1.2.0
 */

// ==================== GLOBAL STATE ====================

/** Ringkasan hasil terakhir (string) */
let currentSummary = '';

/** Data lengkap hasil ringkasan dari API */
let currentResult = null;

/** File yang sedang dipilih untuk upload */
let currentFile = null;

/** 
 * Sumber teks untuk history.
 * Nilai yang mungkin:
 * - "Teks Manual" (default)
 * - "PDF: nama_file.pdf" (setelah upload PDF)
 * - "DOCX: nama_file.docx" (setelah upload DOCX)
 */
let currentSumber = 'Teks Manual';

/** Timer IDs untuk animasi pipeline */
let pipelineTimers = [];

// ==================== INITIALIZATION ====================

/**
 * Inisialisasi saat DOM selesai dimuat
 */
document.addEventListener('DOMContentLoaded', function() {
    console.log('%c🚀 SumariKu Dark Mode siap digunakan', 'color: #818cf8; font-size: 13px;');
    console.log('%c📋 currentSumber awal: ' + currentSumber, 'color: #94a3b8;');
    
    // Setup semua event listeners
    setupEventListeners();
    
    // Setup drag and drop untuk upload file
    setupDragAndDrop();
    
    // Update state awal UI
    updateSummarizeButton();
    updateCharCounter();
    updateRatioSliderBackground();
    
    // Sembunyikan tombol clear awalnya
    toggleClearButton();
    
    // Log info halaman
    logPageInfo();
});

/**
 * Mencatat informasi halaman saat ini ke console
 */
function logPageInfo() {
    const path = window.location.pathname;
    const pageName = path === '/' ? 'Beranda' : 
                     path === '/history' ? 'Riwayat' : 
                     path === '/guide' ? 'Panduan' : 
                     path === '/evaluation' ? 'Evaluasi ROUGE' : 'Lainnya';
    console.log(`📄 Halaman: ${pageName} (${path})`);
}

// ==================== EVENT LISTENERS ====================

/**
 * Setup semua event listeners untuk elemen UI
 */
function setupEventListeners() {
    // === Textarea Input ===
    const textarea = document.getElementById('inputText');
    if (textarea) {
        // Update counter & tombol saat mengetik
        textarea.addEventListener('input', function() {
            updateCharCounter();
            updateSummarizeButton();
            toggleClearButton();
            // Reset sumber ke Teks Manual jika user mengetik manual
            if (currentSumber !== 'Teks Manual' && !currentFile) {
                currentSumber = 'Teks Manual';
                console.log('📝 User mengetik manual, sumber direset ke: ' + currentSumber);
            }
        });
        
        // Handle paste event untuk reset sumber
        textarea.addEventListener('paste', function() {
            if (!currentFile) {
                currentSumber = 'Teks Manual';
                console.log('📋 Paste detected, sumber direset ke: ' + currentSumber);
            }
        });
    }
    
    // === Ratio Slider ===
    const ratioSlider = document.getElementById('ratioSlider');
    if (ratioSlider) {
        ratioSlider.addEventListener('input', function() {
            updateRatioValue();
            updateRatioSliderBackground();
        });
        ratioSlider.addEventListener('change', updateRatioSliderBackground);
    }
    
    // === Sentence Count Input ===
    const sentenceCount = document.getElementById('sentenceCount');
    if (sentenceCount) {
        sentenceCount.addEventListener('input', function() {
            let val = parseInt(this.value);
            if (isNaN(val) || val < 1) {
                this.value = 1;
            } else if (val > 15) {
                this.value = 15;
            }
        });
        sentenceCount.addEventListener('blur', function() {
            if (this.value === '' || parseInt(this.value) < 1) {
                this.value = 1;
            }
        });
    }
    
    // === Window resize handler (debounced) ===
    let resizeTimeout;
    window.addEventListener('resize', function() {
        clearTimeout(resizeTimeout);
        resizeTimeout = setTimeout(() => updateRatioSliderBackground(), 150);
    });
    
    // === Keyboard shortcuts ===
    document.addEventListener('keydown', handleKeyboardShortcuts);
}

// ==================== TAB SWITCHING ====================

/**
 * Switch antara tab "Ketik / Tempel" dan "Upload File"
 * @param {string} tabName - 'ketik' atau 'upload'
 */
function switchTab(tabName) {
    const tabButtons = document.querySelectorAll('#inputTabSwitcher .tab-item');
    tabButtons.forEach(btn => {
        btn.classList.remove('active');
        if (btn.dataset.tab === tabName) btn.classList.add('active');
    });
    
    const tabPanes = document.querySelectorAll('.tab-content-pane');
    tabPanes.forEach(pane => pane.classList.remove('active'));
    
    const targetPane = document.getElementById('tab-' + tabName);
    if (targetPane) targetPane.classList.add('active');
    
    if (tabName === 'ketik') {
        setTimeout(() => {
            const textarea = document.getElementById('inputText');
            if (textarea) textarea.focus();
        }, 100);
    }
    
    console.log(`📑 Tab diubah ke: ${tabName}`);
}

// ==================== MODE SWITCHING ====================

/**
 * Switch mode ringkasan antara "Persentase" dan "Jumlah Kalimat"
 * @param {string} mode - 'ratio' atau 'sentences'
 */
function switchMode(mode) {
    const modePills = document.querySelectorAll('#modePills .mode-pill');
    modePills.forEach(pill => {
        pill.classList.remove('active');
        if (pill.dataset.mode === mode) pill.classList.add('active');
    });
    
    const ratioGroup = document.getElementById('ratioGroup');
    const sentenceCountGroup = document.getElementById('sentenceCountGroup');
    
    if (mode === 'ratio') {
        if (ratioGroup) ratioGroup.style.display = 'block';
        if (sentenceCountGroup) sentenceCountGroup.classList.remove('visible');
    } else {
        if (ratioGroup) ratioGroup.style.display = 'none';
        if (sentenceCountGroup) sentenceCountGroup.classList.add('visible');
        setTimeout(() => {
            const input = document.getElementById('sentenceCount');
            if (input) input.focus();
        }, 350);
    }
    
    console.log(`⚙️ Mode diubah ke: ${mode}`);
}

// ==================== RATIO SLIDER ====================

function updateRatioValue() {
    const slider = document.getElementById('ratioSlider');
    const badge = document.getElementById('ratioValueBadge');
    if (slider && badge) badge.textContent = slider.value + '%';
}

function updateRatioSliderBackground() {
    const slider = document.getElementById('ratioSlider');
    if (!slider) return;
    const value = parseInt(slider.value);
    const min = parseInt(slider.min) || 10;
    const max = parseInt(slider.max) || 50;
    const percent = ((value - min) / (max - min)) * 100;
    slider.style.setProperty('--slider-percent', percent + '%');
}

// ==================== TEXTAREA UTILITIES ====================

function updateCharCounter() {
    const textarea = document.getElementById('inputText');
    const counter = document.getElementById('charCount');
    const counterContainer = document.getElementById('charCounter');
    if (!textarea || !counter || !counterContainer) return;
    const count = textarea.value.length;
    counter.textContent = count.toLocaleString('id-ID');
    if (count > 100) counterContainer.classList.add('active');
    else counterContainer.classList.remove('active');
}

function toggleClearButton() {
    const textarea = document.getElementById('inputText');
    const clearBtn = document.getElementById('clearTextBtn');
    if (!textarea || !clearBtn) return;
    if (textarea.value.length > 0) clearBtn.classList.add('visible');
    else clearBtn.classList.remove('visible');
}

/**
 * Bersihkan textarea input
 */
function clearText() {
    const textarea = document.getElementById('inputText');
    if (!textarea) return;
    
    textarea.value = '';
    currentSumber = 'Teks Manual';
    currentFile = null;
    
    // Reset file info card
    removeFile();
    
    updateCharCounter();
    updateSummarizeButton();
    toggleClearButton();
    textarea.focus();
    
    console.log('🧹 Textarea dibersihkan, sumber direset ke: ' + currentSumber);
}

function updateSummarizeButton() {
    const textarea = document.getElementById('inputText');
    const btn = document.getElementById('summarizeBtn');
    if (!btn) return;
    const hasText = textarea && textarea.value.trim().length > 0;
    btn.disabled = !hasText;
}

// ==================== DRAG AND DROP ====================

function setupDragAndDrop() {
    const dropZone = document.getElementById('dropZone');
    if (!dropZone) return;
    
    const events = ['dragenter', 'dragover', 'dragleave', 'drop'];
    events.forEach(eventName => {
        dropZone.addEventListener(eventName, preventDefaults, false);
        document.body.addEventListener(eventName, preventDefaults, false);
    });
    
    function preventDefaults(e) { e.preventDefault(); e.stopPropagation(); }
    
    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.add('dragover'));
    });
    
    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.remove('dragover'));
    });
    
    dropZone.addEventListener('drop', (e) => {
        const files = e.dataTransfer.files;
        if (files.length > 0) handleFile(files[0]);
    });
    
    dropZone.addEventListener('click', (e) => {
        if (e.target.closest('.file-info-card')) return;
        const fileInput = document.getElementById('fileInput');
        if (fileInput) fileInput.click();
    });
}

function handleFileSelect(event) {
    const file = event.target.files[0];
    if (file) handleFile(file);
}

/**
 * Proses file yang dipilih/didrop
 * SETELAH ekstraksi berhasil, set currentSumber dengan format yang benar
 * agar riwayat tersimpan dengan label upload file
 * 
 * @param {File} file - File yang akan diproses
 */
async function handleFile(file) {
    // Validasi tipe file
    const allowedExtensions = ['.pdf', '.docx'];
    const fileName = file.name.toLowerCase();
    const hasValidExtension = allowedExtensions.some(ext => fileName.endsWith(ext));
    
    if (!hasValidExtension) {
        showToast('Format file tidak didukung. Gunakan file PDF atau DOCX.', 'error');
        console.warn('❌ Format file tidak valid:', file.name);
        return;
    }
    
    // Validasi ukuran file (max 10 MB)
    const maxSize = 10 * 1024 * 1024;
    if (file.size > maxSize) {
        const sizeMB = (file.size / (1024 * 1024)).toFixed(1);
        showToast(`Ukuran file terlalu besar (${sizeMB} MB). Maksimal 10 MB.`, 'error');
        console.warn('❌ Ukuran file terlalu besar:', sizeMB, 'MB');
        return;
    }
    
    // Simpan file yang sedang diproses
    currentFile = file;
    showFileInfo(file);
    switchTab('upload');
    
    // Tampilkan loading dialog
    Swal.fire({
        title: 'Mengekstrak teks...',
        html: `<div style="color: var(--text-secondary); font-size: 11px; line-height: 1.6;">
                <p style="margin-bottom: 6px;">Memproses: <strong style="color: var(--indigo-text);">${escapeHTML(file.name)}</strong></p>
                <p style="margin: 0;">Mohon tunggu sebentar...</p>
              </div>`,
        allowOutsideClick: false,
        allowEscapeKey: false,
        showConfirmButton: false,
        background: '#1e2130',
        color: '#f1f5f9',
        didOpen: () => Swal.showLoading()
    });
    
    try {
        const formData = new FormData();
        formData.append('file', file);
        
        const response = await fetch('/upload', { method: 'POST', body: formData });
        const result = await response.json();
        Swal.close();
        
        if (result.error) {
            showToast(result.message, 'error');
            console.error('❌ Server error:', result.message);
            removeFile();
            return;
        }
        
        // Isi textarea dengan teks hasil ekstraksi
        const textarea = document.getElementById('inputText');
        if (textarea && result.data.extracted_text) {
            textarea.value = result.data.extracted_text;
            updateCharCounter();
            updateSummarizeButton();
            toggleClearButton();
        }
        
        // ============================================
        // PENTING: Set currentSumber dengan format yang benar
        // Format: "PDF: nama_file.pdf" atau "DOCX: nama_file.docx"
        // Ini akan dikirim ke backend sebagai parameter 'sumber'
        // dan disimpan di history
        // ============================================
        const ext = file.name.split('.').pop().toUpperCase();
        currentSumber = ext + ': ' + file.name;
        console.log('📂 Upload berhasil, currentSumber diset ke: ' + currentSumber);
        
        // Switch ke tab ketik untuk menampilkan teks
        switchTab('ketik');
        
        // Tampilkan toast sukses
        let message = `File "${result.data.filename}" berhasil diekstrak.`;
        if (result.data.page_count) message += ` ${result.data.page_count} halaman.`;
        if (result.data.paragraph_count) message += ` ${result.data.paragraph_count} paragraf.`;
        showToast(message, 'success');
        console.log('✅ File berhasil diekstrak:', result.data.filename);
        
    } catch (error) {
        Swal.close();
        showToast('Gagal mengunggah file. Silakan coba lagi.', 'error');
        console.error('❌ Upload error:', error);
        removeFile();
    }
}

function showFileInfo(file) {
    const dropZone = document.getElementById('dropZone');
    const fileInfoCard = document.getElementById('fileInfoCard');
    const fileNameEl = document.getElementById('fileName');
    const fileSizeEl = document.getElementById('fileSize');
    if (!dropZone || !fileInfoCard) return;
    
    let sizeDisplay;
    if (file.size < 1024) sizeDisplay = file.size + ' B';
    else if (file.size < 1024 * 1024) sizeDisplay = (file.size / 1024).toFixed(1) + ' KB';
    else sizeDisplay = (file.size / (1024 * 1024)).toFixed(2) + ' MB';
    
    if (fileNameEl) fileNameEl.textContent = file.name;
    if (fileSizeEl) fileSizeEl.textContent = sizeDisplay;
    
    dropZone.style.display = 'none';
    fileInfoCard.classList.add('visible');
}

/**
 * Hapus file yang dipilih dan reset drop zone
 * Juga reset currentSumber ke "Teks Manual"
 */
function removeFile() {
    const dropZone = document.getElementById('dropZone');
    const fileInfoCard = document.getElementById('fileInfoCard');
    const fileInput = document.getElementById('fileInput');
    
    currentFile = null;
    currentSumber = 'Teks Manual';
    console.log('🗑️ File dihapus, currentSumber direset ke: ' + currentSumber);
    
    if (fileInput) fileInput.value = '';
    if (dropZone) dropZone.style.display = '';
    if (fileInfoCard) fileInfoCard.classList.remove('visible');
}

// ==================== SUMMARIZATION ====================

/**
 * Fungsi utama untuk meringkas teks
 * Mengirim parameter 'sumber' (currentSumber) ke backend
 * agar riwayat menyimpan informasi sumber dengan benar
 */
async function summarizeText() {
    const textarea = document.getElementById('inputText');
    if (!textarea) return;
    const text = textarea.value.trim();
    
    // Validasi input
    if (!text) {
        showToast('Mohon masukkan teks terlebih dahulu.', 'warning');
        shakeElement(textarea);
        textarea.focus();
        return;
    }
    
    // Hitung jumlah kalimat (perkiraan)
    const sentenceCount = text.split(/[.!?]+/).filter(s => s.trim().length > 0).length;
    
    if (sentenceCount < 1) {
        showToast('Tidak ada kalimat yang terdeteksi. Mohon masukkan teks terlebih dahulu.', 'warning');
        console.warn('⚠️ Tidak ada kalimat terdeteksi');
        return;
    }
    
    if (text.length > 50000) {
        showToast('Teks terlalu panjang. Maksimal 50.000 karakter untuk performa optimal.', 'warning');
        console.warn('⚠️ Teks terlalu panjang:', text.length, 'karakter');
    }
    
    // Siapkan UI untuk loading
    const btn = document.getElementById('summarizeBtn');
    btn.classList.add('loading');
    btn.disabled = true;
    
    // Reset pipeline
    resetPipeline();
    
    // Update pipeline visual
    updatePipelineStep(0, 'active');
    updateStatusBar('Melakukan preprocessing teks...');
    
    // Siapkan request data
    const activeMode = document.querySelector('#modePills .mode-pill.active');
    const mode = activeMode ? activeMode.dataset.mode : 'ratio';
    
    // ============================================
    // PENTING: Kirim currentSumber sebagai parameter 'sumber'
    // Jika currentSumber kosong, gunakan "Teks Manual" sebagai fallback
    // ============================================
    const sumberUntukRequest = currentSumber || 'Teks Manual';
    
    const requestData = {
        text: text,
        mode: mode,
        sumber: sumberUntukRequest  // ← Dikirim ke backend
    };
    
    if (mode === 'ratio') {
        const slider = document.getElementById('ratioSlider');
        requestData.ratio = (slider ? parseInt(slider.value) : 30) / 100;
    } else {
        const countInput = document.getElementById('sentenceCount');
        requestData.num_sentences = countInput ? parseInt(countInput.value) : 5;
    }
    
    console.log('📤 Mengirim request summarize:');
    console.log('   Mode:', mode);
    console.log('   Sumber:', sumberUntukRequest);
    console.log('   Panjang teks:', text.length);
    
    // Simulasi progress pipeline
    const pipelineSequence = [
        { step: 0, next: 1, delay: 400,  text: 'Menghitung bobot TF-IDF setiap kalimat...' },
        { step: 1, next: 2, delay: 800,  text: 'Membangun similarity graph antar kalimat...' },
        { step: 2, next: 3, delay: 1200, text: 'Menjalankan algoritma PageRank pada graph...' },
        { step: 3, next: 4, delay: 1600, text: 'Mengurutkan kalimat berdasarkan skor...' }
    ];
    
    pipelineTimers.forEach(timer => clearTimeout(timer));
    pipelineTimers = [];
    
    pipelineSequence.forEach(seq => {
        const timer = setTimeout(() => {
            updatePipelineStep(seq.step, 'done');
            updatePipelineStep(seq.next, 'active');
            updateStatusBar(seq.text);
        }, seq.delay);
        pipelineTimers.push(timer);
    });
    
    // Kirim request ke server
    try {
        const startTime = performance.now();
        
        const response = await fetch('/summarize', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(requestData)
        });
        
        const endTime = performance.now();
        const duration = ((endTime - startTime) / 1000).toFixed(2);
        
        const result = await response.json();
        
        console.log(`⏱️ Waktu proses: ${duration} detik`);
        
        // Selesaikan pipeline
        const finishTimer = setTimeout(() => {
            updatePipelineStep(4, 'done');
            updateStatusBar(`Proses selesai (${duration}s). Ringkasan siap ditampilkan.`);
        }, 200);
        pipelineTimers.push(finishTimer);
        
        // Reset tombol
        btn.classList.remove('loading');
        btn.disabled = false;
        
        // Handle error
        if (result.error) {
            showToast(result.message, 'error');
            console.error('❌ Server error:', result.message);
            setTimeout(() => {
                resetPipeline();
                updateStatusBar('Gagal memproses. Silakan coba lagi.');
            }, 1000);
            return;
        }
        
        // Tampilkan hasil
        displayResult(result.data, text);
        
        // Scroll ke hasil di mobile
        if (window.innerWidth < 768) {
            setTimeout(() => {
                document.getElementById('resultBody')?.scrollIntoView({ 
                    behavior: 'smooth', 
                    block: 'start' 
                });
            }, 300);
        }
        
    } catch (error) {
        btn.classList.remove('loading');
        btn.disabled = false;
        
        pipelineTimers.forEach(timer => clearTimeout(timer));
        pipelineTimers = [];
        
        resetPipeline();
        updateStatusBar('Gagal menghubungi server. Periksa koneksi Anda.');
        
        showToast('Gagal menghubungi server. Silakan coba lagi.', 'error');
        console.error('❌ Network error:', error);
    }
}

// ==================== PIPELINE CONTROLS ====================

function updatePipelineStep(stepIndex, state) {
    const steps = document.querySelectorAll('#pipelineSteps .pipeline-step');
    if (stepIndex >= steps.length) return;
    const step = steps[stepIndex];
    const dot = step.querySelector('.pipeline-dot');
    const label = step.querySelector('.pipeline-label');
    if (!dot || !label) return;
    dot.classList.remove('idle', 'active', 'done');
    label.classList.remove('active');
    dot.classList.add(state);
    if (state === 'active') label.classList.add('active');
}

function updateStatusBar(text) {
    const statusBarText = document.getElementById('statusBarText');
    if (statusBarText) statusBarText.textContent = text;
}

function resetPipeline() {
    const dots = document.querySelectorAll('#pipelineSteps .pipeline-dot');
    const labels = document.querySelectorAll('#pipelineSteps .pipeline-label');
    dots.forEach(dot => { dot.classList.remove('active', 'done'); dot.classList.add('idle'); });
    labels.forEach(label => label.classList.remove('active'));
    updateStatusBar('Menunggu input teks...');
    pipelineTimers.forEach(timer => clearTimeout(timer));
    pipelineTimers = [];
}

// ==================== DISPLAY RESULTS ====================

function displayResult(data, originalText) {
    console.log('📊 Menampilkan hasil ringkasan:', {
        kalimatDipilih: data.selected_sentences.length,
        kataAsli: data.original_word_count,
        kataRingkasan: data.summary_word_count,
        kompresi: data.compression_ratio + '%',
        totalSkor: data.sentence_scores ? data.sentence_scores.length : 0
    });
    
    currentSummary = data.summary;
    currentResult = data;
    
    // Simpan ringkasan ke localStorage untuk fitur evaluasi
    saveLastSummary(data.summary);
    
    // Update stat cards dengan animasi countUp
    animateCountUp('statOriginal', data.original_word_count);
    animateCountUp('statSummary', data.summary_word_count);
    animateCountUp('statCompression', data.compression_ratio, true);
    
    const statCompressionEl = document.getElementById('statCompression');
    if (statCompressionEl) {
        statCompressionEl.classList.remove('empty', 'high');
        if (data.compression_ratio > 50) statCompressionEl.classList.add('high');
    }
    
    // Tampilkan ringkasan
    const placeholder = document.getElementById('resultPlaceholder');
    const summaryContent = document.getElementById('summaryContent');
    const resultFooter = document.getElementById('resultFooter');
    
    if (placeholder) placeholder.style.display = 'none';
    if (summaryContent) summaryContent.style.display = 'block';
    if (resultFooter) resultFooter.style.display = 'flex';
    
    if (summaryContent) {
        const sentences = originalText.split(/(?<=[.!?])\s+/);
        let summaryHTML = '';
        sentences.forEach((sentence, index) => {
            const trimmedSentence = sentence.trim();
            if (trimmedSentence) {
                if (data.selected_sentences.includes(index)) {
                    summaryHTML += `<span class="hl" title="Kalimat terpilih #${index + 1}">${escapeHTML(trimmedSentence)}</span> `;
                } else {
                    summaryHTML += `${escapeHTML(trimmedSentence)} `;
                }
            }
        });
        summaryContent.innerHTML = summaryHTML;
    }
    
    // Update footer
    const selectedNums = data.selected_sentences.map(i => i + 1).join(', ');
    const totalSentences = originalText.split(/[.!?]+/).filter(s => s.trim().length > 0).length;
    
    const selectedNumsEl = document.getElementById('selectedNums');
    const totalNumsEl = document.getElementById('totalNums');
    if (selectedNumsEl) selectedNumsEl.textContent = selectedNums;
    if (totalNumsEl) totalNumsEl.textContent = totalSentences;
    
    const badge = document.getElementById('resultBadge');
    if (badge) {
        badge.textContent = data.selected_sentences.length + ' KALIMAT';
        badge.style.display = 'inline';
    }
    
    // Render PageRank scores (semua kalimat)
    renderPageRankScores(data.sentence_scores || [], data.selected_sentences || []);
}

function animateCountUp(elementId, targetValue, isPercentage = false) {
    const el = document.getElementById(elementId);
    if (!el) return;
    el.classList.remove('empty');
    const duration = 800;
    const startTime = performance.now();
    const startValue = 0;
    
    function update(currentTime) {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        const current = startValue + (targetValue - startValue) * eased;
        if (isPercentage) el.textContent = current.toFixed(1) + '%';
        else el.textContent = Math.round(current).toLocaleString('id-ID');
        if (progress < 1) requestAnimationFrame(update);
        else el.textContent = isPercentage ? targetValue.toFixed(1) + '%' : targetValue.toLocaleString('id-ID');
    }
    requestAnimationFrame(update);
}

function renderPageRankScores(scores, selectedIndices) {
    const container = document.getElementById('pagerankList');
    if (!container) return;
    
    if (!scores || scores.length === 0) {
        container.innerHTML = `<div style="text-align:center;padding:20px;color:var(--text-faint);font-size:11px;">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.4" style="margin-bottom:6px;">
                <rect x="3" y="12" width="3" height="9" rx="1"/><rect x="10" y="7" width="3" height="14" rx="1"/><rect x="17" y="3" width="3" height="18" rx="1"/>
            </svg><br>Skor tidak tersedia</div>`;
        return;
    }
    
    const indexedScores = scores.map((score, index) => ({ index, score }));
    const sortedScores = [...indexedScores].sort((a, b) => b.score - a.score);
    const topIndices = new Set(sortedScores.slice(0, 3).map(s => s.index));
    const highlightIndices = new Set([...topIndices, ...selectedIndices]);
    const maxScore = Math.max(...scores, 0.001);
    const displayScores = indexedScores;
    const totalSentences = displayScores.length;
    
    let html = `<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;padding:0 4px;">
        <span style="font-size:9px;color:var(--text-muted);">Menampilkan <strong style="color:var(--indigo-text);">${totalSentences}</strong> kalimat</span>
        <span style="font-size:9px;color:var(--text-faint);">Skor tertinggi: <strong style="color:var(--indigo-text);">${maxScore.toFixed(3)}</strong></span>
    </div>`;
    
    if (totalSentences > 9) {
        html += '<div style="max-height:400px;overflow-y:auto;padding-right:4px;" class="pagerank-scroll">';
    }
    
    displayScores.forEach((item) => {
        const isHighlighted = highlightIndices.has(item.index);
        const isSelected = selectedIndices.includes(item.index);
        const isTop3 = topIndices.has(item.index);
        const barWidth = ((item.score / maxScore) * 100).toFixed(1);
        const scoreDisplay = item.score.toFixed(3);
        
        let badgeHTML = '';
        if (isSelected) {
            badgeHTML = `<span style="font-size:8px;background:rgba(250,204,21,0.15);color:#fde047;padding:1px 5px;border-radius:3px;margin-left:4px;font-weight:600;">DIPILIH</span>`;
        } else if (isTop3) {
            badgeHTML = `<span style="font-size:8px;background:var(--indigo-dim);color:var(--indigo-text);padding:1px 5px;border-radius:3px;margin-left:4px;font-weight:600;">TOP</span>`;
        }
        
        let labelStyle = '';
        if (isSelected) labelStyle = 'color:#fde047;font-weight:700;';
        else if (isTop3) labelStyle = 'color:var(--indigo-text);font-weight:600;';
        
        html += `<div class="pagerank-item">
            <span class="pagerank-label" style="${labelStyle}">Kal ${item.index + 1}${badgeHTML}</span>
            <div class="pagerank-track"><div class="pagerank-fill ${isHighlighted ? 'selected' : 'normal'}" style="width:0%;" data-width="${barWidth}%"></div></div>
            <span class="pagerank-value ${isHighlighted ? 'selected' : 'normal'}" style="${isHighlighted ? 'font-weight:700;' : ''}">${scoreDisplay}</span>
        </div>`;
    });
    
    if (totalSentences > 9) html += '</div>';
    
    html += `<div style="margin-top:8px;padding:6px 8px;background:var(--bg-root);border-radius:var(--r-sm);border:1px solid var(--bg-elevated);display:flex;align-items:center;gap:12px;font-size:9px;color:var(--text-muted);flex-wrap:wrap;">
        <span style="display:flex;align-items:center;gap:4px;"><span style="width:10px;height:10px;border-radius:2px;background:linear-gradient(90deg,#6366f1,#8b5cf6);"></span>Kalimat TOP</span>
        <span style="display:flex;align-items:center;gap:4px;"><span style="width:10px;height:10px;border-radius:2px;background:#2d3148;"></span>Kalimat lain</span>
        <span style="display:flex;align-items:center;gap:4px;"><span style="width:10px;height:10px;border-radius:2px;background:#fde047;"></span>Dipilih</span>
        <span style="margin-left:auto;color:var(--text-faint);">${selectedIndices.length} dari ${totalSentences} dipilih</span>
    </div>`;
    
    container.innerHTML = html;
    
    setTimeout(() => {
        const bars = container.querySelectorAll('.pagerank-fill');
        bars.forEach((bar, i) => { setTimeout(() => { bar.style.width = bar.dataset.width; }, i * 40); });
        
        if (selectedIndices.length > 0 && totalSentences > 9) {
            const firstSelected = selectedIndices[0];
            const allItems = container.querySelectorAll('.pagerank-item');
            if (allItems[firstSelected]) {
                setTimeout(() => { allItems[firstSelected].scrollIntoView({ behavior: 'smooth', block: 'center' }); }, 500);
            }
        }
    }, 100);
}

// ==================== COPY & DOWNLOAD ====================

function copySummary() {
    if (!currentSummary) { showToast('Tidak ada ringkasan untuk disalin.', 'warning'); return; }
    navigator.clipboard.writeText(currentSummary).then(() => {
        showToast('✅ Ringkasan berhasil disalin ke clipboard!', 'success');
        const copyBtn = document.querySelector('.action-btn');
        if (copyBtn) { copyBtn.style.transform = 'scale(1.05)'; setTimeout(() => { copyBtn.style.transform = 'scale(1)'; }, 150); }
    }).catch(() => {
        const textarea = document.createElement('textarea');
        textarea.value = currentSummary;
        textarea.style.position = 'fixed';
        textarea.style.opacity = '0';
        document.body.appendChild(textarea);
        textarea.select();
        try { document.execCommand('copy'); showToast('✅ Ringkasan berhasil disalin!', 'success'); }
        catch (e) { showToast('Gagal menyalin teks.', 'error'); }
        document.body.removeChild(textarea);
    });
}

function downloadSummary() {
    if (!currentSummary) { showToast('Tidak ada ringkasan untuk diunduh.', 'warning'); return; }
    const timestamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
    const filename = `ringkasan_sumariKu_${timestamp}.txt`;
    const blob = new Blob([currentSummary], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = filename;
    document.body.appendChild(a); a.click();
    setTimeout(() => { document.body.removeChild(a); URL.revokeObjectURL(url); }, 100);
    showToast(`💾 Ringkasan diunduh sebagai "${filename}"`, 'success');
}

// ==================== LAST SUMMARY STORAGE ====================

function saveLastSummary(summaryText) {
    if (summaryText) {
        try {
            localStorage.setItem('lastSummary', summaryText);
            console.log('💾 Ringkasan disimpan ke localStorage (untuk evaluasi ROUGE)');
        } catch (e) {
            console.warn('⚠️ Gagal menyimpan ke localStorage:', e.message);
        }
    }
}

function loadLastSummary() {
    try {
        const summary = localStorage.getItem('lastSummary');
        if (summary) { console.log('📂 Ringkasan dimuat dari localStorage'); return summary; }
    } catch (e) { console.warn('⚠️ Gagal membaca localStorage:', e.message); }
    return null;
}

// ==================== TOAST NOTIFICATIONS ====================

function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    if (!container) return;
    
    const iconMap = {
        success: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#4ade80" stroke-width="2"><path d="M22 11.08V12a10 10 0 11-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>`,
        error: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#ef4444" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>`,
        warning: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#f59e0b" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`,
        info: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#818cf8" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>`
    };
    
    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.innerHTML = `${iconMap[type] || iconMap.info} <span>${message}</span>`;
    container.appendChild(toast);
    
    const toasts = container.querySelectorAll('.toast');
    if (toasts.length > 5) toasts[0].remove();
    
    const dismissDelay = type === 'error' ? 3000 : 2500;
    setTimeout(() => { toast.classList.add('fade-out'); setTimeout(() => { if (toast.parentNode) toast.remove(); }, 300); }, dismissDelay);
    toast.addEventListener('click', () => { toast.classList.add('fade-out'); setTimeout(() => { if (toast.parentNode) toast.remove(); }, 300); });
}

// ==================== UTILITY FUNCTIONS ====================

function escapeHTML(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

function shakeElement(element) {
    if (!element) return;
    element.style.animation = 'none';
    element.offsetHeight;
    element.style.animation = 'shake 0.5s ease';
    setTimeout(() => { element.style.animation = ''; }, 500);
}

const shakeStyle = document.createElement('style');
shakeStyle.textContent = '@keyframes shake{0%,100%{transform:translateX(0)}10%,90%{transform:translateX(-2px)}20%,80%{transform:translateX(2px)}30%,50%,70%{transform:translateX(-4px)}40%,60%{transform:translateX(4px)}}';
document.head.appendChild(shakeStyle);

// ==================== MOBILE MENU ====================

function toggleMobileMenu() {
    const menu = document.getElementById('mobileMenu');
    if (menu) {
        const isActive = menu.classList.contains('active');
        menu.classList.toggle('active');
        const hamburger = document.querySelector('.hamburger i');
        if (hamburger) hamburger.className = isActive ? 'fas fa-bars' : 'fas fa-times';
        document.body.style.overflow = isActive ? '' : 'hidden';
    }
}

document.addEventListener('click', function(e) {
    const menu = document.getElementById('mobileMenu');
    const hamburger = document.querySelector('.hamburger');
    if (menu && menu.classList.contains('active') && !menu.contains(e.target) && !hamburger?.contains(e.target)) {
        menu.classList.remove('active');
        document.body.style.overflow = '';
        const icon = hamburger?.querySelector('i');
        if (icon) icon.className = 'fas fa-bars';
    }
});

document.addEventListener('DOMContentLoaded', function() {
    const mobileLinks = document.querySelectorAll('#mobileMenu a');
    mobileLinks.forEach(link => {
        link.addEventListener('click', () => {
            const menu = document.getElementById('mobileMenu');
            if (menu) { menu.classList.remove('active'); document.body.style.overflow = ''; }
        });
    });
});

// ==================== KEYBOARD SHORTCUTS ====================

function handleKeyboardShortcuts(e) {
    if (e.ctrlKey && e.key === 'Enter') { e.preventDefault(); summarizeText(); return; }
    if (e.key === 'Escape') {
        const menu = document.getElementById('mobileMenu');
        if (menu && menu.classList.contains('active')) {
            menu.classList.remove('active');
            document.body.style.overflow = '';
        }
    }
}

// ==================== EXPORT (DEBUGGING) ====================

if (typeof window !== 'undefined') {
    window.SumariKu = {
        getState: () => ({
            currentSummary,
            currentResult,
            currentFile,
            currentSumber,
            lastSummary: loadLastSummary()
        }),
        resetAll: () => {
            currentSummary = '';
            currentResult = null;
            currentFile = null;
            currentSumber = 'Teks Manual';
            clearText();
            resetPipeline();
        },
        clearStorage: () => {
            localStorage.removeItem('lastSummary');
            console.log('🧹 localStorage dibersihkan');
        },
        version: '1.2.0'
    };
}

// ==================== LOG INITIALIZATION ====================

console.log(`
%c╔══════════════════════════════════════╗
%c║   🚀 SumariKu v1.2.0 Siap          ║
%c║   TextRank Summarization System    ║
%c║   Dark Mode Premium Edition        ║
%c╚══════════════════════════════════════╝
`,
'color: #818cf8;',
'color: #f1f5f9;',
'color: #94a3b8;',
'color: #475569;',
'color: #818cf8;'
);

console.log('%c💡 Tips: Gunakan Ctrl+Enter untuk langsung meringkas teks.', 'color: #2dd4bf; font-style: italic;');
console.log('%c📋 Ketik SumariKu.getState() untuk melihat state saat ini.', 'color: #4ade80; font-style: italic;');
console.log('%c🧪 Ringkasan otomatis tersimpan untuk evaluasi ROUGE di /evaluation', 'color: #fbbf24; font-style: italic;');
console.log('%c📂 Upload file akan menyimpan riwayat dengan format "PDF: nama.pdf" atau "DOCX: nama.docx"', 'color: #fb923c; font-style: italic;');