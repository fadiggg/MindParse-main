/* ═══════════════════════════════════════════════
   智析 — 应用交互逻辑
   ═══════════════════════════════════════════════ */

const API = window.location.origin;

let chatHistory = [];
let currentGuideStep = 0;
const GUIDE_TOTAL = 2;
let allNotes = [];

// ─── 配置 marked.js ──────────────────────────
marked.setOptions({
    highlight: function (code, lang) {
        if (lang && hljs.getLanguage(lang)) {
            return hljs.highlight(code, { language: lang }).value;
        }
        return hljs.highlightAuto(code).value;
    },
    breaks: true,
    gfm: true,
});

// ═══════════════════════════════════════════════
// 导航切换
// ═══════════════════════════════════════════════
document.querySelectorAll('.nav-btn[data-panel]').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.nav-btn[data-panel]').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');

        const panelId = btn.dataset.panel;
        document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
        document.getElementById(`panel-${panelId}`).classList.add('active');

        if (panelId === 'store') loadDocsMini();
    });
});

// ═══════════════════════════════════════════════
// 内容存储（后台异步处理，不阻塞 UI）
// ═══════════════════════════════════════════════
let _refreshTimer = null;

function startAutoRefresh() {
    // 定时刷新文档列表，等待后台处理完成
    if (_refreshTimer) clearInterval(_refreshTimer);
    const prevCount = allNotes.length;
    let elapsed = 0;
    _refreshTimer = setInterval(async () => {
        elapsed += 5;
        await loadDocsMini();
        if (allNotes.length > prevCount) {
            showToast('📝 新文档处理完成！', 'success');
            clearInterval(_refreshTimer);
            _refreshTimer = null;
        }
        if (elapsed >= 120) { // 最长轮询 2 分钟
            clearInterval(_refreshTimer);
            _refreshTimer = null;
        }
    }, 5000);
}

async function storeContent() {
    const input = document.getElementById('storeInput').value.trim();
    if (!input) return showToast('请输入内容或 URL', 'error');

    try {
        const res = await fetch(`${API}/api/content/store`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ input_message: input }),
        });
        const data = await res.json();

        if (data.success) {
            showToast('✅ 已提交，后台处理中…', 'success');
            document.getElementById('storeInput').value = '';
            startAutoRefresh();
        } else {
            showToast(data.message || '提交失败', 'error');
        }
    } catch (e) {
        showToast('请求失败：' + e.message, 'error');
    }
}

// ─── PDF 上传 ─────────────────────────────────
const uploadZone = document.getElementById('uploadZone');
const pdfFileInput = document.getElementById('pdfFile');
const selectedFileEl = document.getElementById('selectedFile');
const fileNameEl = document.getElementById('fileName');
const uploadBtn = document.getElementById('uploadBtn');
let selectedPdfFile = null;

uploadZone.addEventListener('click', () => pdfFileInput.click());
uploadZone.addEventListener('dragover', e => { e.preventDefault(); uploadZone.classList.add('dragover'); });
uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('dragover'));
uploadZone.addEventListener('drop', e => {
    e.preventDefault();
    uploadZone.classList.remove('dragover');
    const file = e.dataTransfer.files[0];
    if (file && file.name.toLowerCase().endsWith('.pdf')) selectPdfFile(file);
    else showToast('仅支持 PDF 格式', 'error');
});
pdfFileInput.addEventListener('change', () => { if (pdfFileInput.files[0]) selectPdfFile(pdfFileInput.files[0]); });
document.getElementById('removeFile').addEventListener('click', () => {
    selectedPdfFile = null; pdfFileInput.value = '';
    selectedFileEl.classList.add('hidden');
    uploadZone.classList.remove('hidden');
    uploadBtn.disabled = true;
});

function selectPdfFile(file) {
    selectedPdfFile = file;
    fileNameEl.textContent = file.name;
    selectedFileEl.classList.remove('hidden');
    uploadZone.classList.add('hidden');
    uploadBtn.disabled = false;
}

async function uploadPdf() {
    if (!selectedPdfFile) return showToast('请先选择 PDF 文件', 'error');
    const formData = new FormData();
    formData.append('file', selectedPdfFile);
    try {
        const res = await fetch(`${API}/api/content/upload`, { method: 'POST', body: formData });
        const data = await res.json();
        if (data.success) {
            showToast('✅ PDF 已提交，后台处理中…', 'success');
            document.getElementById('removeFile').click();
            startAutoRefresh();
        } else {
            showToast(data.message || 'PDF 提交失败', 'error');
        }
    } catch (e) { showToast('请求失败：' + e.message, 'error'); }
}

function showResultToast(data) {
    const el = document.getElementById('storeResult');
    el.classList.remove('hidden');
    document.getElementById('resultMsg').textContent = `${data.summary || '已存储'} — ${data.source || ''}`;
    const tagsEl = document.getElementById('resultTags');
    tagsEl.innerHTML = '';
    (data.subjects || []).forEach(s => {
        const t = document.createElement('span'); t.className = 'tag'; t.textContent = s; tagsEl.appendChild(t);
    });
    setTimeout(() => el.classList.add('hidden'), 5000);
}

// ─── 文档列表（迷你） ──────────────────────
async function loadDocsMini() {
    const container = document.getElementById('docsListMini');
    try {
        const res = await fetch(`${API}/api/notes`);
        const data = await res.json();
        allNotes = data.notes || [];
        if (allNotes.length > 0) {
            container.innerHTML = allNotes.map((n, i) => `
                <div class="doc-item" data-idx="${i}" onclick="previewDoc(${i})">
                    <div class="doc-item-title">${esc(n.summary || '未命名')}</div>
                    <div class="doc-item-meta">${formatTime(n.created_at)}</div>
                </div>
            `).join('');
        } else {
            container.innerHTML = '<div class="empty-hint"><p style="font-size:0.78rem">暂无文档</p></div>';
        }
    } catch (e) {
        container.innerHTML = '<div class="empty-hint"><p style="font-size:0.78rem">加载失败</p></div>';
    }
}

function previewDoc(idx) {
    const note = allNotes[idx];
    if (!note) return;
    document.querySelectorAll('.doc-item').forEach(d => d.classList.remove('active'));
    const active = document.querySelector(`.doc-item[data-idx="${idx}"]`);
    if (active) active.classList.add('active');

    const body = document.getElementById('previewBody');
    const tags = (note.subjects || '').split(',').filter(s => s.trim()).map(s => `<span class="tag">${esc(s.trim())}</span>`).join('');

    // 使用 marked.js 渲染 Markdown 内容
    const renderedContent = marked.parse(note.content || '暂无内容');

    body.innerHTML = `
        <div style="margin-bottom:12px;display:flex;gap:6px;flex-wrap:wrap;align-items:center">
            ${tags}
            <span style="font-size:0.72rem;color:var(--gray-4);margin-left:4px">📎 ${esc(note.source || '')}</span>
        </div>
        <div class="markdown-body">${renderedContent}</div>
    `;
}

// ═══════════════════════════════════════════════
// AI 对话
// ═══════════════════════════════════════════════
function handleChatKey(e) { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendChat(); } }

async function sendChat() {
    const input = document.getElementById('chatInput');
    const msg = input.value.trim();
    if (!msg) return;

    const sendBtn = document.getElementById('chatSendBtn');
    sendBtn.disabled = true;
    input.value = '';

    const welcome = document.querySelector('.chat-welcome');
    if (welcome) welcome.remove();

    appendMsg('user', msg);
    chatHistory.push({ role: 'user', content: msg });

    const assistantEl = appendMsg('assistant', '');
    const bubble = assistantEl.querySelector('.msg-bubble');
    bubble.innerHTML = '<span class="typing-cursor"></span>';

    try {
        const res = await fetch(`${API}/api/chat/stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: msg, history: chatHistory.slice(0, -1) }),
        });
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let full = '', buf = '';

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            buf += decoder.decode(value, { stream: true });
            const lines = buf.split('\n'); buf = lines.pop();
            for (const line of lines) {
                if (line.startsWith('data:')) {
                    const j = line.slice(5).trim();
                    if (!j || j === '{}') continue;
                    try { const p = JSON.parse(j); if (p.content) { full += p.content; bubble.innerHTML = marked.parse(full); scrollChat(); } } catch { }
                }
            }
        }

        if (!full) {
            const nr = await fetch(`${API}/api/chat`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: msg, history: chatHistory.slice(0, -1) }) });
            const nd = await nr.json(); full = nd.reply || '暂时无法回答。'; bubble.innerHTML = marked.parse(full);
        }
        // 最终渲染完整 Markdown
        bubble.innerHTML = marked.parse(full);
        bubble.classList.add('markdown-body');
        chatHistory.push({ role: 'assistant', content: full });
    } catch { bubble.textContent = '请求失败，请检查服务。'; }

    sendBtn.disabled = false;
    scrollChat();
}

function appendMsg(role, content) {
    const c = document.getElementById('chatMessages');
    const el = document.createElement('div'); el.className = `msg ${role}`;
    const rendered = role === 'assistant' && content ? marked.parse(content) : esc(content);
    const mdClass = role === 'assistant' ? ' markdown-body' : '';
    el.innerHTML = `<div class="msg-avatar">${role === 'user' ? '👤' : '🤖'}</div><div class="msg-bubble${mdClass}">${rendered}</div>`;
    c.appendChild(el); scrollChat(); return el;
}

function scrollChat() { const c = document.getElementById('chatMessages'); c.scrollTop = c.scrollHeight; }

// ═══════════════════════════════════════════════
// 操作指南
// ═══════════════════════════════════════════════
document.getElementById('openGuide').addEventListener('click', () => {
    currentGuideStep = 0; updateGuide();
    document.getElementById('guideModal').classList.remove('hidden');
});

function closeGuide() { document.getElementById('guideModal').classList.add('hidden'); }

function guideNav(dir) {
    currentGuideStep = Math.max(0, Math.min(GUIDE_TOTAL - 1, currentGuideStep + dir));
    updateGuide();
}

function updateGuide() {
    document.querySelectorAll('.guide-step').forEach(s => s.classList.remove('active'));
    const a = document.querySelector(`.guide-step[data-step="${currentGuideStep}"]`);
    if (a) a.classList.add('active');

    document.getElementById('guidePrev').disabled = currentGuideStep === 0;
    const next = document.getElementById('guideNext');
    if (currentGuideStep === GUIDE_TOTAL - 1) { next.textContent = '开始使用 ✨'; next.onclick = closeGuide; }
    else { next.textContent = '下一步 →'; next.onclick = () => guideNav(1); }

    const dots = document.getElementById('guideDots'); dots.innerHTML = '';
    for (let i = 0; i < GUIDE_TOTAL; i++) {
        const d = document.createElement('div');
        d.className = `guide-dot ${i === currentGuideStep ? 'active' : ''}`;
        dots.appendChild(d);
    }
}

// ═══════════════════════════════════════════════
// 通用
// ═══════════════════════════════════════════════
function showLoading(t = '处理中...') { document.getElementById('loadingText').textContent = t; document.getElementById('loadingOverlay').classList.remove('hidden'); }
function hideLoading() { document.getElementById('loadingOverlay').classList.add('hidden'); }

function showToast(msg, type = 'info') {
    const c = document.getElementById('toastContainer');
    const t = document.createElement('div'); t.className = `toast ${type}`; t.textContent = msg;
    c.appendChild(t); setTimeout(() => t.remove(), 3100);
}

function esc(s) { if (!s) return ''; const d = document.createElement('div'); d.textContent = s; return d.innerHTML; }

function formatTime(iso) {
    if (!iso) return '';
    try { return new Date(iso).toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }); }
    catch { return iso; }
}

// ─── 服务状态 ──────────────────────────────
async function checkServer() {
    const el = document.getElementById('serverStatus');
    const label = el.querySelector('.status-label');
    try {
        const r = await fetch(`${API}/health`, { signal: AbortSignal.timeout(3000) });
        if (r.ok) { el.className = 'server-status online'; if (label) label.textContent = '在线'; }
        else { el.className = 'server-status offline'; if (label) label.textContent = '异常'; }
    } catch { el.className = 'server-status offline'; if (label) label.textContent = '离线'; }
}
checkServer(); setInterval(checkServer, 15000);

// ─── 弹窗关闭 ─────────────────────────────
document.querySelectorAll('.modal-overlay').forEach(o => {
    o.addEventListener('click', e => { if (e.target === o) o.classList.add('hidden'); });
});

// ─── 初始化 ──────────────────────────────
loadDocsMini();
if (!localStorage.getItem('guideShown3')) {
    setTimeout(() => { document.getElementById('openGuide').click(); localStorage.setItem('guideShown3', '1'); }, 600);
}
