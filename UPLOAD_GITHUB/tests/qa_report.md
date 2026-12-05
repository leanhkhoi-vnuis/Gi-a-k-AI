# Báo cáo Kiểm thử, Kiểm chứng Độc lập & Chạy lại Replay (Task 5 — Skill 04)

- **Trạng thái tổng thể:** `PASS` (**8/8** test cases PASS)
- **Kiểm chứng độc lập KPI:** `PASS` (**18/18** phép đối chiếu khớp 100%)

---

## 1. Bảng Kết quả 8 Test Cases Bắt buộc

| Mã | Tên Test Case | Đầu vào | Kết quả kỳ vọng | Kết quả thực tế | Kết luận | Thời gian (ms) |
|---|---|---|---|---|:---:|---:|
| **T1** | Chuẩn hóa dữ liệu (Trim, Uppercase, Ngày, Dấu phẩy hàng nghìn) | D07-000006 ('14/02/2025'), D07-000007 (' u022 '), D07-000008 ('cancelled'), D07-000009 ('"95,100"'), ngày lỗi '2025-02-30' | Ngày -> '2025-02-14', store_id -> 'U022', status -> 'CANCELLED', unit_price -> '95100', ngày sai -> None | D07-000006=2025-02-14, D07-000007=U022, D07-000008=CANCELLED, D07-000009=95100, bad_date=None | **PASS** | 123.76 |
| **T2** | Khử trùng bản lặp & Phát hiện xung đột nội dung | duplicates.csv (480 bản dư nguồn B) + kịch bản giả lập 2 dòng trùng record_id 'D07-CONF-1' khác unit_price (76700 vs 99999) | duplicates.csv có đúng 480 dòng đủ source_file/source_row/reason; xung đột nội dung -> Gate 2 STOP | duplicates=480 (trace_ok=True), conflict_gate_status=STOP | **PASS** | 493.29 |
| **T3** | Cách ly bản ghi lỗi & Đối soát 1 dòng nhiều lỗi | quarantine.csv lịch sử + dòng test 'D07-ERR-1' vi phạm đồng thời 6 quy tắc (ngày sai, thiếu store_id, FK sai, qty=0, giá chữ, disc=1.5) | 2.880 dòng cách ly lịch sử khớp đối soát 48.480; dòng đa lỗi chỉ đếm 1 dòng với >= 5 lý do nối bằng '; ' | quarantine=2880, sum=48480, multi_row_count=1, reasons_in_row=6 | **PASS** | 645.91 |
| **T4** | Bảo toàn và gắn cờ ngoại lai hợp lệ | Tập sạch clean.csv (45.120 dòng), kiểm tra giao dịch D07-019277 (quantity=150) và tổng cờ ngoại lai | D07-019277 được giữ lại (revenue=19,266,000, is_outlier_qty=1, is_outlier_revenue=1); giữ đủ 87 ngoại lai SL & 258 ngoại lai DT | D07-019277_qty=150, rev=19266000, flagged_qty=87, flagged_rev=258 | **PASS** | 4.63 |
| **T5** | Tổng hợp events & Nối bảng không nhân bản dòng/chỉ tiêu | clean.csv -> clean_enriched.csv -> monthly_store_summary.csv (360 nhóm) | 45.120 dòng & 11.885.129.350 VNĐ không đổi; 11.065 dòng không có event có event_count=0 & event_score_mean=''; không rò dòng cách ly; sum_target=12.271.337.479 | enr_rows=45120, rev_enr=11,885,129,350, no_ev_na_ok=True, quar_leak=0, sum_tgt=12,271,337,479 | **PASS** | 222.12 |
| **T6** | Công thức KPI, ROUND_HALF_UP, mẫu số 0 = NA & Kiểm chứng độc lập | round_half_up(10.5, 11.5), safe_div(100, 0), toàn bộ CANCELLED/RETURNED và kiểm chứng độc lập 18 phép KPI (6 KPI x 3 kỳ) | 10.5->11, 11.5->12, mẫu số 0->'NA', CANCELLED/RETURNED có r=0 & c=0, 18/18 KPI khớp tuyệt đối với script độc lập | 10.5->11, 11.5->12, div0->NA, non_comp_zero=True, indep_matched=18/18 (PASS) | **PASS** | 252.96 |
| **T7** | Nạp lại replay_batch.csv 2 lần liên tiếp (Idempotency) | replay_batch.csv (1.050 dòng: 1.000 mới 2026-01 + 50 trùng 2025) nạp 2 lần trên bản sao trạng thái | Lần 1 & Lần 2 cùng tập khóa sạch & tổng doanh thu; 2026-01 target/event_score_mean đều NA; lịch sử 2025 nguyên vẹn | Run1=46,120 khóa (rev=12,147,105,564), Run2=46,120 khóa (rev=12,147,105,564, dups_caught=1050), jan2026_na=True, history_untouched=True | **PASS** | 5535.59 |
| **T8** | Thiếu cột bắt buộc (Gate 1 STOP & Bảo toàn kết quả cũ) | File giả lập 'broken_missing_col.csv' thiếu cột 'unit_price' chạy vào thư mục có sẵn clean.csv hợp lệ trước đó | Gate 1 FAIL -> STOP, báo thiếu 'unit_price', và SHA-256 của clean.csv cũ giữ nguyên 100% | status=STOP, gate1=FAIL, missing=['unit_price'], prior_output_preserved=True | **PASS** | 466.11 |

---

## 2. Kiểm chứng Độc lập KPI (`tests/independent_kpi_check.py`)

Script `tests/independent_kpi_check.py` hoàn toàn không import bất kỳ module nào trong `src/`, đọc trực tiếp `outputs/data/clean.csv` và `targets.csv` bằng thư viện chuẩn `csv` + `Decimal` (`ROUND_HALF_UP`), tự tính lại `r`, `c`, `g` từ `quantity`, `unit_price`, `unit_cost`, `discount_rate` và đối chiếu từng chữ số với `outputs/data/kpi_diagnostics.json`:

| Kỳ | KPI | Giá trị Task 4 (`src/skill_03`) | Giá trị Kiểm chứng độc lập | Khớp tuyệt đối |
|---|---|---:|---:|:---:|
| `full_year_2025` | `revenue` | 11885129350 | 11885129350 | PASS |
| `full_year_2025` | `gross_profit` | 2317100698 | 2317100698 | PASS |
| `full_year_2025` | `gross_margin_pct` | 19.50 | 19.50 | PASS |
| `full_year_2025` | `aov` | 298366.45 | 298366.45 | PASS |
| `full_year_2025` | `target_achievement_pct` | 96.85 | 96.85 | PASS |
| `full_year_2025` | `near_expiry_share_pct` | 26.13 | 26.13 | PASS |
| `q3_2025` | `revenue` | 3080606126 | 3080606126 | PASS |
| `q3_2025` | `gross_profit` | 640899766 | 640899766 | PASS |
| `q3_2025` | `gross_margin_pct` | 20.80 | 20.80 | PASS |
| `q3_2025` | `aov` | 303000.50 | 303000.50 | PASS |
| `q3_2025` | `target_achievement_pct` | 98.10 | 98.10 | PASS |
| `q3_2025` | `near_expiry_share_pct` | 25.88 | 25.88 | PASS |
| `q4_2025` | `revenue` | 2642238330 | 2642238330 | PASS |
| `q4_2025` | `gross_profit` | 390332128 | 390332128 | PASS |
| `q4_2025` | `gross_margin_pct` | 14.77 | 14.77 | PASS |
| `q4_2025` | `aov` | 270527.11 | 270527.11 | PASS |
| `q4_2025` | `target_achievement_pct` | 96.60 | 96.60 | PASS |
| `q4_2025` | `near_expiry_share_pct` | 26.30 | 26.30 | PASS |

---

## 3. Kiểm thử Nạp lại `replay_batch.csv` 2 Lần Liên tiếp (Idempotency)

- Thực hiện trên bản sao trạng thái độc lập; **không** thay đổi dữ liệu lịch sử 2025 trong `outputs/data/`.
- Lô `replay_batch.csv` gồm **1.050** dòng (1.000 mã mới tháng `2026-01` và 50 mã trùng với lịch sử 2025).

| Chỉ số kiểm thử Replay | Lần chạy 1 (Lịch sử + Replay) | Lần chạy 2 (Trạng thái Lần 1 + Replay lại) | Kết luận |
|---|---:|---:|:---:|
| Trạng thái | `PASS` | `PASS` | PASS |
| Số dòng sạch (`clean_rows`) | **46,120** | **46,120** | Không tăng trùng khóa |
| Số khóa `record_id` duy nhất | **46,120** | **46,120** | Khớp 100% |
| SHA-256 tập khóa sạch | `18bd8b50a2ba8855...` | `18bd8b50a2ba8855...` | Giống hệt nhau |
| Tổng doanh thu (VNĐ) | **12,147,105,564** | **12,147,105,564** | Chênh lệch = 0 |
| Bản dư bắt được ở lần nạp lại | 530 | 1,050 (toàn bộ 1.050 dòng lô replay) | Lũy đẳng 100% |
| Tháng `2026-01` thiếu `targets` & `events` | Target=`NA`, EventMean=`NA` (`1,000` dòng) | Giữ nguyên `NA` | Không tự điền `0` |
| Thời gian chạy | 2516.82 ms | 2391.09 ms | — |

---

## 4. Thời gian 2 Lần chạy Toàn bộ Pipeline trên Cùng Dữ liệu (48.480 dòng + 72.485 events)

| Lần chạy | Skill 01 (Data Prep) | Skill 02 (EDA & 4 Charts) | Skill 03 (KPI & Chart 05) | Tổng thời gian | Tổng doanh thu (VNĐ) | ΔGP Q4 - Q3 (VNĐ) |
|---|---:|---:|---:|---:|---:|---:|
| **Lần 1** | 2442.96 ms | 1597.25 ms | 1183.18 ms | **5223.44 ms** | 11,885,129,350 | -250,567,638 |
| **Lần 2** | 2375.78 ms | 1567.19 ms | 1153.14 ms | **5096.14 ms** | 11,885,129,350 | -250,567,638 |

---

## 5. Nhật ký Lỗi đã Phát hiện & Sửa (Bug Fix Log)

### BUG-01: Xung đột giả khi khử trùng chuỗi thô giữa replay_batch.csv và dữ liệu lịch sử
- **Trước khi sửa:** Nếu so sánh trực tiếp chuỗi thô khi khử trùng theo record_id, 4/50 bản ghi trùng với lịch sử trong replay_batch.csv (D07-000006 ngày '14/02/2025' vs '2025-02-14', D07-000007 ' u022 ' vs 'U022', D07-000008 'cancelled' vs 'CANCELLED', D07-000009 '"95,100"' vs '95100') bị nhận nhầm là trùng mã khác nội dung nghiệp vụ, kích hoạt Gate 2 STOP.
- **Sau khi sửa:** Cài đặt hàm canonical_business_signature() chuẩn hóa ngày về YYYY-MM-DD, cắt khoảng trắng/chữ hoa mã & trạng thái, và chuyển số Decimal trước khi so sánh nội dung. Kết quả: 0/50 xung đột giả, Gate 2 PASS và khử trùng chính xác 100%.

### BUG-02: ZeroDivisionError trong build_quality_report_md() khi toàn bộ lô đầu vào bị cách ly (clean_rows = 0)
- **Trước khi sửa:** Khi chạy test T3 với lô giả lập 1 dòng lỗi toàn bộ (clean_rows = 0), hàm build_quality_report_md() chia trực tiếp cnt / rr['clean_rows'] gây lỗi ZeroDivisionError: division by zero và làm sập pipeline.
- **Sau khi sửa:** Thêm hàm bảo vệ pct_or_na(part, whole) trả về 'NA' khi mẫu số = 0 trong src/skill_01_data_prep.py. Kết quả: Pipeline xử lý an toàn cả khi 100% lô đầu vào bị cách ly, T3 PASS.

### BUG-03: Hàm định dạng lượng tử thập phân trong skill_03_kpi_diagnostics.py
- **Trước khi sửa:** Biểu thức Decimal('1.' + '0'*places).normalize() trong dec_str() khiến mọi places > 0 bị chuẩn hóa thành 1; đồng thời chú thích tĩnh ban đầu giả định nhóm cận hạn có tỷ lệ RETURNED cao hơn nhóm còn hạn.
- **Sau khi sửa:** Sửa lượng tử thành Decimal('0.' + '0'*(places - 1) + '1') đảm bảo đúng 2 chữ số thập phân (AOV, %) và sinh động nhận xét từ dữ liệu thực tế (4.85% ở <= 3 ngày vs 5.02% ở > 3 ngày, chênh -0.17 điểm %).

*Tổng thời gian chạy bộ QA & Replay (Skill 04): 18079.94 ms.*
