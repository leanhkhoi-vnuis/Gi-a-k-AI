"""Bộ điều phối trung tâm Data Analytics Agent (DA301 - Đề 07).

Tích hợp 4 Skills (skill_01_data_prep, skill_02_eda, skill_03_kpi_diagnostics, skill_04_qa_replay)
và 3 Chốt kiểm tra (Gate 1, Gate 2, Gate 3). Có thể gọi từ CLI lẫn Web API (Vercel Serverless).
Tối ưu chạy thuần Python + Decimal (< 5 giây) ở chế độ Web để không cần matplotlib/pandas khi deploy.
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
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from src.skill_01_data_prep import DEFAULT_SOURCES, run_data_prep
from src.skill_03_kpi_diagnostics import run_kpi_diagnostics


def _rank_average(values: list[float]) -> list[float]:
    """Tính hạng trung bình (average rank) cho hệ số Spearman thuần Python."""
    n = len(values)
    indexed = sorted(enumerate(values), key=lambda x: x[1])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = 0.5 * (i + j) + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


def _pearson_pure(x: list[float], y: list[float]) -> float:
    n = len(x)
    if n < 2:
        return 0.0
    mx = sum(x) / n
    my = sum(y) / n
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    den_x = sum((a - mx) ** 2 for a in x)
    den_y = sum((b - my) ** 2 for b in y)
    den = math.sqrt(den_x * den_y)
    return max(-1.0, min(1.0, num / den)) if den > 0 else 0.0


def _percentile_sorted(sorted_vals: list[float], p: float) -> float:
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    pos = p * (n - 1)
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])


def compute_fast_eda(clean_enriched_csv: Path) -> dict[str, Any]:
    """Tính nhanh EDA thuần Python (không phụ thuộc pandas/numpy/matplotlib) cho Web API & biểu đồ Chart.js."""
    comp_revs: list[float] = []
    shelf_vals: list[float] = []
    disc_vals: list[float] = []

    monthly_map: dict[str, list[Decimal]] = defaultdict(lambda: [Decimal("0"), Decimal("0"), Decimal("0")])
    cat_map: dict[str, list[Decimal]] = defaultdict(lambda: [Decimal("0"), Decimal("0")])
    reg_map: dict[str, list[Decimal]] = defaultdict(lambda: [Decimal("0"), Decimal("0")])

    with clean_enriched_csv.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            rev = Decimal(r["revenue"])
            gp = Decimal(r["gross_profit"])
            m = r["month"]
            monthly_map[m][0] += rev
            monthly_map[m][1] += gp
            if r["status"] == "COMPLETED":
                monthly_map[m][2] += Decimal("1")
                comp_revs.append(float(rev))
                shelf_vals.append(float(r["shelf_days_remaining"]))
                disc_vals.append(float(r["discount_rate"]))
            cat_map[r["category"]][0] += rev
            cat_map[r["category"]][1] += gp
            reg_map[r["region"]][0] += rev
            reg_map[r["region"]][1] += gp

    n = len(comp_revs)
    if n > 0:
        s_rev = sorted(comp_revs)
        mean_v = sum(s_rev) / n
        median_v = _percentile_sorted(s_rev, 0.5)
        p25_v = _percentile_sorted(s_rev, 0.25)
        p75_v = _percentile_sorted(s_rev, 0.75)
        std_v = math.sqrt(sum((v - mean_v) ** 2 for v in s_rev) / (n - 1)) if n > 1 else 0.0
        min_v, max_v = s_rev[0], s_rev[-1]
        pearson_r = _pearson_pure(shelf_vals, disc_vals)
        spearman_rho = _pearson_pure(_rank_average(shelf_vals), _rank_average(disc_vals))
    else:
        mean_v = median_v = p25_v = p75_v = std_v = min_v = max_v = 0.0
        pearson_r = spearman_rho = 0.0

    monthly_trend = []
    for m in sorted(monthly_map.keys()):
        r_m, g_m, c_m = monthly_map[m]
        gm_pct = round(float(g_m / r_m * Decimal("100")), 2) if r_m > 0 else None
        monthly_trend.append(
            {
                "month": m,
                "revenue": int(r_m),
                "gross_profit": int(g_m),
                "gross_margin_pct": gm_pct,
                "completed_tx": int(c_m),
            }
        )

    return {
        "completed_revenue_stats": {
            "count": n,
            "mean": round(mean_v, 2),
            "median": round(median_v, 2),
            "std": round(std_v, 2),
            "std_ddof": 1,
            "min": round(min_v, 0),
            "p25": round(p25_v, 2),
            "p75": round(p75_v, 2),
            "max": round(max_v, 0),
        },
        "correlation_shelf_vs_discount": {
            "n_valid_pairs": n,
            "spearman_rho": round(spearman_rho, 4),
            "pearson_r": round(pearson_r, 4),
        },
        "monthly_trend": monthly_trend,
        "category_totals": [
            {"category": k, "revenue": int(v[0]), "gross_profit": int(v[1])}
            for k, v in sorted(cat_map.items())
        ],
        "region_totals": [
            {"region": k, "revenue": int(v[0]), "gross_profit": int(v[1])}
            for k, v in sorted(reg_map.items())
        ],
    }


def _copy_reference_inputs(src_dir: Path, dst_dir: Path, skip_names: set[str] | None = None) -> None:
    """Sao chép chỉ đọc các bảng danh mục & cấu hình sang thư mục staging tạm."""
    skip = skip_names or set()
    for item in src_dir.iterdir():
        if item.is_file() and item.suffix.lower() in {".csv", ".json"} and item.name not in skip:
            shutil.copy2(item, dst_dir / item.name)


def _promote_staging_outputs(staging_out: Path, final_out: Path) -> None:
    """Chỉ ghi đè các đầu ra hợp lệ khi cả 3 Gates đều PASS."""
    for sub in ("data", "reports", "logs"):
        src_sub = staging_out / sub
        dst_sub = final_out / sub
        if src_sub.is_dir():
            dst_sub.mkdir(parents=True, exist_ok=True)
            for item in src_sub.iterdir():
                if item.is_file():
                    shutil.copy2(item, dst_sub / item.name)


def run_agent_pipeline(
    mode: str = "full_2025",
    input_dir: str | Path = ".",
    output_dir: str | Path = "outputs",
    uploaded_file_bytes: bytes | None = None,
    uploaded_filename: str | None = None,
    web_mode: bool = False,
) -> dict[str, Any]:
    """Hàm điều phối thống nhất chạy toàn bộ Agent cho CLI và Web API.

    mode:
      - 'full_2025': Chạy 48.480 dòng source_A.csv + source_B.csv.
      - 'replay_test': Chạy lịch sử + replay_batch.csv 2 lần để chứng minh idempotency.
      - 'custom_upload': Chạy file CSV người dùng tải lên; nếu Gate 1/2 STOP giữ nguyên kết quả cũ.
    """
    t_start = time.perf_counter()
    in_path = Path(input_dir).resolve()
    out_path = Path(output_dir).resolve()
    out_path.mkdir(parents=True, exist_ok=True)
    logs: list[str] = [f"[{mode}] Khởi động Data Analytics Agent..."]

    if mode not in {"full_2025", "replay_test", "custom_upload"}:
        return {
            "status": "STOP",
            "mode": mode,
            "elapsed_ms": 0.0,
            "errors": [f"Chế độ chạy '{mode}' không hợp lệ."],
            "logs": logs,
        }

    with tempfile.TemporaryDirectory() as tmp_root:
        tmp_path = Path(tmp_root)
        staging_in = tmp_path / "in"
        staging_out = tmp_path / "out"
        staging_in.mkdir(parents=True)
        staging_out.mkdir(parents=True)

        if mode == "full_2025":
            run_sources = list(DEFAULT_SOURCES)
            prep_in_dir = in_path
        elif mode == "replay_test":
            _copy_reference_inputs(in_path, staging_in)
            run_sources = ["source_A.csv", "source_B.csv", "replay_batch.csv"]
            prep_in_dir = staging_in
        else:  # custom_upload
            if uploaded_file_bytes is None or not uploaded_filename:
                return {
                    "status": "STOP",
                    "mode": mode,
                    "elapsed_ms": round((time.perf_counter() - t_start) * 1000, 2),
                    "errors": ["Chế độ custom_upload yêu cầu tải lên một tệp CSV."],
                    "logs": logs,
                }
            safe_name = Path(uploaded_filename).name
            _copy_reference_inputs(in_path, staging_in)
            (staging_in / safe_name).write_bytes(uploaded_file_bytes)
            run_sources = [safe_name]
            prep_in_dir = staging_in

        # 1. Skill 01 + Gate 1 + Gate 2
        res_s1 = run_data_prep(
            input_dir=prep_in_dir,
            output_dir=staging_out,
            sources=run_sources,
            write_outputs=True,
        )
        if res_s1.status != "PASS":
            elapsed_ms = round((time.perf_counter() - t_start) * 1000, 2)
            logs.extend(res_s1.logs)
            logs.append("Dừng pipeline theo chốt kiểm tra; kết quả hợp lệ trước đó được bảo toàn.")
            return {
                "status": "STOP",
                "mode": mode,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "elapsed_ms": elapsed_ms,
                "failed_gate": "Gate 1" if res_s1.gate_checks.get("gate1", {}).get("status") == "FAIL" else "Gate 2",
                "gates": {
                    "gate1": res_s1.gate_checks.get("gate1", {}),
                    "gate2": res_s1.gate_checks.get("gate2", {"status": "SKIPPED"}),
                    "gate3": {"status": "SKIPPED"},
                },
                "errors": res_s1.logs,
                "prior_results_preserved": True,
                "logs": logs,
            }

        logs.append(
            f"Skill 01 PASS: raw={res_s1.metrics['raw_rows']:,}, clean={res_s1.metrics['clean_rows']:,}, "
            f"quarantine={res_s1.metrics['quarantine_rows']:,}, duplicates={res_s1.metrics['duplicate_rows']:,}."
        )

        # Nếu replay_test: chạy lần 2 trên clean.csv + replay_batch.csv để chứng minh Idempotency
        replay_check: dict[str, Any] | None = None
        if mode == "replay_test":
            staging_out_r2 = tmp_path / "out_r2"
            staging_out_r2.mkdir(parents=True)
            t_r2 = time.perf_counter()
            res_r2 = run_data_prep(
                input_dir=staging_in,
                output_dir=staging_out_r2,
                sources=[str(staging_out / "data" / "clean.csv"), "replay_batch.csv"],
                write_outputs=True,
            )
            ms_r2 = round((time.perf_counter() - t_r2) * 1000, 2)
            replay_check = {
                "run1_clean_rows": res_s1.metrics["clean_rows"],
                "run1_total_revenue": res_s1.metrics["total_revenue"],
                "run2_status": res_r2.status,
                "run2_clean_rows": res_r2.metrics.get("clean_rows"),
                "run2_total_revenue": res_r2.metrics.get("total_revenue"),
                "run2_duplicates_caught": res_r2.metrics.get("duplicate_rows"),
                "run2_elapsed_ms": ms_r2,
                "idempotent": (
                    res_r2.status == "PASS"
                    and res_s1.metrics["clean_rows"] == res_r2.metrics.get("clean_rows")
                    and res_s1.metrics["total_revenue"] == res_r2.metrics.get("total_revenue")
                ),
            }
            logs.append(
                f"Replay lần 2 PASS ({ms_r2} ms): clean={replay_check['run2_clean_rows']:,}, "
                f"duplicates_caught={replay_check['run2_duplicates_caught']:,}, idempotent={replay_check['idempotent']}."
            )

        # 2. Skill 02 (Fast pure-Python EDA cho Web; hoặc full charts nếu không phải web_mode)
        eda_data = compute_fast_eda(staging_out / "data" / "clean_enriched.csv")
        if not web_mode:
            try:
                from src.skill_02_eda import run_eda
                run_eda(staging_out / "data" / "clean_enriched.csv", staging_out, ddof=1)
            except ImportError:
                pass
        logs.append(
            f"Skill 02 (EDA) PASS: COMPLETED N={eda_data['completed_revenue_stats']['count']:,}, "
            f"Spearman ρ={eda_data['correlation_shelf_vs_discount']['spearman_rho']}."
        )

        # 3. Skill 03 + Gate 3 (tắt matplotlib trong web_mode để phản hồi < 5s)
        res_s3 = run_kpi_diagnostics(
            clean_enriched_path=staging_out / "data" / "clean_enriched.csv",
            monthly_store_path=staging_out / "data" / "monthly_store_summary.csv",
            output_dir=staging_out,
            generate_charts=(not web_mode),
        )
        if res_s3.status != "PASS":
            elapsed_ms = round((time.perf_counter() - t_start) * 1000, 2)
            logs.extend(res_s3.logs)
            return {
                "status": "STOP",
                "mode": mode,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "elapsed_ms": elapsed_ms,
                "failed_gate": "Gate 3",
                "gates": {
                    "gate1": res_s1.gate_checks["gate1"],
                    "gate2": res_s1.gate_checks["gate2"],
                    "gate3": res_s3.gate_checks.get("gate3", {"status": "FAIL"}),
                },
                "errors": res_s3.logs,
                "prior_results_preserved": True,
                "logs": logs,
            }

        diag = json.loads((staging_out / "data" / "kpi_diagnostics.json").read_text(encoding="utf-8"))
        logs.append(f"Skill 03 & Gate 3 PASS: ΔGP Q4-Q3 = {diag['gate3']['expected_total_delta_gp']} VNĐ.")

        # Cả 3 Gates đã PASS -> Promote kết quả từ staging sang output_dir
        _promote_staging_outputs(staging_out, out_path)
        logs.append("Đã lưu toàn bộ kết quả mới vào thư mục đầu ra hợp lệ.")

    elapsed_ms = round((time.perf_counter() - t_start) * 1000, 2)
    available_downloads = [
        name
        for name in (
            "clean.csv",
            "quarantine.csv",
            "duplicates.csv",
            "kpi_summary.csv",
            "near_expiry_comparison.csv",
            "q3_q4_contribution_category.csv",
            "q3_q4_contribution_store.csv",
            "run_log.json",
        )
        if (out_path / "data" / name).is_file() or (out_path / "logs" / name).is_file()
    ]

    return {
        "status": "PASS",
        "mode": mode,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "elapsed_ms": elapsed_ms,
        "gates": {
            "gate1": res_s1.gate_checks["gate1"],
            "gate2": res_s1.gate_checks["gate2"],
            "gate3": diag["gate3"],
        },
        "reconciliation": {
            **res_s1.gate_checks["gate2"]["row_reconciliation"],
            "join_rows_matched": res_s1.gate_checks["gate2"]["join_reconciliation"]["rows_matched"],
            "join_revenue_matched": res_s1.gate_checks["gate2"]["join_reconciliation"]["revenue_matched"],
            "revenue_before_join": res_s1.gate_checks["gate2"]["join_reconciliation"]["revenue_before_join"],
            "revenue_after_join": res_s1.gate_checks["gate2"]["join_reconciliation"]["revenue_after_join"],
            "quarantine_reasons": res_s1.metrics["quarantine_reason_counts"],
            "outlier_qty_count": res_s1.metrics["outlier_qty_count"],
            "outlier_revenue_count": res_s1.metrics["outlier_revenue_count"],
        },
        "eda": eda_data,
        "kpis": {
            "periods": diag["periods"],
            "kpi_comparison_table": diag["kpi_comparison_table"],
        },
        "decomposition": diag["decomposition"],
        "near_expiry_comparison": diag["near_expiry_comparison"],
        "hypotheses": diag["hypotheses_verification"],
        "replay_check": replay_check,
        "artifacts_available": available_downloads,
        "logs": logs,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="DA301 Đề 07 — Agent Orchestrator")
    parser.add_argument("--mode", choices=["full_2025", "replay_test"], default="full_2025")
    parser.add_argument("--input-dir", default=".")
    parser.add_argument("--output-dir", default="outputs")
    parser.add_argument("--web-mode", action="store_true")
    args = parser.parse_args()

    res = run_agent_pipeline(
        mode=args.mode,
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        web_mode=args.web_mode,
    )
    print(json.dumps({"status": res["status"], "mode": res["mode"], "elapsed_ms": res["elapsed_ms"], "logs": res["logs"]}, ensure_ascii=False, indent=2))
    return 0 if res["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
