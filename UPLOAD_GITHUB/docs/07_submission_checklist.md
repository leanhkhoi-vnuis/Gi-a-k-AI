# Checklist Hồ sơ Nộp bài — DA301 Giữa môn Đề 07

Kiểm tra đối chiếu toàn bộ sản phẩm bàn giao theo yêu cầu mục **SẢN PHẨM NỘP** của `DA301_Giữa môn_Đề 07.docx.md`.

---

## 1. URL Agent đã Triển khai, Mã nguồn, Skills & Nhật ký Chạy
- [ ] **URL Agent trực tuyến trên Vercel:** *(Điền URL sau khi đẩy GitHub và deploy theo `README_DEPLOY.md`, VD: `https://<ten-du-an>.vercel.app`)*
- [x] **Hướng dẫn truy cập & vận hành demo:** `README_DEPLOY.md` (không yêu cầu đăng nhập; hỗ trợ chọn `full_2025`, `replay_test` và `custom_upload`).
- [x] **Mã nguồn & cấu hình Agent:**
  - `src/agent_orchestrator.py` (điều phối trung tâm 4 Skills + 3 Gates)
  - `src/skill_01_data_prep.py` (chuẩn bị & đối soát dữ liệu)
  - `src/skill_02_eda.py` (EDA & 4 biểu đồ)
  - `src/skill_03_kpi_diagnostics.py` (6 KPI, Q3 vs Q4, phân rã đa chiều)
  - `src/skill_04_qa_replay.py` (8 tests, kiểm chứng độc lập, replay x2)
  - `api/index.py`, `public/index.html`, `vercel.json`, `requirements.txt`
- [x] **Tài liệu kiến trúc & ít nhất 4 Skills:**
  - `docs/01_architecture_and_plan.md`
  - `skills/skill_01_data_prep.md`
  - `skills/skill_02_eda.md`
  - `skills/skill_03_kpi_diagnostics.md`
  - `skills/skill_04_qa_replay.md`
- [x] **Bảo toàn dữ liệu gốc & nhật ký chạy:**
  - Toàn bộ tệp gốc (`source_A.csv`, `source_B.csv`, `units.csv`, `items.csv`, `parties.csv`, `targets.csv`, `context - context.csv`, `events - events.csv`, `replay_batch.csv`, `schema_mapping.json`, `manifest.json`) giữ nguyên 100%, không chỉnh sửa.
  - Nhật ký chạy đầy đủ tại `outputs/logs/run_log.json`, `outputs/logs/replay_run_1.json`, `outputs/logs/replay_run_2.json`, `outputs/logs/independent_kpi_audit.json`.

---

## 2. Hồ sơ Dữ liệu, Phân tích, Biểu đồ & Kiểm thử
- [x] **Bảng dữ liệu sạch, cách ly, bản dư:**
  - `outputs/data/clean.csv` (`45.120` dòng)
  - `outputs/data/clean_enriched.csv` (`45.120` dòng nối danh mục & `events`)
  - `outputs/data/quarantine.csv` (`2.880` dòng kèm `source_file`, `source_row`, `reason`)
  - `outputs/data/duplicates.csv` (`480` dòng kèm `source_file`, `source_row`, `reason`)
  - `outputs/data/monthly_store_summary.csv` (`360` nhóm `(month, store_id)`)
- [x] **Báo cáo chất lượng & EDA:**
  - `outputs/reports/02_data_quality_report.md`
  - `outputs/data/eda_summary.json` & `outputs/reports/03_eda_report.md`
- [x] **Bảng KPI & bảng đóng góp phân rã Q3 vs Q4:**
  - `outputs/data/kpi_summary.csv` & `outputs/data/kpi_diagnostics.json`
  - `outputs/data/q3_q4_contribution_category.csv`
  - `outputs/data/q3_q4_contribution_store.csv`
  - `outputs/data/q3_q4_contribution_region.csv`
  - `outputs/data/q3_q4_contribution_channel.csv`
  - `outputs/data/q3_q4_contribution_segment.csv`
  - `outputs/data/near_expiry_comparison.csv`
  - `outputs/reports/04_kpi_diagnostics_report.md`
- [x] **5 Biểu đồ độ phân giải cao (300 dpi):**
  - `outputs/charts/01_revenue_distribution.png`
  - `outputs/charts/02_monthly_trend_2025.png`
  - `outputs/charts/03_category_region_comparison.png`
  - `outputs/charts/04_shelf_days_vs_discount.png`
  - `outputs/charts/05_q3_q4_gp_contribution.png`
- [x] **Hồ sơ kiểm thử có bằng chứng (`8/8 PASS` & `18/18` KPI đối chiếu độc lập):**
  - `tests/test_suite.py`, `tests/independent_kpi_check.py`, `tests/test_results.json`
  - `tests/qa_report.md` & `outputs/reports/05_qa_report.md`

---

## 3. Báo cáo Điều hành (3 Insight, 2 Hành động, Phân công & Slide)
- [x] **Báo cáo Markdown & Word (3 Insight + 2 Hành động + Giới hạn + Phân công):**
  - `docs/06_executive_insights_and_actions.md`
  - `outputs/reports/Bao_cao_DA301_De07.docx` (Times New Roman 14pt, giãn dòng 1.5, căn đều 2 bên, chèn đủ 5 biểu đồ)
- [ ] **Slide thuyết trình:** *(Thực hiện ở bước tiếp theo sau khi hoàn thiện báo cáo Word.)*

---

## 4. Kiểm tra `.gitignore` trước khi đẩy GitHub & Deploy Vercel
- [x] `.gitignore` chỉ loại trừ tệp tạm Python/OS/Vercel cache (`__pycache__/`, `*.pyc`, `.pytest_cache/`, `.vercel/`, `*.tmp`, `.venv/`).
- [x] **KHÔNG** chặn các tệp dữ liệu gốc (`*.csv`, `*.json`), mã nguồn (`src/`, `api/`, `public/`), và hồ sơ kết quả (`outputs/`, `docs/`, `skills/`, `tests/`) để cả giảng viên chấm bài trên GitHub lẫn Vercel Serverless API đều truy cập được đầy đủ tệp cần thiết.
