"""Kiểm chứng độc lập các KPI từ tệp clean.csv và targets.csv.

Script này KHÔNG import bất kỳ module nào trong src/ để đảm bảo tính độc lập tuyệt đối.
Chỉ sử dụng thư viện chuẩn Python (csv, json, decimal, pathlib).
"""

from __future__ import annotations

import csv
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

Q3_MONTHS = frozenset({"2025-07", "2025-08", "2025-09"})
Q4_MONTHS = frozenset({"2025-10", "2025-11", "2025-12"})


def round_vnd(val: Decimal) -> Decimal:
    return val.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def pct_str(num: Decimal, den: Decimal) -> str:
    if den == Decimal("0"):
        return "NA"
    return format(((num / den) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def dec_str(val: Decimal, places: int = 0) -> str:
    if places == 0:
        return str(int(val))
    q = Decimal("0." + "0" * (places - 1) + "1")
    return format(val.quantize(q, rounding=ROUND_HALF_UP), "f")


def run_independent_audit(
    clean_csv_path: str | Path = "outputs/data/clean.csv",
    targets_csv_path: str | Path = "targets.csv",
    diagnostics_json_path: str | Path = "outputs/data/kpi_diagnostics.json",
    audit_output_path: str | Path | None = "outputs/logs/independent_kpi_audit.json",
) -> dict[str, Any]:
    """Tính lại độc lập 6 KPI cho FY2025, Q3, Q4 từ dữ liệu gốc và đối chiếu từng chữ số."""
    clean_p = Path(clean_csv_path).resolve()
    targets_p = Path(targets_csv_path).resolve()
    diag_p = Path(diagnostics_json_path).resolve()

    # Đọc targets.csv cấp (month, store_id)
    targets_map: dict[tuple[str, str], Decimal] = {}
    with targets_p.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            targets_map[(row["month"].strip(), row["store_id"].strip().upper())] = Decimal(
                row["revenue_target"].strip()
            )

    # Khởi tạo bộ cộng độc lập cho FY, Q3, Q4
    periods = {
        "full_year_2025": {
            "rev": Decimal("0"),
            "cogs": Decimal("0"),
            "gp": Decimal("0"),
            "comp": 0,
            "near_comp": 0,
            "ms_keys": set(),
        },
        "q3_2025": {
            "rev": Decimal("0"),
            "cogs": Decimal("0"),
            "gp": Decimal("0"),
            "comp": 0,
            "near_comp": 0,
            "ms_keys": set(),
        },
        "q4_2025": {
            "rev": Decimal("0"),
            "cogs": Decimal("0"),
            "gp": Decimal("0"),
            "comp": 0,
            "near_comp": 0,
            "ms_keys": set(),
        },
    }

    with clean_p.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            st = row["status"].strip().upper()
            month = row["record_date"].strip()[:7]
            sid = row["store_id"].strip().upper()
            qty = Decimal(row["quantity"].strip())
            price = Decimal(row["unit_price"].strip())
            cost = Decimal(row["unit_cost"].strip())
            disc = Decimal(row["discount_rate"].strip())
            shelf = int(row["shelf_days_remaining"].strip())

            # Tự tính lại r, c, g từ trường gốc chứ không lấy sẵn cột revenue
            if st == "COMPLETED":
                r = round_vnd(qty * price * (Decimal("1") - disc))
                c = qty * cost
            else:
                r = Decimal("0")
                c = Decimal("0")
            g = r - c

            target_buckets = ["full_year_2025"]
            if month in Q3_MONTHS:
                target_buckets.append("q3_2025")
            elif month in Q4_MONTHS:
                target_buckets.append("q4_2025")

            for bk in target_buckets:
                b = periods[bk]
                b["rev"] += r
                b["cogs"] += c
                b["gp"] += g
                b["ms_keys"].add((month, sid))
                if st == "COMPLETED":
                    b["comp"] += 1
                    if shelf <= 3:
                        b["near_comp"] += 1

    independent_kpis: dict[str, dict[str, str]] = {}
    for p_name, b in periods.items():
        tgt_sum = sum((targets_map[k] for k in b["ms_keys"] if k in targets_map), Decimal("0"))
        independent_kpis[p_name] = {
            "revenue": dec_str(b["rev"], 0),
            "gross_profit": dec_str(b["gp"], 0),
            "gross_margin_pct": pct_str(b["gp"], b["rev"]),
            "aov": dec_str(b["rev"] / Decimal(b["comp"]), 2) if b["comp"] > 0 else "NA",
            "target_achievement_pct": pct_str(b["rev"], tgt_sum),
            "near_expiry_share_pct": pct_str(Decimal(b["near_comp"]), Decimal(b["comp"])),
        }

    # Đối chiếu với kết quả của Task 4
    diag = json.loads(diag_p.read_text(encoding="utf-8"))
    comparisons: list[dict[str, Any]] = []
    all_matched = True

    for p_name in ("full_year_2025", "q3_2025", "q4_2025"):
        expected_p = diag["periods"][p_name]
        actual_p = independent_kpis[p_name]
        for kpi_key in (
            "revenue",
            "gross_profit",
            "gross_margin_pct",
            "aov",
            "target_achievement_pct",
            "near_expiry_share_pct",
        ):
            v_task4 = str(expected_p[kpi_key])
            v_indep = str(actual_p[kpi_key])
            matched = v_task4 == v_indep
            if not matched:
                all_matched = False
            comparisons.append(
                {
                    "period": p_name,
                    "kpi": kpi_key,
                    "task4_value": v_task4,
                    "independent_value": v_indep,
                    "matched": matched,
                }
            )

    audit_result = {
        "status": "PASS" if all_matched else "FAIL",
        "checked_kpis_count": len(comparisons),
        "all_matched_exact": all_matched,
        "independent_kpis": independent_kpis,
        "comparisons": comparisons,
    }

    if audit_output_path is not None:
        out_p = Path(audit_output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(audit_result, ensure_ascii=False, indent=2), encoding="utf-8")

    return audit_result


def main() -> int:
    res = run_independent_audit()
    print(f"=== KIEM CHUNG DOC LAP KPI: {res['status']} ({res['checked_kpis_count']} phep doi chieu) ===")
    for c in res["comparisons"]:
        if c["period"] == "full_year_2025":
            print(
                f"  [FY2025] {c['kpi']}: Task4={c['task4_value']} | Indep={c['independent_value']} | match={c['matched']}"
            )
    return 0 if res["all_matched_exact"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
