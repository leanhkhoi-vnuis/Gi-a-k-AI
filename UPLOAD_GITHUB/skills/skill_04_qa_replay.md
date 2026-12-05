# Skill 04 — Kiểm thử Tự động, Kiểm chứng Độc lập & Chạy lại Replay (`skill_04_qa_replay`)

## 1. Mục tiêu
Thực hiện kiểm thử tự động toàn bộ hệ thống Data Analytics Agent với tối thiểu **8 test cases** phủ mọi quy tắc xử lý trọng yếu, chạy bộ kiểm chứng độc lập cho tối thiểu **3 KPI** bằng mã tách biệt hoàn toàn với `skill_03_kpi_diagnostics.py`, kiểm thử tính lũy đẳng (idempotency) khi nạp `replay_batch.csv` hai lần trên bản sao trạng thái và kiểm thử xử lý an toàn khi thiếu cột bắt buộc.

---

## 2. Input
| Nguồn | Vai trò |
|---|---|
| `src/skill_01_data_prep.py`, `src/skill_03_kpi_diagnostics.py` | Các module xử lý cần kiểm thử |
| `outputs/data/clean_enriched.csv`, `outputs/reports/kpi_summary.json` | Đầu ra chính cần đối chiếu độc lập |
| `replay_batch.csv` (1.050 dòng) | Lô thử riêng gồm 1.000 dòng mới tháng `2026-01` và 50 dòng trùng mã đã có |

---

## 3. Output
| Tệp đầu ra | Mô tả |
|---|---|
| `tests/test_results.json` | Kết quả chi tiết từng test case (>= 8 tests): tên test, đầu vào, kết quả kỳ vọng, kết quả thực tế, trạng thái `PASS`/`FAIL`, thời gian chạy. |
| `tests/qa_report.md` | Báo cáo kiểm thử đầy đủ: bảng 8+ test cases, đối chiếu độc lập >= 3 KPI, chứng minh 2 lần chạy `replay_batch.csv`, lỗi đã phát hiện/sửa (trước/sau) và log chạy. |
| `outputs/logs/replay_run_1.json` & `replay_run_2.json` | Bản chụp trạng thái (tập khóa hợp lệ, số dòng, tổng doanh thu, thời gian thực thi) của 2 lần chạy `replay_batch.csv` trên bản sao độc lập. |
| `outputs/logs/independent_kpi_audit.json` | Kết quả kiểm chứng độc lập >= 3 KPI từ code tách biệt. |

---

## 4. Cách gọi (CLI / Function)

### CLI
```bash
python -m src.skill_04_qa_replay --input-dir "." --output-dir "outputs" --tests-dir "tests"
```

### Function (Python API)
```python
from src.skill_04_qa_replay import run_qa_and_replay

result = run_qa_and_replay(
    input_dir=".",
    output_dir="outputs",
    tests_dir="tests",
)
```
Trả về `SkillResult(status, gate_checks, artifacts, metrics, logs)`.

---

## 5. Danh mục 8+ Test Cases bắt buộc & Kiểm thử Replay

### 5.1 Tối thiểu 8 Test Cases lõi
1. **Test 01 — Chuẩn hóa (`normalization`):** Khoảng trắng và chữ thường ở `store_id` (`" u022 "`), `status` (`"cancelled"`, `"completed"`, `"returned"`), dấu phẩy hàng nghìn (`"95,100"`), ngày `DD/MM/YYYY` (`14/02/2025` -> `2025-02-14`), và làm tròn `ROUND_HALF_UP` (`10.5 -> 11`).
2. **Test 02 — Bản lặp (`duplicates`):** Trùng `record_id` có nội dung tương đương -> giữ 1 bản sạch, đẩy bản dư vào `duplicates.csv`; trường hợp trùng `record_id` nhưng **khác nội dung nghiệp vụ** -> kích hoạt Gate 2 `STOP` / cách ly toàn bộ nhóm mã.
3. **Test 03 — Cách ly (`quarantine`):** Kiểm tra từng nhóm lỗi (`UNKNOWN` / sai khóa ngoại, thiếu `store_id`, `quantity <= 0`, `unit_price = not_available`, `discount_rate = 1.2`, ngày sai `2025-02-30`), kiểm tra có đủ `source_file`, `source_row`, `reason`, và chứng minh tổng `raw == clean + quarantine + duplicates`.
4. **Test 04 — Ngoại lai hợp lệ (`valid_outliers`):** Giao dịch hợp lệ có `quantity` lớn (VD: `quantity = 90`, `20`) vẫn được giữ nguyên trong `clean.csv`, không bị loại bỏ, và được gắn cờ nhận diện.
5. **Test 05 — Nối bảng (`joins`):** Chứng minh nối `units`, `items`, `parties` và tổng hợp `events` về 1 dòng/`record_id` không làm tăng số dòng hay tổng doanh thu; giao dịch không có sự kiện có `event_count=0`, `event_score_mean=NA`; sự kiện gắn với dòng cách ly không làm hồi sinh dòng đó; nối `targets` ở cấp `(month, store_id)` không nhân chỉ tiêu theo số giao dịch.
6. **Test 06 — KPI & Kiểm chứng độc lập (`kpi_and_independent_audit`):** Kiểm chứng độc lập ít nhất 3 KPI (VD: Tổng doanh thu `SUM(r)`, Tổng lợi nhuận gộp `SUM(g)`, Biên lợi nhuận `SUM(g)/SUM(r)`, Tỷ trọng bán cận hạn) bằng một hàm thuần `csv` + `Decimal` viết tách biệt hoàn toàn khỏi Skill 03; đồng thời kiểm tra xử lý mẫu số `0 -> NA`.
7. **Test 07 — Nạp lại (`replay_idempotency`):** Chạy `replay_batch.csv` **2 lần liên tiếp** trên bản sao trạng thái lịch sử:
   - Xác nhận xử lý 1.050 dòng của lô (gồm 1.000 mã mới tháng `2026-01` và 50 mã đã có bị khử trùng/không tăng trùng khóa).
   - Chứng minh tập khóa `record_id` hợp lệ, số dòng sạch, tổng doanh thu và thời gian thực thi của 2 lần chạy được ghi nhận đầy đủ; kết quả Lần 1 và Lần 2 khớp nhau 100%.
   - Tháng `2026-01` chưa có `targets` và `events` -> trả về `NA`, **không** tự điền `0` hay đánh giá không đạt chỉ tiêu.
   - **Không** ghi đè dữ liệu KPI lịch sử 2025 gốc.
8. **Test 08 — Thiếu cột bắt buộc (`missing_column`):** Tạo bản sao đầu vào bị xóa 1 cột bắt buộc (VD: `unit_price` hoặc `shelf_days_remaining`) -> hệ thống phải báo lỗi Gate 1 `STOP`, **giữ nguyên dữ liệu đầu vào và các kết quả hợp lệ trước đó** trong `outputs/`.

---

## 6. Điều kiện kiểm tra (Pass/Fail Gate)
- **PASS:**
  1. `8/8` (hoặc nhiều hơn) test cases đều đạt `PASS`.
  2. Kiểm chứng độc lập >= 3 KPI khớp chính xác 100% (`delta == 0` với `Decimal`).
  3. Hai lần chạy `replay_batch.csv` trên bản sao trạng thái cho cùng tập khóa hợp lệ và tổng doanh thu, không tăng trùng khóa.
  4. Test thiếu cột dừng an toàn và bảo toàn nguyên vẹn kết quả hợp lệ trước đó.
- **FAIL:** Có bất kỳ test case nào `FAIL`, hoặc kết quả đối chiếu độc lập lệch, hoặc `replay_batch` làm thay đổi dữ liệu gốc -> `STOP`, chặn triển khai/nộp bài.
