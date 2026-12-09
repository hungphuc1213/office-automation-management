"use client";
// Workspace toàn màn hình: từng bước của quy trình, agent chuyên trách, dữ liệu thật agent đã xử lý
import { useEffect, useState } from "react";
import { call } from "@/lib/api";
import { dur, hm, healthClass, healthText } from "@/lib/fmt";
import Artifact from "@/components/Artifacts";

const ICON = { "step.completed": "✓", "approval.requested": "!", "approval.resolved": "✔", "task.blocked": "■", "task.loop_detected": "↻",
  "handoff.sent": "→", "handoff.received": "←", "task.completed": "★", "task.escalated": "↑", "tool.called": "·", "task.unblocked": "▶" };

export default function TaskDrawer({ id, token, version, onClose, onOpen }) {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  const [picked, setPicked] = useState(null); // bước người xem chọn; null = tự theo bước hiện tại
  const [showLog, setShowLog] = useState(false);

  useEffect(() => { setPicked(null); }, [id]);
  useEffect(() => {
    let alive = true;
    call("/tasks/" + id, { token }).then((x) => alive && setD(x)).catch((e) => alive && setError(e.message));
    return () => { alive = false; };
  }, [id, token, version]);
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const t = d && d.task;
  const steps = (t && t.steps) || [];
  const current = steps.find((s) => ["now", "approval", "stuck"].includes(s.state)) || [...steps].reverse().find((s) => s.state === "done") || steps[0];
  const sel = picked != null ? steps.find((s) => s.i === picked) : current;
  const calls = d && sel ? d.tool_calls.filter((c) => c.step_index === sel.i && c.output) : [];
  const stepMeta = d && sel ? d.steps.find((s) => s.step_index === sel.i) : null;

  return (
    <div className="drawer-bg" onClick={onClose}>
      <aside className="workspace" onClick={(e) => e.stopPropagation()} aria-label="Workspace của quy trình">
        <header className="ws-head" style={{ "--c": t ? t.color : "#4f46e5" }}>
          {t && <div className="avatar" style={{ background: t.color, width: 44, height: 44, fontSize: 15 }}>{t.short || "?"}</div>}
          <div style={{ flex: 1, minWidth: 0 }}>
            <h2 style={{ fontSize: 22 }}>{t ? t.title : "Đang tải…"}</h2>
            {t && !d.limited && (
              <div className="times" style={{ marginTop: 4 }}>
                <span><b>{t.agent}</b> · {t.dept_name}</span>
                <span>Trạng thái <b>{t.status_label}</b></span>
                <span>Đã chạy <b>{t.started_at ? dur(t.elapsed_min) : "—"}</b></span>
                <span>Hạn <b>{hm(t.due_at)}</b></span>
                <span>{t.status === "done" ? "Xong lúc" : "Dự kiến xong"} <b>{hm(t.status === "done" ? t.completed_at : t.eta) || "—"}</b></span>
              </div>
            )}
          </div>
          {t && <span className={"chip " + healthClass(t.health, t.status)} style={{ fontSize: 14 }}>{healthText(t)}</span>}
          <button className="btn" onClick={onClose}>Đóng (Esc)</button>
        </header>

        {error && <div className="preview" style={{ color: "var(--bad)", margin: 20 }}>{error}</div>}
        {t && d.limited && <div className="card" style={{ margin: 20 }}>Việc của phòng ban khác, có bàn giao với phòng bạn. Bạn chỉ được xem tóm tắt: {t.status_label} · {t.progress}% · hạn {hm(t.due_at)}.</div>}

        {t && !d.limited && (
          <div className="ws-body">
            <nav className="ws-steps" aria-label="Các bước">
              <div className="muted" style={{ fontSize: 12, fontWeight: 700, padding: "0 6px 8px" }}>QUY TRÌNH · {steps.length} BƯỚC</div>
              {steps.map((s) => (
                <button key={s.i} className={"ws-step " + s.state + (sel && sel.i === s.i ? " sel" : "")} style={{ "--c": t.color }} onClick={() => setPicked(s.i)}>
                  <span className="n">{s.state === "done" ? "✓" : s.state === "approval" ? "!" : s.state === "stuck" ? "■" : s.i + 1}</span>
                  <span style={{ flex: 1, minWidth: 0 }}>
                    <b>{s.label}</b>
                    <small>{s.role ? "Agent: " + s.role : ""}</small>
                  </span>
                  <span className="muted" style={{ fontSize: 12 }}>{s.state === "done" && s.minutes != null ? dur(s.minutes) : s.state === "now" ? "đang làm" : s.state === "approval" ? "chờ duyệt" : s.state === "stuck" ? "kẹt" : `~${s.expected}′`}</span>
                </button>
              ))}
              {picked != null && <button className="btn sm" style={{ margin: 8 }} onClick={() => setPicked(null)}>↺ Theo dõi bước hiện tại</button>}
              {t.status === "blocked" && <div className="doing bad" style={{ margin: 8 }}><b>{t.blocked_label}</b><span className="grow">{t.blocked_detail}</span></div>}
              {t.summary && <div className="doing" style={{ margin: 8 }}><b>Kết quả</b><span className="grow">{t.summary}</span></div>}
            </nav>

            <section className="ws-main">
              {sel && (
                <>
                  <div className="ws-role" style={{ "--c": t.color }}>
                    <div>
                      <div className="muted" style={{ fontSize: 12, fontWeight: 700 }}>BƯỚC {sel.i + 1}/{steps.length}{sel.gate ? " · CẦN DUYỆT " + sel.gate : ""}</div>
                      <h3 style={{ fontSize: 20, margin: "2px 0" }}>{sel.label}</h3>
                      <div style={{ fontSize: 14 }}>Agent chuyên trách: <b>{sel.role || t.agent}</b>{sel.role && d.role_guides[sel.role] ? " — " + d.role_guides[sel.role] : ""}</div>
                    </div>
                    <div className="muted" style={{ fontSize: 13, textAlign: "right" }}>
                      {stepMeta && stepMeta.started_at ? <>Bắt đầu {hm(stepMeta.started_at)}<br /></> : null}
                      {stepMeta && stepMeta.completed_at ? <>Xong {hm(stepMeta.completed_at)}</> : sel.state === "todo" ? `Dự kiến ~${sel.expected} phút` : "Đang thực hiện"}
                    </div>
                  </div>
                  {calls.length === 0 && (
                    <div className="empty">{sel.state === "todo" ? "Bước này chưa bắt đầu." : sel.state === "approval" ? "Agent đã đề xuất và đang chờ duyệt. Mở hàng chờ duyệt để quyết định." : "Agent đang xử lý bước này…"}</div>
                  )}
                  {calls.map((c) => <Artifact key={c.id} call={c} />)}
                </>
              )}

              {d.children.length > 0 && (
                <div className="art">
                  <div className="art-title">Việc con do Chief of Staff giao</div>
                  {d.children.map((c) => (
                    <button key={c.id} className="who" style={{ marginTop: 6 }} onClick={() => onOpen(c.id)}>
                      <span className="dot" style={{ background: c.color }} />
                      <span style={{ flexGrow: 1 }}>{c.title}<br /><span className="muted" style={{ fontSize: 12 }}>{c.agent} · {c.status_label} · Hạn {hm(c.due_at)}</span></span>
                      <span className={"chip " + healthClass(c.health, c.status)}>{healthText(c)}</span>
                    </button>
                  ))}
                </div>
              )}

              <div className="art">
                <button className="btn sm" onClick={() => setShowLog(!showLog)}>{showLog ? "Ẩn" : "Xem"} nhật ký đầy đủ ({d.events.length})</button>
                {showLog && d.events.map((e) => (
                  <div key={e.id} className="feed-item"><time>{hm(e.created_at)}</time><span><b style={{ width: 14, display: "inline-block" }}>{ICON[e.type] || "•"}</b> {e.message}</span></div>
                ))}
              </div>
            </section>
          </div>
        )}
      </aside>
    </div>
  );
}
