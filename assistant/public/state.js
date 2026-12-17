'use strict';
window.BuddyState = {
  sanitize(raw) {
    if (!Array.isArray(raw)) return [];
    return raw.filter(s => s && typeof s.id === 'string' && /^[a-zA-Z0-9_-]{8,64}$/.test(s.id) && typeof s.title === 'string' && Array.isArray(s.messages)).map(s => {
      const messages = [];
      for (const m of s.messages) {
        if (!m || typeof m.content !== 'string' || !['user','assistant','error','pending'].includes(m.role)) continue;
        if (m.role === 'error' && (typeof m.retry !== 'string' || !m.retry.trim())) continue;
        if (m.role === 'pending') {
          const question = [...messages].reverse().find(x => x.role === 'user');
          if (question) messages.push({role:'error',content:'页面上次关闭时回答尚未接收。重试会重新调用工作流。',retry:question.content});
        } else messages.push({role:m.role,content:m.content,...(m.role === 'error' ? {retry:m.retry} : {})});
      }
      return {id:s.id,title:s.title,messages,resume:typeof s.resume === 'string' && s.resume.length <= 4096 ? s.resume : null};
    });
  },
  prepareRetry(session, error, message) {
    if (session.messages.at(-1) === error) session.messages.pop();
    else session.messages.push({role:'user',content:message});
  },
  persist(storage, key, epoch, value) {
    if (!key || (storage.getItem(key + ':epoch') || '0') !== epoch) throw new Error('STALE');
    storage.setItem(key,JSON.stringify(value));
  }
};
