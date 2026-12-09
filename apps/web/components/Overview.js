"use client";
import { useState } from "react";
import { hm, STATUS_COLOR } from "@/lib/fmt";
import ProcessBoard from "@/components/ProcessBoard";
import DemoBar, { StartPanel } from "@/components/DemoBar";
import { ProjectStrip } from "@/components/Flow";
import { FundCard } from "@/components/Artifacts";

export function CommandBar({ me, onCreate }) {
  const [text, setText] = useState("");
  const [dept, setDept] = useState("");
  const [busy, setBusy] = useState(false);
  if (me.role === "auditor" || me.role === "dept_member") return null;
  const isOwner = me.role === "owner";
  async function submit(e) {
    e.preventDefault();
    if (!text.trim()) return;
    setBusy(true);
    const ok = await onCreate(text.trim(), isOwner ? dept || null : me.depts[0]);
    setBusy(false);
    if (ok) setText("");
  }
  return (
    <form className="command" onSubmit={submit}>
      <label htmlFor="cmd" className="sr-only">Giao việc cho AI</label>
      <input id="cmd" value={text} onChange={(e) => setText(e.target.value)}
        placeholder={isOwner ? "Giao việc cho AI… vd: Tuyển 1 kế toán tổng hợp tháng 12, ngân sách 15 triệu" : "Giao việc cho agent phòng bạn…"} />
      {isOwner && (
        <select value={dept} onChange={(e) => setDept(e.target.value)} aria-label="Giao cho">
          <option value="">Chief of Staff tự chia việc</option>
          <option value="ops">Ops Agent</option>
          <option value="hr">HR Agent</option>
          <option value="finance">Finance Agent</option>
          <option value="sales">Sales Agent</option>
          <option value="admin">Admin Agent</option>
        </select>
      )}
      <button className="btn primary" style={{ height: 44 }} disabled={busy}>{busy ? "Đang giao…" : "Giao việc"}</button>
    </form>
  );
}

function AgentMini({ a, flash, onOpen }) {
  const t = a.task;
  const color = STATUS_COLOR[a.status] || "#6b7180";
  return (
    <button className={"agent-mini" + (flash ? " flash" : "")} onClick={() => t && onOpen(t.id)} style={{ cursor: t ? "pointer" : "default" }}>
      <div className="avatar" style={{ background: a.color }}>{a.short}</div>
      <div className="info">
        <b>{a.name}</b>
        <span>{t ? `${t.role ? t.role + " · " : ""}${t.title} · ${t.progress}%` : a.done ? `Sẵn sàng · đã xong ${a.done} việc` : "Sẵn sàng nhận việc"}</span>
      </div>
      <span className="row" style={{ gap: 6, fontSize: 12, fontWeight: 600, color, flexWrap: "nowrap" }}>
        <span className={"dot" + (a.status === "running" ? " pulse" : "")} style={{ background: color }} />{a.status_label}
      </span>
    </button>
  );
}

export default function Overview({ data, me, onOpen, onCreate, goto, demo, flashAgents }) {
  const isOwner = me.role === "owner";
  const hasTasks = data.tasks.some((t) => !t.limited);
  const started = data.demo.total > 0 || hasTasks;
  const related = data.handoffs;
  return (
    <>
      {isOwner && data.demo.total > 0 && (
        <DemoBar demo={data.demo} paused={data.paused} onNext={demo.next} onPause={demo.pause} onIncident={demo.incident} onRestart={demo.restart} />
      )}
      {!started && <StartPanel isOwner={isOwner} company={data.brand.company} onStart={demo.start} onCommand={(s) => onCreate(s, null)} />}
      {started && <CommandBar me={me} onCreate={onCreate} />}
      {started && (
        <div className="split">
          <div className="grow">
            <ProjectStrip projects={data.projects} onOpen={onOpen} goto={goto} />
            <ProcessBoard tasks={data.tasks} onOpen={onOpen} goto={goto} dashMap={data.dashboards ? data.dashboards.by_task : {}} repMap={data.reports ? data.reports.by_task : {}}
              emptyText={isOwner ? "Không có quy trình nào đang chạy. Bấm \"Màn tiếp theo\" hoặc giao việc mới." : "Phòng bạn chưa có việc đang chạy."} />
          </div>
          <aside className="side">
            {data.company && <FundCard f={data.company.salary} title="Quỹ lương tháng · trừ dần theo từng lần tuyển" />}
            <div className="card">
              <h2 style={{ fontSize: 15, marginBottom: 10 }}>Đội ngũ AI</h2>
              <div className="agents compact">
                {data.agents.map((a) => <AgentMini key={a.id} a={a} flash={flashAgents.has(a.id)} onOpen={onOpen} />)}
              </div>
            </div>
            {!isOwner && related.length > 0 && (
              <div className="card">
                <h2 style={{ fontSize: 15, marginBottom: 8 }}>Bàn giao liên quan tới phòng bạn</h2>
                {related.map((h) => (
                  <div key={h.id} className="feed-item">
                    <span style={{ flexGrow: 1 }}><b style={{ color: h.from_color }}>{h.from}</b> → <b style={{ color: h.to_color }}>{h.to}</b><br />{h.what}</span>
                    <span className={"chip " + (h.status === "received" ? "h-on_track" : h.status === "overdue" ? "h-overdue" : "h-none")}>
                      {h.status === "received" ? "Đã nhận" : h.status === "overdue" ? "Quá hạn" : h.status === "sent" ? "Đã gửi" : "Chưa tới"}
                    </span>
                  </div>
                ))}
              </div>
            )}
            <div className="card">
              <h2 style={{ fontSize: 15, marginBottom: 8 }}>Hoạt động trực tiếp</h2>
              {data.feed.length === 0 && <div className="muted" style={{ fontSize: 13 }}>Chưa có hoạt động.</div>}
              {data.feed.slice(0, 12).map((f) => (
                <div key={f.id} className="feed-item" style={{ cursor: f.task_id ? "pointer" : "default" }} onClick={() => f.task_id && onOpen(f.task_id)}>
                  <time>{hm(f.created_at)}</time>
                  <span><b style={{ color: f.color, fontWeight: 600 }}>{f.agent}</b> {f.message}</span>
                </div>
              ))}
            </div>
          </aside>
        </div>
      )}
    </>
  );
}
