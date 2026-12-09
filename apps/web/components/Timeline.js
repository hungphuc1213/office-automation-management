"use client";
import { dur, hm, healthClass, healthText } from "@/lib/fmt";

const BAR = { on_track: "#16a34a", at_risk: "#d97706", overdue: "#dc2626", done: "#4f46e5" };

export default function Timeline({ data, onOpen }) {
  const tasks = data.tasks.filter((t) => !t.limited && t.status !== "cancelled");
  if (!tasks.length) return <div className="empty">Chưa có task nào trong phạm vi bạn được xem.</div>;
  const now = data.now;
  const starts = tasks.map((t) => t.started_at || t.created_at);
  const ends = tasks.flatMap((t) => [t.due_at || now, t.completed_at || t.eta || now, now]);
  const t0 = Math.floor((Math.min(...starts) - 600) / 1800) * 1800;
  const t1 = Math.ceil((Math.max(...ends) + 600) / 1800) * 1800;
  const pos = (ts) => Math.max(0, Math.min(100, ((ts - t0) / (t1 - t0)) * 100));
  const step = t1 - t0 > 6 * 3600 ? 3600 : 1800;
  const ticks = [];
  for (let x = t0; x <= t1; x += step) ticks.push(x);
  return (
    <section className="card tl">
      <div className="tl-inner">
        <div className="legend">
          <span><i style={{ width: 18, height: 10, borderRadius: 3, background: "#e8eaf3", display: "inline-block" }} />Khung kế hoạch (bắt đầu → hạn)</span>
          <span><i style={{ width: 18, height: 6, borderRadius: 3, background: "#16a34a", display: "inline-block" }} />Thực tế → dự kiến xong (màu theo tình trạng)</span>
          <span><i style={{ width: 2, height: 14, background: "#141824", display: "inline-block" }} />Hạn</span>
          <span><i style={{ width: 2, height: 14, background: "#dc2626", display: "inline-block" }} />Bây giờ</span>
        </div>
        <div style={{ display: "flex", gap: 16 }}>
          <div className="tl-label" />
          <div style={{ position: "relative", flexGrow: 1, height: 18 }}>
            {ticks.map((x) => <span key={x} style={{ position: "absolute", left: pos(x) + "%", transform: "translateX(-50%)", fontSize: 12, color: "var(--faint)" }}>{hm(x)}</span>)}
          </div>
        </div>
        {tasks.map((t) => {
          const s = t.started_at || now;
          const end = t.status === "done" ? t.completed_at : Math.max(t.eta || now, now);
          return (
            <div key={t.id}>
              <div className="tl-row" onClick={() => onOpen(t.id)} style={{ cursor: "pointer" }}>
                <div className="tl-label">
                  <div style={{ fontSize: 13, fontWeight: 600, lineHeight: 1.35 }}>{t.title}</div>
                  <div className="row" style={{ gap: 6, fontSize: 12, color: "var(--muted)", marginTop: 3 }}>
                    <span className="dot" style={{ background: t.color }} />{t.agent}
                    <span className={"chip " + healthClass(t.health, t.status)}>{healthText(t)}</span>
                  </div>
                </div>
                <div className="tl-track">
                  <div className="tl-win" style={{ left: pos(s) + "%", width: Math.max(0.5, pos(t.due_at) - pos(s)) + "%" }} />
                  <div className="tl-bar" style={{ background: t.status === "queued" ? "#9aa1b2" : BAR[t.health] || "#9aa1b2", left: pos(s) + "%", width: Math.max(0.8, pos(end) - pos(s)) + "%" }} />
                  <div className="tl-dl" style={{ left: pos(t.due_at) + "%" }} />
                  <div className="tl-now" style={{ left: pos(now) + "%" }} />
                </div>
              </div>
              <div style={{ paddingLeft: 256, fontSize: 12, color: "var(--muted)", marginTop: -4, paddingBottom: 6 }}>
                {t.started_at ? `Bắt đầu ${hm(t.started_at)} · đã chạy ${dur(t.elapsed_min)}` : "Chưa bắt đầu"} · {t.progress}% · Hạn {hm(t.due_at)}
                {t.status === "done" ? ` · Xong lúc ${hm(t.completed_at)}` : t.eta ? ` · Dự kiến xong ${hm(t.eta)}` : ""}
                {t.status === "blocked" ? ` · ${t.blocked_label}` : ""}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
