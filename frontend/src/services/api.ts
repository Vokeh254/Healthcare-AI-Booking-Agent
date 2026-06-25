/**
 * api.ts — REST API helper for the clinic booking backend.
 * Reads VITE_API_URL from the environment.
 */

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api";

function getAuthHeader(): Record<string, string> {
  const token = localStorage.getItem("clinic_booking_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeader(),
      ...options.headers,
    },
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "Unknown error" }));
    throw new Error(error.detail ?? `HTTP ${response.status}`);
  }

  if (response.status === 204) return undefined as unknown as T;
  return response.json() as Promise<T>;
}

// ─── Auth ─────────────────────────────────────────────────────────────────────
export async function login(email: string, password: string) {
  const data = await request<{ access_token: string; expires_in: number }>(
    "/auth/token",
    {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }
  );
  localStorage.setItem("clinic_booking_token", data.access_token);
  return data;
}

// ─── Slots ───────────────────────────────────────────────────────────────────
export async function getSlots(params: {
  specialty?: string;
  doctor_id?: string;
  date_from?: string;
  date_to?: string;
}) {
  const qs = new URLSearchParams(
    Object.fromEntries(Object.entries(params).filter(([, v]) => v != null)) as Record<string, string>
  ).toString();
  return request(`/slots?${qs}`);
}

// ─── Appointments ─────────────────────────────────────────────────────────────
export async function getAppointment(id: string) {
  return request(`/appointments/${id}`);
}

export async function getPatientAppointments(patientId: string) {
  return request(`/appointments/patient/${patientId}`);
}
