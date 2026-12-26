// Comprehensive YouTube URL regex supporting watch, share links (youtu.be?si=...), shorts, live, embed, and music
const YOUTUBE_REGEX = /^(https?:\/\/)?((www|m|music)\.)?(youtube\.com\/(watch\?.*?v=|shorts\/|live\/|embed\/)|youtu\.be\/)([a-zA-Z0-9_-]{11})([?&].*)?$/i;

document.addEventListener('DOMContentLoaded', () => {
    // Elements
    const urlInput = document.getElementById('videoUrl');
    const pasteBtn = document.getElementById('pasteBtn');
    const clearBtn = document.getElementById('clearBtn');
    const urlValidationMsg = document.getElementById('urlValidationMsg');
    const convertBtn = document.getElementById('convertBtn');
    const btnText = convertBtn.querySelector('.btn-text');
    const btnSpinner = convertBtn.querySelector('.btn-spinner');

    const videoPreview = document.getElementById('videoPreview');
    const previewThumbnail = document.getElementById('previewThumbnail');
    const previewDuration = document.getElementById('previewDuration');
    const previewTitle = document.getElementById('previewTitle');
    const previewAuthor = document.getElementById('previewAuthor');

    const progressPanel = document.getElementById('progressPanel');
    const progressStatus = document.getElementById('progressStatus');
    const progressPercent = document.getElementById('progressPercent');
    const progressBar = document.getElementById('progressBar');
    const metricSpeed = document.getElementById('metricSpeed');
    const metricEta = document.getElementById('metricEta');

    const resultCard = document.getElementById('resultCard');
    const resultTitle = document.getElementById('resultTitle');
    const resultSize = document.getElementById('resultSize');
    const resultBitrate = document.getElementById('resultBitrate');
    const audioPlayer = document.getElementById('audioPlayer');
    const audioSource = document.getElementById('audioSource');
    const downloadLink = document.getElementById('downloadLink');

    const errorBanner = document.getElementById('errorBanner');
    const errorMessage = document.getElementById('errorMessage');

    const filesList = document.getElementById('filesList');
    const refreshFilesBtn = document.getElementById('refreshFilesBtn');

    let debounceTimer = null;
    let activePollInterval = null;
    let activeBlobUrl = null;

    // Fetch initial files
    loadDownloadedFiles();

    // Clipboard Paste
    pasteBtn.addEventListener('click', async () => {
        try {
            const text = await navigator.clipboard.readText();
            urlInput.value = text.trim();
            handleUrlChange();
        } catch (err) {
            urlInput.focus();
        }
    });

    // Clear input
    clearBtn.addEventListener('click', () => {
        urlInput.value = '';
        handleUrlChange();
        urlInput.focus();
    });

    // URL input typing/change
    urlInput.addEventListener('input', handleUrlChange);

    function handleUrlChange() {
        const val = urlInput.value.trim();
        clearBtn.classList.toggle('hidden', val.length === 0);
        pasteBtn.classList.toggle('hidden', val.length > 0);

        hideError();

        if (!val) {
            urlValidationMsg.className = 'validation-msg hidden';
            videoPreview.classList.add('hidden');
            return;
        }

        if (YOUTUBE_REGEX.test(val)) {
            urlValidationMsg.textContent = '✓ Valid YouTube link format';
            urlValidationMsg.className = 'validation-msg valid';
            
            // Debounce video info fetch
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(() => fetchVideoMetadata(val), 400);
        } else {
            urlValidationMsg.textContent = '✗ Invalid YouTube URL. Accepts watch, youtu.be, shorts, or music links.';
            urlValidationMsg.className = 'validation-msg invalid';
            videoPreview.classList.add('hidden');
        }
    }

    async function fetchVideoMetadata(url) {
        try {
            const res = await fetch('/api/info', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url })
            });
            if (res.ok) {
                const info = await res.json();
                previewThumbnail.src = info.thumbnail;
                previewDuration.textContent = info.duration_string || '00:00';
                previewTitle.textContent = info.title;
                previewAuthor.innerHTML = `<i class="fa-solid fa-circle-user"></i> ${info.uploader}`;
                videoPreview.classList.remove('hidden');
            }
        } catch (err) {
            console.warn('Metadata fetch skipped or failed:', err);
        }
    }

    // Convert button click
    convertBtn.addEventListener('click', async () => {
        const url = urlInput.value.trim();
        if (!YOUTUBE_REGEX.test(url)) {
            showError('Please enter a valid YouTube video or shorts URL before proceeding.');
            return;
        }

        const selectedQuality = document.querySelector('input[name="quality"]:checked')?.value || '192';

        // UI Reset
        hideError();
        resultCard.classList.add('hidden');
        audioPlayer.pause();

        // Loading state
        setConvertingState(true);
        progressPanel.classList.remove('hidden');
        updateProgress(0, 'Initializing audio extraction...', '--', '--');

        try {
            const startRes = await fetch('/api/convert', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url, quality: selectedQuality })
            });

            const data = await startRes.json();
            if (!startRes.ok) {
                throw new Error(data.error || 'Failed to start conversion.');
            }

            if (data.status === 'completed') {
                updateProgress(100, 'Conversion Complete!', 'Done', '0s');
                setConvertingState(false);
                setTimeout(() => {
                    progressPanel.classList.add('hidden');
                    showResult(data, selectedQuality);
                    loadDownloadedFiles();
                }, 300);
                return;
            }

            const jobId = data.job_id;
            pollJobProgress(jobId, selectedQuality);

        } catch (err) {
            setConvertingState(false);
            progressPanel.classList.add('hidden');
            showError(err.message);
        }
    });

    function pollJobProgress(jobId, quality) {
        if (activePollInterval) clearInterval(activePollInterval);

        activePollInterval = setInterval(async () => {
            try {
                const res = await fetch(`/api/progress/${jobId}`);
                if (!res.ok) return;

                const job = await res.json();

                if (job.status === 'starting') {
                    updateProgress(5, 'Extracting video metadata...', job.speed, job.eta);
                } else if (job.status === 'downloading') {
                    updateProgress(job.percent, `Downloading audio stream...`, job.speed, job.eta);
                } else if (job.status === 'converting') {
                    updateProgress(98, `Converting to MP3 (${quality} kbps) with FFmpeg...`, 'Finalizing', '0s');
                } else if (job.status === 'completed') {
                    clearInterval(activePollInterval);
                    updateProgress(100, 'Conversion Complete!', 'Done', '0s');
                    setConvertingState(false);
                    setTimeout(() => {
                        progressPanel.classList.add('hidden');
                        showResult(job, quality);
                        loadDownloadedFiles();
                    }, 500);
                } else if (job.status === 'error') {
                    clearInterval(activePollInterval);
                    setConvertingState(false);
                    progressPanel.classList.add('hidden');
                    showError(job.error || 'Conversion encountered an unexpected error.');
                }
            } catch (e) {
                console.error('Progress polling error:', e);
            }
        }, 500);
    }

    function updateProgress(percent, statusText, speed, eta) {
        const p = Math.min(100, Math.max(0, percent));
        progressBar.style.width = `${p}%`;
        progressPercent.textContent = `${Math.round(p)}%`;
        progressStatus.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${statusText}`;
        metricSpeed.innerHTML = `<i class="fa-solid fa-gauge-high"></i> Speed: ${speed}`;
        metricEta.innerHTML = `<i class="fa-solid fa-hourglass-half"></i> ETA: ${eta}`;
    }

    function showResult(job, quality) {
        resultTitle.textContent = job.title || job.filename;
        resultSize.innerHTML = `<i class="fa-solid fa-file-audio"></i> ${job.filesize}`;
        resultBitrate.innerHTML = `<i class="fa-solid fa-wave-square"></i> ${quality} kbps MP3`;

        if (activeBlobUrl) {
            URL.revokeObjectURL(activeBlobUrl);
            activeBlobUrl = null;
        }

        let mediaUrl = job.download_url;
        if (job.audio_base64) {
            const binary = atob(job.audio_base64);
            const bytes = new Uint8Array(binary.length);
            for (let i = 0; i < binary.length; i++) {
                bytes[i] = binary.charCodeAt(i);
            }
            const blob = new Blob([bytes], { type: 'audio/mpeg' });
            activeBlobUrl = URL.createObjectURL(blob);
            mediaUrl = activeBlobUrl;
        }

        audioSource.src = mediaUrl;
        audioPlayer.load();

        downloadLink.href = mediaUrl;
        downloadLink.setAttribute('download', job.filename);

        resultCard.classList.remove('hidden');
    }

    function setConvertingState(isConverting) {
        convertBtn.disabled = isConverting;
        btnText.classList.toggle('hidden', isConverting);
        btnSpinner.classList.toggle('hidden', !isConverting);
    }

    function showError(msg) {
        errorMessage.textContent = msg;
        errorBanner.classList.remove('hidden');
    }

    function hideError() {
        errorBanner.classList.add('hidden');
    }

    // Refresh Downloaded Files
    refreshFilesBtn.addEventListener('click', loadDownloadedFiles);

    async function loadDownloadedFiles() {
        try {
            const res = await fetch('/api/files');
            if (!res.ok) return;
            const data = await res.json();
            renderFilesList(data.files || []);
        } catch (err) {
            filesList.innerHTML = `<div class="empty-state">Could not load files list.</div>`;
        }
    }

    function renderFilesList(files) {
        if (!files.length) {
            filesList.innerHTML = `<div class="empty-state"><i class="fa-regular fa-folder-open"></i> No MP3 files in ./downloads yet. Convert your first track above!</div>`;
            return;
        }

        filesList.innerHTML = files.map(file => `
            <div class="file-item">
                <div class="file-info">
                    <div class="file-icon"><i class="fa-solid fa-file-audio"></i></div>
                    <div class="file-details">
                        <div class="file-name" title="${file.name}">${file.name}</div>
                        <div class="file-size">${file.size}</div>
                    </div>
                </div>
                <div class="file-actions">
                    <a href="${file.url}" class="btn-icon" download title="Download MP3">
                        <i class="fa-solid fa-download"></i>
                    </a>
                </div>
            </div>
        `).join('');
    }

    // Copy CLI snippets
    document.querySelectorAll('.copy-code-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const code = btn.getAttribute('data-copy');
            navigator.clipboard.writeText(code).then(() => {
                const originalHtml = btn.innerHTML;
                btn.innerHTML = '<i class="fa-solid fa-check" style="color:#10b981;"></i>';
                setTimeout(() => { btn.innerHTML = originalHtml; }, 2000);
            });
        });
    });
});
