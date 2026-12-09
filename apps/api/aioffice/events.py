"""Ghi task_events + audit_logs và đẩy realtime cho các kết nối SSE (đã lọc theo quyền ở api.py)."""
import asyncio

from . import db
from .clock import clock

_subscribers: set[asyncio.Queue] = set()


def subscribe() -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=500)
    _subscribers.add(q)
    return q


def unsubscribe(q: asyncio.Queue):
    _subscribers.discard(q)


def publish(evt: dict):
    for q in list(_subscribers):
        try:
            q.put_nowait(evt)
        except asyncio.QueueFull:
            pass


def emit(task: dict | None, type_: str, message: str, payload: dict | None = None, dept: str | None = None) -> dict:
    now = clock.now()
    evt = {
        "task_id": task["id"] if task else None,
        "agent_id": task.get("agent_id") if task else None,
        "dept_code": dept or (task["dept_code"] if task else "cos"),
        "type": type_,
        "step_index": task.get("step_index") if task else None,
        "step_total": task.get("step_total") if task else None,
        "progress_pct": task.get("progress_pct") if task else None,
        "health": task.get("health") if task else None,
        "message": message,
        "payload": payload or {},
        "created_at": now,
    }
    evt["id"] = db.insert("task_events", evt)
    if task:
        db.update("tasks", "id", task["id"], {"last_event_at": now})
    publish(evt)
    return evt


def audit(actor_type: str, actor_id: str | None, action: str, target_type: str | None = None, target_id: str | None = None, detail: dict | None = None):
    db.insert("audit_logs", {"actor_type": actor_type, "actor_id": actor_id, "action": action, "target_type": target_type,
                             "target_id": target_id, "detail": detail or {}, "created_at": clock.now()})
