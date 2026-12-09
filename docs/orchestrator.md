---
name: ai-office-orchestrator
description: Stage 6 của AI Office — xây Chief of Staff agent điều phối nhiều phòng ban: nhận lệnh tự nhiên của owner, chia subtask có dependency và deadline, tạo handoff, tính critical path, cân bằng tải, phát hiện xung đột, leo thang, chống ping-pong, tổng hợp kết quả và bản tin sáng. Dùng khi viết hoặc sửa logic phân việc, subtask, dependency, morning brief của AI Office. Chỉ làm sau khi ít nhất 2 department agent đã qua gate.
---

# Stage 6 — Chief of Staff (Orchestrator)

Input: ≥ 2 department agent đã APPROVED. Output: agent `cos` + logic điều phối trong worker. Gate G6: 1 lệnh của owner → ≥ 2 agent chạy song song/tuần tự đúng dependency, UI thấy cây task.

## Năng lực

1. **Hiểu lệnh**: "Tuyển 1 kế toán tháng này, ngân sách 15 triệu" → mục tiêu, ràng buộc, deadline. Thiếu thông tin quan trọng → hỏi owner 1 câu (task `blocked` + message), không đoán.
2. **Chia việc**: tạo task cha (assigned = cos) + subtask, mỗi subtask có `department_id`, `assigned_agent_id`, `depends_on`. Emit `task.planned` cho task cha với steps = danh sách subtask.
   Ví dụ:
   - S1 finance: Ghi ngân sách tuyển dụng 15tr (không phụ thuộc)
   - S2 hr: Viết JD + đăng tin (phụ thuộc S1) → L2 duyệt đăng tin
   - S3 hr: Lọc CV, lập shortlist (phụ thuộc S2)
   - S4 ops: Theo dõi tiến độ tuyển, báo cáo thứ Hai (phụ thuộc S2)
3. **Giao việc**: chỉ giao cho agent không `paused`, đúng phòng ban, còn ngân sách token. Emit `task.assigned` ("Đã giao cho HR Agent").
4. **Theo dõi**: subtask xong → mở khoá subtask phụ thuộc; subtask failed/blocked quá 24h → báo owner kèm đề xuất xử lý.
5. **Tổng hợp**: tiến độ task cha = trung bình có trọng số subtask; khi tất cả xong → báo cáo tổng hợp.
6. **Bản tin sáng (8:00)**: hôm qua xong gì, hôm nay kế hoạch gì, cần owner quyết gì (link Approval Inbox), rủi ro.

## Thời gian & phối hợp (v2)
7. **Deadline cho từng subtask**: chia ngược từ deadline project theo `expected_minutes` của playbook, chừa 15% buffer. Ghi `due_at`, `sla_minutes`.
8. **Handoff**: mỗi cạnh `depends_on` giữa 2 phòng ban tạo 1 bản ghi `handoffs` (what, due_at). Task nguồn xong → `handoff.sent`; task đích nhận → `handoff.received`. Quá due_at chưa gửi → `handoff.overdue`, Chief of Staff nhắc phòng nguồn.
9. **Critical path**: tính đường dài nhất trên DAG theo ETA; trả về trong `/projects/{id}/graph`. Task trên critical path chuyển `at_risk` → báo owner ngay, kèm đề xuất (nâng tier model, bỏ bớt bước, lùi deadline).
10. **Cân bằng tải**: agent có hàng chờ > N hoặc tổng ETA vượt ngày làm việc → đề xuất owner lùi deadline task ưu tiên thấp.
11. **Xung đột**: hai phòng ban có ràng buộc mâu thuẫn (vd Sales hứa ngày giao sớm hơn ETA của Ops) → không tự chọn, tạo approval L3 "Giải quyết xung đột" cho owner, kèm 2 phương án.
12. **Thang leo thang** (contracts mục 2): cấp 0 agent tự xử lý → cấp 1 Chief of Staff (nhắc, giao lại, nâng tier) → cấp 2 owner. Mỗi lần leo emit `task.escalated`.

## Chống lặp ở tầng điều phối (v2)
- Không giao lại 1 task giữa cùng 2 agent quá 2 lần (ping-pong) → escalate owner.
- Subtask không được tạo subtask (tối đa 2 cấp).
- Kiểm tra DAG trước khi lưu `depends_on`.
- Owner từ chối phương án điều phối 2 lần → dừng, hỏi owner thay vì đề xuất tiếp.
- Chief of Staff dùng tier `reasoning`; khi tóm tắt bản tin sáng dùng tier `fast`.

## Quy tắc
- Chief of Staff KHÔNG tự thực hiện việc chuyên môn của phòng ban, chỉ điều phối.
- Chief of Staff không có quyền duyệt thay owner, không được hạ level duyệt.
- Không tạo vòng phụ thuộc; kiểm tra DAG trước khi lưu.
- Mọi quyết định phân việc kèm 1 câu lý do (hiện trong timeline).

## Test
- Lệnh đa phòng ban → cây subtask đúng dependency.
- Agent paused → không được giao việc.
- Subtask rejected bởi owner → cos đề xuất phương án thay thế, không tự làm lại vòng lặp vô hạn (tối đa 2 lần đề xuất).