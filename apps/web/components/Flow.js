"use client";
import { dur, hm, healthClass, healthText } from "@/lib/fmt";

const HSTATUS = {
  pending: ["Chưa tới", "h-none", "Phòng trước chưa xong"], sent: ["Đã gửi", "h-done", "Đang chờ phòng sau nhận"],
  received: ["Đã nhận", "h-on_track", ""], overdue: ["Quá hạn", "h-overdue", "Phòng trước chưa bàn giao kịp hạn"],
};

function MiniSteps({ t }) {
  if (!t.steps) return null;
  return (
    <div style={{ display: "flex", gap: 3, marginTop: 8 }} aria-label="Tiến độ các bước">
      {t.steps.map((s) => (
        <span key={s.i} title={s.label} style={{
          flex: 1, height: 6, borderRadius: 3,
          background: s.state === "done" ? t.color : s.state === "now" ? t.color + "88" : s.state === "approval" ? "#f59e0b" : s.state === "stuck" ? "#dc2626" : "#e5e7ef",
        }} />
      ))}
    </div>
  );
}

function StageCard({ t, critical, onOpen }) {
  const doing = t.limited ? "" : t.status === "blocked" ? `${t.blocked_label}: ${t.blocked_detail}` : t.status === "waiting_approval" ? `Chờ duyệt: ${t.last_message || ""}` : t.status === "done" ? (t.summary || "Đã hoàn thành") : (t.last_message || t.step_label || "");
  return (
    <button className={"node" + (t.limited ? " limited" : "") + (critical ? " critical" : "")} onClick={() => onOpen(t.id)}
      style={{ width: "100%", borderColor: t.limited ? undefined : t.color, textAlign: "left", font: "inherit", color: "inherit" }}>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <span className="row" style={{ gap: 8, fontSize: 13, fontWeight: 700, color: t.limited ? "var(--faint)" : t.color }}>
          <span className="avatar" style={{ width: 28, height: 28, fontSize: 11, background: t.limited ? "#9aa1b2" : t.color }}>{t.short || "?"}</span>
          {t.dept_name} · {t.agent}
        </span>
        <span className={"chip " + healthClass(t.health, t.status)}>{t.status === "done" ? "Hoàn thành" : healthText(t)}</span>
      </div>
      <div style={{ fontSize: 15, fontWeight: 600, marginTop: 8 }}>{t.title}</div>
      <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
        {t.status_label} · {t.progress}% · Hạn {hm(t.due_at)}{!t.limited && t.started_at ? ` · đã chạy ${dur(t.elapsed_min)}` : ""}
      </div>
      {!t.limited && <MiniSteps t={t} />}
      {doing && <div style={{ fontSize: 13, marginTop: 8, lineHeight: 1.45 }}>{doing}</div>}
      {t.limited && <div style={{ fontSize: 12, color: "var(--faint)", marginTop: 8 }}>Phòng khác · bạn chỉ xem tóm tắt</div>}
    </button>
  );
}

function Handoff({ h }) {
  if (!h) return null;
  const [label, cls, why] = HSTATUS[h.status] || [h.status, "h-none", ""];
  return (
    <div style={{ display: "flex", gap: 12, alignItems: "stretch", padding: "4px 0 4px 22px" }}>
      <div style={{ width: 3, background: h.status === "received" ? "#7c3aed" : "#d5d9e3", borderRadius: 2 }} />
      <div className="card" style={{ flex: 1, padding: "10px 14px", background: "#fbfaff", borderColor: "#e9e5fb" }}>
        <div className="row" style={{ justifyContent: "space-between" }}>
          <span style={{ fontSize: 13 }}>
            <b style={{ color: h.from_color }}>{h.from}</b> <span aria-hidden="true">⟶</span> <b style={{ color: h.to_color }}>{h.to}</b> · bàn giao: <b>{h.what}</b>
          </span>
          <span className={"chip " + cls}>{label}</span>
        </div>
        <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
          Hạn bàn giao {hm(h.due_at)}
          {h.sent_at ? ` · gửi lúc ${hm(h.sent_at)}` : ""}
          {h.received_at ? ` · nhận lúc ${hm(h.received_at)} · chờ ${dur(h.wait_min)}` : ""}
          {why ? ` · ${why}` : ""}
        </div>
      </div>
    </div>
  );
}

export function ProjectStrip({ projects, onOpen, goto }) {
  const active = projects.filter((p) => p.chain.length >= 2 && p.chain.some((t) => !["done", "cancelled"].includes(t.status)));
  if (!active.length) return null;
  return (
    <section className="card" style={{ display: "flex", flexDirection: "column", gap: 12 }} aria-label="Phối hợp đang diễn ra">
      <div className="section-title">
        <h2>Phối hợp giữa các phòng ban</h2>
        <button className="btn sm" onClick={() => goto("flow")}>Xem chi tiết bàn giao</button>
      </div>
      {active.map((p) => (
        <div key={p.id}>
          <div className="muted" style={{ fontSize: 13, marginBottom: 8 }}>{p.title.replace(/^Điều phối:\s*/, "")}</div>
          <div className="row" style={{ gap: 6, flexWrap: "wrap" }}>
            {p.chain.map((t, i) => {
              const icon = t.status === "done" ? "✓" : t.status === "waiting_approval" ? "!" : t.status === "blocked" && t.blocked_reason === "waiting_dependency" ? "…" : t.status === "blocked" ? "■" : "●";
              const bg = t.status === "done" ? t.color : t.status === "waiting_approval" ? "#f59e0b" : t.status === "blocked" && t.blocked_reason !== "waiting_dependency" ? "#dc2626" : "#fff";
              const fg = ["done", "waiting_approval"].includes(t.status) || (t.status === "blocked" && t.blocked_reason !== "waiting_dependency") ? "#fff" : t.color;
              return (
                <span key={t.id} className="row" style={{ gap: 6, flexWrap: "nowrap" }}>
                  <button onClick={() => onOpen(t.id)} className="row" style={{ gap: 8, border: `2px solid ${t.limited ? "#d5d9e3" : t.color}`, background: "#fff", borderRadius: 999, padding: "6px 12px 6px 6px", font: "inherit", flexWrap: "nowrap" }}>
                    <span style={{ width: 24, height: 24, borderRadius: "50%", background: bg, color: fg, border: `2px solid ${t.color}`, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 12, fontWeight: 700 }}
                      className={t.status === "running" ? "pulse" : ""}>{icon}</span>
                    <span style={{ fontSize: 13, textAlign: "left" }}><b>{t.dept_name}</b><br /><span className="muted" style={{ fontSize: 12 }}>{t.status_label} · {t.progress}%</span></span>
                  </button>
                  {i < p.chain.length - 1 && <span aria-hidden="true" style={{ color: "var(--faint)", fontSize: 18 }}>⟶</span>}
                </span>
              );
            })}
          </div>
        </div>
      ))}
    </section>
  );
}

export default function Flow({ data, onOpen }) {
  const multi = data.projects.filter((p) => p.chain.length >= 2);
  if (!multi.length) {
    return <div className="empty">Chưa có việc nào cần nhiều phòng ban phối hợp. Thử giao cho Chief of Staff: "Tuyển 1 kế toán tổng hợp tháng 12, ngân sách 15 triệu" hoặc "Sales báo giá cho khách rồi finance ghi nhận chi phí".</div>;
  }
  const projects = [...multi].sort((a, b) => (b.root?.created_at || 0) - (a.root?.created_at || 0));
  return (
    <>
      {projects.map((p) => {
        const handoffs = data.handoffs.filter((h) => h.project_id === p.id);
        const byTo = {};
        handoffs.forEach((h) => { byTo[h.to_dept + ":" + h.id] = h; });
        // sắp các việc theo thứ tự phụ thuộc: việc không phụ thuộc trước
        const order = [...p.chain].sort((a, b) => (a.depends_on || []).length - (b.depends_on || []).length || a.due_at - b.due_at);
        const parallel = order.filter((t) => !(t.depends_on || []).length).length > 1;
        return (
          <section key={p.id} className="card" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <div className="section-title">
              <h2>{p.title.replace(/^Điều phối:\s*/, "")}</h2>
              <span className="muted">{p.root ? `Chief of Staff · ${p.root.status_label} · ${p.root.progress}%` : "Project nhiều phòng ban"}</span>
            </div>
            <p className="muted" style={{ margin: 0, fontSize: 13 }}>
              {parallel ? "Các phòng ban làm song song." : "Các phòng ban làm nối tiếp: phòng trước xong và bàn giao thì phòng sau mới bắt đầu."} Viền vàng = critical path (trễ ở đây là trễ cả project).
            </p>
            {order.map((t, i) => {
              const incoming = handoffs.find((h) => order.slice(0, i).some((x) => x.dept === h.from_dept) && h.to_dept === t.dept);
              return (
                <div key={t.id}>
                  {incoming && <Handoff h={incoming} />}
                  <div className="row" style={{ alignItems: "flex-start", flexWrap: "nowrap", gap: 12 }}>
                    <div style={{ width: 32, height: 32, borderRadius: "50%", background: "#0f1424", color: "#fff", display: "flex", alignItems: "center", justifyContent: "center", fontWeight: 700, flexShrink: 0, marginTop: 10 }}>{i + 1}</div>
                    <div style={{ flex: 1, minWidth: 0 }}><StageCard t={t} critical={p.critical_path.includes(t.id)} onOpen={onOpen} /></div>
                  </div>
                </div>
              );
            })}
          </section>
        );
      })}
    </>
  );
}
