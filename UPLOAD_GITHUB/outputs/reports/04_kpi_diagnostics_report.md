# Báo cáo Tính KPI & Phân tích Chẩn đoán Q3 vs Q4/2025 (Task 4 — Skill 03)

- **Trạng thái Gate 3:** `PASS`
- **Phạm vi dữ liệu:** Toàn bộ **45,120** giao dịch sạch năm 2025 (Quý III: **11,429** dòng; Quý IV: **11,326** dòng).
- **Quy ước tính toán:** Toàn bộ phép cộng/trừ doanh thu, giá vốn, lợi nhuận gộp thực hiện bằng `Decimal` + `ROUND_HALF_UP`; `CANCELLED` và `RETURNED` ghi nhận `r = 0, c = 0, g = 0`; mẫu số bằng `0` trả về `NA`; tỷ lệ tổng luôn tính từ tổng tử / tổng mẫu.

---

## 1. Bảng Định nghĩa & Ý nghĩa 6 KPI Chuẩn

| STT | Tên KPI | Công thức | Đơn vị | Cấp dữ liệu | Tử số / Mẫu số | Xử lý mẫu số = 0 | Ý nghĩa với *Tươi Mỗi Ngày* |
|---:|---|---|---|---|---|---|---|
| 1 | **Tổng doanh thu** | `SUM(r)` | VNĐ | Giao dịch (`COMPLETED` có `r > 0`; `CANCELLED/RETURNED = 0`) | Tổng tiền bán thực thu sau giảm giá (chưa VAT) | Không có mẫu số | Đo quy mô tiền thu về từ hoạt động bán hàng thực tế. |
| 2 | **Tổng lợi nhuận gộp** | `SUM(g) = SUM(r - c)` | VNĐ | Giao dịch | Tổng doanh thu trừ tổng giá vốn trực tiếp | Không có mẫu số | Phản ánh phần tiền còn lại sau giá vốn hàng bán để bù đắp chi phí vận hành. |
| 3 | **Biên lợi nhuận** | `SUM(g) / SUM(r)` | % | Tổng hợp kỳ / nhóm (từ tổng tử & tổng mẫu) | Tử: `SUM(g)`; Mẫu: `SUM(r)` | Trả về `NA` và giải thích không phát sinh doanh thu | Đo hiệu quả sinh lời trên mỗi đồng doanh thu, chịu tác động trực tiếp từ `discount_rate`. |
| 4 | **Giá trị giao dịch hoàn tất bình quân (AOV)** | `SUM(r) / COUNT(COMPLETED)` | VNĐ/giao dịch | Giao dịch `COMPLETED` | Tử: `SUM(r)`; Mẫu: `COUNT(COMPLETED)` | Trả về `NA` nếu không có đơn hoàn tất | Đo quy mô giỏ hàng trung bình mỗi đơn giao thành công. |
| 5 | **Tỷ lệ hoàn thành chỉ tiêu** | `SUM(r) / SUM(revenue_target)` | % | Cấp `(month, store_id)` trước khi cộng tổng | Tử: `SUM(r)`; Mẫu: `SUM(revenue_target)` | Trả về `NA` nếu không có chỉ tiêu (VD: tháng `2026-01`) hoặc `target = 0` | Đo mức độ đạt kế hoạch doanh thu được giao cho từng cửa hàng/tháng và toàn chuỗi. |
| 6 | **Tỷ trọng bán cận hạn (KPI riêng)** | `COUNT(COMPLETED & shelf_days <= 3) / COUNT(COMPLETED)` | % | Giao dịch `COMPLETED` | Tử: số đơn `COMPLETED` có `shelf_days_remaining <= 3`; Mẫu: tổng `COMPLETED` | Trả về `NA` nếu `COUNT(COMPLETED) = 0` | Theo dõi áp lực bán hàng sắp hết hạn (≤ 3 ngày) và rủi ro xói mòn biên lợi nhuận do giảm giá sâu. |

---

## 2. Kết quả 6 KPI: Toàn năm 2025, Quý III vs Quý IV

| KPI | Đơn vị | Toàn năm 2025 | Quý III (07–09/2025) | Quý IV (10–12/2025) | Chênh lệch (Q4 - Q3) | Tỷ lệ thay đổi ((Q4-Q3)/Q3) |
|---|---|---:|---:|---:|---:|---:|
| **Tổng doanh thu** | VNĐ | 11,885,129,350 | 3,080,606,126 | 2,642,238,330 | -438,367,796 | -14.23% |
| **Tổng lợi nhuận gộp** | VNĐ | 2,317,100,698 | 640,899,766 | 390,332,128 | -250,567,638 | -39.10% |
| **Biên lợi nhuận** | % | 19.50 | 20.80 | 14.77 | -6.03 điểm % | -28.99% |
| **Giá trị giao dịch hoàn tất bình quân (AOV)** | VNĐ/giao dịch | 298,366.45 | 303,000.50 | 270,527.11 | -32,473.39 | -10.72% |
| **Tỷ lệ hoàn thành chỉ tiêu** | % | 96.85 | 98.10 | 96.60 | -1.5 điểm % | -1.53% |
| **Tỷ trọng bán cận hạn (<= 3 ngày)** | % | 26.13 | 25.88 | 26.30 | 0.42 điểm % | 1.62% |

- **Số giao dịch bổ trợ:** Toàn năm: 45,120 đơn sạch (`COMPLETED`: 39,834; `CANCELLED`: 3,042; `RETURNED`: 2,244). Quý III: 10,167 đơn hoàn tất; Quý IV: 9,767 đơn hoàn tất.

---

## 3. Phân rã Biến động Lợi nhuận gộp Q3 -> Q4 theo 5 Chiều Độc lập (Gate 3)

Tổng biến động lợi nhuận gộp toàn chuỗi: **ΔGP = GP_Q4 - GP_Q3 = 390,332,128 - 640,899,766 = -250,567,638 VNĐ**.

### Bảng đối soát tổng từng chiều riêng lẻ (Gate 3)

| Chiều phân tích | Số nhóm không giao nhau | Tổng ΔGP cộng lại (VNĐ) | Khớp ΔGP toàn chuỗi |
|---|---:|---:|:---:|
| 1. Nhóm hàng (`category`) | 4 | -250,567,638 | KHỚP 100% |
| 2. Cửa hàng (`store_id`) | 30 | -250,567,638 | KHỚP 100% |
| 3. Vùng (`region`) | 3 | -250,567,638 | KHỚP 100% |
| 4. Kênh bán (`channel`) | 3 | -250,567,638 | KHỚP 100% |
| 5. Phân khúc (`segment`) | 3 | -250,567,638 | KHỚP 100% |

*(Lưu ý: Tuyệt đối không cộng gộp đóng góp của các chiều khác nhau thành một tổng.)*

### 3.1 Chiều 1 — Theo Nhóm hàng (`category`)

| Nhóm hàng | GP Q3 (VNĐ) | GP Q4 (VNĐ) | ΔGP (Q4 - Q3) | % Thay đổi | Tỷ trọng đóng góp ΔGP | Biên LN Q3 -> Q4 | Tỷ trọng cận hạn Q3 -> Q4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| **VEGETABLE** | 165,077,249 | 64,699,171 | -100,378,078 | -60.81% | 40.06% | 20.93% -> 13.84% | 24.60% -> 26.18% |
| **MEAT** | 163,122,906 | 109,023,281 | -54,099,625 | -33.16% | 21.59% | 21.05% -> 15.13% | 26.58% -> 25.83% |
| **DAIRY** | 157,951,619 | 106,903,214 | -51,048,405 | -32.32% | 20.37% | 20.78% -> 14.58% | 25.75% -> 26.77% |
| **FRUIT** | 154,747,992 | 109,706,462 | -45,041,530 | -29.11% | 17.98% | 20.45% -> 15.22% | 26.64% -> 26.44% |

### 3.2 Chiều 2 — Theo Cửa hàng (`store_id`) — Top 10 kéo giảm mạnh nhất & Top 5 cửa hàng ít giảm/tăng nhất

| Cửa hàng | Vùng | GP Q3 (VNĐ) | GP Q4 (VNĐ) | ΔGP (Q4 - Q3) | % Thay đổi | Tỷ trọng đóng góp ΔGP | Tỷ trọng cận hạn Q3 -> Q4 |
|---|---|---:|---:|---:|---:|---:|---:|
| `U023` (Cửa hàng 23) | NAM | 23,894,990 | 9,433,226 | -14,461,764 | -60.52% | 5.77% | 25.60% -> 28.66% |
| `U017` (Cửa hàng 17) | NAM | 21,194,115 | 7,118,583 | -14,075,532 | -66.41% | 5.62% | 22.57% -> 26.73% |
| `U008` (Cửa hàng 08) | NAM | 24,469,057 | 11,415,938 | -13,053,119 | -53.35% | 5.21% | 27.54% -> 25.44% |
| `U029` (Cửa hàng 29) | NAM | 20,819,724 | 8,177,673 | -12,642,051 | -60.72% | 5.05% | 24.38% -> 28.01% |
| `U020` (Cửa hàng 20) | NAM | 23,445,149 | 10,824,581 | -12,620,568 | -53.83% | 5.04% | 24.48% -> 25.57% |
| `U012` (Cửa hàng 12) | BAC | 25,493,997 | 12,984,051 | -12,509,946 | -49.07% | 4.99% | 25.87% -> 26.32% |
| `U005` (Cửa hàng 05) | NAM | 19,971,476 | 8,696,861 | -11,274,615 | -56.45% | 4.50% | 29.23% -> 26.84% |
| `U026` (Cửa hàng 26) | NAM | 22,755,624 | 11,537,303 | -11,218,321 | -49.30% | 4.48% | 22.68% -> 28.06% |
| `U002` (Cửa hàng 02) | NAM | 19,403,839 | 9,709,266 | -9,694,573 | -49.96% | 3.87% | 24.27% -> 29.64% |
| `U014` (Cửa hàng 14) | NAM | 19,659,694 | 10,359,378 | -9,300,316 | -47.31% | 3.71% | 28.83% -> 23.88% |
| `U030` (Cửa hàng 30) | BAC | 20,617,046 | 15,877,441 | -4,739,605 | -22.99% | 1.89% | 29.08% -> 24.69% |
| `U007` (Cửa hàng 07) | TRUNG | 18,432,068 | 13,868,084 | -4,563,984 | -24.76% | 1.82% | 28.39% -> 29.79% |
| `U018` (Cửa hàng 18) | BAC | 19,688,295 | 15,288,389 | -4,399,906 | -22.35% | 1.76% | 23.93% -> 25.85% |
| `U015` (Cửa hàng 15) | BAC | 18,631,589 | 14,363,765 | -4,267,824 | -22.91% | 1.70% | 28.05% -> 24.40% |
| `U001` (Cửa hàng 01) | TRUNG | 20,481,717 | 18,533,800 | -1,947,917 | -9.51% | 0.78% | 28.02% -> 25.85% |

### 3.3 Chiều 3 — Theo Vùng (`region`)

| Vùng | GP Q3 (VNĐ) | GP Q4 (VNĐ) | ΔGP (Q4 - Q3) | % Thay đổi | Tỷ trọng đóng góp ΔGP | Biên LN Q3 -> Q4 | Tỷ trọng cận hạn Q3 -> Q4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| **NAM** | 215,407,793 | 98,330,591 | -117,077,202 | -54.35% | 46.72% | 21.02% -> 11.22% | 25.46% -> 26.83% |
| **BAC** | 215,053,388 | 145,748,746 | -69,304,642 | -32.23% | 27.66% | 20.73% -> 16.55% | 25.71% -> 25.25% |
| **TRUNG** | 210,438,585 | 146,252,791 | -64,185,794 | -30.50% | 25.62% | 20.66% -> 16.51% | 26.46% -> 26.83% |

### 3.4 Chiều 4 & 5 — Theo Kênh (`channel`) và Phân khúc (`segment`)

| Chiều | Nhóm | GP Q3 (VNĐ) | GP Q4 (VNĐ) | ΔGP (Q4 - Q3) | Tỷ trọng đóng góp ΔGP | Biên LN Q3 -> Q4 | Tỷ trọng cận hạn Q3 -> Q4 |
|---|---|---:|---:|---:|---:|---:|---:|
| Kênh | `PHONE` | 218,577,499 | 29,470,340 | -189,107,159 | 75.47% | 20.79% -> 3.99% | 26.85% -> 27.11% |
| Kênh | `STORE` | 213,491,618 | 181,943,754 | -31,547,864 | 12.59% | 20.99% -> 19.12% | 25.51% -> 26.24% |
| Kênh | `APP` | 208,830,649 | 178,918,034 | -29,912,615 | 11.94% | 20.63% -> 18.79% | 25.26% -> 25.63% |
| Phân khúc | `NEW` | 215,461,628 | 125,266,854 | -90,194,774 | 36.00% | 21.00% -> 14.29% | 25.44% -> 26.52% |
| Phân khúc | `REGULAR` | 216,221,242 | 129,350,809 | -86,870,433 | 34.67% | 21.10% -> 14.86% | 26.01% -> 25.84% |
| Phân khúc | `PRIORITY` | 209,216,896 | 135,714,465 | -73,502,431 | 29.33% | 20.32% -> 15.15% | 26.19% -> 26.53% |

---

## 4. So sánh Giao dịch Cận hạn (`shelf_days_remaining <= 3`) vs Còn hạn dài (`> 3`)

| Chỉ số so sánh | Cận hạn (`<= 3` ngày) | Còn hạn (`> 3` ngày) | Nhận xét |
|---|---:|---:|---|
| Tổng giao dịch sạch (gồm COMPLETED/CANCELLED/RETURNED) | 11,817 | 33,303 | — |
| Giao dịch `COMPLETED` (% trên tổng `COMPLETED`) | 10,410 (26.13%) | 29,424 (73.87%) | Nhóm `<= 3` chiếm hơn 1/4 số đơn hoàn tất |
| Tỷ lệ `RETURNED` (trên tổng giao dịch sạch từng nhóm) | **4.85%** (573 đơn) | **5.02%** (1,671 đơn) | Tương đương giữa hai nhóm (chênh -0.17 điểm %) |
| Tỷ lệ `CANCELLED` (trên tổng giao dịch sạch từng nhóm) | 7.06% (834 đơn) | 6.63% (2,208 đơn) | Gần tương đương giữa hai nhóm |
| Tổng doanh thu (`COMPLETED`, VNĐ) | 2,639,640,972 | 9,245,488,378 | — |
| Tổng lợi nhuận gộp (`COMPLETED`, VNĐ) | 130,336,460 | 2,186,764,238 | Nhóm cận hạn tạo ra chưa tới 6% tổng GP dù chiếm >21% doanh thu |
| **Biên lợi nhuận (`SUM(g)/SUM(r)`)** | **4.94%** | **23.65%** | Thấp hơn tới **18.71 điểm %** |
| AOV (`SUM(r)/COUNT(COMPLETED)`, VNĐ) | 253,567.82 | 314,215.89 | AOV thấp hơn chủ yếu do giảm giá sâu hơn |
| **Tỷ lệ giảm giá bình quân** | **25.92%** | **7.91%** | Cao gấp hơn 3,2 lần nhóm còn hạn dài |
| Số đơn `COMPLETED` lỗ gộp (`gross_profit < 0`) | **2,527** (24.27%) | **176** (0.60%) | Toàn bộ rủi ro bán dưới giá vốn tập trung ở nhóm cận hạn |
| Điểm sự kiện TB (`event_score_mean`, `COMPLETED` có sự kiện) | 2.9860 (7,925 đơn) | 3.0012 (22,150 đơn) | Điểm giả lập phản hồi sự kiện `QUALITY_REPORT` |

---

## 5. Kết quả Kiểm chứng 2 Giả thuyết (H1 & H2)

### Giả thuyết H1 — Kết luận: **Ủng hộ hoàn toàn**
- **Giảm giá (`discount_rate`):** Nhóm `<= 3` ngày bình quân **25.92%** so với **7.91%** ở nhóm `> 3` ngày (Welch z = `256.98`, `p = 0.000e+00`).
- **Biên lợi nhuận & Đơn lỗ gộp:** Biên lợi nhuận tổng `SUM(g)/SUM(r)` sụt từ **23.65%** xuống chỉ còn **4.94%** (Welch z trên biên từng đơn = `-181.83`, `p = 0.000e+00`), với **2,527** đơn bán lỗ gộp (**24.27%** số đơn cận hạn) so với 176 đơn (0.60%) ở nhóm còn hạn > 3 ngày.

### Giả thuyết H2 — Kết luận: **Ủng hộ phần lớn (kèm phát hiện 3 động lực cốt lõi)**
- **Mức độ tập trung theo nhóm hàng & cửa hàng/vùng:** Biến động lợi nhuận gộp Q3 -> Q4 (**-250,567,638 VNĐ**) tập trung rõ rệt vào nhóm **`VEGETABLE`** (ΔGP = **-100,378,078 VNĐ**, chiếm **40.06%** tổng mức giảm) và vùng **`NAM`** (ΔGP = **-117,077,202 VNĐ**, chiếm **46.72%**; riêng Top 5 cửa hàng giảm sâu nhất đều thuộc vùng `NAM`, đứng đầu là **`U023`** với ΔGP = **-14,461,764 VNĐ**).
- **3 động lực thực tế lý giải cú rơi lợi nhuận gộp Q4:**
  1. **Không phải do tăng tỷ trọng số đơn cận hạn (chỉ tăng nhẹ 25.88% -> 26.30%), mà do nới sâu mức giảm giá trong Q4:** Ở nhóm `<= 3` ngày, giảm giá bình quân tăng từ **24.83%** (Q3) lên **29.22%** (Q4), đẩy biên lợi nhuận nhóm cận hạn từ +6.71% xuống **âm -1.08%** (-6,650,751 VNĐ). Nhóm `> 3` ngày cũng tăng giảm giá từ **6.87%** lên **11.18%** (biên giảm từ 24.82% xuống 19.60%).
  2. **Sụt giảm sản lượng đột biến ở nhóm `VEGETABLE`:** Sản lượng bán `VEGETABLE` giảm **37.72%** (`8,242` -> `5,133` đơn vị), trong khi 3 nhóm còn lại giữ sản lượng gần như ổn định.
  3. **Tăng giá vốn đơn vị tại vùng `NAM`:** Giá vốn đơn vị bình quân vùng `NAM` tăng **+5.78%** (`77,826` -> `82,324` VNĐ) trong khi giá bán bình quân không tăng tương ứng, khiến biên Q4 vùng `NAM` tụt xuống 11.22% (so với ~16.5% ở `BAC` và `TRUNG`).

---

## 6. Giới hạn Dữ liệu & Tuân thủ Phạm vi (Scope Guardrail)

> [!WARNING]
> **Giới hạn bắt buộc của bộ dữ liệu Đề 07:**
> - Bộ dữ liệu chỉ bao phủ **giao dịch bán** (`COMPLETED`, `CANCELLED`, `RETURNED`). **Không có dữ liệu nhập hàng, tồn kho đầu/cuối kỳ hoặc biên bản hủy hàng.**
> - Vì vậy, báo cáo **tuyệt đối không tính tỷ lệ hủy hàng (spoilage/shrinkage rate) hay vòng quay tồn kho (inventory turnover)**, và không kết luận giảm giá cận hạn đã giải phóng được bao nhiêu % hàng tồn.
> - Điểm `event_score` là dữ liệu giả lập phản hồi quy trình, không dùng để suy ra chất lượng nhân viên.

*Biểu đồ minh họa: `outputs/charts/05_q3_q4_gp_contribution.png` | Thời gian chạy Skill 03: 1120.45 ms.*
