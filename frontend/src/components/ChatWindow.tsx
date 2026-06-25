/**
 * ChatWindow — ElizaCare-inspired healthcare booking chat interface.
 *
 * Design language: clean white cards, deep blue header, indigo accents,
 * rounded pill inputs, subtle shadows — inspired by modern healthcare apps.
 */
import React, { useEffect, useRef, useState } from "react";
import { v4 as uuidv4 } from "uuid";
import { useWebSocket } from "../hooks/useWebSocket";
import MessageBubble from "./MessageBubble";
import TypingIndicator from "./TypingIndicator";

const SESSION_KEY = "clinic_booking_session_id";
const TOKEN_KEY = "clinic_booking_token";

function getOrCreateSessionId(): string {
  let id = localStorage.getItem(SESSION_KEY);
  if (!id) {
    id = uuidv4();
    localStorage.setItem(SESSION_KEY, id);
  }
  return id;
}

function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) ?? "";
}

interface ChatWindowProps {
  onBack?: () => void;
}

const ChatWindow: React.FC<ChatWindowProps> = ({ onBack }) => {
  const [sessionId] = useState<string>(getOrCreateSessionId);
  const [token] = useState<string>(getToken);
  const [inputText, setInputText] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const { messages, sendMessage, isConnected, isTyping } = useWebSocket(
    sessionId,
    token
  );

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isTyping]);

  const handleSend = () => {
    const text = inputText.trim();
    if (!text) return;
    sendMessage(text);
    setInputText("");
    inputRef.current?.focus();
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <main
      className="flex flex-col h-screen max-w-md mx-auto bg-slate-50"
      style={{ fontFamily: "'Inter', system-ui, sans-serif" }}
      aria-label="Healthcare booking chat"
    >
      {/* ── Header ── */}
      <header
        className="relative flex items-center px-4 pt-12 pb-5 shadow-lg overflow-hidden"
        style={{ background: "linear-gradient(135deg, #1e3a8a 0%, #2563eb 60%, #3b82f6 100%)" }}
      >
        {/* Background decorative circles */}
        <div className="absolute -top-6 -right-6 w-32 h-32 rounded-full opacity-10 bg-white" />
        <div className="absolute -bottom-8 right-12 w-24 h-24 rounded-full opacity-10 bg-white" />

        {/* Back button */}
          {onBack && (
            <button
              onClick={onBack}
              aria-label="Back to home"
              className="relative z-10 w-9 h-9 rounded-xl bg-white/10 flex items-center justify-center mr-2 hover:bg-white/20 transition-colors focus:outline-none focus:ring-2 focus:ring-white/40 flex-shrink-0"
            >
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" className="w-5 h-5 text-white" aria-hidden="true">
                <path fillRule="evenodd" d="M7.72 12.53a.75.75 0 010-1.06l7.5-7.5a.75.75 0 111.06 1.06L9.31 12l6.97 6.97a.75.75 0 11-1.06 1.06l-7.5-7.5z" clipRule="evenodd" />
              </svg>
            </button>
          )}

          {/* Avatar */}
          <div className="relative z-10 w-12 h-12 rounded-2xl bg-white/20 backdrop-blur-sm flex items-center justify-center mr-3 flex-shrink-0 shadow-inner">
            <span className="text-2xl" aria-hidden="true">🏥</span>
          </div>

        {/* Title block */}
        <div className="relative z-10 flex-1 min-w-0">
          <h1 className="text-white font-bold text-base leading-tight tracking-tight">
            ClinicCare
          </h1>
          <p className="text-blue-200 text-xs mt-0.5 font-medium">
            Book a Doctor Today
          </p>
        </div>

        {/* Status pill */}
        <div
          className={[
            "relative z-10 flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold",
            isConnected
              ? "bg-emerald-400/20 text-emerald-200 border border-emerald-400/30"
              : "bg-amber-400/20 text-amber-200 border border-amber-400/30",
          ].join(" ")}
          role="status"
          aria-label={isConnected ? "Connected" : "Reconnecting"}
        >
          <span
            className={[
              "w-1.5 h-1.5 rounded-full",
              isConnected ? "bg-emerald-400" : "bg-amber-400 animate-pulse",
            ].join(" ")}
          />
          {isConnected ? "Online" : "Connecting…"}
        </div>
      </header>

      {/* ── Quick action chips (shown only when no messages) ── */}
      {messages.length === 0 && (
        <div className="px-4 pt-5 pb-2">
          {/* Welcome card */}
          <div className="bg-white rounded-2xl shadow-sm border border-blue-50 p-4 mb-4">
            <p className="text-slate-500 text-xs font-semibold uppercase tracking-wide mb-1">
              Welcome 👋
            </p>
            <p className="text-slate-800 font-bold text-base leading-snug">
              Find &amp; Book a Doctor
            </p>
            <p className="text-slate-500 text-sm mt-1">
              Tell me what you need — I'll help you schedule an appointment with the right specialist.
            </p>
          </div>

          {/* Specialty quick chips */}
          <p className="text-slate-500 text-xs font-semibold uppercase tracking-wide mb-2 px-1">
            Search by Specialist
          </p>
          <div className="flex flex-wrap gap-2">
            {[
              { icon: "❤️", label: "Cardiologist" },
              { icon: "🧠", label: "Neurologist" },
              { icon: "🦴", label: "Orthopedic" },
              { icon: "👁️", label: "Ophthalmologist" },
              { icon: "🦷", label: "Dentist" },
              { icon: "🩺", label: "General" },
            ].map(({ icon, label }) => (
              <button
                key={label}
                onClick={() => sendMessage(`I need a ${label}`)}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-blue-50 border border-blue-100 text-blue-700 text-sm font-medium hover:bg-blue-100 hover:border-blue-200 transition-colors focus:outline-none focus:ring-2 focus:ring-blue-400"
              >
                <span aria-hidden="true">{icon}</span>
                {label}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* ── Message list ── */}
      <section
        className="flex-1 overflow-y-auto px-4 py-3 space-y-1"
        aria-label="Chat messages"
        aria-live="polite"
        aria-atomic="false"
        aria-relevant="additions"
      >
        {messages.map((msg, idx) => (
          <MessageBubble
            key={msg.id}
            message={msg}
            onQuickReply={sendMessage}
            isLatest={idx === messages.length - 1}
          />
        ))}
        <TypingIndicator isTyping={isTyping} />
        <div ref={bottomRef} aria-hidden="true" />
      </section>

      {/* ── Input area ── */}
      <footer className="bg-white border-t border-slate-100 px-4 py-3 shadow-[0_-4px_16px_rgba(0,0,0,0.05)]">
        {!isConnected && (
          <p role="alert" className="text-amber-600 text-xs mb-2 text-center font-medium">
            ⚠️ Reconnecting — messages will queue and send automatically.
          </p>
        )}
        <div className="flex items-center gap-2">
          <label htmlFor="chat-input" className="sr-only">Type your message</label>
          <input
            id="chat-input"
            ref={inputRef}
            type="text"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask about doctors, slots…"
            autoComplete="off"
            aria-label="Type your message"
            maxLength={500}
            className="flex-1 rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-400 focus:border-transparent transition"
          />
          <button
            onClick={handleSend}
            disabled={!inputText.trim()}
            aria-label="Send message"
            className="w-11 h-11 rounded-2xl flex items-center justify-center bg-blue-600 text-white shadow-md hover:bg-blue-700 active:scale-95 transition-all focus:outline-none focus:ring-2 focus:ring-blue-400 disabled:opacity-40 disabled:cursor-not-allowed disabled:shadow-none flex-shrink-0"
          >
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" className="w-5 h-5" aria-hidden="true">
              <path d="M3.478 2.405a.75.75 0 00-.926.94l2.432 7.905H13.5a.75.75 0 010 1.5H4.984l-2.432 7.905a.75.75 0 00.926.94 60.519 60.519 0 0018.445-8.986.75.75 0 000-1.218A60.517 60.517 0 003.478 2.405z" />
            </svg>
          </button>
        </div>
      </footer>
    </main>
  );
};

export default ChatWindow;
