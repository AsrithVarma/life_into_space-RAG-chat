import React, { useState } from 'react';

/**
 * SourceCard -- Prompt 7.5
 *
 * An expandable card that shows a retrieved document chunk used by the
 * assistant. Compact by default -- click to expand the full text.
 *
 * Props (single source object):
 *   filename         - Original document name
 *   page_number      - Page number in the document (may be null)
 *   similarity_score - Float 0-1 from vector search
 *   content          - Full chunk text
 */
export default function SourceCard({ filename, page_number, similarity_score, content }) {
  const [expanded, setExpanded] = useState(false);

  const pct = similarity_score != null ? (similarity_score * 100).toFixed(1) : null;
  const preview = content?.length > 200 ? content.slice(0, 200) + '...' : content;

  return (
    <button
      type="button"
      onClick={() => setExpanded((prev) => !prev)}
      className="w-full text-left rounded-lg border border-[#2a2a3e] bg-[#1a1a2c] px-3 py-2.5
                 transition-colors hover:border-[#3a3a52] focus:outline-none focus:ring-1 focus:ring-[#3b82f6]/40"
    >
      {/* ---- Header row ---- */}
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          {/* Document icon */}
          <svg
            xmlns="http://www.w3.org/2000/svg"
            className="h-4 w-4 shrink-0 text-[#3b82f6]"
            viewBox="0 0 20 20"
            fill="currentColor"
          >
            <path
              fillRule="evenodd"
              d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4z"
              clipRule="evenodd"
            />
          </svg>
          <span className="truncate text-xs font-medium text-gray-300">
            {filename}
          </span>
          {page_number != null && (
            <span className="shrink-0 rounded bg-[#2a2a3e] px-1.5 py-0.5 text-[10px] text-gray-400">
              p.{page_number}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {pct !== null && (
            <span className="rounded-full bg-[#3b82f6]/15 px-2 py-0.5 text-[10px] font-medium text-[#60a5fa]">
              {pct}% match
            </span>
          )}
          {/* Chevron */}
          <svg
            xmlns="http://www.w3.org/2000/svg"
            className={`h-3.5 w-3.5 text-gray-500 transition-transform ${expanded ? 'rotate-180' : ''}`}
            viewBox="0 0 20 20"
            fill="currentColor"
          >
            <path
              fillRule="evenodd"
              d="M5.23 7.21a.75.75 0 011.06.02L10 11.168l3.71-3.938a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z"
              clipRule="evenodd"
            />
          </svg>
        </div>
      </div>

      {/* ---- Content (preview or full) ---- */}
      <p className="mt-1.5 text-[11px] leading-relaxed text-gray-400">
        {expanded ? content : preview}
      </p>
    </button>
  );
}
