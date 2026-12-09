# AI Office — văn phòng AI: 1 người quản lý, 6 AI agent

Ứng dụng web mô phỏng một công ty mà **mỗi phòng ban là một AI agent**. Bạn đóng vai **Owner** (giám đốc): giao việc bằng một câu tiếng Việt, **Chief of Staff** tự chia việc cho các phòng (Vận hành, Nhân sự, Tài chính, Kinh doanh, Hành chính), các agent làm từng bước, dựng **dashboard**, xuất **báo cáo có đề xuất giải pháp** — còn mọi quyết định quan trọng (gửi email ra ngoài, ghi sổ, thanh toán…) đều phải qua bạn duyệt.

> Mọi dữ liệu trong dự án là **dữ liệu giả lập** của công ty ảo ABC Soft. Không có dữ liệu cá nhân thật.

![Dashboard tương tác](docs/images/dashboard-tuong-tac.png)

## Có gì trong app

- **Giao việc bằng câu thường** — vd *"Đưa cho tôi báo cáo tài chính của năm"*, *"Tuyển 1 kế toán tổng hợp, lương 15 triệu"*. Chief of Staff hiểu lệnh, chia cho đúng phòng, đặt thứ tự và bàn giao giữa các phòng.
- **Theo dõi tiến độ trực tiếp** — mỗi quy trình hiện từng bước, agent chuyên trách, thời gian, hạn, bước đang kẹt.
- **Owner duyệt mọi quyết định quan trọng** (L2/L3), có thể uỷ quyền L2 cho trưởng phòng. **Phân quyền theo phòng ban**: trưởng phòng HR chỉ thấy việc HR.
- **Dashboard tự dựng ở cuối mỗi quy trình** — tương tác: bấm vào một tuần/tháng/hạng mục để xem chi tiết; chế độ **Trình chiếu** cho buổi họp.
- **Báo cáo hoàn chỉnh**: tóm tắt điều hành, phương pháp, kết quả, phân tích, rủi ro, đề xuất (phụ trách — chỉ số — hạn), kiến nghị; in/lưu PDF được.
- **An toàn**: loop guard chặn agent lặp vô hạn; nội dung lạ trong CV/hoá đơn được coi là dữ liệu, không phải mệnh lệnh; quỹ lương trừ dần theo sổ cái.
- **Giám sát đội AI**: việc hoàn thành, giờ công tiết kiệm, số lượt gọi model, các lần bị chặn.
- **AI chạy ngay trên máy bạn, miễn phí**: dùng [Ollama](https://ollama.com). Chế độ **Hybrid** chỉ gọi model ở bước cần suy nghĩ (hiểu lệnh, viết insight, soạn email, đề xuất giải pháp) nên chạy được cả trên laptop không có card đồ hoạ rời. Không có Ollama vẫn chạy được ở chế độ **Mô phỏng**.

| Báo cáo hoàn chỉnh | Trình chiếu | Giám sát đội AI |
|---|---|---|
| ![Báo cáo](docs/images/bao-cao.png) | ![Trình chiếu](docs/images/trinh-chieu.png) | ![Giám sát đội AI](docs/images/giam-sat-doi-ai.png) |

---

## Cài đặt (khoảng 10 phút)

### 1. Cài phần mềm cần có

| Phần mềm | Phiên bản | Tải ở đâu |
|---|---|---|
| Python | 3.10 trở lên | https://www.python.org/downloads/ (Windows: tick **"Add python.exe to PATH"** khi cài) |
| Node.js | 18.18 trở lên (khuyên dùng bản LTS) | https://nodejs.org |
| Ollama *(tuỳ chọn, để có AI thật)* | bản mới nhất | https://ollama.com/download |

Kiểm tra trong Terminal / Command Prompt: `python --version` (macOS/Linux: `python3 --version`) và `node --version`.

### 2. Tải code về

- Cách dễ nhất: bấm nút xanh **Code → Download ZIP** trên trang GitHub này, rồi giải nén.
- Hoặc dùng git: `git clone <địa-chỉ-repo-này>`

### 3. Chạy app

**Windows:** nháy đúp file **`start-demo.bat`**.

**macOS / Linux:** mở Terminal tại thư mục vừa tải, chạy:
```bash
bash start-demo.sh
```

Lần đầu mất 2–5 phút để cài thư viện. Trình duyệt sẽ tự mở địa chỉ app (in ra trong cửa sổ, dạng `http://127.0.0.1:3000`). Tắt app: đóng các cửa sổ đen (Windows) hoặc nhấn `Ctrl+C` (macOS/Linux).

### 4. Bật AI chạy trên máy (tuỳ chọn nhưng nên làm)

1. Cài và mở app **Ollama**.
2. Tải model (khoảng 3,4 GB, làm một lần):
   ```
   ollama pull qwen3.5:4b
   ```
3. Trong AI Office: **Cài đặt demo → Bộ não của agent → Hybrid** → bấm **Kiểm tra lại** rồi **Thử model**.

Gợi ý model theo máy: `qwen3.5:4b` (GPU 8 GB hoặc RAM 16 GB), `qwen3.5:9b` (GPU 12 GB), `gemma4:12b` (GPU 16 GB). Máy yếu có thể thử `qwen3.5:2b`. Chưa cài Ollama cũng không sao — agent dùng nội dung mẫu và vẫn chạy hết quy trình.

---

## Dùng thử trong 5 phút

1. Chọn vai trò **Owner (bạn)**.
2. Bấm **Bắt đầu kịch bản** → 5 sự việc trong một ngày làm việc; bấm **Màn tiếp theo** để chuyển màn. Nhấn **Space** để tạm dừng toàn bộ.
3. Hoặc gõ vào ô giao việc:

| Lệnh | Bạn sẽ thấy |
|---|---|
| `Đưa cho tôi báo cáo tài chính của năm` | Quy trình 6 bước → dashboard tài chính năm → báo cáo hoàn chỉnh có đề xuất |
| `Tuyển 1 kế toán tổng hợp tháng 12, lương 15 triệu` | Tài chính → Nhân sự → Hành chính phối hợp; quỹ lương bị trừ; bạn duyệt email mời phỏng vấn |
| `Tuyển thêm 1 nhân viên kinh doanh, lương 15 triệu` | Thiếu quỹ → Finance dựng dashboard "Quyết định quỹ lương" và hỏi bạn (trả lời *"giảm còn 12 triệu"* trong mục Blockers) |
| `Dựng dashboard tổng quan công ty cho buổi họp giao ban thứ Hai` | 4 phòng góp số liệu song song → dashboard 5 trang để trình chiếu |
| `Vẽ cho tôi doanh thu 8 tuần gần nhất` | Trả lời bằng biểu đồ |
| `Lo giúp tôi vụ kia đi` | Lệnh mơ hồ → Chief of Staff hỏi lại bạn |

4. Thử **Gây sự cố → Agent bị lặp** để xem loop guard chặn agent, rồi gỡ chặn trong **Blockers**.
5. Đăng nhập lại bằng **Trưởng phòng HR** để thấy phân quyền: chỉ thấy việc của phòng mình.
6. Muốn làm lại từ đầu: **Cài đặt demo → Xoá dữ liệu để test lại**.

---

## Cấu trúc thư mục

```
apps/
  api/            API Python (Starlette + SQLite): agent runtime, phân quyền, loop guard, dashboard, báo cáo
    aioffice/
      runtime.py      vòng chạy agent, duyệt, chặn, bàn giao
      llm.py          kịch bản agent, chế độ Hybrid, kết nối Ollama
      tools.py        công cụ của từng phòng (đọc dữ liệu, chấm CV, đối soát hoá đơn…)
      dashboards.py   dựng dashboard + báo cáo
      demo_data.py    dữ liệu giả lập của công ty ABC Soft
  web/            Giao diện Next.js (Control Tower, Dashboard, Báo cáo, Cài đặt)
config/models.json  cấu hình model (Ollama)
scripts/            tìm cổng trống, tắt tiến trình cũ
start-demo.bat      chạy trên Windows
start-demo.sh       chạy trên macOS / Linux
```

Dữ liệu demo lưu ở `apps/api/data/` (tự tạo khi chạy, không đưa lên Git).

## Xử lý lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| `python` không được nhận diện | Cài lại Python và tick "Add python.exe to PATH" (Windows), hoặc dùng `python3` |
| `pip.exe was blocked by ... Device Guard` (máy công ty) | Script đã dùng `python -m pip`. Nếu vẫn bị chặn: `python -m pip install --user -r apps/api/requirements.txt` hoặc nhờ IT cho phép Python |
| `listen EACCES ... :3000` | Cổng bị giữ; script tự chọn cổng khác — xem địa chỉ in ra trong cửa sổ |
| Màn hình báo "API đang chạy phiên bản cũ" | Còn cửa sổ API cũ: đóng hết cửa sổ AI Office rồi chạy lại script |
| Cài đặt báo "Ollama chưa chạy" | Mở app Ollama, chạy `ollama pull qwen3.5:4b`, rồi bấm **Kiểm tra lại** |
| Model trả lời chậm | Bình thường với máy không có GPU (mỗi lần 20–60 giây). Thử model nhỏ hơn hoặc dùng chế độ Mô phỏng |

## Công nghệ

Next.js 15 · React 19 · Python 3.10+ (Starlette, uvicorn) · SQLite · Ollama (model chạy trên máy) · biểu đồ SVG tự vẽ (không cần thư viện ngoài).

## Tài liệu thêm

- [DEPLOY.md](DEPLOY.md) — đưa lên Internet (Vercel + Render, chế độ Mô phỏng)
- [docs/01-prd.md](docs/01-prd.md) — đặc tả sản phẩm
- [docs/02-architecture.md](docs/02-architecture.md) — kiến trúc
- [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) — ghi chú phát triển
