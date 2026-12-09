"use client";
import { dur } from "@/lib/fmt";

export default function Results({ data }) {
  const rows = data.savings;
  const manual = rows.reduce((a, r) => a + r.manual_min, 0);
  const ai = rows.reduce((a, r) => a + r.ai_min, 0);
  const max = Math.max(1, ...rows.map((r) => r.manual_min));
  if (!rows.length) return <div className="empty">Chưa có việc nào hoàn thành. Kết quả "Trước / Sau" sẽ hiện ở đây khi agent làm xong việc.</div>;
  return (
    <>
      <div className="grid2">
        <div className="card"><div className="muted">Làm thủ công (ước tính)</div><div className="big">{dur(manual)}</div></div>
        <div className="card"><div className="muted">AI agent thực hiện</div><div className="big" style={{ color: "#4f46e5" }}>{dur(ai)}</div></div>
        <div className="card"><div className="muted">Thời gian tiết kiệm</div><div className="big" style={{ color: "#15803d" }}>{dur(manual - ai)}</div></div>
        <div className="card"><div className="muted">Việc hoàn thành · đề xuất đã duyệt</div><div className="big">{rows.length}</div></div>
      </div>
      <section className="card">
        <h2 style={{ fontSize: 16, marginBottom: 14 }}>Trước / Sau theo từng việc</h2>
        <div className="result-bars">
          {rows.map((r, i) => (
            <div key={i} className="rb">
              <div><b style={{ fontSize: 14 }}>{r.title}</b><div className="muted" style={{ fontSize: 12 }}>{r.agent}</div></div>
              <div className="bars">
                <div style={{ width: Math.max(8, (r.manual_min / max) * 100) + "%", background: "#9aa1b2" }}>Thủ công ~{dur(r.manual_min)}</div>
                <div style={{ width: Math.max(8, (r.ai_min / max) * 100) + "%", background: r.color, minWidth: 110 }}>AI {dur(r.ai_min)}</div>
              </div>
            </div>
          ))}
        </div>
        <p className="muted" style={{ fontSize: 12, marginTop: 14 }}>Thời gian thủ công là ước tính tham khảo cho công ty giả lập; thời gian AI tính theo đồng hồ mô phỏng, đã gồm cả thời gian chờ người duyệt.</p>
      </section>
    </>
  );
}
