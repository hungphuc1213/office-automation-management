---
name: ai-office-architecture
description: Stage 2 của AI Office — thiết kế kiến trúc kỹ thuật từ PRD đã duyệt: DB schema multi-tenant Postgres, phân quyền theo phòng ban (RLS + API + SSE), API contract REST + SSE, task state machine, deadline/ETA/health, handoff giữa phòng ban, event model tiến độ realtime, hàng đợi job, sweeper, tích hợp MCP/Google Workspace. Dùng sau khi PRD APPROVED. Không viết UI, không viết logic agent.
---

# Stage 2 — Architecture

Input: `docs/01-prd.md` (APPROVED). Nếu chưa APPROVED → dừng, báo owner.

Output:
- `docs/02-architecture.md` (sơ đồ, quyết định, trade-off)
- `db/schema.sql` (bắt đầu từ `references/schema.sql`, điều chỉnh theo PRD)
- `docs/api-contract.md` (theo `references/api-contract.md`)

## Stack cố định
Next.js (web) · FastAPI (api) · Python worker (agent runtime) · PostgreSQL · Redis (queue + pub/sub) · Claude API (tool use) · Google Workspace qua OAuth/MCP. Deploy: Vercel (web), Railway/Render (api, worker, Postgres, Redis).

## Quy trình

1. Đọc PRD, liệt kê thực thể (entity) và hành động.
2. Viết schema: mọi bảng nghiệp vụ có `org_id`; bật Row-Level Security theo `org_id`. Enum phải khớp `ai-office-workflow/references/contracts.md`.
3. Thiết kế luồng realtime cho tiến độ:
   ```
   worker ghi task_events (Postgres) ─► publish Redis channel org:{org_id}
   api /orgs/{id}/stream (SSE) subscribe channel ─► web EventSource
   web: mất kết nối → reconnect với Last-Event-ID, api trả lại event thiếu từ DB
   ```
4. Thiết kế hàng đợi: Redis queue (RQ/Arq/Celery — chọn 1, ghi lý do). Mỗi task = 1 job; retry 3 lần exponential backoff; idempotency key cho mọi tool có tác động ngoài.
5. Thiết kế approval interrupt: agent gọi action L2/L3 → runtime KHÔNG thực thi, tạo `approvals` pending, chuyển task `waiting_approval`, lưu checkpoint hội thoại. Owner quyết → job resume từ checkpoint.
6. Bảo mật: token OAuth mã hoá (envelope encryption), secret ở env, scope Google tối thiểu, file upload quét MIME + giới hạn dung lượng.
7. API contract: liệt kê endpoint cho từng màn hình trong PRD mục 6.
8. **Phân quyền theo phòng ban (v2)**, theo contracts mục 6, đủ 3 lớp:
   - DB: RLS + hàm `app_visible_departments()` + view `linked_task_summaries` (xem `references/schema.sql`).
   - API: dependency `require_scope(department_id, action)`; approve kiểm tra L3 → chỉ owner, L2 → owner hoặc trưởng phòng có `can_approve_l2` còn hạn.
   - SSE: mỗi kết nối giữ danh sách `department_code` được phép; event không thuộc danh sách thì bỏ, kể cả event của Chief of Staff (chỉ owner/auditor nhận).
9. **Thời gian & phối hợp (v2)**: bảng `task_steps`, `handoffs`, trường health/eta/blocked_* trên tasks; sweeper 5 phút; endpoint Timeline, Blockers, Dependency (xem api-contract).
10. **Loop guard & model routing (v2)**: `guard_state`, `requeue_count`, `proposal_hash`, `call_hash`; `config/models.yaml` theo tier.
11. Ghi ADR (Architecture Decision Record) ngắn cho 3–5 quyết định lớn.
12. Trình owner duyệt (Gate G2).

## Checklist trước khi trình duyệt
- [ ] Mọi enum khớp contracts.md
- [ ] Mọi màn hình trong PRD có endpoint
- [ ] Có bảng lưu chi phí token theo agent/task
- [ ] Có chỉ mục cho truy vấn nóng: task theo agent+status, event theo task, approval pending theo org
- [ ] Có kế hoạch migration (Alembic)
- [ ] RLS bật trên mọi bảng có org_id/department; test: trưởng phòng HR không đọc được 1 dòng nào của Finance qua DB, API và SSE
- [ ] Trưởng phòng chỉ thấy task phòng khác qua `linked_task_summaries`
- [ ] Mọi task `blocked` có reason (CHECK constraint)