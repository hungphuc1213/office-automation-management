---
name: ai-office-product-spec
description: Stage 1 của AI Office — viết PRD cho hệ thống multi-agent quản lý phòng ban: người dùng, phòng ban MVP, workflow từng phòng ban, ma trận duyệt (approval matrix), user stories, KPI thành công. Dùng khi bắt đầu dự án AI Office hoặc khi cần sửa phạm vi. Không viết code, không thiết kế DB.
---

# Stage 1 — Product Spec (PRD)

Output: `docs/01-prd.md` theo mẫu `references/prd-template.md`, Status: DRAFT.

## Quy trình

1. **Hỏi owner tối đa 5 câu** (bỏ qua câu đã có câu trả lời):
   - Công ty demo: ngành gì, bao nhiêu người, dùng Google Workspace hay Microsoft 365?
   - Phòng ban nào vào MVP? (khuyến nghị: Ops, HR, Finance + Chief of Staff)
   - Kênh đầu vào: email, form, Google Sheet, lệnh chat?
   - Có ai ngoài owner đăng nhập không (viewer/manager phụ)?
   - Ngân sách API mỗi tháng?
2. **Viết workflow cho từng phòng ban** theo khung: Trigger → Các bước → Tool cần → Output → Điểm duyệt. Mỗi workflow 4–8 bước, đặt tên bước bằng tiếng Việt dễ hiểu (sẽ hiện trên UI tiến độ).
3. **Lập ma trận duyệt**: mọi hành động có tác động ra ngoài hoặc không đảo ngược được → L2/L3 theo `ai-office-workflow/references/contracts.md` mục 4. Không có hành động nào gửi ra ngoài công ty ở L0/L1.
4. **User stories** cho 3 vai: Owner, Viewer, Agent (agent cũng là "user" của hệ thống: cần gì từ hệ thống).
5. **Yêu cầu theo dõi tiến độ** (bắt buộc có trong PRD):
   - Owner thấy ngay agent nào đang làm task nào, đang ở bước mấy/tổng mấy bước.
   - Thấy hàng chờ duyệt, task bị chặn, task lỗi.
   - Mở 1 task thấy timeline đầy đủ: ai làm, tool nào, dữ liệu nào, lúc nào.
5b. **(v2) Thời gian & phối hợp**: mỗi workflow ghi `expected_minutes` từng bước, `sla_minutes`, và các điểm bàn giao giữa phòng ban (từ phòng nào, đến phòng nào, bàn giao gì).
5c. **(v2) Ma trận phân quyền**: vai trò owner / trưởng phòng / thành viên / auditor theo contracts mục 6; ghi rõ phòng ban nào có trưởng phòng, có uỷ quyền duyệt L2 không.
5d. **(v2) Chọn option model** (A/B/C/D trong `ai-office-agent-core/references/model-routing.md`) và ngân sách.
6. **KPI thành công** của sản phẩm: giờ tiết kiệm/tuần, tỉ lệ đề xuất được duyệt không sửa, thời gian từ trigger đến xong, chi phí/task.
7. **Ngoài phạm vi (Out of scope)** rõ ràng: thanh toán thật, ký hợp đồng, tự động từ chối ứng viên không qua duyệt.
8. Trình owner duyệt (Gate G1). Chỉ ghi `Status: APPROVED` khi owner xác nhận.

## Quy tắc chất lượng

- Định vị: "1 người quản lý điều hành nhiều phòng ban nhờ agent, con người giữ quyền quyết định". Không viết "thay thế nhân viên".
- Dữ liệu demo luôn là dữ liệu giả (CV giả, hoá đơn giả, công ty ảo).
- Mỗi workflow phải đo được: ghi rõ "trước" (thủ công mất bao lâu) và "sau" (mục tiêu).