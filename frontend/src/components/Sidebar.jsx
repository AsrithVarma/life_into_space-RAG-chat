import React from 'react';

/**
 * Sidebar -- Prompt 7.1
 *
 * Displays a list of past conversations with a "New Chat" button at top.
 * The currently-active conversation is highlighted. Clicking an item
 * triggers onSelect(id); clicking "New Chat" triggers onNewChat().
 *
 * Props:
 *   conversations - Array of { id, title }
 *   activeId      - Currently selected conversation id
 *   onSelect      - (id) => void
 *   onNewChat     - () => void
 */
export default function Sidebar({ conversations = [], activeId, onSelect, onNewChat }) {
  return (
    <aside className="flex flex-col h-screen bg-[#1e1e2e] border-r border-[#2a2a3e] select-none" style={{ width: 260 }}>
      {/* ---- Header + New Chat ---- */}
      <div className="flex items-center justify-between px-4 py-4 border-b border-[#2a2a3e]">
        <span className="text-sm font-semibold tracking-wide text-gray-300 uppercase">
          Chats
        </span>
        <button
          onClick={onNewChat}
          className="flex items-center gap-1.5 rounded-md bg-[#3b82f6] px-3 py-1.5 text-xs font-medium text-white
                     transition-colors hover:bg-[#2563eb] focus:outline-none focus:ring-2 focus:ring-[#3b82f6]/50"
        >
          {/* Plus icon (inline SVG to avoid dependency) */}
          <svg
            xmlns="http://www.w3.org/2000/svg"
            className="h-3.5 w-3.5"
            viewBox="0 0 20 20"
            fill="currentColor"
          >
            <path
              fillRule="evenodd"
              d="M10 3a1 1 0 011 1v5h5a1 1 0 110 2h-5v5a1 1 0 11-2 0v-5H4a1 1 0 110-2h5V4a1 1 0 011-1z"
              clipRule="evenodd"
            />
          </svg>
          New Chat
        </button>
      </div>

      {/* ---- Conversation list ---- */}
      <nav className="flex-1 overflow-y-auto py-2">
        {conversations.length === 0 && (
          <p className="px-4 py-6 text-center text-xs text-gray-500">
            No conversations yet.
          </p>
        )}
        {conversations.map((conv) => {
          const isActive = conv.id === activeId;
          return (
            <button
              key={conv.id}
              onClick={() => onSelect(conv.id)}
              className={`group flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm transition-colors
                ${
                  isActive
                    ? 'bg-[#2a2a3e] text-white'
                    : 'text-gray-400 hover:bg-[#252536] hover:text-gray-200'
                }`}
            >
              {/* Chat bubble icon */}
              <svg
                xmlns="http://www.w3.org/2000/svg"
                className={`h-4 w-4 shrink-0 ${isActive ? 'text-[#3b82f6]' : 'text-gray-500 group-hover:text-gray-400'}`}
                viewBox="0 0 20 20"
                fill="currentColor"
              >
                <path
                  fillRule="evenodd"
                  d="M18 10c0 3.866-3.582 7-8 7a8.84 8.84 0 01-4.083-.98L2 17l1.338-3.123C2.493 12.767 2 11.434 2 10c0-3.866 3.582-7 8-7s8 3.134 8 7z"
                  clipRule="evenodd"
                />
              </svg>
              <span className="truncate">
                {conv.title || `Chat ${conv.id}`}
              </span>
              {/* Active indicator bar */}
              {isActive && (
                <span className="ml-auto h-5 w-0.5 rounded-full bg-[#3b82f6]" />
              )}
            </button>
          );
        })}
      </nav>

      {/* ---- Footer branding ---- */}
      <div className="border-t border-[#2a2a3e] px-4 py-3">
        <p className="text-[10px] text-gray-600">Life Into Space RAG Chat</p>
      </div>
    </aside>
  );
}
