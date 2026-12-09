---
name: ai-office-ui-design
description: Stage 3 của AI Office — thiết kế giao diện web public đẹp, dễ dùng cho người không biết kỹ thuật: Control Tower, Agent Board (agent nào làm task nào, bước x/y), Timeline deadline/ETA, Blockers, Phối hợp giữa phòng ban, Task Detail, Approval Inbox, giao diện theo vai trò (owner, trưởng phòng), kèm design tokens và quy tắc hiển thị tiến độ realtime. Dùng sau khi architecture APPROVED, hoặc khi viết/review code frontend Next.js của AI Office.
---

# Stage 3 — UI Design & Frontend standards

Input: `docs/01-prd.md`, `docs/02-architecture.md`, `docs/api-contract.md` (APPROVED).
Output: `docs/03-ui-spec.md`, `apps/web/styles/tokens.css`, prototype click-được để owner duyệt (Gate G3).

## Nguyên tắc thiết kế

1. **Người quản lý không biết kỹ thuật phải hiểu trong 5 giây**: màn hình đầu tiên trả lời 3 câu — "Hôm nay các agent làm được gì?", "Ai đang làm gì?", "Tôi cần quyết gì?".
2. **Approval luôn nổi nhất**: badge số chờ duyệt ở sidebar + thanh trên cùng; không bao giờ ẩn sau 2 click.
3. **Ngôn ngữ người thường**: hiển thị `message` tiếng Việt, không hiện tên tool/JSON trừ khi mở "Chi tiết kỹ thuật".
4. **Mỗi agent là một "nhân viên"**: avatar, tên, phòng ban, màu riêng, trạng thái như một đồng nghiệp.
5. **Realtime nhưng bình tĩnh**: cập nhật mượt (transition 200–300ms), không nhấp nháy; event mới trượt vào đầu feed.

## Màn hình bắt buộc (chi tiết ở `references/screens.md`)

| Màn hình | Trả lời câu hỏi |
|---|---|
| Control Tower (trang chủ) | Tổng quan hôm nay + agent nào đang làm gì + việc cần duyệt |
| Agent Board | Mỗi agent 1 thẻ: trạng thái, task hiện tại, bước x/y, %, hàng chờ |
| Task Board (Kanban) | Các task theo cột trạng thái |
| Task Detail | Plan (checklist bước), timeline event, tool call, approval liên quan, kết quả |
| Approval Inbox | Duyệt / Sửa / Từ chối, kèm lý do agent đề xuất và bản xem trước |
| Live Feed | Dòng sự kiện toàn công ty theo thời gian thực |
| Org & Playbook | Phòng ban, agent, quyền tool, level duyệt, playbook có version |
| Usage | Giờ tiết kiệm, chi phí theo agent/ngày |
| **Timeline (v2)** | Task nào chạy bao lâu, deadline khi nào, có kịp không (Gantt theo phòng ban) |
| **Blockers (v2)** | Cái gì đang kẹt, kẹt vì sao, chặn bao nhiêu việc khác, ai gỡ |
| **Phối hợp (v2)** | Chuỗi phụ thuộc giữa phòng ban, bàn giao đã tới chưa, critical path |
| **Phòng ban (v2)** | Tải việc, SLA đạt %, thời gian chờ phối hợp, chất lượng, chi phí của 1 phòng |

## Hiển thị thời gian & sức khoẻ (v2, bắt buộc)
- Mọi thẻ task/agent hiển thị: `Đã chạy 1h20 · Hạn 11:30 · Dự kiến xong 11:10` và chip health: Đúng tiến độ (xanh lá) · Có rủi ro (amber) · Trễ hạn (đỏ). Chip luôn có chữ, không chỉ màu.
- Task `blocked` hiển thị lý do bằng chữ (contracts mục 2) + thời gian đã kẹt + nút hành động phù hợp lý do.
- `loop_detected` có khối "Bằng chứng" (vd 3 lần gọi cùng tool) và 3 nút: Thử lại kèm gợi ý · Giao lại / nâng model · Huỷ.
- Approval hiển thị "Đã chờ bạn X phút" và "Đang chặn N việc" để owner thấy mình có đang là nút cổ chai không.

## Giao diện theo vai trò (v2, bắt buộc)
- Lấy `/me` khi tải trang; mọi menu, bộ lọc, số liệu chỉ tính trên phòng ban được thấy.
- Trưởng phòng: không thấy Chief of Staff, Usage toàn công ty, Audit log. Trên màn Phối hợp, task phòng khác hiển thị dạng thẻ xám "Phòng khác · chỉ xem tóm tắt".
- Nút duyệt: L3 chỉ hiện với owner; L2 hiện với trưởng phòng chỉ khi có uỷ quyền còn hạn, nếu không thì hiển thị "Chờ Owner duyệt".
- Ẩn trên giao diện chỉ để dễ nhìn. Quyền thật nằm ở API/RLS/SSE; frontend không bao giờ là lớp bảo mật.

## Quy tắc hiển thị tiến độ (bắt buộc)

- Thanh tiến độ dùng `progress_pct`; dưới thanh ghi `Bước {step_index}/{step_total} · {current_step_label}`.
- Plan hiển thị dạng checklist: ✓ xong (xanh), ● đang làm (màu agent, có pulse), ○ chưa làm (xám), ⏸ chờ duyệt (vàng).
- Màu trạng thái task (cố định toàn app):
  - queued: xám · planning: tím nhạt · running: xanh dương · waiting_approval: vàng/amber · blocked: cam · done: xanh lá · failed: đỏ · cancelled: xám gạch ngang.
- Agent `working` có chấm xanh nhấp nháy nhẹ; `waiting_approval` chấm vàng; `error` chấm đỏ; `paused` icon ⏸.
- Mất kết nối SSE → banner nhỏ "Đang kết nối lại…", không xoá dữ liệu cũ.

## Stack frontend
Next.js App Router · TypeScript · Tailwind · shadcn/ui · lucide-react · TanStack Query (dữ liệu REST) · EventSource (SSE) cập nhật cache TanStack · Recharts (biểu đồ usage). Responsive: desktop trước, mobile phải duyệt được approval.

## Design tokens khởi điểm
Xem `references/tokens.css`. Font: Be Vietnam Pro (hỗ trợ tiếng Việt tốt). Hỗ trợ light/dark.

## Checklist review frontend
- [ ] Mọi trạng thái có empty state, loading skeleton, error state
- [ ] Mọi nút L3 có hộp xác nhận + ô lý do khi từ chối
- [ ] Không màn hình nào cần > 2 click để tới Approval Inbox
- [ ] Contrast đạt WCAG AA; không dùng màu là tín hiệu duy nhất (kèm icon/chữ)
- [ ] Enum hiển thị khớp contracts.md