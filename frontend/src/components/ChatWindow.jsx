import React, { useRef, useEffect, useState } from 'react';
import MessageBubble from './MessageBubble';

/**
 * ChatWindow -- Prompt 7.2
 *
 * The main chat area: scrollable messages list that auto-scrolls on new
 * content, plus a fixed input bar at the bottom with a send button.
 * Shows a loading indicator while the LLM streams.
 *
 * Props:
 *   messages    - Array of { role, content }
 *   onSend      - (text: string) => void
 *   isStreaming  - Boolean, true while tokens arrive
 *   sources     - Array of source objects for the current assistant reply
 */
export default function ChatWindow({ messages = [], onSend, isStreaming = false, sources = [] }) {
  const [input, setInput] = useState('');
  const bottomRef = useRef(null);
  const textareaRef = useRef(null);

  /* ---- Auto-scroll to bottom when messages change ---- */
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isStreaming]);

  /* ---- Auto-resize textarea ---- */
  useEffect(() => {
    const el = textareaRef.current;
    if (el) {
      el.style.height = 'auto';
      el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
    }
  }, [input]);

  const handleSend = () => {
    const trimmed = input.trim();
    if (!trimmed || isStreaming) return;
    onSend(trimmed);
    setInput('');
    // reset textarea height
    if (textareaRef.current) textareaRef.current.style.height = 'auto';
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="flex flex-1 flex-col h-screen bg-[#121220]">
      {/* ---- Messages area ---- */}
      <div className="flex-1 overflow-y-auto px-4 py-6 md:px-8 lg:px-16">
        {messages.length === 0 && (
          <div className="flex h-full items-center justify-center">
            <div className="text-center">
              <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-[#1e1e2e]">
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  className="h-7 w-7 text-[#3b82f6]"
                  viewBox="0 0 20 20"
                  fill="currentColor"
                >
                  <path
                    fillRule="evenodd"
                    d="M18 10c0 3.866-3.582 7-8 7a8.84 8.84 0 01-4.083-.98L2 17l1.338-3.123C2.493 12.767 2 11.434 2 10c0-3.866 3.582-7 8-7s8 3.134 8 7z"
                    clipRule="evenodd"
                  />
                </svg>
              </div>
              <h2 className="text-lg font-medium text-gray-300">Start a conversation</h2>
              <p className="mt-1 text-sm text-gray-500">
                Ask anything about your uploaded documents.
              </p>
            </div>
          </div>
        )}

        <div className="mx-auto max-w-3xl">
          {messages.map((msg, idx) => {
            const isLast = idx === messages.length - 1;
            const bubbleSources = msg.role === 'assistant' && isLast ? sources : [];
            const bubbleStreaming = msg.role === 'assistant' && isLast && isStreaming;

            return (
              <MessageBubble
                key={idx}
                role={msg.role}
                content={msg.content}
                sources={bubbleSources}
                isStreaming={bubbleStreaming}
              />
            );
          })}

          {/* Streaming indicator dots */}
          {isStreaming && messages.length > 0 && messages[messages.length - 1]?.content === '' && (
            <div className="mb-4 flex justify-start">
              <div className="flex items-center gap-1 rounded-2xl bg-[#2a2a3e] px-4 py-3">
                <span className="h-2 w-2 animate-bounce rounded-full bg-gray-400 [animation-delay:0ms]" />
                <span className="h-2 w-2 animate-bounce rounded-full bg-gray-400 [animation-delay:150ms]" />
                <span className="h-2 w-2 animate-bounce rounded-full bg-gray-400 [animation-delay:300ms]" />
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>
      </div>

      {/* ---- Input bar ---- */}
      <div className="border-t border-[#2a2a3e] bg-[#121220] px-4 py-3 md:px-8 lg:px-16">
        <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-xl bg-[#1e1e2e] px-3 py-2">
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Type your message..."
            disabled={isStreaming}
            className="flex-1 resize-none bg-transparent text-sm text-gray-200 placeholder-gray-500
                       focus:outline-none disabled:opacity-50"
          />
          <button
            onClick={handleSend}
            disabled={!input.trim() || isStreaming}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#3b82f6]
                       text-white transition-colors hover:bg-[#2563eb]
                       disabled:cursor-not-allowed disabled:opacity-40"
            aria-label="Send message"
          >
            {/* Send / arrow-up icon */}
            <svg
              xmlns="http://www.w3.org/2000/svg"
              className="h-4 w-4"
              viewBox="0 0 20 20"
              fill="currentColor"
            >
              <path
                fillRule="evenodd"
                d="M10 17a.75.75 0 01-.75-.75V5.612L5.29 9.77a.75.75 0 01-1.08-1.04l5.25-5.5a.75.75 0 011.08 0l5.25 5.5a.75.75 0 11-1.08 1.04l-3.96-4.158V16.25A.75.75 0 0110 17z"
                clipRule="evenodd"
              />
            </svg>
          </button>
        </div>
        <p className="mt-1.5 text-center text-[10px] text-gray-600">
          Responses are generated from your uploaded documents using RAG.
        </p>
      </div>
    </div>
  );
}
