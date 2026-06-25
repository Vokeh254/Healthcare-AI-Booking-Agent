/**
 * SplashScreen — ElizaCare-inspired landing screen.
 *
 * Mimics the design: full-bleed dark clinical background, large bold headline,
 * stacked avatar row, "Continue Booking" blue pill CTA, dark "Get Started" pill,
 * and a "Sign In" text link at the bottom.
 */
import React from "react";

interface SplashScreenProps {
  onContinue: () => void;
  onGetStarted: () => void;
}

const SplashScreen: React.FC<SplashScreenProps> = ({ onContinue, onGetStarted }) => {
  return (
    <div
      className="relative flex flex-col h-screen max-w-md mx-auto overflow-hidden select-none"
      style={{ fontFamily: "'Inter', system-ui, sans-serif" }}
    >
      {/* ── Background: dark teal clinical gradient with SVG scene ── */}
      <div
        className="absolute inset-0 z-0"
        style={{
          background: "linear-gradient(180deg, #1a3a4a 0%, #0f2d3d 35%, #0a1f2e 70%, #060f18 100%)",
        }}
        aria-hidden="true"
      >
        {/* Subtle ambient light — top centre glow mimicking a window / overhead light */}
        <div
          className="absolute top-0 left-1/2 -translate-x-1/2 w-72 h-72 rounded-full opacity-20"
          style={{ background: "radial-gradient(circle, #7ecfdf 0%, transparent 70%)" }}
        />

        {/* SVG illustration — doctor & patient silhouette scene */}
        <svg
          className="absolute bottom-48 left-0 right-0 mx-auto w-full max-w-sm opacity-30"
          viewBox="0 0 360 260"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          aria-hidden="true"
        >
          {/* Exam table */}
          <rect x="80" y="200" width="200" height="12" rx="6" fill="#2a5f75" />
          <rect x="100" y="180" width="160" height="22" rx="4" fill="#1e4a5e" />

          {/* Doctor (left) — simplified silhouette */}
          {/* Body */}
          <rect x="60" y="130" width="60" height="80" rx="10" fill="#2a6070" />
          {/* Lab coat lapels */}
          <path d="M75 130 L90 160 L105 130" fill="#3a7a90" />
          {/* Head */}
          <circle cx="90" cy="110" r="22" fill="#c8956c" />
          {/* Hair */}
          <path d="M68 103 Q90 80 112 103" fill="#2a1a0e" />
          {/* Stethoscope */}
          <path d="M78 150 Q70 175 82 185" stroke="#1a3040" strokeWidth="3" strokeLinecap="round" fill="none" />
          <circle cx="82" cy="186" r="5" fill="#1a3040" />
          {/* Clipboard */}
          <rect x="100" y="145" width="28" height="36" rx="3" fill="#e8e0d0" />
          <rect x="103" y="148" width="22" height="3" rx="1" fill="#9ca3af" />
          <rect x="103" y="154" width="18" height="2" rx="1" fill="#9ca3af" />
          <rect x="103" y="159" width="20" height="2" rx="1" fill="#9ca3af" />

          {/* Patient (right) — seated on exam table */}
          {/* Body */}
          <rect x="220" y="138" width="56" height="72" rx="10" fill="#2d4a6a" />
          {/* Head */}
          <circle cx="248" cy="118" r="22" fill="#b07850" />
          {/* Hair */}
          <path d="M226 110 Q248 88 270 110 Q270 96 248 90 Q226 96 226 110Z" fill="#1a0f08" />
          {/* Legs */}
          <rect x="228" y="205" width="18" height="30" rx="6" fill="#2d4a6a" />
          <rect x="252" y="205" width="18" height="30" rx="6" fill="#2d4a6a" />

          {/* Ambient floor shadow */}
          <ellipse cx="180" cy="235" rx="130" ry="8" fill="#000000" opacity="0.3" />
        </svg>

        {/* Vignette overlay — darkens edges for depth */}
        <div
          className="absolute inset-0"
          style={{
            background: "radial-gradient(ellipse at 50% 40%, transparent 30%, rgba(0,0,0,0.55) 100%)",
          }}
        />
      </div>

      {/* ── Status bar placeholder ── */}
      <div className="relative z-10 flex items-center justify-between px-6 pt-4 pb-2">
        <span className="text-white text-sm font-semibold tracking-wide">9:41</span>
        <div className="flex items-center gap-1.5">
          {/* Signal bars */}
          <svg width="17" height="12" viewBox="0 0 17 12" fill="white" aria-hidden="true">
            <rect x="0" y="8" width="3" height="4" rx="0.5" />
            <rect x="4.5" y="5" width="3" height="7" rx="0.5" />
            <rect x="9" y="2" width="3" height="10" rx="0.5" />
            <rect x="13.5" y="0" width="3" height="12" rx="0.5" opacity="0.3" />
          </svg>
          {/* WiFi */}
          <svg width="16" height="12" viewBox="0 0 16 12" fill="white" aria-hidden="true">
            <path d="M8 9.5a1.5 1.5 0 100 3 1.5 1.5 0 000-3z" />
            <path d="M3.5 6.5a6.5 6.5 0 019 0" stroke="white" strokeWidth="1.5" strokeLinecap="round" fill="none" />
            <path d="M1 4A10 10 0 0115 4" stroke="white" strokeWidth="1.5" strokeLinecap="round" fill="none" opacity="0.5" />
          </svg>
          {/* Battery */}
          <svg width="25" height="12" viewBox="0 0 25 12" fill="none" aria-hidden="true">
            <rect x="0.5" y="0.5" width="21" height="11" rx="2.5" stroke="white" strokeOpacity="0.35" />
            <rect x="2" y="2" width="16" height="8" rx="1.5" fill="white" />
            <path d="M23 4v4a2 2 0 000-4z" fill="white" fillOpacity="0.4" />
          </svg>
        </div>
      </div>

      {/* ── App name ── */}
      <div className="relative z-10 text-center pt-2 pb-1">
        <h1 className="text-white text-xl font-bold tracking-wide drop-shadow-lg">
          ClinicCare
        </h1>
      </div>

      {/* ── Spacer pushing content down ── */}
      <div className="flex-1" />

      {/* ── Hero text block ── */}
      <div className="relative z-10 px-8 pb-6 text-center">
        <div className="flex items-center justify-center gap-1 mb-3" aria-hidden="true">
          {/* Stacked avatar circles */}
          {["👨‍⚕️", "👩‍⚕️", "🧑‍⚕️"].map((emoji, i) => (
            <div
              key={i}
              className="w-10 h-10 rounded-full bg-slate-600/80 border-2 border-white/30 flex items-center justify-center text-lg shadow-lg"
              style={{ marginLeft: i > 0 ? "-10px" : "0", zIndex: 3 - i }}
            >
              {emoji}
            </div>
          ))}
        </div>

        <p
          className="text-white font-extrabold leading-tight drop-shadow-xl"
          style={{ fontSize: "clamp(1.75rem, 7vw, 2.25rem)", letterSpacing: "-0.02em" }}
        >
          Need a Doctor?{" "}
          <br />
          Book now
          <br />
          without queuing.
        </p>
      </div>

      {/* ── CTA buttons ── */}
      <div className="relative z-10 px-6 pb-4 flex flex-col gap-3">
        <button
          onClick={onContinue}
          className="w-full py-4 rounded-full text-white font-semibold text-base tracking-wide shadow-xl transition-all active:scale-95 focus:outline-none focus:ring-2 focus:ring-blue-400 focus:ring-offset-2 focus:ring-offset-transparent"
          style={{
            background: "linear-gradient(90deg, #2563eb 0%, #3b82f6 100%)",
            boxShadow: "0 8px 32px rgba(37,99,235,0.45)",
          }}
          aria-label="Continue Booking"
        >
          Continue Booking
        </button>

        <button
          onClick={onGetStarted}
          className="w-full py-4 rounded-full font-semibold text-base tracking-wide transition-all active:scale-95 focus:outline-none focus:ring-2 focus:ring-white/40"
          style={{
            background: "rgba(30,30,30,0.75)",
            color: "rgba(255,255,255,0.92)",
            backdropFilter: "blur(8px)",
            border: "1px solid rgba(255,255,255,0.12)",
          }}
          aria-label="Get Started"
        >
          Get Started
        </button>
      </div>

      {/* ── Sign in link ── */}
      <div className="relative z-10 text-center pb-8">
        <p className="text-white/50 text-sm">
          Already have an account?{" "}
          <button
            onClick={onGetStarted}
            className="text-white font-bold hover:underline focus:outline-none focus:underline"
          >
            Sign In
          </button>
        </p>
      </div>

      {/* Home indicator bar */}
      <div className="relative z-10 flex justify-center pb-3">
        <div className="w-32 h-1 rounded-full bg-white/30" />
      </div>
    </div>
  );
};

export default SplashScreen;
