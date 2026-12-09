# AI Office — Hợp đồng chung (Contracts) · v2

Mọi skill, schema, API, UI phải dùng đúng các giá trị dưới đây. Đổi ở đây trước, rồi mới đổi nơi khác.
v2 bổ sung: thời gian & deadline, lý do bị chặn, bàn giao (handoff), phân quyền theo phòng ban, chống lặp vô hạn, model tier.

## 1. Task state machine

```
queued ──► planning ──► running ──► done
                          │  ▲
                          ▼  │ (approved / edited)
                   waiting_approval ──► running (rejected → agent sửa đề xuất)
                          │
running ──► blocked (blocked_reason bắt buộc) ──► running (khi gỡ chặn)
running ──► failed (lỗi sau N lần retry) ──► queued (owner bấm Retry)
bất kỳ ──► cancelled (owner huỷ)
```

Enum `task_status`: `queued | planning | running | waiting_approval | blocked | done | failed | cancelled`

Quy tắc:
- Chỉ agent đang được giao (`assigned_agent_id`) được chuyển trạng thái task, trừ owner.
- `waiting_approval` luôn đi kèm đúng 1 bản ghi `approvals` ở trạng thái `pending`.
- `blocked` luôn có `blocked_reason` + `blocked_since` + `blocked_detail` (tiếng Việt, người thường đọc hiểu).
- Mỗi lần chuyển trạng thái → ghi 1 `task_events` + 1 `audit_logs`.

## 2. Lý do bị chặn (blocked_reason)

| Giá trị | Nghĩa | Ai gỡ | Leo thang sau |
|---|---|---|---|
| `waiting_dependency` | Chờ task của phòng ban khác (handoff chưa tới) | Chief of Staff nhắc phòng ban kia | 2h → báo owner |
| `waiting_owner_input` | Thiếu thông tin chỉ owner có, hoặc owner đã từ chối 2 lần | Owner | ngay |
| `loop_detected` | Loop guard dừng agent (mục 7) | Owner: Thử lại kèm gợi ý / Giao lại / Huỷ | ngay |
| `tool_error` | Lỗi kết nối/tool sau khi hết retry hoặc circuit breaker mở | Hệ thống tự thử lại, sau đó owner | 30 phút |
| `budget_exceeded` | Vượt ngân sách token/chi phí task, agent hoặc org | Owner nâng ngân sách hoặc huỷ | ngay |
| `stalled` | Sweeper phát hiện không có tiến độ quá 2× thời gian trung bình của bước | Chief of Staff kiểm tra, sau đó owner | 30 phút |

`waiting_approval` là một **status** riêng, không phải blocked_reason, nhưng màn hình Blockers hiển thị chung.

## 3. Thời gian, deadline, sức khoẻ (health)

Trường bắt buộc trên task: `due_at`, `sla_minutes` (chuẩn theo loại task, từ playbook), `started_at`, `completed_at`.
Trường bắt buộc trên từng bước (`task_steps`): `started_at`, `completed_at`, `duration_ms`.

Dự báo giờ xong (ETA):
```
nếu progress_pct >= 5:  eta = started_at + elapsed * 100 / progress_pct
ngược lại:              eta = now + trung bình thời lượng loại task (lịch sử), không có lịch sử thì sla_minutes
```

Enum `task_health`: `on_track | at_risk | overdue | done`
- `overdue`: now > due_at và chưa xong.
- `at_risk`: eta > due_at, hoặc task bị `blocked` quá 25% thời gian còn lại.
- `on_track`: còn lại.
Health được tính lại mỗi khi có event tiến độ và mỗi 5 phút bởi sweeper.

## 4. Agent status

Enum `agent_status`: `idle | working | waiting_approval | blocked | paused | error`

## 5. Progress event schema

```json
{
  "id": 10231, "org_id": "uuid", "department_code": "hr",
  "task_id": "uuid", "agent_id": "uuid",
  "type": "step.completed",
  "step_index": 3, "step_total": 6, "progress_pct": 50,
  "health": "on_track", "eta": "2026-12-09T11:40:00+07:00",
  "message": "Đã chấm điểm 42/120 CV theo JD Kế toán",
  "payload": {}, "created_at": "2026-12-09T09:15:02+07:00"
}
```
`department_code` bắt buộc: dùng để lọc SSE theo quyền (mục 6).

Enum `event_type`:
`task.created | task.assigned | task.planned | step.started | step.progress | step.completed | tool.called | approval.requested | approval.resolved | task.blocked | task.unblocked | task.at_risk | task.overdue | task.loop_detected | task.escalated | handoff.sent | handoff.received | handoff.overdue | task.completed | task.failed | task.cancelled | agent.status_changed`

- `message` tiếng Việt, ngắn, có con số cụ thể.
- `task.planned` có `payload.steps = [{index, label, expected_minutes}]`.
- `progress_pct` không giảm trong một task (trừ khi Retry hoặc owner từ chối làm agent quay lại bước trước).

## 6. Phân quyền (RBAC)

| Vai trò | Phạm vi thấy | Hành động |
|---|---|---|
| `owner` | Toàn bộ | Mọi việc. **Người duy nhất duyệt L3.** Có thể uỷ quyền duyệt L2 cho trưởng phòng, theo từng phòng ban, có thời hạn |
| `dept_head` | Task, agent, approval, event, chi phí của phòng ban mình (`member_departments`) | Giao việc cho agent phòng mình, gỡ chặn `waiting_dependency`, duyệt L2 **chỉ khi owner đã uỷ quyền** |
| `dept_member` | Như dept_head nhưng chỉ đọc | Không |
| `auditor` | Toàn bộ, chỉ đọc, gồm audit log | Không |

Quy tắc liên phòng ban:
- Trưởng phòng thấy task của phòng khác **chỉ khi** task đó có handoff/dependency trực tiếp với phòng mình, và chỉ ở dạng **tóm tắt**: tiêu đề, phòng ban, status, health, due_at. Không thấy payload, kết quả, tool call, chi phí.
- Thực thi ở 3 lớp, thiếu một lớp là lỗi Critical: (1) Postgres RLS, (2) dependency của FastAPI, (3) bộ lọc SSE theo `department_code` trước khi gửi từng event.
- Agent không bị ảnh hưởng bởi RBAC của người, nhưng agent chỉ đọc được dữ liệu phòng mình + payload handoff được giao.

## 7. Chống lặp vô hạn (Loop guard) — giới hạn mặc định

| Lớp | Giới hạn | Khi chạm |
|---|---|---|
| Lượt model / task | 25 | blocked `loop_detected` |
| Lượt model / bước | 8 | blocked `loop_detected` |
| Lặp tool cùng tham số | cùng hash(tool + input chuẩn hoá) ≥ 3 lần trong 10 lượt | blocked `loop_detected` |
| Không có tiến độ | 6 lượt liên tiếp không gọi `report_progress` | blocked `loop_detected` |
| Thời gian thực / task | 2 × sla_minutes (tối đa 60 phút chạy liên tục) | blocked `stalled` |
| Token / task | 300k (cấu hình theo loại task) | blocked `budget_exceeded` |
| Retry tool lỗi | 3 lần, backoff 2s/8s/30s | `tool_error` |
| Circuit breaker / tool / org | 5 lỗi trong 10 phút → khoá tool 15 phút | `tool_error` cho task cần tool đó |
| Owner từ chối cùng action | 2 lần | blocked `waiting_owner_input`, agent không được đề xuất lại |
| Bàn giao qua lại (ping-pong) | cùng task bị chuyển giữa 2 agent ≥ 2 lần | `task.escalated` → owner |
| Độ sâu chia việc | Chief of Staff → phòng ban, tối đa 2 cấp; subtask không được tạo subtask | từ chối tạo |
| Vòng phụ thuộc | `depends_on` phải là DAG | từ chối lưu |
| Requeue job | tối đa 5 lần / task | `failed` |

Khi loop guard kích hoạt: ghi `task.loop_detected` với `payload.guard`, `payload.evidence` (vd 3 tool call lặp), đưa vào Blockers, không thử lại tự động.

## 8. Approval levels

| Level | Tên | Ý nghĩa | Ví dụ action_type |
|---|---|---|---|
| L0 | Auto | Tự làm, chỉ log | `read_email`, `read_sheet`, `draft_internal`, `generate_report` |
| L1 | Notify | Tự làm, báo trong feed | `update_internal_tracker`, `create_internal_calendar_hold` |
| L2 | Approve | Duyệt trước khi thực thi. Owner, hoặc trưởng phòng được uỷ quyền | `send_external_email`, `send_calendar_invite_external`, `write_shared_sheet`, `send_quote` |
| L3 | Approve + lý do | Chỉ owner, duyệt từng cái, từ chối phải ghi lý do | `payment_request`, `reject_candidate`, `delete_data`, `change_policy` |

- Action chưa khai báo = **L3**. Không agent nào tự hạ level.
- **Quy tắc tự duyệt** (`auto_approval_rules`) chỉ owner tạo, chỉ cho L2, có điều kiện + hạn dùng, mọi lần áp dụng ghi audit.
- Duyệt hàng loạt: chỉ L2 cùng `action_type` và cùng mẫu.
- Hàng chờ sắp xếp theo `impact_score` = số task đang bị chặn bởi approval đó × mức gấp deadline.
- Approval quá 72h → `expired`, task `blocked` `waiting_owner_input`.

## 9. Model tier (chi tiết: `ai-office-agent-core/references/model-routing.md`)

| Tier | Dùng cho | Mặc định |
|---|---|---|
| `reasoning` | Chief of Staff lập kế hoạch, chia việc, xử lý xung đột | Claude Opus |
| `standard` | Agent phòng ban chạy tool use | Claude Sonnet |
| `fast` | Phân loại, trích xuất, tóm tắt, viết message tiến độ | Claude Haiku |
| `verifier` | Kiểm tra chéo đầu ra trước khi đưa owner duyệt | model khác với model tạo ra đầu ra |

Agent khai báo **tier**, không khai báo tên model. Tên model nằm trong cấu hình routing.

## 10. Phòng ban chuẩn

| code | Tên | Agent |
|---|---|---|
| `cos` | Điều phối | Chief of Staff |
| `ops` | Vận hành & Báo cáo | Ops Agent |
| `hr` | Nhân sự | HR Agent |
| `finance` | Tài chính | Finance Agent |
| `sales` | Kinh doanh | Sales Agent |
| `admin` | Hành chính | Admin Agent |

## 11. Cấu trúc repo

```
ai-office/
  apps/web/        # Next.js (App Router, TypeScript, Tailwind, shadcn/ui)
  apps/api/        # FastAPI (REST + SSE)
  apps/worker/     # Agent runtime + sweeper
  agents/<dept>/   # playbook.md, tools.yaml, evals/
  config/models.yaml
  db/              # schema.sql, migrations, seed_demo.sql
  docs/            # 01-prd.md ... 07-safety-report.md
```

Dữ liệu: dự án dùng **100% dữ liệu giả lập** (công ty ảo, CV giả, hoá đơn giả). Không nạp dữ liệu cá nhân thật vào demo.
