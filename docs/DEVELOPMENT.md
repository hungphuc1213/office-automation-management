# Ghi chú phát triển

## Tiến độ

| Stage | Nội dung | File | Trạng thái |
|---|---|---|---|
| 1 | Product spec (PRD) | `docs/01-prd.md` | APPROVED (v2: model miễn phí) |
| 2–4 | Demo-lite: kiến trúc + UI + agent runtime | `docs/02-architecture.md`, `apps/api`, `apps/web` | IN_REVIEW — app chạy được, chờ Owner duyệt |
| 5 | Department agents | `apps/api/aioffice/playbooks.py` | Có bản demo (5 phòng ban, kịch bản mô phỏng); chưa có bộ eval |
| 6 | Orchestrator | Chief of Staff | Có bản demo (chia việc, bàn giao, critical path) |
| 7 | Safety & eval | `docs/07-safety-report.md` | Chưa bắt đầu |
| 8 | Launch | `docs/08-golive-checklist.md` | Chưa bắt đầu |

## Cách làm việc với Claude
Cài 9 skill `ai-office-*` (file .skill) vào Claude. Hỏi "đang ở stage nào, làm gì tiếp" để skill `ai-office-workflow` trả lời. Hợp đồng chung (state machine, event, phân quyền, loop guard, model tier) có bản sao ở `docs/contracts.md`; khi hai bản khác nhau, bản trong skill `ai-office-workflow` là bản gốc.


## Stack bản đầy đủ (định hướng)
FastAPI · PostgreSQL · Redis · Google Workspace (xem `docs/02-architecture.md` mục 8).
