# Skill 01 — Chuẩn bị, Làm sạch, Khử trùng, Cách ly & Hợp nhất Dữ liệu (`skill_01_data_prep`)

## 1. Mục tiêu
Tiếp nhận toàn bộ dữ liệu giao dịch thô (`source_A.csv` và `source_B.csv`, tổng `48.480` dòng) cùng các bảng danh mục và nhật ký sự kiện; thực hiện kiểm tra schema (Gate 1), chuẩn hóa, khử trùng theo `record_id`, cách ly bản ghi vi phạm quy tắc nghiệp vụ, tổng hợp `events` về cấp `record_id`, nối bảng danh mục đúng khóa và đối soát toàn vẹn dữ liệu (Gate 2) hoàn toàn bằng mã Python.

---

## 2. Input
| Nguồn | Vai trò | Ghi chú |
|---|---|---|
| `source_A.csv` (24.000 dòng) | Dữ liệu giao dịch thô nguồn A | Cột chuẩn UTF-8 BOM |
| `source_B.csv` (24.480 dòng) | Dữ liệu giao dịch thô nguồn B | Có tiền tố `src_*`, ánh xạ qua `schema_mapping.json` |
| `schema_mapping.json` | Ánh xạ tên cột về chuẩn | Bắt buộc đọc trước khi xử lý |
| `manifest.json` | Đối chiếu số dòng vật lý và SHA-256 | Kiểm tra tính toàn vẹn tệp đầu vào |
| `units.csv` (30 dòng) | Danh mục cửa hàng | Khóa duy nhất: `store_id` |
| `items.csv` (120 dòng) | Danh mục mặt hàng | Khóa duy nhất: `product_id` |
| `parties.csv` (6.000 dòng) | Danh mục khách hàng | Khóa duy nhất: `customer_id` |
| `events.csv` / `events - events.csv` (72.485 dòng) | Nhật ký sự kiện `QUALITY_REPORT` | Khóa sự kiện: `event_id`; tổng hợp theo `record_id` |
| `replay_batch.csv` *(tùy chọn)* | Lô kiểm thử tháng 01/2026 | Chỉ dùng trong chế độ kiểm thử Replay, **không** cộng vào lịch sử 2025 |

*(Lưu ý đường dẫn: hỗ trợ đọc từ thư mục `Du_lieu/De_07/` hoặc thư mục gốc workspace chứa các tệp dữ liệu gốc ở chế độ **Read-Only**.)*

---

## 3. Output
| Tệp đầu ra | Mô tả |
|---|---|
| `outputs/data/clean.csv` | Toàn bộ giao dịch hợp lệ đã chuẩn hóa (gồm cả `COMPLETED`, `CANCELLED`, `RETURNED`). |
| `outputs/data/quarantine.csv` | Các dòng bị cách ly kèm `source_file`, `source_row` (bắt đầu từ 1 sau header), `reason` (có thể nhiều lý do, không đếm lặp dòng). |
| `outputs/data/duplicates.csv` | Các bản ghi dư thừa khi khử trùng `record_id` (nội dung nghiệp vụ tương đương), kèm `source_file`, `source_row`, `reason`. |
| `outputs/data/clean_enriched.csv` | Bảng `clean.csv` đã nối với `units`, `items`, `parties` và bảng tổng hợp `events` (`event_count`, `event_score_mean`), kèm cờ ngoại lai hợp lệ `is_outlier_qty`. |
| `outputs/reports/data_quality_report.json` & `.md` | Báo cáo chất lượng trước/sau làm sạch, thống kê lý do cách ly, bảng đối soát số dòng và đối soát phép nối. |
| `outputs/logs/gate1_schema_check.json` & `gate2_reconciliation.json` | Nhật ký kiểm tra Gate 1 và Gate 2. |

---

## 4. Cách gọi (CLI / Function)

### CLI
```bash
python -m src.skill_01_data_prep --input-dir "." --output-dir "outputs" --mode "history"
```
Tham số bổ sung cho chế độ kiểm thử: `--extra-batch replay_batch.csv --mode replay` hoặc `--strict-manifest`.

### Function (Python API)
```python
from src.skill_01_data_prep import run_data_prep

result = run_data_prep(
    input_dir=".",
    output_dir="outputs",
    sources=["source_A.csv", "source_B.csv"],
    mode="history",
)
```
Trả về `SkillResult(status, gate_checks, artifacts, metrics, logs)`.

---

## 5. Quy tắc xử lý bắt buộc (theo Từ điển dữ liệu)
1. **Dấu vết nguồn:** Đọc bằng thư viện `csv` (`utf-8-sig`), gắn `source_file` và `source_row` (1-based sau tiêu đề) ngay khi đọc.
2. **Ánh xạ & kiểm tra thiếu cột (Gate 1):** Đổi tên cột theo `schema_mapping.json`. Thiếu bất kỳ cột nào trong 12 trường giao dịch bắt buộc -> báo lỗi, **dừng ngay**, không ghi đè kết quả cũ.
3. **Chuẩn hóa:**
   - Cắt khoảng trắng đầu/cuối ở tất cả trường mã (`record_id`, `store_id`, `product_id`, `customer_id`), `channel`, `status`.
   - Chuyển chữ hoa các trường mã, `channel`, `status`.
   - Ngày `record_date`: chỉ chấp nhận `YYYY-MM-DD` hoặc `DD/MM/YYYY` (chuẩn hóa về `YYYY-MM-DD`), kiểm tra ngày lịch hợp lệ (VD: loại `2025-02-30`).
   - Số tiền (`unit_price`, `unit_cost`), `quantity`, `discount_rate`, `shelf_days_remaining`: bỏ dấu phẩy phân cách hàng nghìn trước khi parse số; giữ nguyên dấu chấm thập phân.
4. **Khử trùng theo `record_id`:**
   - Nếu nhiều dòng cùng `record_id` và **tương đương về nội dung nghiệp vụ** -> giữ 1 bản, đẩy các bản dư vào `duplicates.csv`.
   - Nếu cùng `record_id` nhưng **khác nội dung nghiệp vụ** -> **DỪNG / cách ly toàn bộ nhóm mã**, không tự chọn dữ liệu.
5. **Cách ly sau khử trùng (`quarantine.csv`):**
   - Thiếu khóa (`record_id`, `store_id`, `product_id`, `customer_id`) hoặc sai khóa ngoại (`UNKNOWN` hoặc không tồn tại trong `units`/`items`/`parties`).
   - `record_date` không hợp lệ; giá trị số không parse được (VD: `not_available`).
   - `quantity <= 0` (không diễn giải `quantity <= 0` thành `RETURNED`).
   - `unit_price < 0` hoặc `unit_cost < 0`; `discount_rate` ngoài `[0, 1]`; `shelf_days_remaining < 0` hoặc không phải số nguyên.
   - `channel` ngoài `{STORE, APP, PHONE}`; `status` ngoài `{COMPLETED, CANCELLED, RETURNED}`.
   - **Tuyệt đối không** tự điền mã, ngày, giá từ `standard_price` hay `0`.
6. **Ngoại lai hợp lệ:** Không xóa giao dịch hợp lệ chỉ vì `quantity` hoặc giá trị lớn; giữ lại trong `clean.csv` và đánh dấu cờ `is_outlier_qty` (VD: quy tắc IQR/ngưỡng ghi nhận rõ trong báo cáo).
7. **Nối bảng & `events`:**
   - Kiểm tra khóa chính duy nhất trên `units`, `items`, `parties`.
   - Tổng hợp `events` theo `record_id` trước khi nối: `event_count` và `event_score_mean`. Giao dịch không có sự kiện -> `event_count = 0`, `event_score_mean = NA` (để trống).
   - Sự kiện của giao dịch bị cách ly không được kéo giao dịch đó vào `clean_enriched.csv`.

---

## 6. Điều kiện kiểm tra (Pass/Fail Gate)
- **Gate 1 PASS:** Đủ 12 cột bắt buộc ở cả 2 nguồn sau ánh xạ; các bảng danh mục đọc được và không trùng khóa chính.
- **Gate 2 PASS:**
  1. Không tồn tại xung đột `record_id` trùng nhưng khác nội dung nghiệp vụ.
  2. Đẳng thức đối soát khớp 100%: `raw_rows (48.480) == clean_rows + quarantine_rows + duplicate_rows`.
  3. Số dòng và tổng doanh thu `SUM(r)` của `clean_enriched.csv` khớp 100% với `clean.csv` trước khi nối danh mục và `events`.
- **FAIL:** Bất kỳ điều kiện nào không đạt -> trả trạng thái `STOP`, ghi chi tiết vào `outputs/logs/`, dừng pipeline chờ con người xử lý.
