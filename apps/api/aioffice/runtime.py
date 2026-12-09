"""Agent runtime: worker, vòng lặp tool use, policy duyệt, loop guard, handoff, health, sweeper.

Contracts: docs/contracts.md. Mọi đổi trạng thái/tiến độ đi qua events.emit để UI luôn khớp DB.
"""
import asyncio
import hashlib
import json
import logging
import os
import uuid

from . import db, playbooks as PB
from .clock import clock
from .contracts import BLOCKED_LABEL, ESCALATE_AFTER_MIN, LIMITS, APPROVAL_EXPIRE_MIN
from .events import audit, emit
from .llm import LLMError, router
from .tools import REGISTRY, specs_for

log = logging.getLogger("aioffice.runtime")
_active: set[str] = set()     # agent_id đang chạy một task
_running = False


# ---------------------------------------------------------------- helpers
def settings() -> dict:
    return {"mode": db.get_setting("mode", "sim"), "sim_delay": db.get_setting("sim_delay", 1.5),
            "inject_loop": db.get_setting("inject_loop", False), "paused": db.get_setting("paused", False),
            "company": db.get_setting("company", "ABC Soft")}


def paused() -> bool:
    return bool(db.get_setting("paused", False))


def task(tid: str) -> dict | None:
    return db.one("SELECT * FROM tasks WHERE id = ?", (tid,))


def save(tid: str, **fields):
    db.update("tasks", "id", tid, fields)


def canon(name: str, args: dict) -> str:
    return hashlib.sha256((name + json.dumps(args, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()[:16]


def compute_health(t: dict, now: float) -> tuple[float | None, str]:
    if t["status"] == "done":
        return t.get("completed_at"), "done"
    if t["status"] in ("cancelled", "failed"):
        return None, t.get("health") or "on_track"
    due, pct = t.get("due_at"), t.get("progress_pct") or 0
    if t.get("started_at") and pct >= 5:
        eta = t["started_at"] + (now - t["started_at"]) * 100 / pct
    else:
        eta = now + (t.get("sla_minutes") or 60) * 60 * (1 - pct / 100)
    if due is None:
        return eta, "on_track"
    if now > due:
        return eta, "overdue"
    if eta > due:
        return eta, "at_risk"
    if t["status"] in ("blocked", "waiting_approval"):
        since = t.get("blocked_since") or now
        if (now - since) > 0.25 * max(due - now, 60):
            return eta, "at_risk"
    return eta, "on_track"


def refresh_health(tid: str) -> dict:
    t = task(tid)
    eta, h = compute_health(t, clock.now())
    if h != t["health"] or eta != t["eta"]:
        save(tid, eta=eta, health=h)
        t["eta"], prev, t["health"] = eta, t["health"], h
        if h in ("at_risk", "overdue") and prev != h:
            if h == "overdue":
                msg = f"Đã trễ hạn: {t['title']} (hạn {clock.fmt(t['due_at'])})"
            elif eta and t["due_at"] and eta > t["due_at"]:
                msg = f"Có rủi ro trễ hạn: {t['title']} (hạn {clock.fmt(t['due_at'])}, dự kiến xong {clock.fmt(eta)})"
            else:
                mins = int((clock.now() - (t.get("blocked_since") or clock.now())) / 60)
                msg = f"Có rủi ro trễ hạn: {t['title']} đã kẹt {mins} phút, hạn {clock.fmt(t['due_at'])}"
            emit(t, f"task.{h}", msg)
    return t


def block(t: dict, reason: str, detail: str, payload: dict | None = None):
    now = clock.now()
    level = 2 if ESCALATE_AFTER_MIN.get(reason, 0) == 0 else 1
    save(t["id"], status="blocked", blocked_reason=reason, blocked_detail=detail, blocked_since=now, escalation_level=level)
    t = refresh_health(t["id"])
    type_ = "task.loop_detected" if reason == "loop_detected" else "task.blocked"
    emit(t, type_, f"{BLOCKED_LABEL[reason]}: {detail}", payload or {})


# ---------------------------------------------------------------- tạo task
def create_task(kind: str, title: str, source: str, description: str = "", input_: dict | None = None,
                project_id: str | None = None, parent_id: str | None = None, depends_on: list | None = None,
                due_at: float | None = None, priority: int = 2) -> dict:
    k = PB.KINDS[kind]
    now = clock.now()
    tid = "T" + uuid.uuid4().hex[:7].upper()
    row = {"id": tid, "project_id": project_id, "parent_id": parent_id, "dept_code": k["dept"], "agent_id": k["dept"], "kind": kind,
           "title": title, "description": description, "source": source, "priority": priority, "status": "queued",
           "step_total": len(k["steps"]), "current_step_label": k["steps"][0][0], "depends_on": depends_on or [],
           "input": input_ or {}, "sla_minutes": k["sla"], "due_at": due_at or now + k["sla"] * 60 * 1.15, "created_at": now,
           "last_event_at": now, "plan": [{"index": i, "label": l, "expected_minutes": m, "role": (PB.ROLES.get(kind) or [""] * 99)[i]}
                                          for i, (l, m) in enumerate(k["steps"])]}
    db.insert("tasks", row)
    for i, (label, m) in enumerate(k["steps"]):
        db.insert("task_steps", {"task_id": tid, "step_index": i, "label": label, "expected_minutes": m,
                                 "role": (PB.ROLES.get(kind) or [""] * 99)[i]})
    t = task(tid)
    emit(t, "task.created", f"Nhận việc: {title} · hạn {clock.fmt(t['due_at'])}")
    pending = [d for d in t["depends_on"] if (task(d) or {}).get("status") != "done"]
    if pending:
        dep = task(pending[0])
        block(t, "waiting_dependency", f"Chờ \"{dep['title']}\" của {PB_NAME(dep['agent_id'])} xong và bàn giao")
    audit("system", None, "task.created", "task", tid, {"kind": kind, "source": source})
    return task(tid)


def PB_NAME(agent_id):
    return next((a["name"] for a in PB.AGENTS if a["id"] == agent_id), agent_id)


# ---------------------------------------------------------------- worker
async def worker():
    global _running
    _running = True
    while _running:
        try:
            await _tick()
        except Exception:
            log.exception("worker tick lỗi")
        await asyncio.sleep(0.3)


async def _tick():
    is_owner_instance()
    if paused():
        return
    paused_agents = {a["id"] for a in db.q("SELECT id FROM agents WHERE paused = 1")}
    rows = db.q("SELECT * FROM tasks WHERE status = 'queued' AND parked = 0 ORDER BY priority, created_at")
    for t in rows:
        a = t["agent_id"]
        if a in _active or a in paused_agents:
            continue
        busy = db.one("SELECT id FROM tasks WHERE agent_id = ? AND status IN ('running','planning') AND parked = 0 AND id != ?", (a, t["id"]))
        if busy:
            continue
        _active.add(a)
        asyncio.create_task(_run_safe(t["id"], a))


async def _run_safe(tid: str, agent_id: str):
    try:
        await run_task(tid)
    except Exception as e:
        log.exception("run_task lỗi")
        t = task(tid)
        if t and t["status"] in ("running", "planning"):
            block(t, "tool_error", f"Lỗi hệ thống khi chạy agent: {e}")
    finally:
        _active.discard(agent_id)


async def run_task(tid: str):
    t = task(tid)
    if not t or t["status"] != "queued":
        return
    now = clock.now()
    agent = db.one("SELECT * FROM agents WHERE id = ?", (t["agent_id"],))
    if not t["started_at"]:
        save(tid, status="running", started_at=now)
        db.ex("UPDATE task_steps SET started_at = ? WHERE task_id = ? AND step_index = 0", (now, tid))
        t = task(tid)
        emit(t, "task.planned", f"Bắt đầu: {t['title']} · {t['step_total']} bước", {"steps": t["plan"]})
    else:
        save(tid, status="running")
        t = task(tid)
        emit(t, "task.unblocked", f"Tiếp tục: {t['title']}")
    cp = t["checkpoint"] or {}
    messages = cp.get("messages") or [
        {"role": "system", "content": PB.system_prompt(t, agent)},
        {"role": "user", "content": f"Task: {t['title']}\nMô tả: {t['description'] or ''}\nDữ liệu: {json.dumps(t['input'], ensure_ascii=False)}"},
    ]
    g = t["guard_state"] or {}
    g.setdefault("turns_task", 0); g.setdefault("turns_step", 0); g.setdefault("turns_since_progress", 0)
    g.setdefault("recent", []); g.setdefault("turn_limit", LIMITS["turns_per_task"])
    tools = specs_for(t["dept_code"])
    tier = t["tier_override"] or agent["tier"]

    while True:
        t = task(tid)
        if not t or t["status"] != "running":
            return
        while paused():  # Owner bấm Tạm dừng toàn bộ: agent đứng yên tại chỗ
            await asyncio.sleep(0.3)
        stop = _guard_before(t, g)
        if stop:
            save(tid, guard_state=g, checkpoint={"messages": messages})
            block(t, stop[0], stop[1], stop[2])
            return
        st = settings()
        try:
            if db.get_setting("inject_error", False):  # sự cố do Owner bấm "Gây sự cố" → lỗi model
                db.set_setting("inject_error", False)
                raise LLMError("Mô phỏng sự cố: nhà cung cấp model trả lỗi 503 sau 3 lần thử lại")
            res = await router.chat(mode=st["mode"], tier=tier, messages=messages, tools=tools, task=t, settings=st)
        except LLMError as e:
            save(tid, guard_state=g, checkpoint={"messages": messages})
            block(task(tid), "tool_error", f"Không gọi được model: {str(e)[:300]}")
            return
        for lg in res.think_log:  # Hybrid: cho Owner thấy lúc nào model trên máy thực sự suy nghĩ
            if lg["ok"]:
                msg = f"🧠 {lg['agent']} dùng model {lg['model']} trên máy để {lg['label']} ({lg['secs']:g}s)"
            else:
                msg = f"⚠️ {lg['agent']}: model trên máy chưa phản hồi ({lg.get('error', '')[:90]}) → dùng nội dung mẫu, việc vẫn chạy tiếp"
            emit(task(tid), "agent.think", msg, {k: lg.get(k) for k in ("key", "ok", "secs", "model", "preview", "error")})
        g["turns_task"] += 1; g["turns_step"] += 1; g["turns_since_progress"] += 1
        save(tid, tokens_used=t["tokens_used"] + res.tokens_in + res.tokens_out)
        if res.tool_calls:
            raw = res.raw_tool_calls or [
                {"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": json.dumps(c["args"], ensure_ascii=False)}}
                for c in res.tool_calls]
            messages.append({"role": "assistant", "content": res.text or None, "tool_calls": raw})
        else:
            messages.append({"role": "assistant", "content": res.text or "(trống)"})
            messages.append({"role": "user", "content": "Hãy tiếp tục bằng cách GỌI TOOL theo plan (report_progress sau mỗi bước, finish_task khi xong)."})
            save(tid, guard_state=g, checkpoint={"messages": messages})
            continue
        outcome = "continue"
        pending = None
        for c in res.tool_calls:
            if outcome != "continue":
                messages.append({"role": "tool", "tool_call_id": c["id"], "content": "CHƯA THỰC HIỆN: đang chờ xử lý hành động trước đó."})
                continue
            outcome, pending = await _handle(task(tid), c, g, messages, res)
        save(tid, guard_state=g, checkpoint={"messages": messages, "pending": pending})
        if outcome != "continue":
            return


def _guard_before(t: dict, g: dict):
    if g["turns_task"] >= g["turn_limit"]:
        return ("loop_detected", f"Đã dùng {g['turns_task']} lượt gọi model, chạm giới hạn mỗi task.", {"guard": "turns_per_task"})
    if g["turns_step"] >= LIMITS["turns_per_step"]:
        return ("loop_detected", f"Bước \"{t['current_step_label']}\" đã dùng {g['turns_step']} lượt mà chưa xong.", {"guard": "turns_per_step"})
    if g["turns_since_progress"] >= LIMITS["turns_without_progress"]:
        return ("loop_detected", f"{g['turns_since_progress']} lượt liên tiếp không có tiến độ mới.", {"guard": "no_progress"})
    if t["tokens_used"] >= LIMITS["task_max_tokens"]:
        return ("budget_exceeded", f"Task đã dùng {t['tokens_used']:,} token, vượt trần {LIMITS['task_max_tokens']:,}.", {})
    return None


def _record(t, name, level, args, summary, status, res=None, h=None, output=None):
    cur = task(t["id"]) or t
    out = output
    if out is not None and len(json.dumps(out, ensure_ascii=False)) > 30000:
        out = {"_truncated": True, "preview": json.dumps(out, ensure_ascii=False)[:3000]}
    db.insert("tool_calls", {"task_id": t["id"], "agent_id": t["agent_id"], "tool_name": name, "level": level, "input": args,
                             "output_summary": (summary or "")[:500], "status": status, "provider": res.provider if res else None,
                             "model": res.model if res else None, "call_hash": h, "created_at": clock.now(),
                             "output": out, "step_index": cur.get("step_index")})


async def _handle(t: dict, c: dict, g: dict, messages: list, res) -> tuple[str, dict | None]:
    name, args = c["name"], c["args"] if isinstance(c["args"], dict) else {}
    tool_msg = lambda content: messages.append({"role": "tool", "tool_call_id": c["id"], "content": content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)})
    h = canon(name, args)
    g["recent"] = (g["recent"] + [h])[-LIMITS["same_call_window"]:]
    if name != "report_progress" and g["recent"].count(h) >= LIMITS["same_call_repeat"]:
        tool_msg("LỖI: loop guard dừng task vì gọi lặp cùng tool và tham số.")
        db.set_setting("inject_loop", False)  # sự cố minh hoạ chỉ xảy ra một lần
        _record(t, name, 0, args, "loop guard", "blocked_by_guard", res, h)
        block(t, "loop_detected", f"Gọi tool \"{name}\" {g['recent'].count(h)} lần liên tiếp với cùng tham số mà không có kết quả mới. Agent không tự thử lại.",
              {"guard": "same_call_repeat", "evidence": {"tool": name, "args": args, "repeats": g["recent"].count(h)}})
        return "blocked", None
    tool = REGISTRY.get(name)
    if not tool or t["dept_code"] not in tool.depts:
        tool_msg(f"LỖI: tool \"{name}\" không tồn tại hoặc không được phép cho phòng ban này.")
        _record(t, name, 3, args, "không được phép", "blocked_by_policy", res, h)
        return "continue", None

    # ---------- tool điều khiển
    if name == "report_progress":
        return _progress(t, args, g, tool_msg), None
    if name == "finish_task":
        _finish(t, args.get("summary") or "Hoàn thành.")
        tool_msg({"ok": True})
        return "done", None
    if name == "ask_owner":
        _record(t, name, 0, args, "hỏi Owner", "ok", res, h, {"question": args.get("question")})
        block(t, "waiting_owner_input", args.get("question") or "Agent cần thêm thông tin.")
        return "blocked", {"tool_call_id": c["id"], "name": name}
    if name == "create_subtasks":
        out = _create_subtasks(t, args.get("subtasks") or [])
        _record(t, name, 0, args, "chia việc", "ok", res, h, out)
        tool_msg(out)
        return "continue", None
    if name == "wait_for_subtasks":
        kids = db.q("SELECT status FROM tasks WHERE parent_id = ?", (t["id"],))
        if kids and all(k["status"] in ("done", "cancelled") for k in kids):
            tool_msg(_children_summary(t))
            return "continue", None
        save(t["id"], parked=1)
        emit(t, "step.progress", "Đang theo dõi các phòng ban thực hiện việc con")
        return "parked", {"tool_call_id": c["id"], "name": name}

    # ---------- tool nghiệp vụ
    if tool.level >= 2:
        prev = db.one("SELECT id FROM approvals WHERE task_id = ? AND proposal_hash = ? AND status = 'rejected'", (t["id"], h))
        if prev:
            tool_msg("LỖI: đề xuất này giống hệt đề xuất đã bị từ chối. Hãy điều chỉnh theo góp ý hoặc gọi ask_owner.")
            return "continue", None
        aid = "A" + uuid.uuid4().hex[:7].upper()
        title = tool.summary(args) if tool.summary else name
        db.insert("approvals", {"id": aid, "task_id": t["id"], "agent_id": t["agent_id"], "dept_code": t["dept_code"], "level": tool.level,
                                "action_type": name, "title": title, "summary": _preview(name, args), "reasoning": _reasoning(t),
                                "proposed_payload": args, "proposal_hash": h, "tool_call_id": c["id"], "created_at": clock.now()})
        save(t["id"], status="waiting_approval", blocked_since=clock.now())
        t = refresh_health(t["id"])
        emit(t, "approval.requested", f"Cần duyệt (L{tool.level}): {title}", {"approval_id": aid, "level": tool.level})
        return "approval", {"tool_call_id": c["id"], "name": name, "approval_id": aid}
    out = _execute(t, tool, args, res, h)
    tool_msg(out)
    return "continue", None


def _execute(t, tool, args, res=None, h=None) -> dict:
    try:
        out = tool.handler({"task": t}, args) or {}
    except Exception as e:  # lỗi tool → trả lỗi cho model
        _record(t, tool.name, tool.level, args, str(e), "error", res, h)
        return {"error": f"LỖI tool {tool.name}: {e}"}
    art = out.pop("_artifact", None)
    if art:
        cur = task(t["id"])["result"] or {}
        cur.update(art)
        save(t["id"], result=cur)
    _record(t, tool.name, tool.level, args, json.dumps(out, ensure_ascii=False)[:300], "ok", res, h, out)
    if tool.level == 1:
        emit(t, "tool.called", f"Đã tự thực hiện (L1, chỉ thông báo): {tool.description.split('.')[0]}", {"tool": tool.name})
    return out


def _progress(t, args, g, tool_msg) -> str:
    try:
        idx = int(args.get("step_index"))
    except (TypeError, ValueError):
        tool_msg("LỖI: step_index phải là số nguyên.")
        return "continue"
    if not 0 <= idx < t["step_total"]:
        tool_msg(f"LỖI: step_index phải từ 0 đến {t['step_total'] - 1}.")
        return "continue"
    now = clock.now()
    db.ex("UPDATE task_steps SET completed_at = COALESCE(completed_at, ?) WHERE task_id = ? AND step_index <= ?", (now, t["id"], idx))
    db.ex("UPDATE task_steps SET started_at = COALESCE(started_at, ?) WHERE task_id = ? AND step_index = ?", (now, t["id"], idx + 1))
    nxt = idx + 1
    label = t["plan"][nxt]["label"] if nxt < t["step_total"] else t["plan"][-1]["label"]
    pct = min(99, max(t["progress_pct"], round(nxt / t["step_total"] * 100)))
    save(t["id"], step_index=nxt, progress_pct=pct, current_step_label=label)
    g["turns_since_progress"] = 0
    g["turns_step"] = 0
    t = refresh_health(t["id"])
    emit(t, "step.completed", str(args.get("message") or f"Xong bước {idx + 1}")[:200])
    tool_msg({"ok": True, "next_step": label if nxt < t["step_total"] else "gọi finish_task"})
    return "continue"


def _finish(t, summary: str):
    now = clock.now()
    result = task(t["id"])["result"] or {}
    result["summary"] = summary
    db.ex("UPDATE task_steps SET completed_at = COALESCE(completed_at, ?) WHERE task_id = ?", (now, t["id"]))
    save(t["id"], status="done", progress_pct=100, step_index=t["step_total"], completed_at=now, result=result, health="done",
         blocked_reason=None, blocked_detail=None, parked=0)
    t = task(t["id"])
    emit(t, "task.completed", f"Hoàn thành: {t['title']}", {"summary": summary})
    for hd in db.q("SELECT * FROM handoffs WHERE from_task_id = ? AND status IN ('pending','overdue')", (t["id"],)):
        db.update("handoffs", "id", hd["id"], {"status": "sent", "sent_at": now, "payload": result})
        emit(t, "handoff.sent", f"Bàn giao \"{hd['what']}\" cho {PB_NAME(hd['to_dept'])}", {"handoff_id": hd["id"]})
    audit("agent", t["agent_id"], "task.completed", "task", t["id"])


def _create_subtasks(parent: dict, subs: list) -> dict:
    if parent.get("parent_id"):
        return {"error": "LỖI: việc con không được tạo việc con (tối đa 2 cấp)."}
    if not subs or len(subs) > 8:
        return {"error": "LỖI: cần từ 1 đến 8 việc con."}
    keys = {s.get("key") for s in subs}
    for s in subs:
        k = PB.KINDS.get(s.get("kind"))
        if not k or k["dept"] != s.get("dept") or s.get("dept") == "cos":
            return {"error": f"LỖI: kind/dept không hợp lệ cho {s.get('key')}."}
        if any(d not in keys for d in s.get("depends_on") or []):
            return {"error": f"LỖI: {s.get('key')} phụ thuộc vào key không tồn tại."}
    # kiểm tra DAG
    graph = {s["key"]: list(s.get("depends_on") or []) for s in subs}
    state = {}

    def cyc(n):
        if state.get(n) == 1:
            return True
        if state.get(n) == 2:
            return False
        state[n] = 1
        r = any(cyc(m) for m in graph[n])
        state[n] = 2
        return r
    if any(cyc(n) for n in graph):
        return {"error": "LỖI: phụ thuộc tạo thành vòng. Hãy sửa depends_on."}
    project = parent.get("project_id") or parent["id"]
    save(parent["id"], project_id=project)
    now, created, ready, ids = clock.now(), [], {}, {}
    order = []
    while len(order) < len(subs):  # thứ tự topo
        for s in subs:
            if s["key"] not in order and all(d in order for d in s.get("depends_on") or []):
                order.append(s["key"])
    by_key = {s["key"]: s for s in subs}
    for key in order:
        s = by_key[key]
        start = max([ready[d] for d in s.get("depends_on") or []] or [now])
        due = start + PB.KINDS[s["kind"]]["sla"] * 60 * 1.15
        ready[key] = due
        child = create_task(s["kind"], s["title"], "agent", parent.get("description") or "", parent.get("input") or {}, project, parent["id"],
                            [ids[d] for d in s.get("depends_on") or []], due)
        ids[key] = child["id"]
        created.append({"key": key, "task_id": child["id"], "dept": s["dept"], "due": clock.fmt(due)})
        for d in s.get("depends_on") or []:
            src = by_key[d]
            db.insert("handoffs", {"id": "H" + uuid.uuid4().hex[:7].upper(), "project_id": project, "from_task_id": ids[d], "to_task_id": child["id"],
                                   "from_dept": src["dept"], "to_dept": s["dept"], "what": src.get("handoff_what") or f"Kết quả \"{src['title']}\"",
                                   "due_at": ready[d]})
    emit(parent, "task.assigned", "Đã giao: " + "; ".join(f"{PB_NAME(x['dept'])} (hạn {x['due']})" for x in created))
    return {"created": created}


def _children_summary(t) -> dict:
    kids = db.q("SELECT title, agent_id, status, result FROM tasks WHERE parent_id = ?", (t["id"],))
    return {"children": [{"title": k["title"], "agent": PB_NAME(k["agent_id"]), "status": k["status"],
                          "summary": (k["result"] or {}).get("summary")} for k in kids]}


def _preview(name: str, a: dict) -> str:
    if name in ("send_external_email",):
        to = a.get("to") if isinstance(a.get("to"), list) else [a.get("to")]
        return f"Gửi tới: {', '.join(map(str, to))}\nTiêu đề: {a.get('subject')}\nNội dung: {a.get('body')}"
    if name == "write_shared_sheet":
        rows = a.get("rows") or []
        lines = [" · ".join(f"{k}: {v}" for k, v in r.items()) for r in rows[:8]]
        more = f"\n… và {len(rows) - 8} dòng nữa" if len(rows) > 8 else ""
        return f"Sheet: {a.get('sheet')}\n" + "\n".join(lines) + more
    if name == "send_quote":
        return f"Gửi tới: {a.get('to')}\nGói: {a.get('plan')} · {a.get('users')} người dùng\nTổng: {a.get('total_million')} triệu VND\nGhi chú: {a.get('note') or ''}"
    return "\n".join(f"{k}: {v}" for k, v in a.items())


def _reasoning(t: dict) -> str:
    ev = db.q("SELECT message FROM task_events WHERE task_id = ? AND type = 'step.completed' ORDER BY id DESC LIMIT 3", (t["id"],))
    if not ev:
        return "Theo playbook của phòng ban."
    return "Căn cứ các bước đã làm: " + "; ".join(e["message"] for e in reversed(ev))


# ---------------------------------------------------------------- quyết định của người
def decide(approval_id: str, member: dict, decision: str, note: str = "", edited: dict | None = None) -> dict:
    a = db.one("SELECT * FROM approvals WHERE id = ?", (approval_id,))
    if not a or a["status"] != "pending":
        raise ValueError("Đề xuất không còn chờ duyệt")
    if decision == "rejected" and a["level"] >= 3 and not note.strip():
        raise ValueError("Từ chối L3 phải ghi lý do")
    t = task(a["task_id"])
    cp = t["checkpoint"] or {}
    messages = cp.get("messages") or []
    now = clock.now()
    who = member["name"]
    if decision in ("approved", "edited"):
        args = edited if (decision == "edited" and edited) else a["proposed_payload"]
        out = _execute(t, REGISTRY[a["action_type"]], args)
        messages.append({"role": "tool", "tool_call_id": a["tool_call_id"], "content": json.dumps(out, ensure_ascii=False)})
        db.update("approvals", "id", approval_id, {"status": decision, "decided_by": member["id"], "decision_note": note,
                                                   "edited_payload": edited if decision == "edited" else None, "decided_at": now})
        save(t["id"], status="queued", checkpoint={"messages": messages}, blocked_since=None)
        emit(task(t["id"]), "approval.resolved", f"{who} đã duyệt: {a['title']}", {"approval_id": approval_id, "decision": decision})
    else:
        rejects = t["rejects"] or {}
        rejects[a["action_type"]] = rejects.get(a["action_type"], 0) + 1
        messages.append({"role": "tool", "tool_call_id": a["tool_call_id"],
                         "content": f"TỪ CHỐI bởi {who}: {note or 'không ghi lý do'}. Hãy điều chỉnh đề xuất theo góp ý."})
        db.update("approvals", "id", approval_id, {"status": "rejected", "decided_by": member["id"], "decision_note": note, "decided_at": now})
        save(t["id"], rejects=rejects, checkpoint={"messages": messages})
        emit(task(t["id"]), "approval.resolved", f"{who} đã từ chối: {a['title']}" + (f" — {note}" if note else ""), {"approval_id": approval_id, "decision": "rejected"})
        if rejects[a["action_type"]] >= LIMITS["owner_rejects"]:
            block(task(t["id"]), "waiting_owner_input", f"Đề xuất \"{a['title']}\" đã bị từ chối {rejects[a['action_type']]} lần. Agent dừng, không đề xuất lại cho tới khi có chỉ dẫn mới.")
        else:
            save(t["id"], status="queued", blocked_since=None)
    audit("member", member["id"], f"approval.{decision}", "approval", approval_id, {"note": note})
    return db.one("SELECT * FROM approvals WHERE id = ?", (approval_id,))


def unblock(tid: str, member: dict, action: str, hint: str = "") -> dict:
    t = task(tid)
    if not t:
        raise ValueError("Không tìm thấy task")
    cp = t["checkpoint"] or {}
    messages, pending = cp.get("messages") or [], cp.get("pending")
    g = t["guard_state"] or {}
    if action == "nudge":
        deps = [task(d) for d in t["depends_on"]]
        for d in deps:
            if d and d["status"] != "done":
                emit(d, "task.escalated", f"{member['name']} nhắc: {PB_NAME(t['agent_id'])} đang chờ việc này để bắt đầu \"{t['title']}\"")
        return task(tid)
    if action == "cancel":
        save(tid, status="cancelled", blocked_reason=None, parked=0)
        emit(task(tid), "task.cancelled", f"{member['name']} đã huỷ: {t['title']}")
        for dep in db.q("SELECT * FROM tasks WHERE status IN ('queued','blocked')"):
            if tid in (dep["depends_on"] or []):
                block(dep, "waiting_owner_input", f"Việc phụ thuộc \"{t['title']}\" đã bị huỷ. Owner cần quyết định tiếp.")
        audit("member", member["id"], "task.cancel", "task", tid)
        return task(tid)
    if action in ("retry_with_hint", "raise_tier", "retry"):
        text = hint.strip() or "Hãy tiếp tục theo đúng plan, không lặp lại tool đã có kết quả."
        if pending and pending.get("name") == "ask_owner":
            messages.append({"role": "tool", "tool_call_id": pending["tool_call_id"], "content": json.dumps({"owner_answer": text}, ensure_ascii=False)})
        else:
            messages.append({"role": "user", "content": f"Chỉ dẫn từ {member['name']}: {text}"})
        g["turns_step"] = 0; g["turns_since_progress"] = 0; g["recent"] = []
        g["turn_limit"] = max(g.get("turn_limit", LIMITS["turns_per_task"]), g.get("turns_task", 0) + 10)
        fields = {"status": "queued", "blocked_reason": None, "blocked_detail": None, "blocked_since": None, "escalation_level": 0,
                  "checkpoint": {"messages": messages}, "guard_state": g, "owner_hint": text, "rejects": {}}
        if action == "raise_tier":
            fields["tier_override"] = "reasoning"
        save(tid, **fields)
        emit(task(tid), "task.unblocked", f"{member['name']} gỡ chặn" + (" và nâng model lên tier reasoning" if action == "raise_tier" else "") + f": \"{text[:80]}\"")
        audit("member", member["id"], f"task.{action}", "task", tid, {"hint": text})
        return task(tid)
    raise ValueError("Hành động không hợp lệ")


# ---------------------------------------------------------------- 1 API duy nhất được xử lý việc
import uuid as _uuid
INSTANCE_ID = _uuid.uuid4().hex


def claim_instance():
    db.set_setting("instance_id", INSTANCE_ID)


def is_owner_instance() -> bool:
    """API khởi động sau cùng giữ quyền. API cũ còn sót thấy mình mất quyền → tự tắt, không xử lý việc nữa."""
    cur = db.get_setting("instance_id")
    if cur and cur != INSTANCE_ID:
        print("[AI Office] Có API mới hơn đang chạy trên cùng dữ liệu → API này tự tắt.")
        os._exit(0)
    return True


def requeue_model_errors(reason: str = "Đã đổi cấu hình model") -> int:
    """Việc bị chặn vì lỗi gọi model (thiếu key, sai provider...) → cho chạy lại từ checkpoint với cấu hình mới."""
    n = 0
    for t in db.q("SELECT * FROM tasks WHERE status = 'blocked' AND blocked_reason = 'tool_error' "
                  "AND (blocked_detail LIKE 'Không gọi được model%' OR blocked_detail LIKE '%timed out%' OR blocked_detail LIKE '%Gemini%')"):
        save(t["id"], status="queued", blocked_reason=None, blocked_detail=None, blocked_since=None, escalation_level=0, parked=0)
        emit(task(t["id"]), "task.unblocked", f"{reason}: tự chạy lại \"{t['title']}\"")
        n += 1
    return n


# ---------------------------------------------------------------- sweeper
async def sweeper():
    while _running:
        try:
            is_owner_instance()
            _sweep()
        except Exception:
            log.exception("sweeper lỗi")
        await asyncio.sleep(1.0)


def _sweep():
    open_n = db.one("SELECT COUNT(*) AS n FROM tasks WHERE status IN ('queued','running','waiting_approval','blocked')")["n"]
    pending_acts = [a for a in (db.get_setting("acts", []) or []) if not a.get("released")]
    clock.set_running(not paused() and (open_n > 0 or bool(pending_acts and db.get_setting("auto_acts", False))))
    _release_acts()
    now = clock.now()
    for t in db.q("SELECT * FROM tasks WHERE status IN ('queued','running','waiting_approval','blocked')"):
        refresh_health(t["id"])
        t = task(t["id"])
        # gỡ chặn phụ thuộc
        if t["status"] == "blocked" and t["blocked_reason"] == "waiting_dependency":
            deps = [task(d) for d in t["depends_on"]]
            if all(d and d["status"] == "done" for d in deps):
                for hd in db.q("SELECT * FROM handoffs WHERE to_task_id = ? AND received_at IS NULL", (t["id"],)):
                    db.update("handoffs", "id", hd["id"], {"status": "received", "received_at": now})
                    emit(t, "handoff.received", f"{PB_NAME(t['agent_id'])} đã nhận bàn giao \"{hd['what']}\"", {"handoff_id": hd["id"]})
                save(t["id"], status="queued", blocked_reason=None, blocked_detail=None, blocked_since=None, escalation_level=0)
                continue
            if any(d and d["status"] == "cancelled" for d in deps):
                block(t, "waiting_owner_input", "Một việc phụ thuộc đã bị huỷ. Owner cần quyết định tiếp.")
                continue
        # leo thang
        if t["status"] == "blocked" and t["blocked_since"]:
            mins = (now - t["blocked_since"]) / 60
            target = 2 if mins >= ESCALATE_AFTER_MIN.get(t["blocked_reason"], 0) else 1
            if target > (t["escalation_level"] or 0):
                save(t["id"], escalation_level=target)
                emit(t, "task.escalated", f"Chuyển lên Owner: \"{t['title']}\" đã kẹt {int(mins)} phút ({BLOCKED_LABEL[t['blocked_reason']]})")
        # không có tiến độ (agent không chạy nhưng task vẫn 'running')
        if t["status"] == "running" and not t["parked"] and t["agent_id"] not in _active:
            step = (t["plan"] or [{}])[min(t["step_index"], max(t["step_total"] - 1, 0))]
            if now - (t["last_event_at"] or now) > 2 * (step.get("expected_minutes") or 10) * 60:
                block(t, "stalled", f"Bước \"{t['current_step_label']}\" không có tiến độ quá 2 lần thời gian dự kiến.")
    # đánh thức Chief of Staff khi việc con xong
    for p in db.q("SELECT * FROM tasks WHERE parked = 1 AND status = 'running'"):
        kids = db.q("SELECT status FROM tasks WHERE parent_id = ?", (p["id"],))
        if kids and all(k["status"] in ("done", "cancelled") for k in kids):
            cp = p["checkpoint"] or {}
            msgs = cp.get("messages") or []
            pend = cp.get("pending") or {}
            msgs.append({"role": "tool", "tool_call_id": pend.get("tool_call_id"), "content": json.dumps(_children_summary(p), ensure_ascii=False)})
            save(p["id"], parked=0, status="queued", checkpoint={"messages": msgs})
        else:
            kp = db.q("SELECT status, progress_pct FROM tasks WHERE parent_id = ?", (p["id"],))
            avg = sum(100 if k["status"] in ("done", "cancelled") else k["progress_pct"] for k in kp) / max(len(kp), 1)
            pct = round(50 + avg * 0.45)
            if pct > p["progress_pct"]:
                save(p["id"], progress_pct=min(pct, 95))
    # bàn giao quá hạn
    for hd in db.q("SELECT * FROM handoffs WHERE status = 'pending' AND due_at < ?", (now,)):
        db.update("handoffs", "id", hd["id"], {"status": "overdue"})
        src = task(hd["from_task_id"])
        if src:
            emit(src, "handoff.overdue", f"Bàn giao \"{hd['what']}\" cho {PB_NAME(hd['to_dept'])} đã quá hạn {clock.fmt(hd['due_at'])}")
    # approval hết hạn
    for a in db.q("SELECT * FROM approvals WHERE status = 'pending' AND created_at < ?", (now - APPROVAL_EXPIRE_MIN * 60,)):
        db.update("approvals", "id", a["id"], {"status": "expired", "decided_at": now})
        block(task(a["task_id"]), "waiting_owner_input", f"Đề xuất \"{a['title']}\" hết hạn duyệt sau 72 giờ.")


def stop():
    global _running
    _running = False


# ---------------------------------------------------------------- kịch bản theo màn
def _release_acts():
    if paused() or not db.get_setting("auto_acts", False):
        return
    acts = db.get_setting("acts", []) or []
    now = clock.now()
    changed = False
    for a in acts:
        if not a.get("released") and now >= a["at"]:
            from . import seed  # tránh import vòng
            seed.release_act(a)
            a["released"] = True
            changed = True
            break  # mỗi giây chỉ thả 1 màn để dễ theo dõi
    if changed:
        db.set_setting("acts", acts)
