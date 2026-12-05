# Skill 03 — Tính KPI & Phân tích Chẩn đoán Q3 vs Q4 (`skill_03_kpi_diagnostics`)

## 1. Mục tiêu
Tính chính xác 5 KPI chung trong Từ điển dữ liệu và KPI riêng (*Tỷ trọng bán cận hạn*) trên toàn bộ dữ liệu sạch bằng số học chính xác (`Decimal` + `ROUND_HALF_UP`), đối chiếu chỉ tiêu theo đúng cấp `(month, store_id)`, phân rã biến động lợi nhuận gộp giữa Quý III và Quý IV/2025 theo ít nhất 2 chiều, kiểm định 2 giả thuyết từ Skill 02 và so sánh nhóm giao dịch `<= 3` ngày với `> 3` ngày trong đúng giới hạn phạm vi dữ liệu.

---

## 2. Input
| Nguồn | Vai trò |
|---|---|
| `outputs/data/clean_enriched.csv` | Dữ liệu sạch đã nối danh mục & `events` |
| `targets.csv` (360 dòng) | Chỉ tiêu doanh thu theo `(month, store_id)` năm 2025 |
| `context.csv` / `context - context.csv` (360 dòng) | Bối cảnh `promo_index`, `operating_days` theo `(month, store_id)` |
| `outputs/reports/eda_summary.json` | 2 giả thuyết cần kiểm chứng từ Skill 02 |

---

## 3. Output
| Tệp đầu ra | Mô tả |
|---|---|
| `outputs/reports/kpi_summary.json` | Toàn bộ 6 KPI cấp tổng thể, cấp quý (Q1–Q4/2025), và so sánh Q3 vs Q4 kèm công thức, đơn vị, tử số/mẫu số, xử lý mẫu số `0 -> NA`. |
| `outputs/reports/kpi_monthly_store.csv` | Bảng KPI đã tổng hợp theo `(month, store_id)` và nối `targets.csv`, `context.csv` (kiểm tra khớp tổng trước/sau nối). |
| `outputs/reports/q3_vs_q4_decomposition.csv` | Bảng phân rã biến động lợi nhuận gộp (`Q4 - Q3`) theo các chiều: `category` (nhóm hàng), `store_id`/`region` (cửa hàng/vùng), `channel` (kênh), `segment` (phân khúc). |
| `outputs/reports/near_expiry_comparison.csv` | Bảng so sánh chi tiết nhóm `shelf_days_remaining <= 3` vs `shelf_days_remaining > 3`. |
| `outputs/reports/diagnostics_report.md` | Báo cáo phân tích chẩn đoán: giải thích 6 KPI, phân rã Q3 vs Q4, kết quả kiểm tra 2 giả thuyết, 3 insight dẫn số liệu và 2 đề xuất hành động cụ thể. |
| `outputs/logs/gate3_kpi_guardrail.json` | Nhật ký kiểm tra Gate 3 (công thức, đối soát tổng, ngoại lai, guardrail phạm vi). |

---

## 4. Cách gọi (CLI / Function)

### CLI
```bash
python -m src.skill_03_kpi_diagnostics --clean-csv "outputs/data/clean_enriched.csv" --input-dir "." --output-dir "outputs"
```

### Function (Python API)
```python
from src.skill_03_kpi_diagnostics import run_kpi_diagnostics

result = run_kpi_diagnostics(
    clean_enriched_path="outputs/data/clean_enriched.csv",
    input_dir=".",
    output_dir="outputs",
)
```
Trả về `SkillResult(status, gate_checks, artifacts, metrics, logs)`.

---

## 5. Công thức & Quy tắc bắt buộc
1. **Ghi nhận cấp giao dịch (`Decimal`):**
   - Với `status == "COMPLETED"`:
     $$r = \text{round}_{\text{HALF\_UP}}\big(\text{quantity} \times \text{unit\_price} \times (1 - \text{discount\_rate})\big)$$
     $$c = \text{quantity} \times \text{unit\_cost}, \quad g = r - c$$
   - Với `status` là `CANCELLED` hoặc `RETURNED`: $r = 0,\; c = 0,\; g = 0$ (không trừ doanh thu lần thứ hai).
   - `gross_margin` từng giao dịch = $g / r$ khi $r > 0$, ngược lại `NA` (chỉ dùng cho EDA/tương quan).
2. **5 KPI chung & 1 KPI riêng:**
   - **Tổng doanh thu:** $\sum r$ (VNĐ).
   - **Tổng lợi nhuận gộp:** $\sum g$ (VNĐ).
   - **Biên lợi nhuận tổng:** $\sum g / \sum r$ (khi $\sum r = 0 \rightarrow \text{NA}$). Tuyệt đối không lấy trung bình cộng biên từng giao dịch/tháng.
   - **Giá trị giao dịch hoàn tất bình quân (AOV):** $\sum r / \text{COUNT(COMPLETED)}$ (khi đếm $= 0 \rightarrow \text{NA}$).
   - **Tỷ lệ hoàn thành chỉ tiêu:** $\sum r / \sum \text{revenue\_target}$ tại cùng cấp `(month, store_id)` (gộp KPI về `(month, store_id)` trước khi nối `targets.csv`, không nhân `revenue_target` theo từng dòng giao dịch; nếu không có chỉ tiêu như tháng `2026-01` hoặc mẫu số `0` -> `NA`).
   - **Tỷ trọng bán cận hạn (KPI riêng):** $\text{COUNT(COMPLETED \& shelf\_days\_remaining} \le 3) / \text{COUNT(COMPLETED)}$.
3. **So sánh Quý III (`2025-07`..`2025-09`) vs Quý IV (`2025-10`..`2025-12`):**
   - Cùng phạm vi đơn vị.
   - Mức thay đổi $= Q4 - Q3$; tỷ lệ thay đổi $= (Q4 - Q3) / Q3$ khi $Q3 \neq 0$, ngược lại `NA`.
   - Phân rã đóng góp lợi nhuận gộp theo từng chiều riêng biệt (`category`, `store_id`/`region`, `channel`, `segment`): các nhóm trong một chiều không giao nhau và $\sum \Delta g_{\text{nhóm}} = g_{Q4} - g_{Q3}$. **Không cộng gộp đóng góp giữa hai chiều khác nhau.**
4. **Giới hạn phạm vi (Scope Guardrail):**
   - **Không** tính tỷ lệ hủy hàng hoặc vòng quay tồn kho (do thiếu dữ liệu nhập, tồn, hủy).
   - Khi so sánh `<= 3` ngày vs `> 3` ngày, chỉ kết luận trên hành vi bán, giảm giá, doanh thu, lợi nhuận gộp và hoàn trả giao dịch đã quan sát.
   - Mọi hành động đề xuất phải nêu rõ: **đối tượng, cách thực hiện, KPI theo dõi và giới hạn**.

---

## 6. Điều kiện kiểm tra (Pass/Fail Gate — Gate 3)
- **PASS:**
  1. Phép tính `r` dùng `Decimal` + `ROUND_HALF_UP` (kiểm tra mẫu `10.5 -> 11`).
  2. Tổng doanh thu & số giao dịch cấp tháng–cửa hàng khớp 100% trước/sau nối `targets.csv` và `context.csv`.
  3. Tổng chênh lệch lợi nhuận gộp từng chiều phân rã khớp chính xác tuyệt đối với `Q4_GP - Q3_GP`.
  4. Mọi trường hợp mẫu số `0` hoặc thiếu chỉ tiêu trả về `NA` kèm giải thích.
  5. Không vi phạm Scope Guardrail (0 từ khóa/chỉ số bị cấm về tồn kho/hủy hàng).
- **FAIL:** Bất kỳ sai lệch đối soát hoặc vi phạm guardrail -> `STOP`, không cho phép xuất báo cáo cuối.
