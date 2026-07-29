const uiState = {
  config: null,
  sessionId: null,
  transcriptId: null,
  selectedRun: null,
  runs: [],
  busy: false,
  timelineEventCount: 0,
};

const $ = (id) => document.getElementById(id);
const timeline = $('timeline');
const chatMessages = $('chatMessages');
const runList = $('runList');

function html(value) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;',
  })[char]);
}

function safeHttpUrl(value) {
  try {
    const url = new URL(String(value));
    return ['http:', 'https:'].includes(url.protocol) ? url.href : null;
  } catch {
    return null;
  }
}

function formatInline(value) {
  const source = String(value ?? '');
  const linkPattern = /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|(https?:\/\/[^\s<>"']+)/gi;
  let output = '';
  let cursor = 0;

  for (const match of source.matchAll(linkPattern)) {
    output += html(source.slice(cursor, match.index));

    const markdownLabel = match[1];
    const originalUrl = match[2] || match[3];
    const cleanUrl = markdownLabel ? originalUrl : originalUrl.replace(/[),.;!?]+$/, '');
    const trailing = originalUrl.slice(cleanUrl.length);
    const safeUrl = safeHttpUrl(cleanUrl);

    if (safeUrl) {
      output += `<a href="${html(safeUrl)}" target="_blank" rel="noopener noreferrer">${html(markdownLabel || cleanUrl)}</a>${html(trailing)}`;
    } else {
      output += html(match[0]);
    }
    cursor = match.index + match[0].length;
  }

  output += html(source.slice(cursor));
  return output
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>');
}

function richText(value) {
  const source = String(value ?? '').replace(/\r\n?/g, '\n').trim();
  if (!source) return '';

  const blocks = source.split(/\n\s*\n/);
  const listItemPattern = /^\s*(?:[-*\u2022]|\d+[.)])\s+(.+)$/;
  let output = '';
  let listOpen = false;

  const closeList = () => {
    if (!listOpen) return;
    output += '</ul>';
    listOpen = false;
  };

  for (const block of blocks) {
    const lines = block.split('\n');
    const beginsWithListItem = listItemPattern.test(lines[0]);

    if (!beginsWithListItem) {
      closeList();
      output += `<p>${formatInline(block).replace(/\n/g, '<br>')}</p>`;
      continue;
    }

    if (!listOpen) {
      output += '<ul>';
      listOpen = true;
    }

    let item = '';
    for (const line of lines) {
      const match = line.match(listItemPattern);
      if (match) {
        if (item) output += `<li>${formatInline(item).replace(/\n/g, '<br>')}</li>`;
        item = match[1];
      } else if (item) {
        item += `\n${line.trim()}`;
      }
    }
    if (item) output += `<li>${formatInline(item).replace(/\n/g, '<br>')}</li>`;
  }

  closeList();
  return output;
}

function collectArticles(turn) {
  const articles = [];
  const seenUrls = new Set();

  for (const round of turn?.rounds || []) {
    for (const event of round.tool_results || []) {
      const items = Array.isArray(event?.result?.items) ? event.result.items : [];
      for (const item of items) {
        const url = safeHttpUrl(item?.url || item?.link);
        if (!url || seenUrls.has(url)) continue;
        seenUrls.add(url);
        articles.push({
          title: item.title || url,
          url,
          source: item.source || item.publisher || '',
          publishedAt: item.published_at || item.published || item.date || '',
          score: item.score,
          summary: item.summary || item.snippet || item.description || '',
        });
      }
    }
  }
  return articles;
}

function articleCards(articles) {
  return `<div class="article-list">${articles.map((article) => {
    const metadata = [];
    if (article.source) metadata.push(`<span>Source: ${html(article.source)}</span>`);
    if (article.publishedAt) metadata.push(`<span>Published: ${html(article.publishedAt)}</span>`);
    if (article.score !== undefined && article.score !== null) {
      const numericScore = Number(article.score);
      metadata.push(`<span>Score: ${html(Number.isFinite(numericScore) ? numericScore.toFixed(3) : article.score)}</span>`);
    }
    return `
      <article class="article-card">
        <a class="article-title" href="${html(article.url)}" target="_blank" rel="noopener noreferrer">
          ${html(article.title)} <span aria-hidden="true">↗</span>
        </a>
        ${metadata.length ? `<div class="article-meta">${metadata.join('')}</div>` : ''}
        ${article.summary ? `<p class="article-summary">${html(article.summary)}</p>` : ''}
      </article>`;
  }).join('')}</div>`;
}

function pretty(value) {
  return JSON.stringify(value ?? null, null, 2);
}

function clock(isoValue) {
  const date = isoValue ? new Date(isoValue) : new Date();
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleTimeString('vi-VN', { hour12: false });
}

function resetTimeline() {
  timeline.innerHTML = `
    <div class="absolute left-[7px] top-1 bottom-1 w-px bg-gradient-to-b from-lilac-300 via-lilac-200 to-transparent"></div>
    <div id="timelineEmptyState" class="ml-[-20px] rounded-2xl border border-dashed border-lilac-200 bg-white/45 px-3 py-7 text-center">
      <i data-lucide="wrench" class="w-6 h-6 text-lilac-400 mx-auto mb-2"></i>
      <p class="text-[11px] font-semibold text-navy-dark">Chưa sử dụng tool</p>
    </div>`;
  chatMessages.innerHTML = `
    <div id="chatEmptyState" class="rounded-2xl border border-dashed border-lilac-200 bg-white/45 px-4 py-8 text-center">
      <i data-lucide="message-circle" class="w-7 h-7 text-lilac-400 mx-auto mb-2"></i>
      <p class="text-[12px] font-semibold text-navy-dark">Chưa có tin nhắn</p>
      <p class="text-[10.5px] text-navy-muted mt-1">Nhập câu hỏi ở thanh chat bên dưới để bắt đầu.</p>
    </div>`;
  uiState.timelineEventCount = 0;
  $('roundCount').textContent = '0 tools';
  $('timelineMeta').textContent = 'No tools used yet';
  lucide.createIcons();
}

function registerTimelineEvent() {
  uiState.timelineEventCount += 1;
  $('roundCount').textContent = `${uiState.timelineEventCount} ${uiState.timelineEventCount === 1 ? 'tool' : 'tools'}`;
}

function setStatus(label, tone = 'warn') {
  const badge = $('statusBadge');
  const classes = tone === 'pass' ? 'badge-pass' : tone === 'fail' ? 'badge-fail' : 'badge-warn';
  const icon = tone === 'pass' ? 'check-circle-2' : tone === 'fail' ? 'x-circle' : 'circle';
  badge.className = `badge ${classes}`;
  badge.innerHTML = `<i data-lucide="${icon}" class="w-3.5 h-3.5"></i>${html(label)}`;
  lucide.createIcons();
}

function setBusy(busy) {
  uiState.busy = busy;
  $('chatSubmit').disabled = busy;
  $('chatInput').disabled = busy;
  $('btnNewChat').disabled = busy;
  $('chatSubmit').innerHTML = busy
    ? '<i data-lucide="loader-circle" class="w-5 h-5 animate-spin"></i>'
    : '<i data-lucide="arrow-up" class="w-5 h-5"></i>';
  lucide.createIcons();
}

function appendMessage({ label, icon, content, timestamp, articles = [] }) {
  $('chatEmptyState')?.remove();
  const isUser = label === 'Turn';
  const messageContent = isUser ? html(content) : articles.length ? articleCards(articles) : richText(content);
  const chatWrap = document.createElement('div');
  chatWrap.className = `fade-in flex ${isUser ? 'justify-end' : 'justify-start'}`;
  chatWrap.innerHTML = `
    <div class="${isUser ? 'bg-lilac-600 text-white max-w-[88%]' : `glass-bubble text-navy-dark ${articles.length ? 'w-full max-w-full' : 'max-w-[92%]'}`} rounded-2xl px-4 py-3 shadow-glass-card">
      <div class="flex items-center gap-2 mb-1.5">
        <i data-lucide="${icon}" class="w-3.5 h-3.5 ${isUser ? 'text-white/80' : 'text-lilac-600'}"></i>
        <span class="text-[10.5px] font-bold">${isUser ? 'You' : 'Research Agent'}</span>
        <span class="mono text-[9.5px] ${isUser ? 'text-white/70' : 'text-navy-muted'} ml-auto">${html(timestamp)}</span>
      </div>
      <div class="text-[12.5px] leading-relaxed ${isUser ? 'whitespace-pre-wrap' : 'agent-rich'}">${messageContent}</div>
    </div>`;
  chatMessages.appendChild(chatWrap);
  lucide.createIcons();
  $('middleScroll').scrollTop = $('middleScroll').scrollHeight;
}

function toolStatus(result) {
  if (result?.awaiting_user || result?.status === 'needs_confirmation') return ['WAITING', 'badge-warn'];
  if (result?.error) return ['ERROR', 'badge-fail'];
  return ['SUCCESS', 'badge-pass'];
}

function appendToolEvent(event, round, timestamp) {
  $('timelineEmptyState')?.remove();
  const result = event?.result ?? {};
  const [status, badgeClass] = toolStatus(result);
  const summary = result.message || result.error || 'Tool completed';
  const wrap = document.createElement('div');
  wrap.className = 'relative fade-in';
  wrap.innerHTML = `
    <span class="absolute -left-[18px] top-2 w-3.5 h-3.5 rounded-full ring-4 ring-white bg-amber-400"></span>
    <details class="glass-bubble rounded-2xl p-3.5 shadow-glass-card">
      <summary class="cursor-pointer list-none flex items-center gap-3">
        <div class="w-8 h-8 rounded-xl grid place-items-center bg-amber-100 flex-shrink-0"><i data-lucide="wrench" class="w-4 h-4 text-amber-600"></i></div>
        <div class="flex-1 min-w-0">
          <div class="mono text-[12px] font-bold text-navy-dark">Round ${html(round)} — ${html(event.tool)}</div>
          <div class="text-[10.5px] text-navy-muted mt-0.5 truncate">${html(summary)}</div>
        </div>
        <span class="mono text-[10px] text-navy-muted">${html(timestamp)}</span>
        <span class="badge ${badgeClass}">${status}</span>
        <i data-lucide="chevron-down" class="w-4 h-4 text-navy-muted"></i>
      </summary>
      <div class="mt-3 ml-11">
        <div class="text-[10px] font-bold uppercase text-navy-muted mb-1">Arguments</div>
        <pre class="mono text-[10.5px] leading-relaxed text-navy-dark bg-white/70 rounded-xl p-2.5 overflow-x-auto border border-lilac-100">${html(pretty(event.args))}</pre>
      </div>
    </details>`;
  timeline.appendChild(wrap);
  registerTimelineEvent();
  lucide.createIcons();
  $('timelineScroll').scrollTop = $('timelineScroll').scrollHeight;
}

function renderTurn(data) {
  const turn = data.turn;
  for (const round of turn.rounds || []) {
    for (const event of round.tool_results || []) {
      appendToolEvent(event, round.round, clock(turn.started_at));
    }
  }

  const articles = collectArticles(turn);
  appendMessage({
    label: 'Assistant',
    icon: turn.error ? 'triangle-alert' : 'bot',
    content: turn.assistant_text || turn.error || 'Agent không trả về nội dung.',
    timestamp: clock(turn.ended_at),
    articles,
  });
  $('runTitle').textContent = 'Research Agent — Live Session';
  $('runMetaTop').textContent = `${data.transcript_id} · ${turn.elapsed_ms}ms`;
  $('versionName').textContent = data.artifact_version;
  $('timelineMeta').textContent = `${data.transcript_id} · ${data.artifact_version}`;

  if (turn.status === 'answered') setStatus('ANSWERED', 'pass');
  else if (turn.status === 'waiting_for_user') setStatus('WAITING', 'warn');
  else if (turn.status === 'provider_error') setStatus('ERROR', 'fail');
  else setStatus(String(turn.status || 'STOPPED').toUpperCase(), 'fail');
}

async function runAgent(message, { newSession = false } = {}) {
  const text = String(message || '').trim();
  if (!text || uiState.busy) return;
  if (newSession) {
    uiState.sessionId = null;
    uiState.transcriptId = null;
    resetTimeline();
  }

  setBusy(true);
  setStatus('RUNNING', 'warn');
  appendMessage({
    label: 'Turn',
    icon: 'user',
    content: text,
    timestamp: clock(),
  });
  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text, session_id: uiState.sessionId }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.message || data.error || 'Agent request failed');
    uiState.sessionId = data.session_id;
    uiState.transcriptId = data.transcript_id;
    renderTurn(data);
  } catch (error) {
    setStatus('ERROR', 'fail');
    appendMessage({
      label: 'Error', icon: 'triangle-alert', content: `Lỗi: ${error.message}`, timestamp: clock(),
    });
  } finally {
    setBusy(false);
  }
}

function downloadJson(filename, value) {
  const blob = new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

function renderRunList() {
  const query = $('runSearch').value.trim().toLowerCase();
  const runs = uiState.runs.filter((run) => `${run.run_id} ${run.suite} ${run.version}`.toLowerCase().includes(query));
  runList.innerHTML = '';
  if (!runs.length) {
    runList.innerHTML = '<div class="p-3 text-[11px] text-navy-muted">Không có run phù hợp.</div>';
    return;
  }
  for (const run of runs) {
    const item = document.createElement('button');
    item.type = 'button';
    item.className = 'run-item w-full text-left';
    const summary = run.summary || {};
    item.innerHTML = `
      <div class="flex items-center justify-between gap-2">
        <span class="ri-id mono text-[10.5px] font-semibold text-navy-dark truncate">${html(run.run_id)}</span>
        <span class="ri-pill text-[9px] font-bold px-1.5 py-0.5 rounded-full bg-lilac-100 text-lilac-700">${html(run.version)}</span>
      </div>
      <div class="text-[11px] font-semibold text-navy-dark">${html(run.suite || 'run')} · ${html(run.provider)}</div>
      <div class="ri-meta flex items-center justify-between text-[10px] text-navy-muted">
        <span>${html(run.generated_at)}</span>
        <span class="badge ${run.status === 'PASS' ? 'badge-pass' : run.status === 'ERROR' ? 'badge-warn' : 'badge-fail'} !text-[9px] !py-0.5 !px-1.5">${html(run.status)}</span>
      </div>
      <div class="mono text-[9.5px] text-navy-muted">${html(summary.passed_cases ?? 0)}/${html(summary.total_cases ?? 0)} passed</div>`;
    item.onclick = () => {
      document.querySelectorAll('.run-item').forEach((node) => node.classList.remove('active'));
      item.classList.add('active');
      uiState.selectedRun = run;
      $('runTitle').textContent = `Saved Run — ${run.suite || run.version}`;
      $('runMetaTop').textContent = run.run_id;
      setStatus(run.status, run.status === 'PASS' ? 'pass' : run.status === 'ERROR' ? 'warn' : 'fail');
    };
    runList.appendChild(item);
  }
  lucide.createIcons();
}

async function loadRuns() {
  const response = await fetch('/api/runs');
  const data = await response.json();
  uiState.runs = data.runs || [];
  renderRunList();
}

async function loadConfig() {
  const response = await fetch('/api/config');
  const config = await response.json();
  if (!response.ok) throw new Error(config.message || 'Unable to load agent config');
  uiState.config = config;
  $('providerName').textContent = config.provider;
  $('modelName').textContent = config.model || 'provider default';
  $('versionName').textContent = config.artifact_version;
}

$('chatSubmit').onclick = () => {
  if (uiState.busy) return;
  const value = $('chatInput').value.trim();
  if (!value) return;
  $('chatInput').value = '';
  runAgent(value);
};
$('chatInput').addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault();
    $('chatSubmit').click();
  }
});
$('btnNewChat').onclick = () => {
  if (uiState.busy) return;
  uiState.sessionId = null;
  uiState.transcriptId = null;
  resetTimeline();
  $('runTitle').textContent = 'Research Agent — Live Session';
  $('runMetaTop').textContent = 'Chưa có transcript';
  setStatus('READY', 'warn');
  $('chatInput').focus();
};
$('btnRefreshRuns').onclick = loadRuns;
$('runSearch').addEventListener('input', renderRunList);
$('btnExportRun').onclick = async () => {
  if (!uiState.selectedRun) return setStatus('SELECT A RUN', 'warn');
  const response = await fetch(`/api/runs/${encodeURIComponent(uiState.selectedRun.file)}`);
  const data = await response.json();
  if (response.ok) downloadJson(uiState.selectedRun.file, data);
};
$('btnExportTranscript').onclick = async () => {
  if (!uiState.sessionId) return setStatus('NO TRANSCRIPT', 'warn');
  const response = await fetch(`/api/transcript?session_id=${encodeURIComponent(uiState.sessionId)}`);
  const data = await response.json();
  if (response.ok) downloadJson(`${uiState.transcriptId}.transcript.json`, data);
};

resetTimeline();
Promise.all([loadConfig(), loadRuns()])
  .then(() => setStatus('READY', 'warn'))
  .catch((error) => {
    appendMessage({
      label: 'Error', icon: 'triangle-alert',
      content: `Không thể kết nối backend: ${error.message}`, timestamp: clock(),
    });
    setStatus('OFFLINE', 'fail');
  });
lucide.createIcons();
