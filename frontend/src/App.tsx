import React, { useState, useEffect } from "react";
import SplashScreen from "./components/SplashScreen";
import ChatWindow from "./components/ChatWindow";

const ONBOARDED_KEY = "clinic_onboarded";

type Screen = "splash" | "chat";

const App: React.FC = () => {
  // If user has been onboarded before, skip splash
  const [screen, setScreen] = useState<Screen>(() => {
    return localStorage.getItem(ONBOARDED_KEY) ? "chat" : "splash";
  });

  // Fade transition state
  const [fading, setFading] = useState(false);

  const goToChat = () => {
    setFading(true);
    setTimeout(() => {
      localStorage.setItem(ONBOARDED_KEY, "1");
      setScreen("chat");
      setFading(false);
    }, 350);
  };

  const goToSplash = () => {
    setFading(true);
    setTimeout(() => {
      setScreen("splash");
      setFading(false);
    }, 350);
  };

  // Keep screen height correct on mobile (100dvh)
  useEffect(() => {
    document.documentElement.style.setProperty("--vh", `${window.innerHeight * 0.01}px`);
    const handler = () =>
      document.documentElement.style.setProperty("--vh", `${window.innerHeight * 0.01}px`);
    window.addEventListener("resize", handler);
    return () => window.removeEventListener("resize", handler);
  }, []);

  return (
    <div
      className="h-screen overflow-hidden bg-slate-900"
      style={{ transition: "opacity 0.35s ease", opacity: fading ? 0 : 1 }}
    >
      {screen === "splash" ? (
        <SplashScreen onContinue={goToChat} onGetStarted={goToChat} />
      ) : (
        <ChatWindow onBack={goToSplash} />
      )}
    </div>
  );
};

export default App;
