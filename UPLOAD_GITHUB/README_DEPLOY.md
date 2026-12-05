# Hướng dẫn Chạy Cục bộ & Triển khai Trực tuyến lên Vercel (DA301 — Đề 07)

## 1. Tổng quan Kiến trúc Triển khai
- **Frontend (`public/index.html`):** HTML5 + Tailwind CSS + Chart.js, cho phép giảng viên chọn kịch bản (`full_2025`, `replay_test`) hoặc tải lên tệp CSV mới, kích hoạt Agent xử lý trực tiếp và tải kết quả.
- **Backend API (`api/index.py`):** Starlette ASGI nhẹ, gọi bộ điều phối `src/agent_orchestrator.py` chạy thuần Python + `Decimal` (`ROUND_HALF_UP`) trên `/tmp/` để **không bao giờ sửa tệp gốc** và đạt thời gian phản hồi `< 5 giây` trên Vercel Serverless.
- **Cấu hình Vercel (`vercel.json` & `requirements.txt`):** Định tuyến `/api/(.*)` vào `api/index.py` (`maxDuration: 30s`, `memory: 1024MB`), đóng gói kèm `src/**`, `*.csv`, `*.json`.

---

## 2. Chạy và Kiểm thử Cục bộ (Local)

```bash
# 1. Cài đặt phụ thuộc web nhẹ (nếu chưa có)
pip install -r requirements.txt

# 2. Khởi chạy máy chủ cục bộ (gồm cả UI và API)
uvicorn api.index:app --host 127.0.0.1 --port 8000
```

Mở trình duyệt tại `http://127.0.0.1:8000` để thao tác giao diện, hoặc kiểm tra CLI:
```bash
python -m src.agent_orchestrator --mode full_2025 --input-dir "." --output-dir "outputs"
```

---

## 3. Các bước Đẩy lên GitHub & Deploy lên Vercel

### Bước 1: Đưa mã nguồn lên GitHub
*(Đảm bảo không sửa đổi các tệp dữ liệu gốc; có thể giữ nguyên dữ liệu gốc ở thư mục gốc hoặc trong `Du_lieu/De_07/`, backend hỗ trợ tự động nhận diện cả hai.)*

```bash
git init
git add .
git commit -m "DA301 De 07 - Data Analytics Agent & Vercel Web App"
git branch -M main
git remote add origin https://github.com/<tai-khoan>/<ten-repo>.git
git push -u origin main
```

### Bước 2: Triển khai trên Vercel
**Cách A — Qua Vercel Dashboard (Khuyên dùng):**
1. Đăng nhập [https://vercel.com](https://vercel.com) -> **Add New Project** -> Import repository GitHub vừa đẩy.
2. **Framework Preset:** chọn `Other` (Vercel tự đọc `vercel.json`, `api/index.py` và `public/index.html`).
3. Nhấn **Deploy** và chờ hoàn tất (~1–2 phút).

**Cách B — Qua Vercel CLI:**
```bash
npm i -g vercel
vercel login
vercel --prod
```

---

## 4. Hướng dẫn Giảng viên Thao tác Demo trên URL Trực tuyến

1. Truy cập URL đã triển khai (kiểm tra góc phải trên hiện trạng thái `● API Sẵn sàng (48.480 dòng)`).
2. **Demo 1 — Toàn bộ lịch sử 2025 (`full_2025`):** Chọn kịch bản *Toàn bộ lịch sử 2025* -> nhấn **"Kích hoạt AI Agent phân tích"**. Quan sát 3 chốt kiểm tra `Gate 1 / 2 / 3: PASS`, bảng đối soát `48.480 == 45.120 + 2.880 + 480`, 6 thẻ KPI (Doanh thu `11.885.129.350 đ`, Lợi nhuận gộp `2.317.100.698 đ`), 4 biểu đồ tương tác và tải về `clean.csv` / `quarantine.csv` / `duplicates.csv` / `run_log.json`.
3. **Demo 2 — Chạy lại Replay (`replay_test`):** Chọn *Chạy lại Replay (`replay_batch.csv`)* -> kích hoạt Agent. Xác nhận chạy 2 lần liên tiếp cho cùng `46.120` dòng sạch, bắt đủ `1.050` bản trùng ở lần 2 (`idempotent = true`), và tháng `2026-01` không tự điền `0` cho `targets`/`events`.
4. **Demo 3 — Kiểm thử Thiếu cột bắt buộc (`custom_upload`):** Chọn *Tải lên tệp CSV mới*, nạp một tệp CSV thiếu cột `unit_price` -> nhấn kích hoạt. Agent sẽ hiển thị banner đỏ **Gate 1 STOP** báo rõ cột bị thiếu và bảo toàn nguyên vẹn kết quả hợp lệ của lần chạy trước.
