"use client";
import { dur, hm, healthClass, healthText } from "@/lib/fmt";

const SOURCE = { schedule: "Theo lịch", email: "Email", form: "Form", manager: "Bạn giao", agent: "CoS giao" };
const ORDER = { waiting_approval: 0, blocked: 1, running: 2, queued: 3 };

function weight(t) {
  if (t.status === "blocked" && t.blocked_reason === "waiting_dependency") return 2.5; // chờ theo kế hoạch xếp sau việc đang chạy
  return ORDER[t.status] ?? 9;
}

export function DashLink({ d, small }) {
  return (
    <a className={"dash-link" + (small ? " sm" : "")} href={"/d/" + d.id} target="_blank" rel="noopener" onClick={(e) => e.stopPropagation()} title={d.title}>
      📊 {small ? "Mở dashboard" : d.title} ↗
    </a>
  );
}

export function ReportLink({ r, small }) {
  return (
    <a className={"dash-link rep" + (small ? " sm" : "")} href={"/r/" + r.id} target="_blank" rel="noopener" onClick={(e) => e.stopPropagation()} title={r.title}>
      📄 {small ? "Mở báo cáo" : r.title} ↗
    </a>
  );
}

function Stepper({ t, dash, reps }) {
  return (
    <div className="stepper" role="list" aria-label="Các bước">
      {t.steps.map((s) => (
        <div key={s.i} className={"st " + s.state} role="listitem">
          <span className="dotc">{s.state === "done" ? "✓" : s.state === "approval" ? "!" : s.state === "stuck" ? "■" : s.i + 1}</span>
          <span className="lb">{s.label}</span>
          {s.role && <span className="role">{s.role}</span>}
          {s.gate && s.state !== "done" && <span className="gate">Cần duyệt {s.gate}</span>}
          {s.role === "Dashboard Builder" && dash && dash[0] && <DashLink d={dash[0]} small />}
          {s.role === "Report Publisher" && reps && reps[0] && <ReportLink r={reps[0]} small />}
          <span className="du">
            {s.state === "done" && s.minutes != null ? dur(s.minutes) : s.state === "now" ? "đang làm…" : s.state === "approval" ? "chờ duyệt" : s.state === "stuck" ? "đang kẹt" : `~${s.expected}′`}
          </span>
        </div>
      ))}
    </div>
  );
}

function Doing({ t, goto }) {
  if (t.status === "waiting_approval") {
    return (
      <div className="doing warn">
        <b>Chờ duyệt</b><span className="grow">{t.last_message}</span>
        <button className="btn sm" onClick={(e) => { e.stopPropagation(); goto("approvals"); }}>Mở hàng chờ duyệt</button>
      </div>
    );
  }
  if (t.status === "blocked" && t.blocked_reason === "waiting_dependency") {
    return <div className="doing plan"><b>Chờ theo kế hoạch</b><span className="grow">{t.blocked_detail}</span></div>;
  }
  if (t.status === "blocked") {
    return (
      <div className="doing bad">
        <b>{t.blocked_label}</b><span className="grow">{t.blocked_detail}</span>
        <button className="btn sm danger" onClick={(e) => { e.stopPropagation(); goto("blockers"); }}>Xử lý</button>
      </div>
    );
  }
  if (t.status === "queued") return <div className="doing"><b>Xếp hàng</b><span className="grow">Agent đang bận việc khác, sẽ bắt đầu ngay khi rảnh.</span></div>;
  return <div className="doing"><b style={{ color: t.color }}>{t.role ? `${t.role} đang làm` : "Đang làm"}</b><span className="grow">{t.last_message || t.step_label}</span></div>;
}

export default function ProcessBoard({ tasks, onOpen, goto, title = "Quy trình đang chạy", emptyText, dashMap = {}, repMap = {} }) {
  const open = tasks.filter((t) => !t.limited && ["running", "waiting_approval", "blocked", "queued"].includes(t.status)).sort((a, b) => weight(a) - weight(b) || a.created_at - b.created_at);
  const done = tasks.filter((t) => !t.limited && t.status === "done").sort((a, b) => b.completed_at - a.completed_at).slice(0, 3);
  return (
    <section className="procs" aria-label={title}>
      <div className="section-title">
        <h2>{title} {open.length > 0 && <span className="muted">({open.length})</span>}</h2>
        <span className="muted">Bấm vào một quy trình để mở Workspace: dữ liệu và quy tắc của từng bước</span>
      </div>
      {open.length === 0 && <div className="empty">{emptyText || "Chưa có quy trình nào đang chạy."}</div>}
      {open.map((t) => {
        const cls = t.status === "waiting_approval" ? " approval" : t.status === "blocked" ? (t.blocked_reason === "waiting_dependency" ? " waiting" : " alert") : "";
        return (
          <article key={t.id} className={"proc" + cls} style={{ "--c": t.color }} onClick={() => onOpen(t.id)}>
            <div className="proc-head">
              <div className="avatar" style={{ background: t.color }}>{t.short || (t.agent || "?").slice(0, 2)}</div>
              <div className="t">
                <b>{t.title}</b>
                <span>{t.agent} · {t.dept_name} · <span className="src">{SOURCE[t.source] || t.source}</span></span>
              </div>
              <div className="times">
                <span>Đã chạy <b>{t.started_at ? dur(t.elapsed_min) : "—"}</b></span>
                <span>Hạn <b>{hm(t.due_at)}</b></span>
                <span>Dự kiến xong <b>{t.eta ? hm(t.eta) : "—"}</b></span>
                <span>Bước <b>{Math.min(t.step_index + 1, t.step_total)}/{t.step_total}</b> · <b>{t.progress}%</b></span>
              </div>
              <span className={"chip " + healthClass(t.health, t.status)}>{healthText(t)}</span>
            </div>
            <Stepper t={t} dash={dashMap[t.id]} reps={repMap[t.id]} />
            <Doing t={t} goto={goto} />
          </article>
        );
      })}
      {done.length > 0 && (
        <div className="card" style={{ padding: "12px 16px" }}>
          <div className="muted" style={{ fontSize: 12, fontWeight: 700, marginBottom: 4 }}>VỪA HOÀN THÀNH</div>
          {done.map((t) => (
            <div key={t.id} className="feed-item" style={{ cursor: "pointer" }} onClick={() => onOpen(t.id)}>
              <time>{hm(t.completed_at)}</time>
              <span><b style={{ color: t.color }}>{t.agent}</b> {t.title} · mất {dur(t.elapsed_min)} (thủ công ~{dur(t.manual_min)}){t.summary ? " — " + t.summary : ""}
                {(dashMap[t.id] || []).map((d) => <span key={d.id}> <DashLink d={d} small /></span>)}
                {(repMap[t.id] || []).map((r) => <span key={r.id}> <ReportLink r={r} small /></span>)}</span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
