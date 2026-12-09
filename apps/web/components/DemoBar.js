"use client";
import { useState } from "react";

const INCIDENTS = [
  ["loop", "Agent bị lặp", "Sales Agent tra bảng giá lặp lại; loop guard sẽ dừng nó"],
  ["model_error", "Lỗi kết nối model", "Lượt gọi model kế tiếp lỗi; task chuyển vào Blockers"],
  ["handoff_late", "Bàn giao trễ hạn", "Bàn giao đang chờ giữa 2 phòng ban chuyển sang Quá hạn"],
];

export function StartPanel({ onStart, onCommand, isOwner, company }) {
  if (!isOwner) return <div className="empty">Chưa có việc nào trong phạm vi của bạn. Khi Owner bắt đầu ngày làm việc, quy trình sẽ hiện ở đây.</div>;
  const samples = ["Tuyển 1 kế toán tổng hợp tháng 12, ngân sách 15 triệu", "Làm báo cáo KPI tuần này", "Xử lý hoá đơn tháng 12", "Báo giá cho khách hàng mới"];
  return (
    <section className="start" aria-label="Bắt đầu">
      <div>
        <h2>Bắt đầu ngày làm việc tại {company}</h2>
        <p className="muted" style={{ margin: "6px 0 0", fontSize: 14 }}>Đồng hồ đứng ở Thứ Hai 08:30 và chỉ chạy khi có việc. Mọi dữ liệu đều là giả lập.</p>
      </div>
      <div className="opts">
        <button className="opt" onClick={() => onStart("manual")}>
          <b>Bắt đầu kịch bản demo</b>
          <span>5 sự việc đến lần lượt. Bạn bấm "Màn tiếp theo" khi đã thuyết minh xong màn trước.</span>
        </button>
      </div>
      <div>
        <div className="muted" style={{ fontSize: 13, marginBottom: 8 }}>Hoặc giao một việc mẫu cho Chief of Staff:</div>
        <div className="chips">{samples.map((s) => <button key={s} className="chipbtn" onClick={() => onCommand(s)}>{s}</button>)}</div>
      </div>
    </section>
  );
}

export default function DemoBar({ demo, paused, onNext, onPause, onIncident, onRestart }) {
  const [open, setOpen] = useState(false);
  const left = demo.total - demo.released;
  return (
    <section className="demobar" aria-label="Điều khiển demo">
      <div className="act">
        <small>Kịch bản · Màn {demo.released}/{demo.total}</small>
        <b>{demo.current || "Chưa bắt đầu"}</b>
        {demo.next && <small>Tiếp theo: {demo.next}</small>}
      </div>
      {left > 0 && <button className="btn primary" onClick={onNext}>Màn tiếp theo ▸</button>}
      <div className="menu">
        <button className="btn warn" onClick={() => setOpen(!open)} aria-expanded={open}>Gây sự cố ▾</button>
        {open && (
          <div className="menu-list" role="menu">
            {INCIDENTS.map(([k, l, d]) => (
              <button key={k} role="menuitem" onClick={() => { setOpen(false); onIncident(k); }}><b>{l}</b><small>{d}</small></button>
            ))}
          </div>
        )}
      </div>
      <button className="btn" onClick={onPause} title="Phím tắt: Space">{paused ? "▶ Tiếp tục" : "⏸ Tạm dừng"}</button>
      <button className="btn" onClick={onRestart}>Làm lại từ đầu</button>
    </section>
  );
}
