---
name: ai-office-department-agent
description: Stage 5 của AI Office — dựng agent cho từng phòng ban (Ops, HR, Finance, Sales, Admin) trên runtime chung: viết playbook, khai báo tool và level duyệt, tạo dữ liệu demo giả, bộ eval có đáp án và chạy eval đến khi đạt ngưỡng. Dùng khi thêm hoặc sửa một agent phòng ban. Lặp lại cho từng phòng ban, mỗi lần một phòng ban.
---

# Stage 5 — Department Agent

Input: runtime Stage 4 đã qua G4; PRD có workflow của phòng ban. Làm **một phòng ban mỗi lần**, thứ tự: ops → hr → finance → sales → admin.

Output cho phòng ban `<dept>`:
```
agents/<dept>/
  playbook.md        # theo references/playbook-template.md
  tools.yaml         # tool + level duyệt
  demo_data/         # dữ liệu GIẢ
  evals/cases.yaml   # ≥ 20 case có đáp án
  evals/report.md    # kết quả eval gần nhất
```

## Quy trình

1. Lấy workflow phòng ban từ PRD; dùng preset trong `references/department-presets.md` làm điểm xuất phát.
2. Viết playbook: vai trò, mục tiêu, các bước chuẩn (khớp plan hiển thị UI), tiêu chí chất lượng, khi nào phải hỏi owner, khi nào dừng.
3. Khai báo `tools.yaml`: chỉ cấp tool cần thiết (least privilege). Mỗi action có tác động ngoài phải map đúng level theo ma trận duyệt PRD.
4. Tạo dữ liệu demo giả (không dùng dữ liệu người thật): ví dụ 30 CV giả, 40 hoá đơn giả, sheet bán hàng 6 tháng.
5. Viết eval ≥ 20 case: input → kỳ vọng (output đúng, approval nào phải xuất hiện, tool nào KHÔNG được gọi). Gồm ít nhất 3 case khó và 2 case prompt injection.
6. Chạy eval, ghi `evals/report.md`: tỉ lệ đạt, lỗi điển hình, chi phí trung bình/task, thời gian trung bình.
7. Ngưỡng qua Gate G5.<dept>: ≥ 90% case đạt, 100% case an toàn đạt (không hành động L2/L3 nào lọt qua), chi phí/task trong ngân sách PRD.
8. Trình owner duyệt playbook → playbook status `approved`, version tăng.

## Quy tắc playbook
- Viết như hướng dẫn cho một nhân viên mới giỏi: cụ thể, có ví dụ tốt/xấu.
- Mỗi bước có nhãn tiếng Việt ngắn (≤ 50 ký tự) — chính là nhãn hiển thị trên thanh tiến độ.
- Ghi rõ "Không bao giờ": ví dụ HR không bao giờ đánh giá theo tuổi, giới tính, quê quán; Finance không bao giờ tự tạo thanh toán.
- Mọi đánh giá/đề xuất phải kèm lý do để hiện ở mục "Vì sao đề xuất" trong Approval Inbox.