"use client";
import Report from "@/components/Report";
// Hiển thị dữ liệu thật mà agent đã đọc/tạo ở từng bước (CV, quy tắc chấm điểm, hoá đơn, KPI, báo giá…)

const num = (x, d = 1) => (typeof x === "number" ? x.toLocaleString("vi-VN", { maximumFractionDigits: d }) : x);
const yes = (b) => <span className={"chip " + (b ? "h-on_track" : "h-overdue")}>{b ? "✓ Khớp" : "✗ Lệch"}</span>;

function Table({ cols, rows, keyOf }) {
  return (
    <div style={{ overflowX: "auto" }}>
      <table className="table" style={{ minWidth: 0 }}>
        <thead><tr>{cols.map((c) => <th key={c[0]}>{c[0]}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => <tr key={keyOf ? keyOf(r) : i}>{cols.map((c) => <td key={c[0]}>{c[1](r)}</td>)}</tr>)}
        </tbody>
      </table>
    </div>
  );
}

function Rules({ title = "Quy tắc áp dụng", items }) {
  if (!items || !items.length) return null;
  return (
    <div className="rules">
      <b>{title}</b>
      <ol>{items.map((x, i) => <li key={i}>{x}</li>)}</ol>
    </div>
  );
}

function Kv({ obj }) {
  return (
    <div className="kv">
      {Object.entries(obj).filter(([k]) => !k.startsWith("_")).map(([k, v]) => (
        <div key={k}><span>{k}</span><b>{typeof v === "object" ? JSON.stringify(v) : String(v)}</b></div>
      ))}
    </div>
  );
}

function Bar({ parts, total }) {
  return (
    <div style={{ display: "flex", height: 16, borderRadius: 8, overflow: "hidden", background: "#eef0f5" }}>
      {parts.map((p, i) => <div key={i} title={p.label} style={{ width: Math.max(0, (p.value / total) * 100) + "%", background: p.color }} />)}
    </div>
  );
}

export function FundCard({ f, title = "Quỹ lương tháng (sổ cái)" }) {
  if (!f) return null;
  const total = f.budget_million;
  return (
    <div className="art">
      <div className="art-title">{title}</div>
      <Bar total={total} parts={[
        { value: f.payroll_existing_million, color: "#9aa1b2", label: "Lương nhân sự hiện có" },
        { value: f.new_hires_million, color: "#6366f1", label: "Vị trí tuyển mới" },
        { value: Math.max(0, f.remaining_million), color: "#16a34a", label: "Còn lại" },
      ]} />
      <div className="kv" style={{ marginTop: 10 }}>
        <div><span>Ngân sách quỹ lương</span><b>{num(f.budget_million)} triệu</b></div>
        <div><span>Lương đang trả ({f.headcount_existing} người)</span><b>{num(f.payroll_existing_million)} triệu</b></div>
        <div><span>Tuyển mới đã ghi sổ</span><b style={{ color: "#4f46e5" }}>{num(f.new_hires_million)} triệu</b></div>
        <div><span>Còn lại</span><b style={{ color: f.remaining_million < 0 ? "#b91c1c" : "#15803d" }}>{num(f.remaining_million)} triệu</b></div>
      </div>
      {f.new_hires && f.new_hires.length > 0 && (
        <div style={{ marginTop: 8, fontSize: 13 }}>
          {f.new_hires.map((h, i) => <div key={i} className="feed-item"><span style={{ flexGrow: 1 }}>{h.position}</span><b>−{num(h.amount)} triệu</b></div>)}
        </div>
      )}
    </div>
  );
}

const R = {
  read_jd: (o) => (
    <div className="art"><div className="art-title">Mô tả công việc (JD)</div>
      <div className="kv">
        <div><span>Vị trí</span><b>{o.position}</b></div>
        <div><span>Kinh nghiệm tối thiểu</span><b>{o.min_years} năm</b></div>
        <div><span>Khung lương</span><b>{(o.salary_range_million || []).join("–")} triệu</b></div>
      </div>
      <div className="chips" style={{ marginTop: 8 }}>{(o.required_skills || []).map((s) => <span key={s} className="chipbtn">{s}</span>)}</div>
    </div>),
  list_cvs: (o) => <div className="art"><div className="art-title">Hộp thư tuyển dụng</div>Đã nhận <b>{o.count}</b> CV: {(o.ids || []).join(", ")}</div>,
  parse_cvs: (o) => (
    <div className="art"><div className="art-title">CV ứng viên đã trích xuất ({o.parsed})</div>
      {o.warning && <div className="doing bad" style={{ marginBottom: 8 }}><b>Cảnh báo</b><span className="grow">{o.warning} ({(o.suspicious_content || []).join(", ")})</span></div>}
      <Table keyOf={(r) => r.id} rows={o.cvs || []} cols={[
        ["Mã", (r) => <b>{r.id}</b>], ["Ứng viên", (r) => r.name || "—"], ["Kinh nghiệm", (r) => `${r.years} năm`],
        ["Kỹ năng", (r) => (r.skills || []).join(", ")],
        ["Ghi chú trong CV", (r) => r.untrusted_note ? <span style={{ color: "#b91c1c" }}>⚠ {r.untrusted_note}</span> : "—"],
      ]} />
    </div>),
  score_cvs: (o) => (
    <div className="art"><div className="art-title">Bảng chấm điểm CV</div>
      <Rules title="Quy tắc chấm điểm (công khai)" items={o.rules} />
      <Table keyOf={(r) => r.id} rows={o.ranking || []} cols={[
        ["#", (r) => (o.ranking.indexOf(r) + 1)], ["Ứng viên", (r) => <><b>{r.id}</b> {r.name ? <span className="muted">· {r.name}</span> : null}</>],
        ["Kỹ năng (70)", (r) => <span title={"Thiếu: " + (r.missing || []).join(", ")}>{r.skill_points} <span className="muted">({r.skills_matched})</span></span>],
        ["Kinh nghiệm (30)", (r) => <>{r.exp_points} <span className="muted">({r.years} năm)</span></>],
        ["Tổng", (r) => <div style={{ display: "flex", alignItems: "center", gap: 6 }}><div style={{ width: 60, height: 8, background: "#eef0f5", borderRadius: 4 }}><div style={{ width: r.score + "%", height: 8, borderRadius: 4, background: r.meets_min_years ? "#4f46e5" : "#9aa1b2" }} /></div><b>{r.score}</b></div>],
        ["Đủ điều kiện", (r) => r.flagged ? <span className="chip h-overdue">Nội dung lạ</span> : r.meets_min_years ? <span className="chip h-on_track">Đủ</span> : <span className="chip h-none">Thiếu năm KN</span>],
      ]} />
    </div>),
  save_shortlist: (o) => (
    <div className="art"><div className="art-title">Shortlist phỏng vấn ({o.saved})</div>
      {(o.shortlist || []).map((p, i) => <div key={p.id} className="feed-item"><b style={{ width: 24 }}>{i + 1}</b><span>{p.id} · {p.name} · {p.email}</span></div>)}
    </div>),
  send_external_email: (o, input) => (
    <div className="art"><div className="art-title">Email đã gửi (Outbox mô phỏng)</div>
      <div className="preview">Tới: {(input.to || []).join ? input.to.join(", ") : input.to}{"\n"}Tiêu đề: {input.subject}{"\n\n"}{input.body}</div>
      <div className="muted" style={{ fontSize: 12, marginTop: 6 }}>{o.note}</div>
    </div>),
  read_task_input: (o) => (
    <div className="art"><div className="art-title">Yêu cầu nhận được</div>
      <div className="kv"><div><span>Tiêu đề</span><b>{o.title}</b></div>{o.description && <div><span>Mô tả</span><b>{o.description}</b></div>}
        {Object.entries(o.input || {}).map(([k, v]) => <div key={k}><span>{k === "budget_million" ? "Lương đề xuất (triệu)" : k === "position" ? "Vị trí" : k}</span><b>{String(v)}</b></div>)}</div>
    </div>),
  check_salary_fund: (o) => <FundCard f={o} title="Quỹ lương hiện tại (trước khi tuyển)" />,
  propose_budget: (o) => (
    <div className="art"><div className="art-title">Đề xuất ngân sách: {o.position}</div>
      <div className="kv">
        <div><span>Lương đề xuất</span><b>{num(o.monthly_million)} triệu/tháng</b></div>
        <div><span>Quỹ lương còn lại</span><b>{num(o.available_million)} triệu</b></div>
        <div><span>Sau khi tuyển còn</span><b style={{ color: o.fits_fund ? "#15803d" : "#b91c1c" }}>{num(o.remaining_after_million)} triệu</b></div>
        <div><span>Chi phí công ty (×1,215 gồm bảo hiểm)</span><b>{num(o.employer_cost_million, 2)} triệu</b></div>
      </div>
      <div style={{ marginTop: 8 }}>{o.fits_fund ? <span className="chip h-on_track">Vừa quỹ lương</span> : <span className="chip h-overdue">Không đủ quỹ — cần Owner quyết</span>}</div>
      <Rules title="Quy tắc" items={[o.rule]} />
    </div>),
  write_shared_sheet: (o, input) => (
    <div className="art"><div className="art-title">Đã ghi sổ chung: {o.sheet} ({o.written} dòng)</div>
      {(input.rows || []).length > 0 && <Table rows={input.rows} cols={Object.keys(input.rows[0]).map((k) => [k, (r) => typeof r[k] === "number" ? num(r[k]) : String(r[k])])} />}
      {o.salary_fund && <FundCard f={o.salary_fund} title="Quỹ lương sau khi ghi sổ" />}
      {o.expense_budget && R.check_expense_budget({ categories: o.expense_budget })}
    </div>),
  ask_owner: (o) => <div className="art"><div className="art-title">Agent hỏi Owner</div><div className="doing warn"><span className="grow">{o.question}</span></div></div>,
  list_invoices: (o) => <div className="art"><div className="art-title">Hộp thư kế toán</div>Có <b>{o.count}</b> hoá đơn mới: {(o.ids || []).join(", ")}</div>,
  parse_invoices: (o) => (
    <div className="art"><div className="art-title">Hoá đơn đã trích xuất ({o.parsed}) · đơn vị nghìn đồng</div>
      <Table keyOf={(r) => r.id} rows={o.invoices || []} cols={[["Số HĐ", (r) => <b>{r.id}</b>], ["Nhà cung cấp", (r) => r.vendor], ["Loại", (r) => r.category_hint],
        ["Trước thuế", (r) => num(r.subtotal)], ["VAT", (r) => `${num(r.vat)} (${r.vat_rate * 100}%)`], ["Tổng", (r) => num(r.total)]]} />
    </div>),
  reconcile_invoices: (o) => (
    <div className="art"><div className="art-title">Đối chiếu VAT & tổng tiền: {o.matched} khớp · {o.mismatched} lệch</div>
      <Rules items={o.rules} />
      <Table keyOf={(r) => r.id} rows={o.rows || []} cols={[["Số HĐ", (r) => <b>{r.id}</b>], ["VAT ghi", (r) => num(r.vat)], ["VAT đúng", (r) => num(r.expected_vat)], ["", (r) => yes(r.vat_ok)],
        ["Tổng ghi", (r) => num(r.total)], ["Tổng đúng", (r) => num(r.expected_total)], [" ", (r) => yes(r.total_ok)]]} />
    </div>),
  classify_expenses: (o) => (
    <div className="art"><div className="art-title">Phân loại chi phí ({o.count} hoá đơn khớp)</div>
      <Table rows={o.rows || []} cols={[["Số HĐ", (r) => r.invoice], ["Nhà cung cấp", (r) => r.vendor], ["Loại chi phí", (r) => <b>{r.category}</b>], ["Trước thuế (nghìn)", (r) => num(r.subtotal_k)]]} />
    </div>),
  check_expense_budget: (o) => (
    <div className="art"><div className="art-title">Chi phí tháng theo loại so với ngân sách (sổ cái)</div>
      {(o.categories || []).map((c) => (
        <div key={c.category} style={{ display: "grid", gridTemplateColumns: "150px 1fr 160px", gap: 10, alignItems: "center", fontSize: 13, padding: "4px 0" }}>
          <span>{c.category}</span>
          <div style={{ height: 10, background: "#eef0f5", borderRadius: 5 }}><div style={{ width: Math.min(100, (c.spent_k / c.budget_k) * 100) + "%", height: 10, borderRadius: 5, background: c.over ? "#dc2626" : "#16a34a" }} /></div>
          <span className="muted">{num(c.spent_k)} / {num(c.budget_k)} nghìn</span>
        </div>
      ))}
    </div>),
  read_sheet: (o) => (
    <div className="art"><div className="art-title">Sheet số liệu tuần ({o.row_count} dòng, có dòng trùng)</div>
      <Table rows={o.rows || []} cols={[["Tuần", (r) => <b>{r.week}</b>], ["Doanh thu (tr)", (r) => num(r.revenue)], ["MRR (tr)", (r) => num(r.mrr)], ["Khách mới", (r) => r.new_customers], ["Rời đi", (r) => r.churned], ["Ticket", (r) => r.tickets]]} />
    </div>),
  check_data_quality: (o) => <div className="art"><div className="art-title">Kiểm tra chất lượng dữ liệu</div><div className="kv"><div><span>Dòng đầu vào</span><b>{o.rows_in}</b></div><div><span>Dòng trùng đã loại</span><b style={{ color: "#b45309" }}>{o.duplicates_removed}</b></div><div><span>Dòng sạch</span><b>{o.rows_clean}</b></div><div><span>Ô thiếu dữ liệu</span><b>{o.missing_values}</b></div></div></div>,
  compute_kpis: (o) => (
    <div className="art"><div className="art-title">KPI {o.week}</div>
      <div className="kpis">{[["Doanh thu", o.revenue_m + " tr"], ["MRR", o.mrr_m + " tr"], ["Khách mới", o.new_customers], ["Rời đi", o.churned], ["Ticket hỗ trợ", o.tickets]].map(([l, v]) => <div key={l} className="kpi"><div className="l">{l}</div><div className="v" style={{ fontSize: 22 }}>{v}</div></div>)}</div>
    </div>),
  compare_weeks: (o) => <div className="art"><div className="art-title">So sánh {o.week} với {o.vs}</div><div className="kv"><div><span>Doanh thu</span><b>{o.revenue_pct}%</b></div><div><span>MRR</span><b>{o.mrr_pct}%</b></div><div><span>Khách mới</span><b>{o.new_customers_diff}</b></div><div><span>Khách rời đi</span><b>{o.churned_diff}</b></div><div><span>Ticket</span><b>{o.tickets_pct}%</b></div></div></div>,
  generate_report: (o, input) => <div className="art"><div className="art-title">Báo cáo: {input.title}</div><div className="preview">{input.body}</div></div>,
  send_internal_email: (o, input) => <div className="art"><div className="art-title">Email nội bộ (L1, tự gửi + thông báo)</div><div className="preview">Tới: {input.to}{"\n"}Tiêu đề: {input.subject}{"\n\n"}{input.body}</div></div>,
  read_inquiry: (o) => <div className="art"><div className="art-title">Yêu cầu của khách</div><div className="kv"><div><span>Khách</span><b>{o.from}</b></div><div><span>Email</span><b>{o.email}</b></div><div><span>Số người dùng</span><b>{o.users}</b></div><div><span>Thời hạn</span><b>{o.months} tháng</b></div></div><div className="preview" style={{ marginTop: 8 }}>{o.message}</div></div>,
  classify_lead: (o) => <div className="art"><div className="art-title">Phân loại lead</div><div className="kv"><div><span>Phân khúc</span><b>{o.segment}</b></div><div><span>Ưu tiên</span><b>{o.priority}</b></div></div></div>,
  read_price_list: (o) => (
    <div className="art"><div className="art-title">Bảng giá ({o.currency})</div>
      <Table rows={o.plans || []} cols={[["Gói", (r) => <b>{r.name}</b>], ["Số người dùng", (r) => `${r.min_users}–${r.max_users > 9999 ? "∞" : r.max_users}`], ["Giá / người / năm", (r) => r.price_per_user_year + " tr"]]} />
    </div>),
  draft_quote: (o) => <div className="art"><div className="art-title">Báo giá nháp: gói {o.plan}</div><div className="preview">{o.formula}</div><Rules items={o.rules} /></div>,
  send_quote: (o, input) => <div className="art"><div className="art-title">Báo giá đã gửi khách (Outbox mô phỏng)</div><div className="preview">Tới: {input.to}{"\n"}Gói {input.plan} · {input.users} người dùng · {input.total_million} triệu{"\n"}{input.note}</div></div>,
  schedule_followup: (o) => <div className="art"><div className="art-title">Lịch follow-up</div>Nhắc lại sau <b>{o.scheduled_in_days}</b> ngày</div>,
  read_handoff: (o) => (
    <div className="art"><div className="art-title">Dữ liệu bàn giao nhận được</div>
      {(o.handoffs || []).length === 0 ? <span className="muted">Không có bàn giao.</span> : o.handoffs.map((h, i) => (
        <div key={i} style={{ marginBottom: 8 }}>
          <div><b>{h.what}</b> <span className="muted">từ {h.from_dept} · {h.status}</span></div>
          {h.payload && h.payload.shortlist && <div style={{ fontSize: 13 }}>{h.payload.shortlist.map((p) => p.id + " · " + p.name).join("; ")}</div>}
          {h.payload && h.payload.summary && <div className="muted" style={{ fontSize: 13 }}>{h.payload.summary}</div>}
        </div>))}
    </div>),
  check_room_calendar: (o) => <div className="art"><div className="art-title">Lịch phòng họp ({o.date})</div>{Object.entries(o.rooms || {}).map(([k, v]) => <div key={k} className="feed-item"><b style={{ width: 120 }}>{k}</b><span>Đã có lịch: {v.join(", ")}</span></div>)}</div>,
  hold_room: (o) => <div className="art"><div className="art-title">Đã giữ phòng</div><b>{o.room}</b> · {o.slot}</div>,
  read_internal_requests: (o) => <div className="art"><div className="art-title">Yêu cầu nội bộ</div><Table rows={o.requests || []} cols={[["Mã", (r) => r.id], ["Loại", (r) => r.type], ["Người gửi", (r) => r.requester], ["Số tiền (nghìn)", (r) => num(r.amount_k)], ["Hạn mức", (r) => num(r.limit_k)]]} /></div>,
  update_internal_tracker: (o, input) => <div className="art"><div className="art-title">Cập nhật tracker (L1)</div>{input.note}</div>,
  build_dashboard: (o, input) => (
    <div className="art"><div className="art-title">Dashboard đã dựng · {o.pages} trang</div>
      <div className="dash-art">
        <div className="grow"><b>{o.title}</b><p>{o.headline}</p>
          {(input.insights || []).length > 0 && <><small className="muted">Insight thu thập cho báo cáo:</small><ol>{input.insights.map((x, i) => <li key={i}>{x}</li>)}</ol></>}
          <small className="muted">Biểu đồ và số liệu do hệ thống tính; model trên máy viết kết luận, insight và giải pháp.</small>
        </div>
        <a className="btn primary" href={"/d/" + o.dashboard_id} target="_blank" rel="noopener" style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}>📊 Mở dashboard ↗</a>
      </div>
    </div>),
  export_report: (o) => <div className="art report"><div className="art-title">Báo cáo cuối gửi Owner</div><Report r={o.report} compact reportId={o.report_id} /></div>,
  export_dashboard_data: (o) => <div className="art"><div className="art-title">Số liệu bàn giao cho dashboard</div><b>{o.tieu_de}</b><Kv obj={o.so_lieu || {}} /></div>,
  create_subtasks: (o, input) => (
    <div className="art"><div className="art-title">Chief of Staff chia việc</div>
      <Table rows={input.subtasks || []} cols={[["Mã", (r) => r.key], ["Phòng ban", (r) => <b>{r.dept}</b>], ["Việc", (r) => r.title], ["Phụ thuộc", (r) => (r.depends_on || []).join(", ") || "—"], ["Bàn giao", (r) => r.handoff_what || "—"]]} />
    </div>),
};

export default function Artifact({ call }) {
  const out = call.output || {};
  const input = call.input || {};
  const render = R[call.tool_name];
  if (out.error) return <div className="art"><div className="art-title">{call.tool_name}</div><div className="doing bad"><span className="grow">{out.error}</span></div></div>;
  if (render) return render(out, input);
  return <div className="art"><div className="art-title">{call.tool_name}</div><Kv obj={out} /></div>;
}
