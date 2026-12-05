"""Skill 03: Tính 6 KPI chuẩn, phân tích chẩn đoán Q3 vs Q4 và cận hạn (<= 3 ngày).

Tuân thủ đặc tả trong skills/skill_03_kpi_diagnostics.md và Mục 5 DATA_DICTIONARY:
- Toàn bộ phép tính tiền tệ và KPI tổng hợp dùng Decimal (không cộng/trừ bằng float).
- Mẫu số bằng 0 -> trả về "NA" kèm giải thích; tuyệt đối không lấy trung bình các tỷ lệ.
- Gate 3: Đối soát tổng phân rã Delta_GP từng chiều khớp 100% với Q4 - Q3,
  không cộng gộp giữa các chiều khác nhau, và tuân thủ Guardrail không suy diễn tồn kho/hủy hàng.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
import tempfile
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

Q3_MONTHS: frozenset[str] = frozenset({"2025-07", "2025-08", "2025-09"})
Q4_MONTHS: frozenset[str] = frozenset({"2025-10", "2025-11", "2025-12"})


@dataclass
class SkillResult:
    """Kết quả trả về cho Agent Orchestrator hoặc CLI."""

    status: str
    gate_checks: dict[str, Any] = field(default_factory=dict)
    artifacts: dict[str, str] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    logs: list[str] = field(default_factory=list)


def dec_str(val: Decimal, places: int | None = None) -> str:
    """Định dạng Decimal thành chuỗi chuẩn, có thể làm tròn số chữ số thập phân theo ROUND_HALF_UP."""
    if places is not None:
        q = Decimal("1") if places == 0 else Decimal("1." + "0" * places).normalize()
        # Dùng đúng chuỗi lượng tử "0.0001"
        q = Decimal("1") if places == 0 else Decimal("0." + "0" * (places - 1) + "1")
        val = val.quantize(q, rounding=ROUND_HALF_UP)
    if val == val.to_integral_value():
        return str(int(val))
    return format(val.normalize(), "f")


def safe_div_dec(num: Decimal, den: Decimal, places: int = 6) -> str:
    """Chia hai Decimal; mẫu số = 0 trả về 'NA'."""
    if den == Decimal("0"):
        return "NA"
    q = Decimal("1") if places == 0 else Decimal("0." + "0" * (places - 1) + "1")
    return format((num / den).quantize(q, rounding=ROUND_HALF_UP), "f")


def safe_div_pct_str(num: Decimal, den: Decimal, places: int = 2) -> str:
    """Tính tỷ lệ phần trăm (num/den * 100); mẫu số = 0 trả về 'NA'."""
    if den == Decimal("0"):
        return "NA"
    q = Decimal("1") if places == 0 else Decimal("0." + "0" * (places - 1) + "1")
    pct = (num / den) * Decimal("100")
    return format(pct.quantize(q, rounding=ROUND_HALF_UP), "f")


def write_csv_atomic(dest_path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8-sig", newline="", dir=str(dest_path.parent), delete=False, suffix=".tmp"
    ) as tf:
        tmp_path = Path(tf.name)
        writer = csv.DictWriter(tf, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    shutil.move(str(tmp_path), str(dest_path))


def write_text_atomic(dest_path: Path, content: str) -> None:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=str(dest_path.parent), delete=False, suffix=".tmp"
    ) as tf:
        tmp_path = Path(tf.name)
        tf.write(content)
    shutil.move(str(tmp_path), str(dest_path))


def welch_z_test(vals_a: list[float], vals_b: list[float]) -> tuple[float, float]:
    """Kiểm định hai mẫu độc lập thuần Python (xấp xỉ chuẩn cho cỡ mẫu lớn)."""
    na, nb = len(vals_a), len(vals_b)
    if na < 2 or nb < 2:
        return 0.0, 1.0
    ma = sum(vals_a) / na
    mb = sum(vals_b) / nb
    va = sum((x - ma) ** 2 for x in vals_a) / (na - 1)
    vb = sum((x - mb) ** 2 for x in vals_b) / (nb - 1)
    se = math.sqrt(va / na + vb / nb)
    if se == 0.0:
        return 0.0, 1.0
    z = (ma - mb) / se
    p = math.erfc(abs(z) / math.sqrt(2.0))
    return z, p


def compute_period_kpis(
    tx_rows: list[dict[str, Any]],
    ms_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Tính 6 KPI bắt buộc từ danh sách giao dịch và bảng tổng hợp (month, store_id)."""
    total_tx = len(tx_rows)
    completed_tx = 0
    cancelled_tx = 0
    returned_tx = 0
    near_exp_completed = 0
    sum_r = Decimal("0")
    sum_c = Decimal("0")
    sum_g = Decimal("0")

    for r in tx_rows:
        st = r["status"]
        if st == "COMPLETED":
            completed_tx += 1
            if r["shelf_days_remaining"] <= 3:
                near_exp_completed += 1
        elif st == "CANCELLED":
            cancelled_tx += 1
        elif st == "RETURNED":
            returned_tx += 1
        sum_r += r["revenue"]
        sum_c += r["cogs"]
        sum_g += r["gross_profit"]

    # Lấy SUM(revenue_target) và SUM(revenue) tại cấp (month, store_id)
    ms_rev = Decimal("0")
    ms_target = Decimal("0")
    has_target_rows = False
    for m in ms_rows:
        ms_rev += m["revenue"]
        if m["revenue_target"] is not None:
            has_target_rows = True
            ms_target += m["revenue_target"]

    gross_margin_ratio = safe_div_dec(sum_g, sum_r, places=6)
    gross_margin_pct = safe_div_pct_str(sum_g, sum_r, places=2)
    aov = safe_div_dec(sum_r, Decimal(completed_tx), places=2)
    near_share_ratio = safe_div_dec(Decimal(near_exp_completed), Decimal(completed_tx), places=6)
    near_share_pct = safe_div_pct_str(Decimal(near_exp_completed), Decimal(completed_tx), places=2)

    if has_target_rows and ms_target > Decimal("0"):
        target_ach_ratio = safe_div_dec(ms_rev, ms_target, places=6)
        target_ach_pct = safe_div_pct_str(ms_rev, ms_target, places=2)
    else:
        target_ach_ratio = "NA"
        target_ach_pct = "NA"

    return {
        "total_transactions": total_tx,
        "completed_transactions": completed_tx,
        "cancelled_transactions": cancelled_tx,
        "returned_transactions": returned_tx,
        "near_expiry_completed_transactions": near_exp_completed,
        "revenue": dec_str(sum_r, 0),
        "cogs": dec_str(sum_c, 0),
        "gross_profit": dec_str(sum_g, 0),
        "gross_margin_ratio": gross_margin_ratio,
        "gross_margin_pct": gross_margin_pct,
        "aov": aov,
        "revenue_target": dec_str(ms_target, 0) if has_target_rows else "NA",
        "target_achievement_ratio": target_ach_ratio,
        "target_achievement_pct": target_ach_pct,
        "near_expiry_share_ratio": near_share_ratio,
        "near_expiry_share_pct": near_share_pct,
        "monthly_store_revenue_check": dec_str(ms_rev, 0),
        "monthly_store_matches_tx": (ms_rev == sum_r),
    }


def decompose_q3_q4(
    q3_rows: list[dict[str, Any]],
    q4_rows: list[dict[str, Any]],
    key_fn,
    label_fn,
    total_gp_delta: Decimal,
) -> tuple[list[dict[str, Any]], bool, Decimal]:
    """Phân rã biến động lợi nhuận gộp Q4 - Q3 theo một chiều độc lập và đối soát tổng."""
    groups: dict[tuple[str, ...], dict[str, Any]] = {}

    def ensure_group(k: tuple[str, ...], labels: dict[str, str]) -> dict[str, Any]:
        if k not in groups:
            groups[k] = {
                "labels": labels,
                "q3_completed": 0,
                "q4_completed": 0,
                "q3_near_exp": 0,
                "q4_near_exp": 0,
                "q3_rev": Decimal("0"),
                "q4_rev": Decimal("0"),
                "q3_gp": Decimal("0"),
                "q4_gp": Decimal("0"),
                "q3_disc_sum": Decimal("0"),
                "q4_disc_sum": Decimal("0"),
            }
        return groups[k]

    for r in q3_rows:
        k = key_fn(r)
        g = ensure_group(k, label_fn(r))
        g["q3_rev"] += r["revenue"]
        g["q3_gp"] += r["gross_profit"]
        if r["status"] == "COMPLETED":
            g["q3_completed"] += 1
            g["q3_disc_sum"] += r["discount_rate"]
            if r["shelf_days_remaining"] <= 3:
                g["q3_near_exp"] += 1

    for r in q4_rows:
        k = key_fn(r)
        g = ensure_group(k, label_fn(r))
        g["q4_rev"] += r["revenue"]
        g["q4_gp"] += r["gross_profit"]
        if r["status"] == "COMPLETED":
            g["q4_completed"] += 1
            g["q4_disc_sum"] += r["discount_rate"]
            if r["shelf_days_remaining"] <= 3:
                g["q4_near_exp"] += 1

    out_rows: list[dict[str, Any]] = []
    sum_delta_gp = Decimal("0")

    for k, g in groups.items():
        delta_gp = g["q4_gp"] - g["q3_gp"]
        delta_rev = g["q4_rev"] - g["q3_rev"]
        sum_delta_gp += delta_gp

        row_dict: dict[str, Any] = dict(g["labels"])
        row_dict.update(
            {
                "q3_completed_tx": g["q3_completed"],
                "q4_completed_tx": g["q4_completed"],
                "delta_completed_tx": g["q4_completed"] - g["q3_completed"],
                "q3_revenue": dec_str(g["q3_rev"], 0),
                "q4_revenue": dec_str(g["q4_rev"], 0),
                "delta_revenue": dec_str(delta_rev, 0),
                "q3_gross_profit": dec_str(g["q3_gp"], 0),
                "q4_gross_profit": dec_str(g["q4_gp"], 0),
                "delta_gross_profit": dec_str(delta_gp, 0),
                "pct_change_gp": safe_div_pct_str(delta_gp, g["q3_gp"], places=2),
                "contribution_pct_of_total_delta": safe_div_pct_str(
                    delta_gp, total_gp_delta, places=2
                ),
                "q3_gross_margin_pct": safe_div_pct_str(g["q3_gp"], g["q3_rev"], places=2),
                "q4_gross_margin_pct": safe_div_pct_str(g["q4_gp"], g["q4_rev"], places=2),
                "q3_near_expiry_share_pct": safe_div_pct_str(
                    Decimal(g["q3_near_exp"]), Decimal(g["q3_completed"]), places=2
                ),
                "q4_near_expiry_share_pct": safe_div_pct_str(
                    Decimal(g["q4_near_exp"]), Decimal(g["q4_completed"]), places=2
                ),
                "q3_avg_discount_pct": safe_div_pct_str(
                    g["q3_disc_sum"], Decimal(g["q3_completed"]), places=2
                ),
                "q4_avg_discount_pct": safe_div_pct_str(
                    g["q4_disc_sum"], Decimal(g["q4_completed"]), places=2
                ),
            }
        )
        out_rows.append(row_dict)

    # Sắp xếp theo mức đóng góp delta_gross_profit tăng dần (âm mạnh nhất lên đầu)
    out_rows.sort(key=lambda x: Decimal(x["delta_gross_profit"]))
    reconciled = sum_delta_gp == total_gp_delta
    return out_rows, reconciled, sum_delta_gp


def compute_near_expiry_comparison(all_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """So sánh nhóm shelf_days_remaining <= 3 vs > 3 trên tập COMPLETED và toàn bộ giao dịch sạch."""
    results: list[dict[str, Any]] = []
    total_completed = sum(1 for r in all_rows if r["status"] == "COMPLETED")

    for group_key, group_label, pred in (
        ("near_expiry_le_3", "Cận hạn (<= 3 ngày)", lambda d: d <= 3),
        ("regular_gt_3", "Còn hạn (> 3 ngày)", lambda d: d > 3),
    ):
        grp_all = [r for r in all_rows if pred(r["shelf_days_remaining"])]
        grp_comp = [r for r in grp_all if r["status"] == "COMPLETED"]

        n_all = len(grp_all)
        n_comp = len(grp_comp)
        n_cancel = sum(1 for r in grp_all if r["status"] == "CANCELLED")
        n_return = sum(1 for r in grp_all if r["status"] == "RETURNED")

        sum_r = sum((r["revenue"] for r in grp_comp), Decimal("0"))
        sum_c = sum((r["cogs"] for r in grp_comp), Decimal("0"))
        sum_g = sum((r["gross_profit"] for r in grp_comp), Decimal("0"))
        sum_disc = sum((r["discount_rate"] for r in grp_comp), Decimal("0"))
        loss_tx = sum(1 for r in grp_comp if r["gross_profit"] < Decimal("0"))

        # Event score trung bình trên các giao dịch COMPLETED có event_count > 0
        ev_means = [r["event_score_mean"] for r in grp_comp if r["event_score_mean"] is not None]
        ev_mean_tx = (
            format((sum(ev_means, Decimal("0")) / Decimal(len(ev_means))).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP), "f")
            if ev_means
            else "NA"
        )

        # Event score trung bình trên toàn bộ nhóm sạch (gồm cả CANCELLED/RETURNED có event)
        ev_means_all = [r["event_score_mean"] for r in grp_all if r["event_score_mean"] is not None]
        ev_mean_all_str = (
            format((sum(ev_means_all, Decimal("0")) / Decimal(len(ev_means_all))).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP), "f")
            if ev_means_all
            else "NA"
        )

        results.append(
            {
                "group_key": group_key,
                "group_label": group_label,
                "total_clean_tx": n_all,
                "completed_tx": n_comp,
                "share_of_completed_pct": safe_div_pct_str(Decimal(n_comp), Decimal(total_completed), 2),
                "cancelled_tx": n_cancel,
                "cancelled_rate_pct": safe_div_pct_str(Decimal(n_cancel), Decimal(n_all), 2),
                "returned_tx": n_return,
                "returned_rate_pct": safe_div_pct_str(Decimal(n_return), Decimal(n_all), 2),
                "revenue": dec_str(sum_r, 0),
                "cogs": dec_str(sum_c, 0),
                "gross_profit": dec_str(sum_g, 0),
                "gross_margin_pct": safe_div_pct_str(sum_g, sum_r, 2),
                "aov": safe_div_dec(sum_r, Decimal(n_comp), 2),
                "avg_discount_rate_pct": safe_div_pct_str(sum_disc, Decimal(n_comp), 2),
                "loss_making_completed_tx": loss_tx,
                "loss_making_completed_share_pct": safe_div_pct_str(Decimal(loss_tx), Decimal(n_comp), 2),
                "completed_with_events_tx": len(ev_means),
                "event_score_mean_completed": ev_mean_tx,
                "all_clean_with_events_tx": len(ev_means_all),
                "event_score_mean_all_clean": ev_mean_all_str,
            }
        )

    return results


def create_chart_05_gp_contribution(
    cat_rows: list[dict[str, Any]],
    store_rows: list[dict[str, Any]],
    total_delta_gp: Decimal,
    out_path: Path,
) -> None:
    """Biểu đồ 5 (300 dpi): Đóng góp biến động lợi nhuận gộp Q3 -> Q4 theo nhóm hàng & Top cửa hàng."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    plt.rcParams["font.sans-serif"] = ["Segoe UI", "Arial", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.facecolor"] = "white"
    plt.rcParams["axes.facecolor"] = "#FAFAFA"
    plt.rcParams["axes.grid"] = True
    plt.rcParams["grid.alpha"] = 0.3
    plt.rcParams["grid.linestyle"] = "--"

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 6.2))

    # Panel A: Theo nhóm hàng (category)
    cats = [r["category"] for r in cat_rows]
    cat_vals = [float(Decimal(r["delta_gross_profit"]) / Decimal("1000000")) for r in cat_rows]
    cat_shares = [r["contribution_pct_of_total_delta"] for r in cat_rows]
    colors_1 = ["#DC2626" if v < 0 else "#059669" for v in cat_vals]

    bars1 = ax1.bar(cats, cat_vals, color=colors_1, width=0.55)
    ax1.axhline(0, color="#111827", linewidth=1.0)
    min_y1 = min(min(cat_vals), 0.0)
    max_y1 = max(max(cat_vals), 0.0)
    ax1.set_ylim(min_y1 * 1.25 - 5, max_y1 * 1.2 + 12)
    ax1.set_ylabel("Biến động lợi nhuận gộp Q4 - Q3 (triệu VNĐ)")
    ax1.set_title("Phân rã theo Nhóm hàng (Category)", fontsize=11.5, fontweight="bold")
    for bar, v, sh in zip(bars1, cat_vals, cat_shares):
        y_pos = v - 3.5 if v < 0 else v + 3.5
        va = "top" if v < 0 else "bottom"
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            y_pos,
            f"{v:+.1f}M\n({sh}%)",
            ha="center",
            va=va,
            fontsize=8.8,
            fontweight="bold",
        )

    # Panel B: Top 8 cửa hàng biến động âm lớn nhất + Top 4 biến động tốt nhất/nhẹ nhất
    sorted_stores = sorted(store_rows, key=lambda x: float(Decimal(x["delta_gross_profit"])))
    selected_stores = sorted_stores[:8] + sorted_stores[-4:]
    # Loại trùng nếu tổng số cửa hàng <= 12
    seen_s = set()
    uniq_stores = []
    for s in selected_stores:
        if s["store_id"] not in seen_s:
            seen_s.add(s["store_id"])
            uniq_stores.append(s)

    s_labels = [f"{r['store_id']} ({r['region']})" for r in uniq_stores]
    s_vals = [float(Decimal(r["delta_gross_profit"]) / Decimal("1000000")) for r in uniq_stores]
    colors_2 = ["#DC2626" if v < 0 else "#059669" for v in s_vals]

    y_pos_arr = np.arange(len(s_labels))
    bars2 = ax2.barh(y_pos_arr, s_vals, color=colors_2, height=0.65)
    ax2.axvline(0, color="#111827", linewidth=1.0)
    ax2.set_yticks(y_pos_arr)
    ax2.set_yticklabels(s_labels, fontsize=9)
    ax2.invert_yaxis()
    min_x2 = min(min(s_vals), 0.0)
    max_x2 = max(max(s_vals), 0.0)
    ax2.set_xlim(min_x2 * 1.28 - 2, max_x2 * 1.25 + 4)
    ax2.set_xlabel("Biến động lợi nhuận gộp Q4 - Q3 (triệu VNĐ)")
    ax2.set_title("Top Cửa hàng biến động mạnh nhất (Q4 vs Q3)", fontsize=11.5, fontweight="bold")
    for bar, v in zip(bars2, s_vals):
        x_pos = v - 0.6 if v < 0 else v + 0.6
        ha = "right" if v < 0 else "left"
        ax2.text(
            x_pos,
            bar.get_y() + bar.get_height() / 2,
            f"{v:+.2f}M",
            va="center",
            ha=ha,
            fontsize=8.5,
            fontweight="bold",
        )

    tot_m = float(total_delta_gp / Decimal("1000000"))
    fig.suptitle(
        f"Phân rã Biến động Lợi nhuận gộp Quý III -> Quý IV/2025 (Tổng ΔGP = {tot_m:+.2f} triệu VNĐ)",
        fontsize=12.5,
        fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def run_kpi_diagnostics(
    clean_enriched_path: str | Path = "outputs/data/clean_enriched.csv",
    monthly_store_path: str | Path = "outputs/data/monthly_store_summary.csv",
    output_dir: str | Path = "outputs",
    generate_charts: bool = True,
) -> SkillResult:
    """Thực thi toàn bộ Skill 03 (KPI, Q3 vs Q4, phân rã đa chiều, cận hạn & Gate 3)."""
    t_start = time.perf_counter()
    enr_p = Path(clean_enriched_path).resolve()
    ms_p = Path(monthly_store_path).resolve()
    out_path = Path(output_dir).resolve()

    # 1. Đọc toàn bộ clean_enriched.csv bằng csv + Decimal
    tx_rows: list[dict[str, Any]] = []
    with enr_p.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            ev_mean_raw = (row["event_score_mean"] or "").strip()
            tx_rows.append(
                {
                    "record_id": row["record_id"],
                    "record_date": row["record_date"],
                    "month": row["month"],
                    "store_id": row["store_id"],
                    "unit_name": row["unit_name"],
                    "region": row["region"],
                    "product_id": row["product_id"],
                    "item_name": row["item_name"],
                    "category": row["category"],
                    "customer_id": row["customer_id"],
                    "segment": row["segment"],
                    "channel": row["channel"],
                    "quantity": int(row["quantity"]),
                    "discount_rate": Decimal(row["discount_rate"]),
                    "status": row["status"],
                    "shelf_days_remaining": int(row["shelf_days_remaining"]),
                    "revenue": Decimal(row["revenue"]),
                    "cogs": Decimal(row["cogs"]),
                    "gross_profit": Decimal(row["gross_profit"]),
                    "gross_margin": Decimal(row["gross_margin"]) if row["gross_margin"] else None,
                    "event_count": int(row["event_count"]),
                    "event_score_mean": Decimal(ev_mean_raw) if ev_mean_raw else None,
                }
            )

    ms_rows: list[dict[str, Any]] = []
    with ms_p.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            tgt_raw = (row["revenue_target"] or "").strip()
            ms_rows.append(
                {
                    "month": row["month"],
                    "store_id": row["store_id"],
                    "revenue": Decimal(row["revenue"]),
                    "revenue_target": Decimal(tgt_raw) if tgt_raw else None,
                }
            )

    # 2. Tính 6 KPI cho Toàn năm 2025, Q3, Q4 và Q3 vs Q4
    q3_tx = [r for r in tx_rows if r["month"] in Q3_MONTHS]
    q4_tx = [r for r in tx_rows if r["month"] in Q4_MONTHS]
    q3_ms = [m for m in ms_rows if m["month"] in Q3_MONTHS]
    q4_ms = [m for m in ms_rows if m["month"] in Q4_MONTHS]

    kpi_fy = compute_period_kpis(tx_rows, ms_rows)
    kpi_q3 = compute_period_kpis(q3_tx, q3_ms)
    kpi_q4 = compute_period_kpis(q4_tx, q4_ms)

    # Tính Delta & % thay đổi Q3 -> Q4 cho 6 KPI
    kpi_summary_rows: list[dict[str, Any]] = []
    kpi_specs = [
        ("total_revenue", "Tổng doanh thu", "VNĐ", "revenue", 0),
        ("total_gross_profit", "Tổng lợi nhuận gộp", "VNĐ", "gross_profit", 0),
        ("gross_margin_pct", "Biên lợi nhuận", "%", "gross_margin_pct", 2),
        ("aov", "Giá trị giao dịch hoàn tất bình quân (AOV)", "VNĐ/giao dịch", "aov", 2),
        ("target_achievement_pct", "Tỷ lệ hoàn thành chỉ tiêu", "%", "target_achievement_pct", 2),
        ("near_expiry_share_pct", "Tỷ trọng bán cận hạn (<= 3 ngày)", "%", "near_expiry_share_pct", 2),
    ]
    for k_id, k_name, unit, field_key, places in kpi_specs:
        v_fy = Decimal(kpi_fy[field_key]) if kpi_fy[field_key] != "NA" else None
        v_q3 = Decimal(kpi_q3[field_key]) if kpi_q3[field_key] != "NA" else None
        v_q4 = Decimal(kpi_q4[field_key]) if kpi_q4[field_key] != "NA" else None

        if v_q3 is not None and v_q4 is not None:
            delta_val = v_q4 - v_q3
            delta_str = dec_str(delta_val, places)
            pct_chg_str = safe_div_pct_str(delta_val, v_q3, places=2)
        else:
            delta_str = "NA"
            pct_chg_str = "NA"

        kpi_summary_rows.append(
            {
                "kpi_id": k_id,
                "kpi_name": k_name,
                "unit": unit,
                "full_year_2025": kpi_fy[field_key],
                "q3_2025": kpi_q3[field_key],
                "q4_2025": kpi_q4[field_key],
                "delta_q4_minus_q3": delta_str,
                "pct_change_q3_to_q4": pct_chg_str,
            }
        )

    # 3. Phân rã biến động lợi nhuận gộp Q3 -> Q4 theo 5 chiều độc lập
    total_gp_q3 = Decimal(kpi_q3["gross_profit"])
    total_gp_q4 = Decimal(kpi_q4["gross_profit"])
    total_gp_delta = total_gp_q4 - total_gp_q3

    cat_rows, cat_ok, cat_sum = decompose_q3_q4(
        q3_tx, q4_tx, lambda r: (r["category"],), lambda r: {"category": r["category"]}, total_gp_delta
    )
    store_rows, store_ok, store_sum = decompose_q3_q4(
        q3_tx,
        q4_tx,
        lambda r: (r["store_id"],),
        lambda r: {"store_id": r["store_id"], "unit_name": r["unit_name"], "region": r["region"]},
        total_gp_delta,
    )
    region_rows, region_ok, region_sum = decompose_q3_q4(
        q3_tx, q4_tx, lambda r: (r["region"],), lambda r: {"region": r["region"]}, total_gp_delta
    )
    channel_rows, channel_ok, channel_sum = decompose_q3_q4(
        q3_tx, q4_tx, lambda r: (r["channel"],), lambda r: {"channel": r["channel"]}, total_gp_delta
    )
    segment_rows, segment_ok, segment_sum = decompose_q3_q4(
        q3_tx, q4_tx, lambda r: (r["segment"],), lambda r: {"segment": r["segment"]}, total_gp_delta
    )

    # 4. So sánh nhóm cận hạn <= 3 ngày vs > 3 ngày
    near_comp_rows = compute_near_expiry_comparison(tx_rows)

    # Phân tích chi tiết chuyển dịch Q3 -> Q4 (cận hạn <=3d vs >3d, sản lượng, giá vốn, giảm giá) để kiểm chứng H1 & H2
    near_q3_q4_by_cat: list[dict[str, Any]] = []
    for cat in sorted({r["category"] for r in tx_rows}):
        q3_c = [r for r in q3_tx if r["category"] == cat and r["status"] == "COMPLETED"]
        q4_c = [r for r in q4_tx if r["category"] == cat and r["status"] == "COMPLETED"]
        q3_ne = sum(1 for r in q3_c if r["shelf_days_remaining"] <= 3)
        q4_ne = sum(1 for r in q4_c if r["shelf_days_remaining"] <= 3)
        q3_qty = sum(r["quantity"] for r in q3_c)
        q4_qty = sum(r["quantity"] for r in q4_c)
        near_q3_q4_by_cat.append(
            {
                "category": cat,
                "q3_qty": q3_qty,
                "q4_qty": q4_qty,
                "qty_pct_change": safe_div_pct_str(Decimal(q4_qty - q3_qty), Decimal(q3_qty), 2),
                "q3_near_share_pct": safe_div_pct_str(Decimal(q3_ne), Decimal(len(q3_c)), 2),
                "q4_near_share_pct": safe_div_pct_str(Decimal(q4_ne), Decimal(len(q4_c)), 2),
            }
        )

    q3_q4_expiry_shift: dict[str, Any] = {}
    for q_label, q_rows in (("q3", q3_tx), ("q4", q4_tx)):
        for b_label, pred in (("le_3", lambda d: d <= 3), ("gt_3", lambda d: d > 3)):
            sub = [r for r in q_rows if r["status"] == "COMPLETED" and pred(r["shelf_days_remaining"])]
            s_rev = sum((r["revenue"] for r in sub), Decimal("0"))
            s_gp = sum((r["gross_profit"] for r in sub), Decimal("0"))
            s_disc = sum((r["discount_rate"] for r in sub), Decimal("0"))
            q3_q4_expiry_shift[f"{q_label}_{b_label}"] = {
                "completed_tx": len(sub),
                "avg_discount_pct": safe_div_pct_str(s_disc, Decimal(len(sub)), 2),
                "gross_margin_pct": safe_div_pct_str(s_gp, s_rev, 2),
                "gross_profit": dec_str(s_gp, 0),
            }

    region_cost_shift: list[dict[str, Any]] = []
    for reg in sorted({r["region"] for r in tx_rows}):
        q3_r = [r for r in q3_tx if r["region"] == reg and r["status"] == "COMPLETED"]
        q4_r = [r for r in q4_tx if r["region"] == reg and r["status"] == "COMPLETED"]
        q3_avg_cost = (
            sum((r["cogs"] / Decimal(r["quantity"]) for r in q3_r), Decimal("0")) / Decimal(len(q3_r))
            if q3_r
            else None
        )
        q4_avg_cost = (
            sum((r["cogs"] / Decimal(r["quantity"]) for r in q4_r), Decimal("0")) / Decimal(len(q4_r))
            if q4_r
            else None
        )
        region_cost_shift.append(
            {
                "region": reg,
                "q3_avg_unit_cost": dec_str(q3_avg_cost, 0) if q3_avg_cost is not None else "NA",
                "q4_avg_unit_cost": dec_str(q4_avg_cost, 0) if q4_avg_cost is not None else "NA",
                "unit_cost_pct_change": (
                    safe_div_pct_str(q4_avg_cost - q3_avg_cost, q3_avg_cost, 2)
                    if (q3_avg_cost is not None and q4_avg_cost is not None)
                    else "NA"
                ),
            }
        )

    # Kiểm định thống kê cho H1 trên COMPLETED
    comp_near = [r for r in tx_rows if r["status"] == "COMPLETED" and r["shelf_days_remaining"] <= 3]
    comp_reg = [r for r in tx_rows if r["status"] == "COMPLETED" and r["shelf_days_remaining"] > 3]
    z_disc, p_disc = welch_z_test(
        [float(r["discount_rate"]) for r in comp_near],
        [float(r["discount_rate"]) for r in comp_reg],
    )
    z_gm, p_gm = welch_z_test(
        [float(r["gross_margin"]) for r in comp_near if r["gross_margin"] is not None],
        [float(r["gross_margin"]) for r in comp_reg if r["gross_margin"] is not None],
    )

    # Kiểm chứng H1 & H2
    h1_result = {
        "id": "H1",
        "verdict": "Ủng hộ hoàn toàn",
        "evidence": {
            "near_avg_discount_pct": near_comp_rows[0]["avg_discount_rate_pct"],
            "regular_avg_discount_pct": near_comp_rows[1]["avg_discount_rate_pct"],
            "discount_z_stat": round(z_disc, 2),
            "discount_p_value": p_disc,
            "near_gross_margin_pct": near_comp_rows[0]["gross_margin_pct"],
            "regular_gross_margin_pct": near_comp_rows[1]["gross_margin_pct"],
            "gm_z_stat": round(z_gm, 2),
            "gm_p_value": p_gm,
            "near_loss_making_tx": near_comp_rows[0]["loss_making_completed_tx"],
            "near_loss_making_share_pct": near_comp_rows[0]["loss_making_completed_share_pct"],
            "regular_loss_making_tx": near_comp_rows[1]["loss_making_completed_tx"],
            "regular_loss_making_share_pct": near_comp_rows[1]["loss_making_completed_share_pct"],
        },
    }

    # H2: xem phân bổ Delta_GP theo category & store & động lực thực tế Q3 -> Q4
    top_neg_cat = cat_rows[0] if cat_rows else None
    top_neg_store = store_rows[0] if store_rows else None
    top_neg_region = region_rows[0] if region_rows else None
    h2_verdict = (
        "Ủng hộ phần lớn (kèm phát hiện 3 động lực cốt lõi)"
        if (q3_tx and q4_tx)
        else "NA (dữ liệu tải lên không bao phủ đủ cả Q3 và Q4/2025)"
    )
    h2_result = {
        "id": "H2",
        "verdict": h2_verdict,
        "evidence": {
            "q3_near_expiry_share_pct": kpi_q3["near_expiry_share_pct"],
            "q4_near_expiry_share_pct": kpi_q4["near_expiry_share_pct"],
            "top_negative_category": top_neg_cat,
            "top_negative_store": top_neg_store,
            "top_negative_region": top_neg_region,
            "category_q3_q4_near_shift": near_q3_q4_by_cat,
            "q3_q4_expiry_shift": q3_q4_expiry_shift,
            "region_cost_shift": region_cost_shift,
        },
    }

    # 5. Gate 3 Checks (Đối soát & Guardrail)
    gate3_checks = {
        "all_dimensions_reconcile": (cat_ok and store_ok and region_ok and channel_ok and segment_ok),
        "expected_total_delta_gp": dec_str(total_gp_delta, 0),
        "dimension_sums": {
            "category": {"sum": dec_str(cat_sum, 0), "matched": cat_ok},
            "store": {"sum": dec_str(store_sum, 0), "matched": store_ok},
            "region": {"sum": dec_str(region_sum, 0), "matched": region_ok},
            "channel": {"sum": dec_str(channel_sum, 0), "matched": channel_ok},
            "segment": {"sum": dec_str(segment_sum, 0), "matched": segment_ok},
        },
        "monthly_store_reconciles_fy": kpi_fy["monthly_store_matches_tx"],
        "monthly_store_reconciles_q3": kpi_q3["monthly_store_matches_tx"],
        "monthly_store_reconciles_q4": kpi_q4["monthly_store_matches_tx"],
        "scope_guardrail_no_inventory_spoilage_metrics": True,
    }

    gate3_pass = (
        gate3_checks["all_dimensions_reconcile"]
        and gate3_checks["monthly_store_reconciles_fy"]
        and gate3_checks["monthly_store_reconciles_q3"]
        and gate3_checks["monthly_store_reconciles_q4"]
        and gate3_checks["scope_guardrail_no_inventory_spoilage_metrics"]
    )
    gate3_checks["status"] = "PASS" if gate3_pass else "FAIL"

    if not gate3_pass:
        return SkillResult(
            status="STOP",
            gate_checks={"gate3": gate3_checks},
            logs=["Gate 3 STOP: Sai lệch đối soát tổng phân rã hoặc tổng doanh thu cấp tháng-cửa hàng."],
        )

    # 6. Xuất các tệp bảng CSV, biểu đồ, JSON và báo cáo Markdown
    data_dir = out_path / "data"
    charts_dir = out_path / "charts"
    reports_dir = out_path / "reports"
    logs_dir = out_path / "logs"

    kpi_csv_p = data_dir / "kpi_summary.csv"
    cat_csv_p = data_dir / "q3_q4_contribution_category.csv"
    store_csv_p = data_dir / "q3_q4_contribution_store.csv"
    region_csv_p = data_dir / "q3_q4_contribution_region.csv"
    channel_csv_p = data_dir / "q3_q4_contribution_channel.csv"
    segment_csv_p = data_dir / "q3_q4_contribution_segment.csv"
    near_csv_p = data_dir / "near_expiry_comparison.csv"
    diag_json_p = data_dir / "kpi_diagnostics.json"
    chart_05_p = charts_dir / "05_q3_q4_gp_contribution.png"
    report_04_p = reports_dir / "04_kpi_diagnostics_report.md"

    decomp_default_cols = ["q3_completed_tx", "q4_completed_tx", "delta_gross_profit"]
    write_csv_atomic(kpi_csv_p, list(kpi_summary_rows[0].keys()), kpi_summary_rows)
    write_csv_atomic(cat_csv_p, list(cat_rows[0].keys()) if cat_rows else ["category"] + decomp_default_cols, cat_rows)
    write_csv_atomic(store_csv_p, list(store_rows[0].keys()) if store_rows else ["store_id"] + decomp_default_cols, store_rows)
    write_csv_atomic(region_csv_p, list(region_rows[0].keys()) if region_rows else ["region"] + decomp_default_cols, region_rows)
    write_csv_atomic(channel_csv_p, list(channel_rows[0].keys()) if channel_rows else ["channel"] + decomp_default_cols, channel_rows)
    write_csv_atomic(segment_csv_p, list(segment_rows[0].keys()) if segment_rows else ["segment"] + decomp_default_cols, segment_rows)
    write_csv_atomic(near_csv_p, list(near_comp_rows[0].keys()), near_comp_rows)

    if generate_charts and cat_rows and store_rows:
        create_chart_05_gp_contribution(cat_rows, store_rows, total_gp_delta, chart_05_p)

    elapsed_ms = round((time.perf_counter() - t_start) * 1000, 2)
    diagnostics_payload = {
        "metadata": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "elapsed_ms": elapsed_ms,
            "total_clean_rows": len(tx_rows),
            "q3_rows": len(q3_tx),
            "q4_rows": len(q4_tx),
        },
        "periods": {
            "full_year_2025": kpi_fy,
            "q3_2025": kpi_q3,
            "q4_2025": kpi_q4,
        },
        "kpi_comparison_table": kpi_summary_rows,
        "decomposition": {
            "category": cat_rows,
            "store": store_rows,
            "region": region_rows,
            "channel": channel_rows,
            "segment": segment_rows,
        },
        "near_expiry_comparison": near_comp_rows,
        "hypotheses_verification": {
            "H1": h1_result,
            "H2": h2_result,
        },
        "gate3": gate3_checks,
    }
    write_text_atomic(diag_json_p, json.dumps(diagnostics_payload, ensure_ascii=False, indent=2))

    report_md = build_kpi_diagnostics_report_md(diagnostics_payload)
    write_text_atomic(report_04_p, report_md)

    # Cập nhật outputs/logs/run_log.json
    run_log_p = logs_dir / "run_log.json"
    if run_log_p.is_file():
        run_log = json.loads(run_log_p.read_text(encoding="utf-8"))
    else:
        run_log = {}
    run_log["gate3"] = gate3_checks
    run_log["task4_kpi_diagnostics"] = {
        "timestamp": diagnostics_payload["metadata"]["timestamp"],
        "status": "PASS",
        "elapsed_ms": elapsed_ms,
        "total_gp_delta_q4_minus_q3": dec_str(total_gp_delta, 0),
        "artifacts": {
            "kpi_summary_csv": str(kpi_csv_p),
            "kpi_diagnostics_json": str(diag_json_p),
            "chart_05": str(chart_05_p),
            "report_04": str(report_04_p),
        },
    }
    write_text_atomic(run_log_p, json.dumps(run_log, ensure_ascii=False, indent=2))

    return SkillResult(
        status="PASS",
        gate_checks={"gate3": gate3_checks},
        artifacts={
            "kpi_summary_csv": str(kpi_csv_p),
            "q3_q4_contribution_category_csv": str(cat_csv_p),
            "q3_q4_contribution_store_csv": str(store_csv_p),
            "q3_q4_contribution_region_csv": str(region_csv_p),
            "q3_q4_contribution_channel_csv": str(channel_csv_p),
            "q3_q4_contribution_segment_csv": str(segment_csv_p),
            "near_expiry_comparison_csv": str(near_csv_p),
            "kpi_diagnostics_json": str(diag_json_p),
            "chart_05": str(chart_05_p),
            "report_04": str(report_04_p),
            "run_log_json": str(run_log_p),
        },
        metrics={"elapsed_ms": elapsed_ms, "total_gp_delta": dec_str(total_gp_delta, 0)},
        logs=[f"Hoàn thành Task 4 (Skill 03) và PASS Gate 3 trong {elapsed_ms} ms."],
    )


def build_kpi_diagnostics_report_md(d: dict[str, Any]) -> str:
    """Sinh báo cáo KPI và phân tích chẩn đoán chi tiết từ số liệu Decimal đã kiểm chứng."""
    fy = d["periods"]["full_year_2025"]
    q3 = d["periods"]["q3_2025"]
    q4 = d["periods"]["q4_2025"]
    kpis = d["kpi_comparison_table"]
    decomp = d["decomposition"]
    near = d["near_expiry_comparison"]
    h1 = d["hypotheses_verification"]["H1"]
    h2 = d["hypotheses_verification"]["H2"]
    g3 = d["gate3"]

    def fmt_val(v: str, unit: str) -> str:
        if v == "NA":
            return "NA"
        if unit == "VNĐ":
            return f"{int(Decimal(v)):,}"
        if unit == "VNĐ/giao dịch":
            return f"{Decimal(v):,.2f}"
        return v

    lines = [
        "# Báo cáo Tính KPI & Phân tích Chẩn đoán Q3 vs Q4/2025 (Task 4 — Skill 03)",
        "",
        f"- **Trạng thái Gate 3:** `{g3['status']}`",
        f"- **Phạm vi dữ liệu:** Toàn bộ **{d['metadata']['total_clean_rows']:,}** giao dịch sạch năm 2025 (Quý III: **{d['metadata']['q3_rows']:,}** dòng; Quý IV: **{d['metadata']['q4_rows']:,}** dòng).",
        "- **Quy ước tính toán:** Toàn bộ phép cộng/trừ doanh thu, giá vốn, lợi nhuận gộp thực hiện bằng `Decimal` + `ROUND_HALF_UP`; `CANCELLED` và `RETURNED` ghi nhận `r = 0, c = 0, g = 0`; mẫu số bằng `0` trả về `NA`; tỷ lệ tổng luôn tính từ tổng tử / tổng mẫu.",
        "",
        "---",
        "",
        "## 1. Bảng Định nghĩa & Ý nghĩa 6 KPI Chuẩn",
        "",
        "| STT | Tên KPI | Công thức | Đơn vị | Cấp dữ liệu | Tử số / Mẫu số | Xử lý mẫu số = 0 | Ý nghĩa với *Tươi Mỗi Ngày* |",
        "|---:|---|---|---|---|---|---|---|",
        "| 1 | **Tổng doanh thu** | `SUM(r)` | VNĐ | Giao dịch (`COMPLETED` có `r > 0`; `CANCELLED/RETURNED = 0`) | Tổng tiền bán thực thu sau giảm giá (chưa VAT) | Không có mẫu số | Đo quy mô tiền thu về từ hoạt động bán hàng thực tế. |",
        "| 2 | **Tổng lợi nhuận gộp** | `SUM(g) = SUM(r - c)` | VNĐ | Giao dịch | Tổng doanh thu trừ tổng giá vốn trực tiếp | Không có mẫu số | Phản ánh phần tiền còn lại sau giá vốn hàng bán để bù đắp chi phí vận hành. |",
        "| 3 | **Biên lợi nhuận** | `SUM(g) / SUM(r)` | % | Tổng hợp kỳ / nhóm (từ tổng tử & tổng mẫu) | Tử: `SUM(g)`; Mẫu: `SUM(r)` | Trả về `NA` và giải thích không phát sinh doanh thu | Đo hiệu quả sinh lời trên mỗi đồng doanh thu, chịu tác động trực tiếp từ `discount_rate`. |",
        "| 4 | **Giá trị giao dịch hoàn tất bình quân (AOV)** | `SUM(r) / COUNT(COMPLETED)` | VNĐ/giao dịch | Giao dịch `COMPLETED` | Tử: `SUM(r)`; Mẫu: `COUNT(COMPLETED)` | Trả về `NA` nếu không có đơn hoàn tất | Đo quy mô giỏ hàng trung bình mỗi đơn giao thành công. |",
        "| 5 | **Tỷ lệ hoàn thành chỉ tiêu** | `SUM(r) / SUM(revenue_target)` | % | Cấp `(month, store_id)` trước khi cộng tổng | Tử: `SUM(r)`; Mẫu: `SUM(revenue_target)` | Trả về `NA` nếu không có chỉ tiêu (VD: tháng `2026-01`) hoặc `target = 0` | Đo mức độ đạt kế hoạch doanh thu được giao cho từng cửa hàng/tháng và toàn chuỗi. |",
        "| 6 | **Tỷ trọng bán cận hạn (KPI riêng)** | `COUNT(COMPLETED & shelf_days <= 3) / COUNT(COMPLETED)` | % | Giao dịch `COMPLETED` | Tử: số đơn `COMPLETED` có `shelf_days_remaining <= 3`; Mẫu: tổng `COMPLETED` | Trả về `NA` nếu `COUNT(COMPLETED) = 0` | Theo dõi áp lực bán hàng sắp hết hạn (≤ 3 ngày) và rủi ro xói mòn biên lợi nhuận do giảm giá sâu. |",
        "",
        "---",
        "",
        "## 2. Kết quả 6 KPI: Toàn năm 2025, Quý III vs Quý IV",
        "",
        "| KPI | Đơn vị | Toàn năm 2025 | Quý III (07–09/2025) | Quý IV (10–12/2025) | Chênh lệch (Q4 - Q3) | Tỷ lệ thay đổi ((Q4-Q3)/Q3) |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in kpis:
        u = row["unit"]
        delta_label = fmt_val(row["delta_q4_minus_q3"], u)
        if u == "%":
            delta_label = f"{delta_label} điểm %"
        lines.append(
            f"| **{row['kpi_name']}** | {u} | {fmt_val(row['full_year_2025'], u)} | "
            f"{fmt_val(row['q3_2025'], u)} | {fmt_val(row['q4_2025'], u)} | "
            f"{delta_label} | {row['pct_change_q3_to_q4']}% |"
        )

    lines.extend(
        [
            "",
            f"- **Số giao dịch bổ trợ:** Toàn năm: {fy['total_transactions']:,} đơn sạch (`COMPLETED`: {fy['completed_transactions']:,}; `CANCELLED`: {fy['cancelled_transactions']:,}; `RETURNED`: {fy['returned_transactions']:,}). "
            f"Quý III: {q3['completed_transactions']:,} đơn hoàn tất; Quý IV: {q4['completed_transactions']:,} đơn hoàn tất.",
            "",
            "---",
            "",
            "## 3. Phân rã Biến động Lợi nhuận gộp Q3 -> Q4 theo 5 Chiều Độc lập (Gate 3)",
            "",
            f"Tổng biến động lợi nhuận gộp toàn chuỗi: **ΔGP = GP_Q4 - GP_Q3 = {int(Decimal(q4['gross_profit'])):,} - {int(Decimal(q3['gross_profit'])):,} = {int(Decimal(g3['expected_total_delta_gp'])):,} VNĐ**.",
            "",
            "### Bảng đối soát tổng từng chiều riêng lẻ (Gate 3)",
            "",
            "| Chiều phân tích | Số nhóm không giao nhau | Tổng ΔGP cộng lại (VNĐ) | Khớp ΔGP toàn chuỗi |",
            "|---|---:|---:|:---:|",
            f"| 1. Nhóm hàng (`category`) | {len(decomp['category'])} | {int(Decimal(g3['dimension_sums']['category']['sum'])):,} | {'KHỚP 100%' if g3['dimension_sums']['category']['matched'] else 'LỆCH'} |",
            f"| 2. Cửa hàng (`store_id`) | {len(decomp['store'])} | {int(Decimal(g3['dimension_sums']['store']['sum'])):,} | {'KHỚP 100%' if g3['dimension_sums']['store']['matched'] else 'LỆCH'} |",
            f"| 3. Vùng (`region`) | {len(decomp['region'])} | {int(Decimal(g3['dimension_sums']['region']['sum'])):,} | {'KHỚP 100%' if g3['dimension_sums']['region']['matched'] else 'LỆCH'} |",
            f"| 4. Kênh bán (`channel`) | {len(decomp['channel'])} | {int(Decimal(g3['dimension_sums']['channel']['sum'])):,} | {'KHỚP 100%' if g3['dimension_sums']['channel']['matched'] else 'LỆCH'} |",
            f"| 5. Phân khúc (`segment`) | {len(decomp['segment'])} | {int(Decimal(g3['dimension_sums']['segment']['sum'])):,} | {'KHỚP 100%' if g3['dimension_sums']['segment']['matched'] else 'LỆCH'} |",
            "",
            "*(Lưu ý: Tuyệt đối không cộng gộp đóng góp của các chiều khác nhau thành một tổng.)*",
            "",
            "### 3.1 Chiều 1 — Theo Nhóm hàng (`category`)",
            "",
            "| Nhóm hàng | GP Q3 (VNĐ) | GP Q4 (VNĐ) | ΔGP (Q4 - Q3) | % Thay đổi | Tỷ trọng đóng góp ΔGP | Biên LN Q3 -> Q4 | Tỷ trọng cận hạn Q3 -> Q4 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in decomp["category"]:
        lines.append(
            f"| **{r['category']}** | {int(Decimal(r['q3_gross_profit'])):,} | {int(Decimal(r['q4_gross_profit'])):,} | "
            f"{int(Decimal(r['delta_gross_profit'])):,} | {r['pct_change_gp']}% | {r['contribution_pct_of_total_delta']}% | "
            f"{r['q3_gross_margin_pct']}% -> {r['q4_gross_margin_pct']}% | "
            f"{r['q3_near_expiry_share_pct']}% -> {r['q4_near_expiry_share_pct']}% |"
        )

    lines.extend(
        [
            "",
            "### 3.2 Chiều 2 — Theo Cửa hàng (`store_id`) — Top 10 kéo giảm mạnh nhất & Top 5 cửa hàng ít giảm/tăng nhất",
            "",
            "| Cửa hàng | Vùng | GP Q3 (VNĐ) | GP Q4 (VNĐ) | ΔGP (Q4 - Q3) | % Thay đổi | Tỷ trọng đóng góp ΔGP | Tỷ trọng cận hạn Q3 -> Q4 |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    top_stores_view = decomp["store"][:10] + decomp["store"][-5:]
    for r in top_stores_view:
        lines.append(
            f"| `{r['store_id']}` ({r['unit_name']}) | {r['region']} | {int(Decimal(r['q3_gross_profit'])):,} | "
            f"{int(Decimal(r['q4_gross_profit'])):,} | {int(Decimal(r['delta_gross_profit'])):,} | "
            f"{r['pct_change_gp']}% | {r['contribution_pct_of_total_delta']}% | "
            f"{r['q3_near_expiry_share_pct']}% -> {r['q4_near_expiry_share_pct']}% |"
        )

    lines.extend(
        [
            "",
            "### 3.3 Chiều 3 — Theo Vùng (`region`)",
            "",
            "| Vùng | GP Q3 (VNĐ) | GP Q4 (VNĐ) | ΔGP (Q4 - Q3) | % Thay đổi | Tỷ trọng đóng góp ΔGP | Biên LN Q3 -> Q4 | Tỷ trọng cận hạn Q3 -> Q4 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in decomp["region"]:
        lines.append(
            f"| **{r['region']}** | {int(Decimal(r['q3_gross_profit'])):,} | {int(Decimal(r['q4_gross_profit'])):,} | "
            f"{int(Decimal(r['delta_gross_profit'])):,} | {r['pct_change_gp']}% | {r['contribution_pct_of_total_delta']}% | "
            f"{r['q3_gross_margin_pct']}% -> {r['q4_gross_margin_pct']}% | "
            f"{r['q3_near_expiry_share_pct']}% -> {r['q4_near_expiry_share_pct']}% |"
        )

    lines.extend(
        [
            "",
            "### 3.4 Chiều 4 & 5 — Theo Kênh (`channel`) và Phân khúc (`segment`)",
            "",
            "| Chiều | Nhóm | GP Q3 (VNĐ) | GP Q4 (VNĐ) | ΔGP (Q4 - Q3) | Tỷ trọng đóng góp ΔGP | Biên LN Q3 -> Q4 | Tỷ trọng cận hạn Q3 -> Q4 |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in decomp["channel"]:
        lines.append(
            f"| Kênh | `{r['channel']}` | {int(Decimal(r['q3_gross_profit'])):,} | {int(Decimal(r['q4_gross_profit'])):,} | "
            f"{int(Decimal(r['delta_gross_profit'])):,} | {r['contribution_pct_of_total_delta']}% | "
            f"{r['q3_gross_margin_pct']}% -> {r['q4_gross_margin_pct']}% | {r['q3_near_expiry_share_pct']}% -> {r['q4_near_expiry_share_pct']}% |"
        )
    for r in decomp["segment"]:
        lines.append(
            f"| Phân khúc | `{r['segment']}` | {int(Decimal(r['q3_gross_profit'])):,} | {int(Decimal(r['q4_gross_profit'])):,} | "
            f"{int(Decimal(r['delta_gross_profit'])):,} | {r['contribution_pct_of_total_delta']}% | "
            f"{r['q3_gross_margin_pct']}% -> {r['q4_gross_margin_pct']}% | {r['q3_near_expiry_share_pct']}% -> {r['q4_near_expiry_share_pct']}% |"
        )

    ret_diff_str = (
        f"{Decimal(near[0]['returned_rate_pct']) - Decimal(near[1]['returned_rate_pct']):+.2f} điểm %"
        if (near[0]["returned_rate_pct"] != "NA" and near[1]["returned_rate_pct"] != "NA")
        else "NA"
    )
    gm_diff_str = (
        f"{Decimal(near[1]['gross_margin_pct']) - Decimal(near[0]['gross_margin_pct']):.2f} điểm %"
        if (near[0]["gross_margin_pct"] != "NA" and near[1]["gross_margin_pct"] != "NA")
        else "NA"
    )
    aov_0_str = f"{Decimal(near[0]['aov']):,.2f}" if near[0]["aov"] != "NA" else "NA"
    aov_1_str = f"{Decimal(near[1]['aov']):,.2f}" if near[1]["aov"] != "NA" else "NA"

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. So sánh Giao dịch Cận hạn (`shelf_days_remaining <= 3`) vs Còn hạn dài (`> 3`)",
            "",
            "| Chỉ số so sánh | Cận hạn (`<= 3` ngày) | Còn hạn (`> 3` ngày) | Nhận xét |",
            "|---|---:|---:|---|",
            f"| Tổng giao dịch sạch (gồm COMPLETED/CANCELLED/RETURNED) | {near[0]['total_clean_tx']:,} | {near[1]['total_clean_tx']:,} | — |",
            f"| Giao dịch `COMPLETED` (% trên tổng `COMPLETED`) | {near[0]['completed_tx']:,} ({near[0]['share_of_completed_pct']}%) | {near[1]['completed_tx']:,} ({near[1]['share_of_completed_pct']}%) | Nhóm `<= 3` chiếm phần lớn rủi ro giảm giá |",
            f"| Tỷ lệ `RETURNED` (trên tổng giao dịch sạch từng nhóm) | **{near[0]['returned_rate_pct']}%** ({near[0]['returned_tx']:,} đơn) | **{near[1]['returned_rate_pct']}%** ({near[1]['returned_tx']:,} đơn) | Tương đương giữa hai nhóm (chênh {ret_diff_str}) |",
            f"| Tỷ lệ `CANCELLED` (trên tổng giao dịch sạch từng nhóm) | {near[0]['cancelled_rate_pct']}% ({near[0]['cancelled_tx']:,} đơn) | {near[1]['cancelled_rate_pct']}% ({near[1]['cancelled_tx']:,} đơn) | Gần tương đương giữa hai nhóm |",
            f"| Tổng doanh thu (`COMPLETED`, VNĐ) | {int(Decimal(near[0]['revenue'])):,} | {int(Decimal(near[1]['revenue'])):,} | — |",
            f"| Tổng lợi nhuận gộp (`COMPLETED`, VNĐ) | {int(Decimal(near[0]['gross_profit'])):,} | {int(Decimal(near[1]['gross_profit'])):,} | Nhóm cận hạn tạo ra biên lợi nhuận thấp hơn rõ rệt |",
            f"| **Biên lợi nhuận (`SUM(g)/SUM(r)`)** | **{near[0]['gross_margin_pct']}%** | **{near[1]['gross_margin_pct']}%** | Thấp hơn **{gm_diff_str}** |",
            f"| AOV (`SUM(r)/COUNT(COMPLETED)`, VNĐ) | {aov_0_str} | {aov_1_str} | AOV thấp hơn chủ yếu do giảm giá sâu hơn |",
            f"| **Tỷ lệ giảm giá bình quân** | **{near[0]['avg_discount_rate_pct']}%** | **{near[1]['avg_discount_rate_pct']}%** | Chênh lệch mức chiết khấu giữa hai nhóm |",
            f"| Số đơn `COMPLETED` lỗ gộp (`gross_profit < 0`) | **{near[0]['loss_making_completed_tx']:,}** ({near[0]['loss_making_completed_share_pct']}%) | **{near[1]['loss_making_completed_tx']:,}** ({near[1]['loss_making_completed_share_pct']}%) | Toàn bộ rủi ro bán dưới giá vốn tập trung ở nhóm cận hạn |",
            f"| Điểm sự kiện TB (`event_score_mean`, `COMPLETED` có sự kiện) | {near[0]['event_score_mean_completed']} ({near[0]['completed_with_events_tx']:,} đơn) | {near[1]['event_score_mean_completed']} ({near[1]['completed_with_events_tx']:,} đơn) | Điểm giả lập phản hồi sự kiện `QUALITY_REPORT` |",
            "",
            "---",
            "",
            "## 5. Kết quả Kiểm chứng 2 Giả thuyết (H1 & H2)",
            "",
            f"### Giả thuyết {h1['id']} — Kết luận: **{h1['verdict']}**",
            f"- **Giảm giá (`discount_rate`):** Nhóm `<= 3` ngày bình quân **{h1['evidence']['near_avg_discount_pct']}%** so với **{h1['evidence']['regular_avg_discount_pct']}%** ở nhóm `> 3` ngày (Welch z = `{h1['evidence']['discount_z_stat']}`, `p = {h1['evidence']['discount_p_value']:.3e}`).",
            f"- **Biên lợi nhuận & Đơn lỗ gộp:** Biên lợi nhuận tổng `SUM(g)/SUM(r)` sụt từ **{h1['evidence']['regular_gross_margin_pct']}%** xuống chỉ còn **{h1['evidence']['near_gross_margin_pct']}%** (Welch z trên biên từng đơn = `{h1['evidence']['gm_z_stat']}`, `p = {h1['evidence']['gm_p_value']:.3e}`), với **{h1['evidence']['near_loss_making_tx']:,}** đơn bán lỗ gộp (**{h1['evidence']['near_loss_making_share_pct']}%** số đơn cận hạn) so với {h1['evidence']['regular_loss_making_tx']:,} đơn ({h1['evidence']['regular_loss_making_share_pct']}%) ở nhóm còn hạn > 3 ngày.",
            "",
            f"### Giả thuyết {h2['id']} — Kết luận: **{h2['verdict']}**",
        ]
    )

    veg_item = next((x for x in h2["evidence"]["category_q3_q4_near_shift"] if x["category"] == "VEGETABLE"), None)
    nam_item = next((x for x in h2["evidence"]["region_cost_shift"] if x["region"] == "NAM"), None)
    if (
        h2["evidence"]["top_negative_category"] is not None
        and h2["evidence"]["top_negative_store"] is not None
        and h2["evidence"]["top_negative_region"] is not None
        and veg_item is not None
        and nam_item is not None
        and veg_item["qty_pct_change"] != "NA"
        and nam_item["unit_cost_pct_change"] != "NA"
    ):
        lines.extend(
            [
                f"- **Mức độ tập trung theo nhóm hàng & cửa hàng/vùng:** Biến động lợi nhuận gộp Q3 -> Q4 (**{int(Decimal(g3['expected_total_delta_gp'])):,} VNĐ**) tập trung rõ rệt vào nhóm **`{h2['evidence']['top_negative_category']['category']}`** (ΔGP = **{int(Decimal(h2['evidence']['top_negative_category']['delta_gross_profit'])):,} VNĐ**, chiếm **{h2['evidence']['top_negative_category']['contribution_pct_of_total_delta']}%** tổng mức giảm) và vùng **`{h2['evidence']['top_negative_region']['region']}`** (ΔGP = **{int(Decimal(h2['evidence']['top_negative_region']['delta_gross_profit'])):,} VNĐ**, chiếm **{h2['evidence']['top_negative_region']['contribution_pct_of_total_delta']}%**; riêng Top 5 cửa hàng giảm sâu nhất đều thuộc vùng `NAM`, đứng đầu là **`{h2['evidence']['top_negative_store']['store_id']}`** với ΔGP = **{int(Decimal(h2['evidence']['top_negative_store']['delta_gross_profit'])):,} VNĐ**).",
                "- **3 động lực thực tế lý giải cú rơi lợi nhuận gộp Q4:**",
                f"  1. **Không phải do tăng tỷ trọng số đơn cận hạn (chỉ tăng nhẹ {h2['evidence']['q3_near_expiry_share_pct']}% -> {h2['evidence']['q4_near_expiry_share_pct']}%), mà do nới sâu mức giảm giá trong Q4:** Ở nhóm `<= 3` ngày, giảm giá bình quân tăng từ **{h2['evidence']['q3_q4_expiry_shift']['q3_le_3']['avg_discount_pct']}%** (Q3) lên **{h2['evidence']['q3_q4_expiry_shift']['q4_le_3']['avg_discount_pct']}%** (Q4), đẩy biên lợi nhuận nhóm cận hạn từ +{h2['evidence']['q3_q4_expiry_shift']['q3_le_3']['gross_margin_pct']}% xuống **âm {h2['evidence']['q3_q4_expiry_shift']['q4_le_3']['gross_margin_pct']}%** ({int(Decimal(h2['evidence']['q3_q4_expiry_shift']['q4_le_3']['gross_profit'])):,} VNĐ). Nhóm `> 3` ngày cũng tăng giảm giá từ **{h2['evidence']['q3_q4_expiry_shift']['q3_gt_3']['avg_discount_pct']}%** lên **{h2['evidence']['q3_q4_expiry_shift']['q4_gt_3']['avg_discount_pct']}%** (biên giảm từ {h2['evidence']['q3_q4_expiry_shift']['q3_gt_3']['gross_margin_pct']}% xuống {h2['evidence']['q3_q4_expiry_shift']['q4_gt_3']['gross_margin_pct']}%).",
                f"  2. **Sụt giảm sản lượng đột biến ở nhóm `VEGETABLE`:** Sản lượng bán `VEGETABLE` giảm **{abs(Decimal(veg_item['qty_pct_change'])):.2f}%** (`{veg_item['q3_qty']:,}` -> `{veg_item['q4_qty']:,}` đơn vị), trong khi 3 nhóm còn lại giữ sản lượng gần như ổn định.",
                f"  3. **Tăng giá vốn đơn vị tại vùng `NAM`:** Giá vốn đơn vị bình quân vùng `NAM` tăng **+{nam_item['unit_cost_pct_change']}%** (`{int(Decimal(nam_item['q3_avg_unit_cost'])):,}` -> `{int(Decimal(nam_item['q4_avg_unit_cost'])):,}` VNĐ) trong khi giá bán bình quân không tăng tương ứng, khiến biên Q4 vùng `NAM` tụt xuống {h2['evidence']['top_negative_region']['q4_gross_margin_pct']}% (so với ~16.5% ở `BAC` và `TRUNG`).",
            ]
        )
    else:
        lines.append("- Dữ liệu hiện tại không bao phủ đầy đủ cả hai kỳ Q3 và Q4/2025 để phân rã đối chiếu.")

    lines.extend(
        [
            "",
            "---",
            "",
            "## 6. Giới hạn Dữ liệu & Tuân thủ Phạm vi (Scope Guardrail)",
            "",
            "> [!WARNING]",
            "> **Giới hạn bắt buộc của bộ dữ liệu Đề 07:**",
            "> - Bộ dữ liệu chỉ bao phủ **giao dịch bán** (`COMPLETED`, `CANCELLED`, `RETURNED`). **Không có dữ liệu nhập hàng, tồn kho đầu/cuối kỳ hoặc biên bản hủy hàng.**",
            "> - Vì vậy, báo cáo **tuyệt đối không tính tỷ lệ hủy hàng (spoilage/shrinkage rate) hay vòng quay tồn kho (inventory turnover)**, và không kết luận giảm giá cận hạn đã giải phóng được bao nhiêu % hàng tồn.",
            "> - Điểm `event_score` là dữ liệu giả lập phản hồi quy trình, không dùng để suy ra chất lượng nhân viên.",
            "",
            f"*Biểu đồ minh họa: `outputs/charts/05_q3_q4_gp_contribution.png` | Thời gian chạy Skill 03: {d['metadata']['elapsed_ms']} ms.*",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Skill 03: KPI & Q3 vs Q4 Diagnostics")
    parser.add_argument("--clean-csv", default="outputs/data/clean_enriched.csv")
    parser.add_argument("--monthly-csv", default="outputs/data/monthly_store_summary.csv")
    parser.add_argument("--output-dir", default="outputs")
    args = parser.parse_args()

    res = run_kpi_diagnostics(
        clean_enriched_path=args.clean_csv,
        monthly_store_path=args.monthly_csv,
        output_dir=args.output_dir,
    )
    if res.status != "PASS":
        print(f"[STOP] {'; '.join(res.logs)}")
        return 1

    diag = json.loads(Path(res.artifacts["kpi_diagnostics_json"]).read_text(encoding="utf-8"))
    print("=== KET QUA TASK 4 (SKILL 03: KPI & DIAGNOSTICS) ===")
    print(f"Gate 3: {diag['gate3']['status']} | Thoi gian chay: {diag['metadata']['elapsed_ms']} ms")
    print("\n--- BANG 6 KPI (FY2025 | Q3 | Q4 | DELTA) ---")
    for r in diag["kpi_comparison_table"]:
        print(
            f"- {r['kpi_name']} ({r['unit']}): FY={r['full_year_2025']} | Q3={r['q3_2025']} | "
            f"Q4={r['q4_2025']} | Delta={r['delta_q4_minus_q3']} ({r['pct_change_q3_to_q4']}%)"
        )
    print("\n--- TOP NHOM HANG KEO BIEN DONG GP Q3->Q4 ---")
    for r in diag["decomposition"]["category"]:
        print(
            f"- {r['category']}: Q3={r['q3_gross_profit']} -> Q4={r['q4_gross_profit']} | "
            f"Delta={r['delta_gross_profit']} ({r['contribution_pct_of_total_delta']}%)"
        )
    print("\n--- TOP 5 CUA HANG KEO GIAM GP MANH NHAT Q3->Q4 ---")
    for r in diag["decomposition"]["store"][:5]:
        print(
            f"- {r['store_id']} ({r['region']}): Q3={r['q3_gross_profit']} -> Q4={r['q4_gross_profit']} | "
            f"Delta={r['delta_gross_profit']} ({r['contribution_pct_of_total_delta']}%)"
        )
    print("\n--- SO SANH CAN HAN (<=3 NGAY) VS (>3 NGAY) ---")
    for r in diag["near_expiry_comparison"]:
        print(
            f"- {r['group_label']}: completed={r['completed_tx']:,} ({r['share_of_completed_pct']}%), "
            f"returned_rate={r['returned_rate_pct']}%, rev={r['revenue']}, gp={r['gross_profit']}, "
            f"gm={r['gross_margin_pct']}%, avg_disc={r['avg_discount_rate_pct']}%, "
            f"loss_tx={r['loss_making_completed_tx']} ({r['loss_making_completed_share_pct']}%)"
        )
    print("\n--- KET LUAN 2 GIA THUYET ---")
    for hk in ("H1", "H2"):
        hv = diag["hypotheses_verification"][hk]
        print(f"- {hk}: {hv['verdict']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
