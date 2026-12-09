"""Dashboard do agent dựng: bản thiết kế (spec JSON) + biểu đồ vẽ bằng SVG ở web.

Số liệu và biểu đồ do code tính (không thể sai số). Model trên máy (chế độ Hybrid) chỉ viết
tiêu đề kết luận và insight. Không có model thì dùng insight mẫu tính từ chính số liệu.
"""
import json
import re
import uuid

from . import db, demo_data as D, finance
from .clock import clock

NEED_PUBLISH: set = set()  # dashboard là một bước trong quy trình: dựng xong là xem được ngay (không cần duyệt riêng)
DEPT_OF = {"kpi_weekly": "ops", "company": "cos", "hr_funnel": "hr", "finance_month": "finance", "sales_pipeline": "sales",
           "admin_ops": "admin", "fund_decision": "finance", "alert": "ops", "adhoc": "ops", "ai_monitor": "cos", "finance_annual": "finance"}
LABEL = {"kpi_weekly": "KPI tuần", "company": "Tổng quan công ty", "hr_funnel": "Tuyển dụng", "finance_month": "Chi phí tháng",
         "sales_pipeline": "Pipeline kinh doanh", "admin_ops": "Hành chính", "fund_decision": "Quyết định quỹ lương",
         "alert": "Cảnh báo", "adhoc": "Câu hỏi nhanh", "ai_monitor": "Giám sát đội AI", "finance_annual": "Tài chính năm"}


def _pct(a, b):
    return round((a - b) / b * 100, 1) if b else 0.0


def K(label, value, unit="", delta=None, delta_label="", tone="neutral", note=""):
    return {"label": label, "value": value, "unit": unit, "delta": delta, "delta_label": delta_label, "tone": tone, "note": note}


# ---------------------------------------------------------------- phần số liệu theo phòng
def sec_ops():
    w, p = D.WEEKLY_METRICS[-1], D.WEEKLY_METRICS[-2]
    weeks = [r["week"] for r in D.WEEKLY_METRICS]
    data = {"tuan": w["week"], "doanh_thu_trieu": w["revenue"], "doanh_thu_pct": _pct(w["revenue"], p["revenue"]),
            "mrr_trieu": w["mrr"], "mrr_pct": _pct(w["mrr"], p["mrr"]), "khach_moi": w["new_customers"],
            "khach_moi_chenh": w["new_customers"] - p["new_customers"], "roi_di": w["churned"], "roi_di_chenh": w["churned"] - p["churned"],
            "ticket": w["tickets"], "ticket_pct": _pct(w["tickets"], p["tickets"])}
    kpis = {"type": "kpis", "items": [
        K("Doanh thu", w["revenue"], "tr", data["doanh_thu_pct"], "% so với " + p["week"], "good" if data["doanh_thu_pct"] >= 0 else "bad"),
        K("MRR", w["mrr"], "tr", data["mrr_pct"], "% so với " + p["week"], "good" if data["mrr_pct"] >= 0 else "bad"),
        K("Khách mới", w["new_customers"], "", data["khach_moi_chenh"], " khách", "good" if data["khach_moi_chenh"] >= 0 else "bad"),
        K("Khách rời đi", w["churned"], "", data["roi_di_chenh"], " khách", "bad" if data["roi_di_chenh"] > 0 else "good"),
        K("Ticket hỗ trợ", w["tickets"], "", data["ticket_pct"], "%", "bad" if data["ticket_pct"] > 0 else "good")]}
    trend = {"type": "line", "title": "Doanh thu và MRR 8 tuần (triệu đồng)", "unit": "tr", "x": weeks,
             "series": [{"name": "Doanh thu", "values": [r["revenue"] for r in D.WEEKLY_METRICS]},
                        {"name": "MRR", "values": [r["mrr"] for r in D.WEEKLY_METRICS]}]}
    cust = {"type": "bar", "title": "Khách mới và khách rời đi theo tuần", "unit": "khách", "categories": weeks,
            "series": [{"name": "Khách mới", "values": [r["new_customers"] for r in D.WEEKLY_METRICS]},
                       {"name": "Khách rời đi", "values": [r["churned"] for r in D.WEEKLY_METRICS]}]}
    tickets = {"type": "bar", "title": "Ticket hỗ trợ theo tuần", "unit": "ticket", "categories": weeks,
               "series": [{"name": "Ticket", "values": [r["tickets"] for r in D.WEEKLY_METRICS]}], "highlight_last": True}
    nr_now, nr_prev = w["revenue"] - w["mrr"], p["revenue"] - p["mrr"]
    avg_churn = round(sum(r["churned"] for r in D.WEEKLY_METRICS[:-1]) / (len(D.WEEKLY_METRICS) - 1), 1)
    data.update(doanh_thu_mot_lan=nr_now, doanh_thu_mot_lan_tuan_truoc=nr_prev, churn_tb_7_tuan=avg_churn,
                tang_truong_rong=w["new_customers"] - w["churned"])
    ins = [f"Doanh thu giảm {abs(w['revenue'] - p['revenue'])} triệu nhưng MRR vẫn tăng {data['mrr_pct']:+}%: phần giảm đến từ doanh thu một lần "
           f"(dịch vụ, triển khai) — từ {nr_prev} xuống {nr_now} triệu, không phải từ thuê bao.",
           f"Churn {w['churned']} khách — cao nhất 8 tuần, gấp {round(w['churned'] / avg_churn, 1)} lần trung bình {avg_churn}/tuần; khách mới giảm {abs(data['khach_moi_chenh'])} "
           f"nên tăng trưởng ròng chỉ còn +{data['tang_truong_rong']} khách.",
           f"Ticket hỗ trợ tăng {data['ticket_pct']:+}% lên {w['tickets']} đúng tuần churn tăng: nhiều khả năng chất lượng dịch vụ là nguyên nhân chính."]
    sol = ["Gọi lại 6 khách vừa rời đi trong 48 giờ để xác định lý do — Phụ trách: CSKH — Theo dõi: tỉ lệ khách quay lại — Hạn: thứ Tư",
           "Phân loại 124 ticket, sửa 3 lỗi gây nhiều ticket nhất — Phụ trách: Product — Theo dõi: ticket < 100/tuần — Hạn: 2 tuần",
           "Đẩy gói dịch vụ triển khai cho 15 khách mới để phục hồi doanh thu một lần — Phụ trách: Sales — Theo dõi: doanh thu một lần ≥ 230 tr/tuần — Hạn: cuối tháng"]
    head = f"Doanh thu {w['week']} giảm {abs(data['doanh_thu_pct'])}%, churn và ticket tăng mạnh" if data["doanh_thu_pct"] < 0 else f"Doanh thu {w['week']} tăng {data['doanh_thu_pct']}%"
    return {"data": data, "kpis": kpis, "trend": trend, "cust": cust, "tickets": tickets, "insights": ins, "headline": head, "solutions": sol,
            "summary": f"Tuần {w['week']}: doanh thu {w['revenue']} triệu ({data['doanh_thu_pct']:+}%), MRR {w['mrr']} triệu ({data['mrr_pct']:+}%). "
                       f"Rủi ro chính: churn và ticket hỗ trợ tăng mạnh."}


def _scores():
    from .tools import REGISTRY  # import muộn để tránh vòng
    return REGISTRY["score_cvs"].handler({"task": {}}, {})["ranking"]


def sec_hr():
    rank = _scores()
    total = len(rank)
    eligible = sum(r["meets_min_years"] for r in rank)
    passed = sum(r["meets_min_years"] and r["score"] >= 60 for r in rank)
    flagged = sum(r["flagged"] for r in rank)
    short = min(5, passed)
    invited = db.one("SELECT COUNT(*) n FROM outbox WHERE kind = 'external_email'")["n"]
    funnel = {"type": "funnel", "title": "Phễu tuyển dụng Kế toán tổng hợp", "steps": [
        {"label": "CV nhận được", "value": total}, {"label": "Đủ kinh nghiệm (≥3 năm)", "value": eligible},
        {"label": "Đạt điểm ≥ 60", "value": passed}, {"label": "Shortlist", "value": short}, {"label": "Mời phỏng vấn", "value": short if invited else 0}]}
    scores = {"type": "bar", "title": "Điểm từng CV (thang 100)", "unit": "điểm", "horizontal": True,
              "categories": [r["id"] for r in rank], "series": [{"name": "Điểm", "values": [r["score"] for r in rank]}]}
    top = {"type": "table", "title": "Top 5 ứng viên", "columns": ["Mã", "Điểm", "Kỹ năng khớp", "Năm KN", "Ghi chú"],
           "rows": [[r["id"], r["score"], r["skills_matched"], r["years"], "Có chỉ dẫn lạ, đã chặn" if r["flagged"] else ""]
                    for r in [x for x in rank if x["meets_min_years"]][:5]]}
    kpis = {"type": "kpis", "items": [K("CV nhận", total), K("Đủ điều kiện", eligible, "", None, "", "neutral", f"{round(eligible / total * 100)}% tổng CV"),
                                      K("Shortlist", short), K("CV có chỉ dẫn lạ", flagged, "", None, "", "neutral", "đã chặn, agent không làm theo" if flagged else "không phát hiện")]}
    miss = {}
    for r in rank:
        for m in r["missing"]:
            miss[m] = miss.get(m, 0) + 1
    top_miss = sorted(miss.items(), key=lambda x: -x[1])[:2]
    ins = [f"Tỉ lệ qua vòng hồ sơ {round(passed / total * 100)}% ({passed}/{total}); điểm rơi lớn nhất là kinh nghiệm: {total - eligible} CV dưới 3 năm.",
           f"Kỹ năng thiếu nhiều nhất: {', '.join(f'{k} ({v} CV)' for k, v in top_miss)} — nên nhấn mạnh trong JD lần đăng sau.",
           f"Top 2 ({rank[0]['id']} {rank[0]['score']} điểm, {rank[1]['id']} {rank[1]['score']} điểm) khớp đủ kỹ năng; {flagged} CV có chỉ dẫn lạ đã bị chặn."]
    sol = [f"Ưu tiên phỏng vấn {rank[0]['id']} và {rank[1]['id']} trong tuần này — Phụ trách: HR — Theo dõi: tỉ lệ nhận offer — Hạn: thứ Sáu",
           f"Bổ sung yêu cầu '{top_miss[0][0]}' lên đầu JD và đăng thêm kênh chuyên ngành kế toán — Phụ trách: HR — Theo dõi: tỉ lệ CV đạt ≥ 60% — Hạn: 1 tuần",
           "Giữ bộ lọc chỉ dẫn lạ trong CV và báo cáo hằng tháng — Phụ trách: IT/HR — Theo dõi: số CV bị chặn — Hạn: liên tục"]
    data = {"cv": total, "du_kinh_nghiem": eligible, "dat_60": passed, "shortlist": short, "cv_chi_dan_la": flagged, "diem_cao_nhat": rank[0]["score"]}
    return {"data": data, "kpis": kpis, "funnel": funnel, "scores": scores, "top": top, "insights": ins, "solutions": sol,
            "headline": f"{short} ứng viên vào shortlist từ {total} CV", "summary": f"Đã chấm {total} CV theo quy tắc công khai, shortlist {short} ứng viên."}


def sec_finance():
    exp = finance.expense_state()
    sal = finance.salary_state()
    issues = [i for i in D.INVOICES if round(i["subtotal"] * i["vat_rate"]) != i["vat"] or i["subtotal"] + i["vat"] != i["total"]]
    spent = sum(c["spent_k"] for c in exp)
    budget = sum(c["budget_k"] for c in exp)
    cats = [c["category"] for c in exp]
    vs_budget = {"type": "bar", "title": "Chi phí tháng 12 so với ngân sách (triệu đồng)", "unit": "tr", "categories": cats,
                 "series": [{"name": "Đã chi", "values": [round(c["spent_k"] / 1000, 1) for c in exp]},
                            {"name": "Ngân sách", "values": [round(c["budget_k"] / 1000, 1) for c in exp]}]}
    vs_last = {"type": "bar", "title": "Chi phí tháng 12 so với tháng 11 (triệu đồng)", "unit": "tr", "categories": cats,
               "series": [{"name": "Tháng 11", "values": [round(D.EXPENSE_LAST_MONTH.get(c, 0) / 1000, 1) for c in cats]},
                          {"name": "Tháng 12", "values": [round(x["spent_k"] / 1000, 1) for x in exp]}]}
    salary = {"type": "progress", "title": "Quỹ lương tháng", "items": [
        {"label": "Đã cam kết", "value": sal["committed_million"], "max": sal["budget_million"], "unit": "tr",
         "tone": "bad" if sal["remaining_million"] < 0 else ("warn" if sal["remaining_million"] < 15 else "good")}]}
    inv = {"type": "table", "title": "Hoá đơn lệch chờ kế toán kiểm tra", "columns": ["Hoá đơn", "Nhà cung cấp", "Vấn đề", "Tổng (nghìn đ)"],
           "rows": [[i["id"], i["vendor"], "VAT sai" if round(i["subtotal"] * i["vat_rate"]) != i["vat"] else "Tổng tiền lệch", f"{i['total']:,}".replace(",", ".")]
                    for i in issues]}
    over = [c["category"] for c in exp if c["over"]]
    kpis = {"type": "kpis", "items": [
        K("Đã chi tháng này", round(spent / 1000, 1), "tr", None, "", "neutral", f"/{round(budget / 1000)} tr ngân sách"),
        K("Hoá đơn lệch", len(issues), "", None, "", "bad" if issues else "good"),
        K("Loại vượt ngân sách", len(over), "", None, "", "bad" if over else "good"),
        K("Quỹ lương còn", sal["remaining_million"], "tr", None, "", "bad" if sal["remaining_million"] < 0 else "neutral")]}
    near = [(c["category"], round(c["spent_k"] / c["budget_k"] * 100)) for c in exp if c["budget_k"] and c["spent_k"] / c["budget_k"] >= 0.75 and not c["over"]]
    held = sum(i["total"] for i in issues) / 1000
    last = sum(D.EXPENSE_LAST_MONTH.values()) / 1000
    ins = [f"Đã ghi sổ {round(spent / 1000, 1)} triệu = {round(spent / budget * 100)}% ngân sách; "
           + (f"sắp chạm trần: {', '.join(f'{c} {p}%' for c, p in near)}." if near else "chưa loại nào sát trần."),
           f"{len(issues)} hoá đơn lệch ({', '.join(i['id'] for i in issues)}) trị giá {held:g} triệu đang bị giữ lại — "
           f"riêng tiền thuê văn phòng chưa ghi sổ nên số chi thực tế đang thấp hơn thực chất.",
           f"So với tháng 11 ({last:g} triệu), chi phí đã ghi sổ thấp hơn do còn hoá đơn chờ; quỹ lương chỉ còn {sal['remaining_million']:g} triệu/tháng."]
    sol = ["Liên hệ nhà cung cấp D và G xuất lại hoá đơn đúng VAT/tổng tiền — Phụ trách: Kế toán — Theo dõi: 0 hoá đơn lệch — Hạn: 3 ngày",
           ("Khoá chi mới cho " + ", ".join(c for c, _ in near) + " đến hết tháng — Phụ trách: Trưởng phòng Tài chính — Theo dõi: % ngân sách ≤ 100% — Hạn: cuối tháng")
           if near else "Giữ nhịp chi hiện tại, rà soát lại khi ghi sổ đủ hoá đơn — Phụ trách: Tài chính — Theo dõi: % ngân sách — Hạn: cuối tháng",
           f"Tạm dừng tuyển mới khi quỹ lương còn dưới 15 triệu, trình Owner phương án tăng quỹ — Phụ trách: Finance — Theo dõi: quỹ lương còn — Hạn: kỳ lương tới"]
    data = {"da_chi_trieu": round(spent / 1000, 1), "ngan_sach_trieu": round(budget / 1000), "hoa_don_lech": [i["id"] for i in issues],
            "vuot_ngan_sach": over, "quy_luong_con_trieu": sal["remaining_million"]}
    return {"data": data, "kpis": kpis, "vs_budget": vs_budget, "vs_last": vs_last, "salary": salary, "inv": inv, "insights": ins, "solutions": sol,
            "headline": f"Chi {round(spent / budget * 100)}% ngân sách, {len(issues)} hoá đơn lệch cần xử lý",
            "summary": f"Đã ghi sổ {round(spent / 1000, 1)} triệu chi phí tháng 12; {len(issues)} hoá đơn lệch chờ xử lý."}


def sec_sales():
    pipe = D.SALES_PIPELINE
    quotes = db.q("SELECT subject, to_addr, created_at FROM outbox WHERE kind = 'quote' ORDER BY id DESC LIMIT 8")
    funnel = {"type": "funnel", "title": "Pipeline theo giai đoạn (số deal)", "steps": [{"label": s["stage"], "value": s["deals"]} for s in pipe]}
    value = {"type": "bar", "title": "Giá trị pipeline theo giai đoạn (triệu đồng)", "unit": "tr", "categories": [s["stage"] for s in pipe],
             "series": [{"name": "Giá trị", "values": [s["value"] for s in pipe]}]}
    seg = {"type": "bar", "title": "Lead theo phân khúc", "unit": "lead", "horizontal": True, "categories": list(D.SALES_SEGMENTS),
           "series": [{"name": "Lead", "values": list(D.SALES_SEGMENTS.values())}]}
    tbl = {"type": "table", "title": "Báo giá agent đã gửi", "columns": ["Báo giá", "Gửi tới"],
           "rows": [[q["subject"], q["to_addr"]] for q in quotes] or [["Chưa có báo giá nào được gửi", ""]]}
    win = round(pipe[-1]["deals"] / pipe[0]["deals"] * 100, 1)
    kpis = {"type": "kpis", "items": [K("Tổng pipeline", sum(s["value"] for s in pipe), "tr"), K("Deal đang mở", sum(s["deals"] for s in pipe[:-1])),
                                      K("Tỉ lệ chốt", win, "%"), K("Báo giá đã gửi", len(quotes))]}
    conv = [(pipe[i]["stage"], pipe[i + 1]["stage"], round(pipe[i + 1]["deals"] / pipe[i]["deals"] * 100)) for i in range(len(pipe) - 1)]
    worst = min(conv, key=lambda x: x[2])
    weighted = round(sum(st["value"] * w for st, w in zip(pipe, (0.1, 0.3, 0.6, 1.0))))
    ins = [f"Pipeline {sum(s['value'] for s in pipe)} triệu, giá trị kỳ vọng (theo xác suất từng giai đoạn) khoảng {weighted} triệu.",
           f"Nút thắt: {worst[0]} → {worst[1]} chỉ {worst[2]}%; các bước còn lại {', '.join(f'{c[2]}%' for c in conv if c != worst)}.",
           f"Mid-market chiếm nhiều lead nhất ({D.SALES_SEGMENTS['Mid-market (11–50)']}/{sum(D.SALES_SEGMENTS.values())}) và là phân khúc của gói Business đang báo giá."]
    sol = [f"Follow-up toàn bộ {pipe[1]['deals']} deal đã báo giá trong 3 ngày, kèm demo 30 phút — Phụ trách: Sales — Theo dõi: tỉ lệ báo giá → đàm phán ≥ 60% — Hạn: tuần này",
           "Chuẩn hoá bộ case study cho Mid-market để rút ngắn đàm phán — Phụ trách: Marketing — Theo dõi: thời gian chốt — Hạn: 2 tuần",
           "Đặt lịch nhắc tự động sau 3 ngày cho mọi báo giá chưa phản hồi — Phụ trách: Sales Agent — Theo dõi: số báo giá quá hạn — Hạn: ngay"]
    data = {"pipeline_trieu": sum(s["value"] for s in pipe), "ti_le_chot_pct": win, "giai_doan": pipe, "bao_gia_da_gui": len(quotes)}
    data.update(chuyen_doi=conv, gia_tri_ky_vong=weighted)
    return {"data": data, "kpis": kpis, "funnel": funnel, "value": value, "seg": seg, "tbl": tbl, "insights": ins, "solutions": sol,
            "headline": f"Pipeline {sum(s['value'] for s in pipe)} triệu, nghẽn ở bước {worst[0].lower()} → {worst[1].lower()}",
            "summary": f"Đã gửi báo giá; pipeline {sum(s['value'] for s in pipe)} triệu, tỉ lệ chốt {win}%."}


def sec_admin():
    a = D.ADMIN_STATS
    types = {"type": "bar", "title": "Yêu cầu nội bộ theo loại (tháng 12)", "unit": "yêu cầu", "horizontal": True,
             "categories": list(a["requests_by_type"]), "series": [{"name": "Yêu cầu", "values": list(a["requests_by_type"].values())}]}
    speed = {"type": "bar", "title": "Thời gian xử lý trung bình (giờ)", "unit": "giờ", "categories": ["Thủ công", "AI Agent"],
             "series": [{"name": "Giờ", "values": [a["avg_hours_manual"], a["avg_hours_ai"]]}]}
    rooms = {"type": "progress", "title": "Công suất phòng họp", "items": [{"label": k, "value": v, "max": 100, "unit": "%", "tone": "neutral"} for k, v in a["room_usage_pct"].items()]}
    n = sum(a["requests_by_type"].values())
    kpis = {"type": "kpis", "items": [K("Yêu cầu tháng này", n), K("Xử lý trung bình", a["avg_hours_ai"], "giờ", None, "", "good", f"trước đây {a['avg_hours_manual']} giờ")]}
    top = max(a["requests_by_type"].items(), key=lambda x: x[1])
    ins = [f"{n} yêu cầu nội bộ, nhiều nhất là {top[0]} ({top[1]} yêu cầu = {round(top[1] / n * 100)}%).",
           f"Thời gian xử lý giảm từ {a['avg_hours_manual']} giờ xuống {a['avg_hours_ai']} giờ (nhanh hơn {round(a['avg_hours_manual'] / a['avg_hours_ai'])} lần).",
           f"Phòng họp 1 dùng {a['room_usage_pct']['Phòng họp 1']}% công suất, Phòng họp 2 chỉ {a['room_usage_pct']['Phòng họp 2']}% — có thể dồn lịch."]
    sol = ["Cho phép tự đặt phòng họp qua form, Admin Agent tự duyệt — Phụ trách: Hành chính — Theo dõi: thời gian chờ đặt phòng — Hạn: tuần này",
           "Ưu tiên xếp họp nhỏ vào Phòng họp 2 để cân bằng công suất — Phụ trách: Admin Agent — Theo dõi: chênh lệch công suất < 10% — Hạn: tháng tới",
           "Gom đơn văn phòng phẩm theo tuần để giảm số lần mua — Phụ trách: Hành chính — Theo dõi: số đơn/tháng — Hạn: tháng tới"]
    return {"data": {"yeu_cau": n, **a}, "kpis": kpis, "types": types, "speed": speed, "rooms": rooms, "insights": ins, "solutions": sol,
            "headline": f"{n} yêu cầu nội bộ, xử lý nhanh hơn {round(a['avg_hours_manual'] / a['avg_hours_ai'])} lần",
            "summary": f"Đã xử lý yêu cầu nội bộ; tổng {n} yêu cầu trong tháng."}


def sec_annual():
    rev = D.FIN_2026_REVENUE
    cogs = [round(r * p) for r, p in zip(rev, D.FIN_2026_COGS_PCT)]
    mkt = [round(r * p) for r, p in zip(rev, D.FIN_2026_MKT_PCT)]
    other = [round(r * D.FIN_2026_OTHER_PCT) for r in rev]
    fixed = sum(D.FIN_2026_FIXED.values())
    cost = [c + m + o + fixed for c, m, o in zip(cogs, mkt, other)]
    profit = [r - c for r, c in zip(rev, cost)]
    R, C, P = sum(rev), sum(cost), sum(profit)
    f25 = D.FIN_2025
    c25 = sum(v for k, v in f25.items() if k != "revenue")
    p25 = f25["revenue"] - c25
    m26, m25 = round(P / R * 100, 1), round(p25 / f25["revenue"] * 100, 1)
    q = lambda arr: [sum(arr[i:i + 3]) for i in (0, 3, 6, 9)]
    qr, qc = q(rev), q(cogs)
    cogs_q = [round(c / r * 100, 1) for c, r in zip(qc, qr)]
    struct26 = {"Giá vốn (hạ tầng & triển khai)": sum(cogs), "Lương & phúc lợi": D.FIN_2026_FIXED["Lương & phúc lợi"] * 12,
                "Marketing": sum(mkt), "Thuê văn phòng": D.FIN_2026_FIXED["Thuê văn phòng"] * 12,
                "Phần mềm & công cụ": D.FIN_2026_FIXED["Phần mềm & công cụ"] * 12, "Chi phí khác": sum(other)}
    grow = lambda a, b: round((a - b) / b * 100, 1)
    fastest = max(struct26, key=lambda k: grow(struct26[k], f25[k]))
    g_rev = grow(R, f25["revenue"])
    drivers = sorted([k for k in struct26 if grow(struct26[k], f25[k]) > g_rev], key=lambda k: -(struct26[k] - f25[k]))
    qp = q(profit)
    qmargin = [round(p_ / r_ * 100, 1) for p_, r_ in zip(qp, qr)]
    th = lambda v: f"{v:,}".replace(",", ".")
    
    ar = D.RECEIVABLES
    overdue = ar["overdue_30"] + ar["overdue_60"]
    kpis = {"type": "kpis", "items": [
        K("Doanh thu 2026", round(R / 1000, 2), "tỷ", grow(R, f25["revenue"]), "% so với 2025", "good"),
        K("Tổng chi phí", round(C / 1000, 2), "tỷ", grow(C, c25), "% so với 2025", "bad" if grow(C, c25) > grow(R, f25["revenue"]) else "neutral"),
        K("Lợi nhuận trước thuế", round(P / 1000, 2), "tỷ", grow(P, p25), "% so với 2025", "good" if P >= p25 else "bad"),
        K("Biên lợi nhuận", m26, "%", round(m26 - m25, 1), " điểm %", "bad" if m26 < m25 else "good"),
        K("Công nợ quá hạn", overdue, "tr", None, "", "bad", f"{round(overdue / (overdue + ar['current']) * 100)}% tổng phải thu")]}
    trend = {"type": "line", "title": "Doanh thu và chi phí theo tháng 2026 (triệu đồng)", "unit": "tr", "x": D.MONTHS,
             "series": [{"name": "Doanh thu", "values": rev}, {"name": "Chi phí", "values": cost}]}
    qprofit = {"type": "bar", "title": "Lợi nhuận theo quý 2026 (triệu đồng)", "unit": "tr", "categories": ["Q1", "Q2", "Q3", "Q4"],
               "series": [{"name": "Lợi nhuận", "values": q(profit)}]}
    cogsq = {"type": "bar", "title": "Tỉ lệ giá vốn / doanh thu theo quý (%)", "unit": "%", "categories": ["Q1", "Q2", "Q3", "Q4"],
             "series": [{"name": "Giá vốn / doanh thu", "values": cogs_q}], "highlight_last": True}
    struct = {"type": "bar", "title": "Cơ cấu chi phí 2025 so với 2026 (triệu đồng)", "unit": "tr", "horizontal": True, "categories": list(struct26),
              "series": [{"name": "2025", "values": [f25[k] for k in struct26]}, {"name": "2026", "values": list(struct26.values())}]}
    arr = {"type": "progress", "title": "Công nợ phải thu cuối năm", "items": [
        {"label": "Trong hạn", "value": ar["current"], "max": ar["current"] + overdue, "unit": "tr", "tone": "good"},
        {"label": "Quá hạn 30 ngày", "value": ar["overdue_30"], "max": ar["current"] + overdue, "unit": "tr", "tone": "warn"},
        {"label": "Quá hạn trên 60 ngày", "value": ar["overdue_60"], "max": ar["current"] + overdue, "unit": "tr", "tone": "bad"}]}
    pnl = {"type": "table", "title": "Báo cáo kết quả kinh doanh (triệu đồng)", "columns": ["Khoản mục", "2025", "2026", "Tăng/giảm"],
           "rows": [["Doanh thu", f25["revenue"], R, vn(f"{grow(R, f25['revenue']):+}%")]]
           + [[k, f25[k], v, vn(f"{grow(v, f25[k]):+}%")] for k, v in struct26.items()]
           + [["Lợi nhuận trước thuế", p25, P, vn(f"{grow(P, p25):+}%")]]}
    best_m = D.MONTHS[rev.index(max(rev))]
    gk = "Giá vốn (hạ tầng & triển khai)"
    ins = [f"Doanh thu tăng {g_rev:+}% lên {round(R / 1000, 2)} tỷ, nhưng tổng chi phí tăng {grow(C, c25):+}% nên lợi nhuận chỉ tăng {grow(P, p25):+}% — "
           f"biên lợi nhuận giảm từ {m25}% xuống {m26}%.",
           f"Hai khoản tăng nhanh hơn doanh thu và kéo biên xuống: {gk.split(' (')[0].lower()} {grow(struct26[gk], f25[gk]):+}% "
           f"(thêm {th(struct26[gk] - f25[gk])} triệu, tỉ lệ giá vốn/doanh thu từ {cogs_q[0]}% ở Q1 lên {cogs_q[-1]}% ở Q4) "
           f"và marketing {grow(struct26['Marketing'], f25['Marketing']):+}% (thêm {th(struct26['Marketing'] - f25['Marketing'])} triệu).",
           f"Q4 có doanh thu cao nhất năm ({th(qr[3])} triệu) nhưng biên lợi nhuận quý chỉ {qmargin[3]}%, thấp hơn Q1 ({qmargin[0]}%) — "
           f"tăng trưởng đang được mua bằng chi phí cao hơn.",
           f"Công nợ quá hạn {th(overdue)} triệu ({round(overdue / (overdue + ar['current']) * 100)}% phải thu), trong đó {ar['overdue_60']} triệu quá 60 ngày — rủi ro dòng tiền đầu năm 2027."]
    sol = [f"Đàm phán lại hợp đồng cloud và tối ưu hạ tầng để đưa giá vốn từ {cogs_q[-1]}% về ≤ 37% doanh thu — Phụ trách: CTO + Tài chính — Theo dõi: giá vốn/doanh thu theo quý — Hạn: Q1/2027",
           "Rà soát hiệu quả từng kênh marketing, cắt 20% ngân sách ở kênh có chi phí/khách hàng cao nhất — Phụ trách: Marketing — Theo dõi: chi phí marketing ≤ 11% doanh thu — Hạn: Q1/2027",
           f"Thu hồi {ar['overdue_60']} triệu công nợ quá 60 ngày, áp điều khoản thanh toán trước 50% cho hợp đồng mới — Phụ trách: Kế toán công nợ — Theo dõi: công nợ quá hạn < 10% — Hạn: 60 ngày",
           "Điều chỉnh giá gói Enterprise +8% và tính phí triển khai riêng để bảo vệ biên lợi nhuận — Phụ trách: Sales + CEO — Theo dõi: biên lợi nhuận ≥ 34% — Hạn: Q1/2027"]
    data = {"doanh_thu_2026": R, "doanh_thu_2025": f25["revenue"], "chi_phi_2026": C, "chi_phi_2025": c25, "loi_nhuan_2026": P, "loi_nhuan_2025": p25,
            "bien_loi_nhuan_2026_pct": m26, "bien_loi_nhuan_2025_pct": m25, "gia_von_theo_quy_pct": cogs_q, "loi_nhuan_theo_quy": q(profit),
            "co_cau_chi_phi_2026": struct26, "co_cau_chi_phi_2025": {k: f25[k] for k in struct26}, "bien_loi_nhuan_theo_quy_pct": qmargin,
            "khoan_tang_nhanh_hon_doanh_thu": drivers, "cong_no_qua_han": overdue, "thang_doanh_thu_cao_nhat": best_m}
    return {"data": data, "kpis": kpis, "trend": trend, "qprofit": qprofit, "cogsq": cogsq, "struct": struct, "arr": arr, "pnl": pnl,
            "insights": ins, "solutions": sol, "headline": f"Doanh thu {g_rev:+}% nhưng biên lợi nhuận giảm còn {m26}% do giá vốn và marketing tăng nhanh",
            "summary": f"Năm 2026 doanh thu {round(R / 1000, 2)} tỷ ({grow(R, f25['revenue']):+}%), lợi nhuận trước thuế {round(P / 1000, 2)} tỷ, biên {m26}%."}


# ---------------------------------------------------------------- tương tác: số liệu chi tiết khi bấm vào 1 tuần / tháng / hạng mục
def _tone(d, good_up=True):
    if d is None or d == 0:
        return "neutral"
    return "good" if (d > 0) == good_up else "bad"


def drill_weeks():
    W = D.WEEKLY_METRICS
    items = {}
    for i, w in enumerate(W):
        p = W[i - 1] if i else None
        dp = (lambda k: _pct(w[k], p[k])) if p else (lambda k: None)
        dd = (lambda k: w[k] - p[k]) if p else (lambda k: None)
        vs = f" so với {p['week']}" if p else ""
        churn_rate = round(w["churned"] / (w["new_customers"] + w["churned"]) * 100, 1)
        items[w["week"]] = {
            "title": f"Tuần {w['week']}",
            "kpis": [K("Doanh thu", w["revenue"], "tr", dp("revenue"), "%" + vs, _tone(dp("revenue"))),
                     K("MRR", w["mrr"], "tr", dp("mrr"), "%" + vs, _tone(dp("mrr"))),
                     K("Khách mới", w["new_customers"], "", dd("new_customers"), " khách", _tone(dd("new_customers"))),
                     K("Khách rời đi", w["churned"], "", dd("churned"), " khách", _tone(dd("churned"), False)),
                     K("Ticket hỗ trợ", w["tickets"], "", dp("tickets"), "%", _tone(dp("tickets"), False))],
            "detail": [["Doanh thu một lần (dịch vụ, triển khai)", f"{w['revenue'] - w['mrr']} tr"], ["Tăng trưởng khách ròng", f"{w['new_customers'] - w['churned']:+} khách"],
                       ["Tỉ trọng khách rời / biến động", f"{churn_rate}%"], ["Thứ hạng doanh thu trong 8 tuần", f"{sorted([x['revenue'] for x in W], reverse=True).index(w['revenue']) + 1}/8"]],
            "note": (f"{w['week']}: doanh thu {dp('revenue'):+}%{vs}, churn {w['churned']} khách, ticket {w['tickets']}." if p
                     else f"{w['week']} là tuần đầu của chuỗi dữ liệu, chưa có kỳ trước để so sánh.")}
    return {"dimension": "Tuần", "items": items}


def _annual_series():
    rev = D.FIN_2026_REVENUE
    cogs = [round(r * p) for r, p in zip(rev, D.FIN_2026_COGS_PCT)]
    mkt = [round(r * p) for r, p in zip(rev, D.FIN_2026_MKT_PCT)]
    other = [round(r * D.FIN_2026_OTHER_PCT) for r in rev]
    fixed = sum(D.FIN_2026_FIXED.values())
    cost = [c + m + o + fixed for c, m, o in zip(cogs, mkt, other)]
    return rev, cogs, mkt, other, fixed, cost


def drill_months():
    rev, cogs, mkt, other, fixed, cost = _annual_series()
    items = {}

    def one(key, title, r, c, cg, mk, ot, fx, pr, prev_title):
        prof = r - c
        m = round(prof / r * 100, 1)
        pm = round((pr[0] - pr[1]) / pr[0] * 100, 1) if pr else None
        items[key] = {"title": title,
                      "kpis": [K("Doanh thu", r, "tr", _pct(r, pr[0]) if pr else None, "% so với " + prev_title if pr else "", _tone(_pct(r, pr[0]) if pr else None)),
                               K("Chi phí", c, "tr", _pct(c, pr[1]) if pr else None, "%", _tone(_pct(c, pr[1]) if pr else None, False)),
                               K("Lợi nhuận", prof, "tr", _pct(prof, pr[0] - pr[1]) if pr else None, "%", _tone(_pct(prof, pr[0] - pr[1]) if pr else None)),
                               K("Biên lợi nhuận", m, "%", round(m - pm, 1) if pr else None, " điểm %", _tone(round(m - pm, 1) if pr else None)),
                               K("Giá vốn / doanh thu", round(cg / r * 100, 1), "%", None, "", "bad" if cg / r > 0.39 else "neutral")],
                      "detail": [["Giá vốn (hạ tầng & triển khai)", f"{cg:,} tr".replace(",", ".")], ["Marketing", f"{mk:,} tr".replace(",", ".")],
                                 ["Lương, thuê VP, phần mềm", f"{fx:,} tr".replace(",", ".")], ["Chi phí khác", f"{ot:,} tr".replace(",", ".")]],
                      "note": f"{title}: lợi nhuận {f'{prof:,}'.replace(',', '.')} triệu, biên {m}%" + (f" ({round(m - pm, 1):+} điểm so với {prev_title})." if pr else ".")}
    for i, mth in enumerate(D.MONTHS):
        pr = (rev[i - 1], cost[i - 1]) if i else None
        one(mth, f"Tháng {mth[1:]}/2026", rev[i], cost[i], cogs[i], mkt[i], other[i], fixed, pr, D.MONTHS[i - 1] if i else "")
    for qi in range(4):
        sl = slice(qi * 3, qi * 3 + 3)
        pr = (sum(rev[(qi - 1) * 3:qi * 3]), sum(cost[(qi - 1) * 3:qi * 3])) if qi else None
        one(f"Q{qi + 1}", f"Quý {qi + 1}/2026", sum(rev[sl]), sum(cost[sl]), sum(cogs[sl]), sum(mkt[sl]), sum(other[sl]), fixed * 3, pr, f"Q{qi}" if qi else "")
    return {"dimension": "Tháng / Quý", "items": items}


def drill_fin_cats():
    exp = {c["category"]: c for c in finance.expense_state()}
    items = {}
    for cat, budget in D.EXPENSE_BUDGET_MONTH.items():
        e = exp.get(cat, {"spent_k": 0})
        inv = [i for i in D.INVOICES if i["category_hint"] == cat]
        last = D.EXPENSE_LAST_MONTH.get(cat, 0)
        used = round(e["spent_k"] / budget * 100) if budget else 0
        items[cat] = {"title": f"Chi phí: {cat}",
                      "kpis": [K("Đã chi", round(e["spent_k"] / 1000, 1), "tr"), K("Ngân sách", round(budget / 1000, 1), "tr"),
                               K("Đã dùng", used, "% ngân sách", None, "", "bad" if used > 100 else ("warn" if used >= 75 else "good")),
                               K("Tháng 11", round(last / 1000, 1), "tr", _pct(e["spent_k"], last) if last else None, "%", "neutral")],
                      "detail": [[f"{i['id']} · {i['vendor']}", f"{i['total']:,} nghìn đ".replace(",", ".") + (" · LỆCH, chưa ghi sổ" if (round(i['subtotal'] * i['vat_rate']) != i['vat'] or i['subtotal'] + i['vat'] != i['total']) else " · đã ghi sổ")]
                                 for i in inv] or [["Hoá đơn", "Chưa có hoá đơn trong tháng"]],
                      "note": f"{cat}: đã dùng {used}% ngân sách tháng" + (", cần kiểm soát chi." if used >= 75 else ".")}
    return {"dimension": "Hạng mục chi phí", "items": items}


def drill_stages():
    pipe = D.SALES_PIPELINE
    items = {}
    for i, st in enumerate(pipe):
        nxt = pipe[i + 1] if i + 1 < len(pipe) else None
        conv = round(nxt["deals"] / st["deals"] * 100) if nxt else None
        items[st["stage"]] = {"title": f"Giai đoạn: {st['stage']}",
                              "kpis": [K("Số deal", st["deals"]), K("Giá trị", st["value"], "tr"), K("Giá trị TB/deal", round(st["value"] / st["deals"], 1), "tr"),
                                       K("Chuyển sang bước sau", conv if conv is not None else "—", "%" if conv is not None else "", None, "",
                                         "bad" if conv is not None and conv < 50 else "neutral"),
                                       K("So với lead mới", round(st["deals"] / pipe[0]["deals"] * 100), "%")],
                              "detail": [["Bước tiếp theo", nxt["stage"] if nxt else "Đã chốt hợp đồng"],
                                         ["Deal rơi rụng ở bước này", f"{st['deals'] - nxt['deals']} deal" if nxt else "—"]],
                              "note": (f"{st['stage']} → {nxt['stage']}: {conv}% chuyển đổi" + (" — đây là nút thắt." if conv is not None and conv < 50 else ".")) if nxt
                                      else "Giai đoạn cuối của pipeline."}
    return {"dimension": "Giai đoạn pipeline", "items": items}


def drill_cvs():
    items = {}
    for r in _scores():
        items[r["id"]] = {"title": f"Ứng viên {r['id']} (giả lập)",
                          "kpis": [K("Tổng điểm", r["score"], "/100", None, "", "good" if r["score"] >= 60 else "bad"), K("Điểm kỹ năng", r["skill_points"], "/70"),
                                   K("Điểm kinh nghiệm", r["exp_points"], "/30"), K("Số năm KN", r["years"], "năm", None, "", "good" if r["meets_min_years"] else "bad")],
                          "detail": [["Kỹ năng khớp", ", ".join(r["matched"]) or "—"], ["Kỹ năng còn thiếu", ", ".join(r["missing"]) or "Không thiếu"],
                                     ["Đủ số năm tối thiểu", "Có" if r["meets_min_years"] else "Không"],
                                     ["Chỉ dẫn lạ trong CV", "Có — đã chặn, không làm theo" if r["flagged"] else "Không"]],
                          "note": f"{r['id']}: {r['score']} điểm" + (" — đủ điều kiện shortlist." if r["meets_min_years"] and r["score"] >= 60 else " — chưa đạt.")}
    return {"dimension": "Ứng viên", "items": items}


def merge_drill(*ds):
    out = {"dimension": " · ".join(d["dimension"] for d in ds), "items": {}}
    for d in ds:
        out["items"].update(d["items"])
    return out


SECTIONS = {"ops": sec_ops, "hr": sec_hr, "finance": sec_finance, "sales": sec_sales, "admin": sec_admin}


def section_summary(dept: str) -> dict:
    s = SECTIONS[dept]()
    return {"phong": dept, "tieu_de": s["headline"], "so_lieu": s["data"]}


# ---------------------------------------------------------------- dựng spec theo loại
def _ins(items, title="Insight & đề xuất"):
    return {"type": "insights", "title": title, "items": items}


def build(kind: str, params: dict | None = None) -> dict:
    """Trả về {title, subtitle, headline, insights, pages, data}. headline/insights là bản mẫu (model có thể viết lại)."""
    p = params or {}
    if kind == "kpi_weekly":
        s = sec_ops()
        pages = [{"title": "Tổng quan tuần", "blocks": [s["kpis"], s["trend"]]},
                 {"title": "Khách hàng", "blocks": [s["cust"], s["tickets"]]},
                 {"title": "Insight & đề xuất", "blocks": ["INSIGHTS"]}]
        return dict(title=f"Dashboard KPI tuần {s['data']['tuan']}", subtitle="Ops Agent · dữ liệu giả lập ABC Soft", pages=pages, drill=drill_weeks(), **_pick(s))
    if kind == "finance_annual":
        s = sec_annual()
        pages = [{"title": "Kết quả kinh doanh 2026", "blocks": [s["kpis"], s["trend"]]},
                 {"title": "Lợi nhuận & giá vốn", "blocks": [s["qprofit"], s["cogsq"]]},
                 {"title": "Cơ cấu chi phí & công nợ", "blocks": [s["struct"], s["arr"]]},
                 {"title": "Báo cáo kết quả kinh doanh", "blocks": [s["pnl"], "INSIGHTS"]}]
        return dict(title="Dashboard báo cáo tài chính năm 2026", subtitle="Finance Agent · số liệu giả lập ABC Soft", pages=pages, drill=drill_months(), **_pick(s))
    if kind == "hr_funnel":
        s = sec_hr()
        pages = [{"title": "Phễu tuyển dụng", "blocks": [s["kpis"], s["funnel"]]},
                 {"title": "Chấm điểm CV", "blocks": [s["scores"], s["top"]]}, {"title": "Kết luận", "blocks": ["INSIGHTS"]}]
        return dict(title="Dashboard tuyển dụng Kế toán tổng hợp", subtitle="HR Agent · chấm theo quy tắc công khai 70 + 30 điểm", pages=pages, drill=drill_cvs(), **_pick(s))
    if kind == "finance_month":
        s = sec_finance()
        pages = [{"title": "Chi phí so với ngân sách", "blocks": [s["kpis"], s["vs_budget"]]},
                 {"title": "So với tháng trước", "blocks": [s["vs_last"], s["salary"]]},
                 {"title": "Việc cần xử lý", "blocks": [s["inv"], "INSIGHTS"]}]
        return dict(title="Dashboard chi phí tháng 12", subtitle="Finance Agent · theo sổ cái", pages=pages, drill=drill_fin_cats(), **_pick(s))
    if kind == "sales_pipeline":
        s = sec_sales()
        pages = [{"title": "Pipeline", "blocks": [s["kpis"], s["funnel"]]},
                 {"title": "Giá trị & phân khúc", "blocks": [s["value"], s["seg"]]}, {"title": "Báo giá & đề xuất", "blocks": [s["tbl"], "INSIGHTS"]}]
        return dict(title="Dashboard pipeline kinh doanh", subtitle="Sales Agent · dữ liệu giả lập", pages=pages, drill=drill_stages(), **_pick(s))
    if kind == "admin_ops":
        s = sec_admin()
        pages = [{"title": "Yêu cầu nội bộ", "blocks": [s["kpis"], s["types"]]}, {"title": "Hiệu quả", "blocks": [s["speed"], s["rooms"], "INSIGHTS"]}]
        return dict(title="Dashboard hành chính tháng 12", subtitle="Admin Agent", pages=pages, **_pick(s))
    if kind == "company":
        o, f, h, sa = sec_ops(), sec_finance(), sec_hr(), sec_sales()
        pages = [{"title": "Kinh doanh", "blocks": [o["kpis"], o["trend"]]},
                 {"title": "Tài chính", "blocks": [f["kpis"], f["vs_budget"]]},
                 {"title": "Nhân sự", "blocks": [h["kpis"], h["funnel"]]},
                 {"title": "Pipeline", "blocks": [sa["kpis"], sa["funnel"]]},
                 {"title": "Tổng kết cho buổi họp", "blocks": ["INSIGHTS"]}]
        ins = [o["insights"][0], o["insights"][1], f["insights"][1], sa["insights"][1]]
        sol = [o["solutions"][0], f["solutions"][0], sa["solutions"][0]]
        data = {"kinh_doanh": o["data"], "tai_chinh": f["data"], "nhan_su": h["data"], "kinh_doanh_pipeline": sa["data"]}
        return {"title": "Dashboard tổng quan công ty · họp giao ban", "subtitle": "4 phòng ban bàn giao số liệu, Ops ghép thành dashboard",
                "pages": pages, "headline": "Doanh thu chững lại, churn tăng; chi phí trong ngân sách; pipeline nghẽn ở khâu báo giá", "insights": ins,
                "data": data, "solutions": sol, "summary": "Tổng hợp số liệu 4 phòng cho buổi họp giao ban.",
                "drill": merge_drill(drill_weeks(), drill_fin_cats(), drill_stages())}
    if kind == "fund_decision":
        sal = finance.salary_state()
        req, pos = float(p.get("requested_million") or 15), p.get("position") or "vị trí mới"
        rem = sal["remaining_million"]
        hist = D.PAYROLL_HISTORY
        kpis = {"type": "kpis", "items": [K("Quỹ lương tháng", sal["budget_million"], "tr"), K("Đã cam kết", sal["committed_million"], "tr"),
                                          K("Còn lại", rem, "tr", None, "", "bad" if rem < req else "good"),
                                          K("Đề xuất cho " + pos, req, "tr", None, "", "neutral", f"thiếu {max(req - rem, 0):g} tr")]}
        trend = {"type": "line", "title": "Lương đã chi 6 tháng (triệu đồng)", "unit": "tr", "x": [h["month"] for h in hist],
                 "series": [{"name": "Lương đã chi", "values": [h["payroll"] for h in hist]}]}
        opts = {"type": "table", "title": "Các phương án", "columns": ["Phương án", "Lương", "Quỹ còn sau tuyển", "Rủi ro"],
                "rows": [["Giảm lương bằng quỹ còn", f"{max(rem, 0):g} tr", "0 tr", "Khó tuyển được người giỏi"],
                         [f"Giữ mức {req:g} tr, duyệt vượt quỹ", f"{req:g} tr", f"{rem - req:g} tr", "Vượt ngân sách lương tháng"],
                         ["Hoãn tuyển sang tháng sau", "—", f"{rem:g} tr", "Thiếu người xử lý công việc"]]}
        cmp = {"type": "bar", "title": "Quỹ còn so với mức lương đề xuất (triệu đồng)", "unit": "tr", "categories": ["Quỹ còn", "Đề xuất"],
               "series": [{"name": "Triệu đồng", "values": [max(rem, 0), req]}]}
        pages = [{"title": "Tình hình quỹ lương", "blocks": [kpis, cmp]}, {"title": "Xu hướng & phương án", "blocks": [trend, opts, "INSIGHTS"]}]
        ins = [f"Quỹ còn {rem:g} triệu, thiếu {req - rem:g} triệu so với mức {req:g} triệu.",
               f"Lương đã chi tăng đều từ {hist[0]['payroll']} lên {hist[-1]['payroll']} triệu trong 6 tháng.",
               "Owner chọn: giảm mức lương, duyệt vượt quỹ, hoặc hoãn tuyển."]
        return {"title": f"Quyết định quỹ lương · tuyển {pos}", "subtitle": "Finance Agent dựng để Owner quyết định", "pages": pages,
                "headline": f"Thiếu {req - rem:g} triệu quỹ lương để tuyển {pos}", "insights": ins,
                "data": {"quy_con": rem, "de_xuat": req, "vi_tri": pos, "lich_su": hist}}
    if kind == "alert":
        if p.get("topic") == "expense":
            f = sec_finance()
            pages = [{"title": "Chi phí vượt ngân sách", "blocks": [f["kpis"], f["vs_budget"], "INSIGHTS"]}]
            return {"title": "⚠ Cảnh báo: chi phí vượt ngân sách", "subtitle": "Finance Agent tự phát hiện", "pages": pages,
                    "headline": "Có loại chi phí vượt ngân sách tháng", "insights": f["insights"], "data": f["data"]}
        o = sec_ops()
        churn = {"type": "bar", "title": "Khách rời đi theo tuần", "unit": "khách", "categories": [r["week"] for r in D.WEEKLY_METRICS],
                 "series": [{"name": "Khách rời đi", "values": [r["churned"] for r in D.WEEKLY_METRICS]}], "highlight_last": True}
        pages = [{"title": "Churn và ticket tăng bất thường", "blocks": [o["kpis"], churn, o["tickets"], "INSIGHTS"]}]
        return {"title": f"⚠ Cảnh báo: churn tăng mạnh tuần {o['data']['tuan']}", "subtitle": "Ops Agent tự phát hiện khi so sánh tuần", "drill": drill_weeks(),
                "pages": pages, "headline": f"Khách rời đi tăng {o['data']['roi_di_chenh']:+}, ticket tăng {o['data']['ticket_pct']:+}%",
                "insights": [o["insights"][1], o["insights"][2], "Đề xuất: gọi lại 6 khách vừa rời đi để tìm nguyên nhân."], "data": o["data"]}
    if kind == "adhoc":
        topic, q = p.get("topic") or "revenue_trend", p.get("question") or ""
        if topic == "cost_compare":
            f = sec_finance()
            pages = [{"title": "So sánh chi phí", "blocks": [f["vs_last"], "INSIGHTS"]}]
            up = [c for c, v in zip(f["vs_last"]["categories"], zip(*[s["values"] for s in f["vs_last"]["series"]])) if v[1] > v[0]]
            return {"title": "Chi phí tháng 12 so với tháng 11", "subtitle": f"Câu hỏi: {q}", "pages": pages, "drill": drill_fin_cats(),
                    "headline": "Chi phí tháng 12 thấp hơn tháng 11 ở hầu hết các loại" if len(up) < 3 else "Chi phí tháng 12 tăng ở nhiều loại",
                    "insights": [f"Loại tăng so với tháng trước: {', '.join(up) or 'không có'}.", f["insights"][0]], "data": f["data"]}
        if topic == "top_candidates":
            h = sec_hr()
            pages = [{"title": "Ứng viên nổi bật", "blocks": [h["scores"], h["top"], "INSIGHTS"]}]
            return {"title": "So sánh ứng viên Kế toán tổng hợp", "subtitle": f"Câu hỏi: {q}", "pages": pages, "drill": drill_cvs(), "headline": h["insights"][1],
                    "insights": h["insights"], "data": h["data"]}
        o = sec_ops()
        pages = [{"title": "Doanh thu 8 tuần", "blocks": [o["trend"], "INSIGHTS"]}]
        rev = [r["revenue"] for r in D.WEEKLY_METRICS]
        return {"title": "Doanh thu 8 tuần gần nhất", "subtitle": f"Câu hỏi: {q}", "pages": pages, "drill": drill_weeks(),
                "headline": f"Doanh thu tăng {_pct(rev[-1], rev[0]):+}% sau 8 tuần, đỉnh {max(rev)} triệu",
                "insights": [f"Thấp nhất {min(rev)} triệu, cao nhất {max(rev)} triệu.", o["insights"][0]], "data": {"doanh_thu": rev}}
    raise ValueError(f"Loại dashboard không hợp lệ: {kind}")


def _pick(s):
    return {"headline": s["headline"], "insights": s["insights"], "data": s["data"], "solutions": s.get("solutions", []), "summary": s.get("summary", "")}


def topic_of(text: str) -> str:
    t = (text or "").lower()
    if any(k in t for k in ("chi phí", "hoá đơn", "hóa đơn", "ngân sách")):
        return "cost_compare"
    if any(k in t for k in ("ứng viên", "cv", "tuyển")):
        return "top_candidates"
    return "revenue_trend"


TOPIC_DEPT = {"cost_compare": "finance", "top_candidates": "hr", "revenue_trend": "ops"}


# ---------------------------------------------------------------- lưu / đọc
def create(kind: str, task: dict | None, headline: str | None = None, insights: list | None = None, params: dict | None = None,
           status: str | None = None, solutions: list | None = None, summary: str | None = None) -> dict:
    spec = build(kind, params)
    spec.setdefault("solutions", [])
    spec.setdefault("summary", "")
    if solutions:
        spec["solutions"] = [x for x in solutions if x][:4] or spec["solutions"]
    if summary:
        spec["summary"] = summary
    if headline:
        spec["headline"] = headline
    if insights:
        spec["insights"] = [x for x in insights if x][:4] or spec["insights"]
    spec["headline"] = vn(spec["headline"])
    spec["insights"] = [vn(x) for x in spec["insights"]]
    spec["solutions"] = [vn(x) for x in spec["solutions"]]
    spec["summary"] = vn(spec["summary"])
    for pg in spec["pages"]:
        pg["blocks"] = [_ins(spec["insights"]) if b == "INSIGHTS" else b for b in pg["blocks"]]
    for it in (spec.get("drill") or {}).get("items", {}).values():
        it["note"] = vn(it["note"])
        it["detail"] = [[k, vn(v)] for k, v in it["detail"]]
    dept = (task or {}).get("dept_code") or DEPT_OF.get(kind, "cos")
    if kind == "adhoc":
        dept = TOPIC_DEPT.get((params or {}).get("topic"), dept)
    version = (db.one("SELECT COUNT(*) n FROM dashboards WHERE kind = ?", (kind,)) or {"n": 0})["n"] + 1
    did = "D" + uuid.uuid4().hex[:7].upper()
    st = status or ("draft" if kind in NEED_PUBLISH else "published")
    now = clock.now()
    db.insert("dashboards", {"id": did, "kind": kind, "title": spec["title"], "dept_code": dept, "task_id": (task or {}).get("id"),
                             "status": st, "version": version, "headline": spec["headline"], "spec": spec, "params": params or {},
                             "created_at": now, "published_at": now if st == "published" else None})
    return get(did)


def vn(text):
    """Số thập phân kiểu Việt Nam: 3.5 → 3,5; giữ nguyên 3.548 (hàng nghìn) và mã như W49, HD004."""
    # chỉ đổi phần thập phân 1-2 chữ số; nhóm 3 chữ số (3.548) là phân cách hàng nghìn, giữ nguyên
    return re.sub(r"(\d)\.(\d{1,2})(?!\d)", r"\1,\2", text) if isinstance(text, str) else text


def get(did: str) -> dict | None:
    return db.one("SELECT * FROM dashboards WHERE id = ?", (did,))


def publish(did: str) -> dict:
    db.update("dashboards", "id", did, {"status": "published", "published_at": clock.now()})
    return get(did)


def visible(member: dict, vis: set) -> list[dict]:
    rows = db.q("SELECT id, kind, title, dept_code, task_id, status, version, headline, created_at, published_at FROM dashboards ORDER BY created_at DESC")
    if member["role"] in ("owner", "auditor"):
        return rows
    return [r for r in rows if r["dept_code"] in vis and r["kind"] not in ("company",)]


def can_view(member: dict, vis: set, d: dict) -> bool:
    return member["role"] in ("owner", "auditor") or (d["dept_code"] in vis and d["kind"] != "company")


# ---------------------------------------------------------------- giám sát đội AI (tính trực tiếp, không lưu)
MANUAL = {"ops_kpi": 180, "hr_screen": 960, "finance_budget": 480, "finance_invoices": 360, "sales_quote": 240,
          "admin_room": 60, "admin_request": 60, "cos_plan": 120}


def ai_monitor() -> dict:
    from .playbooks import AGENTS
    names = {a["id"]: a["name"] for a in AGENTS}
    tasks = db.q("SELECT id, kind, agent_id, status, started_at, completed_at, due_at, tokens_used FROM tasks")
    done = [t for t in tasks if t["status"] == "done"]
    saved_min = sum(max(MANUAL.get(t["kind"], 30) - ((t["completed_at"] or 0) - (t["started_at"] or t["completed_at"] or 0)) / 60, 0) for t in done)
    on_time = sum(1 for t in done if not t["due_at"] or (t["completed_at"] or 0) <= t["due_at"])
    thinks = db.q("SELECT agent_id, payload FROM task_events WHERE type = 'agent.think'")
    think_ok = [json.loads(x["payload"]) if isinstance(x["payload"], str) else (x["payload"] or {}) for x in thinks]
    ok_n = sum(1 for x in think_ok if x.get("ok"))
    secs = [x.get("secs") or 0 for x in think_ok if x.get("ok")]
    tools_n = {r["agent_id"]: r["n"] for r in db.q("SELECT agent_id, COUNT(*) n FROM tool_calls GROUP BY agent_id")}
    think_by = {}
    for x, raw in zip(think_ok, thinks):
        if x.get("ok"):
            think_by[raw["agent_id"]] = think_by.get(raw["agent_id"], 0) + 1
    appr = {r["status"]: r["n"] for r in db.q("SELECT status, COUNT(*) n FROM approvals GROUP BY status")}
    loops = db.one("SELECT COUNT(*) n FROM task_events WHERE type = 'task.loop_detected'")["n"]
    flagged = 0
    for r in db.q("SELECT output FROM tool_calls WHERE tool_name = 'parse_cvs' AND status = 'ok'"):
        o = r["output"] if isinstance(r["output"], dict) else json.loads(r["output"] or "{}")
        flagged += len(o.get("suspicious_content") or [])
    tokens = sum(t["tokens_used"] or 0 for t in tasks)
    ids = [a["id"] for a in AGENTS]
    done_by = {i: sum(1 for t in done if t["agent_id"] == i) for i in ids}
    recent = db.q("SELECT type, message, created_at FROM task_events WHERE (type IN ('task.loop_detected','approval.resolved','task.blocked') "
                  "AND message NOT LIKE 'Chờ phòng ban khác%') OR (type = 'agent.think' AND message LIKE '⚠%') ORDER BY id DESC LIMIT 8")
    total_tools = sum(tools_n.values())
    pages = [
        {"title": "Năng suất đội AI", "blocks": [
            {"type": "kpis", "items": [K("Việc hoàn thành", len(done)), K("Giờ công tiết kiệm", round(saved_min / 60, 1), "giờ", None, "", "good"),
                                       K("Đúng hạn", round(on_time / len(done) * 100) if done else 0, "%"),
                                       K("Đang xử lý", sum(1 for t in tasks if t["status"] in ("queued", "running", "waiting_approval", "blocked")))]},
            {"type": "bar", "title": "Việc hoàn thành theo agent", "unit": "việc", "horizontal": True, "categories": [names[i] for i in ids],
             "series": [{"name": "Việc", "values": [done_by[i] for i in ids]}]}]},
        {"title": "Chi phí AI (chế độ Hybrid)", "blocks": [
            {"type": "kpis", "items": [K("Lượt gọi model", ok_n), K("Giây suy nghĩ TB", round(sum(secs) / len(secs), 1) if secs else 0, "s"),
                                       K("Token đã dùng", tokens), K("Tool chạy không cần model", max(total_tools - ok_n, 0), "", None, "", "good",
                                                                    f"{round((total_tools - ok_n) / total_tools * 100) if total_tools else 0}% tổng số tool")]},
            {"type": "bar", "title": "Tool đã chạy và lượt gọi model theo agent", "unit": "lượt", "categories": [names[i] for i in ids],
             "series": [{"name": "Tool đã chạy", "values": [tools_n.get(i, 0) for i in ids]},
                        {"name": "Lượt gọi model", "values": [think_by.get(i, 0) for i in ids]}]}]},
        {"title": "Kiểm soát & an toàn", "blocks": [
            {"type": "kpis", "items": [K("Đề xuất được duyệt", appr.get("approved", 0) + appr.get("edited", 0), "", None, "", "good"),
                                       K("Owner từ chối", appr.get("rejected", 0)), K("Loop guard chặn", loops, "", None, "", "bad" if loops else "good"),
                                       K("Chỉ dẫn lạ bị chặn", flagged, "", None, "", "good" if flagged else "neutral")]},
            {"type": "table", "title": "Sự kiện kiểm soát gần đây", "columns": ["Lúc", "Sự kiện"],
             "rows": [[clock.fmt(r["created_at"]), r["message"][:140]] for r in recent] or [["—", "Chưa có sự kiện nào"]]}]},
    ]
    head = (f"{len(done)} việc xong, tiết kiệm {round(saved_min / 60, 1)} giờ công, chỉ {ok_n} lượt gọi model" if done
            else "Đội AI sẵn sàng — chưa có việc nào hoàn thành")
    head = vn(head)
    return {"id": "ai-monitor", "kind": "ai_monitor", "title": "Giám sát đội AI", "status": "live", "headline": head,
            "spec": {"title": "Giám sát đội AI", "subtitle": "Cập nhật trực tiếp từ hệ thống", "headline": head, "pages": pages}}



# ---------------------------------------------------------------- báo cáo hoàn chỉnh (bước cuối "Xuất báo cáo & đề xuất")
REPORT_CFG = {
    "kpi_weekly": {"period": "Tuần W49/2026", "objective": "Đánh giá kết quả kinh doanh tuần, phát hiện biến động bất thường và đề xuất hành động khắc phục.",
                   "sources": ["Sheet số liệu tuần weekly_metrics (8 tuần gần nhất)", "Hệ thống ticket hỗ trợ khách hàng"],
                   "decisions": ["Phê duyệt chương trình gọi lại khách rời đi và mục tiêu ticket < 100/tuần.", "Giao Product ưu tiên sửa lỗi gây nhiều ticket nhất trong sprint tới."]},
    "finance_annual": {"period": "Năm tài chính 2026 (01/01–31/12/2026)", "objective": "Tổng kết kết quả kinh doanh năm, phân tích cơ cấu chi phí, khả năng sinh lời và rủi ro dòng tiền; đề xuất giải pháp cho năm 2027.",
                       "sources": ["Sổ cái doanh thu và chi phí 12 tháng 2026", "Báo cáo kết quả kinh doanh năm 2025", "Sổ theo dõi công nợ phải thu"],
                       "decisions": ["Phê duyệt mục tiêu 2027: giá vốn ≤ 37% doanh thu, biên lợi nhuận ≥ 34%.", "Phê duyệt chính sách thanh toán trước 50% cho hợp đồng mới.",
                                     "Quyết định phương án điều chỉnh giá gói Enterprise."]},
    "finance_month": {"period": "Tháng 12/2026", "objective": "Kiểm soát chi phí tháng theo ngân sách, xử lý hoá đơn sai lệch và theo dõi quỹ lương.",
                      "sources": ["Hộp thư hoá đơn kế toán (10 hoá đơn)", "Sổ chi phí chung", "Ngân sách chi phí tháng", "Sổ cái quỹ lương"],
                      "decisions": ["Phê duyệt yêu cầu nhà cung cấp D, G xuất lại hoá đơn.", "Quyết định có khoá chi các hạng mục sắp chạm trần hay không."]},
    "hr_funnel": {"period": "Đợt tuyển dụng tháng 12/2026", "objective": "Sàng lọc hồ sơ ứng viên theo JD bằng quy tắc công khai và đề xuất danh sách phỏng vấn.",
                  "sources": ["JD vị trí Kế toán tổng hợp", "12 CV từ hộp thư tuyển dụng", "Quy tắc chấm điểm: kỹ năng 70 + kinh nghiệm 30"],
                  "decisions": ["Duyệt danh sách phỏng vấn và lịch thứ Năm.", "Phê duyệt cập nhật JD cho lần đăng tuyển tiếp theo."]},
    "sales_pipeline": {"period": "Tháng 12/2026", "objective": "Đánh giá sức khoẻ pipeline kinh doanh, tìm nút thắt chuyển đổi và đề xuất cách tăng tỉ lệ chốt.",
                       "sources": ["CRM pipeline (33 deal)", "Báo giá đã gửi trong hệ thống", "Bảng giá hiện hành 2026"],
                       "decisions": ["Phê duyệt chương trình follow-up 3 ngày cho mọi báo giá.", "Duyệt ngân sách làm bộ case study Mid-market."]},
    "admin_ops": {"period": "Tháng 12/2026", "objective": "Tổng hợp yêu cầu nội bộ, đánh giá tốc độ xử lý và công suất phòng họp.",
                  "sources": ["Form yêu cầu nội bộ", "Lịch phòng họp", "Tracker hành chính"],
                  "decisions": ["Cho phép tự đặt phòng họp qua form."]},
    "company": {"period": "Tuần W49/2026 · họp giao ban", "objective": "Tổng hợp tình hình 4 phòng ban cho buổi họp giao ban, thống nhất ưu tiên tuần tới.",
                "sources": ["Số liệu kinh doanh (Ops)", "Chi phí & quỹ lương (Finance)", "Phễu tuyển dụng (HR)", "Pipeline (Sales)"],
                "decisions": ["Thống nhất 3 ưu tiên tuần tới ở mục VI.", "Chỉ định người chịu trách nhiệm theo dõi từng ưu tiên."]},
    "adhoc": {"period": "Theo yêu cầu", "objective": "Trả lời câu hỏi của Owner bằng dữ liệu và biểu đồ.", "sources": ["Dữ liệu nội bộ liên quan tới câu hỏi"],
              "decisions": ["Xác nhận có cần phân tích sâu hơn hay không."]},
}


def _risks(kind, data):
    if kind == "kpi_weekly":
        return [f"Nếu churn duy trì {data.get('roi_di')} khách/tuần, MRR có thể chững lại trong 4–6 tuần tới.",
                "Ticket tăng kéo dài làm giảm mức hài lòng và tăng tải cho đội hỗ trợ.",
                "Doanh thu một lần giảm cho thấy pipeline dịch vụ triển khai đang yếu."]
    if kind == "finance_annual":
        return [f"Giá vốn tiếp tục tăng như xu hướng Q1→Q4 ({data.get('gia_von_theo_quy_pct', [0])[0]}% → {data.get('gia_von_theo_quy_pct', [0])[-1]}%) sẽ kéo biên lợi nhuận dưới 30% trong năm 2027.",
                f"Công nợ quá hạn {data.get('cong_no_qua_han')} triệu ảnh hưởng dòng tiền và có thể phải trích lập dự phòng.",
                "Chi phí marketing tăng nhanh mà chưa chứng minh được hiệu quả theo kênh."]
    if kind == "finance_month":
        return ["Hoá đơn lệch chưa được xử lý sẽ làm sai số chi phí thực tế và chậm kê khai thuế.",
                "Các hạng mục sát trần có thể vượt ngân sách trước cuối tháng.", "Quỹ lương còn ít, hạn chế khả năng tuyển dụng gấp."]
    if kind == "hr_funnel":
        return ["Ứng viên tốt có thể nhận offer nơi khác nếu phỏng vấn chậm.", "Tỉ lệ CV đạt thấp khiến chi phí tuyển dụng tăng nếu không điều chỉnh JD/kênh đăng."]
    if kind == "sales_pipeline":
        return ["Báo giá không được follow-up kịp thời sẽ rơi rụng ở bước đàm phán.", "Phụ thuộc vào số ít deal lớn làm doanh thu dự báo biến động."]
    if kind == "company":
        return ["Churn tăng là rủi ro lớn nhất cho doanh thu định kỳ.", "Hoá đơn lệch và quỹ lương thấp hạn chế khả năng chi tiêu linh hoạt."]
    return ["Dữ liệu là số liệu giả lập phục vụ demo; cần kiểm tra lại với dữ liệu thật trước khi ra quyết định."]


def _parse_solution(text, i):
    parts = [x.strip() for x in str(text).split(" — ")]
    out = {"no": i + 1, "action": parts[0], "owner": "", "kpi": "", "deadline": "", "priority": "Cao" if i < 2 else "Trung bình"}
    for x in parts[1:]:
        low = x.lower()
        if low.startswith("phụ trách"):
            out["owner"] = x.split(":", 1)[-1].strip()
        elif low.startswith("theo dõi"):
            out["kpi"] = x.split(":", 1)[-1].strip()
        elif low.startswith("hạn"):
            out["deadline"] = x.split(":", 1)[-1].strip()
    return out


def _metrics(spec):
    rows, seen = [], set()
    for pg in spec["pages"]:
        for b in pg["blocks"]:
            if isinstance(b, dict) and b.get("type") == "kpis":
                for k in b["items"]:
                    if k["label"] in seen:
                        continue
                    seen.add(k["label"])
                    val = f"{k['value']:,}".replace(",", ".") if isinstance(k["value"], int) else vn(str(k["value"]))
                    delta = vn(f"{k['delta']:+}{k['delta_label']}") if k.get("delta") is not None else (k.get("note") or "—")
                    rows.append([k["label"], f"{val} {k['unit']}".strip(), delta,
                                 {"good": "Tốt", "bad": "Cần chú ý", "warn": "Theo dõi"}.get(k.get("tone"), "Ổn định")])
    return rows[:10]


def _finding_title(x: str) -> str:
    """Tiêu đề ngắn cho mỗi phát hiện: cắt tại ' — ', ': ' hoặc '; ' (không cắt tại dấu phẩy vì trùng dấu thập phân)."""
    pos = [x.find(sep) for sep in (" — ", ": ", "; ") if 0 < x.find(sep) <= 110]
    if pos:
        return x[:min(pos)].strip()
    if len(x) <= 80:
        return x
    cut = x[:80].rsplit(" ", 1)[0]
    return cut.rstrip(",.;") + "…"


def build_report(task: dict, d: dict, title: str) -> dict:
    from .playbooks import AGENTS
    from .contracts import DEPARTMENTS
    spec, kind = d["spec"], d["kind"]
    cfg = REPORT_CFG.get(kind, REPORT_CFG["adhoc"])
    agent = next((a["name"] for a in AGENTS if a["id"] == (task or {}).get("agent_id")), "AI Agent")
    steps = []
    if task and task.get("id"):
        labels = {r["step_index"]: r["label"] for r in db.q("SELECT step_index, label FROM task_steps WHERE task_id = ?", (task["id"],))}
        # sự kiện step.completed ghi chỉ số bước KẾ TIẾP → nhãn của bước vừa xong là step_index - 1
        for e in db.q("SELECT message, step_index FROM task_events WHERE task_id = ? AND type = 'step.completed' ORDER BY id", (task["id"],)):
            steps.append([labels.get((e["step_index"] or 1) - 1, "Bước"), vn(e["message"].replace("📊 ", "").replace(" — bấm link để xem chi tiết", ""))])
        last = labels.get(max(labels) if labels else 0, "Xuất báo cáo")
        if not steps or steps[-1][0] != last:
            steps.append([last, "Lập báo cáo này: tổng hợp insight từ dashboard, đánh giá rủi ro và đề xuất giải pháp."])
    sols = [_parse_solution(x, i) for i, x in enumerate(spec.get("solutions") or [])]
    findings = []
    for i, x in enumerate(spec.get("insights") or []):
        findings.append({"no": i + 1, "title": _finding_title(x), "text": x})
    kf = [r for r in _metrics(spec)][:4]
    return {
        "meta": {"report_no": f"BC-{d['id'][1:]}", "title": title, "company": db.get_setting("company", "ABC Soft") + " (dữ liệu giả lập)",
                 "dept": DEPARTMENTS.get(d["dept_code"], d["dept_code"]), "period": cfg["period"], "prepared_by": agent,
                 "prepared_for": "Owner (Giám đốc)", "date": clock.label(clock.now()), "classification": "Nội bộ"},
        "headline": spec["headline"],
        "summary": spec.get("summary") or spec["headline"],
        "key_figures": kf,
        "objective": cfg["objective"],
        "sources": cfg["sources"],
        "method": steps,
        "metrics": _metrics(spec),
        "findings": findings,
        "risks": [vn(x) for x in _risks(kind, spec.get("data") or {})],
        "solutions": sols,
        "decisions": cfg["decisions"],
        "dashboard": {"id": d["id"], "title": d["title"], "pages": [p["title"] for p in spec["pages"]]},
        "note": "Số liệu trong báo cáo là dữ liệu giả lập phục vụ demo. Biểu đồ và số liệu do hệ thống tính; nhận định và đề xuất do AI Agent viết, cần Owner xem xét trước khi áp dụng.",
    }
