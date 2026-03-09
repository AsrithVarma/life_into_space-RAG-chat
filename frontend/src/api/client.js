import axios from 'axios';

/**
 * Axios instance pre-configured for the RAG Chat backend.
 * All requests go through the Vite dev-server proxy (/api -> localhost:8000).
 */
const api = axios.create({
  baseURL: '/api',
  headers: { 'Content-Type': 'application/json' },
});

/* ---------- Conversations ---------- */

export async function getConversations() {
  const { data } = await api.get('/chat/conversations');
  return data;
}

export async function createConversation(title = 'New Chat') {
  const { data } = await api.post('/chat/conversations', { title });
  return data;
}

export async function getMessages(conversationId) {
  const { data } = await api.get(`/chat/conversations/${conversationId}/messages`);
  return data;
}

/* ---------- Documents ---------- */

export async function getDocuments() {
  const { data } = await api.get('/documents');
  return data;
}

export async function uploadDocument(file, onProgress) {
  const formData = new FormData();
  formData.append('file', file);

  const { data } = await api.post('/documents/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (progressEvent) => {
      if (onProgress && progressEvent.total) {
        const pct = Math.round((progressEvent.loaded / progressEvent.total) * 100);
        onProgress(pct);
      }
    },
  });

  return data;
}

export async function deleteDocument(id) {
  const { data } = await api.delete(`/documents/${id}`);
  return data;
}

/* ---------- WebSocket ---------- */

export function connectChatWebSocket(conversationId) {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const wsUrl = `${protocol}//${window.location.host}/api/chat/ws/${conversationId}`;
  return new WebSocket(wsUrl);
}

/* ---------- Aliases (backward-compat with hooks) ---------- */

export { getConversations as fetchConversations };
export { getMessages as fetchMessages };
export { getDocuments as fetchDocuments };

export default api;
