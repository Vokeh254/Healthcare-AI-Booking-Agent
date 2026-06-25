import React from "react";
import { QuickReply } from "../types";

interface QuickRepliesProps {
  buttons: QuickReply[];
  onSelect: (text: string) => void;
  disabled?: boolean;
}

const QuickReplies: React.FC<QuickRepliesProps> = ({ buttons, onSelect, disabled }) => {
  if (!buttons || buttons.length === 0) return null;

  return (
    <div
      role="group"
      aria-label="Quick reply options"
      className="flex gap-2 overflow-x-auto pb-1 pt-2 scrollbar-thin"
    >
      {buttons.map((btn) => (
        <button
          key={btn.payload}
          onClick={() => !disabled && onSelect(btn.title)}
          disabled={disabled}
          className={[
            "flex-shrink-0 px-4 py-2 rounded-full border text-sm font-semibold transition-all",
            "border-blue-300 text-blue-700 bg-blue-50",
            "hover:bg-blue-600 hover:text-white hover:border-blue-600 hover:shadow-md",
            "focus:outline-none focus:ring-2 focus:ring-blue-400",
            "active:scale-95",
            disabled ? "opacity-50 cursor-not-allowed" : "cursor-pointer",
          ].join(" ")}
          aria-label={`Quick reply: ${btn.title}`}
        >
          {btn.title}
        </button>
      ))}
    </div>
  );
};

export default QuickReplies;
