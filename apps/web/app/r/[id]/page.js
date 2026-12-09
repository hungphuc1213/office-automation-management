"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { call, loadToken } from "@/lib/api";
import Report from "@/components/Report";

// Link báo cáo hoàn chỉnh: /r/<mã báo cáo>. In hoặc lưu PDF bằng nút "In / Lưu PDF".
export default function ReportPage() {
  const { id } = useParams();
  const [state, setState] = useState({ loading: true });
  useEffect(() => {
    const token = loadToken();
    if (!token) { setState({ error: "Cần đăng nhập AI Office để xem báo cáo." }); return; }
    call("/reports/" + id, { token }).then((r) => setState({ r })).catch((e) => setState({ error: e.message }));
  }, [id]);
  if (state.loading) return <div className="login"><div className="muted">Đang tải báo cáo…</div></div>;
  if (state.error) return <div className="login"><div className="card" style={{ textAlign: "center" }}><p>{state.error}</p><a className="btn primary" href="/" style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}>Mở AI Office</a></div></div>;
  return (
    <main className="rpt-page">
      <div className="no-print rpt-top"><a className="btn" href="/" style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}>← Về AI Office</a></div>
      <Report r={state.r.content} reportId={state.r.id} />
    </main>
  );
}
