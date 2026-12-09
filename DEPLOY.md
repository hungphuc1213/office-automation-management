# Đưa AI Office lên Internet: Vercel (web) + Render (API)

```
Trình duyệt ──► Vercel: web Next.js (apps/web)
                   │  gọi thẳng API qua NEXT_PUBLIC_API_URL
                   ▼
               Render: API Python + SQLite + worker agent (apps/api)
```

**Vì sao không để cả app trên Vercel?** API cần chạy liên tục (worker điều phối agent, đồng hồ mô phỏng, realtime) và ghi SQLite. Vercel chỉ chạy hàm ngắn theo request nên API đặt trên Render.

**Bản public khác bản chạy trên máy thế nào**
- Mặc định chạy **Mô phỏng** (cloud không gọi được Ollama trên máy bạn). Quy trình, dashboard, báo cáo vẫn đầy đủ.
- Render gói Free **ngủ sau 15 phút không ai dùng**, lần mở tiếp theo mất khoảng 1 phút để thức dậy (màn đăng nhập sẽ báo "Đang đánh thức server").
- Ổ đĩa của Render Free không lưu lâu dài: khi server ngủ dậy hoặc deploy lại, **dữ liệu demo về trạng thái ban đầu**.
- Có **mã truy cập**: người không có mã không vào được, tránh người lạ xoá dữ liệu.
- Bản chạy trên máy (`start-demo.bat`, Hybrid + Ollama) giữ nguyên, không bị ảnh hưởng.

---

## Bước 0 — Kiểm tra build trên máy (2 phút)

Mở Command Prompt:
```
cd /d <thư-mục-ai-office>\apps\web
npm run build
```
Thấy `✓ Compiled successfully` là được. Nếu báo lỗi, chụp lại gửi Claude trước khi deploy.

## Bước 1 — Đưa code lên GitHub

1. Vào https://github.com/new → tên repo `ai-office` → chọn **Private** → **không** tick "Add a README" → Create repository.
2. Trong Command Prompt:
```
cd /d <thư-mục-ai-office>
git add .
git status
```
   Kiểm tra danh sách **không có** `apps/api/.env` (file chứa key) — `.gitignore` đã chặn sẵn.
```
git commit -m "AI Office demo"
git branch -M main
git remote add origin https://github.com/<tên-github-của-bạn>/ai-office.git
git push -u origin main
```

## Bước 2 — Tạo API trên Render

1. Đăng nhập https://dashboard.render.com (đăng nhập bằng GitHub cho nhanh).
2. **New → Blueprint** → kết nối GitHub → chọn repo `ai-office`. Render đọc file `render.yaml` có sẵn.
3. Khi được hỏi biến môi trường:
   - `AIOFFICE_ACCESS_CODE`: đặt mã vào demo, ví dụ `datawithly2026` (đưa mã này cho người xem).
   - `AIOFFICE_CORS`: bỏ trống (chỉ cần khi dùng domain riêng).
4. **Apply** → chờ build xong (3–5 phút).
5. Mở địa chỉ service, dạng `https://ai-office-api-xxxx.onrender.com/api/health` → thấy `{"ok": true, ...}` là API đã chạy. **Copy địa chỉ gốc** (không có `/api/health`).

## Bước 3 — Tạo web trên Vercel

1. Đăng nhập https://vercel.com (bằng GitHub) → **Add New → Project** → Import repo `ai-office`.
2. **Root Directory**: bấm Edit → chọn `apps/web`. Framework tự nhận Next.js.
3. **Environment Variables** — thêm 2 biến, giá trị là địa chỉ Render ở Bước 2 (không có `/` cuối):
   - `NEXT_PUBLIC_API_URL` = `https://ai-office-api-xxxx.onrender.com`
   - `API_URL` = `https://ai-office-api-xxxx.onrender.com`
4. **Deploy** → nhận link dạng `https://ai-office-xxxx.vercel.app`.

## Bước 4 — Kiểm tra

1. Mở link Vercel → đợi "Đang đánh thức server" (lần đầu khoảng 1 phút).
2. Nhập mã truy cập → chọn **Owner (bạn)**.
3. Gõ `Đưa cho tôi báo cáo tài chính của năm` → bấm 📊 Mở dashboard và 📄 Mở báo cáo khi xong.

## Cập nhật về sau

Sửa code trên máy → `git add . && git commit -m "..." && git push` → Render và Vercel tự deploy lại.

## Dùng domain riêng (tuỳ chọn)

Vercel → Project → Settings → Domains → thêm domain (vd `aioffice.datawithly.com`). Sau đó vào Render → service → Environment → đặt `AIOFFICE_CORS=https://aioffice.datawithly.com` → Save (Render tự khởi động lại).

## Gặp lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| Màn đăng nhập báo "Không kết nối được API" | Mở `<địa chỉ Render>/api/health`. Nếu Render đang ngủ, đợi 1 phút rồi tải lại trang. Kiểm tra biến `NEXT_PUBLIC_API_URL` trên Vercel đúng địa chỉ, rồi Redeploy |
| Lỗi CORS trong console | Web không nằm trên `*.vercel.app` → đặt `AIOFFICE_CORS` trên Render như mục domain riêng |
| "Sai mã truy cập" | Kiểm tra `AIOFFICE_ACCESS_CODE` trên Render → Environment |
| Dữ liệu demo biến mất | Bình thường với Render Free (server ngủ dậy là dữ liệu về ban đầu) |
