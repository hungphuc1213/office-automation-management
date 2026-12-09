"use client";
import { useState } from "react";

// Bảng màu phân loại đã kiểm định (thứ tự cố định, không xoay vòng). Tối đa 3 chuỗi/biểu đồ.
export const SERIES = ["#257de0", "#f47230", "#00b894"];
const MUTED = "#a9c9ef";
const TONE = { good: "#166534", bad: "#b91c1c", warn: "#92400e", neutral: "#5d6475" };
const TONE_BG = { good: "#16a34a", bad: "#dc2626", warn: "#d97706", neutral: "#257de0" };

const fmt = (v) => (typeof v === "number" ? (Math.abs(v) >= 1000 ? v.toLocaleString("vi-VN") : String(Math.round(v * 10) / 10).replace(".", ",")) : v);

function nice(max, min = 0, ticks = 4) {
  const span = Math.max(max - min, 1e-9);
  const raw = span / ticks;
  const mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) || raw;
  const lo = Math.floor(min / step) * step;
  const hi = Math.ceil(max / step) * step;
  const out = [];
  for (let v = lo; v <= hi + step / 2; v += step) out.push(Math.round(v * 1000) / 1000);
  return out;
}

function TableView({ head, rows }) {
  return (
    <div className="ch-table"><table className="table"><thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{fmt(c)}</td>)}</tr>)}</tbody></table></div>
  );
}

function Frame({ title, legend, table, children, big, hint }) {
  const [tab, setTab] = useState(false);
  return (
    <figure className={"ch" + (big ? " big" : "")}>
      <figcaption>
        <b>{title}{hint && <span className="ch-hint">Bấm để xem chi tiết</span>}</b>
        <span className="ch-tools">
          {legend && legend.length > 1 && <span className="ch-legend">{legend.map((l, i) => <span key={l}><i style={{ background: SERIES[i] }} />{l}</span>)}</span>}
          {table && <button className="ch-btn" onClick={() => setTab(!tab)} aria-pressed={tab}>{tab ? "Biểu đồ" : "Bảng"}</button>}
        </span>
      </figcaption>
      {tab && table ? <TableView {...table} /> : children}
    </figure>
  );
}

function Tip({ tip }) {
  if (!tip) return null;
  return (
    <div className="ch-tip" style={{ left: `${tip.x}%`, top: `${tip.y}%` }}>
      <b>{tip.title}</b>
      {tip.rows.map(([name, v, c]) => <span key={name}>{c && <i style={{ background: c }} />}{name}: <b>{fmt(v)}</b>{tip.unit ? " " + tip.unit : ""}</span>)}
    </div>
  );
}

export function LineChart({ b, big, solo, sel, onSelect, keys }) {
  const [hover, setHover] = useState(null);
  const can = (k) => !!(onSelect && keys && keys.has(k));
  const selI = sel ? b.x.indexOf(sel) : -1;
  const W = solo ? 1200 : 640, H = solo ? (big ? 330 : 300) : (big ? 300 : 240), L = 46, R = 46, T = 14, B = 28;
  const all = b.series.flatMap((s) => s.values);
  const ticks = nice(Math.max(...all), Math.min(...all) * 0.96);
  const lo = ticks[0], hi = ticks[ticks.length - 1];
  // Không gridline: chỉ ghi số ở điểm đầu, cao nhất, thấp nhất (điểm cuối ghi riêng bên phải)
  const keyPoints = (v) => [...new Set([0, v.indexOf(Math.max(...v)), v.indexOf(Math.min(...v))])].filter((i) => i !== v.length - 1);
  const labelAbove = (s, si, i) => {
    const other = b.series.filter((_, k) => k !== si).map((o) => o.values[i]);
    return other.length === 0 ? s.values[i] === Math.max(...s.values) || i === 0 : other.every((o) => s.values[i] >= o);
  };
  const x = (i) => L + (i * (W - L - R)) / Math.max(b.x.length - 1, 1);
  const y = (v) => T + (1 - (v - lo) / (hi - lo || 1)) * (H - T - B);
  const tip = hover === null ? null : { x: (x(hover) / W) * 100, y: 8, title: b.x[hover], unit: b.unit,
    rows: b.series.map((s, i) => [s.name, s.values[hover], SERIES[i]]) };
  return (
    <Frame title={b.title} legend={b.series.map((s) => s.name)} big={big} hint={b.x.some(can)}
      table={{ head: ["", ...b.series.map((s) => s.name)], rows: b.x.map((xx, i) => [xx, ...b.series.map((s) => s.values[i])]) }}>
      <div className="ch-plot">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={b.title} onMouseLeave={() => setHover(null)}>
          {b.x.map((xx, i) => <text key={xx} x={x(i)} y={H - 8} textAnchor="middle" className={"ch-ax" + (i === selI ? " on" : "")}>{xx}</text>)}
          <line x1={L} x2={W - R} y1={H - B} y2={H - B} className="ch-base" />
          {selI >= 0 && <rect x={x(selI) - 18} y={T} width="36" height={H - T - B} className="ch-selband" />}
          {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} className="ch-cross" />}
          {b.series.map((s, si) => (
            <g key={s.name}>
              <path d={s.values.map((v, i) => `${i ? "L" : "M"}${x(i)},${y(v)}`).join(" ")} fill="none" stroke={SERIES[si]} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
              <circle cx={x(s.values.length - 1)} cy={y(s.values[s.values.length - 1])} r="4.5" fill={SERIES[si]} stroke="#fff" strokeWidth="2" />
              <text x={x(s.values.length - 1) + 8} y={y(s.values[s.values.length - 1]) + 4} className="ch-end">{fmt(s.values[s.values.length - 1])}</text>
              {keyPoints(s.values).map((i) => (
                <g key={i}>
                  <circle cx={x(i)} cy={y(s.values[i])} r="3.5" fill="#fff" stroke={SERIES[si]} strokeWidth="2" />
                  <text x={x(i)} y={y(s.values[i]) + (labelAbove(s, si, i) ? -9 : 17)} textAnchor="middle" className="ch-val">{fmt(s.values[i])}</text>
                </g>
              ))}
              {hover !== null && <circle cx={x(hover)} cy={y(s.values[hover])} r="4.5" fill={SERIES[si]} stroke="#fff" strokeWidth="2" />}
              {selI >= 0 && selI !== s.values.length - 1 && <g><circle cx={x(selI)} cy={y(s.values[selI])} r="6" fill={SERIES[si]} stroke="#fff" strokeWidth="2" />
                <text x={x(selI)} y={y(s.values[selI]) - 11} textAnchor="middle" className="ch-end">{fmt(s.values[selI])}</text></g>}
            </g>
          ))}
          {b.x.map((xx, i) => <rect key={"h" + i} x={x(i) - (W - L - R) / Math.max(b.x.length - 1, 1) / 2} y={T} width={(W - L - R) / Math.max(b.x.length - 1, 1)} height={H - T - B} fill="transparent" onMouseEnter={() => setHover(i)}
            onClick={() => can(b.x[i]) && onSelect(b.x[i])} style={{ cursor: can(b.x[i]) ? "pointer" : "default" }} />)}
        </svg>
        <Tip tip={tip} />
      </div>
    </Frame>
  );
}

export function BarChart({ b, big, solo, sel, onSelect, keys }) {
  const [hover, setHover] = useState(null);
  const can = (k) => !!(onSelect && keys && keys.has(k));
  const hasSel = sel && b.categories.includes(sel);
  const dim = (c) => (hasSel && c !== sel ? 0.28 : 1);
  const pick = (c) => can(c) && onSelect(c);
  const n = b.series.length;
  const cats = b.categories;
  const all = b.series.flatMap((s) => s.values);
  const ticks = nice(Math.max(...all, 0));
  const hi = ticks[ticks.length - 1] || 1;
  // đang chọn 1 mục: mục đó tô màu đậm, các mục khác mờ đi; chưa chọn: tô nổi tuần/quý cuối (nếu có)
  const color = (si, ci) => (b.highlight_last && n === 1 && !(sel && cats.includes(sel)) ? (ci === cats.length - 1 ? SERIES[0] : MUTED) : SERIES[si]);
  const tipFor = (ci, px, py) => ({ x: px, y: py, title: cats[ci], unit: b.unit, rows: b.series.map((s, si) => [s.name, s.values[ci], n > 1 ? SERIES[si] : null]) });
  const table = { head: ["", ...b.series.map((s) => s.name)], rows: cats.map((c, i) => [c, ...b.series.map((s) => s.values[i])]) };

  if (b.horizontal) {
    const rowH = 30, L = 150, R = 56, W = solo ? 1200 : 640, H = cats.length * rowH + 8;
    const bw = Math.min(18, (rowH - 8) / n);
    const x = (v) => (v / hi) * (W - L - R);
    return (
      <Frame title={b.title} legend={b.series.map((s) => s.name)} table={table} big={big} hint={cats.some(can)}>
        <div className="ch-plot">
          <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={b.title} onMouseLeave={() => setHover(null)}>
            {cats.map((c, ci) => {
              const y0 = 4 + ci * rowH + (rowH - bw * n - 2 * (n - 1)) / 2;
              return (
                <g key={c} onMouseEnter={() => setHover(ci)} onClick={() => pick(c)} style={{ cursor: can(c) ? "pointer" : "default", opacity: dim(c) }}>
                  <rect x="0" y={4 + ci * rowH} width={W} height={rowH} fill={c === sel ? "#eaf2ff" : hover === ci ? "#f3f5fa" : "transparent"} />
                  <text x={L - 10} y={4 + ci * rowH + rowH / 2 + 4} textAnchor="end" className={"ch-cat" + (c === sel ? " on" : "")}>{c}</text>
                  {b.series.map((s, si) => {
                    const w = Math.max(x(s.values[ci]), 2), yy = y0 + si * (bw + 2);
                    return <g key={si}><path d={`M${L},${yy} h${Math.max(w - 4, 0)} q4,0 4,4 v${bw - 8} q0,4 -4,4 h-${Math.max(w - 4, 0)} z`} fill={color(si, ci)} />
                      <text x={L + w + 6} y={yy + bw / 2 + 4} className="ch-val">{fmt(s.values[ci])}</text></g>;
                  })}
                </g>);
            })}
          </svg>
          {hover !== null && <Tip tip={tipFor(hover, 60, ((4 + hover * rowH) / H) * 100)} />}
        </div>
      </Frame>
    );
  }
  const W = solo ? 1200 : 640, H = solo ? (big ? 330 : 300) : (big ? 300 : 240), L = 12, R = 12, T = 22, B = 30;
  const band = (W - L - R) / cats.length;
  const bw = Math.min(24, (band * 0.7 - 2 * (n - 1)) / n);
  const y = (v) => T + (1 - v / hi) * (H - T - B);
  const showVals = cats.length * n <= 24;
  return (
    <Frame title={b.title} legend={b.series.map((s) => s.name)} table={table} big={big} hint={cats.some(can)}>
      <div className="ch-plot">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={b.title} onMouseLeave={() => setHover(null)}>
          {cats.map((c, ci) => {
            const gx = L + ci * band + (band - (bw * n + 2 * (n - 1))) / 2;
            return (
              <g key={c} onMouseEnter={() => setHover(ci)} onClick={() => pick(c)} style={{ cursor: can(c) ? "pointer" : "default", opacity: dim(c) }}>
                <rect x={L + ci * band} y={T} width={band} height={H - T - B} fill={c === sel ? "#eaf2ff" : hover === ci ? "#f3f5fa" : "transparent"} />
                {b.series.map((s, si) => {
                  const v = s.values[ci], top = y(v), h = Math.max(H - B - top, 1), xx = gx + si * (bw + 2);
                  return <g key={si}>
                    <path d={`M${xx},${H - B} v-${Math.max(h - 4, 0)} q0,-4 4,-4 h${bw - 8} q4,0 4,4 v${Math.max(h - 4, 0)} z`} fill={color(si, ci)} />
                    {showVals && <text x={xx + bw / 2} y={top - 5} textAnchor="middle" className="ch-val">{fmt(v)}</text>}
                  </g>;
                })}
                <text x={L + ci * band + band / 2} y={H - 10} textAnchor="middle" className={"ch-ax" + (c === sel ? " on" : "")}>{c.length > 14 ? c.slice(0, 13) + "…" : c}</text>
              </g>);
          })}
          <line x1={L} x2={W - R} y1={H - B} y2={H - B} className="ch-base" />
        </svg>
        {hover !== null && <Tip tip={tipFor(hover, ((L + hover * band + band / 2) / W) * 100, 6)} />}
      </div>
    </Frame>
  );
}

export function Funnel({ b, big, sel, onSelect, keys }) {
  const can = (k) => !!(onSelect && keys && keys.has(k));
  const max = Math.max(...b.steps.map((s) => s.value), 1);
  const first = b.steps[0]?.value || 1;
  return (
    <Frame title={b.title} big={big} hint={b.steps.some((x) => can(x.label))} table={{ head: ["Giai đoạn", "Số lượng", "% so với đầu phễu"], rows: b.steps.map((s) => [s.label, s.value, Math.round((s.value / first) * 100) + "%"]) }}>
      <div className="ch-funnel">
        {b.steps.map((s, i) => (
          <div key={s.label} className={"fn-row" + (can(s.label) ? " can" : "") + (sel === s.label ? " on" : "")} title={`${s.label}: ${s.value}`}
            onClick={() => can(s.label) && onSelect(s.label)} style={{ opacity: sel && b.steps.some((x) => x.label === sel) && sel !== s.label ? 0.35 : 1 }}>
            <span className="fn-label">{s.label}</span>
            <span className="fn-track"><span className="fn-bar" style={{ width: `${Math.max((s.value / max) * 100, 2)}%`, background: SERIES[0], opacity: 1 - i * 0.12 }} /></span>
            <span className="fn-val"><b>{fmt(s.value)}</b><small>{Math.round((s.value / first) * 100)}%</small></span>
          </div>
        ))}
      </div>
    </Frame>
  );
}

export function Kpis({ b, big }) {
  return (
    <div className={"kp-row" + (big ? " big" : "")}>
      {b.items.map((k) => (
        <div key={k.label} className="kp">
          <span className="kp-l">{k.label}</span>
          <span className="kp-v">{fmt(k.value)}<small>{k.unit}</small></span>
          {k.delta !== null && k.delta !== undefined ? (
            <span className="kp-d" style={{ color: TONE[k.tone] || TONE.neutral }}>{k.delta > 0 ? "▲" : k.delta < 0 ? "▼" : "■"} {k.delta > 0 ? "+" : ""}{fmt(k.delta)}{k.delta_label}</span>
          ) : k.note ? <span className="kp-d" style={{ color: TONE.neutral }}>{k.note}</span> : <span className="kp-d" style={{ color: TONE[k.tone] || TONE.neutral }}>{k.tone === "bad" ? "● Cần chú ý" : k.tone === "good" ? "● Tốt" : " "}</span>}
        </div>
      ))}
    </div>
  );
}

export function Progress({ b }) {
  return (
    <Frame title={b.title}>
      <div className="pg-list">
        {b.items.map((it) => (
          <div key={it.label} className="pg">
            <div className="pg-top"><span>{it.label}</span><b>{fmt(it.value)} / {fmt(it.max)} {it.unit}</b></div>
            <div className="pg-track"><div style={{ width: `${Math.min((it.value / it.max) * 100, 100)}%`, background: TONE_BG[it.tone] || TONE_BG.neutral }} /></div>
          </div>
        ))}
      </div>
    </Frame>
  );
}

export function DataTable({ b }) {
  return <Frame title={b.title}><TableView head={b.columns} rows={b.rows} /></Frame>;
}

export function Insights({ b, big }) {
  return (
    <div className={"ins" + (big ? " big" : "")}>
      <b>{b.title}</b>
      <ol>{(b.items || []).map((x, i) => <li key={i}>{x}</li>)}</ol>
    </div>
  );
}

export function Block({ b, big, solo, sel, onSelect, keys }) {
  const C = { kpis: Kpis, line: LineChart, bar: BarChart, funnel: Funnel, table: DataTable, insights: Insights, progress: Progress }[b.type];
  return C ? <C b={b} big={big} solo={solo} sel={sel} onSelect={onSelect} keys={keys} /> : null;
}
