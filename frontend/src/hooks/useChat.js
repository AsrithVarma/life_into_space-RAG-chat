import { useState, useRef, useCallback, useEffect } from 'react';
import {
  fetchConversations,
  createConversation,
  fetchMessages,
  connectChatWebSocket,
} from '../api/client';

const MAX_RECONNECT_RETRIES = 3;
const RECONNECT_DELAY_MS = 2000;

/**
 * Central hook that manages conversations, messages, and the WebSocket
 * streaming lifecycle for the RAG chat.
 *
 * Features:
 *  - Persistent WebSocket per active conversation with auto-reconnect
 *  - Token-by-token streaming into the messages array
 *  - Source tracking, error state, and clean unmount behaviour
 */
export default function useChat() {
  // ── State ──────────────────────────────────────────────────────────────────
  const [conversations, setConversations] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [sources, setSources] = useState([]);
  const [error, setError] = useState(null);

  // ── Refs (survive re-renders, no extra renders) ────────────────────────────
  const wsRef = useRef(null);
  const streamBufRef = useRef('');
  const retriesRef = useRef(0);
  const reconnectTimerRef = useRef(null);
  const mountedRef = useRef(true);
  // Keep the latest activeId accessible inside callbacks without re-creating them.
  const activeIdRef = useRef(activeId);
  activeIdRef.current = activeId;
  // Queue a message to send once the socket (re-)opens.
  const pendingMessageRef = useRef(null);

  // ── Helpers ────────────────────────────────────────────────────────────────

  /** Safely update state only when the component is still mounted. */
  const safeSet = useCallback((setter) => (...args) => {
    if (mountedRef.current) setter(...args);
  }, []);

  /** Tear down the current WebSocket and cancel any pending reconnect. */
  const teardownWs = useCallback(() => {
    clearTimeout(reconnectTimerRef.current);
    reconnectTimerRef.current = null;
    if (wsRef.current) {
      // Remove listeners to prevent stale callbacks firing.
      wsRef.current.onopen = null;
      wsRef.current.onmessage = null;
      wsRef.current.onerror = null;
      wsRef.current.onclose = null;
      wsRef.current.close();
      wsRef.current = null;
    }
    retriesRef.current = 0;
    pendingMessageRef.current = null;
  }, []);

  // ── WebSocket wiring (extracted so both connect & reconnect share logic) ───

  const connectWs = useCallback(
    (conversationId) => {
      if (!conversationId) return;

      const ws = connectChatWebSocket(conversationId);
      wsRef.current = ws;

      ws.onopen = () => {
        retriesRef.current = 0; // reset backoff on successful connection
        setError(null);

        // If a message was queued while the socket was connecting, send it now.
        if (pendingMessageRef.current) {
          ws.send(JSON.stringify(pendingMessageRef.current));
          pendingMessageRef.current = null;
        }
      };

      ws.onmessage = (event) => {
        let payload;
        try {
          payload = JSON.parse(event.data);
        } catch {
          return; // ignore malformed frames
        }

        switch (payload.type) {
          case 'sources':
            setSources(Array.isArray(payload.data) ? payload.data : []);
            break;

          case 'token':
            streamBufRef.current += payload.data;
            // Capture in a local var so the updater closure is self-contained.
            const latestContent = streamBufRef.current;
            setMessages((prev) => {
              const updated = [...prev];
              const last = updated[updated.length - 1];
              if (last && last.role === 'assistant') {
                updated[updated.length - 1] = { ...last, content: latestContent };
              }
              return updated;
            });
            break;

          case 'done':
            setMessages((prev) => {
              const updated = [...prev];
              const last = updated[updated.length - 1];
              if (last && last.role === 'assistant') {
                updated[updated.length - 1] = { ...last, content: payload.data };
              }
              return updated;
            });
            setIsStreaming(false);
            streamBufRef.current = '';
            break;

          case 'error':
            setError(payload.data);
            setIsStreaming(false);
            streamBufRef.current = '';
            break;

          default:
            break;
        }
      };

      ws.onerror = () => {
        // The close event will fire immediately after, where we handle reconnection.
        setError('WebSocket connection error.');
      };

      ws.onclose = () => {
        wsRef.current = null;

        // Don't reconnect if the component unmounted or the conversation changed.
        if (!mountedRef.current || activeIdRef.current !== conversationId) return;

        // If we were in the middle of streaming, the response is incomplete.
        if (retriesRef.current < MAX_RECONNECT_RETRIES) {
          retriesRef.current += 1;
          reconnectTimerRef.current = setTimeout(() => {
            if (mountedRef.current && activeIdRef.current === conversationId) {
              connectWs(conversationId);
            }
          }, RECONNECT_DELAY_MS);
        } else {
          // Exhausted retries
          setIsStreaming(false);
          setError('Connection lost. Please try again.');
        }
      };
    },
    [], // no deps -- refs-only
  );

  // ── Load conversation list on mount ────────────────────────────────────────

  useEffect(() => {
    mountedRef.current = true;

    fetchConversations()
      .then((data) => {
        if (!mountedRef.current) return;
        const list = Array.isArray(data) ? data : data.conversations ?? [];
        setConversations(list);
      })
      .catch(() => {});

    return () => {
      mountedRef.current = false;
    };
  }, []);

  // ── Connect / disconnect WebSocket when activeId changes ───────────────────

  useEffect(() => {
    // Tear down previous connection (if any).
    teardownWs();

    if (activeId) {
      connectWs(activeId);
    }

    return () => {
      teardownWs();
    };
  }, [activeId, connectWs, teardownWs]);

  // ── When active conversation changes, load its messages via REST ───────────

  useEffect(() => {
    if (!activeId) {
      setMessages([]);
      setSources([]);
      setError(null);
      return;
    }

    fetchMessages(activeId)
      .then((data) => {
        if (!mountedRef.current) return;
        const msgs = Array.isArray(data) ? data : data.messages ?? [];
        setMessages(msgs);
      })
      .catch(() => {
        if (mountedRef.current) setMessages([]);
      });
  }, [activeId]);

  // ── Public API ─────────────────────────────────────────────────────────────

  /** Switch to an existing conversation. */
  const selectConversation = useCallback(
    (id) => {
      if (id === activeId) return;
      setIsStreaming(false);
      setSources([]);
      setError(null);
      streamBufRef.current = '';
      setActiveId(id);
    },
    [activeId],
  );

  /** Create a brand-new conversation and switch to it. */
  const newChat = useCallback(async () => {
    try {
      const conv = await createConversation();
      setConversations((prev) => [conv, ...prev]);
      selectConversation(conv.id);
      return conv;
    } catch {
      // If the backend is unreachable, create a local-only placeholder.
      const local = { id: Date.now(), title: 'New Chat' };
      setConversations((prev) => [local, ...prev]);
      selectConversation(local.id);
      return local;
    }
  }, [selectConversation]);

  /**
   * Send a user message.  If the WebSocket is not yet open the message is
   * queued and will be sent automatically once the connection is ready.
   */
  const sendMessage = useCallback(
    (text, documentIds = []) => {
      const trimmed = text.trim();
      if (!trimmed || !activeId) return;

      // Clear any previous error.
      setError(null);

      // Append the user message to the local messages array immediately.
      const userMsg = { role: 'user', content: trimmed };
      setMessages((prev) => [...prev, userMsg]);

      // Prepare a placeholder assistant message to stream into.
      setMessages((prev) => [...prev, { role: 'assistant', content: '' }]);
      setIsStreaming(true);
      setSources([]);
      streamBufRef.current = '';

      const payload = { message: trimmed, document_ids: documentIds };

      // If the socket is open, send immediately; otherwise queue it.
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify(payload));
      } else {
        // The socket may still be connecting, or was just reconnected.
        pendingMessageRef.current = payload;

        // If there's no socket at all, open one now.
        if (!wsRef.current) {
          connectWs(activeId);
        }
      }
    },
    [activeId, connectWs],
  );

  /**
   * Load a conversation by id -- fetches messages via REST and sets it active.
   * Useful when you already know the conversation id and want to jump to it.
   */
  const loadConversation = useCallback(
    async (id) => {
      setError(null);
      setActiveId(id); // this triggers the useEffect that fetches messages & opens WS
    },
    [],
  );

  /** Clear the in-memory messages list (does NOT delete from backend). */
  const clearMessages = useCallback(() => {
    setMessages([]);
    setSources([]);
    setError(null);
    setIsStreaming(false);
    streamBufRef.current = '';
  }, []);

  // ── Return value ───────────────────────────────────────────────────────────

  return {
    // State
    conversations,
    activeId,
    messages,
    isStreaming,
    sources,
    error,

    // Actions
    selectConversation,
    newChat,
    sendMessage,
    loadConversation,
    clearMessages,
  };
}
