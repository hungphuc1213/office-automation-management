"""HTTP API + SSE (Starlette). Mọi route kiểm tra quyền theo phòng ban; đối tượng không được thấy trả 404."""
import asyncio
import hmac
import json
import os
import time

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse
from starlette.routing import Route

from . import dashboards, db, finance, playbooks as PB, rbac, runtime, seed
from .clock import clock
from .contracts import BLOCKED_LABEL, DEPARTMENTS
from .events import audit, subscribe, unsubscribe
from .llm import router

API_VERSION = "2026.12.09-13"  # web so sánh để cảnh báo khi API cũ còn chạy

STATUS_LABEL = {"queued": "Xếp hàng", "planning": "Lập kế hoạch", "running": "Đang làm", "waiting_approval": "Chờ duyệt",
                "blocked": "Bị chặn", "done": "Xong", "failed": "Lỗi", "cancelled": "Đã huỷ"}
HEALTH_LABEL = {"on_track": "Đúng tiến độ", "at_risk": "Có rủi ro", "overdue": "Trễ hạn", "done": "Hoàn thành"}
FEED_TYPES = ("task.created", "task.planned", "step.completed", "approval.requested", "approval.resolved", "task.blocked",
              "task.loop_detected", "task.unblocked", "task.at_risk", "task.overdue", "task.escalated", "handoff.sent",
              "handoff.received", "handoff.overdue", "task.completed", "task.cancelled", "task.assigned", "tool.called", "demo.act")


class HTTPError(Exception):
    def __init__(self, status, msg):
        self.status, self.msg = status, msg


def err(status, msg):
    raise HTTPError(status, msg)


def auth(request: Request) -> dict:
    h = request.headers.get("authorization", "")
    tok = h[7:] if h.lower().startswith("bearer ") else request.query_params.get("token")
    m = rbac.member_from_token(tok)
    if not m:
        err(401, "Chưa đăng nhập")
    return m


def owner_only(m):
    if m["role"] != "owner":
        err(403, "Chỉ Owner được làm việc này")


def route(path, methods=("GET",)):
    def deco(fn):
        async def handler(request: Request):
            try:
                body = {}
                if request.method in ("POST", "PUT", "PATCH"):
                    raw = await request.body()
                    body = json.loads(raw) if raw else {}
                return JSONResponse(await fn(request, body))
            except HTTPError as e:
                return JSONResponse({"error": e.msg}, status_code=e.status)
            except ValueError as e:
                return JSONResponse({"error": str(e)}, status_code=400)
        ROUTES.append(Route(path, handler, methods=list(methods)))
        return fn
    return deco


ROUTES: list = []
AGENTS = {}


def agents_map():
    if not AGENTS:
        AGENTS.update({a["id"]: a for a in db.q("SELECT * FROM agents")})
    return AGENTS


# ------------------------------------------------------------ serializers
def task_summary(t: dict, limited: bool = False) -> dict:
    a = agents_map().get(t["agent_id"], {})
    now = clock.now()
    base = {"id": t["id"], "title": t["title"], "dept": t["dept_code"], "dept_name": DEPARTMENTS[t["dept_code"]],
            "agent": a.get("name"), "short": a.get("short"), "color": a.get("color"), "status": t["status"], "status_label": STATUS_LABEL[t["status"]],
            "health": t["health"], "health_label": HEALTH_LABEL.get(t["health"], ""), "due_at": t["due_at"],
            "progress": t["progress_pct"], "project_id": t["project_id"], "parent_id": t["parent_id"], "limited": limited}
    if limited:
        return base
    started = t["started_at"]
    end = t["completed_at"] or now
    base.update({
        "kind": t["kind"], "source": t["source"], "step_index": t["step_index"], "step_total": t["step_total"],
        "step_label": t["current_step_label"], "eta": t["eta"], "started_at": started, "completed_at": t["completed_at"],
        "elapsed_min": round((end - started) / 60) if started else 0, "created_at": t["created_at"],
        "blocked_reason": t["blocked_reason"], "blocked_label": BLOCKED_LABEL.get(t["blocked_reason"] or "", ""),
        "blocked_detail": t["blocked_detail"], "blocked_since": t["blocked_since"], "escalation_level": t["escalation_level"],
        "depends_on": t["depends_on"], "parked": bool(t["parked"]), "tokens": t["tokens_used"],
        "summary": (t["result"] or {}).get("summary"),
    })
    return base


def steps_of(t: dict) -> list[dict]:
    """Dải quy trình: từng bước kèm trạng thái, thời lượng, điểm duyệt."""
    now = clock.now()
    rows = db.q("SELECT * FROM task_steps WHERE task_id = ? ORDER BY step_index", (t["id"],))
    gates = PB.GATES.get(t["kind"], {})
    stuck = t["status"] in ("blocked", "waiting_approval")
    out = []
    for r in rows:
        i = r["step_index"]
        if t["status"] == "done" or r["completed_at"]:
            state = "done"
        elif i == t["step_index"] and t["status"] != "queued" and t.get("started_at"):
            state = "approval" if t["status"] == "waiting_approval" else ("stuck" if stuck else "now")
        else:
            state = "todo"
        dur = None
        if r["started_at"]:
            dur = round(((r["completed_at"] or now) - r["started_at"]) / 60, 1)
        out.append({"i": i, "label": r["label"], "role": r.get("role"), "state": state, "expected": r["expected_minutes"], "minutes": dur, "gate": gates.get(i)})
    return out


def last_message(task_id: str) -> str | None:
    e = db.one("SELECT message FROM task_events WHERE task_id = ? AND type IN ('step.completed','approval.requested','approval.resolved','task.blocked','task.loop_detected','handoff.received','task.unblocked','step.progress','task.assigned') ORDER BY id DESC LIMIT 1", (task_id,))
    return e["message"] if e else None


def visible_tasks(m) -> list[dict]:
    vis, linked = rbac.visible_depts(m), rbac.linked_task_ids(m)
    out = []
    for t in db.q("SELECT * FROM tasks ORDER BY created_at"):
        if t["dept_code"] in vis:
            ts = task_summary(t)
            ts["steps"] = steps_of(t)
            cur = next((x for x in ts["steps"] if x["state"] in ("now", "approval", "stuck")), None)
            ts["role"] = cur["role"] if cur else None
            ts["last_message"] = last_message(t["id"])
            ts["manual_min"] = MANUAL.get(t["kind"], 60)
            out.append(ts)
        elif t["id"] in linked:
            out.append(task_summary(t, limited=True))
    return out


def approval_view(a, m, impact) -> dict:
    ag = agents_map().get(a["agent_id"], {})
    return {"id": a["id"], "task_id": a["task_id"], "title": a["title"], "level": a["level"], "action": a["action_type"],
            "agent": ag.get("name"), "color": ag.get("color"), "dept": a["dept_code"], "preview": a["summary"], "reasoning": a["reasoning"],
            "proposed": a["proposed_payload"], "created_at": a["created_at"], "waited_min": round((clock.now() - a["created_at"]) / 60),
            "blocks": impact, "can_act": rbac.can_approve(m, a), "status": a["status"]}


def impact_of(task_id: str) -> int:
    n = 0
    for t in db.q("SELECT depends_on FROM tasks WHERE status NOT IN ('done','cancelled')"):
        n += task_id in (t["depends_on"] or [])
    return n


# ------------------------------------------------------------ auth
@route("/api/members")
async def members(request, body):
    rows = db.q("SELECT id, name, title, role FROM members ORDER BY rowid")
    for r in rows:
        r["depts"] = [d["dept_code"] for d in db.q("SELECT dept_code FROM member_departments WHERE member_id = ?", (r["id"],))]
    return rows


ACCESS_CODE = os.environ.get("AIOFFICE_ACCESS_CODE", "").strip()


@route("/api/config")
async def public_config(request, body):
    """Web hỏi trước khi đăng nhập: bản public có cần mã truy cập không, có đang chạy trên cloud không."""
    return {"access_code_required": bool(ACCESS_CODE), "cloud": bool(os.environ.get("RENDER") or os.environ.get("AIOFFICE_CLOUD")),
            "version": API_VERSION}


@route("/api/login", ("POST",))
async def login(request, body):
    if ACCESS_CODE and not hmac.compare_digest(str(body.get("code") or "").strip(), ACCESS_CODE):
        err(401, "Sai mã truy cập. Hỏi chủ demo để lấy mã.")
    m = db.one("SELECT * FROM members WHERE id = ?", (body.get("member_id"),))
    if not m:
        err(404, "Không có người dùng này")
    audit("member", m["id"], "login")
    return {"token": rbac.make_token(m["id"]), "member": {"id": m["id"], "name": m["name"], "role": m["role"]}}


@route("/api/me")
async def me(request, body):
    m = auth(request)
    return {"id": m["id"], "name": m["name"], "title": m["title"], "role": m["role"],
            "depts": sorted(rbac.visible_depts(m)), "l2_depts": sorted(rbac.l2_depts(m))}


# ------------------------------------------------------------ dashboard
@route("/api/dashboard")
async def dashboard(request, body):
    m = auth(request)
    vis = rbac.visible_depts(m)
    now = clock.now()
    tasks = visible_tasks(m)
    full = [t for t in tasks if not t["limited"]]
    by_id = {t["id"]: t for t in tasks}
    pending = [a for a in db.q("SELECT * FROM approvals WHERE status = 'pending' ORDER BY created_at") if a["dept_code"] in vis]
    approvals = sorted((approval_view(a, m, impact_of(a["task_id"])) for a in pending), key=lambda x: (-x["blocks"], x["created_at"]))
    # agents
    agents = []
    rank = {"running": 0, "waiting_approval": 1, "blocked": 2, "queued": 3}
    for a in db.q("SELECT * FROM agents ORDER BY rowid"):
        if a["dept_code"] not in vis:
            continue
        mine = sorted([t for t in full if t["dept"] == a["dept_code"] and t["status"] in rank], key=lambda t: (rank[t["status"]], t["created_at"]))
        cur = mine[0] if mine else None
        status = "paused" if a["paused"] else (cur["status"] if cur else "idle")
        done_today = sum(1 for t in full if t["dept"] == a["dept_code"] and t["status"] == "done")
        agents.append({"id": a["id"], "name": a["name"], "short": a["short"], "color": a["color"], "dept": a["dept_code"],
                       "dept_name": DEPARTMENTS[a["dept_code"]], "tier": a["tier"], "paused": bool(a["paused"]), "status": status,
                       "status_label": {"paused": "Tạm dừng", "idle": "Rảnh"}.get(status, STATUS_LABEL.get(status, status)),
                       "task": cur, "queue": max(0, len(mine) - 1), "done": done_today})
    # blockers
    blockers = []
    for t in full:
        if t["status"] not in ("blocked", "waiting_approval"):
            continue
        key = "approval" if t["status"] == "waiting_approval" else t["blocked_reason"]
        ap = next((a for a in approvals if a["task_id"] == t["id"]), None)
        since = ap["created_at"] if ap else (t["blocked_since"] or now)
        actions = []
        if key == "approval":
            actions = [{"action": "goto_approvals", "label": "Đi tới duyệt"}]
        elif key == "waiting_dependency":
            actions = [{"action": "nudge", "label": "Nhắc phòng ban trước"}] if rbac.can_unblock(m, {"dept_code": t["dept"]}, "nudge") else []
        elif m["role"] == "owner":
            actions = [{"action": "retry_with_hint", "label": "Thử lại kèm gợi ý", "needs_hint": True}]
            if key in ("loop_detected", "stalled", "tool_error"):
                actions.append({"action": "raise_tier", "label": "Nâng model & thử lại", "needs_hint": True})
            actions.append({"action": "cancel", "label": "Huỷ task", "danger": True})
        who = {"approval": "Người có quyền duyệt", "waiting_dependency": "Chief of Staff"}.get(key, "Owner")
        blockers.append({"task": t, "reason": key, "reason_label": "Chờ duyệt" if key == "approval" else t["blocked_label"],
                         "detail": (f"Đề xuất \"{ap['title']}\" đang chờ người có quyền duyệt." if ap else t["blocked_detail"]),
                         "since_min": round((now - since) / 60), "impact": impact_of(t["id"]), "who": who,
                         "escalation": ["Agent", "Chief of Staff", "Owner"][min(t.get("escalation_level") or 0, 2)],
                         "actions": actions, "locked": not actions})
    blockers.sort(key=lambda b: (-b["impact"], -b["since_min"]))
    # handoffs
    handoffs = []
    for h in db.q("SELECT * FROM handoffs ORDER BY rowid"):
        if h["from_dept"] in vis or h["to_dept"] in vis:
            handoffs.append({"id": h["id"], "project_id": h["project_id"], "from": DEPARTMENTS[h["from_dept"]], "from_dept": h["from_dept"],
                             "to": DEPARTMENTS[h["to_dept"]], "to_dept": h["to_dept"], "what": h["what"], "status": h["status"],
                             "due_at": h["due_at"], "sent_at": h["sent_at"], "received_at": h["received_at"],
                             "wait_min": round(((h["received_at"] or now) - h["sent_at"]) / 60) if h["sent_at"] else None,
                             "from_color": agents_map()[h["from_dept"]]["color"], "to_color": agents_map()[h["to_dept"]]["color"]})
    # projects
    projects = []
    for p in db.q("SELECT DISTINCT project_id FROM tasks WHERE project_id IS NOT NULL"):
        members_ = [t for t in tasks if t["project_id"] == p["project_id"]]
        if not members_:
            continue
        root = by_id.get(p["project_id"])
        chain = [t for t in members_ if t["id"] != p["project_id"]]
        projects.append({"id": p["project_id"], "title": (root or {}).get("title") or chain[0]["title"], "root": root, "chain": chain,
                         "critical_path": _critical_path(chain)})
    # feed
    rows = db.q(f"SELECT * FROM task_events WHERE type IN ({','.join('?' * len(FEED_TYPES))}) ORDER BY id DESC LIMIT 200", FEED_TYPES)
    feed = []
    for e in rows:
        if e["dept_code"] in vis:
            ag = agents_map().get(e["agent_id"] or e["dept_code"], {})
            feed.append({"id": e["id"], "type": e["type"], "message": e["message"], "agent": ag.get("name"), "color": ag.get("color"),
                         "task_id": e["task_id"], "created_at": e["created_at"]})
        if len(feed) >= 40:
            break
    done = [t for t in full if t["status"] == "done"]
    saved = sum(_manual_minutes(t) - t["elapsed_min"] for t in done if t.get("kind"))
    needs_action = [b for b in blockers if b["reason"] != "waiting_dependency"]
    kpis = {"running": sum(t["status"] == "running" for t in full), "total": len(full),
            "needs_action": len(needs_action), "waiting_plan": len(blockers) - len(needs_action),
            "at_risk": sum(t["health"] in ("at_risk", "overdue") for t in full if t["status"] not in ("done", "cancelled")),
            "blocked": len(blockers), "approvals": len(approvals), "done": len(done),
            "longest_wait_min": max([a["waited_min"] for a in approvals] or [0]), "minutes_saved": max(saved, 0),
            "tokens": sum(t.get("tokens") or 0 for t in full)}
    acts = db.get_setting("acts", []) or []
    released = [a for a in acts if a.get("released")]
    demo = {"total": len(acts), "released": len(released), "auto": bool(db.get_setting("auto_acts", False)),
            "current": released[-1]["title"] if released else None,
            "next": next((a["title"] for a in acts if not a.get("released")), None)}
    savings = [{"title": t["title"], "agent": t["agent"], "color": t["color"], "manual_min": t["manual_min"], "ai_min": max(t["elapsed_min"], 1)}
               for t in done if t.get("kind") and t["kind"] != "cos_plan"]
    out = {"version": API_VERSION, "now": now, "clock": clock.fmt(now), "clock_label": clock.label(now), "clock_running": clock.running,
           "paused": bool(db.get_setting("paused", False)), "demo": demo, "savings": savings,
           "brand": {"name": db.get_setting("brand_name", "AI Office"), "company": db.get_setting("company", "ABC Soft")}, "kpis": kpis,
           "company": finance.company_state() if (m["role"] in ("owner", "auditor") or "finance" in vis) else None, "agents": agents, "tasks": tasks, "approvals": approvals,
           "blockers": blockers, "handoffs": handoffs, "projects": projects, "feed": feed}
    dl = dashboards.visible(m, vis)
    out["dashboards"] = {"count": len(dl), "drafts": sum(1 for d in dl if d["status"] == "draft"),
                         "by_task": {}, "latest": dl[0]["id"] if dl else None}
    for d in dl:
        if d["task_id"]:
            out["dashboards"]["by_task"].setdefault(d["task_id"], []).append({"id": d["id"], "title": d["title"], "status": d["status"]})
    out["reports"] = {"by_task": {}}
    for r in db.q("SELECT id, task_id, title, dept_code FROM reports ORDER BY created_at"):
        if r["task_id"] and (m["role"] in ("owner", "auditor") or r["dept_code"] in vis):
            out["reports"]["by_task"].setdefault(r["task_id"], []).append({"id": r["id"], "title": r["title"]})
    if m["role"] == "owner":
        loc = await asyncio.to_thread(local_info)
        out["settings"] = {"mode": db.get_setting("mode", "hybrid"), "sim_delay": db.get_setting("sim_delay", 0.8),
                           "inject_loop": db.get_setting("inject_loop", True), "time_scale": clock.scale,
                           "live_ready": loc["ready"], "live_info": loc["info"], "model_label": loc["model"], "local": loc}
    return out


MANUAL = {"ops_kpi": 180, "hr_screen": 960, "finance_budget": 480, "finance_invoices": 360, "sales_quote": 240,
          "admin_room": 60, "admin_request": 60, "cos_plan": 120}


def _manual_minutes(t):
    return MANUAL.get(t.get("kind"), 60)


def _critical_path(chain: list) -> list:
    by = {t["id"]: t for t in chain}
    memo = {}

    def longest(tid):
        if tid in memo:
            return memo[tid]
        t = by[tid]
        deps = [d for d in (t.get("depends_on") or []) if d in by]
        best = max((longest(d) for d in deps), key=len, default=[])
        memo[tid] = best + [tid]
        return memo[tid]
    paths = [longest(t["id"]) for t in chain if not t.get("limited") or True]
    return max(paths, key=len, default=[])


# ------------------------------------------------------------ tasks
@route("/api/tasks", ("POST",))
async def create(request, body):
    m = auth(request)
    text = (body.get("text") or "").strip()
    dept = body.get("dept") or None
    if not text:
        err(400, "Hãy nhập nội dung việc cần giao")
    if m["role"] == "dept_head" and not dept:
        dept = sorted(rbac.visible_depts(m))[0]
    if not rbac.can_create(m, dept):
        err(403, "Bạn không có quyền giao việc cho phòng ban này")
    t = seed.command(text, m, dept)
    audit("member", m["id"], "task.create", "task", t["id"], {"text": text})
    return task_summary(t)


@route("/api/tasks/{tid}")
async def task_detail(request, body):
    m = auth(request)
    t = db.one("SELECT * FROM tasks WHERE id = ?", (request.path_params["tid"],))
    if not t:
        err(404, "Không tìm thấy")
    if not rbac.can_see(m, t["dept_code"]):
        if t["id"] in rbac.linked_task_ids(m):
            return {"task": task_summary(t, limited=True), "limited": True}
        err(404, "Không tìm thấy")
    steps = db.q("SELECT * FROM task_steps WHERE task_id = ? ORDER BY step_index", (t["id"],))
    for s in steps:
        s["duration_min"] = round((s["completed_at"] - s["started_at"]) / 60, 1) if s["completed_at"] and s["started_at"] else None
    events = db.q("SELECT id, type, message, payload, created_at FROM task_events WHERE task_id = ? ORDER BY id", (t["id"],))
    calls = db.q("SELECT id, tool_name, level, status, input, output, output_summary, provider, model, step_index, created_at FROM tool_calls WHERE task_id = ? ORDER BY id", (t["id"],))
    appr = [approval_view(a, m, impact_of(t["id"])) for a in db.q("SELECT * FROM approvals WHERE task_id = ? ORDER BY created_at", (t["id"],))]
    children = [task_summary(c, limited=not rbac.can_see(m, c["dept_code"])) for c in db.q("SELECT * FROM tasks WHERE parent_id = ?", (t["id"],))]
    outbox = db.q("SELECT kind, to_addr, subject, body, created_at FROM outbox WHERE task_id = ? ORDER BY id", (t["id"],))
    ts = task_summary(t)
    ts["steps"] = steps_of(t)
    return {"task": ts, "steps": steps, "role_guides": PB.ROLE_GUIDE, "events": events, "tool_calls": calls, "approvals": appr,
            "children": children, "result": t["result"], "outbox": outbox, "limited": False}


@route("/api/tasks/{tid}/unblock", ("POST",))
async def unblock(request, body):
    m = auth(request)
    t = db.one("SELECT * FROM tasks WHERE id = ?", (request.path_params["tid"],))
    if not t or not rbac.can_see(m, t["dept_code"]):
        err(404, "Không tìm thấy")
    action = body.get("action")
    if not rbac.can_unblock(m, t, action):
        err(403, "Bạn không có quyền xử lý việc này")
    return task_summary(runtime.unblock(t["id"], m, action, body.get("hint") or ""))


# ------------------------------------------------------------ approvals
@route("/api/approvals/{aid}/decide", ("POST",))
async def decide(request, body):
    m = auth(request)
    a = db.one("SELECT * FROM approvals WHERE id = ?", (request.path_params["aid"],))
    if not a or not rbac.can_see(m, a["dept_code"]):
        err(404, "Không tìm thấy")
    if not rbac.can_approve(m, a):
        err(403, "Chỉ Owner duyệt L3; L2 cần được Owner uỷ quyền")
    decision = body.get("decision")
    if decision not in ("approved", "edited", "rejected"):
        err(400, "decision phải là approved, edited hoặc rejected")
    return {"status": runtime.decide(a["id"], m, decision, body.get("note") or "", body.get("edited"))["status"]}


# ------------------------------------------------------------ dashboard
@route("/api/dashboards", ("GET",))
async def list_dashboards(request, body):
    m = auth(request)
    rows = dashboards.visible(m, rbac.visible_depts(m))
    for r in rows:
        r["kind_label"] = dashboards.LABEL.get(r["kind"], r["kind"])
    live = m["role"] in ("owner", "auditor")
    return {"items": rows, "ai_monitor": live}


@route("/api/dashboards/live/ai-monitor", ("GET",))
async def ai_monitor(request, body):
    m = auth(request)
    if m["role"] not in ("owner", "auditor"):
        err(403, "Chỉ Owner và kiểm toán xem được giám sát đội AI")
    return await asyncio.to_thread(dashboards.ai_monitor)


@route("/api/dashboards/{did}", ("GET",))
async def get_dashboard(request, body):
    m = auth(request)
    d = dashboards.get(request.path_params["did"])
    if not d or not dashboards.can_view(m, rbac.visible_depts(m), d):
        err(404, "Không tìm thấy dashboard")
    d["kind_label"] = dashboards.LABEL.get(d["kind"], d["kind"])
    return d


@route("/api/reports/{rid}", ("GET",))
async def get_report(request, body):
    m = auth(request)
    r = db.one("SELECT * FROM reports WHERE id = ?", (request.path_params["rid"],))
    if not r or not (m["role"] in ("owner", "auditor") or r["dept_code"] in rbac.visible_depts(m)):
        err(404, "Không tìm thấy báo cáo")
    return r


# ------------------------------------------------------------ model trên máy (Ollama)
def local_info(force: bool = False) -> dict:
    router.reload_if_changed()
    loc = router.local()
    if not loc:
        return {"ready": False, "info": "Chưa cấu hình Ollama", "model": "", "running": False, "models": [], "suggested": []}
    st = loc.status(force=force)
    ready = st["running"] and bool(st["models"])
    if not st["running"]:
        info = "Ollama chưa chạy trên máy"
    elif not st["models"]:
        info = f"Chưa có model. Chạy lệnh: {loc.pull_hint}"
    else:
        info = f"Ollama · {loc.resolve_model()}"
    return {"ready": ready, "info": info, "model": loc.resolve_model() if ready else loc.wanted_model(), "wanted": loc.wanted_model(),
            "running": st["running"], "models": st["models"], "url": loc.root, "default_model": loc.default_model,
            "suggested": router.cfg.get("suggested_models") or []}


@route("/api/model/status", ("GET",))
async def model_status(request, body):
    owner_only(auth(request))
    return await asyncio.to_thread(local_info, True)


@route("/api/model/test", ("POST",))
async def model_test(request, body):
    owner_only(auth(request))
    loc = router.local()
    if not loc:
        err(400, "Chưa cấu hình Ollama")
    t0 = time.monotonic()
    try:
        out, _, tout, model = await loc.think('Trả về JSON {"tra_loi": "..."}.', "Chào bằng một câu ngắn tiếng Việt, giới thiệu bạn là trợ lý của AI Office.")
    except Exception as e:  # noqa: BLE001
        err(400, str(e)[:200])
    return {"ok": True, "model": model, "secs": round(time.monotonic() - t0, 1), "reply": str(out.get("tra_loi") or out)[:200], "tokens": tout}


# ------------------------------------------------------------ owner tools
@route("/api/settings", ("PUT",))
async def put_settings(request, body):
    m = auth(request)
    owner_only(m)
    if "provider" in body:
        router.reload()
        if body["provider"] not in (router.cfg.get("presets") or {}):
            err(400, "Nhà cung cấp không hợp lệ")
        db.set_setting("provider", body["provider"])
        if db.get_setting("mode", "sim") == "live":
            ok, info = router.live_ready()
            if not ok:
                db.set_setting("mode", "sim")
                err(400, info + " — đã chuyển về chế độ Mô phỏng")
    if "local_model" in body:
        db.set_setting("local_model", str(body["local_model"]).strip()[:80])
    if "mode" in body:
        if body["mode"] not in ("sim", "hybrid", "live"):
            err(400, "Chế độ không hợp lệ")
        if body["mode"] == "live":
            router.reload()
            ok, info = router.live_ready()
            if not ok:
                err(400, info)
        db.set_setting("mode", body["mode"])
    if "provider" in body or "mode" in body or "local_model" in body:
        runtime.requeue_model_errors("Đã đổi model")
    if "sim_delay" in body:
        db.set_setting("sim_delay", max(0.1, min(5.0, float(body["sim_delay"]))))
    if "inject_loop" in body:
        db.set_setting("inject_loop", bool(body["inject_loop"]))
    if "paused" in body:
        db.set_setting("paused", bool(body["paused"]))
        if body["paused"]:
            clock.set_running(False)  # đóng băng ngay, không đợi sweeper
    if "salary_budget" in body:
        db.set_setting("salary_budget", max(1.0, float(body["salary_budget"])))
    for k in ("brand_name", "company"):
        if k in body and str(body[k]).strip():
            db.set_setting(k, str(body[k]).strip()[:40])
    if "time_scale" in body:
        s = max(1.0, min(600.0, float(body["time_scale"])))
        db.set_setting("time_scale", s)
        clock.set_scale(s)
    audit("member", m["id"], "settings.update", detail=body)
    return {"ok": True}


@route("/api/demo/reset", ("POST",))
async def demo_reset(request, body):
    owner_only(auth(request))
    seed.reset_demo()
    AGENTS.clear()
    return {"ok": True}


@route("/api/demo/data", ("GET",))
async def demo_data_stats(request, body):
    owner_only(auth(request))
    return {"items": seed.data_stats()}


@route("/api/demo/clear", ("POST",))
async def demo_clear(request, body):
    owner_only(auth(request))
    r = seed.clear_data(body.get("scopes") or [])
    AGENTS.clear()
    audit("member", "owner", "demo.clear", "demo", None, {"scopes": r["cleared"]})
    return r


@route("/api/demo/start", ("POST",))
async def demo_start(request, body):
    owner_only(auth(request))
    r = seed.start_scenario("manual")  # chỉ còn chế độ theo từng màn
    AGENTS.clear()
    return r


@route("/api/demo/next", ("POST",))
async def demo_next(request, body):
    owner_only(auth(request))
    return seed.next_act()


@route("/api/demo/incident", ("POST",))
async def demo_incident(request, body):
    owner_only(auth(request))
    return {"message": seed.incident(body.get("kind") or "")}


@route("/api/demo/scenario", ("POST",))
async def demo_scenario(request, body):
    owner_only(auth(request))
    return {"created": [t["id"] for t in seed.scenario(body.get("name") or "all")]}


@route("/api/agents/{aid}", ("PATCH",))
async def patch_agent(request, body):
    m = auth(request)
    owner_only(m)
    db.update("agents", "id", request.path_params["aid"], {"paused": 1 if body.get("paused") else 0})
    AGENTS.clear()
    audit("member", m["id"], "agent.pause" if body.get("paused") else "agent.resume", "agent", request.path_params["aid"])
    return {"ok": True}


@route("/api/delegations")
async def list_delegations(request, body):
    owner_only(auth(request))
    return db.q("SELECT md.member_id, m.name, md.dept_code, md.can_approve_l2 FROM member_departments md JOIN members m ON m.id = md.member_id")


@route("/api/delegations", ("POST",))
async def delegate(request, body):
    m = auth(request)
    owner_only(m)
    db.ex("UPDATE member_departments SET can_approve_l2 = ? WHERE member_id = ? AND dept_code = ?",
          (1 if body.get("enabled") else 0, body.get("member_id"), body.get("dept")))
    audit("member", m["id"], "delegation.update", "member", body.get("member_id"), body)
    return {"ok": True}


@route("/api/outbox")
async def outbox(request, body):
    m = auth(request)
    if m["role"] not in ("owner", "auditor"):
        err(403, "Chỉ Owner/Auditor")
    return db.q("SELECT * FROM outbox ORDER BY id DESC LIMIT 100")


@route("/api/audit")
async def audit_log(request, body):
    m = auth(request)
    if m["role"] not in ("owner", "auditor"):
        err(403, "Chỉ Owner/Auditor")
    return db.q("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 200")


@route("/api/health")
async def health(request, body):
    return {"ok": True, "version": API_VERSION, "clock": clock.fmt(clock.now())}


# ------------------------------------------------------------ SSE
async def stream(request: Request):
    m = rbac.member_from_token(request.query_params.get("token"))
    if not m:
        return JSONResponse({"error": "Chưa đăng nhập"}, status_code=401)
    vis = rbac.visible_depts(m)
    last = request.headers.get("last-event-id") or request.query_params.get("last_id")
    q = subscribe()

    async def gen():
        try:
            yield "retry: 2000\n\n"
            if last and str(last).isdigit():
                for e in db.q("SELECT * FROM task_events WHERE id > ? ORDER BY id LIMIT 500", (int(last),)):
                    if e["dept_code"] in vis:
                        yield f"id: {e['id']}\ndata: {json.dumps(e, ensure_ascii=False)}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    e = await asyncio.wait_for(q.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                if e["dept_code"] not in vis:  # lọc theo quyền TRƯỚC khi gửi
                    continue
                yield f"id: {e['id']}\ndata: {json.dumps(e, ensure_ascii=False)}\n\n"
        finally:
            unsubscribe(q)

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


ROUTES.append(Route("/api/stream", stream))


def create_app(lifespan=None) -> Starlette:
    # Local: web chạy ở bất kỳ cổng nào trên máy. Cloud: web trên Vercel (*.vercel.app) hoặc domain khai báo trong AIOFFICE_CORS.
    regex = r"http://(localhost|127\.0\.0\.1)(:\d+)?|" + os.environ.get("AIOFFICE_CORS_REGEX", r"https://[a-z0-9-]+\.vercel\.app")
    origins = [o.strip().rstrip("/") for o in os.environ.get("AIOFFICE_CORS", "").split(",") if o.strip()]
    return Starlette(routes=ROUTES, lifespan=lifespan,
                     middleware=[Middleware(CORSMiddleware, allow_origin_regex=regex, allow_origins=origins,
                                            allow_methods=["*"], allow_headers=["*"])])
