# Tài liệu Kiến trúc & Kế hoạch Thực hiện — Data Analytics Agent (DA301 Đề 07)

**Đề tài:** Phân tích hiệu quả bán hàng và rủi ro hạn sử dụng  
**Doanh nghiệp giả lập:** Chuỗi thực phẩm *Tươi Mỗi Ngày*  
**Phạm vi dữ liệu:** Toàn bộ **48.480** dòng giao dịch thô lịch sử (`source_A.csv`: 24.000 dòng; `source_B.csv`: 24.480 dòng), các bảng danh mục/bổ sung (`units.csv`, `items.csv`, `parties.csv`, `targets.csv`, `context.csv`, `events.csv`) và lô kiểm thử `replay_batch.csv` (1.050 dòng).

> [!IMPORTANT]
> **Nguyên tắc bất di bất dịch (Read-Only Raw Data & Exact Computation):**
> 1. **Không sửa đổi dữ liệu gốc:** Toàn bộ tệp dữ liệu gốc (theo chuẩn đề là `Du_lieu/De_07/`, tại workspace hiện tại là các tệp gốc đã cấp như `source_A.csv`, `source_B.csv`, `DATA_DICTIONARY (2).md`, `schema_mapping.json`, `manifest.json`, `context - context.csv`, `events - events.csv`, `items.csv`, `parties.csv`, `targets.csv`, `units.csv`, `replay_batch.csv`) được giữ nguyên 100%, chỉ đọc. Bộ đọc nguồn hỗ trợ linh hoạt tên chuẩn và tên thực tế trong workspace.
> 2. **Không dùng LLM tính tổng:** Toàn bộ phép đếm, khử trùng, nối bảng, tính tiền (`Decimal` + `ROUND_HALF_UP`), thống kê mô tả, tương quan và KPI trên 48.480+ dòng phải thực hiện bằng mã Python. LLM/Agent chỉ điều phối gọi Skill, kiểm tra điều kiện cổng (Gate) và diễn giải kết quả đã kiểm chứng.
> 3. **Giới hạn phạm vi nghiệp vụ:** Dữ liệu chỉ bao phủ giao dịch bán (`COMPLETED`, `CANCELLED`, `RETURNED`). **Không** có dữ liệu nhập kho, tồn kho hoặc hủy hàng — tuyệt đối không tính hay suy diễn *tỷ lệ hủy hàng* hay *vòng quay tồn kho*. `event_score` (1–5) là điểm giả lập, không suy ra chất lượng nhân viên; `promo_index` (0–10) là chỉ số bối cảnh, không phải `discount_rate`; `standard_price` không dùng bù giá giao dịch thiếu.

---

## 1. Câu hỏi kinh doanh & Yêu cầu cốt lõi

1. **Biến động lợi nhuận gộp Q3 vs Q4/2025:** Cửa hàng và nhóm hàng nào đóng góp vào thay đổi lợi nhuận gộp giữa Quý III (`2025-07` đến `2025-09`) và Quý IV (`2025-10` đến `2025-12`)?
2. **Đặc điểm giao dịch cận hạn (`shelf_days_remaining <= 3`):** Mức giảm giá (`discount_rate`), tỷ trọng đơn cận hạn, biên lợi nhuận và sự khác biệt so với nhóm `shelf_days_remaining > 3` như thế nào?

---

## 2. Kiến trúc End-to-End của Data Analytics Agent

### 2.1 Sơ đồ luồng xử lý End-to-End (Mermaid)

```mermaid
flowchart TD
    IN["Du lieu goc Read-Only: source_A, source_B, danh muc, events, replay_batch, schema_mapping, manifest"] --> G1{"Gate 1: Schema va Manifest Check"}
    G1 -- "Thieu cot bat buoc hoac sai schema" --> STOP1["DUNG: Bao loi va giu nguyen ket qua cu"]
    G1 -- "Du 12 cot bat buoc va danh muc hop le" --> S1["Skill 01: Data Prep - Chuan hoa, Khu trung, Cach ly, Noi bang"]
    S1 --> G2{"Gate 2: Dedup va Reconciliation Check"}
    G2 -- "Trung record_id khac noi dung hoac lech doi soat dong/doanh thu" --> STOP2["DUNG: Cach ly nhom loi va cho con nguoi kiem tra"]
    G2 -- "raw == clean + quarantine + dup va khop 100% phep noi" --> S2["Skill 02: EDA - Mo ta COMPLETED, >=4 bieu do, tuong quan, gia thuyet"]
    S2 --> S3["Skill 03: KPI & Diagnostics - 6 KPI, Q3 vs Q4, phan ra >=2 chieu, can han <=3 ngay"]
    S3 --> G3{"Gate 3: KPI, Outlier & Scope Guardrail"}
    G3 -- "Sai ROUND_HALF_UP, mau so 0, xoa nham ngoai lai, hoac vuot pham vi" --> STOP3["DUNG: Sua cong thuc / chan nhan dinh vuot pham vi"]
    G3 -- "Dat 100% kiem tra doc lap va guardrail" --> S4["Skill 04: QA & Replay - >=8 tests, doi chieu doc lap >=3 KPI, replay_batch x2"]
    S4 --> OUT["Xuat ho so bao cao: outputs/data, charts, reports, logs, tests"]
    OUT --> WEB["Web Agent & API tren Vercel: Chon/Tai du lieu -> Kich hoat xu ly -> Xem & Tai ket qua"]
```

### 2.2 Chi tiết Đầu vào, Đầu ra và Công cụ theo từng giai đoạn

| Giai đoạn | Tên thành phần / Skill | Đầu vào (Input) | Đầu ra (Output) | Công cụ sử dụng (Tools) |
|---|---|---|---|---|
| **Giai đoạn 0** | Tiếp nhận & Gate 1 (`Schema & Manifest`) | `source_A.csv`, `source_B.csv`, `schema_mapping.json`, `manifest.json`, `DATA_DICTIONARY*.md`, 6 bảng danh mục/bổ sung | Báo cáo kiểm tra schema/manifest (`outputs/logs/gate1_schema_check.json`); tín hiệu `PASS` hoặc `STOP` | Python `csv`, `json`, `hashlib` (SHA-256), `os`/`pathlib` |
| **Giai đoạn 1** | **Skill 01**: Chuẩn bị & Hợp nhất dữ liệu (`src/skill_01_data_prep.py`) | Dữ liệu thô đã qua Gate 1 (`48.480` dòng) + `units`, `items`, `parties`, `events` | `outputs/data/clean.csv`, `outputs/data/quarantine.csv`, `outputs/data/duplicates.csv`, `outputs/data/clean_enriched.csv`, `outputs/reports/data_quality_report.json` & `.md` | Python `csv`, `decimal.Decimal`, `datetime`, `collections` |
| **Giai đoạn 2** | **Skill 02**: Khám phá dữ liệu & Giả thuyết (`src/skill_02_eda.py`) | `outputs/data/clean_enriched.csv` (tập trung `COMPLETED` cho thống kê doanh thu/tương quan) | `outputs/reports/eda_summary.json`, `outputs/reports/eda_report.md`, tối thiểu 4 biểu đồ PNG/SVG trong `outputs/charts/` | Python `pandas`/`numpy` (hoặc `statistics`), `scipy.stats` (Pearson/Spearman), `matplotlib`/`seaborn` |
| **Giai đoạn 3** | **Skill 03**: Tính KPI & Phân tích chẩn đoán (`src/skill_03_kpi_diagnostics.py`) | `outputs/data/clean_enriched.csv`, `targets.csv`, `context.csv` | `outputs/reports/kpi_summary.json`, `outputs/reports/kpi_monthly_store.csv`, `outputs/reports/q3_vs_q4_decomposition.csv`, `outputs/reports/diagnostics_report.md` | Python `decimal.Decimal` (`ROUND_HALF_UP`), `csv`, `json` |
| **Giai đoạn 4** | **Skill 04**: Kiểm thử & Chạy lại Replay (`src/skill_04_qa_replay.py`) | Toàn bộ pipeline `src/`, `clean_enriched.csv`, `replay_batch.csv` | `tests/test_results.json`, `tests/qa_report.md`, `outputs/logs/replay_run_1.json`, `outputs/logs/replay_run_2.json` | Python `unittest`/`pytest`, bộ đối chiếu KPI độc lập bằng `csv` + `Decimal` |
| **Giai đoạn 5** | Điều phối Agent & Giao diện Web (`src/agent_orchestrator.py`, Web App) | Yêu cầu người dùng từ Web UI (chọn tập dữ liệu mặc định hoặc upload CSV mới / `replay_batch` / test thiếu cột) | Giao diện trực tuyến cho phép kích hoạt Agent chạy xử lý thực tế, xem Gate logs, biểu đồ, KPI và tải về `clean/quarantine/duplicates/reports` | Bộ điều phối Python + FastAPI/Next.js (hoặc Python Serverless Functions trên Vercel) |

---

## 3. Thiết kế 3 Chốt kiểm tra (Human-in-the-Loop Gates)

Agent hoạt động theo cơ chế **Gate-driven**: mỗi chốt kiểm tra ghi log trạng thái (`PASS` / `FAIL_HOLD`) vào `outputs/logs/`. Chỉ khi `PASS` mới được chuyển sang bước kế tiếp.

### Gate 1 — Schema & Manifest Check (Trước Skill 01)
- **Nội dung kiểm tra:**
  1. Kiểm tra sự tồn tại của tệp giao dịch đầu vào, tệp `schema_mapping.json`, và 6 bảng phụ (`units`, `items`, `parties`, `targets`, `context`, `events`).
  2. Ánh xạ tên cột qua `schema_mapping.json` và xác nhận có đủ **12 cột bắt buộc** ở Mục 2 Từ điển dữ liệu: `record_id`, `record_date`, `store_id`, `product_id`, `customer_id`, `channel`, `quantity`, `unit_price`, `unit_cost`, `discount_rate`, `status`, `shelf_days_remaining`.
  3. Kiểm tra tính duy nhất khóa chính trên các bảng danh mục (`units.store_id`, `items.product_id`, `parties.customer_id`, `(month, store_id)` trên `targets` và `context`, `event_id` trên `events`).
  4. Đối chiếu số dòng vật lý và SHA-256 với `manifest.json` (lưu ý: nếu tệp thực tế dùng tên biến thể như `context - context.csv` hay `events - events.csv` hoặc lệch bytes do newline/BOM, hệ thống ghi nhận cảnh báo minh bạch để người vận hành xác nhận).
- **Khi nào Agent ĐƯỢC TIẾP TỤC:** Đủ 12 cột bắt buộc sau ánh xạ, các bảng danh mục không rỗng và khóa chính duy nhất 100%.
- **Khi nào Agent PHẢI DỪNG để con người kiểm tra:** Thiếu bất kỳ cột bắt buộc nào hoặc bảng danh mục trùng khóa chính -> **DỪNG ngay**, báo rõ tên tệp/cột thiếu, **không tạo hoặc ghi đè** kết quả phân tích mới, giữ nguyên dữ liệu đầu vào và các đầu ra hợp lệ trước đó.

### Gate 2 — Deduplication & Reconciliation Check (Giữa Skill 01 và Skill 02)
- **Nội dung kiểm tra:**
  1. **Xung đột trùng mã `record_id`:** Khi khử trùng theo `record_id` sau chuẩn hóa, kiểm tra tất cả bản ghi có cùng `record_id`. Nếu nội dung nghiệp vụ giống nhau -> giữ 1 bản, đẩy bản dư vào `duplicates.csv` kèm `source_file`, `source_row`, `reason`. Nếu cùng `record_id` nhưng **khác nội dung nghiệp vụ** -> kích hoạt dừng/cách ly toàn bộ nhóm mã đó, không tự ý chọn dữ liệu.
  2. **Đẳng thức đối soát dòng:** Kiểm tra nghiêm ngặt:
     $$\text{raw\_rows} = \text{clean\_rows} + \text{quarantine\_rows} + \text{duplicate\_rows}$$
     Mỗi dòng đầu vào chỉ thuộc đúng 1 tập (tổng hai nguồn lịch sử = `48.480` dòng).
  3. **Kiểm soát phép nối (Join Inflation Check):** Kiểm tra số dòng giao dịch sạch và tổng doanh thu `SUM(r)` trước khi nối và sau khi nối `units`, `items`, `parties` và `events` (đã tổng hợp về 1 dòng/`record_id`) phải khớp **chính xác 100%**. Giao dịch không có `events` có `event_count = 0`, `event_score_mean = NA` (không gán `0`); sự kiện gắn với giao dịch bị cách ly tuyệt đối không kéo giao dịch đó vào bảng sạch.
- **Khi nào Agent ĐƯỢC TIẾP TỤC:** Không có `record_id` trùng khác nội dung, đẳng thức đối soát dòng khớp 100%, phép nối không làm thay đổi số giao dịch hay tổng doanh thu.
- **Khi nào Agent PHẢI DỪNG để con người kiểm tra:** Có trùng `record_id` khác nội dung nghiệp vụ, hoặc lệch dù chỉ 1 dòng đối soát, hoặc phát hiện phình dòng/phình doanh thu khi nối bảng.

### Gate 3 — KPI, Outlier & Scope Guardrail (Sau Skill 03, trước xuất báo cáo & Web)
- **Nội dung kiểm tra:**
  1. **Chuẩn tính toán tiền tệ:** Doanh thu từng dòng `r = round(quantity * unit_price * (1 - discount_rate))` chỉ tính cho `COMPLETED` bằng `Decimal` với `ROUND_HALF_UP` (VD: `10.5 -> 11`); `CANCELLED` và `RETURNED` có `r = 0, c = 0, g = 0` (không trừ doanh thu lần hai).
  2. **Quy ước mẫu số 0 & tỷ lệ tổng:** Khi mẫu số = `0` (ví dụ `SUM(r) = 0`, `COUNT(COMPLETED) = 0`, `Q3 = 0`, hoặc tháng `2026-01` chưa có `targets`) -> trả về `NA` và ghi chú giải thích, không gán `0`. Các KPI biên/tỷ lệ phải tính bằng `tổng tử / tổng mẫu`, không lấy trung bình cộng của các tỷ lệ con.
  3. **Kiểm tra ngoại lai hợp lệ:** Các giao dịch hợp lệ miền nhưng có giá trị lớn (VD: `quantity = 90`, `quantity = 20`) phải được giữ nguyên trong `clean.csv`, gắn cờ theo dõi ngoại lai và giải thích rõ, không xóa nhầm.
  4. **Kiểm soát phân rã & phạm vi (Scope Guardrail):** Tổng chênh lệch lợi nhuận gộp theo từng chiều phân tích (nhóm hàng, cửa hàng/vùng, kênh, phân khúc) phải khớp đúng `Q4_GP - Q3_GP`; không cộng gộp hai chiều khác nhau thành một tổng; không xuất hiện bất kỳ chỉ số/nhận định nào về tỷ lệ hủy hàng, tồn kho, vòng quay kho hay đánh giá nhân viên từ `event_score`.
- **Khi nào Agent ĐƯỢC TIẾP TỤC:** Toàn bộ kiểm tra công thức, đối soát phân rã, ngoại lai và guardrail đạt `PASS`, khớp với phép tính độc lập ở Skill 04.
- **Khi nào Agent PHẢI DỪNG để con người kiểm tra:** Phát hiện sai lệch so với tính toán độc lập, sai làm tròn `ROUND_HALF_UP`, tự điền `0` cho `NA`, hoặc báo cáo vi phạm giới hạn dữ liệu.

---

## 4. Đặc tả 4 Skills chuẩn của Agent

Chi tiết đầy đủ của 4 Skills được lưu tại thư mục `skills/`:
1. [skill_01_data_prep.md](file:///c:/Users/Admin/OneDrive/Đính kèm/The khoile/skills/skill_01_data_prep.md) — Chuẩn bị, làm sạch, khử trùng, cách ly, nối bảng và đối soát.
2. [skill_02_eda.md](file:///c:/Users/Admin/OneDrive/Đính kèm/The khoile/skills/skill_02_eda.md) — Thống kê mô tả trên `COMPLETED`, tạo tối thiểu 4 biểu đồ, phân tích tương quan `shelf_days_remaining` vs `discount_rate`, kiểm tra ngoại lai và đề xuất 2 giả thuyết.
3. [skill_03_kpi_diagnostics.md](file:///c:/Users/Admin/OneDrive/Đính kèm/The khoile/skills/skill_03_kpi_diagnostics.md) — Tính 5 KPI chung + KPI tỷ trọng bán cận hạn (`<= 3` ngày), so sánh Q3 vs Q4/2025, phân rã lợi nhuận gộp >= 2 chiều, kiểm chứng 2 giả thuyết và so sánh nhóm cận hạn.
4. [skill_04_qa_replay.md](file:///c:/Users/Admin/OneDrive/Đính kèm/The khoile/skills/skill_04_qa_replay.md) — Chạy tối thiểu 8 test cases, đối chiếu độc lập tối thiểu 3 KPI, kiểm thử nạp lại `replay_batch.csv` 2 lần và kiểm thử thiếu cột bắt buộc.

---

## 5. Phân công phần việc (Nhóm 4 thành viên) & Cơ chế tích hợp Agent

### 5.1 Bảng phân công cho nhóm 4 thành viên

| Thành viên | Vai trò phụ trách | Nhiệm vụ chính | Sản phẩm bàn giao | Phép kiểm tra chịu trách nhiệm giải trình |
|---|---|---|---|---|
| **Thành viên 1** | **Data Engineer (Skill 01 & Gate 1–2)** | Đọc từ điển & ánh xạ schema; xây dựng pipeline chuẩn hóa, khử trùng `record_id`, cách ly lỗi, tổng hợp `events` và nối bảng; xuất báo cáo chất lượng trước/sau. | `src/skill_01_data_prep.py`, `outputs/data/{clean,quarantine,duplicates,clean_enriched}.csv`, `outputs/reports/data_quality_report.*` | Đối soát `raw == clean + quarantine + duplicates`, kiểm tra trùng mã khác nội dung, chứng minh không phình dòng/doanh thu sau join. |
| **Thành viên 2** | **EDA & Visualization Analyst (Skill 02)** | Tính thống kê mô tả `COMPLETED` (nêu rõ quy ước `std` `ddof=1`), vẽ >= 4 biểu đồ, phân tích tương quan Pearson/Spearman, khảo sát >= 2 ngoại lai và hình thành 2 giả thuyết kiểm chứng. | `src/skill_02_eda.py`, `outputs/charts/*.png`, `outputs/reports/eda_report.md`, `outputs/reports/eda_summary.json` | Giải thích mean vs median và `std` theo dữ liệu thực tế; lý giải chọn Pearson/Spearman và công bố đúng số cặp hợp lệ. |
| **Thành viên 3** | **KPI & Diagnostics Lead (Skill 03 & Gate 3)** | Cài đặt công thức `Decimal` + `ROUND_HALF_UP`, tính 5 KPI chung + KPI cận hạn, gộp cấp tháng–cửa hàng nối `targets`/`context`, phân rã Q3 vs Q4 >= 2 chiều, kiểm chứng 2 giả thuyết và đề xuất 3 insight + 2 hành động. | `src/skill_03_kpi_diagnostics.py`, `outputs/reports/kpi_summary.json`, `outputs/reports/q3_vs_q4_decomposition.csv`, `outputs/reports/diagnostics_report.md`, slide thuyết trình | Đối soát tổng đóng góp từng chiều khớp `Q4 - Q3`, giải thích mẫu số `0 -> NA`, đảm bảo không suy diễn hủy hàng/tồn kho. |
| **Thành viên 4** | **QA, Agent Orchestrator & Vercel Deployment (Skill 04)** | Thiết kế bộ điều phối Agent kết nối 4 Skills + 3 Gates, viết >= 8 test cases & kiểm chứng độc lập >= 3 KPI, chạy thử `replay_batch.csv` x2, xây dựng Web App và triển khai trực tuyến lên Vercel. | `src/skill_04_qa_replay.py`, `src/agent_orchestrator.py`, `tests/*`, Web App (API + UI) trên Vercel, URL nộp bài & nhật ký chạy | Bằng chứng 8+ test cases pass, thời gian & kết quả 2 lần replay giống hệt nhau, test thiếu cột dừng an toàn, demo chạy Agent trực tiếp trên URL Vercel. |

*(Lưu ý: Nếu nhóm thực tế có 3 thành viên, vai trò Thành viên 2 và Thành viên 3 có thể ghép chung mảng EDA + KPI & Insight; nếu có 5 thành viên, tách riêng phần Web UI/Vercel và Slide/Báo cáo tổng hợp cho thành viên thứ 5.)*

### 5.2 Cơ chế tích hợp 4 Skills thành một Data Analytics Agent hoàn chỉnh

1. **Giao diện hợp đồng dữ liệu (Data Contract):** Mỗi Skill trong `src/` vừa chạy được độc lập qua CLI, vừa expose hàm Python chuẩn `run(config, state) -> SkillResult(status, gate_checks, artifacts, metrics, logs)`.
2. **Bộ điều phối trung tâm (`src/agent_orchestrator.py`):**
   - Nhận yêu cầu chạy (full lịch sử 2025, chạy thêm `replay_batch.csv`, hoặc dữ liệu người dùng tải lên qua Web).
   - Thực thi tuần tự: `Gate 1` -> `Skill 01` -> `Gate 2` -> `Skill 02` & `Skill 03` -> `Gate 3` -> `Skill 04`.
   - Tại mỗi Gate, nếu `status == "STOP"`, bộ điều phối ngắt pipeline ngay lập tức, ghi nhật ký vào `outputs/logs/`, giữ nguyên kết quả hợp lệ cũ (atomic output swap) và trả thông báo yêu cầu con người kiểm tra.
3. **Lớp giao diện & triển khai trực tuyến (Vercel):**
   - Giao diện Web cho phép giảng viên/người dùng: (a) chọn bộ dữ liệu lịch sử hoặc tải tệp CSV đầu vào (bao gồm lô `replay_batch` hoặc tệp thiếu cột để kiểm thử Gate 1), (b) bấm nút kích hoạt Agent xử lý trực tiếp qua backend API (không trả kết quả tĩnh làm sẵn), (c) theo dõi trạng thái từng Skill & 3 Gates theo thời gian thực, và (d) xem/tải về bảng sạch, bảng cách ly, bản dư, biểu đồ, bảng KPI và báo cáo chất lượng.
