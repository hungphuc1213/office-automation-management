---
name: ai-office-workflow
description: Điều phối chuỗi skill xây dựng AI Office (hệ thống multi-agent quản lý phòng ban, 1 người quản lý duyệt mọi quyết định). Cho biết dự án đang ở stage nào, bước kế tiếp, file còn thiếu, cổng duyệt và điểm không nhất quán giữa các file. Dùng khi bắt đầu dự án AI Office, hỏi tiến độ, thứ tự skill, hoặc "làm gì tiếp". Không tự build.
---

# AI Office — Workflow điều phối

Skill này là "bản đồ" của dự án. Nó KHÔNG viết spec, không viết code. Nó đọc trạng thái repo, nói cho người quản lý (owner) biết đang ở đâu và gọi skill nào tiếp theo.

Nguyên tắc tối thượng: **người quản lý là người duyệt duy nhất**. Không stage nào được bắt đầu khi stage trước chưa có `Status: APPROVED`.

## Chuỗi stage (thứ tự bắt buộc)

| # | Skill | Output chính | Cổng duyệt (Gate) |
|---|---|---|---|
| 1 | `ai-office-product-spec` | `docs/01-prd.md` | G1: duyệt phạm vi, phòng ban MVP, ma trận duyệt |
| 2 | `ai-office-architecture` | `docs/02-architecture.md`, `db/schema.sql`, `docs/api-contract.md` | G2: duyệt schema, state machine, event model |
| 3 | `ai-office-ui-design` | `docs/03-ui-spec.md`, design tokens, prototype | G3: duyệt màn hình Control Tower / Agent Board / Approval Inbox |
| 4 | `ai-office-agent-core` | `apps/worker/` runtime + test | G4: demo 1 task giả chạy hết state machine, có progress realtime |
| 5 | `ai-office-department-agent` (lặp cho từng phòng ban) | `agents/<dept>/playbook.md`, tools, eval set | G5.<dept>: eval đạt ngưỡng + duyệt playbook |
| 6 | `ai-office-orchestrator` | Chief of Staff agent | G6: 1 lệnh → nhiều agent chạy, có dependency |
| 7 | `ai-office-safety-eval` | `docs/07-safety-report.md`, test suite | G7: không còn lỗi mức Critical/High |
| 8 | `ai-office-launch` | deploy, monitoring, demo org | G8: go-live checklist ký duyệt |

Thứ tự phòng ban ở Stage 5 khuyến nghị: Ops/Report (chỉ đọc, rủi ro thấp) → HR → Finance → Sales → Admin.

## Cách kiểm tra trạng thái

1. Đọc header mỗi file output. Mỗi file phải có khối:
   ```
   Status: DRAFT | IN_REVIEW | APPROVED
   Approved-by: <tên> | Approved-at: <YYYY-MM-DD>
   Version: <n>
   ```
2. Stage hiện tại = stage nhỏ nhất chưa APPROVED.
3. Liệt kê file còn thiếu so với bảng trên.
4. Chạy kiểm tra nhất quán (dưới).
5. Trả lời theo mẫu:

```
📍 Stage hiện tại: <#> <tên>
✅ Đã duyệt: ...
⏳ Đang chờ duyệt: ... (Gate nào, cần owner quyết điều gì)
❌ Còn thiếu: ...
⚠️ Không nhất quán: ...
➡️ Bước tiếp: gọi skill <tên> với input <...>
```

## Kiểm tra nhất quán giữa các file

- Phòng ban trong PRD = phòng ban trong bảng `departments` seed = agent folder trong `agents/`.
- Mọi `action_type` trong ma trận duyệt của PRD phải có trong `references/contracts.md` (bảng approval level) và trong policy code.
- Task status / event type dùng trong UI spec phải khớp đúng enum trong schema (xem `references/contracts.md`).
- Mỗi tool trong playbook agent phải có trong tool registry và có level duyệt.
- Mọi màn hình UI phải có endpoint API tương ứng trong `api-contract.md`.
- (v2) Mọi bảng có dữ liệu phòng ban đều có RLS; mọi event có `department_code`; ma trận quyền trong PRD khớp contracts mục 6.
- (v2) Mọi `blocked_reason` dùng trong code/UI nằm trong contracts mục 2; mọi giới hạn loop guard trong code khớp contracts mục 7 (hoặc ghi rõ lý do khác).
- (v2) Playbook có `expected_minutes` cho từng bước và `sla_minutes` cho loại task, để tính ETA/health.
- (v2) Agent khai báo tier, không có tên model hard-code ngoài `config/models.yaml`.

## Quy tắc

- Không tự đổi Status sang APPROVED. Chỉ owner nói "duyệt" mới được ghi.
- Khi owner sửa một file đã APPROVED → file về DRAFT, các stage phía sau phụ thuộc vào nó bị đánh dấu "cần rà lại".
- Hợp đồng chung (state machine, event schema, approval level) nằm ở `references/contracts.md`. Mọi skill khác phải tuân theo; nếu cần đổi, đổi ở đây trước và báo owner.
