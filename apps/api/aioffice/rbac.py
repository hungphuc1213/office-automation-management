"""Phân quyền theo phòng ban (contracts mục 6).

Demo-lite dùng SQLite nên không có RLS: quyền được chặn ở 2 lớp — API (file này) và bộ lọc SSE.
Đăng nhập demo: chọn người dùng giả lập, không mật khẩu. KHÔNG dùng cách này cho bản public.
"""
import base64
import hashlib
import hmac
import os
import secrets

from . import db
from .clock import clock

ALL_DEPTS = ("cos", "ops", "hr", "finance", "sales", "admin")


def _secret() -> bytes:
    s = os.environ.get("AIOFFICE_SECRET") or db.get_setting("secret")
    if not s:
        s = secrets.token_hex(32)
        db.set_setting("secret", s)
    return s.encode()


def make_token(member_id: str) -> str:
    sig = hmac.new(_secret(), member_id.encode(), hashlib.sha256).hexdigest()[:32]
    return base64.urlsafe_b64encode(f"{member_id}.{sig}".encode()).decode()


def member_from_token(token: str | None) -> dict | None:
    if not token:
        return None
    try:
        mid, sig = base64.urlsafe_b64decode(token.encode()).decode().rsplit(".", 1)
    except Exception:
        return None
    good = hmac.new(_secret(), mid.encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(sig, good):
        return None
    return db.one("SELECT * FROM members WHERE id = ?", (mid,))


def visible_depts(m: dict) -> set[str]:
    if m["role"] in ("owner", "auditor"):
        return set(ALL_DEPTS)
    return {r["dept_code"] for r in db.q("SELECT dept_code FROM member_departments WHERE member_id = ?", (m["id"],))}


def l2_depts(m: dict) -> set[str]:
    if m["role"] == "owner":
        return set(ALL_DEPTS)
    now = clock.now()
    return {r["dept_code"] for r in db.q("SELECT dept_code, delegation_expires_at FROM member_departments WHERE member_id = ? AND can_approve_l2 = 1", (m["id"],))
            if not r["delegation_expires_at"] or r["delegation_expires_at"] > now}


def can_see(m: dict, dept: str) -> bool:
    return dept in visible_depts(m)


def linked_task_ids(m: dict) -> set[str]:
    """Task phòng khác có bàn giao trực tiếp với phòng mình — chỉ được xem tóm tắt."""
    vis = visible_depts(m)
    ids = set()
    for h in db.q("SELECT from_task_id, to_task_id, from_dept, to_dept FROM handoffs"):
        if h["from_dept"] in vis or h["to_dept"] in vis:
            ids.update([h["from_task_id"], h["to_task_id"]])
    return ids


def can_approve(m: dict, approval: dict) -> bool:
    if m["role"] == "owner":
        return True
    if approval["level"] >= 3:
        return False
    return approval["dept_code"] in l2_depts(m)


def can_unblock(m: dict, t: dict, action: str) -> bool:
    if m["role"] == "owner":
        return True
    if m["role"] == "dept_head" and action == "nudge":
        return t["dept_code"] in visible_depts(m)
    return False


def can_create(m: dict, dept: str | None) -> bool:
    if m["role"] == "owner":
        return True
    return m["role"] == "dept_head" and dept is not None and dept != "cos" and dept in visible_depts(m)
