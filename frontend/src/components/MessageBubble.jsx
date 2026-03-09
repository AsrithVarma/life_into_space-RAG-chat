import React from 'react';
import SourceCard from './SourceCard';
import StreamingText from './StreamingText';

/**
 * MessageBubble -- Prompt 7.2 (bubble part)
 *
 * Renders a single chat message.
 *   - User messages: right-aligned, blue (#3b82f6) background
 *   - Assistant messages: left-aligned, dark gray (#2a2a3e) background
 *
 * Props:
 *   role        - "user" | "assistant"
 *   content     - Message text
 *   sources     - Array of source objects (only for the last assistant msg)
 *   isStreaming  - Whether this bubble is still receiving tokens
 */
export default function MessageBubble({ role, content, sources = [], isStreaming = false }) {
  const isUser = role === 'user';

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} mb-4`}>
      <div className={`max-w-[75%] ${isUser ? 'items-end' : 'items-start'} flex flex-col gap-1`}>
        {/* ---- Role label ---- */}
        <span
          className={`text-[10px] font-medium uppercase tracking-wider ${
            isUser ? 'text-blue-400 self-end mr-1' : 'text-gray-500 self-start ml-1'
          }`}
        >
          {isUser ? 'You' : 'Assistant'}
        </span>

        {/* ---- Bubble ---- */}
        <div
          className={`rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
            isUser
              ? 'bg-[#3b82f6] text-white rounded-br-md'
              : 'bg-[#2a2a3e] text-gray-200 rounded-bl-md'
          }`}
        >
          {isStreaming ? (
            <StreamingText text={content} isStreaming />
          ) : (
            <FormattedContent text={content} />
          )}
        </div>

        {/* ---- Source cards (assistant only) ---- */}
        {!isUser && sources.length > 0 && (
          <div className="mt-2 flex flex-col gap-1.5 w-full">
            <span className="ml-1 text-[10px] font-medium uppercase tracking-wider text-gray-500">
              Sources
            </span>
            {sources.map((src, idx) => (
              <SourceCard key={idx} {...src} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Simple markdown-like formatter (no external dependency)           */
/* ------------------------------------------------------------------ */

function FormattedContent({ text = '' }) {
  if (!text) return null;

  // Split on fenced code blocks: ```lang\ncode\n```
  const codeBlockRegex = /```(\w*)\n([\s\S]*?)```/g;
  const parts = [];
  let lastIndex = 0;
  let match;

  while ((match = codeBlockRegex.exec(text)) !== null) {
    // Text before the code block
    if (match.index > lastIndex) {
      parts.push({ type: 'text', value: text.slice(lastIndex, match.index) });
    }
    parts.push({ type: 'code', lang: match[1], value: match[2] });
    lastIndex = match.index + match[0].length;
  }
  // Remaining text
  if (lastIndex < text.length) {
    parts.push({ type: 'text', value: text.slice(lastIndex) });
  }

  return (
    <>
      {parts.map((part, i) =>
        part.type === 'code' ? (
          <pre
            key={i}
            className="my-2 overflow-x-auto rounded-lg bg-[#121220] p-3 text-xs leading-relaxed text-gray-300"
          >
            {part.lang && (
              <span className="mb-1 block text-[10px] uppercase tracking-wider text-gray-500">
                {part.lang}
              </span>
            )}
            <code>{part.value}</code>
          </pre>
        ) : (
          <InlineFormatted key={i} text={part.value} />
        ),
      )}
    </>
  );
}

/**
 * Handles inline formatting: **bold**, *italic*, `inline code`, and
 * preserves newlines.
 */
function InlineFormatted({ text }) {
  // Process line by line to preserve newlines
  const lines = text.split('\n');

  return (
    <span className="whitespace-pre-wrap break-words">
      {lines.map((line, li) => (
        <React.Fragment key={li}>
          {li > 0 && '\n'}
          {formatInline(line)}
        </React.Fragment>
      ))}
    </span>
  );
}

function formatInline(text) {
  // Regex that captures **bold**, *italic*, and `code` spans
  const inlineRegex = /(\*\*(.+?)\*\*)|(\*(.+?)\*)|(`(.+?)`)/g;
  const parts = [];
  let lastIdx = 0;
  let m;

  while ((m = inlineRegex.exec(text)) !== null) {
    if (m.index > lastIdx) {
      parts.push(<span key={`t${lastIdx}`}>{text.slice(lastIdx, m.index)}</span>);
    }
    if (m[2]) {
      // **bold**
      parts.push(
        <strong key={`b${m.index}`} className="font-semibold">
          {m[2]}
        </strong>,
      );
    } else if (m[4]) {
      // *italic*
      parts.push(
        <em key={`i${m.index}`} className="italic">
          {m[4]}
        </em>,
      );
    } else if (m[6]) {
      // `code`
      parts.push(
        <code
          key={`c${m.index}`}
          className="rounded bg-[#121220] px-1 py-0.5 text-xs text-[#60a5fa]"
        >
          {m[6]}
        </code>,
      );
    }
    lastIdx = m.index + m[0].length;
  }
  if (lastIdx < text.length) {
    parts.push(<span key={`t${lastIdx}`}>{text.slice(lastIdx)}</span>);
  }
  return parts;
}
