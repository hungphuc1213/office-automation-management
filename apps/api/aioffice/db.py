"""SQLite cho bản Demo-lite. Schema bám theo db/schema.sql (Postgres) nhưng rút gọn.

Khác bản Postgres: không có RLS. Phân quyền chặn ở API (rbac.py) và ở bộ lọc SSE.
"""
import json
import os
import sqlite3
import threading

DB_PATH = os.environ.get("AIOFFICE_DB", os.path.join(os.path.dirname(__file__), "..", "data", "aioffice-v2.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS departments (code TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS members (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, title TEXT, email TEXT, role TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS member_departments (
  member_id TEXT NOT NULL, dept_code TEXT NOT NULL, can_approve_l2 INTEGER NOT NULL DEFAULT 0,
  delegation_expires_at REAL, PRIMARY KEY (member_id, dept_code));
CREATE TABLE IF NOT EXISTS agents (
  id TEXT PRIMARY KEY, dept_code TEXT NOT NULL, name TEXT NOT NULL, short TEXT, color TEXT,
  tier TEXT NOT NULL DEFAULT 'standard', paused INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, dept_code TEXT NOT NULL, agent_id TEXT,
  kind TEXT NOT NULL, title TEXT NOT NULL, description TEXT, source TEXT NOT NULL, priority INTEGER DEFAULT 2,
  status TEXT NOT NULL DEFAULT 'queued', progress_pct INTEGER NOT NULL DEFAULT 0,
  step_index INTEGER NOT NULL DEFAULT 0, step_total INTEGER NOT NULL DEFAULT 0, current_step_label TEXT,
  plan TEXT, depends_on TEXT NOT NULL DEFAULT '[]', input TEXT NOT NULL DEFAULT '{}', result TEXT, error TEXT,
  due_at REAL, sla_minutes INTEGER, eta REAL, health TEXT NOT NULL DEFAULT 'on_track',
  blocked_reason TEXT, blocked_detail TEXT, blocked_since REAL, escalation_level INTEGER NOT NULL DEFAULT 0,
  guard_state TEXT NOT NULL DEFAULT '{}', checkpoint TEXT, parked INTEGER NOT NULL DEFAULT 0,
  rejects TEXT NOT NULL DEFAULT '{}', tokens_used INTEGER NOT NULL DEFAULT 0, requeue_count INTEGER NOT NULL DEFAULT 0,
  tier_override TEXT, owner_hint TEXT,
  created_at REAL NOT NULL, started_at REAL, completed_at REAL, last_event_at REAL);
CREATE TABLE IF NOT EXISTS task_steps (
  task_id TEXT NOT NULL, step_index INTEGER NOT NULL, label TEXT NOT NULL, expected_minutes INTEGER,
  started_at REAL, completed_at REAL, PRIMARY KEY (task_id, step_index));
CREATE TABLE IF NOT EXISTS task_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT, agent_id TEXT, dept_code TEXT NOT NULL, type TEXT NOT NULL,
  step_index INTEGER, step_total INTEGER, progress_pct INTEGER, health TEXT, message TEXT NOT NULL,
  payload TEXT NOT NULL DEFAULT '{}', created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS approvals (
  id TEXT PRIMARY KEY, task_id TEXT NOT NULL, agent_id TEXT NOT NULL, dept_code TEXT NOT NULL, level INTEGER NOT NULL,
  action_type TEXT NOT NULL, title TEXT NOT NULL, summary TEXT NOT NULL, reasoning TEXT NOT NULL,
  proposed_payload TEXT NOT NULL, edited_payload TEXT, proposal_hash TEXT NOT NULL, tool_call_id TEXT,
  status TEXT NOT NULL DEFAULT 'pending', decided_by TEXT, decision_note TEXT, created_at REAL NOT NULL, decided_at REAL);
CREATE TABLE IF NOT EXISTS handoffs (
  id TEXT PRIMARY KEY, project_id TEXT, from_task_id TEXT NOT NULL, to_task_id TEXT NOT NULL,
  from_dept TEXT NOT NULL, to_dept TEXT NOT NULL, what TEXT NOT NULL, payload TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'pending', due_at REAL, sent_at REAL, received_at REAL, bounce_count INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS tool_calls (
  id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT, agent_id TEXT, tool_name TEXT NOT NULL, level INTEGER NOT NULL,
  input TEXT, output_summary TEXT, status TEXT NOT NULL, provider TEXT, model TEXT, call_hash TEXT, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS outbox (
  id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT, kind TEXT NOT NULL, to_addr TEXT, subject TEXT, body TEXT,
  created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS shared_sheets (
  id INTEGER PRIMARY KEY AUTOINCREMENT, sheet TEXT NOT NULL, row TEXT NOT NULL, task_id TEXT, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS audit_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, actor_type TEXT NOT NULL, actor_id TEXT, action TEXT NOT NULL,
  target_type TEXT, target_id TEXT, detail TEXT NOT NULL DEFAULT '{}', created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS ledger (
  id INTEGER PRIMARY KEY AUTOINCREMENT, account TEXT NOT NULL, category TEXT, amount REAL NOT NULL, note TEXT, ref TEXT,
  task_id TEXT, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS dashboards (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, dept_code TEXT NOT NULL, task_id TEXT, status TEXT NOT NULL,
  version INTEGER NOT NULL DEFAULT 1, headline TEXT, spec TEXT NOT NULL, params TEXT NOT NULL DEFAULT '{}', created_at REAL NOT NULL, published_at REAL);
CREATE TABLE IF NOT EXISTS reports (
  id TEXT PRIMARY KEY, task_id TEXT, dashboard_id TEXT, dept_code TEXT NOT NULL, kind TEXT, title TEXT NOT NULL, content TEXT NOT NULL, created_at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS ix_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS ix_events_task ON task_events(task_id, id);
CREATE INDEX IF NOT EXISTS ix_appr_status ON approvals(status);
"""

JSON_COLS = {"plan", "depends_on", "input", "result", "guard_state", "checkpoint", "rejects", "payload",
             "proposed_payload", "edited_payload", "row", "detail", "value", "output", "spec", "params", "content"}

_lock = threading.RLock()
_conn: sqlite3.Connection | None = None


def conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False, isolation_level=None)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
    return _conn


def _decode(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    d = dict(row)
    for k, v in d.items():
        if k in JSON_COLS and isinstance(v, str):
            try:
                d[k] = json.loads(v)
            except ValueError:
                pass
    return d


def _encode(v):
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return v


def q(sql: str, args: tuple | list = ()) -> list[dict]:
    with _lock:
        return [_decode(r) for r in conn().execute(sql, [_encode(a) for a in args]).fetchall()]


def one(sql: str, args: tuple | list = ()) -> dict | None:
    with _lock:
        return _decode(conn().execute(sql, [_encode(a) for a in args]).fetchone())


def ex(sql: str, args: tuple | list = ()) -> int:
    with _lock:
        cur = conn().execute(sql, [_encode(a) for a in args])
        return cur.lastrowid


def insert(table: str, data: dict) -> int:
    cols = ", ".join(data)
    marks = ", ".join("?" for _ in data)
    return ex(f"INSERT INTO {table} ({cols}) VALUES ({marks})", list(data.values()))


def update(table: str, key: str, key_val, data: dict):
    if not data:
        return
    sets = ", ".join(f"{k} = ?" for k in data)
    ex(f"UPDATE {table} SET {sets} WHERE {key} = ?", list(data.values()) + [key_val])


def init(reset: bool = False):
    with _lock:
        c = conn()
        if reset:
            for (name,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
                c.execute(f"DROP TABLE IF EXISTS {name}")
        c.executescript(SCHEMA)
        # nâng cấp DB của bản cũ: thêm cột mới nếu chưa có
        for table, col, typ in (("tool_calls", "output", "TEXT"), ("tool_calls", "step_index", "INTEGER"), ("task_steps", "role", "TEXT")):
            cols = [r[1] for r in c.execute(f"PRAGMA table_info({table})").fetchall()]
            if col not in cols:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")


def get_setting(key: str, default=None):
    r = one("SELECT value FROM settings WHERE key = ?", (key,))
    return default if r is None else r["value"]


def set_setting(key: str, value):
    ex("INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
       (key, json.dumps(value, ensure_ascii=False)))
