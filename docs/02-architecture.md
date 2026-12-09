Status: IN_REVIEW
Approved-by: | Approved-at:
Version: 1 (Demo-lite — gộp Stage 2–4 theo quyết định của Owner ngày 09/12)

# AI Office — Kiến trúc bản Demo-lite

## 1. Mục tiêu bản demo
Một app chạy trên máy Owner (Windows) bằng 1 lệnh, để vào quản lý và quay video:
đăng nhập theo vai trò → giao việc → xem agent chạy realtime → duyệt → gỡ chặn.
Agent chạy ở 2 chế độ: **Mô phỏng** (không gọi model, ổn định khi quay) và **Model thật** (Groq gói free).

## 2. Sơ đồ

```
Trình duyệt (Next.js, :3000)
   │  REST (Bearer token)        ▲ SSE /api/stream (đã lọc theo phòng ban)
   ▼                             │
API Python (Starlette + uvicorn, :8000) ── aioffice/api.py, rbac.py
   │
   ├── runtime.worker()   lấy task 'queued', mỗi agent chạy 1 task một lúc
   │      └── vòng lặp tool use: router.chat → policy → tool → report_progress → …
   │             ├── L0/L1: thực thi ngay (L1 có thông báo)
   │             └── L2/L3: tạo approval, lưu checkpoint, dừng → người duyệt → chạy tiếp
   ├── runtime.sweeper()  1 giây/lần: health, leo thang, gỡ phụ thuộc, bàn giao quá hạn, đánh thức CoS
   ├── llm.Router          tier → provider/model (config/models.json), throttle, retry, fallback
   │      ├── SimLLM       kịch bản cố định theo loại task (chạy đúng runtime thật)
   │      └── Groq         API kiểu OpenAI, tool calling
   └── SQLite (apps/api/data/aioffice.db)
```

## 3. Thành phần

| File | Vai trò |
|---|---|
| `aioffice/contracts.py` | Enum, giới hạn loop guard, leo thang — khớp `docs/contracts.md` |
| `aioffice/clock.py` | Đồng hồ mô phỏng: 1 giây thật = N phút (mặc định 1 phút) để thấy deadline/trễ hạn trong vài phút |
| `aioffice/db.py` | Schema SQLite + helper |
| `aioffice/demo_data.py` | Dữ liệu giả lập: số liệu tuần, JD, 12 CV (1 CV chứa prompt injection), 10 hoá đơn (2 lệch), bảng giá, yêu cầu khách |
| `aioffice/playbooks.py` | Loại task (kind) → phòng ban, SLA, các bước + expected_minutes, hướng dẫn, system prompt |
| `aioffice/tools.py` | Tool registry có level duyệt; hành động ra ngoài chỉ ghi vào Outbox/Shared sheet |
| `aioffice/llm.py` | Router, Groq client, SimLLM + kịch bản |
| `aioffice/runtime.py` | Worker, vòng lặp agent, policy, loop guard, handoff, decide/unblock, sweeper |
| `aioffice/rbac.py` | Token, phạm vi phòng ban, quyền duyệt/gỡ chặn/giao việc |
| `aioffice/api.py` | REST + SSE |
| `apps/web` | Next.js (App Router, JavaScript): Login, Tổng quan, Timeline, Blockers, Phối hợp, Chờ duyệt, Task detail, Cài đặt |

## 4. Luồng chính
1. Owner gõ lệnh → `cos_plan` task cho Chief of Staff.
2. CoS gọi `create_subtasks` → tạo task con có `depends_on`, deadline lùi theo SLA (+15% buffer), bản ghi `handoffs`.
3. Task con có phụ thuộc chưa xong → `blocked: waiting_dependency`. Sweeper gỡ khi phụ thuộc xong, đánh dấu handoff `received`.
4. Agent gọi tool L2 (vd gửi email) → approval `pending`, task `waiting_approval`. Người có quyền duyệt → runtime thực thi tool, nối kết quả vào checkpoint, task chạy tiếp.
5. CoS gọi `wait_for_subtasks` → `parked`; sweeper đánh thức khi mọi việc con xong → CoS tổng hợp và kết thúc.

## 5. Phân quyền
- Vai trò: owner, dept_head, auditor (dept_member có sẵn trong schema).
- Lớp 1 — API: mọi route kiểm tra phạm vi; đối tượng ngoài phạm vi trả 404. L3 chỉ owner; L2 cần uỷ quyền còn hạn.
- Lớp 2 — SSE: event có `dept_code`, lọc trước khi gửi.
- Task phòng khác có bàn giao với phòng mình: chỉ trả tóm tắt (tiêu đề, phòng ban, trạng thái, health, hạn, %).
- **Khác bản đầy đủ:** chưa có Postgres RLS (lớp DB). Bổ sung khi chuyển sang Postgres ở bản public.
- Đăng nhập demo = chọn người dùng, không mật khẩu. **Không dùng cho bản public.**

## 6. Loop guard (đã cài)
25 lượt/task, 8 lượt/bước, lặp cùng tool + tham số 3 lần trong 10 lượt, 6 lượt không tiến độ, trần 300k token/task,
chặn đề xuất y hệt đề xuất đã bị từ chối, từ chối 2 lần → dừng chờ Owner, việc con không được tạo việc con, kiểm tra vòng phụ thuộc (DAG).
Gỡ chặn: Thử lại kèm gợi ý (cộng thêm 10 lượt) · Nâng model lên tier reasoning · Huỷ.

## 7. Model
- Tier: reasoning / standard / fast. Cấu hình ở `config/models.json`.
- Groq free: throttle 2,5 giây giữa các lượt gọi; lỗi 429 → chờ theo `retry-after` (tối đa 20 giây), thử 3 lần, rồi chuyển model fallback; hết cách → task `blocked: tool_error`.
- Gói free có giới hạn theo ngày và có thể thay đổi; kiểm tra tại console.groq.com. Mỗi task tốn khoảng 10–20 lượt gọi model.

## 8. Những gì demo KHÁC với kiến trúc đầy đủ (skill ai-office-architecture)

| Hạng mục | Đầy đủ | Demo-lite | Khi nào nâng cấp |
|---|---|---|---|
| Web framework API | FastAPI | Starlette (FastAPI chạy trên Starlette) | Khi cần OpenAPI docs |
| DB | PostgreSQL + RLS | SQLite, chặn quyền ở API + SSE | Trước khi public |
| Queue | Redis | Worker asyncio trong cùng process | Khi chạy nhiều máy |
| Frontend | TypeScript + Tailwind + shadcn | JavaScript + CSS thuần | Khi team code cùng |
| Tool chạy code | Sandbox Python | Tool tính toán cố định (an toàn hơn cho demo) | Khi cần phân tích tự do |
| Email/Sheet | Gmail/Sheets thật qua OAuth | Outbox/Shared sheet mô phỏng | Stage 8 |
| Đăng nhập | OAuth/Email | Chọn vai trò | Trước khi public |

## 9. Đã kiểm thử (tự động, chế độ Mô phỏng)
- Kịch bản cả ngày: 8 task, 3 phòng ban phối hợp qua 2 bàn giao, critical path đúng.
- Loop guard dừng Sales Agent ở lần lặp thứ 3; gỡ chặn kèm gợi ý → hoàn thành.
- Từ chối báo giá 2 lần → agent dừng, không đề xuất lại.
- Lệnh mơ hồ → Chief of Staff hỏi lại Owner; trả lời → chạy đúng phòng ban.
- Trưởng phòng HR: chỉ thấy task HR, task phòng khác có bàn giao chỉ hiện tóm tắt, gọi task Tài chính → 404, SSE chỉ nhận event HR, duyệt L2 của HR được (đã uỷ quyền).
- Trưởng phòng Tài chính duyệt báo giá của Sales → 404. Auditor giao việc → 403.
- Chuyển sang Model thật khi chưa có key → báo lỗi rõ ràng.
- Chưa kiểm thử với Groq thật (môi trường build không có mạng) — Owner chạy thử trên máy.
