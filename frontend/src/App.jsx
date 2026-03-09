import React, { useState } from 'react';
import Sidebar from './components/Sidebar';
import ChatWindow from './components/ChatWindow';
import DocumentUpload from './components/DocumentUpload';
import useChat from './hooks/useChat';
import useDocuments from './hooks/useDocuments';

/**
 * Root application layout.
 *
 * Three-column design:
 *   [Sidebar]  [ChatWindow]  [Documents panel]
 *
 * The documents panel is toggled via a button in the top bar.
 */
export default function App() {
  const {
    conversations,
    activeId,
    messages,
    isStreaming,
    sources,
    selectConversation,
    newChat,
    sendMessage,
  } = useChat();

  const { documents, uploadDocument, deleteDocument } = useDocuments();

  const [showDocs, setShowDocs] = useState(false);

  return (
    <div className="flex h-screen overflow-hidden bg-[#121220] text-white">
      {/* ---- Sidebar ---- */}
      <Sidebar
        conversations={conversations}
        activeId={activeId}
        onSelect={selectConversation}
        onNewChat={newChat}
      />

      {/* ---- Main area ---- */}
      <div className="flex flex-1 flex-col min-w-0">
        {/* Top bar */}
        <header className="flex items-center justify-between border-b border-[#2a2a3e] bg-[#121220] px-4 py-2">
          <h1 className="text-sm font-medium text-gray-300">
            {activeId
              ? conversations.find((c) => c.id === activeId)?.title || 'Chat'
              : 'Life Into Space RAG Chat'}
          </h1>
          <button
            onClick={() => setShowDocs((prev) => !prev)}
            className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors
              ${showDocs
                ? 'bg-[#3b82f6] text-white'
                : 'bg-[#1e1e2e] text-gray-400 hover:text-gray-200'}`}
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              className="h-3.5 w-3.5"
              viewBox="0 0 20 20"
              fill="currentColor"
            >
              <path
                fillRule="evenodd"
                d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4z"
                clipRule="evenodd"
              />
            </svg>
            Documents
          </button>
        </header>

        {/* Chat + optional docs panel */}
        <div className="flex flex-1 min-h-0">
          <ChatWindow
            messages={messages}
            onSend={sendMessage}
            isStreaming={isStreaming}
            sources={sources}
          />

          {showDocs && (
            <aside className="w-80 shrink-0 overflow-y-auto border-l border-[#2a2a3e] bg-[#1e1e2e] p-4">
              <DocumentUpload
                documents={documents}
                onUpload={uploadDocument}
                onDelete={deleteDocument}
              />
            </aside>
          )}
        </div>
      </div>
    </div>
  );
}
