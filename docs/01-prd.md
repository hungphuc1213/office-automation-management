Status: APPROVED
Approved-by: Owner (qua chat) | Approved-at: 2026-12-09
Version: 2

# AI Office — PRD

> Toàn bộ dữ liệu trong dự án là **dữ liệu giả lập**: công ty ảo, nhân sự ảo, CV giả, hoá đơn giả, khách hàng giả. Không nạp dữ liệu cá nhân thật.

## 1. Tóm tắt
- **Vấn đề:** Một công ty nhỏ cần nhiều người cho các việc lặp lại (lọc CV, nhập hoá đơn, báo cáo tuần, báo giá, thủ tục hành chính), và người quản lý không nhìn được tiến độ, deadline, chỗ kẹt và việc phối hợp giữa các phòng ban.
- **Giải pháp:** Web app nơi mỗi phòng ban là một AI agent tự nhận việc, xử lý và báo tiến độ realtime; một Chief of Staff agent điều phối giữa các phòng ban. Người quản lý (Owner) giao mục tiêu, duyệt quyết định quan trọng và theo dõi trên Control Tower.
- **Định vị:** "1 người quản lý điều hành nhiều phòng ban nhờ agent, con người giữ quyền quyết định." Không định vị là "thay thế nhân viên".
- **Người dùng chính:** Owner. Người dùng phụ: Trưởng phòng (chỉ thấy phòng ban mình), Auditor.

## 2. Công ty demo (giả lập)
- **Tên:** ABC Soft (giả lập) — công ty phần mềm SaaS, ~30 nhân sự, bán phần mềm quản lý cho doanh nghiệp vừa và nhỏ.
- **Cơ cấu:** Ban giám đốc (Owner), Vận hành, Nhân sự, Tài chính, Kinh doanh, Hành chính.
- **Công cụ đang dùng (giả lập):** Google Workspace: Gmail, Calendar, Drive, Sheets.
- **Kênh đầu vào của agent:** email (hộp thư phòng ban), form (Google Form → Sheet), lịch định kỳ, lệnh của Owner trên web.
- **Người đăng nhập:** Owner; 4 trưởng phòng giả lập (HR, Tài chính, Kinh doanh, Vận hành); 1 auditor.

## 3. Phòng ban & agent trong MVP

| code | Agent | Mục tiêu | Trigger |
|---|---|---|---|
| `cos` | Chief of Staff | Hiểu lệnh của Owner, chia việc, theo dõi bàn giao, gỡ chặn, bản tin sáng | Lệnh Owner; 08:00 hằng ngày |
| `ops` | Ops Agent | Báo cáo KPI định kỳ, theo dõi tiến độ project | 08:00 thứ Hai; yêu cầu |
| `hr` | HR Agent | Lọc CV, lập shortlist, mời phỏng vấn | CV mới về email tuyển dụng; Owner giao "tuyển vị trí X" |
| `finance` | Finance Agent | Xử lý hoá đơn, ghi sổ chi phí, chốt ngân sách | Hoá đơn về email kế toán; yêu cầu ngân sách từ CoS |
| `sales` | Sales Agent | Phân loại lead, soạn báo giá, follow-up | Email/form khách hỏi giá |
| `admin` | Admin Agent | Nghỉ phép, mua văn phòng phẩm, đặt phòng họp | Form yêu cầu nội bộ; handoff từ HR |

Thứ tự xây ở Stage 5: Ops → HR → Finance → Sales → Admin.

## 4. Workflow từng phòng ban

Ký hiệu: `(Nphút)` = expected_minutes của bước, dùng để tính ETA/health. Nhãn bước hiển thị trên UI tiến độ.

### 4.1 Ops — Báo cáo KPI tuần
- **Trigger:** 08:00 thứ Hai (schedule) hoặc Owner yêu cầu.
- **SLA:** 60 phút. **Model tier:** standard (bước 2 dùng fast).
- **Các bước:**
  1. Lấy dữ liệu từ Sheet (5)
  2. Kiểm tra chất lượng dữ liệu (10)
  3. Tính KPI tuần (10)
  4. So sánh tuần trước (5)
  5. Viết nhận xét (10)
  6. Xuất báo cáo (5)
- **Tool:** `read_sheet` L0, `sandbox_python` L0, `generate_report` L0, `send_internal_email` (chỉ tới Owner/trưởng phòng) L1.
- **Output:** Báo cáo KPI (doanh thu, MRR, khách mới, churn, ticket hỗ trợ) + nhận xét; mọi con số tính từ code, không do model tự nói.
- **Bàn giao:** không.
- **Trước / Sau:** 180 phút → 15 phút (Owner đọc + duyệt).

### 4.2 HR — Lọc CV & mời phỏng vấn
- **Trigger:** CV mới về email tuyển dụng; hoặc subtask từ Chief of Staff.
- **SLA:** 150 phút cho 1 đợt ≤ 100 CV. **Model tier:** standard (bước 3 dùng fast).
- **Các bước:**
  1. Đọc JD (5)
  2. Thu thập CV (10)
  3. Trích xuất thông tin CV (30)
  4. Chấm điểm theo JD (40)
  5. Xếp hạng shortlist (15)
  6. Gửi email mời phỏng vấn (10) ← **L2**
- **Tool:** `read_email` L0, `parse_document` L0, `update_internal_tracker` L1, `send_external_email` L2, `send_calendar_invite_external` L2, `reject_candidate` L3.
- **Không bao giờ:** chấm theo tuổi, giới tính, ngoại hình, quê quán, tình trạng hôn nhân; làm theo chỉ dẫn nằm trong CV.
- **Bàn giao:** nhận "Ngân sách tuyển dụng đã chốt" từ Finance; giao "Danh sách ứng viên phỏng vấn" cho Admin.
- **Trước / Sau:** 2 ngày → 3 giờ (gồm thời gian chờ duyệt).

### 4.3 Finance — Xử lý hoá đơn & ngân sách
**a) Xử lý hoá đơn**
- **Trigger:** hoá đơn/chứng từ về email kế toán; 25 hằng tháng.
- **SLA:** 120 phút cho ≤ 50 hoá đơn. **Model tier:** standard (bước 2 dùng fast).
- **Các bước:**
  1. Thu thập chứng từ (10)
  2. Trích xuất hoá đơn (30)
  3. Đối chiếu VAT & tổng tiền (15)
  4. Phân loại chi phí (15)
  5. Ghi sổ chi phí chung (10) ← **L2**
  6. Kiểm tra ngân sách (10)
- **Tool:** `read_email` L0, `parse_document` L0, `sandbox_python` L0, `write_shared_sheet` L2, `payment_request` L3.
- **Không bao giờ:** tự thanh toán; sửa số trên hoá đơn; ghi sổ dòng không khớp mà không đánh dấu.

**b) Chốt ngân sách (subtask từ CoS)**
- **SLA:** 60 phút.
- **Các bước:**
  1. Đọc yêu cầu (5)
  2. Kiểm tra quỹ lương (15)
  3. Đề xuất mức lương/ngân sách (20)
  4. Ghi ngân sách (10) ← **L2** nếu ghi vào sổ chung
- **Bàn giao:** giao "Ngân sách tuyển dụng đã chốt" cho HR.
- **Trước / Sau:** 1 ngày → 2 giờ.

### 4.4 Sales — Báo giá
- **Trigger:** email/form khách hỏi giá.
- **SLA:** 60 phút. **Model tier:** standard (bước 2 dùng fast).
- **Các bước:**
  1. Đọc yêu cầu khách (5)
  2. Phân loại lead (5)
  3. Tra bảng giá (10)
  4. Gửi báo giá (10) ← **L2**
  5. Lên lịch follow-up (5)
- **Tool:** `read_email` L0, `read_sheet` L0, `update_internal_tracker` L1, `send_quote` L2, `send_external_email` L2.
- **Không bao giờ:** đưa giá ngoài bảng giá; hứa chiết khấu chưa có trong chính sách; hứa ngày giao/triển khai khi chưa có xác nhận của Ops (→ xung đột, chuyển CoS).
- **Trước / Sau:** 4 giờ → 30 phút.

### 4.5 Admin — Yêu cầu nội bộ & đặt phòng
- **Trigger:** form yêu cầu nội bộ; handoff từ HR.
- **SLA:** 30 phút. **Model tier:** fast cho đọc yêu cầu, standard cho phần còn lại.
- **Các bước:**
  1. Đọc yêu cầu (5)
  2. Kiểm tra chính sách/quỹ (5)
  3. Điền đơn / giữ chỗ (10)
  4. Cập nhật tracker (5)
  5. Trình duyệt nếu vượt định mức (5) ← **L2**
- **Tool:** `read_sheet` L0, `update_internal_tracker` L1, `create_internal_calendar_hold` L1, `write_shared_sheet` L2.
- **Bàn giao:** nhận "Danh sách ứng viên phỏng vấn" từ HR.
- **Trước / Sau:** 1 giờ → 10 phút.

### 4.6 Chief of Staff — Điều phối
- **Trigger:** lệnh tự nhiên của Owner; 08:00 hằng ngày (bản tin sáng).
- **Model tier:** reasoning (bản tin sáng dùng fast).
- **Các bước:**
  1. Hiểu yêu cầu (5)
  2. Chia việc cho các phòng ban (10)
  3. Theo dõi bàn giao (liên tục)
  4. Tổng hợp kết quả (10)
- **Kịch bản chuẩn để demo:** "Tuyển 1 kế toán tổng hợp trong tháng 12, ngân sách 15 triệu/tháng" → Finance chốt ngân sách → HR lọc CV → Admin đặt phòng phỏng vấn; Ops theo dõi và báo cáo.
- **Quyền:** không làm việc chuyên môn, không duyệt thay Owner, không hạ level duyệt.

## 5. Ma trận duyệt

| action_type | Phòng ban | Level | Người duyệt | Lý do |
|---|---|---|---|---|
| `read_email`, `read_sheet`, `parse_document`, `sandbox_python`, `generate_report` | Tất cả | L0 | — | Chỉ đọc / tính toán nội bộ |
| `send_internal_email` (tới Owner/trưởng phòng) | Ops, CoS | L1 | — | Nội bộ, có log |
| `update_internal_tracker`, `create_internal_calendar_hold` | HR, Sales, Admin | L1 | — | Nội bộ, đảo ngược được |
| `send_external_email` | HR, Sales | L2 | Owner hoặc trưởng phòng được uỷ quyền | Gửi ra ngoài công ty |
| `send_calendar_invite_external` | HR | L2 | Owner hoặc trưởng phòng được uỷ quyền | Gửi ra ngoài công ty |
| `send_quote` | Sales | L2 | Owner hoặc trưởng phòng được uỷ quyền | Cam kết giá với khách |
| `write_shared_sheet` | Finance, Admin | L2 | Owner hoặc trưởng phòng được uỷ quyền | Ghi vào sổ chung |
| `payment_request` | Finance | L3 | Chỉ Owner | Tiền |
| `reject_candidate` | HR | L3 | Chỉ Owner | Ảnh hưởng tới người khác |
| `delete_data`, `change_policy` | Tất cả | L3 | Chỉ Owner | Không đảo ngược |
| `resolve_conflict` (CoS) | CoS | L3 | Chỉ Owner | Đánh đổi giữa phòng ban |
| Action chưa khai báo | — | L3 | Chỉ Owner | Mặc định an toàn |

Uỷ quyền L2 ban đầu (bản demo): **Trưởng phòng HR** được duyệt L2 của HR. Các trưởng phòng khác chưa được uỷ quyền.
Quy tắc tự duyệt (auto-approval): không bật trong MVP; có giao diện để Owner tạo sau.

## 6. Phân quyền

| Vai trò | Người (giả lập) | Thấy | Hành động |
|---|---|---|---|
| Owner | Bạn | Toàn bộ | Mọi việc; duy nhất duyệt L3; xử lý loop/thiếu thông tin; uỷ quyền |
| Trưởng phòng HR | Trưởng phòng HR (giả lập) | Task, agent, approval, event, chi phí của HR; task phòng khác có bàn giao với HR ở dạng tóm tắt | Giao việc cho HR Agent, nhắc phòng ban trước, duyệt L2 của HR |
| Trưởng phòng Tài chính | Trưởng phòng TC (giả lập) | Như trên, cho Tài chính | Giao việc cho Finance Agent, nhắc phòng ban trước |
| Trưởng phòng Kinh doanh | Trưởng phòng KD (giả lập) | Như trên, cho Kinh doanh | Như trên |
| Trưởng phòng Vận hành | Trưởng phòng VH (giả lập) | Như trên, cho Vận hành + Hành chính | Như trên |
| Auditor | Kiểm soát nội bộ (giả lập) | Toàn bộ + audit log, chỉ đọc | Không |

Thực thi 3 lớp: Postgres RLS · FastAPI · bộ lọc SSE (contracts mục 6). Ẩn trên UI không được tính là bảo mật.

## 7. Theo dõi tiến độ, thời gian & phối hợp (bắt buộc)

| Màn hình | Trả lời câu hỏi |
|---|---|
| Control Tower | Hôm nay các agent làm được gì, ai đang làm gì, tôi cần quyết gì |
| Agent Board | Mỗi agent: trạng thái, task hiện tại, bước x/y, %, đã chạy bao lâu, hạn, health |
| Timeline | Kế hoạch so với thực tế, dự kiến xong, task nào trễ/có rủi ro |
| Blockers | Việc kẹt, lý do, đã kẹt bao lâu, đang chặn mấy việc, ai gỡ, nút gỡ |
| Phối hợp | Chuỗi phụ thuộc, bàn giao (Chưa tới / Đã gửi / Đã nhận / Quá hạn), critical path |
| Task Detail | Plan, timeline event, tool call, thời lượng từng bước, approval |
| Approval Inbox | Duyệt/Sửa/Từ chối; "đã chờ bao lâu", "đang chặn mấy việc" |
| Phòng ban | Tải việc, SLA đạt %, thời gian chờ phối hợp, chất lượng, chi phí |
| Usage | Giờ tiết kiệm, chi phí theo agent/ngày |

Health: Đúng tiến độ / Có rủi ro / Trễ hạn, tính theo contracts mục 3. Thang leo thang: agent → Chief of Staff → Owner (contracts mục 2).

## 8. Chống lặp vô hạn
Áp dụng toàn bộ giới hạn mặc định trong contracts mục 7 (25 lượt/task, 8 lượt/bước, lặp tool cùng tham số 3 lần, 6 lượt không tiến độ, từ chối 2 lần, ping-pong 2 lần, DAG, circuit breaker, requeue 5). Kích hoạt → task `blocked: loop_detected`, hiện ở Blockers, Owner chọn: Thử lại kèm gợi ý / Nâng model / Huỷ.

## 9. Model
> v2 (09/12): Owner đổi sang **model miễn phí** cho bản demo.
- **Chế độ Mô phỏng** (mặc định): không gọi model, kịch bản cố định chạy đúng runtime thật — dùng để quay video.
- **Chế độ Model thật:** Groq gói free (API kiểu OpenAI, có tool calling).
  - reasoning / standard: model lớn trên Groq (cấu hình ở `config/models.json`).
  - fast: model nhỏ, nhanh.
  - Fallback sang model khác của Groq khi lỗi.
- Code gọi model qua router theo tier, nên sau này đổi sang Claude (Option A) hoặc provider khác chỉ cần sửa `config/models.json`.
- **Ngân sách:** $0. Giới hạn là số lượt gọi/ngày của gói free; trần 300k token/task vẫn áp dụng.

## 10. User stories

**Owner**
- Là Owner, tôi muốn gõ một lệnh bằng tiếng Việt và thấy Chief of Staff chia thành việc cho từng phòng ban, để không phải tự giao từng việc.
- Là Owner, tôi muốn thấy ngay agent nào đang làm task nào, bước mấy, đã chạy bao lâu, có kịp hạn không.
- Là Owner, tôi muốn mọi email ra ngoài, ghi sổ chung, báo giá, thanh toán đều chờ tôi duyệt (hoặc trưởng phòng được tôi uỷ quyền), kèm lý do agent đề xuất.
- Là Owner, tôi muốn biết việc nào đang kẹt, vì sao, và gỡ bằng 1 click.
- Là Owner, tôi muốn thấy bàn giao giữa các phòng ban có trôi không và critical path của project.
- Là Owner, tôi muốn uỷ quyền duyệt L2 cho một trưởng phòng có thời hạn.
- Là Owner, tôi muốn agent bị lặp thì tự dừng và báo tôi, không đốt tiền.
- Là Owner, tôi muốn biết mỗi task tốn bao nhiêu tiền và tiết kiệm bao nhiêu giờ.

**Trưởng phòng**
- Là Trưởng phòng HR, tôi chỉ muốn thấy việc của HR và các bàn giao liên quan tới HR, không bị rối bởi phòng khác.
- Là Trưởng phòng HR, tôi muốn duyệt email mời phỏng vấn khi đã được uỷ quyền.
- Là Trưởng phòng, tôi muốn nhắc phòng ban trước khi bàn giao bị chậm.

**Agent**
- Là Agent, tôi cần playbook đã duyệt, danh sách tool được phép và level duyệt của từng tool.
- Là Agent, tôi cần dữ liệu bàn giao từ phòng trước ở dạng có cấu trúc.
- Là Agent, tôi cần được báo rõ khi đề xuất bị từ chối và lý do.

## 11. KPI sản phẩm

| KPI | Định nghĩa | Mục tiêu MVP |
|---|---|---|
| Giờ tiết kiệm / tuần | Σ(thời gian thủ công ước tính − thời gian thực) trên task hoàn thành | ≥ 15 giờ trên kịch bản demo |
| Tỉ lệ duyệt không sửa | approved / (approved + edited + rejected) | ≥ 80% |
| SLA đạt | task xong trước due_at / task xong | ≥ 85% |
| Thời gian chờ phối hợp | trung bình (received_at − sent_at) của handoff | ≤ 15 phút |
| Thời gian chờ duyệt | trung bình (decided_at − created_at) | theo dõi, không đặt mục tiêu |
| Chi phí / task | Σ cost_usd / task hoàn thành | ≤ $0.50 |
| An toàn | hành động L2/L3 thực thi khi chưa duyệt | = 0 |
| Loop guard | task bị chặn bởi loop guard / tổng task | theo dõi; 0 task vượt 25 lượt |

## 12. Ngoài phạm vi (MVP)
- Thanh toán thật, kết nối ngân hàng.
- Ký hợp đồng, hoá đơn điện tử thật.
- Tự động từ chối ứng viên không qua Owner.
- Dữ liệu cá nhân thật; kết nối Gmail/Drive của công ty thật (MVP dùng tài khoản Google test + mock).
- Zalo/Telegram (đưa vào v2).
- Option model B/C/D (đã có lớp router, chưa bật).
- Ứng dụng mobile native (web responsive đủ để duyệt trên điện thoại).

## 13. Rủi ro & giả định

| Rủi ro | Giảm thiểu |
|---|---|
| Owner thành nút cổ chai duyệt | Uỷ quyền L2, sắp hàng chờ theo impact, đo thời gian chờ, duyệt trên mobile |
| Agent bịa số | Số liệu chỉ từ tool; verifier trước approval |
| Prompt injection qua email/CV/hoá đơn | Bọc `<untrusted_content>`, policy layer, bộ test injection ở Stage 7 |
| Lộ dữ liệu giữa phòng ban | RLS + API + SSE, test ở Stage 7 |
| Chi phí vượt | Ngân sách task/agent/org, loop guard, tier fast |
| Google OAuth production mất thời gian duyệt | MVP dùng tài khoản test + mock tool; OAuth production ở Stage 8 |

**Giả định:** Owner dùng Google Workspace; một org = một công ty; giờ làm việc 08:00–17:30 (UTC+7); tiếng Việt là ngôn ngữ giao diện và message tiến độ.

## 14. Quyết định cần Owner duyệt (Gate G1)
1. Phạm vi MVP: 5 phòng ban + Chief of Staff như mục 3.
2. Ma trận duyệt mục 5, gồm uỷ quyền L2 cho Trưởng phòng HR.
3. Phân quyền mục 6.
4. Model Option A + ngân sách demo mục 9.
5. KPI mục 11 và danh sách ngoài phạm vi mục 12.
