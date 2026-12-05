# Báo cáo Chất lượng Dữ liệu & Đối soát (Task 2 — Skill 01)

## 1. Kiểm tra Đầu vào & Gate 1 (Schema & Manifest)

- **Trạng thái Gate 1:** `PASS`
- **Số dòng thô theo tệp nguồn:**
  - `source_A.csv`: **24,000** dòng
  - `source_B.csv`: **24,480** dòng

| Tệp theo manifest.json | Tệp thực tế đọc | Dòng kỳ vọng | Dòng thực tế | Khớp dòng | Khớp SHA-256 |
|---|---|---:|---:|:---:|:---:|
| `context.csv` | `context - context.csv` | 360 | 360 | PASS | DIFF (tên/newline) |
| `events.csv` | `events - events.csv` | 72,485 | 72,485 | PASS | DIFF (tên/newline) |
| `items.csv` | `items.csv` | 120 | 120 | PASS | PASS |
| `parties.csv` | `parties.csv` | 6,000 | 6,000 | PASS | PASS |
| `replay_batch.csv` | `replay_batch.csv` | 1,050 | 1,050 | PASS | PASS |
| `source_A.csv` | `source_A.csv` | 24,000 | 24,000 | PASS | PASS |
| `source_B.csv` | `source_B.csv` | 24,480 | 24,480 | PASS | PASS |
| `targets.csv` | `targets.csv` | 360 | 360 | PASS | PASS |
| `units.csv` | `units.csv` | 30 | 30 | PASS | PASS |

## 2. Đối soát Số dòng & Khử trùng (Gate 2)

- **Trạng thái Gate 2:** `PASS`
- **Công thức đối soát:** `raw_rows (48,480) == clean_rows (45,120) + quarantine_rows (2,880) + duplicate_rows (480)` -> **KHỚP 100%**

| Tập dữ liệu | Số dòng | Tỷ lệ trên tổng thô | Mô tả |
|---|---:|---:|---|
| Tổng dữ liệu thô đầu vào (`raw_rows`) | **48,480** | 100.00% | Gộp từ `source_A.csv` và `source_B.csv` |
| Bảng sạch (`outputs/data/clean.csv`) | **45,120** | 93.07% | Giữ đủ `COMPLETED`, `CANCELLED`, `RETURNED` hợp lệ |
| Bản dư khử trùng (`outputs/data/duplicates.csv`) | **480** | 0.99% | Trùng `record_id` tương đương nội dung nghiệp vụ |
| Dòng cách ly (`outputs/data/quarantine.csv`) | **2,880** | 5.94% | Vi phạm khóa ngoại, định dạng ngày/số hoặc miền giá trị |

### Phân bổ trạng thái trong tập sạch (`clean.csv`)

| Trạng thái (`status`) | Số giao dịch | Tỷ lệ trên tập sạch | Ghi nhận doanh thu/giá vốn |
|---|---:|---:|---|
| `COMPLETED` | 39,834 | 88.28% | Tính theo công thức Decimal + ROUND_HALF_UP |
| `CANCELLED` | 3,042 | 6.74% | Ghi nhận r = 0, c = 0, g = 0 |
| `RETURNED` | 2,244 | 4.97% | Ghi nhận r = 0, c = 0, g = 0 |

## 3. Phân rã Lý do Cách ly (`quarantine.csv`)

- Tổng số dòng bị cách ly duy nhất: **2,880** dòng (mỗi dòng chỉ đếm 1 lần dù có thể mang nhiều lý do).

| Lý do cách ly (`reason`) | Số lượt ghi nhận |
|---|---:|
| `discount_rate_out_of_range` | 480 |
| `invalid_product_id_fk` | 480 |
| `invalid_quantity_le_0_or_non_int` | 480 |
| `invalid_record_date` | 480 |
| `missing_store_id` | 480 |
| `unparseable_unit_price` | 480 |

## 4. Ngoại lai Hợp lệ được Giữ lại

- Không tự xóa bất kỳ giao dịch hợp lệ nào chỉ vì số lượng hoặc doanh thu lớn.
- Ngưỡng Tukey IQR trên `quantity` (`P75 + 1.5*IQR`): **7** -> Có **87** dòng gắn cờ `is_outlier_qty = 1` được giữ lại.
- Ngưỡng Tukey IQR trên `revenue` của giao dịch `COMPLETED` (`P75 + 1.5*IQR`): **769176 VNĐ** -> Có **258** dòng gắn cờ `is_outlier_revenue = 1` được giữ lại.

## 5. Đối soát Trước/Sau Hợp nhất Bảng & Events

- Tổng hợp `events` trước khi nối: **72,485** sự kiện thuộc **36,231** `record_id` phân biệt.
- Trong tập sạch (`clean_enriched.csv`): **34,055** giao dịch có sự kiện (`event_count > 0`) và **11,065** giao dịch không có sự kiện (`event_count = 0`, `event_score_mean` để trống/NA).
- Sự kiện thuộc về giao dịch bị cách ly không kéo giao dịch đó vào bảng phân tích.

| Chỉ tiêu đối soát | Trước nối (`clean.csv`) | Sau nối (`clean_enriched.csv`) | Tổng hợp `(month, store_id)` | Kết luận |
|---|---:|---:|---:|:---:|
| Số giao dịch | 45,120 | 45,120 | 45,120 | KHỚP 100% |
| Tổng doanh thu (VNĐ) | 11,885,129,350 | 11,885,129,350 | 11,885,129,350 | KHỚP 100% |
| Tổng `revenue_target` đã nối (VNĐ) | — | — | 12,271,337,479 | Không nhân bản chỉ tiêu |

## 6. Tổng hợp Tài chính Tập sạch 2025

- **Tổng doanh thu (`SUM(revenue)`):** 11,885,129,350 VNĐ
- **Tổng giá vốn (`SUM(cogs)`):** 9,568,028,652 VNĐ
- **Tổng lợi nhuận gộp (`SUM(gross_profit)`):** 2,317,100,698 VNĐ
- **Thời gian xử lý toàn bộ pipeline Skill 01:** 1683.19 ms
