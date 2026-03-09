import React from 'react';

/**
 * StreamingText -- Prompt 7.6
 *
 * Renders a block of text with a blinking cursor appended while the
 * stream is still active. When streaming completes the cursor disappears.
 *
 * Props:
 *   text        - The accumulated text so far (string)
 *   isStreaming  - Whether tokens are still arriving
 */
export default function StreamingText({ text = '', isStreaming = false }) {
  return (
    <span className="whitespace-pre-wrap break-words">
      {text}
      {isStreaming && (
        <span
          className="cursor-blink ml-0.5 inline-block h-[1.1em] w-[2px] translate-y-[2px] bg-gray-300"
          aria-hidden="true"
        />
      )}
    </span>
  );
}
