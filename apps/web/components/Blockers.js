"use client";
import { useState } from "react";
import { dur, hm } from "@/lib/fmt";

const GROUPS = [
  ["approval", "chờ duyệt", "#b45309"], ["waiting_dependency", "chờ phòng ban khác", "#6d28d9"], ["loop_detected", "agent lặp lại", "#dc2626"],
  ["waiting_owner_input", "cần Owner bổ sung", "#c2410c"], ["tool_error", "lỗi kết nối / model", "#dc2626"], ["stalled", "không có tiến độ", "#c2410c"],
];

function BlockerCard({ b, onAction, onOpen, goto, dashes }) {
  const [hint, setHint] = useState("");
  const [open, setOpen] = useState(false);
  const needsHint = b.actions.some((x) => x.needs_hint);
  const t = b.task;
  function run(x) {
    if (x.action === "goto_approvals") return goto("approvals");
    if (x.needs_hint && !open) { setOpen(true); return; }
    onAction(t.id, x.action, hint);
  }
  return (
    <article className="card" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      <div className="row">
        <span className={"reason r-" + b.reason}>{b.reason_label}</span>
        <button onClick={() => onOpen(t.id)} style={{ border: 0, background: "none", padding: 0, fontWeight: 700, fontSize: 15, textAlign: "left" }}>{t.title}</button>
        <span style={{ fontSize: 13, fontWeight: 600, color: t.color }}>· {t.agent}</span>
      </div>
      <div style={{ fontSize: 14, lineHeight: 1.5 }}>{b.detail}</div>
      {(dashes || []).length > 0 && (
        <div className="row">
          {dashes.map((d) => (
            <button key={d.id} className="btn sm" onClick={() => window.dispatchEvent(new CustomEvent("open-dashboard", { detail: d.id }))}>📊 Xem dashboard: {d.title}</button>
          ))}
        </div>
      )}
      <div className="facts">
        <span>Đã kẹt: <b>{dur(b.since_min)}</b></span>
        <span>Đang chặn: <b>{b.impact} việc khác</b></span>
        <span>Hạn: <b>{hm(t.due_at)}{t.health === "overdue" ? " (đã trễ)" : ""}</b></span>
        <span>Ai gỡ: <b>{b.who}</b></span>
        <span>Cấp xử lý: <b>{b.escalation}</b></span>
      </div>
      {open && needsHint && (
        <div>
          <label htmlFor={"hint-" + t.id} style={{ fontSize: 13, fontWeight: 600 }}>Gợi ý / chỉ dẫn cho agent</label>
          <textarea id={"hint-" + t.id} className="note" value={hint} onChange={(e) => setHint(e.target.value)}
            placeholder={b.reason === "loop_detected" ? "vd: Dùng bảng giá 2026, chỉ tra một lần" : "vd: Ưu tiên ứng viên có kinh nghiệm MISA"} />
        </div>
      )}
      <div className="row">
        {b.actions.map((x) => (
          <button key={x.action} className={"btn sm" + (x.danger ? " danger" : x.action === "goto_approvals" || x.needs_hint ? " primary" : "")} onClick={() => run(x)}>
            {open && x.needs_hint ? "Gửi & " + x.label.toLowerCase() : x.label}
          </button>
        ))}
        {b.locked && <span className="muted" style={{ fontSize: 13 }}>Chờ Owner xử lý</span>}
      </div>
    </article>
  );
}

export default function Blockers({ data, onAction, onOpen, goto }) {
  const counts = {};
  data.blockers.forEach((b) => { counts[b.reason] = (counts[b.reason] || 0) + 1; });
  return (
    <>
      <div className="row">
        {GROUPS.filter(([k]) => counts[k]).map(([k, l, c]) => (
          <span key={k} className="pill" style={{ height: 34, borderRadius: 999 }}><b style={{ color: c }}>{counts[k]}</b> {l}</span>
        ))}
      </div>
      {data.blockers.length === 0 && <div className="empty">Không có việc nào bị kẹt trong phạm vi bạn được xem.</div>}
      {data.blockers.map((b) => <BlockerCard key={b.task.id} b={b} onAction={onAction} onOpen={onOpen} goto={goto} dashes={data.dashboards ? data.dashboards.by_task[b.task.id] : []} />)}
    </>
  );
}
