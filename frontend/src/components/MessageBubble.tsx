import React from "react";
import { formatDistanceToNow } from "date-fns";
import { ChatMessage } from "../types";
import QuickReplies from "./QuickReplies";

interface MessageBubbleProps {
  message: ChatMessage;
  onQuickReply: (text: string) => void;
  isLatest?: boolean;
}

const MessageBubble: React.FC<MessageBubbleProps> = ({
  message,
  onQuickReply,
  isLatest = false,
}) => {
  const isUser = message.sender === "user";
  const timeAgo = formatDistanceToNow(message.timestamp, { addSuffix: true });

  /* ── Appointment confirmation card ── */
  if (message.type === "appointment_card" && message.card) {
    const card = message.card;
    return (
      <article
        aria-label={`Appointment confirmation for ${card.doctor_name}`}
        className="max-w-sm my-2"
      >
        {/* Card header */}
        <div
          className="rounded-t-2xl px-4 py-3 flex items-center gap-2"
          style={{ background: "linear-gradient(135deg, #1e3a8a 0%, #2563eb 100%)" }}
        >
          <div className="w-8 h-8 rounded-xl bg-white/20 flex items-center justify-center">
            <span className="text-base" aria-hidden="true">📋</span>
          </div>
          <div>
            <p className="text-white font-bold text-sm leading-tight">Appointment Confirmed</p>
            <p className="text-blue-200 text-xs">Booking #&nbsp;
              <span className="font-mono">{card.appointment_id.slice(0, 8)}</span>
            </p>
          </div>
          <span className="ml-auto text-emerald-300 text-lg" aria-hidden="true">✓</span>
        </div>

        {/* Card body */}
        <div className="bg-white rounded-b-2xl shadow-md border border-blue-50 px-4 py-3 space-y-2">
          {[
            { icon: "👩‍⚕️", label: "Doctor", value: card.doctor_name },
            { icon: "🔬", label: "Specialty", value: card.specialty },
            { icon: "📅", label: "Date", value: card.date },
            { icon: "⏰", label: "Time", value: card.time },
          ].map(({ icon, label, value }) => (
            <div key={label} className="flex items-center gap-3">
              <span className="text-base w-6 text-center flex-shrink-0" aria-hidden="true">{icon}</span>
              <span className="text-xs text-slate-400 w-16 flex-shrink-0">{label}</span>
              <span className="text-sm font-semibold text-slate-700 capitalize">{value}</span>
            </div>
          ))}

          <div className="flex items-center gap-2 mt-3 pt-3 border-t border-slate-100">
            <div className="w-2 h-2 rounded-full bg-emerald-400" />
            <p className="text-xs text-emerald-600 font-semibold">
              Status: {card.status}
            </p>
            <span className="ml-auto text-xs text-slate-400">{timeAgo}</span>
          </div>
        </div>
      </article>
    );
  }

  /* ── Error message ── */
  if (message.type === "error") {
    return (
      <div
        role="alert"
        className="flex items-start gap-2 max-w-xs my-1 bg-red-50 border border-red-100 rounded-2xl px-4 py-3"
      >
        <span className="text-red-400 text-base mt-0.5 flex-shrink-0" aria-hidden="true">⚠️</span>
        <div>
          <p className="text-red-700 text-sm leading-relaxed">{message.text}</p>
          <p className="text-xs text-red-300 mt-1">{timeAgo}</p>
        </div>
      </div>
    );
  }

  /* ── Regular text / quick-reply message ── */
  return (
    <div className={`flex flex-col ${isUser ? "items-end" : "items-start"} my-1`}>
      {/* Bot avatar dot */}
      {!isUser && (
        <div className="flex items-end gap-2">
          <div className="w-7 h-7 rounded-xl bg-blue-600 flex items-center justify-center mb-1 flex-shrink-0 shadow-sm">
            <span className="text-xs text-white" aria-hidden="true">🏥</span>
          </div>
          <div
            className="max-w-xs sm:max-w-sm px-4 py-3 rounded-2xl rounded-bl-none text-sm leading-relaxed bg-white text-slate-800 shadow-sm border border-slate-100"
            aria-label={`Agent message: ${message.text}`}
          >
            {message.text}
          </div>
        </div>
      )}

      {/* User bubble */}
      {isUser && (
        <div
          className="max-w-xs sm:max-w-sm px-4 py-3 rounded-2xl rounded-br-none text-sm leading-relaxed text-white shadow-sm"
          style={{ background: "linear-gradient(135deg, #2563eb 0%, #3b82f6 100%)" }}
          aria-label={`Your message: ${message.text}`}
        >
          {message.text}
        </div>
      )}

      {/* Quick reply buttons (bot only, latest message) */}
      {!isUser && message.type === "quick_reply" && message.buttons && (
        <div className="ml-9">
          <QuickReplies
            buttons={message.buttons}
            onSelect={onQuickReply}
            disabled={!isLatest}
          />
        </div>
      )}

      <time
        dateTime={message.timestamp.toISOString()}
        className={`text-xs text-slate-400 mt-0.5 ${isUser ? "pr-1" : "pl-9"}`}
        aria-label={`Sent ${timeAgo}`}
      >
        {timeAgo}
      </time>
    </div>
  );
};

export default MessageBubble;
