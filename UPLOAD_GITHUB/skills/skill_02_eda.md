# Skill 02 — Khám phá Dữ liệu (EDA) & Hình thành Giả thuyết (`skill_02_eda`)

## 1. Mục tiêu
Thực hiện phân tích khám phá dữ liệu (EDA) trên tập dữ liệu sạch đã nối danh mục, tính thống kê mô tả doanh thu giao dịch `COMPLETED`, trực quan hóa tối thiểu 4 biểu đồ, phân tích tương quan giữa `shelf_days_remaining` và `discount_rate`, kiểm tra các ngoại lai hợp lệ và đề xuất 2 giả thuyết có thể kiểm chứng cho Skill 03.

---

## 2. Input
| Nguồn | Vai trò |
|---|---|
| `outputs/data/clean_enriched.csv` | Dữ liệu sạch đã chuẩn hóa và nối `units`, `items`, `parties`, `events` |
| `outputs/logs/gate2_reconciliation.json` | Xác nhận Gate 2 đã `PASS` trước khi chạy EDA |

---

## 3. Output
| Tệp đầu ra | Mô tả |
|---|---|
| `outputs/reports/eda_summary.json` | Kết quả số liệu EDA: bảng thống kê mô tả (`N`, `mean`, `median`, `std` với `ddof=1`, `min`, `max`, `P25`, `P75`), tương quan Pearson & Spearman, số cặp hợp lệ, danh sách ngoại lai lớn nhất. |
| `outputs/reports/eda_report.md` | Diễn giải ý nghĩa từng chỉ số trong bối cảnh đề, giải thích chênh lệch `mean` vs `median`, mức phân tán `std`, lý do chọn hệ số tương quan, phân tích >= 2 ngoại lai và phát biểu 2 giả thuyết kiểm chứng. |
| `outputs/charts/01_revenue_distribution.png` | Biểu đồ 1 — Phân phối doanh thu mỗi giao dịch `COMPLETED` (histogram / boxplot thể hiện độ lệch phải và ngoại lai). |
| `outputs/charts/02_monthly_trend_2025.png` | Biểu đồ 2 — Xu hướng doanh thu và lợi nhuận gộp theo tháng năm 2025 (làm nổi bật giai đoạn Q3 vs Q4). |
| `outputs/charts/03_group_comparison.png` | Biểu đồ 3 — So sánh doanh thu / lợi nhuận gộp theo nhóm hàng (`category`) và vùng (`region`). |
| `outputs/charts/04_shelf_days_vs_discount.png` | Biểu đồ 4 — Quan hệ hai biến giữa `shelf_days_remaining` và `discount_rate` (kèm xu hướng nhóm `<= 3` ngày vs `> 3` ngày). |

---

## 4. Cách gọi (CLI / Function)

### CLI
```bash
python -m src.skill_02_eda --input-csv "outputs/data/clean_enriched.csv" --output-dir "outputs" --std-ddof 1
```

### Function (Python API)
```python
from src.skill_02_eda import run_eda

result = run_eda(
    clean_enriched_path="outputs/data/clean_enriched.csv",
    output_dir="outputs",
    ddof=1,
)
```
Trả về `SkillResult(status, gate_checks, artifacts, metrics, logs)`.

---

## 5. Quy tắc phân tích & tính toán
1. **Tập quan sát cho thống kê mô tả:** Chỉ lọc giao dịch có `status == "COMPLETED"`. Doanh thu mỗi giao dịch `r = round(quantity * unit_price * (1 - discount_rate))` tính bằng `Decimal` (`ROUND_HALF_UP`), đơn vị: **VNĐ**.
2. **Chỉ số bắt buộc:**
   - Số quan sát (`N`), `mean`, `median`, độ lệch chuẩn `std` (ghi rõ quy ước: **mẫu `ddof=1`**, nhất quán toàn bài), `min`, `max`, `P25`, `P75`.
   - Không chỉ nêu định nghĩa sách giáo khoa: dùng chính số liệu bài làm để giải thích vì sao `mean` lệch so với `median` (tác động của các đơn hàng số lượng lớn/ngoại lai hợp lệ) và `std` phản ánh độ phân tán ra sao.
3. **Phân tích quan hệ hai biến (`shelf_days_remaining` vs `discount_rate`):**
   - Dùng **toàn bộ** giao dịch `COMPLETED` có đủ cả hai giá trị hợp lệ; công bố rõ `n_valid_pairs`.
   - Tính cả Pearson (`r`) và Spearman (`rho`), chọn một hệ số chính (VD: Spearman nếu dữ liệu rời rạc/phi tuyến/nhiều điểm đồng hạng ở `shelf_days_remaining` 0–14 và có phân tầng ngưỡng `<= 3` ngày) và giải thích lý do lựa chọn, chiều liên hệ, mức độ mạnh/yếu, và **giới hạn của hệ số tương quan** (không đồng nghĩa quan hệ nhân quả).
4. **Kiểm tra ngoại lai:** Soi chi tiết ít nhất 2 giao dịch ngoại lai hợp lệ (VD: đơn hàng `quantity` cao bất thường trong tập sạch), đối chiếu toàn bộ quy tắc miền để xác nhận hợp lệ và đánh giá ảnh hưởng lên `mean`, `std`.
5. **Hình thành 2 giả thuyết kiểm chứng:**
   - **Giả thuyết H1 (liên quan hạn sử dụng còn lại & giảm giá / biên lợi nhuận):** Giao dịch cận hạn (`shelf_days_remaining <= 3`) có `discount_rate` cao hơn đáng kể và kéo `gross_margin` xuống thấp hơn nhóm `> 3` ngày.
   - **Giả thuyết H2 (liên quan cơ cấu mặt hàng / cửa hàng & biến động Q3 -> Q4):** Biến động lợi nhuận gộp giữa Quý III và Quý IV/2025 tập trung ở một số nhóm hàng (`category`) hoặc cửa hàng/kênh cụ thể do thay đổi tỷ trọng bán cận hạn hoặc sản lượng/biên lợi nhuận.

---

## 6. Điều kiện kiểm tra (Pass/Fail Gate)
- **PASS:**
  1. Gate 2 trước đó ở trạng thái `PASS`.
  2. Thống kê mô tả tính trên 100% giao dịch `COMPLETED` (không lấy mẫu), có đủ 8 đại lượng và ghi rõ `ddof=1`.
  3. Xuất thành công >= 4 tệp biểu đồ hợp lệ (không rỗng) trong `outputs/charts/`.
  4. Tương quan công bố đúng `n_valid_pairs`, giải thích rõ lựa chọn Pearson/Spearman và giới hạn.
  5. Có tối thiểu 2 ngoại lai được kiểm tra và 2 giả thuyết phát biểu rõ ràng để Skill 03 kiểm định.
- **FAIL:** Thiếu biểu đồ, sai tập lọc `COMPLETED`, thiếu quy ước `ddof`, hoặc tính toán từ mẫu con -> `STOP`.
