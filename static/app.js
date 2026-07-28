import { auth, onAuthStateChanged, signOut } from "/static/js/firebase-config.js";

const state = {
    docId: null,
    selectedPid: null,
    structure: null,
    viewMode: 'onlyoffice',
    startMethod: null, // 'upload' or 'none'
    selectedTone: 'Professional'
};

function updateUrl(docId) {
    if (!docId) return;
    const url = new URL(window.location);
    url.searchParams.set('doc_id', docId);
    window.history.pushState({}, '', url);
}

async function getAuthHeader() {
    const user = auth.currentUser;
    if (user) {
        const token = await user.getIdToken();
        return {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
        };
    }
    return { 'Content-Type': 'application/json' };
}

// Global Auth Observer
onAuthStateChanged(auth, async (user) => {
    if (user) {
        console.log("Editor Authenticated:", user.email);
        initEditorPage();
    } else {
        window.location.href = "/";
    }
});

const UI = {
    // Flow Containers
    createFlow: document.getElementById('create-flow-container'),
    appMain: document.getElementById('app-main'),
    loadingOverlay: document.getElementById('loading-overlay'),

    // Step 1: Selector
    cardUpload: document.getElementById('card-upload-template'),
    cardNoTemplate: document.getElementById('card-no-template'),
    fileInput: document.getElementById('file-upload-input'),
    uploadIndicator: document.getElementById('upload-success-indicator'),
    uploadedFilename: document.getElementById('uploaded-filename'),
    btnReplaceFile: document.getElementById('btn-replace-file'),

    // Step 2: Form
    detailsSection: document.getElementById('details-section'),
    inputTopic: document.getElementById('report-topic'),
    inputType: document.getElementById('report-type'),
    inputIndustry: document.getElementById('report-industry'),
    inputLength: document.getElementById('report-length'),
    toneButtons: document.querySelectorAll('.segment-btn'),
    toggleAdvanced: document.getElementById('toggle-advanced'),
    advancedContent: document.getElementById('advanced-content'),
    checkExec: document.getElementById('include-exec'),
    checkToc: document.getElementById('include-toc'),
    inputCitation: document.getElementById('citation-style'),

    // CTA
    btnGenerateMain: document.getElementById('btn-generate-main'),
    btnBack: document.getElementById('btn-back-to-step1'),

    // Editor Components
    canvas: document.getElementById('editor-canvas'),
    chatMessages: document.getElementById('chat-messages'),
    chatInput: document.getElementById('chat-input'),
    btnSend: document.getElementById('btn-send'),
    statusLog: document.getElementById('status-log'),
    suggestionContainer: document.getElementById('suggestion-container'),
    reportTitle: document.getElementById('report-title-display'),
    selectionIndicator: document.getElementById('selection-indicator'),
    btnClearSelection: document.getElementById('btn-clear-selection'),

    // Workspace Containers
    paperView: document.getElementById('paper-view'),
    fullView: document.getElementById('full-view'),

    // View Controls
    ooContainer: document.getElementById('oo-container'),
    statusBadge: document.getElementById('report-status-badge'),
    btnToggleCopilot: document.getElementById('btn-toggle-copilot'),
    sidebar: document.querySelector('.sidebar.prompt-panel')
};

async function updateCreditDisplay() {
    // UI elements removed per user request. 
    // We only keep the 402 error handling in fetch calls.
}

function initEditorPage() {
    // Only run this once UI is ready
    if (!UI.createFlow) return;

    updateCreditDisplay();
    setupFlowHandlers();
    setupEditorHandlers();

    // Check for existing doc in URL
    const params = new URLSearchParams(window.location.search);
    const docId = params.get('doc_id');
    if (docId) {
        resumeDocument(docId);
    }
}

function setupFlowHandlers() {
    if (UI.cardUpload) {
        UI.cardUpload.onclick = (e) => {
            if (e.target === UI.btnReplaceFile) return;
            state.startMethod = 'upload';
            UI.cardUpload.classList.add('selected');
            UI.cardNoTemplate.classList.remove('selected');
            if (!UI.fileInput.files.length) UI.fileInput.click();
            showStep2();
            validateForm();
        };
    }

    if (UI.cardNoTemplate) {
        UI.cardNoTemplate.onclick = () => {
            state.startMethod = 'none';
            UI.cardNoTemplate.classList.add('selected');
            UI.cardUpload.classList.remove('selected');
            showStep2();
            validateForm();
        };
    }

    if (UI.fileInput) {
        UI.fileInput.onchange = () => {
            const file = UI.fileInput.files[0];
            if (file) {
                UI.uploadedFilename.innerText = file.name;
                UI.uploadIndicator.style.display = 'flex';
                const btnCard = UI.cardUpload.querySelector('.btn-card');
                if (btnCard) btnCard.style.display = 'none';
            }
            validateForm();
        };
    }

    if (UI.btnReplaceFile) UI.btnReplaceFile.onclick = () => UI.fileInput.click();

    if (UI.toggleAdvanced) {
        UI.toggleAdvanced.onclick = () => {
            const isHidden = UI.advancedContent.style.display === 'none' || !UI.advancedContent.style.display;
            UI.advancedContent.style.display = isHidden ? 'block' : 'none';
            UI.toggleAdvanced.querySelector('span').innerText = isHidden ? 'Hide advanced settings' : 'Show advanced settings';
        };
    }

    UI.toneButtons.forEach(btn => {
        btn.onclick = () => {
            UI.toneButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            state.selectedTone = btn.dataset.value;
        };
    });

    UI.inputTopic && (UI.inputTopic.oninput = validateForm);
    UI.inputType && (UI.inputType.onchange = validateForm);
    UI.checkExec && (UI.checkExec.onchange = validateForm);
    UI.checkToc && (UI.checkToc.onchange = validateForm);

    if (UI.btnBack) {
        UI.btnBack.onclick = () => {
            UI.detailsSection.classList.remove('visible');
            UI.cardUpload.classList.remove('selected');
            UI.cardNoTemplate.classList.remove('selected');
            state.startMethod = null;
            window.scrollTo({ top: 0, behavior: 'smooth' });
        };
    }

    if (UI.btnGenerateMain) {
        UI.btnGenerateMain.onclick = handleGenerate;
    }
}

function showStep2() {
    UI.detailsSection.classList.add('visible');
    UI.detailsSection.scrollIntoView({ behavior: 'smooth' });
}

function validateForm() {
    const topic = UI.inputTopic.value.trim();
    const type = UI.inputType.value;
    const isUploadValid = state.startMethod === 'upload' ? UI.fileInput.files.length > 0 : true;
    UI.btnGenerateMain.disabled = !(topic && type && isUploadValid);
}

async function handleGenerate() {
    const topic = UI.inputTopic.value.trim();
    const type = UI.inputType.value;

    showLoading("Preparing your workspace...");
    console.log("DEBUG: handleGenerate started");
    try {
        const headers = await getAuthHeader();
        console.log("DEBUG: Auth headers obtained", !!headers.Authorization);
        let res;

        if (state.startMethod === 'upload') {
            const fd = new FormData();
            fd.append('file', UI.fileInput.files[0]);
            fd.append('topic', topic);
            fd.append('report_type', type);
            fd.append('industry', UI.inputIndustry.value);
            fd.append('tone', state.selectedTone);
            fd.append('length', UI.inputLength.value);
            fd.append('include_exec', UI.checkExec.checked);
            fd.append('include_toc', UI.checkToc.checked);
            fd.append('citation_style', UI.inputCitation.value);

            // Fetch with multipart doesn't need Content-Type header manually
            const uploadHeaders = { ...headers };
            delete uploadHeaders['Content-Type'];

            res = await fetch('/doc/upload', {
                method: 'POST',
                headers: uploadHeaders,
                body: fd
            });
        } else {
            res = await fetch('/doc/create', {
                method: 'POST',
                headers: headers,
                body: JSON.stringify({
                    topic,
                    report_type: type,
                    industry: UI.inputIndustry.value,
                    tone: state.selectedTone,
                    length: UI.inputLength.value,
                    include_exec: UI.checkExec.checked,
                    include_toc: UI.checkToc.checked,
                    citation_style: UI.inputCitation.value,
                    doc_id: state.docId
                })
            });
        }
        console.log("DEBUG: Fetch completed. Status:", res.status);
        const data = await res.json();
        if (res.ok) {
            if (data.status === 'reference_loaded') {
                hideLoading();
                alert("✨ Style Reference Loaded: I have analyzed your PDF and will now mimic its formatting and tone for this report.");
                // For PDF references, we still need to create the actual document structure
                // We'll call /doc/create internally or just let the user know we're ready
                state.docId = data.document_id;
                UI.uploadIndicator.style.background = "#ECFDF5";
                UI.uploadedFilename.innerText = "Reference: " + UI.fileInput.files[0].name;
                return;
            }

            state.docId = data.document_id;
            updateUrl(data.document_id);
            UI.reportTitle.innerText = topic;
            enterEditorMode();
            setView('onlyoffice'); 
            renderStructure(data.structure);

            // Trigger the background generation
            const len = UI.inputLength.value || 'full';
            const instruction = `Generate a comprehensive full report on ${topic}. Length: ${len}. Type: ${type || 'report'}`;
            await sendEditRequest(instruction);

        } else {
            hideLoading();
            if (res.status === 402) {
                alert("⚠️ Credits Exhausted: Generating a full report costs 10 credits. Please wait for a reload or check your balance.");
            } else {
                alert(data.error || "Failed to start project");
            }
        }
        updateCreditDisplay();
    } catch (err) {
        console.error(err);
        hideLoading();
    }
}

async function resumeDocument(docId) {
    state.docId = docId;
    UI.createFlow.style.display = 'none';
    UI.appMain.style.display = 'flex';
    document.body.classList.remove('create-page');

    try {
        const headers = await getAuthHeader();
        const res = await fetch(`/doc/${docId}/structure`, { headers });
        const data = await res.json();
        if (res.ok) {
            state.structure = data;
            UI.reportTitle.innerText = data.metadata?.topic || "Report";
            renderStructure(data);
            setView('onlyoffice');

            // Check if still generating
            const statusRes = await fetch(`/doc/${docId}/job_status`, { headers });
            const statusData = await statusRes.json();
            if (statusData.state === 'processing') {
                appendMessage(`Drafting your ${data.metadata?.report_type || 'report'}... (this may take up to a minute)`, 'ai');
                updateReportStatus('generating', 'Building...');
                // Extract job_id from 202 response and pass it to the poller
            const jobId = data.job_id || null;
            pollJobStatus(jobId);
            }
        }
    } catch (err) {
        console.error("Failed to resume", err);
    }
}

// --- Editor Logic ---

function setupEditorHandlers() {
    UI.btnSend.onclick = () => {
        const text = UI.chatInput.value.trim();
        if (!text) return;
        appendMessage(text, 'user');
        UI.chatInput.value = '';
        sendEditRequest(text);
    };

    UI.chatInput.onkeydown = (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            UI.btnSend.click();
        }
    };

    if (UI.btnToggleCopilot && UI.sidebar) {
        UI.btnToggleCopilot.onclick = () => {
            const isCollapsed = UI.sidebar.classList.toggle('collapsed');
            UI.btnToggleCopilot.classList.toggle('active', !isCollapsed);
        };
    }

    if (UI.btnClearSelection) UI.btnClearSelection.onclick = clearSelection;
}

async function sendEditRequest(instruction) {
    setChatLoading(true);
    updateReportStatus('generating', 'Generating...');

    try {
        const headers = await getAuthHeader();
        const res = await fetch(`/doc/${state.docId}/edit`, {
            method: 'POST',
            headers: headers,
            body: JSON.stringify({
                instruction: instruction,
                context: state.selectedPid
            })
        });

        // Handle 429: server thread pool is full
        if (res.status === 429) {
            setChatLoading(false);
            appendMessage('⚠️ The server is busy generating other reports. Please try again in a minute.', 'ai-error');
            updateReportStatus('warning', 'Server Busy');
            return;
        }

        const data = await res.json();

        if (res.status === 202) {
            appendMessage("Large report detected. Generating in background...", "ai");
            // Pass the job_id so pollJobStatus can query the right Redis key
            const jobId = data.job_id || null;
            pollJobStatus(jobId);
            return;
        }

        setChatLoading(false);
        if (res.ok) {
            if (data.status === 'clarification_needed') {
                appendMessage(data.question, 'ai');
                updateReportStatus('ready', 'Awaiting info');
                return;
            }
            handleEditSuccess(data);
        } else {
            if (res.status === 402) {
                appendMessage("⚠️ Credits Exhausted: AI edits require 2 credits.", "ai-error");
            } else {
                appendMessage(`⚠️ AI Error: ${data.message || data.error}`, 'ai-error');
            }
            updateReportStatus('warning', 'Error');
        }
        updateCreditDisplay();
    } catch (err) {
        setChatLoading(false);
        updateReportStatus('warning', 'Connection error');
    }
}

async function pollJobStatus(jobId) {
    // ── Show the progress bar UI ─────────────────────────────────────────────
    const progressContainer = document.getElementById('generation-progress');
    const progressBar       = document.getElementById('generation-progress-bar');
    const progressLabel     = document.getElementById('generation-progress-label');

    if (progressContainer) progressContainer.style.display = 'block';
    if (progressBar)       { progressBar.style.width = '0%'; progressBar.textContent = '0%'; }
    if (progressLabel)     progressLabel.textContent = 'Planning outline...';

    const jobQuery = jobId ? `?job_id=${encodeURIComponent(jobId)}` : '';

    const interval = setInterval(async () => {
        try {
            const headers = await getAuthHeader();
            const res = await fetch(`/doc/${state.docId}/job_status${jobQuery}`, { headers });
            const status = await res.json();

            if (status.state === 'processing') {
                // ── Update progress bar ──────────────────────────────────────
                const current = status.current || 0;
                const total   = status.total   || 0;
                const section = status.section || 'Working...';

                if (total > 0) {
                    const pct = Math.round((current / total) * 100);
                    if (progressBar) {
                        progressBar.style.width  = `${pct}%`;
                        progressBar.textContent  = `${pct}%`;
                    }
                    if (progressLabel) {
                        progressLabel.textContent =
                            `Writing section ${current} of ${total}: "${section}"`;
                    }
                } else {
                    if (progressLabel) progressLabel.textContent = section;
                }

            } else if (status.state === 'completed') {
                clearInterval(interval);
                // Fill bar to 100% before hiding
                if (progressBar)   { progressBar.style.width = '100%'; progressBar.textContent = '100%'; }
                if (progressLabel) progressLabel.textContent = '✅ Report ready!';
                setTimeout(() => {
                    if (progressContainer) progressContainer.style.display = 'none';
                }, 2000);
                setChatLoading(false);
                handleEditSuccess(status.result);

            } else if (status.state === 'stuck') {
                clearInterval(interval);
                if (progressContainer) progressContainer.style.display = 'none';
                setChatLoading(false);
                appendMessage(
                    `⏱️ Generation seems to have stalled (${Math.round((status.elapsed_seconds || 0) / 60)} min). ` +
                    `This can happen after a server restart. Please try generating again.`,
                    'ai-error'
                );
                updateReportStatus('warning', 'Stalled');

            } else if (status.state === 'error') {
                clearInterval(interval);
                if (progressContainer) progressContainer.style.display = 'none';
                setChatLoading(false);
                appendMessage(`⚠️ Error: ${status.message}`, 'ai-error');
                updateReportStatus('warning', 'Error');

            }
        } catch (err) {
            console.error("Polling error", err);
        }
    }, 2500);
}



async function handleEditSuccess(data) {
    const headers = await getAuthHeader();
    const structRes = await fetch(`/doc/${state.docId}/structure`, { headers });
    const newStruct = await structRes.json();
    renderStructure(newStruct);
    appendMessage("Draft updated.", 'ai');
    updateReportStatus('ready', 'Report Ready');
    loadOnlyOffice();
    renderSuggestions(data.suggestions);
}

function renderStructure(structure) {
    state.structure = structure;
    UI.canvas.innerHTML = '';
    structure.sections.forEach(sec => {
        sec.paragraphs.forEach(p => {
            const el = document.createElement('div');
            el.className = `doc-p doc-type-${p.type || 'text'}`;
            el.dataset.id = p.id;

            if (p.mermaid_asset) {
                el.innerHTML = `<div class="mermaid-wrap"><img src="/doc/${state.docId}/${p.mermaid_asset}" class="mermaid-img"></div>`;
            } else {
                el.innerText = p.text;
            }

            el.onclick = () => selectParagraph(p.id);
            UI.canvas.appendChild(el);
        });
    });
}

function selectParagraph(pid) {
    state.selectedPid = pid;
    document.querySelectorAll('.doc-p').forEach(el => el.classList.remove('selected'));
    const el = document.querySelector(`.doc-p[data-id="${pid}"]`);
    if (el) {
        el.classList.add('selected');
        UI.selectionIndicator.style.display = 'flex';
    }
}

function clearSelection() {
    state.selectedPid = null;
    document.querySelectorAll('.doc-p').forEach(el => el.classList.remove('selected'));
    UI.selectionIndicator.style.display = 'none';
}

function setChatLoading(isLoading) {
    UI.btnSend.disabled = isLoading;
    UI.chatInput.disabled = isLoading;
    if (isLoading && !UI.chatMessages.querySelector('.ai-loading-message')) {
        appendMessage("Thinking...", "ai-loading");
    } else if (!isLoading) {
        UI.chatMessages.querySelectorAll('.ai-loading-message').forEach(l => l.remove());
    }
}

function setView(mode) {
    state.viewMode = mode;
    UI.paperView.style.display = 'none';
    UI.fullView.style.display = 'block';
    UI.ooContainer.style.display = 'block';
    loadOnlyOffice();
}

async function loadOnlyOffice() {
    if (!state.docId) return;
    if (typeof DocsAPI === 'undefined') {
        const headers = await getAuthHeader();
        const res = await fetch('/config', { headers });
        const config = await res.json();
        const script = document.createElement('script');
        script.src = config.onlyoffice_api_url;
        script.onload = () => initEditor();
        document.head.appendChild(script);
    } else initEditor();
}

async function initEditor() {
    const headers = await getAuthHeader();
    fetch(`/doc/${state.docId}/onlyoffice/config`, { headers })
        .then(res => res.json())
        .then(config => {
            const displayTitle = config.document.title.replace('.docx', '');
            const titleEl = document.getElementById('report-title-display');
            if (titleEl) titleEl.textContent = displayTitle;

            UI.ooContainer.innerHTML = '<div id="oo-placeholder"></div>';
            new DocsAPI.DocEditor("oo-placeholder", config);
        });
}

function appendMessage(text, role) {
    const msg = document.createElement('div');
    msg.className = `message ${role}-message`;
    msg.innerText = text;
    if (UI.chatMessages) {
        UI.chatMessages.appendChild(msg);
        UI.chatMessages.scrollTop = UI.chatMessages.scrollHeight;
    }
}

function updateReportStatus(mode, text) {
    if (!UI.statusBadge) return;
    UI.statusBadge.className = `report-status-badge ${mode}`;
    const textEl = UI.statusBadge.querySelector('.status-text');
    if (textEl) textEl.textContent = text;
}

function showLoading(text) {
    UI.loadingOverlay.style.display = 'flex';
    document.getElementById('loading-text').innerText = text;
}

function hideLoading() {
    UI.loadingOverlay.style.display = 'none';
}

function enterEditorMode() {
    UI.createFlow.style.display = 'none';
    UI.appMain.style.display = 'flex';
    document.body.classList.remove('create-page');
    hideLoading();
}

function renderSuggestions(suggestions) {
    UI.suggestionContainer.innerHTML = '';
    const list = suggestions || ["Add a conclusion", "Improve vocabulary", "Expand on key points"];
    list.forEach(text => {
        const chip = document.createElement('div');
        chip.className = 'chip';
        chip.innerText = text;
        chip.onclick = () => {
            appendMessage(text, 'user');
            sendEditRequest(text);
        };
        UI.suggestionContainer.appendChild(chip);
    });
}
