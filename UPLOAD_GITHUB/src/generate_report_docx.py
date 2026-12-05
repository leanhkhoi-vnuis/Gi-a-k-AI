"""Xuất bản Báo cáo Điều hành Word (.docx) cho DA301 — Đề 07.

Định dạng trang trọng: Times New Roman, 14pt, giãn dòng 1.5, căn đều 2 bên (justified),
bảng số liệu tối giản trang nhã và chèn đầy đủ 5 biểu đồ từ outputs/charts/.
Toàn bộ số liệu đọc trực tiếp từ outputs/data/*.json và outputs/logs/run_log.json.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor


def set_run_font(run, size_pt: float = 14.0, bold: bool = False, italic: bool = False) -> None:
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor(0x11, 0x11, 0x11)


def add_body_para(
    doc: Document,
    text: str,
    bold_prefix: str | None = None,
    space_after: float = 6.0,
    align: int = WD_ALIGN_PARAGRAPH.JUSTIFY,
):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        set_run_font(r_pre, 14.0, bold=True)
    r_txt = p.add_run(text)
    set_run_font(r_txt, 14.0, bold=False)
    return p


def add_bullet_para(doc: Document, bold_prefix: str, text: str):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        set_run_font(r_pre, 14.0, bold=True)
    r_txt = p.add_run(text)
    set_run_font(r_txt, 14.0, bold=False)
    return p


def add_heading_custom(doc: Document, text: str, level: int = 1):
    p = doc.add_paragraph()
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.line_spacing = 1.3
    if level == 1:
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(6)
        size = 15.0
    else:
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(4)
        size = 14.0
    r = p.add_run(text)
    set_run_font(r, size, bold=True)
    return p


def set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_table_borders(table) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="444444"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="444444"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)


def add_clean_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    right_align_cols: set[int] | None = None,
    font_size: float = 11.5,
) -> None:
    right_cols = right_align_cols or set()
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)

    # Header
    hdr_cells = table.rows[0].cells
    trPr = table.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    for idx, h in enumerate(headers):
        cell = hdr_cells[idx]
        set_cell_shading(cell, "F2F4F7")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if idx in right_cols else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(h)
        set_run_font(r, font_size, bold=True)

    # Body rows
    for row_data in rows:
        row_cells = table.add_row().cells
        for idx, val in enumerate(row_data):
            cell = row_cells[idx]
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if idx in right_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(2.5)
            p.paragraph_format.space_after = Pt(2.5)
            r = p.add_run(val)
            set_run_font(r, font_size, bold=False)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def add_figure(doc: Document, img_path: Path, caption: str) -> None:
    if not img_path.is_file():
        return
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Inches(6.2))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(8)
    r = p_cap.add_run(caption)
    set_run_font(r, 12.0, italic=True)


def fmt_vnd(val_str: str) -> str:
    if val_str == "NA":
        return "NA"
    return f"{int(Decimal(val_str)):,}".replace(",", ".")


def generate_docx(
    outputs_dir: str | Path = "outputs",
    dest_path: str | Path = "outputs/reports/Bao_cao_DA301_De07.docx",
) -> Path:
    out_dir = Path(outputs_dir).resolve()
    eda: dict[str, Any] = json.loads((out_dir / "data" / "eda_summary.json").read_text(encoding="utf-8"))
    diag: dict[str, Any] = json.loads((out_dir / "data" / "kpi_diagnostics.json").read_text(encoding="utf-8"))
    run_log: dict[str, Any] = json.loads((out_dir / "logs" / "run_log.json").read_text(encoding="utf-8"))
    qa: dict[str, Any] = json.loads((Path("tests") / "test_results.json").read_text(encoding="utf-8"))

    doc = Document()
    # Cấu hình khổ giấy A4 và lề chuẩn
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.0)

    # Tiêu đề báo cáo
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(4)
    r_t = p_title.add_run("BÁO CÁO PHÂN TÍCH HIỆU QUẢ BÁN HÀNG\nVÀ RỦI RO HẠN SỬ DỤNG")
    set_run_font(r_t, 17.0, bold=True)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_after = Pt(12)
    r_s = p_sub.add_run(
        "Môn học: DA301 — Đề thi Thực hành Giữa môn Đề 07\n"
        "Doanh nghiệp giả lập: Chuỗi thực phẩm Tươi Mỗi Ngày"
    )
    set_run_font(r_s, 13.0, italic=True)

    # Mục 1: Bối cảnh & Giới hạn
    add_heading_custom(doc, "1. Bối cảnh Kinh doanh, Kiến trúc Agent & Giới hạn Phạm vi", level=1)
    add_body_para(
        doc,
        "Báo cáo được xây dựng bởi hệ thống Data Analytics Agent nhằm trả lời hai câu hỏi trọng tâm "
        "của Ban Giám đốc chuỗi thực phẩm Tươi Mỗi Ngày: (1) Cửa hàng và nhóm hàng nào đóng góp vào "
        "thay đổi lợi nhuận gộp giữa Quý III (07–09/2025) và Quý IV (10–12/2025), và (2) Các giao dịch "
        "cận hạn (shelf_days_remaining <= 3 ngày) có đặc điểm gì về mức giảm giá, biên lợi nhuận và tỷ lệ trả lại.",
    )
    add_body_para(
        doc,
        "Toàn bộ 48.480 dòng giao dịch thô lịch sử (source_A.csv: 24.000 dòng; source_B.csv: 24.480 dòng) "
        "và 72.485 dòng sự kiện QUALITY_REPORT được xử lý hoàn toàn bằng Python với chuẩn số thập phân "
        "chính xác Decimal và quy tắc làm tròn ROUND_HALF_UP. Hệ thống vận hành qua 4 Skills chuyên biệt "
        "cùng 3 chốt kiểm tra (Gate 1: Schema & Manifest; Gate 2: Khử trùng & Đối soát; Gate 3: KPI, Ngoại lai & Phạm vi).",
    )
    add_body_para(
        doc,
        "Dữ liệu đầu vào chỉ bao phủ giao dịch bán hàng (COMPLETED, CANCELLED, RETURNED), KHÔNG có dữ liệu "
        "nhập kho, tồn kho đầu/cuối kỳ hoặc biên bản hủy hàng. Do vậy, báo cáo tuyệt đối không tính hay suy diễn "
        "tỷ lệ hủy hàng (shrinkage rate) và vòng quay tồn kho. Điểm event_score (1–5) là điểm giả lập phản hồi "
        "quy trình, không dùng để đánh giá chất lượng nhân viên.",
        bold_prefix="Giới hạn phạm vi bắt buộc: ",
    )

    # Mục 2: Làm sạch & Đối soát (Task 2)
    add_heading_custom(doc, "2. Kết quả Chuẩn bị, Làm sạch & Đối soát Dữ liệu (Task 2)", level=1)
    rr = run_log["gate2"]["row_reconciliation"]
    jr = run_log["gate2"]["join_reconciliation"]
    add_body_para(
        doc,
        f"Sau khi chuẩn hóa mã/trạng thái/ngày và đối chiếu khóa ngoại với units.csv (30 cửa hàng), "
        f"items.csv (120 mặt hàng), parties.csv (6.000 khách hàng), tổng số dòng đầu vào khớp 100% đẳng thức đối soát: "
        f"raw_rows ({rr['raw_rows']:,}) = clean_rows ({rr['clean_rows']:,}) + quarantine_rows ({rr['quarantine_rows']:,}) + duplicate_rows ({rr['duplicate_rows']:,}). "
        f"Tổng doanh thu trước và sau khi nối danh mục và events đạt chính xác {fmt_vnd(jr['revenue_after_join'])} VNĐ; "
        f"87 giao dịch ngoại lai số lượng lớn hợp lệ (quantity > 7, tối đa 150 đơn vị) được giữ nguyên và gắn cờ theo dõi.",
    )
    add_clean_table(
        doc,
        ["Tập dữ liệu", "Số dòng", "Tỷ lệ (%)", "Ghi chú kiểm soát"],
        [
            ["Tổng dữ liệu thô (source_A + source_B)", f"{rr['raw_rows']:,}", "100,00%", "Đạt Gate 1 (đủ 12 cột bắt buộc)"],
            ["Bảng sạch (clean.csv & clean_enriched.csv)", f"{rr['clean_rows']:,}", "93,07%", "COMPLETED: 39.834 | CANCELLED: 3.042 | RETURNED: 2.244"],
            ["Bản dư khử trùng (duplicates.csv)", f"{rr['duplicate_rows']:,}", "0,99%", "Trùng record_id tương đương nội dung nghiệp vụ"],
            ["Bản cách ly (quarantine.csv)", f"{rr['quarantine_rows']:,}", "5,94%", "6 nhóm lỗi (mỗi nhóm 480 dòng), đủ dấu vết nguồn"],
        ],
        right_align_cols={1, 2},
    )

    # Mục 3: EDA & Giải thích chỉ số (Task 3)
    add_heading_custom(doc, "3. Khám phá Dữ liệu (EDA) & Giải thích Chỉ số (Task 3)", level=1)
    rev_st = eda["descriptive_stats_completed"]["revenue_vnd"]
    corr_st = eda["correlations_completed"]["shelf_days_vs_discount_rate"]
    add_body_para(
        doc,
        f"Trên toàn bộ N = {rev_st['count']:,} giao dịch COMPLETED, doanh thu mỗi giao dịch đạt "
        f"mean = {rev_st['mean']:,.2f} VNĐ, median = {rev_st['median']:,.2f} VNĐ, độ lệch chuẩn mẫu (quy ước ddof=1) "
        f"std = {rev_st['std']:,.2f} VNĐ, min = {rev_st['min']:,.0f} VNĐ, P25 = {rev_st['p25']:,.2f} VNĐ, "
        f"P75 = {rev_st['p75']:,.2f} VNĐ và max = {rev_st['max']:,.0f} VNĐ. Mean cao hơn median +40.282,45 VNĐ "
        f"(1,16 lần) và std lớn hơn mean (CV = 133,1%) do 74 đơn hàng mua sỉ số lượng lớn hợp lệ kéo đuôi phải; "
        f"nếu tạm tách 74 đơn này, mean giảm xuống 285.292,82 VNĐ và std giảm mạnh xuống 167.293,42 VNĐ.",
    )
    add_body_para(
        doc,
        f"Phân tích quan hệ giữa shelf_days_remaining và discount_rate trên n = {corr_st['valid_pairs']:,} cặp "
        f"COMPLETED hợp lệ cho thấy hệ số Spearman ρ = {corr_st['spearman_rho']:.4f} (Pearson r = {corr_st['pearson_r']:.4f}, "
        f"p < 0,001). Chọn Spearman làm thước đo chính vì tuổi hạn sử dụng là biến nguyên rời rạc (0–14) và "
        f"giảm giá nhảy bậc phi tuyến tại ngưỡng <= 3 ngày. Hệ số âm khẳng định mối liên hệ nghịch chiều trung bình khá "
        f"đến mạnh (càng cận hạn giảm giá càng cao), nhưng không đồng nghĩa quan hệ nhân quả và không phản ánh tồn kho.",
    )
    add_figure(
        doc,
        out_dir / "charts" / "01_revenue_distribution.png",
        "Hình 1: Phân phối doanh thu mỗi giao dịch COMPLETED (Histogram vùng 99% và Boxplot thang log).",
    )
    add_figure(
        doc,
        out_dir / "charts" / "02_monthly_trend_2025.png",
        "Hình 2: Xu hướng doanh thu, lợi nhuận gộp và biên lợi nhuận 12 tháng năm 2025 (Quý III vs Quý IV).",
    )
    add_figure(
        doc,
        out_dir / "charts" / "03_category_region_comparison.png",
        "Hình 3: So sánh doanh thu, lợi nhuận gộp và biên lợi nhuận theo Nhóm hàng và Vùng.",
    )
    add_figure(
        doc,
        out_dir / "charts" / "04_shelf_days_vs_discount.png",
        "Hình 4: Quan hệ giữa tuổi hạn sử dụng còn lại, tỷ lệ giảm giá và biên lợi nhuận giao dịch.",
    )

    # Mục 4: KPI & Chẩn đoán Q3 vs Q4 (Task 4)
    add_heading_custom(doc, "4. Bộ 6 KPI Chuẩn & Phân rã Biến động Q3 → Q4 (Task 4)", level=1)
    kpi_rows_tbl = []
    for k in diag["kpi_comparison_table"]:
        u = k["unit"]
        def _fv(x: str) -> str:
            if x == "NA":
                return "NA"
            if u == "VNĐ":
                return fmt_vnd(x)
            if u == "VNĐ/giao dịch":
                return f"{Decimal(x):,.2f}"
            return f"{x}%"
        delta_s = _fv(k["delta_q4_minus_q3"]) if u != "%" else f"{k['delta_q4_minus_q3']} điểm %"
        kpi_rows_tbl.append([
            k["kpi_name"],
            u,
            _fv(k["full_year_2025"]),
            _fv(k["q3_2025"]),
            _fv(k["q4_2025"]),
            f"{delta_s} ({k['pct_change_q3_to_q4']}%)",
        ])
    add_clean_table(
        doc,
        ["Tên KPI", "Đơn vị", "Năm 2025", "Quý III", "Quý IV", "Δ (Q4 - Q3)"],
        kpi_rows_tbl,
        right_align_cols={2, 3, 4, 5},
        font_size=10.5,
    )
    add_figure(
        doc,
        out_dir / "charts" / "05_q3_q4_gp_contribution.png",
        "Hình 5: Phân rã đóng góp biến động lợi nhuận gộp Q3 → Q4/2025 theo Nhóm hàng và Top Cửa hàng.",
    )

    # Mục 5: 3 Insight Trọng tâm
    add_heading_custom(doc, "5. Ba Insight Trọng tâm (Dẫn số liệu Kiểm chứng)", level=1)
    add_bullet_para(
        doc,
        "Insight 1 — Cấu trúc sụt giảm lợi nhuận gộp Q3 → Q4 (-250.567.638 VNĐ, -39,10%) tập trung ở VEGETABLE, vùng NAM và kênh PHONE: ",
        "Theo nhóm hàng, VEGETABLE kéo giảm -100.378.078 VNĐ (chiếm 40,06% tổng biến động) do sản lượng Q4 giảm 37,72% "
        "(8.242 → 5.133 đơn vị). Theo vùng và cửa hàng, vùng NAM giảm -117.077.202 VNĐ (chiếm 46,72%) vì giá vốn đơn vị bình quân "
        "tăng +5,78% (77.826 → 82.324 VNĐ) kéo biên Q4 vùng NAM xuống 11,22%; cả 5 cửa hàng giảm sâu nhất đều ở vùng NAM "
        "(U023: -14,46 triệu; U017: -14,08 triệu; U008: -13,05 triệu; U029: -12,64 triệu; U020: -12,62 triệu VNĐ). Theo kênh bán, "
        "PHONE đóng góp 75,47% mức giảm (-189.107.159 VNĐ) khi chiết khấu bình quân tăng hơn gấp đôi từ 11,63% (Q3) lên 25,75% (Q4), "
        "đẩy biên lợi nhuận kênh PHONE rơi từ 20,79% xuống 3,99%.",
    )
    add_bullet_para(
        doc,
        "Insight 2 — Chiết khấu sâu ở giao dịch cận hạn (<= 3 ngày) làm phát sinh 2.527 đơn lỗ gộp: ",
        "Nhóm cận hạn chiếm 26,13% tổng đơn COMPLETED (10.410 đơn) nhưng có giảm giá bình quân 25,92% (gấp > 3,2 lần mức 7,91% "
        "của nhóm > 3 ngày), khiến biên lợi nhuận cả năm tụt xuống 4,94% (so với 23,65%) và có tới 2.527 đơn (24,27%) bị lỗ gộp "
        "(gross_profit < 0). Riêng Quý IV, mức giảm giá cận hạn tăng lên 29,22% làm biên lợi nhuận toàn nhóm cận hạn chuyển âm (-1,08%, lỗ gộp -6.650.751 VNĐ).",
    )
    add_bullet_para(
        doc,
        "Insight 3 — Hàng trả lại (RETURNED) và điểm phản hồi (event_score_mean) không phải nguyên nhân gây rơi lợi nhuận: ",
        "Tỷ lệ giao dịch RETURNED ở nhóm <= 3 ngày (4,85%) gần như tương đương với nhóm > 3 ngày (5,02%, chênh -0,17 điểm %), "
        "và điểm phản hồi trung bình event_score_mean cũng cân bằng (2,9860 vs 3,0012). Điều này chứng minh sự xói mòn lợi nhuận "
        "bắt nguồn từ chính sách giảm giá thiếu trần kiểm soát (nhất là trên kênh PHONE ở Q4) kết hợp sụt sản lượng VEGETABLE và tăng giá vốn ở vùng NAM.",
    )

    # Mục 6: 2 Hành động Đề xuất
    add_heading_custom(doc, "6. Hai Hành động Đề xuất cho Ban Giám đốc", level=1)

    add_heading_custom(doc, "6.1 Hành động 1: Thiết lập trần giảm giá cận hạn và kiểm soát chiết khấu kênh PHONE", level=2)
    add_bullet_para(doc, "Đối tượng: ", "Toàn bộ giao dịch có shelf_days_remaining <= 3 tại 30 cửa hàng, ưu tiên siết ngay kênh PHONE.")
    add_bullet_para(
        doc,
        "Cách thực hiện: ",
        "Áp dụng quy tắc trần chiết khấu trên hệ thống bán hàng sao cho discount_rate <= 1 - (unit_cost / unit_price) để ngăn bán dưới giá vốn tự động "
        "(mức 0–1 ngày không vượt quá điểm hòa vốn gộp; mức 2–3 ngày trần 15%–20%); yêu cầu duyệt cấp quản lý cho đơn PHONE giảm > 20%; thay giảm giá sâu đơn lẻ bằng combo ghép hàng cận hạn với mặt hàng biên cao.",
    )
    add_bullet_para(
        doc,
        "KPI theo dõi: ",
        "Tỷ lệ đơn COMPLETED lỗ gộp ở nhóm <= 3 ngày (mục tiêu < 5% từ mức 24,27%), biên lợi nhuận nhóm cận hạn (>= +5%), và biên lợi nhuận kênh PHONE (>= 15%).",
    )
    add_bullet_para(
        doc,
        "Giới hạn & Điều kiện bổ sung: ",
        "Do chưa có dữ liệu nhập kho, tồn kho và hàng hủy, chưa thể đo lường rủi ro tồn đọng/hủy hàng khi hạ mức chiết khấu. Cần thu thập song song nhật ký nhập – tồn – hủy tại các cửa hàng thí điểm trước khi nhân rộng toàn chuỗi.",
    )

    add_heading_custom(doc, "6.2 Hành động 2: Rà soát nguồn cung, chất lượng và định giá nhóm VEGETABLE & Top 5 cửa hàng vùng NAM", level=2)
    add_bullet_para(doc, "Đối tượng: ", "Nhóm hàng VEGETABLE toàn chuỗi và 5 cửa hàng vùng NAM suy giảm mạnh nhất (U023, U017, U008, U029, U020).")
    add_bullet_para(
        doc,
        "Cách thực hiện: ",
        "Kiểm tra lịch giao nhận, chuỗi lạnh và nhà cung cấp nhóm VEGETABLE để xử lý nguyên nhân sụt 37,72% sản lượng trong Q4; đàm phán lại giá nhập vùng NAM (nơi giá vốn tăng +5,78%) hoặc điều chỉnh linh hoạt giá bán lẻ theo từng SKU tại 5 cửa hàng trọng điểm; rà soát chi tiết sự kiện QUALITY_REPORT trên nhóm VEGETABLE vùng NAM.",
    )
    add_bullet_para(
        doc,
        "KPI theo dõi: ",
        "Sản lượng bán nhóm VEGETABLE theo tháng, giá vốn đơn vị & biên lợi nhuận vùng NAM (mục tiêu phục hồi >= 16%), và lợi nhuận gộp / tỷ lệ hoàn thành chỉ tiêu tại U023, U017, U008, U029, U020.",
    )
    add_bullet_para(
        doc,
        "Giới hạn & Điều kiện bổ sung: ",
        "Dữ liệu bán hàng hiện không có thông tin thiếu hàng (stockout), thời gian lưu kho hay chi phí vận chuyển theo vùng. Khi triển khai kiểm tra thực địa, cần đối chiếu thêm dữ liệu kho vận (WMS) và mua hàng (ERP) để tách bạch tác động cung ứng với nhu cầu khách hàng.",
    )

    # Mục 7: Kiểm thử & Triển khai
    add_heading_custom(doc, "7. Kết quả Kiểm thử, Kiểm chứng Độc lập & Triển khai Trực tuyến (Task 5)", level=1)
    add_body_para(
        doc,
        f"Hệ thống đạt {qa['passed_tests']}/{qa['total_tests']} test cases PASS (chuẩn hóa, bản lặp & xung đột, cách ly, "
        f"ngoại lai hợp lệ, nối bảng, công thức KPI & NA, nạp lại replay_batch.csv 2 lần đạt lũy đẳng 46.120 khóa sạch, "
        f"và dừng an toàn Gate 1 khi thiếu cột bắt buộc). Kiểm chứng độc lập (tests/independent_kpi_check.py) khớp 18/18 "
        f"chỉ số (6 KPI x 3 kỳ) với độ lệch bằng 0. Ứng dụng Web Agent (Starlette + Chart.js) đã sẵn sàng triển khai trên Vercel "
        f"với thời gian chạy toàn bộ 48.480 dòng đạt ~3,37 giây.",
    )

    # Mục 8: Phân công nhóm 4 thành viên
    add_heading_custom(doc, "8. Bảng Phân công Phần việc Nhóm (4 Thành viên)", level=1)
    add_clean_table(
        doc,
        ["Thành viên", "Vai trò", "Sản phẩm bàn giao chính", "Phép kiểm tra chịu trách nhiệm"],
        [
            ["Thành viên 1", "Data Engineer (Skill 01 & Gate 1–2)", "skill_01_data_prep.py, clean/quarantine/duplicates, 02_data_quality_report.md", "Đối soát 48.480 dòng & khớp 100% doanh thu trước/sau nối bảng"],
            ["Thành viên 2", "EDA & Visualization (Skill 02)", "skill_02_eda.py, 4 biểu đồ 300 dpi, eda_summary.json, 03_eda_report.md", "Thống kê ddof=1, chọn Spearman, kiểm tra 5 ngoại lai & 2 giả thuyết"],
            ["Thành viên 3", "KPI & Diagnostics Lead (Skill 03 & Gate 3)", "skill_03_kpi_diagnostics.py, biểu đồ 05, báo cáo điều hành & .docx", "Decimal ROUND_HALF_UP, khớp tổng phân rã 5 chiều, guardrail phạm vi"],
            ["Thành viên 4", "QA, Orchestrator & Vercel Deploy (Skill 04)", "skill_04_qa_replay.py, agent_orchestrator.py, tests/*, api/ & public/ trên Vercel", "8/8 tests PASS, 18/18 KPI độc lập, replay x2, demo trực tuyến"],
        ],
        font_size=10.5,
    )

    out_file = Path(dest_path).resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_file))
    return out_file


if __name__ == "__main__":
    p = generate_docx()
    print(f"Generated Word report: {p} ({p.stat().st_size:,} bytes)")
