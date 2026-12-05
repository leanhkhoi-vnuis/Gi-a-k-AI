# Báo cáo Điều hành: Phân tích Hiệu quả Bán hàng & Rủi ro Hạn sử dụng (DA301 — Đề 07)

**Doanh nghiệp giả lập:** Chuỗi thực phẩm *Tươi Mỗi Ngày*  
**Kỳ phân tích:** Toàn năm 2025, trọng tâm Quý III (07–09/2025) so với Quý IV (10–12/2025)  
**Nguồn số liệu đối chứng:** Toàn bộ `48.480` dòng giao dịch thô (`source_A.csv` + `source_B.csv`) và `72.485` dòng sự kiện (`events.csv`), đã làm sạch còn `45.120` dòng hợp lệ (`39.834` đơn `COMPLETED`, `3.042` đơn `CANCELLED`, `2.244` đơn `RETURNED`) và kiểm chứng độc lập khớp 100%.

---

## 1. Tóm tắt Bối cảnh & Giới hạn Phạm vi Dữ liệu

Ban Giám đốc chuỗi *Tươi Mỗi Ngày* đặt mục tiêu làm rõ cửa hàng và nhóm hàng nào đóng góp vào thay đổi lợi nhuận gộp giữa Quý III và Quý IV/2025, đồng thời đánh giá đặc điểm nhóm giao dịch cận hạn (`shelf_days_remaining <= 3`) cùng tuổi hạn sử dụng tại ngày bán và tỷ lệ trả lại.

> [!WARNING]
> **Giới hạn bắt buộc của bộ dữ liệu:**
> - Toàn bộ dữ liệu được cấp chỉ bao phủ **giao dịch bán hàng** (`COMPLETED`, `CANCELLED`, `RETURNED`). **Không có dữ liệu nhập kho, tồn kho đầu/cuối kỳ hoặc biên bản hàng hủy.**
> - Do đó, báo cáo **tuyệt đối không tính tỷ lệ hủy hàng (shrinkage/spoilage rate) hay vòng quay tồn kho (inventory turnover)**, và không suy diễn mức giảm giá cận hạn đã giải phóng được bao nhiêu phần trăm hàng tồn.
> - Điểm `event_score` (1–5) thuộc sự kiện `QUALITY_REPORT` là dữ liệu giả lập phản hồi quy trình, không dùng để đánh giá năng lực nhân viên; `promo_index` (0–10) là chỉ số bối cảnh tháng–cửa hàng, không phải tỷ lệ giảm giá trực tiếp.

---

## 2. Giải thích các Chỉ số Chính đã Tính

### 2.1 Thống kê mô tả doanh thu giao dịch `COMPLETED` (`N = 39.834`, đơn vị: VNĐ)
- **Giá trị trung bình (`mean`) = `298.366,45 VNĐ` | Trung vị (`median`) = `258.084,00 VNĐ`:** `mean` cao hơn `median` `+40.282,45 VNĐ` (1,16 lần) do phân phối doanh thu lệch phải mạnh bởi **74** giao dịch mua số lượng lớn hợp lệ (`quantity > 7`, tối đa `150` đơn vị/đơn; `max = 19.266.000 VNĐ`). Khi tạm tách 74 đơn ngoại lai này, `mean` giảm xuống `285.292,82 VNĐ`.
- **Độ lệch chuẩn mẫu (`std`, quy ước `ddof=1`) = `397.216,79 VNĐ` (`min = 34.450`, `P25 = 142.936,00`, `P75 = 393.432,00`, `max = 19.266.000`):** Độ phân tán rất rộng (`CV = 133,1%`), phản ánh sự tồn tại song song giữa đơn bán lẻ phổ thông (75% đơn ≤ `393.432 VNĐ`) và các đơn hàng sỉ/khối lượng lớn hợp lệ cần được giữ nguyên trong tính toán.
- **Tương quan `shelf_days_remaining` vs `discount_rate` (`n = 39.834` cặp hợp lệ):** Chọn **Spearman $\rho = -0,5555$** (`p < 0,001`; Pearson $r = -0,6000$) làm thước đo chính vì tuổi hạn sử dụng là biến nguyên rời rạc (`0–14` ngày) và giảm giá nhảy bậc phi tuyến tại ngưỡng `<= 3` ngày. Quan hệ nghịch chiều ở mức trung bình khá đến mạnh cho thấy hàng càng sát hạn càng được giảm giá sâu, tuy nhiên không chứng minh quan hệ nhân quả và không phản ánh tồn kho.

### 2.2 Bộ 6 KPI Chuẩn (Decimal + `ROUND_HALF_UP`, `CANCELLED`/`RETURNED` = `0`, mẫu số `0 -> NA`)

| STT | KPI | Đơn vị | Toàn năm 2025 | Quý III (07–09/2025) | Quý IV (10–12/2025) | Biến động (`Q4 - Q3`) |
|---:|---|---|---:|---:|---:|---:|
| 1 | Tổng doanh thu `SUM(r)` | VNĐ | **11.885.129.350** | **3.080.606.126** | **2.642.238.330** | **-438.367.796** (-14,23%) |
| 2 | Tổng lợi nhuận gộp `SUM(g)` | VNĐ | **2.317.100.698** | **640.899.766** | **390.332.128** | **-250.567.638** (-39,10%) |
| 3 | Biên lợi nhuận `SUM(g)/SUM(r)` | % | **19,50%** | **20,80%** | **14,77%** | **-6,03 điểm %** (-28,99%) |
| 4 | AOV `SUM(r)/COUNT(COMPLETED)` | VNĐ/đơn | **298.366,45** | **303.000,50** | **270.527,11** | **-32.473,39** (-10,72%) |
| 5 | Hoàn thành chỉ tiêu (cấp tháng–cửa hàng) | % | **96,85%** | **98,10%** | **96,60%** | **-1,50 điểm %** (-1,53%) |
| 6 | Tỷ trọng bán cận hạn (`<= 3` ngày) | % | **26,13%** | **25,88%** | **26,30%** | **+0,42 điểm %** (+1,62%) |

*(Ghi chú: Tỷ trọng bán cận hạn tăng nhẹ giữa Q3 và Q4, trong khi doanh thu và đặc biệt là lợi nhuận gộp suy giảm sâu ở Q4.)*

---

## 3. Ba Insight Trọng tâm (Dẫn số liệu kiểm chứng)

### Insight 1 — Biến động lợi nhuận gộp Q3 → Q4 (`-250.567.638 VNĐ`, `-39,10%`) tập trung mạnh vào nhóm `VEGETABLE`, vùng `NAM` và kênh `PHONE`
- **Theo nhóm hàng (`category`):** `VEGETABLE` là nhóm kéo giảm mạnh nhất với `ΔGP = -100.378.078 VNĐ` (`165.077.249 → 64.699.171 VNĐ`, giảm `-60,81%`), chiếm tới **40,06%** tổng mức giảm toàn chuỗi, do sản lượng bán Q4 sụt **37,72%** (`8.242 → 5.133` đơn vị) và biên lợi nhuận rơi từ `20,93%` xuống `13,84%`. Ba nhóm còn lại (`MEAT`, `DAIRY`, `FRUIT`) giữ sản lượng gần như ổn định và đóng góp lần lượt `21,59%`, `20,37%`, `17,98%`.
- **Theo vùng & cửa hàng (`region`, `store_id`):** Vùng `NAM` giảm `-117.077.202 VNĐ` (`-54,35%`), chiếm **46,72%** tổng mức giảm toàn chuỗi (vượt xa `BAC` `27,66%` và `TRUNG` `25,62%`), chủ yếu do giá vốn đơn vị bình quân vùng `NAM` tăng **+5,78%** (`77.826 → 82.324 VNĐ`) khiến biên Q4 vùng `NAM` rơi xuống `11,22%`. **Cả 5 cửa hàng kéo giảm mạnh nhất chuỗi đều thuộc vùng `NAM`**: `U023` (`-14.461.764 VNĐ`), `U017` (`-14.075.532 VNĐ`), `U008` (`-13.053.119 VNĐ`), `U029` (`-12.642.051 VNĐ`) và `U020` (`-12.620.568 VNĐ`).
- **Theo kênh bán (`channel`):** Kênh `PHONE` đóng góp tới **75,47%** mức giảm toàn chuỗi (`ΔGP = -189.107.159 VNĐ`, từ `218.577.499` xuống còn `29.470.340 VNĐ`), với biên lợi nhuận sụt từ `20,79%` xuống chỉ còn `3,99%` khi mức giảm giá bình quân trên kênh `PHONE` tăng hơn gấp đôi từ `11,63%` (Q3) lên `25,75%` (Q4) — trong khi `STORE` (`11,48% → 11,57%`) và `APP` (`11,44% → 11,37%`) hầu như không đổi.

### Insight 2 — Chiết khấu sâu ở giao dịch cận hạn (`<= 3` ngày) xói mòn nghiêm trọng biên lợi nhuận và tạo ra `2.527` đơn bán dưới giá vốn
- Trong cả năm 2025, nhóm cận hạn (`<= 3` ngày) có `10.410` đơn `COMPLETED` (chiếm **26,13%** tổng đơn hoàn tất) và mang lại `2.639.640.972 VNĐ` doanh thu (`22,21%` tổng doanh thu), nhưng chỉ đóng góp **`130.336.460 VNĐ` lợi nhuận gộp** (`5,62%` tổng lợi nhuận gộp toàn chuỗi).
- Nguyên nhân trực tiếp là mức giảm giá bình quân ở nhóm cận hạn cao gấp **> 3,2 lần** nhóm còn hạn dài (`25,92%` so với `7,91%`), kéo biên lợi nhuận `SUM(g)/SUM(r)` xuống chỉ còn **`4,94%`** (so với **`23,65%`** ở nhóm `> 3` ngày, chênh lệch `-18,71 điểm %`) và làm phát sinh **`2.527` đơn `COMPLETED` bị lỗ gộp** (`gross_profit < 0`), chiếm **`24,27%`** số đơn cận hạn (so với chỉ `176` đơn / `0,60%` ở nhóm `> 3` ngày).
- Riêng trong Quý IV/2025, khi mức giảm giá bình quân của nhóm cận hạn bị đẩy từ `24,83%` (Q3) lên **`29,22%`** (Q4), biên lợi nhuận của toàn bộ nhóm giao dịch cận hạn chuyển sang **âm `-1,08%`** (lỗ gộp `-6.650.751 VNĐ` trên `2.569` đơn).

### Insight 3 — Hàng trả lại (`RETURNED`) và điểm phản hồi (`event_score_mean`) không phải nguyên nhân chính gây suy giảm lợi nhuận
- Tỷ lệ đơn `RETURNED` trên tổng giao dịch sạch của nhóm cận hạn (`<= 3` ngày) là **`4,85%`** (`573 / 11.817` đơn), gần như tương đương (thậm chí thấp hơn nhẹ `0,17 điểm %`) so với nhóm còn hạn dài (`> 3` ngày: **`5,02%`**, `1.671 / 33.303` đơn). Tỷ lệ `CANCELLED` cũng tương đồng (`7,06%` vs `6,63%`).
- Tương tự, điểm phản hồi sự kiện `QUALITY_REPORT` (`event_score_mean` trên đơn `COMPLETED` có sự kiện) giữa hai nhóm gần như bằng nhau (`2,9860` trên `7.925` đơn cận hạn so với `3,0012` trên `22.150` đơn `> 3` ngày).
- Điều này cho thấy vấn đề cốt lõi cần can thiệp trước mắt là **cơ chế kiểm soát trần giảm giá (đặc biệt trên kênh `PHONE` và hàng `<= 3` ngày)** cùng với **tác nghiệp cung ứng/giá vốn nhóm `VEGETABLE` và vùng `NAM`**, thay vì quy kết cho làn sóng khách hàng trả hàng cận hạn.

---

## 4. Hai Đề xuất Hành động Cụ thể

### Hành động 1 — Thiết lập trần giảm giá theo bậc hạn sử dụng và khóa ngưỡng xả lỗ trên kênh `PHONE`
- **Đối tượng áp dụng:** Toàn bộ giao dịch bán hàng cận hạn (`shelf_days_remaining <= 3`) trên 30 cửa hàng, ưu tiên kiểm soát ngay kênh **`PHONE`** (nơi chiết khấu Q4 tăng lên `25,75%` và biên rơi xuống `3,99%`).
- **Cách thực hiện cụ thể:**
  1. Thiết lập công thức trần giảm giá tối đa theo giá vốn trên POS/App/Tổng đài `PHONE`: giữ $\text{discount\_rate}_{\max} \le 1 - \frac{\text{unit\_cost}}{\text{unit\_price}}$ (tương đương biên tối thiểu `>= 0%` cho mức `shelf_days_remaining = 0–1`, và trần `15%–20%` cho `shelf_days_remaining = 2–3`) để loại bỏ việc bán dưới giá vốn tự động.
  2. Yêu cầu phê duyệt cấp quản lý cửa hàng nếu đơn trên kênh `PHONE` áp mức giảm giá vượt `20%`.
  3. Chuyển các chương trình kích cầu cho đơn cận hạn sang hình thức combo kèm mặt hàng biên cao (như `MEAT` hoặc `DAIRY` còn hạn dài) thay vì giảm giá sâu đơn lẻ.
- **KPI theo dõi:**
  - Tỷ lệ đơn `COMPLETED` lỗ gộp (`gross_profit < 0`) ở nhóm `<= 3` ngày (mục tiêu giảm từ `24,27%` xuống `< 5%`).
  - Biên lợi nhuận nhóm cận hạn (`SUM(g)/SUM(r)` mục tiêu quay về mức dương `>= +5%` như Q3) và biên lợi nhuận kênh `PHONE` (`>= 15%`).
  - Tỷ trọng bán cận hạn (`<= 3` ngày) và doanh thu nhóm `<= 3` ngày (đảm bảo không đẩy tồn đọng bán chậm quá mức).
- **Giới hạn & Điều kiện bổ sung:** Do dữ liệu hiện chỉ có giao dịch bán, **chưa có số liệu nhập kho, tồn kho và hàng hủy**, nên không đo lường được việc siết trần giảm giá có làm tăng lượng hàng tồn hết hạn phải hủy hay không. Khi thí điểm (A/B test tại 5–6 cửa hàng), bắt buộc thu thập song song nhật ký nhập kho, tồn cuối ngày và biên bản hủy hàng.

### Hành động 2 — Rà soát chuỗi cung ứng, chất lượng đầu vào và định giá cho nhóm `VEGETABLE` và Top 5 cửa hàng vùng `NAM`
- **Đối tượng áp dụng:** Nhóm hàng **`VEGETABLE`** trên toàn chuỗi (đặc biệt tại Q4 khi sản lượng sụt `37,72%`) và **5 cửa hàng vùng `NAM`** có mức giảm lợi nhuận gộp lớn nhất (`U023`, `U017`, `U008`, `U029`, `U020`).
- **Cách thực hiện cụ thể:**
  1. Kiểm tra lại lịch giao hàng, chất lượng bảo quản lạnh và nguồn cung nhóm `VEGETABLE` tại 30 cửa hàng để xác định nguyên nhân sản lượng Q4 giảm đột ngột từ `8.242` xuống `5.133` đơn vị (đặc biệt kiểm tra xem có hiện tượng đứt nguồn cung hoặc hàng nhanh hỏng trước khi lên kệ hay không).
  2. Đàm phán lại giá nhập / hợp đồng nhà cung cấp tại vùng `NAM` (nơi `unit_cost` bình quân tăng `+5,78%` trong Q4 trong khi `unit_price` đi ngang) hoặc điều chỉnh linh hoạt giá bán niêm yết cho các SKU có giá vốn tăng cao tại `U023`, `U017`, `U008`, `U029`, `U020`.
  3. Theo dõi nhật ký `QUALITY_REPORT` phân tách theo từng SKU nhóm `VEGETABLE` ở các cửa hàng vùng `NAM` để phát hiện sớm lô hàng xuống chất lượng.
- **KPI theo dõi:**
  - Sản lượng bán (`SUM(quantity)`) và doanh thu nhóm `VEGETABLE` theo tháng (mục tiêu phục hồi về vùng `> 2.600` đơn/quý).
  - Giá vốn đơn vị bình quân và biên lợi nhuận tổng (`SUM(g)/SUM(r)`) của vùng `NAM` (mục tiêu thu hẹp khoảng cách từ `11,22%` lên `>= 16%` ngang vùng `BAC`/`TRUNG`).
  - Lợi nhuận gộp và tỷ lệ hoàn thành chỉ tiêu (`SUM(r)/SUM(revenue_target)`) tại 5 cửa hàng `U023`, `U017`, `U008`, `U029`, `U020`.
- **Giới hạn & Điều kiện bổ sung:** Bộ dữ liệu hiện hành không ghi nhận tỷ lệ thiếu hàng (stockout), thời gian lưu kho trước khi bán, cũng như chi phí vận chuyển/bảo quản lạnh theo vùng. Cần ghép thêm dữ liệu mua hàng – kho vận (WMS/ERP) để tách bạch sụt sản lượng `VEGETABLE` là do thiếu cung hay giảm cầu, và tăng giá vốn ở `NAM` là do giá nông sản mùa vụ hay chi phí logistics.

---

## 5. Bảng Phân công Phần việc Nhóm (4 Thành viên)

*(Đồng bộ hoàn toàn với Mục 5 của `docs/01_architecture_and_plan.md`.)*

| Thành viên | Vai trò phụ trách | Nhiệm vụ chính | Sản phẩm bàn giao | Phép kiểm tra chịu trách nhiệm giải trình |
|---|---|---|---|---|
| **Thành viên 1** | **Data Engineer (Skill 01 & Gate 1–2)** | Đọc từ điển & ánh xạ schema; viết pipeline chuẩn hóa, khử trùng `record_id`, cách ly lỗi, tổng hợp `events` và nối bảng; xuất báo cáo chất lượng trước/sau. | `src/skill_01_data_prep.py`, `outputs/data/{clean,quarantine,duplicates,clean_enriched,monthly_store_summary}.csv`, `outputs/reports/02_data_quality_report.md` | Đối soát `48.480 == 45.120 + 2.880 + 480`, kiểm tra trùng mã khác nội dung, chứng minh không phình dòng/doanh thu sau join. |
| **Thành viên 2** | **EDA & Visualization Analyst (Skill 02)** | Tính thống kê mô tả `COMPLETED` (`ddof=1`), vẽ 4 biểu đồ 300 dpi, phân tích tương quan Spearman/Pearson, kiểm tra 5 ngoại lai và hình thành 2 giả thuyết. | `src/skill_02_eda.py`, `outputs/charts/01..04_*.png`, `outputs/data/eda_summary.json`, `outputs/reports/03_eda_report.md` | Giải thích `mean` vs `median` và `std` theo số liệu thực tế; lý giải chọn Spearman và công bố đủ `n = 39.834` cặp. |
| **Thành viên 3** | **KPI & Diagnostics Lead (Skill 03 & Gate 3)** | Cài đặt `Decimal` + `ROUND_HALF_UP`, tính 6 KPI, phân rã Q3 vs Q4 theo 5 chiều, kiểm chứng H1 & H2, viết báo cáo điều hành 3 Insight & 2 Hành động và xuất bản `.docx`. | `src/skill_03_kpi_diagnostics.py`, `src/generate_report_docx.py`, `outputs/charts/05_*.png`, `outputs/reports/04_kpi_diagnostics_report.md`, `docs/06_executive_insights_and_actions.md`, `outputs/reports/Bao_cao_DA301_De07.docx` | Đối soát tổng đóng góp từng chiều khớp `-250.567.638 VNĐ`, xử lý mẫu số `0 -> NA`, đảm bảo guardrail phạm vi dữ liệu. |
| **Thành viên 4** | **QA, Agent Orchestrator & Vercel Deployment (Skill 04)** | Tích hợp 4 Skills + 3 Gates qua `agent_orchestrator.py`, viết 8 test cases & script kiểm chứng độc lập KPI, test `replay_batch.csv` x2, xây dựng Web App và deploy Vercel. | `src/skill_04_qa_replay.py`, `src/agent_orchestrator.py`, `tests/*`, `api/index.py`, `public/index.html`, `vercel.json`, `README_DEPLOY.md`, `docs/07_submission_checklist.md` | Bằng chứng `8/8` tests PASS, `18/18` KPI khớp độc lập, replay x2 lũy đẳng (`46.120` khóa), demo trực tuyến trên URL Vercel. |
