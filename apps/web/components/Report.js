"use client";

const PRI = { "Cao": "r-hi", "Trung bình": "r-mid", "Thấp": "r-lo" };
const EVAL = { "Tốt": "r-good", "Cần chú ý": "r-bad", "Theo dõi": "r-warn", "Ổn định": "r-neu" };

function safePrint() {
  try { window.print(); } catch { /* trình duyệt chặn in */ }
}

// Báo cáo hoàn chỉnh theo format doanh nghiệp: thông tin chung → I. Tóm tắt điều hành → … → Phụ lục
export default function Report({ r, compact = false, reportId }) {
  if (!r || !r.meta) return null;
  const m = r.meta;
  return (
    <article className={"rpt" + (compact ? " compact" : "")}>
      <header className="rpt-head">
        <div className="rpt-org"><b>{m.company}</b><span>Phòng {m.dept}</span></div>
        <div className="rpt-no"><span>Số: {m.report_no}</span><span>Mức độ: {m.classification}</span></div>
      </header>
      <h1 className="rpt-title">{m.title}</h1>
      <p className="rpt-headline">{r.headline}</p>
      <table className="rpt-meta"><tbody>
        <tr><td>Kỳ báo cáo</td><td>{m.period}</td><td>Ngày lập</td><td>{m.date}</td></tr>
        <tr><td>Người lập</td><td>{m.prepared_by} (AI Agent)</td><td>Người nhận</td><td>{m.prepared_for}</td></tr>
      </tbody></table>

      <section><h2>I. Tóm tắt điều hành</h2>
        <p>{r.summary}</p>
        <div className="rpt-kf">{(r.key_figures || []).map((k) => (
          <div key={k[0]} className={EVAL[k[3]] || ""}><span>{k[0]}</span><b>{k[1]}</b><small>{k[2]}</small></div>
        ))}</div>
      </section>

      <section><h2>II. Mục tiêu, phạm vi và phương pháp</h2>
        <p><b>Mục tiêu:</b> {r.objective}</p>
        <p><b>Nguồn dữ liệu:</b></p>
        <ul>{(r.sources || []).map((x) => <li key={x}>{x}</li>)}</ul>
        {!compact && (r.method || []).length > 0 && <>
          <p><b>Các bước thực hiện (AI Agent):</b></p>
          <table className="rpt-tbl"><thead><tr><th>#</th><th>Bước</th><th>Kết quả</th></tr></thead>
            <tbody>{r.method.map(([a, b], i) => <tr key={i}><td>{i + 1}</td><td>{a}</td><td>{b}</td></tr>)}</tbody></table>
        </>}
      </section>

      <section><h2>III. Kết quả chính</h2>
        <table className="rpt-tbl"><thead><tr><th>Chỉ tiêu</th><th>Giá trị</th><th>So với kỳ trước</th><th>Đánh giá</th></tr></thead>
          <tbody>{(r.metrics || []).map((x) => <tr key={x[0]}><td>{x[0]}</td><td><b>{x[1]}</b></td><td>{x[2]}</td><td><span className={"rpt-tag " + (EVAL[x[3]] || "")}>{x[3]}</span></td></tr>)}</tbody></table>
      </section>

      <section><h2>IV. Phân tích chi tiết</h2>
        {(r.findings || []).map((f) => (
          <div key={f.no} className="rpt-find"><h3>{f.no}. {f.title}</h3>{f.text !== f.title && <p>{f.text.startsWith(f.title) ? f.text.slice(f.title.length).replace(/^[\s—:;]+/, "") : f.text}</p>}</div>
        ))}
      </section>

      <section><h2>V. Rủi ro và vấn đề cần lưu ý</h2>
        <ul className="rpt-risk">{(r.risks || []).map((x) => <li key={x}>{x}</li>)}</ul>
      </section>

      <section><h2>VI. Đề xuất giải pháp</h2>
        <table className="rpt-tbl"><thead><tr><th>#</th><th>Giải pháp</th><th>Phụ trách</th><th>Chỉ số theo dõi</th><th>Thời hạn</th><th>Ưu tiên</th></tr></thead>
          <tbody>{(r.solutions || []).map((x) => (
            <tr key={x.no}><td>{x.no}</td><td><b>{x.action}</b></td><td>{x.owner || "—"}</td><td>{x.kpi || "—"}</td><td>{x.deadline || "—"}</td><td><span className={"rpt-tag " + (PRI[x.priority] || "")}>{x.priority}</span></td></tr>
          ))}</tbody></table>
      </section>

      <section><h2>VII. Kiến nghị cần Owner quyết định</h2>
        <ol>{(r.decisions || []).map((x) => <li key={x}>{x}</li>)}</ol>
      </section>

      {!compact && <section><h2>VIII. Kế hoạch hành động</h2>
        <table className="rpt-tbl"><thead><tr><th>Thời hạn</th><th>Việc cần làm</th><th>Phụ trách</th></tr></thead>
          <tbody>{(r.solutions || []).map((x) => <tr key={x.no}><td>{x.deadline || "—"}</td><td>{x.action}</td><td>{x.owner || "—"}</td></tr>)}</tbody></table>
      </section>}

      <section><h2>Phụ lục</h2>
        <p>Dashboard chi tiết: <a href={"/d/" + r.dashboard.id} target="_blank" rel="noopener">{r.dashboard.title} ↗</a> ({(r.dashboard.pages || []).join(" · ")})</p>
        <p className="rpt-note">{r.note}</p>
      </section>

      <footer className="rpt-foot no-print">
        {compact && reportId && <a className="btn primary" href={"/r/" + reportId} target="_blank" rel="noopener" style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}>📄 Mở báo cáo đầy đủ ↗</a>}
        {!compact && <button className="btn primary" onClick={safePrint}>🖨 In / Lưu PDF</button>}
        <a className="btn" href={"/d/" + r.dashboard.id} target="_blank" rel="noopener" style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}>📊 Mở dashboard ↗</a>
      </footer>
    </article>
  );
}
