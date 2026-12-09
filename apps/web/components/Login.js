"use client";
import { useEffect, useState } from "react";
import { call } from "@/lib/api";

const LOOK = {
  owner: ["OW", "#4f46e5"], head_hr: ["HR", "#be185d"], head_fin: ["TC", "#047857"],
  head_sales: ["KD", "#c2410c"], head_ops: ["VH", "#0e7490"], auditor: ["KS", "#475569"],
};
const GROUPS = [["owner", "Người quản lý"], ["dept_head", "Trưởng phòng · chỉ thấy phòng của mình"], ["auditor", "Kiểm soát · chỉ đọc"]];
const DEPT = { hr: "Nhân sự", finance: "Tài chính", sales: "Kinh doanh", ops: "Vận hành", admin: "Hành chính" };

const CODE_KEY = "aioffice_access_code";

export default function Login({ onLogin }) {
  const [members, setMembers] = useState([]);
  const [error, setError] = useState("");
  const [cfg, setCfg] = useState(null);
  const [waking, setWaking] = useState(false);
  const [code, setCode] = useState("");

  useEffect(() => {
    try { setCode(window.localStorage.getItem(CODE_KEY) || ""); } catch { /* bỏ qua */ }
    let alive = true;
    const slow = setTimeout(() => alive && setWaking(true), 3000);
    // Bản public chạy trên Render gói free: server ngủ sau 15 phút không dùng, thức dậy mất khoảng 1 phút → thử lại tối đa ~2 phút
    async function connect(tries) {
      try {
        const [c, m] = await Promise.all([call("/config").catch(() => ({})), call("/members")]);
        if (!alive) return;
        setCfg(c); setMembers(m); setWaking(false); setError("");
      } catch (e) {
        if (!alive) return;
        if (tries > 0) { setWaking(true); setTimeout(() => connect(tries - 1), 4000); return; }
        setWaking(false);
        setError("Không kết nối được API. Bản chạy trên máy: kiểm tra cửa sổ \"AI Office API\". Bản public: thử tải lại trang sau 1 phút. (" + e.message + ")");
      }
    }
    connect(30);
    return () => { alive = false; clearTimeout(slow); };
  }, []);

  async function pick(id) {
    if (cfg && cfg.access_code_required && !code.trim()) { setError("Nhập mã truy cập trước khi chọn vai trò."); return; }
    try {
      const r = await call("/login", { method: "POST", body: { member_id: id, code: code.trim() } });
      try { if (code.trim()) window.localStorage.setItem(CODE_KEY, code.trim()); } catch { /* bỏ qua */ }
      onLogin(r.token);
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div className="login">
      <div className="login-card">
        <div className="brand" style={{ padding: 0 }}>
          <div className="logo">AI</div>
          <div><b style={{ fontSize: 18 }}>AI Office</b><small style={{ color: "var(--muted)" }}>1 người quản lý · 6 AI agent · dữ liệu giả lập</small></div>
        </div>
        <div>
          <h1 style={{ fontSize: 20 }}>Vào với vai trò</h1>
          <p className="muted" style={{ fontSize: 14, margin: "6px 0 0" }}>{cfg && cfg.access_code_required ? "Nhập mã truy cập rồi chọn vai trò." : "Bản demo không cần mật khẩu."} Mỗi vai trò chỉ thấy đúng phạm vi được phân quyền.</p>
        </div>
        {waking && !members.length && (
          <div className="preview" style={{ display: "flex", gap: 10, alignItems: "center" }}>
            <span className="dot pulse" style={{ background: "#d97706", width: 10, height: 10 }} />
            Đang đánh thức server demo (server miễn phí ngủ khi không ai dùng, mất khoảng 1 phút)…
          </div>
        )}
        {cfg && cfg.access_code_required && (
          <label style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 13, fontWeight: 600 }}>
            Mã truy cập demo
            <input type="password" value={code} onChange={(e) => setCode(e.target.value)} placeholder="Nhập mã được chủ demo cung cấp"
              style={{ height: 42, border: "1px solid #d5d9e3", borderRadius: 10, padding: "0 12px", fontSize: 15 }} autoComplete="off" />
          </label>
        )}
        {error && <div className="preview" style={{ color: "var(--bad)" }}>{error}</div>}
        {GROUPS.map(([role, label]) => {
          const list = members.filter((m) => m.role === role);
          if (!list.length) return null;
          return (
            <div key={role} style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              <div className="role-group">{label}</div>
              {list.map((m) => {
                const [ab, color] = LOOK[m.id] || [m.name.slice(0, 2), "#475569"];
                return (
                  <button key={m.id} className="who" onClick={() => pick(m.id)}>
                    <div className="avatar" style={{ background: color }}>{ab}</div>
                    <div style={{ flexGrow: 1 }}>
                      <div style={{ fontWeight: 600 }}>{m.name}</div>
                      <div className="muted" style={{ fontSize: 13 }}>
                        {m.role === "owner" ? "Thấy toàn bộ · duyệt mọi quyết định" : m.role === "auditor" ? "Thấy toàn bộ · không thao tác" : "Thấy: " + m.depts.map((d) => DEPT[d] || d).join(", ")}
                      </div>
                    </div>
                    <span aria-hidden="true" className="muted">→</span>
                  </button>
                );
              })}
            </div>
          );
        })}
      </div>
    </div>
  );
}
