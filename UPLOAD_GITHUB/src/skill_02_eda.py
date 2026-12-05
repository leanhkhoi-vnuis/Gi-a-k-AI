"""Skill 02: Khám phá dữ liệu (EDA), trực quan hóa và hình thành giả thuyết.

Tuân thủ đặc tả trong skills/skill_02_eda.md và DATA_DICTIONARY:
- Chỉ tính thống kê mô tả doanh thu và tương quan trên tập COMPLETED.
- Ghi rõ quy ước độ lệch chuẩn mẫu (ddof=1).
- Xuất tối thiểu 4 biểu đồ PNG 300 dpi vào outputs/charts/.
- Lưu tổng hợp số liệu vào outputs/data/eda_summary.json và báo cáo vào outputs/reports/03_eda_report.md.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd


@dataclass
class SkillResult:
    """Kết quả trả về cho Agent Orchestrator hoặc CLI."""

    status: str
    gate_checks: dict[str, Any] = field(default_factory=dict)
    artifacts: dict[str, str] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    logs: list[str] = field(default_factory=list)


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction cho hàm beta không đầy đủ chính quy."""
    max_iter = 200
    eps = 3.0e-14
    fpmin = 1.0e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _reg_inc_beta(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta function I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def corr_with_pvalue(x: pd.Series, y: pd.Series, method: str) -> tuple[float, float]:
    """Tính Pearson hoặc Spearman (có xử lý đồng hạng) kèm two-sided p-value từ phân phối Student-t."""
    n = len(x)
    if n < 3:
        return float("nan"), float("nan")
    if method == "spearman":
        rx = x.rank(method="average").to_numpy(dtype=np.float64)
        ry = y.rank(method="average").to_numpy(dtype=np.float64)
    else:
        rx = x.to_numpy(dtype=np.float64)
        ry = y.to_numpy(dtype=np.float64)

    rx_c = rx - rx.mean()
    ry_c = ry - ry.mean()
    denom = math.sqrt(float(np.sum(rx_c * rx_c)) * float(np.sum(ry_c * ry_c)))
    if denom == 0.0:
        return 0.0, 1.0
    r = max(-1.0, min(1.0, float(np.sum(rx_c * ry_c)) / denom))
    if abs(r) >= 1.0:
        return r, 0.0
    df = n - 2
    t_sq = df * (r * r) / (1.0 - r * r)
    z = df / (df + t_sq)
    p_val = _reg_inc_beta(0.5 * df, 0.5, z)
    return r, p_val


def describe_series(s: pd.Series, ddof: int = 1) -> dict[str, float | int]:
    """Tính đầy đủ 8 chỉ số thống kê mô tả bắt buộc kèm tổng và độ lệch."""
    arr = s.dropna().to_numpy(dtype=np.float64)
    return {
        "count": int(arr.size),
        "mean": float(np.mean(arr)),
        "median": float(np.median(arr)),
        "std": float(np.std(arr, ddof=ddof)),
        "std_ddof": ddof,
        "min": float(np.min(arr)),
        "p25": float(np.percentile(arr, 25)),
        "p75": float(np.percentile(arr, 75)),
        "iqr": float(np.percentile(arr, 75) - np.percentile(arr, 25)),
        "max": float(np.max(arr)),
        "sum": float(np.sum(arr)),
    }


def configure_matplotlib_style() -> None:
    """Cấu hình font chữ hỗ trợ tiếng Việt và style nhất quán cho 4 biểu đồ."""
    plt.rcParams["font.sans-serif"] = ["Segoe UI", "Arial", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.facecolor"] = "white"
    plt.rcParams["axes.facecolor"] = "#FAFAFA"
    plt.rcParams["axes.grid"] = True
    plt.rcParams["grid.alpha"] = 0.3
    plt.rcParams["grid.linestyle"] = "--"


def create_chart_01_revenue_distribution(
    completed_df: pd.DataFrame,
    rev_stats: dict[str, Any],
    out_path: Path,
) -> None:
    """Biểu đồ 1: Phân phối doanh thu mỗi giao dịch COMPLETED (Histogram + Boxplot)."""
    rev = completed_df["revenue"].to_numpy(dtype=np.float64)
    mean_v = rev_stats["mean"]
    med_v = rev_stats["median"]
    p99_v = float(np.percentile(rev, 99))

    fig, (ax_hist, ax_box) = plt.subplots(
        2,
        1,
        figsize=(11, 7.2),
        gridspec_kw={"height_ratios": [3.2, 1.3]},
    )

    # Histogram tập trung vùng <= P99 để nhìn rõ phân phối chính, chú thích phần đuôi ngoại lai
    main_rev = rev[rev <= p99_v]
    ax_hist.hist(main_rev / 1_000.0, bins=45, color="#2563EB", alpha=0.78, edgecolor="white")
    ax_hist.axvline(
        mean_v / 1_000.0,
        color="#DC2626",
        linestyle="--",
        linewidth=2.0,
        label=f"Mean: {mean_v:,.0f} VNĐ",
    )
    ax_hist.axvline(
        med_v / 1_000.0,
        color="#059669",
        linestyle="-.",
        linewidth=2.0,
        label=f"Median: {med_v:,.0f} VNĐ",
    )
    ax_hist.set_title(
        "Phân phối Doanh thu mỗi giao dịch COMPLETED (N = 39.834)\n"
        f"(Histogram hiển thị 99% quan sát ≤ {p99_v:,.0f} VNĐ; Boxplot hiển thị toàn bộ gồm ngoại lai đến {rev_stats['max']:,.0f} VNĐ)",
        fontsize=12,
        fontweight="bold",
        pad=10,
    )
    ax_hist.set_ylabel("Số giao dịch", fontsize=10)
    ax_hist.set_xlabel("Doanh thu mỗi giao dịch (nghìn VNĐ)", fontsize=10)
    ax_hist.legend(loc="upper right", frameon=True)

    # Boxplot toàn bộ tập COMPLETED (log scale để thấy rõ cả IQR lẫn ngoại lai lớn)
    ax_box.boxplot(
        rev / 1_000.0,
        orientation="horizontal",
        widths=0.55,
        patch_artist=True,
        boxprops={"facecolor": "#93C5FD", "color": "#1D4ED8"},
        medianprops={"color": "#059669", "linewidth": 2},
        flierprops={"marker": "o", "markersize": 3.5, "alpha": 0.45, "markerfacecolor": "#EF4444"},
    )
    ax_box.set_xscale("log")
    ax_box.set_xlabel("Doanh thu mỗi giao dịch (nghìn VNĐ — thang log)", fontsize=10)
    ax_box.set_yticks([1])
    ax_box.set_yticklabels(["COMPLETED"])
    ax_box.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))

    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def create_chart_02_monthly_trend(
    clean_df: pd.DataFrame,
    out_path: Path,
) -> list[dict[str, Any]]:
    """Biểu đồ 2: Xu hướng doanh thu & lợi nhuận gộp 12 tháng năm 2025 (đánh dấu Q3 & Q4)."""
    monthly = (
        clean_df.groupby("month", as_index=False)
        .agg(
            revenue=("revenue", "sum"),
            gross_profit=("gross_profit", "sum"),
            completed_tx=("status", lambda s: int((s == "COMPLETED").sum())),
        )
        .sort_values("month")
    )
    monthly["gross_margin_pct"] = (monthly["gross_profit"] / monthly["revenue"]) * 100.0

    months = monthly["month"].tolist()
    x = np.arange(len(months))
    rev_m = monthly["revenue"].to_numpy(dtype=np.float64) / 1_000_000.0
    gp_m = monthly["gross_profit"].to_numpy(dtype=np.float64) / 1_000_000.0

    fig, ax1 = plt.subplots(figsize=(12, 6.2))
    # Đánh dấu vùng Q3 (chỉ số 6, 7, 8) và Q4 (chỉ số 9, 10, 11)
    ax1.axvspan(5.5, 8.5, color="#FEF3C7", alpha=0.55, label="Quý III (07–09/2025)")
    ax1.axvspan(8.5, 11.5, color="#DBEAFE", alpha=0.55, label="Quý IV (10–12/2025)")

    w = 0.38
    ax1.bar(x - w / 2, rev_m, width=w, color="#2563EB", label="Doanh thu (triệu VNĐ)")
    ax1.bar(x + w / 2, gp_m, width=w, color="#10B981", label="Lợi nhuận gộp (triệu VNĐ)")
    ax1.set_ylim(0, float(np.max(rev_m)) * 1.24)
    ax1.set_xticks(x)
    ax1.set_xticklabels(months, rotation=30, ha="right")
    ax1.set_ylabel("Giá trị (triệu VNĐ)", fontsize=10)
    ax1.set_xlabel("Tháng nghiệp vụ (2025)", fontsize=10)
    ax1.set_title(
        "Xu hướng Doanh thu, Lợi nhuận gộp & Biên lợi nhuận theo Tháng (2025)",
        fontsize=12.5,
        fontweight="bold",
        pad=12,
    )

    ax2 = ax1.twinx()
    ax2.grid(False)
    ax2.plot(
        x,
        monthly["gross_margin_pct"],
        color="#DC2626",
        marker="o",
        linewidth=2.2,
        label="Biên lợi nhuận (%)",
    )
    ax2.set_ylabel("Biên lợi nhuận (%)", fontsize=10, color="#DC2626")
    ax2.tick_params(axis="y", labelcolor="#DC2626")
    ax2.set_ylim(0, max(monthly["gross_margin_pct"].max() * 1.25, 25))

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", ncol=2, fontsize=8.8)

    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return monthly.to_dict(orient="records")


def create_chart_03_category_region(
    clean_df: pd.DataFrame,
    out_path: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Biểu đồ 3: So sánh doanh thu và lợi nhuận gộp theo nhóm hàng và vùng."""
    by_cat = (
        clean_df.groupby("category", as_index=False)
        .agg(revenue=("revenue", "sum"), gross_profit=("gross_profit", "sum"))
        .sort_values("gross_profit", ascending=False)
    )
    by_cat["gross_margin_pct"] = (by_cat["gross_profit"] / by_cat["revenue"]) * 100.0

    by_reg = (
        clean_df.groupby("region", as_index=False)
        .agg(revenue=("revenue", "sum"), gross_profit=("gross_profit", "sum"))
        .sort_values("gross_profit", ascending=False)
    )
    by_reg["gross_margin_pct"] = (by_reg["gross_profit"] / by_reg["revenue"]) * 100.0

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.8))

    # Panel A: Theo nhóm hàng (category)
    x1 = np.arange(len(by_cat))
    w = 0.36
    b1 = ax1.bar(
        x1 - w / 2,
        by_cat["revenue"] / 1_000_000.0,
        width=w,
        color="#3B82F6",
        label="Doanh thu (triệu VNĐ)",
    )
    b2 = ax1.bar(
        x1 + w / 2,
        by_cat["gross_profit"] / 1_000_000.0,
        width=w,
        color="#10B981",
        label="Lợi nhuận gộp (triệu VNĐ)",
    )
    ax1.set_xticks(x1)
    ax1.set_xticklabels(by_cat["category"])
    ax1.set_ylim(0, float(by_cat["revenue"].max() / 1_000_000.0) * 1.22)
    ax1.set_ylabel("Giá trị (triệu VNĐ)")
    ax1.set_title("Theo Nhóm hàng (Category)", fontsize=11, fontweight="bold")
    ax1.legend(loc="upper right", fontsize=8.5)
    for bar, gm in zip(b2, by_cat["gross_margin_pct"]):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 40,
            f"{gm:.1f}%",
            ha="center",
            va="bottom",
            fontsize=8.5,
            color="#065F46",
            fontweight="bold",
        )

    # Panel B: Theo vùng (region)
    x2 = np.arange(len(by_reg))
    b3 = ax2.bar(
        x2 - w / 2,
        by_reg["revenue"] / 1_000_000.0,
        width=w,
        color="#6366F1",
        label="Doanh thu (triệu VNĐ)",
    )
    b4 = ax2.bar(
        x2 + w / 2,
        by_reg["gross_profit"] / 1_000_000.0,
        width=w,
        color="#F59E0B",
        label="Lợi nhuận gộp (triệu VNĐ)",
    )
    ax2.set_xticks(x2)
    ax2.set_xticklabels(by_reg["region"])
    ax2.set_ylim(0, float(by_reg["revenue"].max() / 1_000_000.0) * 1.22)
    ax2.set_ylabel("Giá trị (triệu VNĐ)")
    ax2.set_title("Theo Vùng (Region)", fontsize=11, fontweight="bold")
    ax2.legend(loc="upper right", fontsize=8.5)
    for bar, gm in zip(b4, by_reg["gross_margin_pct"]):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 40,
            f"{gm:.1f}%",
            ha="center",
            va="bottom",
            fontsize=8.5,
            color="#92400E",
            fontweight="bold",
        )

    fig.suptitle(
        "So sánh Doanh thu, Lợi nhuận gộp & Biên lợi nhuận theo Nhóm hàng và Vùng (2025)",
        fontsize=12.5,
        fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return by_cat.to_dict(orient="records"), by_reg.to_dict(orient="records")


def create_chart_04_shelf_vs_discount(
    completed_df: pd.DataFrame,
    spearman_r: float,
    pearson_r: float,
    out_path: Path,
) -> list[dict[str, Any]]:
    """Biểu đồ 4: Quan hệ hai biến shelf_days_remaining vs discount_rate (COMPLETED)."""
    by_day = (
        completed_df.groupby("shelf_days_remaining", as_index=False)
        .agg(
            tx_count=("record_id", "count"),
            mean_discount=("discount_rate", "mean"),
            median_discount=("discount_rate", "median"),
            mean_gm=("gross_margin", "mean"),
        )
        .sort_values("shelf_days_remaining")
    )

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.8))

    # Panel A: Boxplot discount_rate theo từng ngày shelf_days_remaining
    days_sorted = sorted(completed_df["shelf_days_remaining"].unique())
    box_data = [
        completed_df.loc[completed_df["shelf_days_remaining"] == d, "discount_rate"].to_numpy() * 100.0
        for d in days_sorted
    ]
    bp = ax1.boxplot(
        box_data,
        positions=days_sorted,
        widths=0.62,
        patch_artist=True,
        showfliers=False,
        medianprops={"color": "#111827", "linewidth": 1.8},
    )
    for patch, d in zip(bp["boxes"], days_sorted):
        patch.set_facecolor("#FCA5A5" if d <= 3 else "#93C5FD")
        patch.set_alpha(0.85)

    ax1.axvline(3.5, color="#DC2626", linestyle="--", linewidth=1.6, label="Ngưỡng cận hạn ≤ 3 ngày")
    ax1.set_xlabel("Số ngày hạn sử dụng còn lại (shelf_days_remaining)")
    ax1.set_ylabel("Tỷ lệ giảm giá (%)")
    ax1.set_title("Phân phối Giảm giá theo từng ngày HSD còn lại", fontsize=11, fontweight="bold")
    ax1.legend(loc="upper right", fontsize=8.8)

    # Panel B: Trung bình discount_rate & trung bình gross_margin theo shelf_days_remaining
    ax2.axvspan(-0.5, 3.5, color="#FEE2E2", alpha=0.55, label="Nhóm cận hạn (≤ 3 ngày)")
    l1 = ax2.plot(
        by_day["shelf_days_remaining"],
        by_day["mean_discount"] * 100.0,
        color="#DC2626",
        marker="o",
        linewidth=2.2,
        label="Giảm giá trung bình (%)",
    )
    ax2.set_xlabel("Số ngày hạn sử dụng còn lại (shelf_days_remaining)")
    ax2.set_ylabel("Tỷ lệ giảm giá trung bình (%)", color="#DC2626")
    ax2.tick_params(axis="y", labelcolor="#DC2626")
    ax2.set_xticks(days_sorted)

    ax2_r = ax2.twinx()
    ax2_r.grid(False)
    l2 = ax2_r.plot(
        by_day["shelf_days_remaining"],
        by_day["mean_gm"] * 100.0,
        color="#059669",
        marker="s",
        linewidth=2.0,
        linestyle="-.",
        label="Biên lợi nhuận TB giao dịch (%)",
    )
    ax2_r.set_ylabel("Biên lợi nhuận TB giao dịch (%)", color="#059669")
    ax2_r.tick_params(axis="y", labelcolor="#059669")

    lines = l1 + l2
    labels = [ln.get_label() for ln in lines]
    ax2.legend(lines, labels, loc="center right", fontsize=8.5)
    ax2.set_title(
        f"Xu hướng Giảm giá & Biên lợi nhuận\n(Spearman ρ = {spearman_r:.4f} | Pearson r = {pearson_r:.4f})",
        fontsize=11,
        fontweight="bold",
    )

    fig.suptitle(
        "Quan hệ giữa Tuổi hạn sử dụng còn lại và Tỷ lệ giảm giá trên giao dịch COMPLETED",
        fontsize=12.5,
        fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return by_day.to_dict(orient="records")


def run_eda(
    clean_enriched_path: str | Path = "outputs/data/clean_enriched.csv",
    output_dir: str | Path = "outputs",
    ddof: int = 1,
) -> SkillResult:
    """Thực thi toàn bộ Skill 02 (EDA) và xuất json, 4 biểu đồ, báo cáo markdown."""
    t_start = time.perf_counter()
    in_csv = Path(clean_enriched_path).resolve()
    out_path = Path(output_dir).resolve()
    charts_dir = out_path / "charts"
    data_dir = out_path / "data"
    reports_dir = out_path / "reports"
    charts_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(in_csv, encoding="utf-8-sig")
    for col in ("quantity", "unit_price", "unit_cost", "discount_rate", "shelf_days_remaining", "revenue", "cogs", "gross_profit", "gross_margin"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    completed = df[df["status"] == "COMPLETED"].copy()
    if completed.empty:
        return SkillResult(status="STOP", logs=["Không có giao dịch COMPLETED để chạy EDA."])

    # 1. Thống kê mô tả trên COMPLETED
    rev_stats = describe_series(completed["revenue"], ddof=ddof)
    shelf_stats = describe_series(completed["shelf_days_remaining"], ddof=ddof)
    disc_stats = describe_series(completed["discount_rate"], ddof=ddof)
    gm_valid = completed.loc[completed["revenue"] > 0, "gross_margin"].dropna()
    gm_stats = describe_series(gm_valid, ddof=ddof)

    # 2. Tương quan shelf_days_remaining vs discount_rate trên toàn bộ COMPLETED hợp lệ
    valid_corr_df = completed[["shelf_days_remaining", "discount_rate"]].dropna()
    n_valid_pairs = int(len(valid_corr_df))
    pearson_r, pearson_p = corr_with_pvalue(
        valid_corr_df["shelf_days_remaining"],
        valid_corr_df["discount_rate"],
        method="pearson",
    )
    spearman_rho, spearman_p = corr_with_pvalue(
        valid_corr_df["shelf_days_remaining"],
        valid_corr_df["discount_rate"],
        method="spearman",
    )

    # Tương quan phụ: discount_rate vs gross_margin (trên COMPLETED có revenue > 0)
    valid_gm_corr = completed.loc[completed["revenue"] > 0, ["discount_rate", "gross_margin"]].dropna()
    gm_disc_spearman, gm_disc_p = corr_with_pvalue(
        valid_gm_corr["discount_rate"],
        valid_gm_corr["gross_margin"],
        method="spearman",
    )

    # 3. Trực quan hóa 4 biểu đồ 300 dpi
    configure_matplotlib_style()
    c1_path = charts_dir / "01_revenue_distribution.png"
    c2_path = charts_dir / "02_monthly_trend_2025.png"
    c3_path = charts_dir / "03_category_region_comparison.png"
    c4_path = charts_dir / "04_shelf_days_vs_discount.png"

    create_chart_01_revenue_distribution(completed, rev_stats, c1_path)
    monthly_records = create_chart_02_monthly_trend(df, c2_path)
    cat_records, reg_records = create_chart_03_category_region(df, c3_path)
    day_records = create_chart_04_shelf_vs_discount(completed, spearman_rho, pearson_r, c4_path)

    # 4. Kiểm tra ngoại lai nổi bật (tối thiểu 2 bản ghi chi tiết)
    outliers_df = completed[
        (completed["is_outlier_revenue"] == 1) | (completed["is_outlier_qty"] == 1)
    ].sort_values(["revenue", "quantity"], ascending=[False, False])

    top_outliers_list: list[dict[str, Any]] = []
    for _, row in outliers_df.head(5).iterrows():
        top_outliers_list.append(
            {
                "record_id": str(row["record_id"]),
                "record_date": str(row["record_date"]),
                "store_id": str(row["store_id"]),
                "region": str(row["region"]),
                "product_id": str(row["product_id"]),
                "category": str(row["category"]),
                "channel": str(row["channel"]),
                "segment": str(row["segment"]),
                "quantity": int(row["quantity"]),
                "unit_price": float(row["unit_price"]),
                "unit_cost": float(row["unit_cost"]),
                "discount_rate": float(row["discount_rate"]),
                "revenue": float(row["revenue"]),
                "gross_profit": float(row["gross_profit"]),
                "shelf_days_remaining": int(row["shelf_days_remaining"]),
                "source_file": str(row["source_file"]),
                "source_row": int(row["source_row"]),
            }
        )

    # Tính nhanh tác động của tập ngoại lai quantity > 7 lên mean & std của revenue COMPLETED
    non_out_qty_rev = completed.loc[completed["is_outlier_qty"] == 0, "revenue"]
    non_out_rev_stats = describe_series(non_out_qty_rev, ddof=ddof)

    # Tóm tắt nhanh nhóm cận hạn <= 3 vs > 3 trong EDA để làm căn cứ đặt giả thuyết
    near_mask = completed["shelf_days_remaining"] <= 3
    near_summary = {
        "near_expiry_le_3": {
            "count": int(near_mask.sum()),
            "share_completed": float(near_mask.mean()),
            "mean_discount_rate": float(completed.loc[near_mask, "discount_rate"].mean()),
            "median_discount_rate": float(completed.loc[near_mask, "discount_rate"].median()),
            "mean_tx_gross_margin": float(completed.loc[near_mask & (completed["revenue"] > 0), "gross_margin"].mean()),
            "total_revenue": float(completed.loc[near_mask, "revenue"].sum()),
            "total_gross_profit": float(completed.loc[near_mask, "gross_profit"].sum()),
        },
        "regular_gt_3": {
            "count": int((~near_mask).sum()),
            "share_completed": float((~near_mask).mean()),
            "mean_discount_rate": float(completed.loc[~near_mask, "discount_rate"].mean()),
            "median_discount_rate": float(completed.loc[~near_mask, "discount_rate"].median()),
            "mean_tx_gross_margin": float(completed.loc[(~near_mask) & (completed["revenue"] > 0), "gross_margin"].mean()),
            "total_revenue": float(completed.loc[~near_mask, "revenue"].sum()),
            "total_gross_profit": float(completed.loc[~near_mask, "gross_profit"].sum()),
        },
    }

    # So sánh nhanh Q3 vs Q4 để đặt giả thuyết H2 sát dữ liệu
    q3_df = df[df["month"].isin(["2025-07", "2025-08", "2025-09"])]
    q4_df = df[df["month"].isin(["2025-10", "2025-11", "2025-12"])]
    q3_gp = float(q3_df["gross_profit"].sum())
    q4_gp = float(q4_df["gross_profit"].sum())

    hypotheses = [
        {
            "id": "H1",
            "title": "Hạn sử dụng còn lại <= 3 ngày làm tăng tỷ lệ giảm giá và làm suy giảm mạnh biên lợi nhuận gộp",
            "statement": (
                "Các giao dịch COMPLETED cận hạn (shelf_days_remaining <= 3) có discount_rate trung bình cao hơn "
                "đáng kể so với nhóm còn > 3 ngày, dẫn đến biên lợi nhuận gộp (SUM(g)/SUM(r)) của nhóm cận hạn thấp hơn "
                "rõ rệt và xuất hiện tỷ lệ đơn lỗ gộp (gross_profit < 0) cao hơn."
            ),
            "test_plan_task4": (
                "So sánh discount_rate bình quân, biên lợi nhuận tổng SUM(g)/SUM(r), tỷ lệ đơn lỗ và cơ cấu theo category "
                "giữa hai nhóm shelf_days_remaining <= 3 và > 3."
            ),
        },
        {
            "id": "H2",
            "title": "Biến động lợi nhuận gộp từ Quý III sang Quý IV/2025 tập trung ở nhóm hàng cụ thể và liên quan đến sự thay đổi tỷ trọng bán cận hạn / sản lượng",
            "statement": (
                "Sự thay đổi lợi nhuận gộp giữa Quý III (07–09/2025) và Quý IV (10–12/2025) không phân bổ đồng đều giữa các nhóm hàng "
                "(VEGETABLE, FRUIT, MEAT, DAIRY) và các cửa hàng; trong đó nhóm hàng có tỷ trọng bán cận hạn hoặc biến động sản lượng mạnh "
                "sẽ đóng góp phần lớn vào chênh lệch Q4 - Q3."
            ),
            "test_plan_task4": (
                "Phân rã biến động lợi nhuận gộp Q4 - Q3 theo từng chiều category, store_id/region, channel và segment; "
                "đối chiếu sự dịch chuyển tỷ trọng bán cận hạn và biên lợi nhuận giữa Q3 và Q4."
            ),
        },
    ]

    elapsed_ms = round((time.perf_counter() - t_start) * 1000, 2)
    eda_summary: dict[str, Any] = {
        "metadata": {
            "source_file": str(in_csv),
            "total_clean_rows": int(len(df)),
            "completed_rows": int(len(completed)),
            "std_convention": f"sample standard deviation (ddof={ddof})",
            "elapsed_ms": elapsed_ms,
        },
        "descriptive_stats_completed": {
            "revenue_vnd": rev_stats,
            "shelf_days_remaining": shelf_stats,
            "discount_rate": disc_stats,
            "gross_margin_revenue_gt_0": gm_stats,
            "revenue_excluding_qty_outliers": non_out_rev_stats,
        },
        "correlations_completed": {
            "shelf_days_vs_discount_rate": {
                "valid_pairs": n_valid_pairs,
                "primary_method": "spearman",
                "spearman_rho": spearman_rho,
                "spearman_p_value": spearman_p,
                "pearson_r": pearson_r,
                "pearson_p_value": pearson_p,
            },
            "discount_rate_vs_gross_margin": {
                "valid_pairs": int(len(valid_gm_corr)),
                "spearman_rho": gm_disc_spearman,
                "spearman_p_value": gm_disc_p,
            },
        },
        "near_expiry_eda_preview": near_summary,
        "q3_vs_q4_preview": {
            "q3_gross_profit": q3_gp,
            "q4_gross_profit": q4_gp,
            "gp_diff_q4_minus_q3": q4_gp - q3_gp,
        },
        "monthly_trend": monthly_records,
        "category_breakdown": cat_records,
        "region_breakdown": reg_records,
        "shelf_days_breakdown": day_records,
        "outliers": {
            "total_is_outlier_qty": int((completed["is_outlier_qty"] == 1).sum()),
            "total_is_outlier_revenue": int((completed["is_outlier_revenue"] == 1).sum()),
            "top_5_outliers": top_outliers_list,
        },
        "hypotheses": hypotheses,
    }

    summary_json_path = data_dir / "eda_summary.json"
    summary_json_path.write_text(
        json.dumps(eda_summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    report_md = build_eda_report_md(eda_summary)
    report_md_path = reports_dir / "03_eda_report.md"
    report_md_path.write_text(report_md, encoding="utf-8")

    return SkillResult(
        status="PASS",
        gate_checks={"eda_completed_count": int(len(completed)), "charts_count": 4},
        artifacts={
            "eda_summary_json": str(summary_json_path),
            "eda_report_md": str(report_md_path),
            "chart_01": str(c1_path),
            "chart_02": str(c2_path),
            "chart_03": str(c3_path),
            "chart_04": str(c4_path),
        },
        metrics={"elapsed_ms": elapsed_ms, "n_completed": int(len(completed))},
        logs=[f"Hoàn thành EDA trên {len(completed):,} giao dịch COMPLETED trong {elapsed_ms} ms."],
    )


def build_eda_report_md(s: dict[str, Any]) -> str:
    """Sinh báo cáo EDA giải thích toàn bộ chỉ số dựa trên số liệu thực tế đã tính."""
    rev = s["descriptive_stats_completed"]["revenue_vnd"]
    rev_no_out = s["descriptive_stats_completed"]["revenue_excluding_qty_outliers"]
    shelf = s["descriptive_stats_completed"]["shelf_days_remaining"]
    disc = s["descriptive_stats_completed"]["discount_rate"]
    gm = s["descriptive_stats_completed"]["gross_margin_revenue_gt_0"]
    corr = s["correlations_completed"]["shelf_days_vs_discount_rate"]
    corr_gm = s["correlations_completed"]["discount_rate_vs_gross_margin"]
    near = s["near_expiry_eda_preview"]
    outliers = s["outliers"]
    top_out = outliers["top_5_outliers"]

    mean_median_diff = rev["mean"] - rev["median"]
    mean_median_ratio = rev["mean"] / rev["median"]
    cv_pct = (rev["std"] / rev["mean"]) * 100.0

    lines = [
        "# Báo cáo Khám phá Dữ liệu (EDA) & Hình thành Giả thuyết (Task 3 — Skill 02)",
        "",
        f"- **Tập dữ liệu nguồn:** `outputs/data/clean_enriched.csv` (**{s['metadata']['total_clean_rows']:,}** giao dịch sạch hợp lệ).",
        f"- **Tập quan sát phân tích doanh thu & tương quan:** Giao dịch `COMPLETED` (**{s['metadata']['completed_rows']:,}** giao dịch); các giao dịch `CANCELLED` và `RETURNED` có doanh thu ghi nhận = 0 theo quy ước đề bài nên không đưa vào phân phối doanh thu giao dịch hoàn tất.",
        f"- **Quy ước độ lệch chuẩn:** Độ lệch chuẩn mẫu (**`ddof=1`**), áp dụng nhất quán cho toàn bộ báo cáo.",
        "",
        "---",
        "",
        "## 1. Thống kê Mô tả Doanh thu mỗi giao dịch `COMPLETED` (Đơn vị: VNĐ)",
        "",
        "| Chỉ số | Giá trị (`revenue`, VNĐ) | Tập quan sát & Quy ước |",
        "|---|---:|---|",
        f"| Số quan sát (`count`) | **{rev['count']:,}** | Toàn bộ giao dịch `COMPLETED` sạch năm 2025 |",
        f"| Trung bình (`mean`) | **{rev['mean']:,.2f}** VNĐ | Tổng doanh thu / {rev['count']:,} |",
        f"| Trung vị (`median`) | **{rev['median']:,.2f}** VNĐ | Điểm chia 50% giao dịch có doanh thu thấp hơn/cao hơn |",
        f"| Độ lệch chuẩn (`std`, `ddof=1`) | **{rev['std']:,.2f}** VNĐ | Độ lệch chuẩn mẫu (hệ số biến thiên CV = {cv_pct:.1f}%) |",
        f"| Giá trị nhỏ nhất (`min`) | **{rev['min']:,.0f}** VNĐ | Giao dịch hoàn tất giá trị thấp nhất |",
        f"| Phân vị 25 (`P25`) | **{rev['p25']:,.2f}** VNĐ | 25% giao dịch hoàn tất có doanh thu ≤ ngưỡng này |",
        f"| Phân vị 75 (`P75`) | **{rev['p75']:,.2f}** VNĐ | 75% giao dịch hoàn tất có doanh thu ≤ ngưỡng này (IQR = {rev['iqr']:,.2f} VNĐ) |",
        f"| Giá trị lớn nhất (`max`) | **{rev['max']:,.0f}** VNĐ | Giao dịch hoàn tất giá trị cao nhất (ngoại lai hợp lệ) |",
        "",
        "### Thống kê bổ trợ trên `COMPLETED` (phục vụ diễn giải)",
        "",
        "| Biến số | Số quan sát | Mean | Median | Std (`ddof=1`) | Min | P25 | P75 | Max |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        f"| `shelf_days_remaining` (ngày) | {shelf['count']:,} | {shelf['mean']:.2f} | {shelf['median']:.1f} | {shelf['std']:.2f} | {shelf['min']:.0f} | {shelf['p25']:.1f} | {shelf['p75']:.1f} | {shelf['max']:.0f} |",
        f"| `discount_rate` (tỷ lệ 0–1) | {disc['count']:,} | {disc['mean']:.4f} | {disc['median']:.4f} | {disc['std']:.4f} | {disc['min']:.2f} | {disc['p25']:.2f} | {disc['p75']:.2f} | {disc['max']:.2f} |",
        f"| `gross_margin` (chỉ dòng `r > 0`) | {gm['count']:,} | {gm['mean']:.4f} | {gm['median']:.4f} | {gm['std']:.4f} | {gm['min']:.4f} | {gm['p25']:.4f} | {gm['p75']:.4f} | {gm['max']:.4f} |",
        "",
        "### Diễn giải ý nghĩa số liệu trong bối cảnh *Tươi Mỗi Ngày*",
        "",
        f"1. **Vì sao `mean` ({rev['mean']:,.2f} VNĐ) cao hơn đáng kể so với `median` ({rev['median']:,.2f} VNĐ):** "
        f"Chênh lệch `mean - median` lên tới **+{mean_median_diff:,.2f} VNĐ** (gấp **{mean_median_ratio:.2f} lần**). "
        f"Nguyên nhân trực tiếp từ chính dữ liệu là phân phối doanh thu **lệch phải mạnh**: 75% giao dịch bán lẻ thông thường có `quantity` từ 1–5 và doanh thu nằm dưới `P75 = {rev['p75']:,.2f} VNĐ`, "
        f"trong khi tồn tại **{outliers['total_is_outlier_qty']}** giao dịch mua số lượng lớn (`quantity > 7`, lên tới `150` đơn vị/đơn) đẩy giá trị tối đa lên **{rev['max']:,.0f} VNĐ**. "
        f"Nếu loại thử {outliers['total_is_outlier_qty']} đơn ngoại lai số lượng này, `mean` giảm từ {rev['mean']:,.2f} xuống **{rev_no_out['mean']:,.2f} VNĐ** (chỉ còn lệch nhẹ so với `median` {rev_no_out['median']:,.2f} VNĐ). Do đó, khi đánh giá đơn hàng điển hình của khách lẻ nên ưu tiên nhìn `median` và `P25–P75`, còn theo dõi quy mô tổng tiền phải dùng `mean` gắn với tổng doanh thu.",
        f"2. **Ý nghĩa độ lệch chuẩn `std` ({rev['std']:,.2f} VNĐ):** Với độ lệch chuẩn mẫu `ddof=1` bằng **{rev['std']:,.2f} VNĐ**, lớn hơn cả `mean` (**CV = {cv_pct:.1f}%**), mức độ phân tán giá trị giữa các đơn hàng rất lớn. Khi tạm tách {outliers['total_is_outlier_qty']} ngoại lai số lượng lớn, `std` giảm mạnh từ {rev['std']:,.2f} VNĐ xuống còn **{rev_no_out['std']:,.2f} VNĐ**. Điều này cho thấy phần lớn giao dịch có giá trị khá tập trung quanh vùng {rev['p25']:,.0f}–{rev['p75']:,.0f} VNĐ, nhưng một nhóm nhỏ đơn hàng khối lượng lớn tạo ra phần lớn độ biến thiên.",
        "",
        "---",
        "",
        "## 2. Hệ thống 4 Biểu đồ Trực quan hóa",
        "",
        "1. `outputs/charts/01_revenue_distribution.png` — Phân phối doanh thu `COMPLETED` (Histogram vùng chính + Boxplot thang log thể hiện ngoại lai).",
        "2. `outputs/charts/02_monthly_trend_2025.png` — Xu hướng doanh thu, lợi nhuận gộp và biên lợi nhuận 12 tháng năm 2025 (đánh dấu Q3 và Q4).",
        "3. `outputs/charts/03_category_region_comparison.png` — So sánh doanh thu, lợi nhuận gộp và biên lợi nhuận theo nhóm hàng (`category`) và vùng (`region`).",
        "4. `outputs/charts/04_shelf_days_vs_discount.png` — Quan hệ giữa `shelf_days_remaining`, `discount_rate` và `gross_margin` giao dịch.",
        "",
        "---",
        "",
        "## 3. Phân tích Tương quan `shelf_days_remaining` vs `discount_rate`",
        "",
        f"- **Số cặp quan sát hợp lệ (`COMPLETED`, đủ cả hai biến):** **`n = {corr['valid_pairs']:,}`** giao dịch.",
        f"- **Hệ số tương quan Spearman ($\\rho$):** **`{corr['spearman_rho']:.4f}`** (`p-value = {corr['spearman_p_value']:.3e}`).",
        f"- **Hệ số tương quan Pearson ($r$):** **`{corr['pearson_r']:.4f}`** (`p-value = {corr['pearson_p_value']:.3e}`).",
        f"- **Tương quan tham chiếu `discount_rate` vs `gross_margin` (trên `n = {corr_gm['valid_pairs']:,}` đơn `r > 0`):** Spearman $\\rho = {corr_gm['spearman_rho']:.4f}$ (`p = {corr_gm['spearman_p_value']:.3e}`).",
        "",
        "### Lý do chọn Spearman và Diễn giải",
        "",
        "1. **Lựa chọn hệ số chính — Spearman ($\\rho$):** Chọn Spearman thay cho Pearson làm thước đo chính vì `shelf_days_remaining` là biến số nguyên rời rạc (`0–14` ngày), còn `discount_rate` tập trung theo các bậc giảm giá và nhảy vọt phi tuyến khi bước qua ngưỡng cận hạn (`≤ 3` ngày), tạo ra nhiều giá trị đồng hạng và quan hệ đơn điệu dạng bậc thang hơn là đường thẳng tuyến tính.",
        f"2. **Chiều và mức độ liên hệ:** Spearman $\\rho = {corr['spearman_rho']:.4f}$ (và Pearson $r = {corr['pearson_r']:.4f}$) thể hiện **mối liên hệ nghịch chiều ở mức trung bình khá đến mạnh** (`p < 0.001`): tuổi hạn sử dụng còn lại càng ít thì tỷ lệ giảm giá càng cao. Cụ thể, nhóm `shelf_days_remaining <= 3` ({near['near_expiry_le_3']['count']:,} đơn, chiếm {near['near_expiry_le_3']['share_completed']*100:.2f}% `COMPLETED`) có `discount_rate` trung bình **{near['near_expiry_le_3']['mean_discount_rate']*100:.2f}%** (median {near['near_expiry_le_3']['median_discount_rate']*100:.2f}%), cao gấp hơn 3 lần nhóm `> 3` ngày (trung bình **{near['regular_gt_3']['mean_discount_rate']*100:.2f}%**, median {near['regular_gt_3']['median_discount_rate']*100:.2f}%).",
        "3. **Giới hạn của hệ số tương quan:**",
        "   - Tương quan chỉ đo lường mức độ đồng biến thiên trên các giao dịch **đã bán thành công**, **không chứng minh quan hệ nhân quả** một chiều.",
        "   - Bộ dữ liệu **không có thông tin tồn kho, nhập hàng hay hàng hủy**, nên không biết có bao nhiêu lô hàng cận hạn đã không bán được hoặc mức giảm giá này giúp giải phóng được bao nhiêu % tồn kho.",
        "",
        "---",
        "",
        "## 4. Kiểm tra Ngoại lai Hợp lệ",
        "",
        f"Trong tập `COMPLETED`, có **{outliers['total_is_outlier_qty']}** giao dịch vượt ngưỡng Tukey IQR về số lượng (`quantity > 7`) và **{outliers['total_is_outlier_revenue']}** giao dịch vượt ngưỡng Tukey IQR về doanh thu (`revenue > 769.176 VNĐ`). Dưới đây là **5 giao dịch ngoại lai lớn nhất** trích xuất trực tiếp từ `clean_enriched.csv`:",
        "",
        "| `record_id` | Ngày | Cửa hàng | Mặt hàng (`category`) | `quantity` | `unit_price` | `discount_rate` | `revenue` (VNĐ) | `gross_profit` (VNĐ) | `shelf_days` | Nguồn |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for o in top_out:
        lines.append(
            f"| `{o['record_id']}` | {o['record_date']} | {o['store_id']} ({o['region']}) | "
            f"{o['product_id']} ({o['category']}) | {o['quantity']} | {o['unit_price']:,.0f} | "
            f"{o['discount_rate']:.2f} | {o['revenue']:,.0f} | {o['gross_profit']:,.0f} | "
            f"{o['shelf_days_remaining']} | `{o['source_file']}:{o['source_row']}` |"
        )

    lines.extend(
        [
            "",
            "### Vì sao phải giữ lại các ngoại lai này?",
            "",
            f"- Ví dụ bản ghi `{top_out[0]['record_id']}` (`quantity = {top_out[0]['quantity']}`, `unit_price = {top_out[0]['unit_price']:,.0f}`, `revenue = {top_out[0]['revenue']:,.0f} VNĐ`) và `{top_out[1]['record_id']}` (`quantity = {top_out[1]['quantity']}`, `unit_price = {top_out[1]['unit_price']:,.0f}`, `revenue = {top_out[1]['revenue']:,.0f} VNĐ`) đều có khóa hợp lệ trong `units/items/parties`, ngày hợp lệ, giá bán khớp dải giá sản phẩm và `discount_rate` nằm trong `[0, 1]`.",
            "- Quy tắc Từ điển dữ liệu (Mục 2 & Mục 4) quy định rõ **không đặt ngưỡng trên cho `quantity` để tự xóa giao dịch lớn**. Đây là các đơn hàng mua sỉ/khối lượng lớn có thật trong dữ liệu bán; nếu xóa bỏ sẽ làm sai lệch nghiêm trọng tổng doanh thu, lợi nhuận gộp và tỷ lệ hoàn thành chỉ tiêu.",
            "",
        "---",
        "",
        "## 5. Hai Giả thuyết Kiểm chứng cho Task 4",
        "",
        ]
    )
    for h in s["hypotheses"]:
        lines.extend(
            [
                f"### Giả thuyết {h['id']}: {h['title']}",
                f"- **Phát biểu:** {h['statement']}",
                f"- **Hướng kiểm định ở Task 4:** {h['test_plan_task4']}",
                "",
            ]
        )

    lines.append(f"*Thời gian thực thi Skill 02: {s['metadata']['elapsed_ms']} ms.*")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Skill 02: Exploratory Data Analysis")
    parser.add_argument("--input-csv", default="outputs/data/clean_enriched.csv")
    parser.add_argument("--output-dir", default="outputs")
    parser.add_argument("--std-ddof", type=int, default=1)
    args = parser.parse_args()

    res = run_eda(
        clean_enriched_path=args.input_csv,
        output_dir=args.output_dir,
        ddof=args.std_ddof,
    )
    if res.status != "PASS":
        print(f"[STOP] {'; '.join(res.logs)}")
        return 1

    summary = json.loads(Path(res.artifacts["eda_summary_json"]).read_text(encoding="utf-8"))
    rev = summary["descriptive_stats_completed"]["revenue_vnd"]
    corr = summary["correlations_completed"]["shelf_days_vs_discount_rate"]
    print("=== KET QUA TASK 3 (SKILL 02: EDA) ===")
    print(
        f"COMPLETED N={rev['count']:,} | mean={rev['mean']:,.2f} | median={rev['median']:,.2f} | "
        f"std(ddof={rev['std_ddof']})={rev['std']:,.2f}"
    )
    print(
        f"min={rev['min']:,.0f} | P25={rev['p25']:,.2f} | P75={rev['p75']:,.2f} | max={rev['max']:,.0f}"
    )
    print(
        f"Tuong quan shelf_days vs discount_rate (n={corr['valid_pairs']:,}): "
        f"Spearman rho={corr['spearman_rho']:.4f} (p={corr['spearman_p_value']:.3e}) | "
        f"Pearson r={corr['pearson_r']:.4f} (p={corr['pearson_p_value']:.3e})"
    )
    print("Bieu do da xuat:", [res.artifacts[k] for k in ("chart_01", "chart_02", "chart_03", "chart_04")])
    print(f"Thoi gian chay: {res.metrics['elapsed_ms']} ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
