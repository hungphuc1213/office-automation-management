"use client";
import { Suspense, useEffect, useState } from "react";
import { useParams, useSearchParams } from "next/navigation";
import { loadToken } from "@/lib/api";
import { Viewer } from "@/components/Dashboards";

// Link dashboard chi tiết: /d/<mã dashboard>. Dùng phiên đăng nhập hiện tại của AI Office (cùng trình duyệt).
function DashboardLink() {
  const { id } = useParams();
  const search = useSearchParams();
  const initialSel = search ? search.get("chon") : null;
  const [token, setToken] = useState(undefined);
  const [msg, setMsg] = useState(null);
  useEffect(() => { setToken(loadToken()); }, []);
  if (token === undefined) return null;
  if (!token) {
    return (
      <div className="login"><div className="card" style={{ maxWidth: 460, textAlign: "center" }}>
        <h2 style={{ fontSize: 18 }}>Cần đăng nhập để xem dashboard</h2>
        <p className="muted">Mở AI Office, chọn vai trò, rồi bấm lại link dashboard.</p>
        <a className="btn primary" href="/" style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}>Mở AI Office</a>
      </div></div>
    );
  }
  return (
    <main className="main" style={{ maxWidth: 1400, margin: "0 auto" }}>
      {msg && <div className="toast err" role="status">{msg}</div>}
      <Viewer id={id} token={token} initialSel={initialSel} standalone notify={(m, err) => { if (err) setMsg(m); }} onBack={() => { window.location.href = "/"; }} />
    </main>
  );
}


export default function Page() {
  return <Suspense fallback={null}><DashboardLink /></Suspense>;
}
