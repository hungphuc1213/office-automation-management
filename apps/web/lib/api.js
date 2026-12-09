// Mặc định gọi cùng địa chỉ với web (/api/...), Next chuyển tiếp sang API — xem next.config.mjs
export const API = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");

const KEY = "aioffice_token";

export function loadToken() {
  try { return window.localStorage.getItem(KEY); } catch { return null; }
}
export function saveToken(t) {
  try { t ? window.localStorage.setItem(KEY, t) : window.localStorage.removeItem(KEY); } catch { /* bỏ qua */ }
}

export async function call(path, { method = "GET", body, token } = {}) {
  const res = await fetch(API + "/api" + path, {
    method,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: "Bearer " + token } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  let data = null;
  try { data = await res.json(); } catch { data = null; }
  if (!res.ok) {
    const err = new Error((data && data.error) || `Lỗi ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return data;
}

export function openStream(token, onEvent, onState) {
  const es = new EventSource(`${API}/api/stream?token=${encodeURIComponent(token)}`);
  es.onopen = () => onState(true);
  es.onerror = () => onState(false);
  es.onmessage = (m) => {
    try { onEvent(JSON.parse(m.data)); } catch { /* bỏ qua */ }
  };
  return es;
}
