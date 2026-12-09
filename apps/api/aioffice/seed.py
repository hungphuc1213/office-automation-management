"""Khởi tạo công ty giả lập ABC Soft, kịch bản demo theo màn và các sự cố minh hoạ."""
import re

from . import db, playbooks as PB, runtime
from .clock import clock
from .contracts import DEPARTMENTS
from .events import emit

MEMBERS = [
    {"id": "owner", "name": "Owner (bạn)", "title": "Giám đốc", "email": "owner@abcsoft.example.com", "role": "owner", "depts": []},
    {"id": "head_hr", "name": "Trưởng phòng HR", "title": "Nhân sự (giả lập)", "email": "hr.head@abcsoft.example.com", "role": "dept_head", "depts": [("hr", 1)]},
    {"id": "head_fin", "name": "Trưởng phòng Tài chính", "title": "Tài chính (giả lập)", "email": "fin.head@abcsoft.example.com", "role": "dept_head", "depts": [("finance", 0)]},
    {"id": "head_sales", "name": "Trưởng phòng Kinh doanh", "title": "Kinh doanh (giả lập)", "email": "sales.head@abcsoft.example.com", "role": "dept_head", "depts": [("sales", 0)]},
    {"id": "head_ops", "name": "Trưởng phòng Vận hành", "title": "Vận hành + Hành chính (giả lập)", "email": "ops.head@abcsoft.example.com", "role": "dept_head", "depts": [("ops", 0), ("admin", 0)]},
    {"id": "auditor", "name": "Kiểm soát nội bộ", "title": "Auditor, chỉ đọc (giả lập)", "email": "audit@abcsoft.example.com", "role": "auditor", "depts": []},
]

DEFAULT_KIND = {"ops": "ops_kpi", "hr": "hr_screen", "finance": "finance_invoices", "sales": "sales_quote", "admin": "admin_request"}

DEFAULT_SETTINGS = {"provider": "ollama", "mode": "hybrid", "sim_delay": 1.5, "inject_loop": False, "inject_error": False, "time_scale": 20,
                    "paused": False, "acts": [], "auto_acts": False, "brand_name": "AI Office", "company": "ABC Soft"}

# Kịch bản quay video: mỗi màn là 1 sự việc đến công ty. "after" = số phút mô phỏng sau màn trước (chế độ tự động).
ACTS = [
    {"key": "kpi", "title": "08:30 · Báo cáo KPI tuần tự chạy theo lịch", "after": 0},
    {"key": "invoices", "title": "Hoá đơn mới về hộp thư kế toán", "after": 10},
    {"key": "recruit", "title": "Owner giao việc: tuyển 1 kế toán tổng hợp", "after": 10},
    {"key": "quote", "title": "Khách hàng gửi yêu cầu báo giá", "after": 15},
    {"key": "request", "title": "Nhân viên gửi form mua văn phòng phẩm", "after": 15},
]


def seed(reset: bool = False):
    db.init(reset=reset)
    if db.one("SELECT id FROM members LIMIT 1"):
        return
    for code, name in DEPARTMENTS.items():
        db.insert("departments", {"code": code, "name": name})
    for a in PB.AGENTS:
        db.insert("agents", {"id": a["id"], "dept_code": a["id"], "name": a["name"], "short": a["short"], "color": a["color"], "tier": a["tier"]})
    for m in MEMBERS:
        db.insert("members", {k: m[k] for k in ("id", "name", "title", "email", "role")})
        for code, l2 in m["depts"]:
            db.insert("member_departments", {"member_id": m["id"], "dept_code": code, "can_approve_l2": l2})
    for k, v in DEFAULT_SETTINGS.items():
        if db.get_setting(k) is None:
            db.set_setting(k, v)


def command(text: str, member: dict, dept: str | None = None) -> dict:
    """Lệnh của Owner → Chief of Staff; lệnh của trưởng phòng → agent phòng mình."""
    if dept and dept != "cos":
        return runtime.create_task(DEFAULT_KIND[dept], text[:120], "manager", text)
    low = text.lower()
    budget = re.search(r"(\d+(?:[.,]\d+)?)\s*(triệu|tr)\b", low)
    inp = {"budget_million": float(budget.group(1).replace(",", "."))} if budget else {}
    pos = re.search(r"tuyển\s+(?:thêm\s+)?(?:\d+\s+)?(.+?)(?:\s+(?:trong|với|lương|ngân sách|vào|tháng)\b|,|$)", low)
    if pos:
        inp["position"] = pos.group(1).strip().capitalize()
    return runtime.create_task("cos_plan", f"Điều phối: {text[:100]}", "manager", text, inp, priority=1)


def _owner():
    return db.one("SELECT * FROM members WHERE role = 'owner'")


def release_act(act: dict) -> dict:
    k = act["key"]
    if k == "kpi":
        t = runtime.create_task("ops_kpi", "Báo cáo KPI tuần 49", "schedule", "Báo cáo định kỳ 08:30 thứ Hai")
    elif k == "invoices":
        t = runtime.create_task("finance_invoices", "Xử lý hoá đơn tháng 12", "email", "10 hoá đơn mới về hộp thư kế toán")
    elif k == "recruit":
        t = command("Tuyển 1 kế toán tổng hợp trong tháng 12, ngân sách 15 triệu/tháng", _owner())
    elif k == "quote":
        t = runtime.create_task("sales_quote", "Báo giá khách Minh Phát (giả lập)", "email", "Khách hỏi giá 20 người dùng, 12 tháng")
    else:
        t = runtime.create_task("admin_request", "Yêu cầu mua văn phòng phẩm", "form", "Form yêu cầu nội bộ YC01")
    emit(t, "demo.act", f"Màn mới: {act['title']}", {"act": k})
    return t


def start_scenario(mode: str) -> dict:
    """mode = 'manual' (bấm Màn tiếp theo) | 'auto' (tự thả màn theo giờ mô phỏng)."""
    reset_demo(keep_settings=True)
    t = clock.now()
    acts = []
    for a in ACTS:
        t += a["after"] * 60
        acts.append({**a, "at": t, "released": False})
    db.set_setting("acts", acts)
    db.set_setting("auto_acts", mode == "auto")
    return next_act()


def next_act() -> dict:
    acts = db.get_setting("acts", []) or []
    for a in acts:
        if not a.get("released"):
            release_act(a)
            a["released"] = True
            db.set_setting("acts", acts)
            return {"released": a["key"], "title": a["title"], "remaining": sum(1 for x in acts if not x.get("released"))}
    return {"released": None, "remaining": 0}


def scenario(name: str) -> list[dict]:
    """Thả nhiều việc cùng lúc (giữ cho tương thích)."""
    keys = {"daily": ["kpi", "invoices", "quote", "request"], "recruit": ["recruit"]}.get(name, [a["key"] for a in ACTS])
    return [release_act(a) for a in ACTS if a["key"] in keys]


def incident(kind: str) -> str:
    """Sự cố minh hoạ do Owner chủ động bấm."""
    if kind == "loop":
        db.set_setting("inject_loop", True)
        sales = db.one("SELECT id FROM tasks WHERE dept_code = 'sales' AND status IN ('queued','running') AND step_index <= 2 ORDER BY created_at DESC")
        if not sales:
            runtime.create_task("sales_quote", "Báo giá khách Minh Phát (giả lập)", "email", "Khách hỏi giá 20 người dùng, 12 tháng")
            return "Đã tạo việc báo giá mới. Sales Agent sẽ bị lặp ở bước Tra bảng giá."
        return "Sales Agent sẽ bị lặp ở bước Tra bảng giá."
    if kind == "model_error":
        busy = db.one("SELECT id FROM tasks WHERE status = 'running' AND parked = 0")
        if not busy:
            return "Chưa có agent nào đang chạy. Hãy thả một màn trước rồi gây sự cố."
        db.set_setting("inject_error", True)
        return "Lượt gọi model kế tiếp sẽ bị lỗi; task đó chuyển sang Blockers."
    if kind == "handoff_late":
        h = db.one("SELECT * FROM handoffs WHERE status = 'pending' ORDER BY due_at")
        if not h:
            return "Chưa có bàn giao nào đang chờ. Hãy thả màn tuyển dụng trước."
        db.update("handoffs", "id", h["id"], {"due_at": clock.now() - 60})
        return f"Bàn giao \"{h['what']}\" sẽ chuyển sang Quá hạn."
    raise ValueError("Loại sự cố không hợp lệ")


def reset_demo(keep_settings: bool = True):
    keep = {k: db.get_setting(k) for k in ("mode", "sim_delay", "time_scale", "brand_name", "company", "provider", "salary_budget", "local_model", "hybrid_local_v1", "env_mode_applied")} if keep_settings else {}
    keep["secret"] = db.get_setting("secret")  # giữ khoá ký token để không văng đăng nhập
    seed(reset=True)
    for k, v in keep.items():
        if v is not None:
            db.set_setting(k, v)
    clock.running = False
    clock.reset(db.get_setting("time_scale", 20))


# ---------------------------------------------------------------- xoá dữ liệu để test lại (giữ cài đặt)
CLEAR_SCOPES = {
    "tasks": ("Việc, tiến trình & nhật ký agent", ["tasks", "task_steps", "task_events", "approvals", "handoffs", "tool_calls", "audit_logs"]),
    "dashboards": ("Lịch sử dashboard & báo cáo", ["dashboards", "reports"]),
    "ledger": ("Sổ cái: quỹ lương & chi phí đã ghi", ["ledger", "shared_sheets"]),
    "outbox": ("Hộp thư đi: email, báo giá, báo cáo", ["outbox"]),
}


def data_stats() -> list[dict]:
    out = []
    for key, (label, tables) in CLEAR_SCOPES.items():
        out.append({"key": key, "label": label, "count": db.one(f"SELECT COUNT(*) n FROM {tables[0]}")["n"]})
    return out


def clear_data(scopes: list[str]) -> dict:
    scopes = [x for x in scopes if x in CLEAR_SCOPES]
    if not scopes:
        raise ValueError("Chọn ít nhất một loại dữ liệu cần xoá")
    for key in scopes:
        for t in CLEAR_SCOPES[key][1]:
            db.ex(f"DELETE FROM {t}")
    if "tasks" in scopes:  # xoá việc thì cho kịch bản và đồng hồ về đầu ngày để chạy lại
        db.set_setting("acts", [])
        db.set_setting("auto_acts", False)
        clock.reset(db.get_setting("time_scale", 20))
    return {"cleared": scopes, "stats": data_stats()}
