import React, { useState, useRef, useCallback } from 'react';

/**
 * DocumentUpload -- Prompt 7.4
 *
 * Drag-and-drop file upload zone with progress tracking and a document list.
 *
 * Props:
 *   documents - Array of { id, filename, status, progress? }
 *               status: "uploading" | "processing" | "ready" | "failed"
 *   onUpload  - (file: File) => void
 *   onDelete  - (docId) => void
 */

const ACCEPTED_TYPES = [
  'application/pdf',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  'text/plain',
  'text/markdown',
  'text/html',
  'text/csv',
];

const ACCEPTED_EXTENSIONS = ['.pdf', '.docx', '.txt', '.md', '.html', '.csv'];

function fileAccepted(file) {
  if (ACCEPTED_TYPES.includes(file.type)) return true;
  const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase();
  return ACCEPTED_EXTENSIONS.includes(ext);
}

export default function DocumentUpload({ documents = [], onUpload, onDelete }) {
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef(null);
  const dragCounterRef = useRef(0);

  /* ---- Drag handlers ---- */
  const handleDragEnter = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
    dragCounterRef.current += 1;
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
    dragCounterRef.current -= 1;
    if (dragCounterRef.current <= 0) {
      dragCounterRef.current = 0;
      setIsDragging(false);
    }
  }, []);

  const handleDragOver = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
  }, []);

  const processFiles = useCallback(
    (files) => {
      Array.from(files).forEach((file) => {
        if (fileAccepted(file)) {
          onUpload(file);
        }
      });
    },
    [onUpload],
  );

  const handleDrop = useCallback(
    (e) => {
      e.preventDefault();
      e.stopPropagation();
      setIsDragging(false);
      dragCounterRef.current = 0;
      if (e.dataTransfer.files?.length) {
        processFiles(e.dataTransfer.files);
      }
    },
    [processFiles],
  );

  const handleFileInput = (e) => {
    if (e.target.files?.length) {
      processFiles(e.target.files);
      e.target.value = ''; // reset so same file can be re-selected
    }
  };

  /* ---- Status badge rendering ---- */
  const statusBadge = (status) => {
    const map = {
      uploading: { label: 'Uploading', color: 'bg-yellow-500/20 text-yellow-400' },
      processing: { label: 'Processing', color: 'bg-blue-500/20 text-blue-400' },
      ready: { label: 'Ready', color: 'bg-green-500/20 text-green-400' },
      failed: { label: 'Failed', color: 'bg-red-500/20 text-red-400' },
    };
    const s = map[status] || map.processing;
    return (
      <span className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${s.color}`}>
        {s.label}
      </span>
    );
  };

  return (
    <div className="flex flex-col gap-4">
      {/* ---- Drop zone ---- */}
      <div
        onDragEnter={handleDragEnter}
        onDragLeave={handleDragLeave}
        onDragOver={handleDragOver}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed
                    px-6 py-8 transition-colors
                    ${
                      isDragging
                        ? 'drag-active border-[#3b82f6] bg-[#3b82f6]/10'
                        : 'border-[#2a2a3e] bg-[#1a1a2c] hover:border-[#3a3a52] hover:bg-[#1e1e30]'
                    }`}
      >
        {/* Upload cloud icon */}
        <svg
          xmlns="http://www.w3.org/2000/svg"
          className={`mb-3 h-10 w-10 ${isDragging ? 'text-[#3b82f6]' : 'text-gray-500'}`}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={1.5}
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M12 16.5V9.75m0 0 3 3m-3-3-3 3M6.75 19.5a4.5 4.5 0 01-1.41-8.775
               5.25 5.25 0 0110.233-2.33 3 3 0 013.758 3.848A3.752 3.752 0 0118 19.5H6.75z"
          />
        </svg>

        <p className="text-sm font-medium text-gray-300">
          {isDragging ? 'Drop files here' : 'Drag & drop files or click to browse'}
        </p>
        <p className="mt-1 text-xs text-gray-500">
          PDF, DOCX, TXT, MD, HTML, CSV
        </p>

        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept={ACCEPTED_EXTENSIONS.join(',')}
          onChange={handleFileInput}
          className="hidden"
        />
      </div>

      {/* ---- Document list ---- */}
      {documents.length > 0 && (
        <div className="flex flex-col gap-1">
          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wider text-gray-500">
            Documents
          </h3>
          {documents.map((doc) => (
            <div
              key={doc.id}
              className="flex items-center gap-3 rounded-lg bg-[#1a1a2c] px-3 py-2 transition-colors hover:bg-[#1e1e30]"
            >
              {/* File icon */}
              <svg
                xmlns="http://www.w3.org/2000/svg"
                className="h-4 w-4 shrink-0 text-gray-500"
                viewBox="0 0 20 20"
                fill="currentColor"
              >
                <path
                  fillRule="evenodd"
                  d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4z"
                  clipRule="evenodd"
                />
              </svg>

              {/* Filename */}
              <span className="flex-1 truncate text-sm text-gray-300">
                {doc.filename}
              </span>

              {/* Upload progress bar */}
              {doc.status === 'uploading' && (
                <div className="w-20 h-1.5 rounded-full bg-[#2a2a3e] overflow-hidden">
                  <div
                    className="h-full rounded-full bg-[#3b82f6] transition-all duration-300"
                    style={{ width: `${doc.progress || 0}%` }}
                  />
                </div>
              )}

              {/* Status badge */}
              {statusBadge(doc.status)}

              {/* Delete button */}
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onDelete(doc.id);
                }}
                className="flex h-6 w-6 items-center justify-center rounded text-gray-500
                           transition-colors hover:bg-red-500/20 hover:text-red-400
                           focus:outline-none"
                aria-label={`Delete ${doc.filename}`}
              >
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  className="h-3.5 w-3.5"
                  viewBox="0 0 20 20"
                  fill="currentColor"
                >
                  <path
                    fillRule="evenodd"
                    d="M9 2a1 1 0 00-.894.553L7.382 4H4a1 1 0 000 2v10a2 2 0 002 2h8a2 2 0 002-2V6a1 1 0 100-2h-3.382l-.724-1.447A1 1 0 0011 2H9zM7 8a1 1 0 012 0v6a1 1 0 11-2 0V8zm5-1a1 1 0 00-1 1v6a1 1 0 102 0V8a1 1 0 00-1-1z"
                    clipRule="evenodd"
                  />
                </svg>
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
