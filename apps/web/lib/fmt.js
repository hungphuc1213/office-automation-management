export function hm(ts) {
  if (!ts) return "";
  const d = new Date(ts * 1000);
  return d.toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Ho_Chi_Minh" });
}

export function dur(min) {
  if (min > 0 && min < 1) return "<1 phút";
  const m = Math.max(0, Math.round(min || 0));
  if (m >= 60) return `${Math.floor(m / 60)}h${String(m % 60).padStart(2, "0")}`;
  return `${m} phút`;
}

export const HEALTH_LABEL = { on_track: "Đúng tiến độ", at_risk: "Có rủi ro", overdue: "Trễ hạn", done: "Hoàn thành" };

export function healthClass(h, status) {
  if (status === "cancelled") return "h-none";
  if (status === "queued" && h === "on_track") return "h-none";
  return "h-" + (h || "none");
}

export function healthText(t) {
  if (!t) return "";
  if (t.status === "cancelled") return "Đã huỷ";
  if (t.status === "queued" && t.health === "on_track") return "Chưa bắt đầu";
  return HEALTH_LABEL[t.health] || "";
}

export const STATUS_COLOR = {
  running: "#2563eb", waiting_approval: "#b45309", blocked: "#c2410c", queued: "#6b7180",
  done: "#15803d", cancelled: "#6b7180", failed: "#b91c1c", idle: "#6b7180", paused: "#6b7180",
};
