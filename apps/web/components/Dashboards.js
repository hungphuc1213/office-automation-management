"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "@/lib/api";
import { hm } from "@/lib/fmt";
import { Block, Kpis } from "@/components/Charts";

const DEPT = { ops: "Vận hành", finance: "Tài chính", hr: "Nhân sự", sales: "Kinh doanh", admin: "Hành chính", cos: "Toàn công ty" };
const ASK = ["Vẽ cho tôi doanh thu 8 tuần gần nhất", "So sánh chi phí tháng này với tháng trước theo từng loại", "So sánh top 5 ứng viên kế toán",
  "Dựng dashboard tổng quan công ty cho buổi họp giao ban thứ Hai"];

function layout(blocks) {
  // KPI và insight chiếm cả hàng; 2 biểu đồ liền nhau xếp thành 2 cột
  const rows = [];
  let pair = [];
  for (const b of blocks) {
    if (b.type === "kpis" || b.type === "insights") {
      if (pair.length) { rows.push(pair); pair = []; }
      rows.push([b]);
    } else {
      pair.push(b);
      if (pair.length === 2) { rows.push(pair); pair = []; }
    }
  }
  if (pair.length) rows.push(pair);
  return rows;
}

function Page({ page, big, sel, onSelect, keys }) {
  return (
    <div className="db-page">
      {layout(page.blocks).map((row, i) => (
        <div key={i} className={"db-row" + (row.length === 2 ? " two" : "")}>
          {row.map((b, j) => <Block key={j} b={b} big={big} solo={row.length === 1} sel={sel} onSelect={onSelect} keys={keys} />)}
        </div>
      ))}
    </div>
  );
}

// Tương tác: chọn 1 tuần / tháng / hạng mục → bảng chi tiết + biểu đồ tô nổi mục đó
function useDrill(spec, initial) {
  const drill = spec.drill || null;
  const [sel, setSel] = useState(initial && drill && drill.items[initial] ? initial : null);
  const keys = drill ? new Set(Object.keys(drill.items)) : null;
  const onSelect = (k) => setSel((cur) => (cur === k ? null : k));
  return { drill, sel, setSel, keys, onSelect };
}

function DrillBar({ d }) {
  if (!d.drill) return null;
  const list = Object.keys(d.drill.items);
  return (
    <div className="dr-bar">
      <span className="dr-lab">Xem chi tiết theo {d.drill.dimension.toLowerCase()}:</span>
      <div className="dr-chips">
        {list.map((k) => <button key={k} className={"chipbtn sm" + (d.sel === k ? " on" : "")} onClick={() => d.onSelect(k)}>{k}</button>)}
      </div>
    </div>
  );
}

function DrillPanel({ d, big }) {
  const [more, setMore] = useState(false);
  if (!d.drill || !d.sel || !d.drill.items[d.sel]) return null;
  const it = d.drill.items[d.sel];
  const list = Object.keys(d.drill.items);
  const idx = list.indexOf(d.sel);
  return (
    <section className={"dr-panel" + (big ? " big" : "")} aria-live="polite">
      <div className="dr-head">
        <div><small>Đang xem chi tiết</small><h3>{it.title}</h3></div>
        <div className="row">
          <button className="btn sm" disabled={idx <= 0} onClick={() => d.setSel(list[idx - 1])}>‹ Trước</button>
          <button className="btn sm" disabled={idx >= list.length - 1} onClick={() => d.setSel(list[idx + 1])}>Sau ›</button>
          <button className="btn sm" onClick={() => d.setSel(null)}>✕ Bỏ chọn</button>
        </div>
      </div>
      <Kpis b={{ items: it.kpis }} big={big} />
      <div className="dr-foot">
        <p className="dr-note">💡 {it.note}</p>
        <button className="btn sm" onClick={() => setMore(!more)} aria-expanded={more}>{more ? "Thu gọn ▴" : "Xem thêm ▾"}</button>
      </div>
      {more && <table className="table"><tbody>{it.detail.map(([k, v]) => <tr key={k}><td>{k}</td><td><b>{v}</b></td></tr>)}</tbody></table>}
    </section>
  );
}

export function Solutions({ items }) {
  return (
    <div className="sol-list">
      {items.map((x, i) => {
        const parts = String(x).split(" — ");
        return (
          <div key={i} className="sol">
            <span className="sol-n">{i + 1}</span>
            <div><b>{parts[0]}</b>{parts.length > 1 && <div className="sol-meta">{parts.slice(1).map((m) => <span key={m}>{m}</span>)}</div>}</div>
          </div>
        );
      })}
    </div>
  );
}

// API trình duyệt (toàn màn hình, clipboard) trả về promise có thể bị từ chối → luôn bắt lỗi để không văng màn hình lỗi đỏ
export function safe(fn) {
  try { const p = fn(); if (p && typeof p.catch === "function") p.catch(() => {}); } catch { /* trình duyệt không cho phép: bỏ qua */ }
}

export function Present({ d, onClose }) {
  const base = d.spec;
  const spec = (base.solutions || []).length ? { ...base, pages: [...base.pages, { title: "Đề xuất giải pháp", blocks: [], solutions: base.solutions }] } : base;
  const [i, setI] = useState(0);
  const [auto, setAuto] = useState(true);
  const ref = useRef(null);
  const n = spec.pages.length;
  const go = useCallback((k) => setI((x) => (x + k + n) % n), [n]);
  useEffect(() => {
    const onKey = (e) => {
      if (["ArrowRight", "ArrowLeft", "Escape", "Space", "PageDown", "PageUp"].includes(e.code)) { e.preventDefault(); e.stopPropagation(); }
      if (e.code === "ArrowRight" || e.code === "PageDown") { setAuto(false); go(1); }
      if (e.code === "ArrowLeft" || e.code === "PageUp") { setAuto(false); go(-1); }
      if (e.code === "Space") setAuto((a) => !a);
      if (e.code === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey, true);
    return () => { window.removeEventListener("keydown", onKey, true); if (document.fullscreenElement) safe(() => document.exitFullscreen()); };
  }, [go, onClose]);
  useEffect(() => {
    if (!auto) return undefined;
    const t = setTimeout(() => go(1), 10000);
    return () => clearTimeout(t);
  }, [auto, i, go]);
  const page = spec.pages[i];
  const dd = useDrill(base);
  return (
    <div className="pr" ref={ref} role="dialog" aria-label={"Trình chiếu " + spec.title}>
      <header className="pr-head">
        <div>
          <small>{spec.title} · {i + 1}/{n}</small>
          <h1>{spec.headline}</h1>
        </div>
        <div className="row">
          <button className="btn" onClick={() => setAuto(!auto)}>{auto ? "⏸ Tự chuyển" : "▶ Tự chuyển"}</button>
          <button className="btn" title="Chỉ hoạt động khi trình duyệt cho phép" onClick={() => safe(() => (document.fullscreenElement ? document.exitFullscreen() : ref.current?.requestFullscreen?.()))}>⛶ Toàn màn hình</button>
          <button className="btn" onClick={onClose}>Thoát (Esc)</button>
        </div>
      </header>
      <h2 className="pr-title">{page.title}</h2>
      <div className="pr-body">{page.solutions ? <div className="pr-sol"><Solutions items={page.solutions} /></div> : <>
        <DrillPanel d={dd} big />
        <Page page={page} big sel={dd.sel} onSelect={(k) => { setAuto(false); dd.onSelect(k); }} keys={dd.keys} />
      </>}</div>
      <footer className="pr-foot">
        <button className="btn" onClick={() => { setAuto(false); go(-1); }} aria-label="Trang trước">←</button>
        <div className="pr-dots">{spec.pages.map((p, k) => <button key={k} className={k === i ? "on" : ""} onClick={() => { setAuto(false); setI(k); }} aria-label={p.title}><span>{p.title}</span></button>)}</div>
        <button className="btn" onClick={() => { setAuto(false); go(1); }} aria-label="Trang sau">→</button>
        {auto && <span className="pr-timer" key={i} />}
      </footer>
    </div>
  );
}

export function Viewer({ id, token, notify, onBack, standalone, initialSel }) {
  const [d, setD] = useState(null);
  const [present, setPresent] = useState(false);
  const live = id === "ai-monitor";
  const load = useCallback(async () => {
    try { setD(await call(live ? "/dashboards/live/ai-monitor" : "/dashboards/" + id, { token })); } catch (e) { notify(e.message, true); onBack(); }
  }, [id, live, token, notify, onBack]);
  useEffect(() => { load(); if (!live) return undefined; const t = setInterval(load, 5000); return () => clearInterval(t); }, [load, live]);
  if (!d) return <div className="empty">Đang tải dashboard…</div>;
  return <ViewerBody d={d} live={live} standalone={standalone} onBack={onBack} present={present} setPresent={setPresent} initialSel={initialSel} />;
}

export function ViewerBody({ d, live, standalone, onBack, present, setPresent, initialSel }) {
  const spec = d.spec;
  const dd = useDrill(spec, initialSel);
  return (
    <div className="db-view">
      <div className="db-bar">
        <button className="btn" onClick={onBack}>{standalone ? "← Về AI Office" : "← Lịch sử dashboard"}</button>
        <div className="row">
          {live ? <span className="chip h-on_track">● Trực tiếp</span> : <span className={"chip " + (d.status === "draft" ? "h-at_risk" : "h-done")}>{d.status === "draft" ? "Bản nháp · chờ duyệt công bố" : "Đã công bố"}</span>}
          {!live && <span className="muted" style={{ fontSize: 13 }}>Phiên bản {d.version} · {hm(d.created_at)}</span>}
          <button className="btn primary" onClick={() => setPresent(true)}>▶ Trình chiếu</button>
        </div>
      </div>
      <section className="db-hero">
        <small>{spec.subtitle}</small>
        <h2>{spec.title}</h2>
        <p>{spec.headline}</p>
      </section>
      <DrillBar d={dd} />
      <DrillPanel d={dd} />
      {spec.pages.map((p) => (
        <section key={p.title} className="db-sec">
          <h3>{p.title}</h3>
          <Page page={p} sel={dd.sel} onSelect={dd.onSelect} keys={dd.keys} />
        </section>
      ))}
      {(spec.solutions || []).length > 0 && (
        <section className="db-sec">
          <h3>Đề xuất giải pháp (đưa vào báo cáo cuối)</h3>
          <Solutions items={spec.solutions} />
        </section>
      )}
      {present && <Present d={d} onClose={() => setPresent(false)} />}
    </div>
  );
}

export default function Dashboards({ data, token, notify, openId, setOpenId, onCreate }) {
  const [items, setItems] = useState(null);
  const [live, setLive] = useState(false);
  const [mon, setMon] = useState(null);
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState("all");
  const count = data.dashboards ? data.dashboards.count : 0;
  useEffect(() => {
    call("/dashboards", { token }).then((r) => { setItems(r.items); setLive(r.ai_monitor); }).catch((e) => notify(e.message, true));
  }, [token, count, notify, data.kpis.approvals]);
  useEffect(() => {
    if (!live) return;
    call("/dashboards/live/ai-monitor", { token }).then(setMon).catch(() => {});
  }, [live, token, data.kpis.done]);

  if (openId) return <Viewer id={openId} token={token} notify={notify} onBack={() => setOpenId(null)} />;
  const depts = items ? [...new Set(items.map((d) => d.dept_code))] : [];
  const shown = (items || []).filter((d) => filter === "all" || d.dept_code === filter);
  return (
    <div className="db-wrap">
      <section className="db-ask">
        <div>
          <b>Lịch sử dashboard · Hỏi bằng biểu đồ</b>
          <span className="muted">Mọi dashboard agent dựng trong các quy trình đều được lưu ở đây. Bạn cũng có thể gõ câu hỏi, agent sẽ dựng dashboard trả lời.</span>
        </div>
        <form className="row" onSubmit={(e) => { e.preventDefault(); if (q.trim()) { onCreate(q.trim()); setQ(""); } }}>
          <input className="db-input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="vd: Vẽ cho tôi doanh thu 8 tuần gần nhất" aria-label="Câu hỏi" />
          <button className="btn primary" disabled={!q.trim()}>Hỏi</button>
        </form>
        <div className="chips">{ASK.map((a) => <button key={a} className="chipbtn" onClick={() => onCreate(a)}>{a}</button>)}</div>
      </section>

      {live && (
        <button className="db-live" onClick={() => setOpenId("ai-monitor")}>
          <span className="db-live-dot" />
          <span className="grow">
            <small>Giám sát đội AI · cập nhật trực tiếp</small>
            <b>{mon ? mon.headline : "Năng suất, chi phí AI, kiểm soát & an toàn"}</b>
          </span>
          <span className="btn primary sm">Mở</span>
        </button>
      )}

      <div className="db-filter">
        <button className={"chipbtn" + (filter === "all" ? " on" : "")} onClick={() => setFilter("all")}>Tất cả ({items ? items.length : 0})</button>
        {depts.map((d) => <button key={d} className={"chipbtn" + (filter === d ? " on" : "")} onClick={() => setFilter(d)}>{DEPT[d] || d}</button>)}
      </div>

      {items && items.length === 0 && (
        <div className="empty">Chưa có dashboard nào. Chạy màn KPI tuần, hoặc gõ “Dựng dashboard tổng quan công ty cho buổi họp giao ban thứ Hai”.</div>
      )}
      <div className="db-grid">
        {shown.map((d) => (
          <button key={d.id} className={"db-card" + (d.kind === "alert" ? " alert" : "")} onClick={() => setOpenId(d.id)}>
            <span className="row" style={{ justifyContent: "space-between" }}>
              <span className="chip h-none">{d.kind_label}</span>
              <span className={"chip " + (d.status === "draft" ? "h-at_risk" : "h-done")}>{d.status === "draft" ? "Bản nháp" : "Đã công bố"}</span>
            </span>
            <b>{d.title}</b>
            <span className="db-head">{d.headline}</span>
            <small className="muted">{DEPT[d.dept_code] || d.dept_code} · v{d.version} · {hm(d.created_at)}</small>
          </button>
        ))}
      </div>
    </div>
  );
}
