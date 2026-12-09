"use client";
import { useEffect, useState } from "react";
import { call } from "@/lib/api";
import { hm } from "@/lib/fmt";

const MODES = [
  { id: "sim", title: "Mô phỏng", tag: "0 lượt gọi model",
    desc: "Agent chạy theo kịch bản mẫu, nội dung viết sẵn. Ổn định tuyệt đối, hợp để tập dượt." },
  { id: "hybrid", title: "Hybrid", tag: "~2 lượt mỗi việc", best: true,
    desc: "Bước có quy trình cố định do hệ thống tự chạy. Model trên máy chỉ suy nghĩ ở bước cần phán đoán: hiểu lệnh, viết nhận xét, soạn email." },
  { id: "live", title: "Tự chủ hoàn toàn", tag: "Mỗi bước gọi model",
    desc: "Agent tự chọn tool ở mọi bước. Chậm hơn nhiều với model nhỏ, chỉ nên dùng để quay cảnh minh hoạ." },
];

const THINK_POINTS = ["Chief of Staff hiểu lệnh, chia việc, tổng hợp", "Ops viết nhận xét KPI", "HR soạn email mời phỏng vấn",
  "Finance giải thích thiếu quỹ, nhận định hoá đơn lệch", "Sales viết thư kèm báo giá", "Admin đánh giá yêu cầu nội bộ"];

function Copy({ text, notify }) {
  return (
    <span className="st-code">
      <code>{text}</code>
      <button className="btn sm" onClick={() => {
        try { const p = navigator.clipboard?.writeText(text); if (p && p.catch) p.catch(() => notify("Trình duyệt không cho copy — hãy bôi đen lệnh để copy", true)); notify("Đã copy lệnh"); }
        catch { notify("Trình duyệt không cho copy — hãy bôi đen lệnh để copy", true); }
      }}>Copy</button>
    </span>
  );
}

function Section({ title, desc, right, children }) {
  return (
    <section className="st-card">
      <div className="st-head">
        <div><h2>{title}</h2>{desc && <p>{desc}</p>}</div>
        {right}
      </div>
      {children}
    </section>
  );
}

export default function Settings({ data, token, notify, refresh, demo }) {
  const s = data.settings;
  const [brand, setBrand] = useState({ name: data.brand.name, company: data.brand.company });
  const [fund, setFund] = useState(data.company ? data.company.salary.budget_million : 420);
  const [local, setLocal] = useState(s.local || null);
  const [checking, setChecking] = useState(false);
  const [test, setTest] = useState(null);
  const [testing, setTesting] = useState(false);
  const [delegations, setDelegations] = useState([]);
  const [outbox, setOutbox] = useState([]);
  const [stats, setStats] = useState([]);
  const [pick, setPick] = useState({});
  const [clearing, setClearing] = useState(false);

  async function load() {
    try {
      setDelegations(await call("/delegations", { token }));
      setOutbox(await call("/outbox", { token }));
      setStats((await call("/demo/data", { token })).items);
    } catch (e) { notify(e.message, true); }
  }
  async function checkModel() {
    setChecking(true);
    try { setLocal(await call("/model/status", { token })); } catch (e) { notify(e.message, true); }
    setChecking(false);
  }
  useEffect(() => { load(); }, [data.kpis.done]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { checkModel(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  async function put(body, msg) {
    try { await call("/settings", { method: "PUT", body, token }); notify(msg); refresh(); return true; } catch (e) { notify(e.message, true); return false; }
  }
  async function runTest() {
    setTesting(true); setTest(null);
    try { setTest(await call("/model/test", { method: "POST", token })); } catch (e) { setTest({ error: e.message }); }
    setTesting(false);
  }
  async function reset() {
    if (!window.confirm("Xoá toàn bộ dữ liệu demo và bắt đầu lại?")) return;
    try { await call("/demo/reset", { method: "POST", token }); notify("Đã đặt lại demo"); refresh(); } catch (e) { notify(e.message, true); }
  }
  async function clearData(scopes) {
    const names = stats.filter((x) => scopes.includes(x.key)).map((x) => "• " + x.label).join("\n");
    if (!scopes.length || !window.confirm("Xoá vĩnh viễn các dữ liệu sau?\n" + names + "\n\nCài đặt (model, quỹ lương, thương hiệu, uỷ quyền) được giữ nguyên.")) return;
    setClearing(true);
    try { const r = await call("/demo/clear", { method: "POST", body: { scopes }, token }); setStats(r.stats); setPick({}); notify("Đã xoá dữ liệu, có thể test lại"); refresh(); load(); }
    catch (e) { notify(e.message, true); }
    setClearing(false);
  }
  async function delegate(d, enabled) {
    try { await call("/delegations", { method: "POST", body: { member_id: d.member_id, dept: d.dept_code, enabled }, token }); load(); notify(enabled ? "Đã uỷ quyền duyệt L2" : "Đã thu hồi uỷ quyền"); } catch (e) { notify(e.message, true); }
  }
  async function pause(a) {
    try { await call("/agents/" + a.id, { method: "PATCH", body: { paused: !a.paused }, token }); refresh(); } catch (e) { notify(e.message, true); }
  }

  const L = local || {};
  const installed = L.models || [];
  const ready = L.running && installed.length > 0;
  const salary = data.company ? data.company.salary : null;

  return (
    <div className="st-wrap">
      {/* ===== Bộ não AI ===== */}
      <Section title="Bộ não của agent" desc="Chọn cách agent suy nghĩ. Model chạy ngay trên máy bạn qua Ollama: miễn phí, không cần key, không giới hạn lượt.">
        <div className="st-modes" role="radiogroup" aria-label="Chế độ chạy agent">
          {MODES.map((m) => (
            <button key={m.id} role="radio" aria-checked={s.mode === m.id} className={"st-mode" + (s.mode === m.id ? " on" : "")}
              onClick={() => s.mode !== m.id && put({ mode: m.id }, "Đã chuyển sang " + m.title)}>
              <span className="st-mode-top">
                <span className="st-radio" aria-hidden="true" />
                <b>{m.title}</b>
                {m.best && <span className="st-badge">Khuyên dùng</span>}
              </span>
              <span className="st-mode-desc">{m.desc}</span>
              <span className="st-mode-tag">{m.tag}</span>
            </button>
          ))}
        </div>

        <div className="st-model">
          <div className="st-model-main">
            <div className="st-status">
              <span className={"dot" + (ready ? "" : " pulse")} style={{ background: ready ? "#16a34a" : L.running ? "#d97706" : "#dc2626", width: 10, height: 10 }} />
              <div>
                <b>{ready ? "Model trên máy đã sẵn sàng" : L.running ? "Ollama đang chạy nhưng chưa có model" : "Ollama chưa chạy trên máy"}</b>
                <small>{local ? (L.url || "http://127.0.0.1:11434") : "Đang kiểm tra…"}</small>
              </div>
            </div>
            <div className="st-row">
              <label className="st-field" style={{ minWidth: 240 }}>
                <span>Model đang dùng</span>
                <select value={installed.some((m) => m.name === L.wanted) ? L.wanted : (L.model || "")} disabled={!installed.length}
                  onChange={(e) => put({ local_model: e.target.value }, "Đã chọn model " + e.target.value).then(checkModel)}>
                  {!installed.length && <option value="">{L.wanted || L.default_model || "qwen3.5:4b"} (chưa tải)</option>}
                  {installed.map((m) => <option key={m.name} value={m.name}>{m.name}{m.size_gb ? ` · ${m.size_gb} GB` : ""}</option>)}
                </select>
              </label>
              <button className="btn" onClick={checkModel} disabled={checking}>{checking ? "Đang kiểm tra…" : "Kiểm tra lại"}</button>
              <button className="btn primary" onClick={runTest} disabled={!ready || testing}>{testing ? "Model đang trả lời…" : "Thử model"}</button>
            </div>
            {test && (
              <div className={"st-test" + (test.error ? " err" : "")}>
                {test.error ? <>Lỗi: {test.error}</> : <><b>{test.model} · {test.secs}s</b> “{test.reply}”</>}
              </div>
            )}
          </div>

          {!ready ? (
            <div className="st-setup">
              <b>Cài model trên máy (một lần, khoảng 5 phút)</b>
              <ol>
                <li>Tải và cài Ollama tại <a href="https://ollama.com/download" target="_blank" rel="noreferrer">ollama.com/download</a>, rồi mở app Ollama.</li>
                <li>Mở Command Prompt, chạy lệnh tải model: <Copy text={`ollama pull ${L.wanted || L.default_model || "qwen3.5:4b"}`} notify={notify} /></li>
                <li>Quay lại đây, bấm <b>Kiểm tra lại</b>.</li>
              </ol>
              <small className="muted">Chưa cài cũng không sao: ở chế độ Hybrid, agent dùng nội dung mẫu và vẫn chạy hết quy trình.</small>
            </div>
          ) : (
            <div className="st-setup">
              <b>Model gợi ý theo cấu hình máy</b>
              <ul className="st-suggest">
                {(L.suggested || []).map((m) => (
                  <li key={m.name}><span><b>{m.name}</b><small>{m.note}</small></span>
                    {installed.some((x) => x.name === m.name) ? <span className="chip h-on_track">Đã có</span> : <Copy text={`ollama pull ${m.name}`} notify={notify} />}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {s.mode === "hybrid" && (
          <div className="st-points">
            <span>Model chỉ suy nghĩ ở:</span>
            {THINK_POINTS.map((p) => <span key={p} className="st-pt">{p}</span>)}
          </div>
        )}
      </Section>

      <div className="st-grid">
        {/* ===== Kịch bản ===== */}
        <Section title="Kịch bản demo" desc="5 sự việc trong một ngày làm việc. Mỗi màn chỉ bắt đầu khi bạn bấm “Màn tiếp theo”.">
          <div className="st-row">
            <button className="btn primary" onClick={() => demo.start("manual")}>Bắt đầu kịch bản</button>
            <button className="btn danger" onClick={reset}>Đặt lại toàn bộ</button>
          </div>
          <label className="st-field">
            <span>Tốc độ đồng hồ <em>1 phút thật = {Math.round(s.time_scale)} phút mô phỏng</em></span>
            <input type="range" min="5" max="120" step="5" value={s.time_scale} onChange={(e) => put({ time_scale: Number(e.target.value) }, "Đã đổi tốc độ thời gian")} />
          </label>
          <label className="st-field">
            <span>Nhịp mỗi bước <em>{s.sim_delay}s</em></span>
            <input type="range" min="0.2" max="3" step="0.1" value={s.sim_delay} onChange={(e) => put({ sim_delay: Number(e.target.value) }, "Đã đổi nhịp")} />
          </label>
          <small className="muted">Sự cố minh hoạ (agent lặp, lỗi model, bàn giao trễ) nằm ở nút “Gây sự cố” trên màn Tổng quan.</small>
        </Section>

        {/* ===== Quỹ lương ===== */}
        <Section title="Quỹ lương tháng" desc="Finance Agent trừ quỹ mỗi khi ghi ngân sách tuyển dụng. Thiếu quỹ thì agent dừng lại hỏi bạn.">
          {salary && (
            <div className="st-stats">
              <div><span>Ngân sách</span><b>{salary.budget_million} tr</b></div>
              <div><span>Đang dùng</span><b>{salary.committed_million} tr</b></div>
              <div><span>Còn lại</span><b style={{ color: salary.remaining_million >= 0 ? "#166534" : "#b91c1c" }}>{salary.remaining_million} tr</b></div>
            </div>
          )}
          <div className="st-row">
            <label className="st-input"><input type="number" min="1" value={fund} onChange={(e) => setFund(e.target.value)} aria-label="Ngân sách quỹ lương" /><span>triệu / tháng</span></label>
            <button className="btn primary" onClick={() => put({ salary_budget: Number(fund) }, "Đã cập nhật quỹ lương")}>Lưu</button>
          </div>
        </Section>

        {/* ===== Thương hiệu ===== */}
        <Section title="Thương hiệu khi quay" desc="Tên hiển thị ở góc trái và trong email giả lập.">
          <label className="st-field"><span>Tên app</span><input value={brand.name} onChange={(e) => setBrand({ ...brand, name: e.target.value })} /></label>
          <label className="st-field"><span>Tên công ty giả lập</span><input value={brand.company} onChange={(e) => setBrand({ ...brand, company: e.target.value })} /></label>
          <div><button className="btn primary" onClick={() => put({ brand_name: brand.name, company: brand.company }, "Đã lưu thương hiệu")}>Lưu thương hiệu</button></div>
        </Section>

      </div>

      <div className="st-grid">
        {/* ===== Agent ===== */}
        <Section title="Agent" desc="Tạm dừng một agent để minh hoạ việc bị dồn hoặc chuyển người xử lý.">
          <div className="st-list">
            {data.agents.map((a) => (
              <label key={a.id} className="st-li">
                <span className="st-agent"><span className="avatar" style={{ background: a.color, width: 30, height: 30, fontSize: 11 }}>{a.short || a.name.slice(0, 2).toUpperCase()}</span>
                  <span><b>{a.name}</b><small>{a.paused ? "Đang tạm dừng" : "Đang hoạt động"}</small></span></span>
                <span className="st-switch"><input type="checkbox" checked={!a.paused} onChange={() => pause(a)} aria-label={"Bật/tắt " + a.name} /><i /></span>
              </label>
            ))}
          </div>
        </Section>

        {/* ===== Uỷ quyền ===== */}
        <Section title="Uỷ quyền duyệt L2" desc="Trưởng phòng được duyệt thay bạn việc mức L2. L3 (thanh toán, từ chối ứng viên) luôn chỉ Owner duyệt.">
          <div className="st-list">
            {delegations.length === 0 && <small className="muted">Chưa có trưởng phòng nào.</small>}
            {delegations.map((d) => (
              <label key={d.member_id + d.dept_code} className="st-li">
                <span><b>{d.name}</b><small>Phòng {d.dept_code}</small></span>
                <span className="st-switch"><input type="checkbox" checked={!!d.can_approve_l2} onChange={(e) => delegate(d, e.target.checked)} /><i /></span>
              </label>
            ))}
          </div>
        </Section>

        {/* ===== Xoá dữ liệu ===== */}
        <Section title="Xoá dữ liệu để test lại" desc="Xoá dữ liệu agent đã tạo ra trong lúc chạy thử. Cài đặt (model, quỹ lương, thương hiệu, uỷ quyền) được giữ nguyên.">
          <div className="st-list">
            {stats.map((x) => (
              <label key={x.key} className="st-li">
                <span><b>{x.label}</b><small>{x.count} bản ghi</small></span>
                <input type="checkbox" checked={!!pick[x.key]} onChange={(e) => setPick({ ...pick, [x.key]: e.target.checked })} style={{ width: 18, height: 18, accentColor: "#b91c1c" }} />
              </label>
            ))}
          </div>
          <div className="st-row">
            <button className="btn danger" disabled={clearing || !Object.values(pick).some(Boolean)} onClick={() => clearData(Object.keys(pick).filter((k) => pick[k]))}>Xoá mục đã chọn</button>
            <button className="btn danger" disabled={clearing} onClick={() => clearData(stats.map((x) => x.key))}>Xoá tất cả dữ liệu</button>
          </div>
          <small className="muted">Xoá “Việc, tiến trình” sẽ đưa kịch bản và đồng hồ về Thứ Hai 08:30. Xoá “Sổ cái” đưa quỹ lương về ban đầu.</small>
        </Section>

        {/* ===== Outbox ===== */}
        <Section title="Hộp thư đi (giả lập)" desc="Email và báo giá agent đã “gửi”. Không có gì được gửi ra ngoài thật.">
          <div className="st-list">
            {outbox.length === 0 && <small className="muted">Chưa có email hay báo giá nào.</small>}
            {outbox.slice(0, 12).map((o) => (
              <div key={o.id} className="st-li">
                <span><b>{o.subject}</b><small>{o.kind} → {o.to_addr}</small></span>
                <time className="muted" style={{ fontSize: 12 }}>{hm(o.created_at)}</time>
              </div>
            ))}
          </div>
        </Section>
      </div>
    </div>
  );
}
