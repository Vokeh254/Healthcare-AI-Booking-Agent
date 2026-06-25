/** Shared TypeScript types for the chat UI. */

export type MessageSender = "user" | "bot";

export interface QuickReply {
  title: string;
  payload: string;
}

export interface AppointmentCardData {
  appointment_id: string;
  doctor_name: string;
  specialty: string;
  date: string;
  time: string;
  status: string;
}

export type MessageType =
  | "text"
  | "quick_reply"
  | "appointment_card"
  | "error"
  | "typing";

export interface ChatMessage {
  id: string;
  sender: MessageSender;
  type: MessageType;
  text?: string;
  buttons?: QuickReply[];
  card?: AppointmentCardData;
  timestamp: Date;
}

export type WebSocketEventType =
  | "bot_message"
  | "typing_on"
  | "typing_off"
  | "error"
  | "appointment_card";

export interface WebSocketEvent {
  type: WebSocketEventType;
  text?: string;
  buttons?: QuickReply[];
  data?: AppointmentCardData;
  message?: string;
  code?: number;
}
