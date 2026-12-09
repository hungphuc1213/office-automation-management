"use client";
import { useState } from "react";
import { dur } from "@/lib/fmt";

function ApprovalCard({ p, onDecide, onOpen }) {
  const [note, setNote] = useState("");
  const [rejecting, setRejecting] = useState(false);
  return (
    <article className="card" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      <div className="row">
        <span className={"lvl" + (p.level >= 3 ? " l3" : "")}>L{p.level}</span>
        <b style={{ fontSize: 16 }}>{p.title}</b>
        <span style={{ fontSize: 13, color: p.color, fontWeight: 600 }}>· {p.agent}</span>
        <span className="muted" style={{ marginLeft: "auto", fontSize: 12 }}>Đã chờ {dur(p.waited_min)} · Đang chặn {p.blocks} việc</span>
      </div>
      <div style={{ fontSize: 14, lineHeight: 1.5 }}><b>Vì sao đề xuất:</b> {p.reasoning}</div>
      <div className="preview">{p.preview}</div>
      {rejecting && (
        <div>
          <label htmlFor={"note-" + p.id} style={{ fontSize: 13, fontWeight: 600 }}>Lý do từ chối / góp ý cho agent{p.level >= 3 ? " (bắt buộc)" : ""}</label>
          <textarea id={"note-" + p.id} className="note" value={note} onChange={(e) => setNote(e.target.value)} placeholder="vd: Bổ sung điều khoản thanh toán 2 đợt" />
        </div>
      )}
      {p.can_act ? (
        <div className="row">
          {!rejecting && <button className="btn ok" onClick={() => onDecide(p.id, "approved", "")}>Duyệt</button>}
          {!rejecting && <button className="btn danger" onClick={() => setRejecting(true)}>Từ chối…</button>}
          {rejecting && <button className="btn danger" disabled={p.level >= 3 && !note.trim()} onClick={() => onDecide(p.id, "rejected", note)}>Gửi từ chối</button>}
          {rejecting && <button className="btn" onClick={() => setRejecting(false)}>Huỷ</button>}
          <button className="btn" onClick={() => onOpen(p.task_id)}>Xem task</button>
        </div>
      ) : (
        <div className="muted" style={{ fontSize: 13 }}>{p.level >= 3 ? "Chỉ Owner được duyệt L3." : "Bạn chưa được Owner uỷ quyền duyệt việc này."} · Chờ Owner duyệt</div>
      )}
    </article>
  );
}

export default function Approvals({ data, onDecide, onOpen }) {
  const k = data.kpis;
  return (
    <>
      <div className="preview" style={{ background: "var(--primary-soft)", color: "#312e81" }}>
        {data.approvals.length
          ? `Đang có ${data.approvals.length} đề xuất chờ duyệt, lâu nhất ${dur(k.longest_wait_min)}. Đề xuất chặn nhiều việc nhất được xếp lên đầu.`
          : "Không có đề xuất nào đang chờ. Bạn không phải nút cổ chai lúc này."}
      </div>
      {data.approvals.length === 0 && <div className="empty">Không có việc nào chờ duyệt trong phạm vi bạn được xem.</div>}
      {data.approvals.map((p) => <ApprovalCard key={p.id} p={p} onDecide={onDecide} onOpen={onOpen} />)}
    </>
  );
}
