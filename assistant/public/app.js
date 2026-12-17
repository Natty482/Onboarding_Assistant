'use strict';
const $ = id => document.getElementById(id);
let sessions = [], currentId = null, csrf = '', storageKey = '', busy = false, storageWarning = false;
let epoch = '0', stale = false;
const state = window.BuddyState;
const input = $('message-input'), scrollArea = $('scroll-area');
const icon = name => { const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); const use = document.createElementNS(svg.namespaceURI, 'use'); use.setAttribute('href', '#' + name); svg.append(use); return svg; };
const text = (tag, value, cls) => { const el = document.createElement(tag); el.textContent = value; if (cls) el.className = cls; return el; };
function notice(message = '') { $('notice').textContent = message; $('notice').hidden = !message; }
function save() {
  if (stale || !storageKey) return;
  try { state.persist(localStorage, storageKey, epoch, {sessions, currentId}); }
  catch (error) {
    if (error.message === 'STALE') { invalidate(); return; }
    storageWarning = true; notice('浏览器无法保存历史记录，本次对话仍可继续。');
  }
}
function invalidate() { stale = true; csrf = ''; updateInput(); notice('对话记录已在另一个标签页更新。请刷新页面后继续，避免覆盖新记录。'); }
window.addEventListener('storage', event => { if (storageKey && (event.key === null || event.key === storageKey || event.key === storageKey + ':epoch')) invalidate(); });
function newSession() {
  if (stale) return;
  const empty = sessions.find(s => s.messages.length === 0);
  const session = empty || {id: crypto.randomUUID(), title: '新的开始', messages: []};
  if (!empty) sessions.unshift(session);
  currentId = session.id; save(); render(); closeMenu(); input.focus();
}
function current() { return sessions.find(s => s.id === currentId); }
function renderHistory() {
  $('history').replaceChildren();
  const filled = sessions.filter(s => s.messages.length);
  if (!filled.length) $('history').append(text('p', '你的第一段入职对话，\n就从这里开始。', 'history-empty'));
  for (const session of filled) {
    const button = text('button', '', 'history-item' + (session.id === currentId ? ' active' : ''));
    button.title = session.title; button.append(icon('chat'), text('span', session.title));
    if (session.id === currentId) button.setAttribute('aria-current', 'page');
    button.onclick = () => { currentId = session.id; save(); render(); closeMenu(); };
    $('history').append(button);
  }
}
function inline(parent, value) {
  const pieces = value.split(/(\*\*[^*]+\*\*)/g);
  for (const part of pieces) parent.append(part.startsWith('**') && part.endsWith('**') ? text('strong', part.slice(2,-2)) : document.createTextNode(part));
}
function formatAnswer(parent, value) {
  let list = null;
  for (const line of value.split('\n')) {
    const match = line.match(/^\s*(?:([-*])|\d+[.)、])\s+(.+)/);
    if (match) {
      const type = match[1] ? 'ul' : 'ol';
      if (!list || list.tagName.toLowerCase() !== type) { list = document.createElement(type); if (type === 'ol') list.start = Number(line.trim().match(/^\d+/)[0]); parent.append(list); }
      const item = document.createElement('li'); inline(item, match[2]); list.append(item);
    } else {
      list = null;
      if (!line.trim()) continue;
      const heading = line.match(/^#{1,6}\s+(.+)/);
      const el = document.createElement(heading ? 'h3' : 'p'); inline(el, heading ? heading[1] : line); parent.append(el);
    }
  }
}
function renderMessages() {
  const session = current();
  const messages = session?.messages || [];
  $('welcome').hidden = messages.length > 0; $('messages').hidden = !messages.length;
  $('messages').replaceChildren();
  for (const message of messages) {
    const row = text('div', '', 'message ' + message.role);
    if (message.role !== 'user') { const avatar = text('span', '', 'avatar'); avatar.append(icon('spark')); row.append(avatar); }
    const content = text('div', '', 'message-content');
    content.append(text('div', message.role === 'user' ? '你' : '入职小伴', 'message-label'));
    const bubble = text('div', '', 'bubble');
    if (message.role === 'pending') {
      const thinking = text('div', '', 'thinking'); for (let i=0;i<3;i++) thinking.append(document.createElement('i'));
      thinking.append(text('span', '正在认真整理你的问题…')); bubble.append(thinking);
    } else if (message.role === 'assistant') formatAnswer(bubble, message.content);
    else bubble.textContent = message.content;
    content.append(bubble);
    if (message.role === 'error') {
      const retry = text('button', '重新尝试', 'retry'); retry.disabled = busy || stale;
      retry.onclick = () => sendMessage(message.retry, session, message); content.append(retry);
    }
    if (message.role === 'assistant') {
      const copy = text('button', '复制回答', 'copy-answer');
      copy.onclick = async () => { try { await navigator.clipboard.writeText(message.content); copy.textContent = '已复制'; } catch { notice('复制失败，请选中文字手动复制。'); } }; content.append(copy);
    }
    row.append(content); $('messages').append(row);
  }
}
function updateInput() { input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight, 130) + 'px'; $('char-count').textContent = input.value.length + ' / 2000'; $('send').disabled = busy || !csrf || !input.value.trim(); }
function render() { renderHistory(); renderMessages(); updateInput(); }
function bottom() { scrollArea.scrollTop = scrollArea.scrollHeight; }
async function sendMessage(value, session = current(), retry = null) {
  const message = typeof value === 'string' ? value.trim() : ''; if (!message || busy || !csrf || !session || stale) return;
  if (message.length > 2000) return notice('请把消息控制在 2000 字以内。');
  notice(); busy = true;
  const resume = retry && session.messages.at(-1) !== retry ? null : session.resume || null;
  if (retry) state.prepareRetry(session, retry, message);
  else { session.messages.push({role:'user',content:message}); input.value = ''; }
  if (session.title === '新的开始') session.title = message.slice(0,22);
  const pending = {role:'pending',content:''}; session.messages.push(pending); save(); render(); bottom();
  $('input-hint').textContent = '正在等待回答，请稍候';
  const controller = new AbortController(); const timer = setTimeout(() => controller.abort(), 145000);
  try {
    const response = await fetch('/api/chat', {method:'POST', headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({conversation_id:session.id,message,resume}),signal:controller.signal});
    let data; try { data = await response.json(); } catch { throw new Error('服务暂时不可用，请稍后重试。'); }
    if (!response.ok) throw new Error(data.error || '暂时无法回答，请稍后重试。');
    if (typeof data.answer !== 'string' || !data.answer.trim()) throw new Error('暂未收到有效回答，请稍后重试。');
    pending.role = 'assistant'; pending.content = data.answer;
    session.resume = typeof data.resume === 'string' ? data.resume : null;
  } catch (error) {
    pending.role = 'error'; pending.retry = message;
    pending.content = error.name === 'AbortError' ? '这次等待有点久。工作流可能仍在处理，重试会重新调用，请稍后再试。' : error instanceof TypeError ? '网络连接暂时中断，请检查网络后重试。' : error.message;
  } finally {
    clearTimeout(timer); busy = false;
    const shouldScroll = scrollArea.scrollHeight - scrollArea.scrollTop - scrollArea.clientHeight < 100;
    save(); render(); if (stale) { invalidate(); return; } if (currentId === session.id && shouldScroll) bottom();
    $('input-hint').textContent = '每一个小问题，都值得认真回答';
    if (currentId !== session.id) notice('另一段对话已更新，可以从左侧历史会话查看。');
    else if (storageWarning) notice('浏览器无法保存历史记录，本次对话仍可继续。');
  }
}
function closeMenu() { $('sidebar').classList.remove('open'); $('scrim').hidden = true; $('menu-button').setAttribute('aria-expanded','false'); }
$('composer').onsubmit = event => { event.preventDefault(); sendMessage(input.value); };
input.oninput = updateInput;
input.onkeydown = event => { if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && window.innerWidth > 760) { event.preventDefault(); sendMessage(input.value); } };
document.querySelectorAll('[data-question]').forEach(button => button.onclick = () => { input.value = button.dataset.question; updateInput(); input.focus(); });
$('new-chat').onclick = () => { if (csrf) newSession(); };
$('menu-button').onclick = () => { $('sidebar').classList.add('open'); $('scrim').hidden = false; $('menu-button').setAttribute('aria-expanded','true'); };
$('scrim').onclick = closeMenu;
document.addEventListener('keydown', event => { if (event.key === 'Escape') closeMenu(); });
$('clear-history').onclick = () => { if (!csrf || stale) return notice('请先刷新页面，等待连接成功后再操作。'); if (busy) return notice('请等当前回答结束后再清空记录。'); $('clear-dialog').showModal(); };
$('cancel-clear').onclick = () => $('clear-dialog').close();
$('confirm-clear').onclick = () => {
  if (busy || stale || !storageKey) return;
  try {
    const nextEpoch = crypto.randomUUID();
    localStorage.setItem(storageKey + ':epoch', nextEpoch);
    localStorage.removeItem(storageKey);
    if (localStorage.getItem(storageKey) !== null) throw new Error();
    epoch = nextEpoch; sessions = []; currentId = null; newSession();
    $('clear-dialog').close(); notice('本机对话记录已清空。');
  } catch { $('clear-dialog').close(); notice('浏览器未能清空记录，请在浏览器设置中清除本站数据。'); }
};
async function init() {
  try {
    const response = await fetch('/api/session'); if (!response.ok) throw new Error();
    const data = await response.json(); csrf = data.csrf; storageKey = 'onboarding-buddy-v1:' + data.visitor;
    try {
      const stored = JSON.parse(localStorage.getItem(storageKey) || '{}');
      sessions = state.sanitize(stored.sessions);
      epoch = localStorage.getItem(storageKey + ':epoch') || '0';
      currentId = stored.currentId;
    } catch { sessions = []; }
    if (!current()) newSession(); else render();
  } catch { notice('暂时无法连接服务，请刷新页面重试。'); }
}
init();
