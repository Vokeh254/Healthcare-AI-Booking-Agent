/**
 * useWebSocket — manages the WebSocket connection to the Backend chat endpoint.
 *
 * Connects to VITE_WS_URL/ws/chat/{sessionId}?token={token}
 * Exposes: { messages, sendMessage, isConnected, isTyping }
 * Handles reconnection with exponential backoff (max 5 retries).
 * Queues messages sent while disconnected and flushes on reconnect.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { v4 as uuidv4 } from "uuid";
import { ChatMessage, WebSocketEvent } from "../types";

const WS_URL = import.meta.env.VITE_WS_URL ?? "ws://localhost:8000/ws/chat";
const MAX_RETRIES = 5;
const BASE_BACKOFF_MS = 1000;

interface UseWebSocketReturn {
  messages: ChatMessage[];
  sendMessage: (text: string) => void;
  isConnected: boolean;
  isTyping: boolean;
}

export function useWebSocket(
  sessionId: string,
  token: string
): UseWebSocketReturn {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isConnected, setIsConnected] = useState(false);
  const [isTyping, setIsTyping] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const retryCountRef = useRef(0);
  const retryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const messageQueueRef = useRef<string[]>([]);

  const addMessage = useCallback((msg: Omit<ChatMessage, "id" | "timestamp">) => {
    setMessages((prev) => [
      ...prev,
      { ...msg, id: uuidv4(), timestamp: new Date() },
    ]);
  }, []);

  const flushQueue = useCallback((ws: WebSocket) => {
    while (messageQueueRef.current.length > 0) {
      const queued = messageQueueRef.current.shift();
      if (queued) ws.send(queued);
    }
  }, []);

  const connect = useCallback(() => {
    const url = `${WS_URL}/${sessionId}?token=${encodeURIComponent(token)}`;
    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => {
      setIsConnected(true);
      retryCountRef.current = 0;
      flushQueue(ws);
    };

    ws.onmessage = (event) => {
      let data: WebSocketEvent;
      try {
        data = JSON.parse(event.data);
      } catch {
        return;
      }

      switch (data.type) {
        case "typing_on":
          setIsTyping(true);
          break;
        case "typing_off":
          setIsTyping(false);
          break;
        case "bot_message":
          setIsTyping(false);
          addMessage({
            sender: "bot",
            type: data.buttons && data.buttons.length > 0 ? "quick_reply" : "text",
            text: data.text,
            buttons: data.buttons,
          });
          break;
        case "appointment_card":
          addMessage({
            sender: "bot",
            type: "appointment_card",
            card: data.data,
          });
          break;
        case "error":
          setIsTyping(false);
          addMessage({
            sender: "bot",
            type: "error",
            text: data.message ?? "An unexpected error occurred.",
          });
          break;
        default:
          break;
      }
    };

    ws.onerror = () => {
      setIsConnected(false);
      setIsTyping(false);
    };

    ws.onclose = () => {
      setIsConnected(false);
      setIsTyping(false);
      wsRef.current = null;

      if (retryCountRef.current < MAX_RETRIES) {
        const delay = BASE_BACKOFF_MS * Math.pow(2, retryCountRef.current);
        retryCountRef.current += 1;
        retryTimerRef.current = setTimeout(() => connect(), delay);
      } else {
        addMessage({
          sender: "bot",
          type: "error",
          text: "Connection lost. Please refresh the page to reconnect.",
        });
      }
    };
  }, [sessionId, token, addMessage, flushQueue]);

  useEffect(() => {
    connect();
    return () => {
      if (retryTimerRef.current) clearTimeout(retryTimerRef.current);
      wsRef.current?.close();
    };
  }, [connect]);

  const sendMessage = useCallback(
    (text: string) => {
      const payload = JSON.stringify({ type: "user_message", text, session_id: sessionId });
      addMessage({ sender: "user", type: "text", text });

      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(payload);
      } else {
        // Queue message — will flush on reconnect
        messageQueueRef.current.push(payload);
      }
    },
    [sessionId, addMessage]
  );

  return { messages, sendMessage, isConnected, isTyping };
}
