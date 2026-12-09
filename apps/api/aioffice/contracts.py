"""Giá trị dùng chung — khớp docs/contracts.md (bản gốc trong skill ai-office-workflow)."""

TASK_STATUS = ("queued", "planning", "running", "waiting_approval", "blocked", "done", "failed", "cancelled")
OPEN_STATUS = ("queued", "planning", "running", "waiting_approval", "blocked")
BLOCKED_REASONS = ("waiting_dependency", "waiting_owner_input", "loop_detected", "tool_error", "budget_exceeded", "stalled")
HEALTH = ("on_track", "at_risk", "overdue", "done")
ROLES = ("owner", "dept_head", "dept_member", "auditor")

DEPARTMENTS = {
    "cos": "Điều phối",
    "ops": "Vận hành & Báo cáo",
    "hr": "Nhân sự",
    "finance": "Tài chính",
    "sales": "Kinh doanh",
    "admin": "Hành chính",
}

BLOCKED_LABEL = {
    "waiting_dependency": "Chờ phòng ban khác",
    "waiting_owner_input": "Cần Owner bổ sung",
    "loop_detected": "Agent lặp lại",
    "tool_error": "Lỗi kết nối / model",
    "budget_exceeded": "Vượt ngân sách",
    "stalled": "Không có tiến độ",
}

# Leo thang: phút (thời gian mô phỏng) trước khi lên cấp tiếp theo
ESCALATE_AFTER_MIN = {
    "waiting_dependency": 120,
    "waiting_owner_input": 0,
    "loop_detected": 0,
    "tool_error": 30,
    "budget_exceeded": 0,
    "stalled": 30,
}

# Loop guard — contracts mục 7
LIMITS = {
    "turns_per_task": 25,
    "turns_per_step": 8,
    "same_call_repeat": 3,
    "same_call_window": 10,
    "turns_without_progress": 6,
    "task_max_tokens": 300_000,
    "tool_retries": 3,
    "owner_rejects": 2,
    "handoff_bounces": 2,
    "max_subtask_depth": 1,
    "max_requeue": 5,
}

APPROVAL_EXPIRE_MIN = 72 * 60
