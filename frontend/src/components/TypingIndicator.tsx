import React from "react";

interface TypingIndicatorProps {
  isTyping: boolean;
}

const TypingIndicator: React.FC<TypingIndicatorProps> = ({ isTyping }) => {
  if (!isTyping) return null;

  return (
    <div
      role="status"
      aria-label="Agent is typing"
      aria-live="polite"
      className="flex items-end gap-2 my-1"
    >
      {/* Bot avatar */}
      <div className="w-7 h-7 rounded-xl bg-blue-600 flex items-center justify-center flex-shrink-0 shadow-sm">
        <span className="text-xs text-white" aria-hidden="true">🏥</span>
      </div>
      {/* Typing bubble */}
      <div className="bg-white rounded-2xl rounded-bl-none px-4 py-3 shadow-sm border border-slate-100 flex items-center gap-1">
        {[0, 1, 2].map((i) => (
          <span
            key={i}
            className="w-2 h-2 bg-blue-400 rounded-full animate-bounce"
            style={{ animationDelay: `${i * 0.15}s` }}
          />
        ))}
        <span className="sr-only">Agent is typing…</span>
      </div>
    </div>
  );
};

export default TypingIndicator;
