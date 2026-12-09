"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { call, loadToken, openStream, saveToken } from "@/lib/api";
import { dur } from "@/lib/fmt";
import Login from "@/components/Login";
import Overview from "@/components/Overview";
import Timeline from "@/components/Timeline";
import Blockers from "@/components/Blockers";
import Flow from "@/components/Flow";
import Approvals from "@/components/Approvals";
import TaskDrawer from "@/components/TaskDrawer";
import Settings from "@/components/Settings";
import Results from "@/components/Results";
import Dashboards from "@/components/Dashboards";

const WEB_VERSION = "2026.12.09-13"; // phải khớp API_VERSION trong apps/api/aioffice/api.py

const ROLE_NOTE = {
  owner: "Duyệt mọi quyết định L3, xử lý agent bị lặp, uỷ quyền L2 cho trưởng phòng.",
  dept_head: "Chỉ thấy phòng ban của bạn. Việc phòng khác có bàn giao với bạn hiện dạng tóm tắt.",
  auditor: "Thấy toàn bộ để kiểm soát, không thao tác.",
};
const TITLES = {
  tower: ["Control Tower", "Mỗi quy trình: đang ở bước nào, mất bao lâu, có kịp hạn không"],
  timeline: ["Timeline", "Kế hoạch so với thực tế của từng việc"],
  blockers: ["Blockers", "Việc đang kẹt, kẹt vì sao, ai gỡ"],
  flow: ["Phối hợp", "Phụ thuộc và bàn giao giữa các phòng ban"],
  approvals: ["Chờ duyệt", "Đề xuất cần người có quyền quyết định"],
  dashboards: ["Dashboard", "Agent dựng, bạn duyệt, trình chiếu trong buổi họp"],
  results: ["Kết quả", "Trước / Sau: thủ công so với AI agent"],
  settings: ["Cài đặt demo", "Bộ não agent, kịch bản, quỹ lương, uỷ quyền"],
};
const TOAST = {
  "approval.requested": ["Cần duyệt", "#d97706"], "task.loop_detected": ["Agent bị lặp", "#dc2626"], "task.blocked": ["Bị chặn", "#c2410c"],
  "handoff.sent": ["Bàn giao", "#7c3aed"], "handoff.received": ["Đã nhận bàn giao", "#7c3aed"], "handoff.overdue": ["Bàn giao quá hạn", "#dc2626"],
  "task.completed": ["Hoàn thành", "#16a34a"], "demo.act": ["Màn mới", "#4f46e5"], "task.overdue": ["Trễ hạn", "#dc2626"],
  "task.at_risk": ["Có rủi ro", "#d97706"], "task.assigned": ["Chief of Staff chia việc", "#4f46e5"], "agent.think": ["AI đang suy nghĩ", "#7c3aed"], "dashboard.alert": ["Cảnh báo dashboard", "#dc2626"], "dashboard.published": ["Dashboard đã công bố", "#257de0"], "report.ready": ["Báo cáo đã gửi", "#00b894"], "dashboard.created": ["Dashboard sẵn sàng", "#257de0"], "task.escalated": ["Chuyển lên", "#c2410c"],
};

export default function Page() {
  const [token, setToken] = useState(null);
  const [ready, setReady] = useState(false);
  const [me, setMe] = useState(null);
  const [data, setData] = useState(null);
  const [view, setView] = useState("tower");
  const [openTask, setOpenTask] = useState(null);
  const [openDash, setOpenDash] = useState(null);
  const [version, setVersion] = useState(0);
  const [live, setLive] = useState(false);
  const [toast, setToast] = useState(null);
  const [toasts, setToasts] = useState([]);
  const [flash, setFlash] = useState(new Set());
  const [present, setPresent] = useState(false);
  const timer = useRef(null);
  const dataRef = useRef(null);

  useEffect(() => {
    setToken(loadToken());
    try { setPresent(window.localStorage.getItem("aioffice_present") === "1"); } catch { /* bỏ qua */ }
    setReady(true);
  }, []);
  useEffect(() => { dataRef.current = data; }, [data]);

  const notify = useCallback((msg, isErr = false) => {
    setToast({ msg, isErr });
    setTimeout(() => setToast(null), 3500);
  }, []);

  const logout = useCallback(() => { saveToken(null); setToken(null); setMe(null); setData(null); setView("tower"); }, []);

  const refresh = useCallback(async () => {
    if (!token) return;
    try {
      setData(await call("/dashboard", { token }));
      setVersion((v) => v + 1);
    } catch (e) {
      if (e.status === 401) logout(); else notify(e.message, true);
    }
  }, [token, logout, notify]);

  const onEvent = useCallback((e) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(refresh, 200);
    const agent = e.agent_id || e.dept_code;
    if (agent) {
      setFlash((s) => new Set(s).add(agent));
      setTimeout(() => setFlash((s) => { const n = new Set(s); n.delete(agent); return n; }), 1300);
    }
    const look = TOAST[e.type];
    if (look) {
      const ag = (dataRef.current?.agents || []).find((a) => a.id === agent);
      const id = e.id || Math.random();
      setToasts((list) => [{ id, title: look[0], color: look[1], who: ag ? ag.name : "", msg: e.message }, ...list].slice(0, 4));
      setTimeout(() => setToasts((list) => list.filter((x) => x.id !== id)), 6000);
    }
  }, [refresh]);

  useEffect(() => {
    if (!token) return undefined;
    call("/me", { token }).then(setMe).catch(() => logout());
    refresh();
    const es = openStream(token, onEvent, setLive);
    const poll = setInterval(refresh, 3000);
    return () => { es.close(); clearInterval(poll); clearTimeout(timer.current); };
  }, [token, refresh, logout, onEvent]);

  const act = useCallback(async (fn, okMsg) => {
    try { const r = await fn(); if (okMsg) notify(typeof okMsg === "function" ? okMsg(r) : okMsg); refresh(); return true; } catch (e) { notify(e.message, true); return false; }
  }, [notify, refresh]);

  const togglePause = useCallback(() => {
    const d = dataRef.current;
    if (!d || !d.settings) return;
    act(() => call("/settings", { method: "PUT", body: { paused: !d.paused }, token }), d.paused ? "Tiếp tục chạy" : "Đã tạm dừng toàn bộ");
  }, [act, token]);

  useEffect(() => {
    const onOpen = (e) => { setOpenTask(null); setView("dashboards"); setOpenDash(e.detail); };
    window.addEventListener("open-dashboard", onOpen);
    return () => window.removeEventListener("open-dashboard", onOpen);
  }, []);

  useEffect(() => {
    const onKey = (e) => {
      const tag = (e.target && e.target.tagName) || "";
      if (e.code === "Space" && !["INPUT", "TEXTAREA", "SELECT", "BUTTON"].includes(tag)) { e.preventDefault(); togglePause(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [togglePause]);

  function setPresentMode(on) {
    setPresent(on);
    try { window.localStorage.setItem("aioffice_present", on ? "1" : "0"); } catch { /* bỏ qua */ }
  }

  if (!ready) return null;
  if (!token) return <Login onLogin={(t) => { saveToken(t); setToken(t); }} />;
  if (!data || !me) return <div className="login"><div className="muted">Đang tải Control Tower…</div></div>;

  const isOwner = me.role === "owner";
  const k = data.kpis;
  const navs = [
    ["tower", "Tổng quan", 0], ["timeline", "Timeline", 0], ["blockers", "Blockers", k.needs_action], ["flow", "Phối hợp", 0],
    ["approvals", "Chờ duyệt", k.approvals], ["dashboards", "Dashboard", data.dashboards ? data.dashboards.drafts : 0], ["results", "Kết quả", 0], ...(isOwner ? [["settings", "Cài đặt demo", 0]] : []),
  ];
  const kpis = [
    ["Đang chạy", k.running, `trên ${k.total} việc trong phạm vi`, "#2563eb", "tower"],
    ["Cần bạn xử lý", k.needs_action, k.approvals ? `${k.approvals} chờ duyệt · lâu nhất ${dur(k.longest_wait_min)}` : "duyệt, agent lặp, thiếu thông tin", "#dc2626", "blockers"],
    ["Chờ theo kế hoạch", k.waiting_plan, "đợi phòng ban trước bàn giao", "#7c3aed", "flow"],
    ["Trễ hạn / có rủi ro", k.at_risk, "xem Timeline", "#d97706", "timeline"],
    ["Hoàn thành", k.done, `tiết kiệm ~${dur(k.minutes_saved)}`, "#15803d", "results"],
  ];
  const demo = {
    start: (mode) => act(() => call("/demo/start", { method: "POST", body: { mode }, token }), "Bắt đầu ngày làm việc"),
    next: () => act(() => call("/demo/next", { method: "POST", token }), (r) => (r.title ? "Màn mới: " + r.title : "Đã hết màn")),
    incident: (kind) => act(() => call("/demo/incident", { method: "POST", body: { kind }, token }), (r) => r.message),
    pause: togglePause,
    restart: () => { if (window.confirm("Làm lại kịch bản từ đầu?")) act(() => call("/demo/reset", { method: "POST", token }), "Đã đặt lại demo"); },
  };
  const onDecide = async (id, decision, note_) => {
    const ok = await act(() => call(`/approvals/${id}/decide`, { method: "POST", body: { decision, note: note_ }, token }),
      decision === "approved" ? "Đã duyệt — xem tiến trình ở Tổng quan" : "Đã từ chối — agent đang điều chỉnh, xem ở Tổng quan");
    if (ok) { setOpenTask(null); setView("tower"); window.scrollTo({ top: 0, behavior: "smooth" }); }
    return ok;
  };
  const onAction = (id, action, hint) => act(() => call(`/tasks/${id}/unblock`, { method: "POST", body: { action, hint }, token }), "Đã gửi");
  const onCreate = (text, dept) => act(() => call("/tasks", { method: "POST", body: { text, dept }, token }), "Đã giao việc");

  return (
    <div className={"shell" + (present ? " present" : "")}>
      <nav className="nav" aria-label="Điều hướng chính">
        <div className="brand"><div className="logo">AI</div><div><b>{data.brand.name}</b><small>{data.brand.company} · dữ liệu giả lập</small></div></div>
        {navs.map(([key, label, badge]) => (
          <button key={key} className={"navbtn" + (view === key ? " on" : "")} onClick={() => { setView(key); if (key === "dashboards") setOpenDash(null); }}>
            <span>{label}</span>{badge > 0 && <span className={"badge" + (key === "blockers" ? " red" : "")}>{badge}</span>}
          </button>
        ))}
        <div style={{ flexGrow: 1, minHeight: 20 }} />
        <div className="nav-card"><b>{me.name}</b>{ROLE_NOTE[me.role] || ROLE_NOTE.dept_head}{me.l2_depts.length > 0 && !isOwner ? <><br />Được duyệt L2: {me.l2_depts.join(", ")}</> : null}</div>
        <button className="navbtn" onClick={logout} style={{ marginBottom: 6 }}>⇄ Đổi vai trò</button>
      </nav>

      <main className="main">
        <header className="header">
          <div>
            <h1 style={{ fontSize: 26 }}>{TITLES[view][0]}</h1>
            <p>{TITLES[view][1]} · {me.name}</p>
          </div>
          <div className="row">
            <span className="pill"><b>{data.clock_label}</b><span className="muted tech">{data.paused ? "đã tạm dừng" : data.clock_running ? "đang chạy" : "đứng yên"}</span></span>
            <span className="pill tech"><span className={"dot" + (live ? " pulse" : "")} style={{ background: live ? "#16a34a" : "#d97706" }} />{live ? "Realtime" : "Cập nhật mỗi 3 giây"}</span>
            {data.settings && <span className="pill tech" title={data.settings.live_info}><span className="dot" style={{ background: data.settings.mode === "sim" ? "#9aa1b2" : data.settings.live_ready ? "#16a34a" : "#d97706" }} />{{ sim: "Mô phỏng", hybrid: "Hybrid", live: "Tự chủ" }[data.settings.mode] || "Mô phỏng"}{data.settings.mode !== "sim" && ` · ${data.settings.model_label || "model trên máy"}`}</span>}
            {isOwner && <button className="btn" style={{ height: 40 }} onClick={togglePause}>{data.paused ? "▶ Tiếp tục" : "⏸ Tạm dừng"}</button>}
            <button className={"btn" + (present ? " primary" : "")} style={{ height: 40 }} onClick={() => setPresentMode(!present)}>Trình chiếu</button>
          </div>
        </header>

        {data.version !== WEB_VERSION && (
          <div className="version-banner">
            API đang chạy phiên bản cũ ({data.version || "không rõ"}), nên một số chức năng (chọn model, quỹ lương…) không hoạt động.
            Hãy đóng tất cả cửa sổ đen của AI Office rồi nháy đúp lại start-demo.bat.
          </div>
        )}
        {data.paused && (
          <div className="paused-banner">
            <span>⏸ Đang tạm dừng toàn bộ: đồng hồ và agent đứng yên. Nhấn Space hoặc nút Tiếp tục để chạy lại.</span>
            {isOwner && <button className="btn sm" onClick={togglePause}>▶ Tiếp tục</button>}
          </div>
        )}

        <section className="kpis" aria-label="Chỉ số">
          {kpis.map(([l, v, s, c, go]) => (
            <button key={l} className={"kpi" + (v ? "" : " zero")} onClick={() => setView(go)}>
              <div className="l">{l}</div><div className="v" style={{ color: c }}>{v}</div><div className="s">{s}</div>
            </button>
          ))}
        </section>

        {view === "tower" && <Overview data={data} me={me} onOpen={setOpenTask} onCreate={onCreate} goto={setView} demo={demo} flashAgents={flash} />}
        {view === "timeline" && <Timeline data={data} onOpen={setOpenTask} />}
        {view === "blockers" && <Blockers data={data} onAction={onAction} onOpen={setOpenTask} goto={setView} />}
        {view === "flow" && <Flow data={data} onOpen={setOpenTask} />}
        {view === "approvals" && <Approvals data={data} onDecide={onDecide} onOpen={setOpenTask} />}
        {view === "dashboards" && <Dashboards data={data} token={token} notify={notify} openId={openDash} setOpenId={setOpenDash} onCreate={(t) => onCreate(t)} />}
        {view === "results" && <Results data={data} />}
        {view === "settings" && data.settings && <Settings data={data} token={token} notify={notify} refresh={refresh} demo={demo} />}
      </main>

      {openTask && <TaskDrawer id={openTask} token={token} version={version} onClose={() => setOpenTask(null)} onOpen={setOpenTask} />}
      <div className="toasts" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className="ntf" style={{ "--c": t.color }}><b>{t.title}{t.who ? " · " + t.who : ""}</b>{t.msg}</div>
        ))}
      </div>
      {toast && <div className={"toast" + (toast.isErr ? " err" : "")} role="status">{toast.msg}</div>}
    </div>
  );
}
