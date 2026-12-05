# Báo cáo Khám phá Dữ liệu (EDA) & Hình thành Giả thuyết (Task 3 — Skill 02)

- **Tập dữ liệu nguồn:** `outputs/data/clean_enriched.csv` (**45,120** giao dịch sạch hợp lệ).
- **Tập quan sát phân tích doanh thu & tương quan:** Giao dịch `COMPLETED` (**39,834** giao dịch); các giao dịch `CANCELLED` và `RETURNED` có doanh thu ghi nhận = 0 theo quy ước đề bài nên không đưa vào phân phối doanh thu giao dịch hoàn tất.
- **Quy ước độ lệch chuẩn:** Độ lệch chuẩn mẫu (**`ddof=1`**), áp dụng nhất quán cho toàn bộ báo cáo.

---

## 1. Thống kê Mô tả Doanh thu mỗi giao dịch `COMPLETED` (Đơn vị: VNĐ)

| Chỉ số | Giá trị (`revenue`, VNĐ) | Tập quan sát & Quy ước |
|---|---:|---|
| Số quan sát (`count`) | **39,834** | Toàn bộ giao dịch `COMPLETED` sạch năm 2025 |
| Trung bình (`mean`) | **298,366.45** VNĐ | Tổng doanh thu / 39,834 |
| Trung vị (`median`) | **258,084.00** VNĐ | Điểm chia 50% giao dịch có doanh thu thấp hơn/cao hơn |
| Độ lệch chuẩn (`std`, `ddof=1`) | **397,216.79** VNĐ | Độ lệch chuẩn mẫu (hệ số biến thiên CV = 133.1%) |
| Giá trị nhỏ nhất (`min`) | **34,450** VNĐ | Giao dịch hoàn tất giá trị thấp nhất |
| Phân vị 25 (`P25`) | **142,936.00** VNĐ | 25% giao dịch hoàn tất có doanh thu ≤ ngưỡng này |
| Phân vị 75 (`P75`) | **393,432.00** VNĐ | 75% giao dịch hoàn tất có doanh thu ≤ ngưỡng này (IQR = 250,496.00 VNĐ) |
| Giá trị lớn nhất (`max`) | **19,266,000** VNĐ | Giao dịch hoàn tất giá trị cao nhất (ngoại lai hợp lệ) |

### Thống kê bổ trợ trên `COMPLETED` (phục vụ diễn giải)

| Biến số | Số quan sát | Mean | Median | Std (`ddof=1`) | Min | P25 | P75 | Max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `shelf_days_remaining` (ngày) | 39,834 | 7.02 | 7.0 | 4.31 | 0 | 3.0 | 11.0 | 14 |
| `discount_rate` (tỷ lệ 0–1) | 39,834 | 0.1262 | 0.1000 | 0.1001 | 0.00 | 0.05 | 0.19 | 0.47 |
| `gross_margin` (chỉ dòng `r > 0`) | 39,834 | 0.1818 | 0.2211 | 0.1123 | -0.4702 | 0.1294 | 0.2632 | 0.3335 |

### Diễn giải ý nghĩa số liệu trong bối cảnh *Tươi Mỗi Ngày*

1. **Vì sao `mean` (298,366.45 VNĐ) cao hơn đáng kể so với `median` (258,084.00 VNĐ):** Chênh lệch `mean - median` lên tới **+40,282.45 VNĐ** (gấp **1.16 lần**). Nguyên nhân trực tiếp từ chính dữ liệu là phân phối doanh thu **lệch phải mạnh**: 75% giao dịch bán lẻ thông thường có `quantity` từ 1–5 và doanh thu nằm dưới `P75 = 393,432.00 VNĐ`, trong khi tồn tại **74** giao dịch mua số lượng lớn (`quantity > 7`, lên tới `150` đơn vị/đơn) đẩy giá trị tối đa lên **19,266,000 VNĐ**. Nếu loại thử 74 đơn ngoại lai số lượng này, `mean` giảm từ 298,366.45 xuống **285,292.82 VNĐ** (chỉ còn lệch nhẹ so với `median` 257,244.00 VNĐ). Do đó, khi đánh giá đơn hàng điển hình của khách lẻ nên ưu tiên nhìn `median` và `P25–P75`, còn theo dõi quy mô tổng tiền phải dùng `mean` gắn với tổng doanh thu.
2. **Ý nghĩa độ lệch chuẩn `std` (397,216.79 VNĐ):** Với độ lệch chuẩn mẫu `ddof=1` bằng **397,216.79 VNĐ**, lớn hơn cả `mean` (**CV = 133.1%**), mức độ phân tán giá trị giữa các đơn hàng rất lớn. Khi tạm tách 74 ngoại lai số lượng lớn, `std` giảm mạnh từ 397,216.79 VNĐ xuống còn **167,293.42 VNĐ**. Điều này cho thấy phần lớn giao dịch có giá trị khá tập trung quanh vùng 142,936–393,432 VNĐ, nhưng một nhóm nhỏ đơn hàng khối lượng lớn tạo ra phần lớn độ biến thiên.

---

## 2. Hệ thống 4 Biểu đồ Trực quan hóa

1. `outputs/charts/01_revenue_distribution.png` — Phân phối doanh thu `COMPLETED` (Histogram vùng chính + Boxplot thang log thể hiện ngoại lai).
2. `outputs/charts/02_monthly_trend_2025.png` — Xu hướng doanh thu, lợi nhuận gộp và biên lợi nhuận 12 tháng năm 2025 (đánh dấu Q3 và Q4).
3. `outputs/charts/03_category_region_comparison.png` — So sánh doanh thu, lợi nhuận gộp và biên lợi nhuận theo nhóm hàng (`category`) và vùng (`region`).
4. `outputs/charts/04_shelf_days_vs_discount.png` — Quan hệ giữa `shelf_days_remaining`, `discount_rate` và `gross_margin` giao dịch.

---

## 3. Phân tích Tương quan `shelf_days_remaining` vs `discount_rate`

- **Số cặp quan sát hợp lệ (`COMPLETED`, đủ cả hai biến):** **`n = 39,834`** giao dịch.
- **Hệ số tương quan Spearman ($\rho$):** **`-0.5555`** (`p-value = 0.000e+00`).
- **Hệ số tương quan Pearson ($r$):** **`-0.6000`** (`p-value = 0.000e+00`).
- **Tương quan tham chiếu `discount_rate` vs `gross_margin` (trên `n = 39,834` đơn `r > 0`):** Spearman $\rho = -0.9389$ (`p = 0.000e+00`).

### Lý do chọn Spearman và Diễn giải

1. **Lựa chọn hệ số chính — Spearman ($\rho$):** Chọn Spearman thay cho Pearson làm thước đo chính vì `shelf_days_remaining` là biến số nguyên rời rạc (`0–14` ngày), còn `discount_rate` tập trung theo các bậc giảm giá và nhảy vọt phi tuyến khi bước qua ngưỡng cận hạn (`≤ 3` ngày), tạo ra nhiều giá trị đồng hạng và quan hệ đơn điệu dạng bậc thang hơn là đường thẳng tuyến tính.
2. **Chiều và mức độ liên hệ:** Spearman $\rho = -0.5555$ (và Pearson $r = -0.6000$) thể hiện **mối liên hệ nghịch chiều ở mức trung bình khá đến mạnh** (`p < 0.001`): tuổi hạn sử dụng còn lại càng ít thì tỷ lệ giảm giá càng cao. Cụ thể, nhóm `shelf_days_remaining <= 3` (10,410 đơn, chiếm 26.13% `COMPLETED`) có `discount_rate` trung bình **25.92%** (median 26.00%), cao gấp hơn 3 lần nhóm `> 3` ngày (trung bình **7.91%**, median 8.00%).
3. **Giới hạn của hệ số tương quan:**
   - Tương quan chỉ đo lường mức độ đồng biến thiên trên các giao dịch **đã bán thành công**, **không chứng minh quan hệ nhân quả** một chiều.
   - Bộ dữ liệu **không có thông tin tồn kho, nhập hàng hay hàng hủy**, nên không biết có bao nhiêu lô hàng cận hạn đã không bán được hoặc mức giảm giá này giúp giải phóng được bao nhiêu % tồn kho.

---

## 4. Kiểm tra Ngoại lai Hợp lệ

Trong tập `COMPLETED`, có **74** giao dịch vượt ngưỡng Tukey IQR về số lượng (`quantity > 7`) và **258** giao dịch vượt ngưỡng Tukey IQR về doanh thu (`revenue > 769.176 VNĐ`). Dưới đây là **5 giao dịch ngoại lai lớn nhất** trích xuất trực tiếp từ `clean_enriched.csv`:

| `record_id` | Ngày | Cửa hàng | Mặt hàng (`category`) | `quantity` | `unit_price` | `discount_rate` | `revenue` (VNĐ) | `gross_profit` (VNĐ) | `shelf_days` | Nguồn |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| `D07-019277` | 2025-04-25 | U019 (TRUNG) | P078 (FRUIT) | 150 | 135,200 | 0.05 | 19,266,000 | 5,070,000 | 13 | `source_A.csv:9639` |
| `D07-039075` | 2025-01-14 | U017 (NAM) | P061 (VEGETABLE) | 150 | 139,600 | 0.10 | 18,846,000 | 3,421,500 | 10 | `source_A.csv:19538` |
| `D07-018235` | 2025-05-28 | U021 (BAC) | P116 (DAIRY) | 150 | 158,600 | 0.26 | 17,604,600 | 951,600 | 3 | `source_A.csv:9118` |
| `D07-010941` | 2025-02-19 | U017 (NAM) | P113 (VEGETABLE) | 150 | 123,500 | 0.10 | 16,672,500 | 3,705,000 | 7 | `source_A.csv:5471` |
| `D07-010420` | 2025-06-16 | U009 (BAC) | P061 (VEGETABLE) | 120 | 139,600 | 0.03 | 16,249,440 | 3,909,840 | 6 | `source_B.csv:5210` |

### Vì sao phải giữ lại các ngoại lai này?

- Ví dụ bản ghi `D07-019277` (`quantity = 150`, `unit_price = 135,200`, `revenue = 19,266,000 VNĐ`) và `D07-039075` (`quantity = 150`, `unit_price = 139,600`, `revenue = 18,846,000 VNĐ`) đều có khóa hợp lệ trong `units/items/parties`, ngày hợp lệ, giá bán khớp dải giá sản phẩm và `discount_rate` nằm trong `[0, 1]`.
- Quy tắc Từ điển dữ liệu (Mục 2 & Mục 4) quy định rõ **không đặt ngưỡng trên cho `quantity` để tự xóa giao dịch lớn**. Đây là các đơn hàng mua sỉ/khối lượng lớn có thật trong dữ liệu bán; nếu xóa bỏ sẽ làm sai lệch nghiêm trọng tổng doanh thu, lợi nhuận gộp và tỷ lệ hoàn thành chỉ tiêu.

---

## 5. Hai Giả thuyết Kiểm chứng cho Task 4

### Giả thuyết H1: Hạn sử dụng còn lại <= 3 ngày làm tăng tỷ lệ giảm giá và làm suy giảm mạnh biên lợi nhuận gộp
- **Phát biểu:** Các giao dịch COMPLETED cận hạn (shelf_days_remaining <= 3) có discount_rate trung bình cao hơn đáng kể so với nhóm còn > 3 ngày, dẫn đến biên lợi nhuận gộp (SUM(g)/SUM(r)) của nhóm cận hạn thấp hơn rõ rệt và xuất hiện tỷ lệ đơn lỗ gộp (gross_profit < 0) cao hơn.
- **Hướng kiểm định ở Task 4:** So sánh discount_rate bình quân, biên lợi nhuận tổng SUM(g)/SUM(r), tỷ lệ đơn lỗ và cơ cấu theo category giữa hai nhóm shelf_days_remaining <= 3 và > 3.

### Giả thuyết H2: Biến động lợi nhuận gộp từ Quý III sang Quý IV/2025 tập trung ở nhóm hàng cụ thể và liên quan đến sự thay đổi tỷ trọng bán cận hạn / sản lượng
- **Phát biểu:** Sự thay đổi lợi nhuận gộp giữa Quý III (07–09/2025) và Quý IV (10–12/2025) không phân bổ đồng đều giữa các nhóm hàng (VEGETABLE, FRUIT, MEAT, DAIRY) và các cửa hàng; trong đó nhóm hàng có tỷ trọng bán cận hạn hoặc biến động sản lượng mạnh sẽ đóng góp phần lớn vào chênh lệch Q4 - Q3.
- **Hướng kiểm định ở Task 4:** Phân rã biến động lợi nhuận gộp Q4 - Q3 theo từng chiều category, store_id/region, channel và segment; đối chiếu sự dịch chuyển tỷ trọng bán cận hạn và biên lợi nhuận giữa Q3 và Q4.

*Thời gian thực thi Skill 02: 1549.0 ms.*
