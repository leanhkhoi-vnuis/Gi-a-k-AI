"""Skill 01: Chuẩn bị, làm sạch, khử trùng, cách ly, nối bảng và đối soát dữ liệu.

Tuân thủ tuyệt đối quy tắc trong DATA_DICTIONARY và skills/skill_01_data_prep.md:
- Đọc toàn bộ dữ liệu gốc bằng thư viện chuẩn csv (utf-8-sig), KHÔNG sửa tệp gốc.
- Tính toán tài chính bằng Decimal + ROUND_HALF_UP.
- Áp dụng Gate 1 (Schema Check) và Gate 2 (Deduplication & Reconciliation Check);
  nếu Gate thất bại, dừng ngay và bảo toàn nguyên vẹn kết quả hợp lệ trước đó.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import tempfile
import time
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

REQUIRED_TRANSACTION_COLUMNS: tuple[str, ...] = (
    "record_id",
    "record_date",
    "store_id",
    "product_id",
    "customer_id",
    "channel",
    "quantity",
    "unit_price",
    "unit_cost",
    "discount_rate",
    "status",
    "shelf_days_remaining",
)

VALID_CHANNELS: frozenset[str] = frozenset({"STORE", "APP", "PHONE"})
VALID_STATUSES: frozenset[str] = frozenset({"COMPLETED", "CANCELLED", "RETURNED"})

DEFAULT_SOURCES: tuple[str, ...] = ("source_A.csv", "source_B.csv")

FILE_ALIASES: dict[str, tuple[str, ...]] = {
    "units.csv": ("units.csv",),
    "items.csv": ("items.csv",),
    "parties.csv": ("parties.csv",),
    "targets.csv": ("targets.csv",),
    "context.csv": ("context.csv", "context - context.csv"),
    "events.csv": ("events.csv", "events - events.csv"),
    "schema_mapping.json": ("schema_mapping.json",),
    "manifest.json": ("manifest.json",),
    "source_A.csv": ("source_A.csv",),
    "source_B.csv": ("source_B.csv",),
    "replay_batch.csv": ("replay_batch.csv",),
}


@dataclass
class SkillResult:
    """Kết quả chuẩn hóa trả về cho Agent Orchestrator hoặc CLI."""

    status: str  # "PASS" hoặc "STOP"
    gate_checks: dict[str, Any] = field(default_factory=dict)
    artifacts: dict[str, str] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    logs: list[str] = field(default_factory=list)


def resolve_input_file(input_dir: Path, logical_name: str) -> Path:
    """Tìm tệp đầu vào hỗ trợ tên chuẩn (Du_lieu/De_07) và tên biến thể trong workspace."""
    candidates = FILE_ALIASES.get(logical_name, (logical_name,))
    for candidate in candidates:
        p = input_dir / candidate
        if p.is_file():
            return p
    raise FileNotFoundError(
        f"Không tìm thấy tệp '{logical_name}' trong '{input_dir}' (đã thử: {candidates})."
    )


def compute_sha256(path: Path) -> str:
    """Tính mã băm SHA-256 của một tệp."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_valid_date(raw_value: str) -> str | None:
    """Chỉ chấp nhận YYYY-MM-DD hoặc DD/MM/YYYY hợp lệ theo lịch; trả về YYYY-MM-DD."""
    s = raw_value.strip()
    if len(s) != 10:
        return None
    if s[4] == "-" and s[7] == "-":
        fmt = "%Y-%m-%d"
    elif s[2] == "/" and s[5] == "/":
        fmt = "%d/%m/%Y"
    else:
        return None
    try:
        dt = datetime.strptime(s, fmt)
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return None


def parse_decimal_clean(raw_value: str) -> Decimal | None:
    """Loại bỏ dấu phẩy hàng nghìn và chuyển thành Decimal hữu hạn."""
    s = raw_value.strip().replace(",", "")
    if not s:
        return None
    try:
        d = Decimal(s)
        if not d.is_finite():
            return None
        return d
    except InvalidOperation:
        return None


def is_exact_integer_decimal(d: Decimal) -> bool:
    """Kiểm tra Decimal có phải số nguyên chính xác hay không."""
    return d == d.to_integral_value()


def round_half_up_vnd(val: Decimal) -> Decimal:
    """Làm tròn đến VNĐ gần nhất theo quy ước ROUND_HALF_UP (0.5 -> làm tròn lên)."""
    return val.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def format_decimal(val: Decimal) -> str:
    """Định dạng Decimal gọn gàng, không sinh ký hiệu khoa học."""
    if val == val.to_integral_value():
        return str(int(val))
    normalized = val.normalize()
    return format(normalized, "f")


def load_lookup_table(
    path: Path,
    key_columns: tuple[str, ...],
    uppercase_keys: bool = True,
) -> tuple[dict[tuple[str, ...], dict[str, str]], list[str]]:
    """Đọc bảng danh mục bằng csv và kiểm tra tính duy nhất của khóa chính."""
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            return {}, [f"Tệp '{path.name}' không có dòng tiêu đề."]
        missing = [c for c in key_columns if c not in reader.fieldnames]
        if missing:
            return {}, [f"Tệp '{path.name}' thiếu cột khóa: {missing}."]
        table: dict[tuple[str, ...], dict[str, str]] = {}
        dup_keys: list[tuple[str, ...]] = []
        for row in reader:
            cleaned = {k: (v.strip() if v is not None else "") for k, v in row.items()}
            key = tuple(
                cleaned[c].upper() if uppercase_keys else cleaned[c] for c in key_columns
            )
            if any(part == "" for part in key):
                return {}, [f"Tệp '{path.name}' có khóa chính bị rỗng: {key}."]
            if key in table:
                dup_keys.append(key)
            else:
                table[key] = cleaned
        if dup_keys:
            return {}, [
                f"Tệp '{path.name}' có {len(dup_keys)} khóa chính bị trùng (VD: {dup_keys[:3]})."
            ]
        return table, []


def aggregate_events(events_path: Path) -> tuple[dict[str, tuple[int, str]], dict[str, Any], list[str]]:
    """Kiểm tra khóa event_id duy nhất và tổng hợp events theo record_id trước khi nối."""
    seen_event_ids: set[str] = set()
    dup_event_ids: list[str] = []
    scores_by_record: dict[str, list[Decimal]] = defaultdict(list)
    total_events = 0
    invalid_scores = 0

    with events_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required_ev_cols = ("event_id", "record_id", "event_type", "event_date", "event_score")
        if reader.fieldnames is None:
            return {}, {}, [f"Tệp '{events_path.name}' rỗng hoặc thiếu header."]
        missing = [c for c in required_ev_cols if c not in reader.fieldnames]
        if missing:
            return {}, {}, [f"Tệp '{events_path.name}' thiếu cột: {missing}."]

        for row in reader:
            total_events += 1
            eid = (row.get("event_id") or "").strip().upper()
            rid = (row.get("record_id") or "").strip().upper()
            score_dec = parse_decimal_clean(row.get("event_score") or "")
            if not eid:
                return {}, {}, [f"Tệp '{events_path.name}' có event_id rỗng ở dòng {total_events}."]
            if eid in seen_event_ids:
                dup_event_ids.append(eid)
            seen_event_ids.add(eid)
            if rid and score_dec is not None:
                scores_by_record[rid].append(score_dec)
            elif rid:
                invalid_scores += 1

    if dup_event_ids:
        return {}, {}, [
            f"Tệp '{events_path.name}' có {len(dup_event_ids)} event_id trùng (VD: {dup_event_ids[:3]})."
        ]

    agg: dict[str, tuple[int, str]] = {}
    for rid, scores in scores_by_record.items():
        cnt = len(scores)
        mean_val = sum(scores, Decimal("0")) / Decimal(cnt)
        # Giữ độ chính xác gọn gàng (tối đa 4 chữ số thập phân khi cần)
        mean_str = format_decimal(mean_val.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))
        agg[rid] = (cnt, mean_str)

    stats = {
        "total_event_rows": total_events,
        "distinct_event_ids": len(seen_event_ids),
        "distinct_records_with_events": len(agg),
        "invalid_score_rows": invalid_scores,
    }
    return agg, stats, []


def canonical_business_signature(norm_row: dict[str, str]) -> tuple[str, ...]:
    """Tạo chữ ký nội dung nghiệp vụ sau chuẩn hóa cơ bản để phát hiện trùng mã khác nội dung."""
    sig_date = parse_valid_date(norm_row["record_date"]) or norm_row["record_date"].strip()
    sig_fields: list[str] = [
        norm_row["record_id"],
        sig_date,
        norm_row["store_id"],
        norm_row["product_id"],
        norm_row["customer_id"],
        norm_row["channel"],
        norm_row["status"],
    ]
    for num_col in ("quantity", "unit_price", "unit_cost", "discount_rate", "shelf_days_remaining"):
        d = parse_decimal_clean(norm_row[num_col])
        sig_fields.append(format_decimal(d) if d is not None else norm_row[num_col].strip())
    return tuple(sig_fields)


def compute_iqr_upper_bound(values: list[Decimal]) -> Decimal | None:
    """Tính ngưỡng trên ngoại lai Tukey (P75 + 1.5 * IQR) bằng nội suy tuyến tính."""
    if len(values) < 4:
        return None
    s = sorted(values)
    n = len(s)

    def percentile(p: Decimal) -> Decimal:
        pos = p * Decimal(n - 1)
        lo = int(pos)
        hi = min(lo + 1, n - 1)
        frac = pos - Decimal(lo)
        return s[lo] + frac * (s[hi] - s[lo])

    p25 = percentile(Decimal("0.25"))
    p75 = percentile(Decimal("0.75"))
    iqr = p75 - p25
    return p75 + Decimal("1.5") * iqr


def check_manifest(input_dir: Path) -> list[dict[str, Any]]:
    """Đối chiếu tệp thực tế với manifest.json (ghi nhận cảnh báo nếu sai tên biến thể/bytes)."""
    manifest_path = input_dir / "manifest.json"
    if not manifest_path.is_file():
        return []
    with manifest_path.open("r", encoding="utf-8-sig") as f:
        entries = json.load(f)
    results: list[dict[str, Any]] = []
    for entry in entries:
        logical = entry["file"]
        try:
            actual_path = resolve_input_file(input_dir, logical)
            actual_bytes = actual_path.stat().st_size
            actual_sha = compute_sha256(actual_path)
            with actual_path.open("r", encoding="utf-8-sig", newline="") as cf:
                r = csv.reader(cf)
                next(r, None)
                actual_rows = sum(1 for _ in r)
            results.append(
                {
                    "logical_file": logical,
                    "actual_file": actual_path.name,
                    "expected_rows": entry["rows"],
                    "actual_rows": actual_rows,
                    "rows_match": actual_rows == entry["rows"],
                    "bytes_match": actual_bytes == entry["bytes"],
                    "sha256_match": actual_sha == entry["sha256"],
                }
            )
        except FileNotFoundError:
            results.append(
                {
                    "logical_file": logical,
                    "actual_file": None,
                    "expected_rows": entry["rows"],
                    "actual_rows": None,
                    "rows_match": False,
                    "bytes_match": False,
                    "sha256_match": False,
                }
            )
    return results


def write_csv_atomic(dest_path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    """Ghi CSV UTF-8 BOM bằng file tạm rồi thay thế an toàn."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8-sig",
        newline="",
        dir=str(dest_path.parent),
        delete=False,
        suffix=".tmp",
    ) as tf:
        tmp_path = Path(tf.name)
        writer = csv.DictWriter(tf, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    shutil.move(str(tmp_path), str(dest_path))


def write_text_atomic(dest_path: Path, content: str) -> None:
    """Ghi tệp văn bản UTF-8 bằng file tạm rồi thay thế an toàn."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=str(dest_path.parent),
        delete=False,
        suffix=".tmp",
    ) as tf:
        tmp_path = Path(tf.name)
        tf.write(content)
    shutil.move(str(tmp_path), str(dest_path))


def run_data_prep(
    input_dir: str | Path = ".",
    output_dir: str | Path = "outputs",
    sources: list[str] | tuple[str, ...] = DEFAULT_SOURCES,
    write_outputs: bool = True,
) -> SkillResult:
    """Thực thi toàn bộ Skill 01 từ Gate 1 -> Chuẩn hóa/Khử trùng/Cách ly -> Gate 2 -> Nối bảng."""
    t_start = time.perf_counter()
    in_path = Path(input_dir).resolve()
    out_path = Path(output_dir).resolve()
    logs: list[str] = []

    def stop_result(gate_name: str, errors: list[str], gate_payload: dict[str, Any]) -> SkillResult:
        logs.extend(errors)
        elapsed_ms = round((time.perf_counter() - t_start) * 1000, 2)
        run_log = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "STOP",
            "failed_gate": gate_name,
            "elapsed_ms": elapsed_ms,
            "errors": errors,
            "gate_checks": gate_payload,
            "note": "Dữ liệu đầu vào và các kết quả hợp lệ trước đó được giữ nguyên.",
        }
        if write_outputs:
            write_text_atomic(
                out_path / "logs" / "run_log.json",
                json.dumps(run_log, ensure_ascii=False, indent=2),
            )
        return SkillResult(
            status="STOP",
            gate_checks=gate_payload,
            artifacts={},
            metrics={"elapsed_ms": elapsed_ms},
            logs=logs,
        )

    # =========================================================================
    # GATE 1: SCHEMA, LOOKUP UNIQUENESS & MANIFEST CHECK
    # =========================================================================
    gate1_errors: list[str] = []
    try:
        mapping_path = resolve_input_file(in_path, "schema_mapping.json")
        with mapping_path.open("r", encoding="utf-8-sig") as f:
            schema_mapping: dict[str, dict[str, str]] = json.load(f)
    except Exception as exc:
        return stop_result("Gate 1", [f"Lỗi đọc schema_mapping.json: {exc}"], {"gate1": "FAIL"})

    manifest_report = check_manifest(in_path)

    # Kiểm tra các bảng danh mục & bổ sung
    lookup_errors: list[str] = []
    units_map: dict[tuple[str, ...], dict[str, str]] = {}
    items_map: dict[tuple[str, ...], dict[str, str]] = {}
    parties_map: dict[tuple[str, ...], dict[str, str]] = {}
    targets_map: dict[tuple[str, ...], dict[str, str]] = {}
    context_map: dict[tuple[str, ...], dict[str, str]] = {}
    events_agg: dict[str, tuple[int, str]] = {}
    events_stats: dict[str, Any] = {}

    for logical, key_cols, target_ref in (
        ("units.csv", ("store_id",), "units"),
        ("items.csv", ("product_id",), "items"),
        ("parties.csv", ("customer_id",), "parties"),
        ("targets.csv", ("month", "store_id"), "targets"),
        ("context.csv", ("month", "store_id"), "context"),
    ):
        try:
            p = resolve_input_file(in_path, logical)
            loaded, errs = load_lookup_table(p, key_cols)
            lookup_errors.extend(errs)
            if target_ref == "units":
                units_map = loaded
            elif target_ref == "items":
                items_map = loaded
            elif target_ref == "parties":
                parties_map = loaded
            elif target_ref == "targets":
                targets_map = loaded
            elif target_ref == "context":
                context_map = loaded
        except FileNotFoundError as exc:
            lookup_errors.append(str(exc))

    try:
        events_path = resolve_input_file(in_path, "events.csv")
        events_agg, events_stats, ev_errs = aggregate_events(events_path)
        lookup_errors.extend(ev_errs)
    except FileNotFoundError as exc:
        lookup_errors.append(str(exc))

    if lookup_errors:
        gate1_errors.extend(lookup_errors)

    # Đọc & kiểm tra schema từng tệp nguồn giao dịch
    raw_records: list[dict[str, Any]] = []
    source_row_counts: dict[str, int] = {}
    source_schema_checks: dict[str, Any] = {}

    for src_spec in sources:
        src_p = Path(src_spec)
        if not src_p.is_file():
            try:
                src_p = resolve_input_file(in_path, src_spec)
            except FileNotFoundError as exc:
                gate1_errors.append(str(exc))
                continue

        src_name = src_p.name
        col_map = schema_mapping.get(src_name)
        if col_map is None:
            # Mặc định dùng ánh xạ 1-1 cho tệp theo chuẩn cột source_A (như replay_batch.csv)
            col_map = {c: c for c in REQUIRED_TRANSACTION_COLUMNS}

        with src_p.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None:
                gate1_errors.append(f"Tệp '{src_name}' không có tiêu đề cột.")
                continue
            mapped_present = {col_map.get(col, col) for col in reader.fieldnames}
            missing_cols = [c for c in REQUIRED_TRANSACTION_COLUMNS if c not in mapped_present]
            source_schema_checks[src_name] = {
                "raw_columns": list(reader.fieldnames),
                "missing_required_columns": missing_cols,
                "status": "FAIL" if missing_cols else "PASS",
            }
            if missing_cols:
                gate1_errors.append(
                    f"Gate 1 STOP: Tệp '{src_name}' thiếu cột bắt buộc: {missing_cols}."
                )
                continue

            row_num = 0
            for raw_row in reader:
                row_num += 1
                mapped_row: dict[str, str] = {}
                for orig_col, val in raw_row.items():
                    std_col = col_map.get(orig_col, orig_col)
                    if std_col in REQUIRED_TRANSACTION_COLUMNS:
                        mapped_row[std_col] = val if val is not None else ""
                raw_records.append(
                    {
                        "source_file": src_name,
                        "source_row": row_num,
                        "data": mapped_row,
                    }
                )
            source_row_counts[src_name] = row_num

    gate1_payload = {
        "status": "FAIL" if gate1_errors else "PASS",
        "sources": source_schema_checks,
        "manifest_comparison": manifest_report,
        "lookup_counts": {
            "units": len(units_map),
            "items": len(items_map),
            "parties": len(parties_map),
            "targets": len(targets_map),
            "context": len(context_map),
            "events_distinct_records": len(events_agg),
        },
    }

    if gate1_errors:
        return stop_result("Gate 1", gate1_errors, {"gate1": gate1_payload})

    # =========================================================================
    # BƯỚC 2: CHUẨN HÓA & KHỬ TRÙNG THEO record_id
    # =========================================================================
    total_raw_rows = len(raw_records)
    by_record_id: dict[str, list[dict[str, Any]]] = defaultdict(list)
    empty_id_records: list[dict[str, Any]] = []

    for rec in raw_records:
        d = rec["data"]
        norm = {
            "record_id": d["record_id"].strip().upper(),
            "record_date": d["record_date"].strip(),
            "store_id": d["store_id"].strip().upper(),
            "product_id": d["product_id"].strip().upper(),
            "customer_id": d["customer_id"].strip().upper(),
            "channel": d["channel"].strip().upper(),
            "quantity": d["quantity"].strip(),
            "unit_price": d["unit_price"].strip(),
            "unit_cost": d["unit_cost"].strip(),
            "discount_rate": d["discount_rate"].strip(),
            "status": d["status"].strip().upper(),
            "shelf_days_remaining": d["shelf_days_remaining"].strip(),
        }
        item = {
            "source_file": rec["source_file"],
            "source_row": rec["source_row"],
            "norm": norm,
        }
        if norm["record_id"] == "":
            empty_id_records.append(item)
        else:
            by_record_id[norm["record_id"]].append(item)

    deduped_candidates: list[dict[str, Any]] = list(empty_id_records)
    duplicate_rows: list[dict[str, Any]] = []
    conflicting_dup_ids: list[dict[str, Any]] = []

    for rid, group in by_record_id.items():
        deduped_candidates.append(group[0])
        if len(group) > 1:
            base_sig = canonical_business_signature(group[0]["norm"])
            for dup_item in group[1:]:
                dup_sig = canonical_business_signature(dup_item["norm"])
                if dup_sig != base_sig:
                    conflicting_dup_ids.append(
                        {
                            "record_id": rid,
                            "first": {
                                "source_file": group[0]["source_file"],
                                "source_row": group[0]["source_row"],
                            },
                            "conflict": {
                                "source_file": dup_item["source_file"],
                                "source_row": dup_item["source_row"],
                            },
                        }
                    )
                else:
                    row_out = dict(dup_item["norm"])
                    row_out["source_file"] = dup_item["source_file"]
                    row_out["source_row"] = dup_item["source_row"]
                    row_out["reason"] = (
                        f"duplicate_record_id_equivalent (first at {group[0]['source_file']}:row {group[0]['source_row']})"
                    )
                    duplicate_rows.append(row_out)

    if conflicting_dup_ids:
        gate2_conflict_payload = {
            "gate1": gate1_payload,
            "gate2": {
                "status": "FAIL",
                "conflicting_duplicate_count": len(conflicting_dup_ids),
                "conflicts_sample": conflicting_dup_ids[:10],
            },
        }
        return stop_result(
            "Gate 2",
            [
                f"Gate 2 STOP: Phát hiện {len(conflicting_dup_ids)} cặp trùng record_id nhưng khác nội dung nghiệp vụ."
            ],
            gate2_conflict_payload,
        )

    # =========================================================================
    # BƯỚC 3: CÁCH LY LỖI & TÍNH TRƯỜNG TÀI CHÍNH CHUẨN
    # =========================================================================
    valid_store_keys = set(units_map.keys())
    valid_product_keys = set(items_map.keys())
    valid_customer_keys = set(parties_map.keys())

    clean_rows: list[dict[str, Any]] = []
    quarantine_rows: list[dict[str, Any]] = []
    reason_counts: Counter[str] = Counter()

    for item in deduped_candidates:
        n = item["norm"]
        reasons: list[str] = []

        if not n["record_id"]:
            reasons.append("missing_record_id")

        parsed_date = parse_valid_date(n["record_date"])
        if parsed_date is None:
            reasons.append("invalid_record_date")

        if not n["store_id"]:
            reasons.append("missing_store_id")
        elif (n["store_id"],) not in valid_store_keys:
            reasons.append("invalid_store_id_fk")

        if not n["product_id"]:
            reasons.append("missing_product_id")
        elif (n["product_id"],) not in valid_product_keys:
            reasons.append("invalid_product_id_fk")

        if not n["customer_id"]:
            reasons.append("missing_customer_id")
        elif (n["customer_id"],) not in valid_customer_keys:
            reasons.append("invalid_customer_id_fk")

        if not n["channel"]:
            reasons.append("missing_channel")
        elif n["channel"] not in VALID_CHANNELS:
            reasons.append("invalid_channel")

        if not n["status"]:
            reasons.append("missing_status")
        elif n["status"] not in VALID_STATUSES:
            reasons.append("invalid_status")

        qty_dec = parse_decimal_clean(n["quantity"])
        if qty_dec is None:
            reasons.append("unparseable_quantity")
        elif not is_exact_integer_decimal(qty_dec) or qty_dec <= Decimal("0"):
            reasons.append("invalid_quantity_le_0_or_non_int")

        price_dec = parse_decimal_clean(n["unit_price"])
        if price_dec is None:
            reasons.append("unparseable_unit_price")
        elif price_dec < Decimal("0"):
            reasons.append("negative_unit_price")

        cost_dec = parse_decimal_clean(n["unit_cost"])
        if cost_dec is None:
            reasons.append("unparseable_unit_cost")
        elif cost_dec < Decimal("0"):
            reasons.append("negative_unit_cost")

        disc_dec = parse_decimal_clean(n["discount_rate"])
        if disc_dec is None:
            reasons.append("unparseable_discount_rate")
        elif disc_dec < Decimal("0") or disc_dec > Decimal("1"):
            reasons.append("discount_rate_out_of_range")

        shelf_dec = parse_decimal_clean(n["shelf_days_remaining"])
        if shelf_dec is None:
            reasons.append("unparseable_shelf_days_remaining")
        elif not is_exact_integer_decimal(shelf_dec) or shelf_dec < Decimal("0"):
            reasons.append("invalid_shelf_days_remaining")

        if reasons:
            for rsn in reasons:
                reason_counts[rsn] += 1
            q_out = dict(n)
            q_out["source_file"] = item["source_file"]
            q_out["source_row"] = item["source_row"]
            q_out["reason"] = "; ".join(reasons)
            quarantine_rows.append(q_out)
            continue

        # Hợp lệ: tính trường tài chính bằng Decimal + ROUND_HALF_UP
        assert parsed_date is not None
        assert qty_dec is not None and price_dec is not None and cost_dec is not None
        assert disc_dec is not None and shelf_dec is not None

        if n["status"] == "COMPLETED":
            raw_rev = qty_dec * price_dec * (Decimal("1") - disc_dec)
            rev_dec = round_half_up_vnd(raw_rev)
            cogs_dec = qty_dec * cost_dec
        else:
            rev_dec = Decimal("0")
            cogs_dec = Decimal("0")

        gp_dec = rev_dec - cogs_dec
        gm_str = ""
        if rev_dec > Decimal("0"):
            gm_dec = gp_dec / rev_dec
            gm_str = format_decimal(gm_dec.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP))

        clean_rows.append(
            {
                "record_id": n["record_id"],
                "record_date": parsed_date,
                "month": parsed_date[:7],
                "store_id": n["store_id"],
                "product_id": n["product_id"],
                "customer_id": n["customer_id"],
                "channel": n["channel"],
                "quantity": int(qty_dec),
                "unit_price": format_decimal(price_dec),
                "unit_cost": format_decimal(cost_dec),
                "discount_rate": format_decimal(disc_dec),
                "status": n["status"],
                "shelf_days_remaining": int(shelf_dec),
                "revenue": rev_dec,
                "cogs": cogs_dec,
                "gross_profit": gp_dec,
                "gross_margin": gm_str,
                "source_file": item["source_file"],
                "source_row": item["source_row"],
            }
        )

    # Đánh dấu cờ ngoại lai hợp lệ (không xóa)
    qty_values = [Decimal(r["quantity"]) for r in clean_rows]
    completed_rev_values = [r["revenue"] for r in clean_rows if r["status"] == "COMPLETED"]
    qty_iqr_upper = compute_iqr_upper_bound(qty_values)
    rev_iqr_upper = compute_iqr_upper_bound(completed_rev_values)

    outlier_qty_count = 0
    outlier_rev_count = 0
    for r in clean_rows:
        is_out_qty = qty_iqr_upper is not None and Decimal(r["quantity"]) > qty_iqr_upper
        is_out_rev = (
            r["status"] == "COMPLETED"
            and rev_iqr_upper is not None
            and r["revenue"] > rev_iqr_upper
        )
        if is_out_qty:
            outlier_qty_count += 1
        if is_out_rev:
            outlier_rev_count += 1
        r["is_outlier_qty"] = "1" if is_out_qty else "0"
        r["is_outlier_revenue"] = "1" if is_out_rev else "0"

    # =========================================================================
    # BƯỚC 4: HỢP NHẤT DANH MỤC & EVENTS, ĐỐI SOÁT GATE 2
    # =========================================================================
    clean_count = len(clean_rows)
    quarantine_count = len(quarantine_rows)
    duplicate_count = len(duplicate_rows)
    reconciliation_ok = total_raw_rows == (clean_count + quarantine_count + duplicate_count)

    clean_total_revenue = sum((r["revenue"] for r in clean_rows), Decimal("0"))
    clean_total_cogs = sum((r["cogs"] for r in clean_rows), Decimal("0"))
    clean_total_gp = sum((r["gross_profit"] for r in clean_rows), Decimal("0"))

    enriched_rows: list[dict[str, Any]] = []
    for r in clean_rows:
        unit_info = units_map[(r["store_id"],)]
        item_info = items_map[(r["product_id"],)]
        party_info = parties_map[(r["customer_id"],)]
        ev_cnt, ev_mean = events_agg.get(r["record_id"], (0, ""))

        enriched_rows.append(
            {
                "record_id": r["record_id"],
                "record_date": r["record_date"],
                "month": r["month"],
                "store_id": r["store_id"],
                "unit_name": unit_info["unit_name"],
                "region": unit_info["region"],
                "product_id": r["product_id"],
                "item_name": item_info["item_name"],
                "category": item_info["category"],
                "standard_price": item_info["standard_price"],
                "customer_id": r["customer_id"],
                "segment": party_info["segment"],
                "channel": r["channel"],
                "quantity": r["quantity"],
                "unit_price": r["unit_price"],
                "unit_cost": r["unit_cost"],
                "discount_rate": r["discount_rate"],
                "status": r["status"],
                "shelf_days_remaining": r["shelf_days_remaining"],
                "revenue": format_decimal(r["revenue"]),
                "cogs": format_decimal(r["cogs"]),
                "gross_profit": format_decimal(r["gross_profit"]),
                "gross_margin": r["gross_margin"],
                "event_count": ev_cnt,
                "event_score_mean": ev_mean,
                "is_outlier_qty": r["is_outlier_qty"],
                "is_outlier_revenue": r["is_outlier_revenue"],
                "source_file": r["source_file"],
                "source_row": r["source_row"],
            }
        )

    enriched_count = len(enriched_rows)
    enriched_total_revenue = sum((Decimal(r["revenue"]) for r in enriched_rows), Decimal("0"))
    join_row_ok = enriched_count == clean_count
    join_rev_ok = enriched_total_revenue == clean_total_revenue

    # =========================================================================
    # BƯỚC 5: TỔNG HỢP CẤP (month, store_id) TRƯỚC KHI NỐI targets & context
    # =========================================================================
    ms_agg: dict[tuple[str, str], dict[str, Any]] = {}
    for r in enriched_rows:
        key = (r["month"], r["store_id"])
        if key not in ms_agg:
            ms_agg[key] = {
                "month": r["month"],
                "store_id": r["store_id"],
                "unit_name": r["unit_name"],
                "region": r["region"],
                "total_transactions": 0,
                "completed_transactions": 0,
                "cancelled_transactions": 0,
                "returned_transactions": 0,
                "near_expiry_completed_transactions": 0,
                "revenue": Decimal("0"),
                "cogs": Decimal("0"),
                "gross_profit": Decimal("0"),
            }
        b = ms_agg[key]
        b["total_transactions"] += 1
        st = r["status"]
        if st == "COMPLETED":
            b["completed_transactions"] += 1
            if int(r["shelf_days_remaining"]) <= 3:
                b["near_expiry_completed_transactions"] += 1
        elif st == "CANCELLED":
            b["cancelled_transactions"] += 1
        elif st == "RETURNED":
            b["returned_transactions"] += 1
        b["revenue"] += Decimal(r["revenue"])
        b["cogs"] += Decimal(r["cogs"])
        b["gross_profit"] += Decimal(r["gross_profit"])

    monthly_store_rows: list[dict[str, Any]] = []
    matched_target_sum = Decimal("0")
    for key in sorted(ms_agg.keys()):
        b = ms_agg[key]
        rev = b["revenue"]
        gp = b["gross_profit"]
        comp = b["completed_transactions"]
        near_exp = b["near_expiry_completed_transactions"]

        gm_str = (
            format_decimal((gp / rev).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP))
            if rev > Decimal("0")
            else ""
        )
        aov_str = (
            format_decimal((rev / Decimal(comp)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
            if comp > 0
            else ""
        )
        near_share_str = (
            format_decimal(
                (Decimal(near_exp) / Decimal(comp)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
            )
            if comp > 0
            else ""
        )

        tgt_row = targets_map.get(key)
        ctx_row = context_map.get(key)

        tgt_str = ""
        ach_str = ""
        if tgt_row is not None:
            tgt_dec = parse_decimal_clean(tgt_row["revenue_target"])
            if tgt_dec is not None:
                tgt_str = format_decimal(tgt_dec)
                matched_target_sum += tgt_dec
                if tgt_dec > Decimal("0"):
                    ach_str = format_decimal(
                        (rev / tgt_dec).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
                    )

        promo_str = ctx_row["promo_index"] if ctx_row is not None else ""
        op_days_str = ctx_row["operating_days"] if ctx_row is not None else ""

        monthly_store_rows.append(
            {
                "month": b["month"],
                "store_id": b["store_id"],
                "unit_name": b["unit_name"],
                "region": b["region"],
                "total_transactions": b["total_transactions"],
                "completed_transactions": comp,
                "cancelled_transactions": b["cancelled_transactions"],
                "returned_transactions": b["returned_transactions"],
                "near_expiry_completed_transactions": near_exp,
                "revenue": format_decimal(rev),
                "cogs": format_decimal(b["cogs"]),
                "gross_profit": format_decimal(gp),
                "gross_margin": gm_str,
                "aov": aov_str,
                "near_expiry_share": near_share_str,
                "revenue_target": tgt_str,
                "target_achievement_rate": ach_str,
                "promo_index": promo_str,
                "operating_days": op_days_str,
            }
        )

    ms_total_tx = sum(r["total_transactions"] for r in monthly_store_rows)
    ms_total_rev = sum((Decimal(r["revenue"]) for r in monthly_store_rows), Decimal("0"))
    ms_target_sum = sum(
        (Decimal(r["revenue_target"]) for r in monthly_store_rows if r["revenue_target"] != ""),
        Decimal("0"),
    )
    ms_reconcile_ok = (
        ms_total_tx == clean_count
        and ms_total_rev == clean_total_revenue
        and ms_target_sum == matched_target_sum
    )

    gate2_pass = reconciliation_ok and join_row_ok and join_rev_ok and ms_reconcile_ok
    gate2_payload = {
        "status": "PASS" if gate2_pass else "FAIL",
        "row_reconciliation": {
            "raw_rows": total_raw_rows,
            "clean_rows": clean_count,
            "quarantine_rows": quarantine_count,
            "duplicate_rows": duplicate_count,
            "sum_parts": clean_count + quarantine_count + duplicate_count,
            "matched": reconciliation_ok,
        },
        "join_reconciliation": {
            "clean_rows": clean_count,
            "enriched_rows": enriched_count,
            "rows_matched": join_row_ok,
            "revenue_before_join": format_decimal(clean_total_revenue),
            "revenue_after_join": format_decimal(enriched_total_revenue),
            "revenue_matched": join_rev_ok,
        },
        "monthly_store_reconciliation": {
            "monthly_store_groups": len(monthly_store_rows),
            "total_transactions": ms_total_tx,
            "total_revenue": format_decimal(ms_total_rev),
            "sum_revenue_target": format_decimal(ms_target_sum),
            "expected_matched_target": format_decimal(matched_target_sum),
            "matched": ms_reconcile_ok,
        },
    }

    if not gate2_pass:
        return stop_result(
            "Gate 2",
            ["Gate 2 STOP: Sai lệch đối soát số dòng hoặc tổng doanh thu sau phép nối."],
            {"gate1": gate1_payload, "gate2": gate2_payload},
        )

    # =========================================================================
    # BƯỚC 6: XUẤT DỮ LIỆU SẠCH, CÁCH LY, BẢN DƯ, BÁO CÁO & NHẬT KÝ
    # =========================================================================
    clean_export_rows = [
        {
            "record_id": r["record_id"],
            "record_date": r["record_date"],
            "month": r["month"],
            "store_id": r["store_id"],
            "product_id": r["product_id"],
            "customer_id": r["customer_id"],
            "channel": r["channel"],
            "quantity": r["quantity"],
            "unit_price": r["unit_price"],
            "unit_cost": r["unit_cost"],
            "discount_rate": r["discount_rate"],
            "status": r["status"],
            "shelf_days_remaining": r["shelf_days_remaining"],
            "revenue": format_decimal(r["revenue"]),
            "cogs": format_decimal(r["cogs"]),
            "gross_profit": format_decimal(r["gross_profit"]),
            "gross_margin": r["gross_margin"],
            "is_outlier_qty": r["is_outlier_qty"],
            "is_outlier_revenue": r["is_outlier_revenue"],
            "source_file": r["source_file"],
            "source_row": r["source_row"],
        }
        for r in clean_rows
    ]

    clean_fields = list(clean_export_rows[0].keys()) if clean_export_rows else list(REQUIRED_TRANSACTION_COLUMNS)
    quarantine_fields = list(REQUIRED_TRANSACTION_COLUMNS) + ["source_file", "source_row", "reason"]
    dup_fields = list(REQUIRED_TRANSACTION_COLUMNS) + ["source_file", "source_row", "reason"]
    enriched_fields = (
        list(enriched_rows[0].keys())
        if enriched_rows
        else list(REQUIRED_TRANSACTION_COLUMNS)
    )
    ms_fields = (
        list(monthly_store_rows[0].keys())
        if monthly_store_rows
        else ["month", "store_id", "revenue", "gross_profit"]
    )

    artifacts: dict[str, str] = {}
    status_counts = Counter(r["status"] for r in clean_rows)
    records_with_events = sum(1 for r in enriched_rows if int(r["event_count"]) > 0)
    records_without_events = enriched_count - records_with_events

    elapsed_ms = round((time.perf_counter() - t_start) * 1000, 2)
    metrics: dict[str, Any] = {
        "elapsed_ms": elapsed_ms,
        "source_row_counts": source_row_counts,
        "raw_rows": total_raw_rows,
        "clean_rows": clean_count,
        "quarantine_rows": quarantine_count,
        "duplicate_rows": duplicate_count,
        "status_breakdown_clean": dict(status_counts),
        "quarantine_reason_counts": dict(reason_counts),
        "outlier_qty_count": outlier_qty_count,
        "outlier_revenue_count": outlier_rev_count,
        "qty_iqr_upper_bound": format_decimal(qty_iqr_upper) if qty_iqr_upper is not None else None,
        "rev_iqr_upper_bound": format_decimal(rev_iqr_upper) if rev_iqr_upper is not None else None,
        "total_revenue": format_decimal(clean_total_revenue),
        "total_cogs": format_decimal(clean_total_cogs),
        "total_gross_profit": format_decimal(clean_total_gp),
        "events_stats": events_stats,
        "clean_records_with_events": records_with_events,
        "clean_records_without_events": records_without_events,
    }

    if write_outputs:
        clean_p = out_path / "data" / "clean.csv"
        quar_p = out_path / "data" / "quarantine.csv"
        dup_p = out_path / "data" / "duplicates.csv"
        enr_p = out_path / "data" / "clean_enriched.csv"
        ms_p = out_path / "data" / "monthly_store_summary.csv"
        rep_p = out_path / "reports" / "02_data_quality_report.md"
        log_p = out_path / "logs" / "run_log.json"

        write_csv_atomic(clean_p, clean_fields, clean_export_rows)
        write_csv_atomic(quar_p, quarantine_fields, quarantine_rows)
        write_csv_atomic(dup_p, dup_fields, duplicate_rows)
        write_csv_atomic(enr_p, enriched_fields, enriched_rows)
        write_csv_atomic(ms_p, ms_fields, monthly_store_rows)

        report_md = build_quality_report_md(
            source_row_counts=source_row_counts,
            gate1_payload=gate1_payload,
            gate2_payload=gate2_payload,
            metrics=metrics,
        )
        write_text_atomic(rep_p, report_md)

        run_log = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "PASS",
            "elapsed_ms": elapsed_ms,
            "sources": list(sources),
            "gate1": gate1_payload,
            "gate2": gate2_payload,
            "metrics": metrics,
        }
        write_text_atomic(log_p, json.dumps(run_log, ensure_ascii=False, indent=2))

        artifacts = {
            "clean_csv": str(clean_p),
            "quarantine_csv": str(quar_p),
            "duplicates_csv": str(dup_p),
            "clean_enriched_csv": str(enr_p),
            "monthly_store_summary_csv": str(ms_p),
            "quality_report_md": str(rep_p),
            "run_log_json": str(log_p),
        }

    return SkillResult(
        status="PASS",
        gate_checks={"gate1": gate1_payload, "gate2": gate2_payload},
        artifacts=artifacts,
        metrics=metrics,
        logs=logs,
    )


def build_quality_report_md(
    source_row_counts: dict[str, int],
    gate1_payload: dict[str, Any],
    gate2_payload: dict[str, Any],
    metrics: dict[str, Any],
) -> str:
    """Tạo báo cáo chất lượng dữ liệu trước/sau làm sạch và nối bảng."""
    rr = gate2_payload["row_reconciliation"]
    jr = gate2_payload["join_reconciliation"]
    mr = gate2_payload["monthly_store_reconciliation"]
    ev = metrics["events_stats"]

    lines = [
        "# Báo cáo Chất lượng Dữ liệu & Đối soát (Task 2 — Skill 01)",
        "",
        "## 1. Kiểm tra Đầu vào & Gate 1 (Schema & Manifest)",
        "",
        f"- **Trạng thái Gate 1:** `{gate1_payload['status']}`",
        "- **Số dòng thô theo tệp nguồn:**",
    ]
    for src, cnt in source_row_counts.items():
        lines.append(f"  - `{src}`: **{cnt:,}** dòng")

    lines.extend(
        [
            "",
            "| Tệp theo manifest.json | Tệp thực tế đọc | Dòng kỳ vọng | Dòng thực tế | Khớp dòng | Khớp SHA-256 |",
            "|---|---|---:|---:|:---:|:---:|",
        ]
    )
    for m in gate1_payload.get("manifest_comparison", []):
        lines.append(
            f"| `{m['logical_file']}` | `{m['actual_file']}` | {m['expected_rows']:,} | "
            f"{m['actual_rows']:,} | {'PASS' if m['rows_match'] else 'DIFF'} | "
            f"{'PASS' if m['sha256_match'] else 'DIFF (tên/newline)'} |"
        )

    def pct_or_na(part: int, whole: int) -> str:
        return f"{part / whole * 100:.2f}%" if whole > 0 else "NA"

    lines.extend(
        [
            "",
            "## 2. Đối soát Số dòng & Khử trùng (Gate 2)",
            "",
            f"- **Trạng thái Gate 2:** `{gate2_payload['status']}`",
            f"- **Công thức đối soát:** `raw_rows ({rr['raw_rows']:,}) == clean_rows ({rr['clean_rows']:,}) + quarantine_rows ({rr['quarantine_rows']:,}) + duplicate_rows ({rr['duplicate_rows']:,})` -> **{'KHỚP 100%' if rr['matched'] else 'LỆCH'}**",
            "",
            "| Tập dữ liệu | Số dòng | Tỷ lệ trên tổng thô | Mô tả |",
            "|---|---:|---:|---|",
            f"| Tổng dữ liệu thô đầu vào (`raw_rows`) | **{rr['raw_rows']:,}** | {pct_or_na(rr['raw_rows'], rr['raw_rows'])} | Gộp từ `source_A.csv` và `source_B.csv` |",
            f"| Bảng sạch (`outputs/data/clean.csv`) | **{rr['clean_rows']:,}** | {pct_or_na(rr['clean_rows'], rr['raw_rows'])} | Giữ đủ `COMPLETED`, `CANCELLED`, `RETURNED` hợp lệ |",
            f"| Bản dư khử trùng (`outputs/data/duplicates.csv`) | **{rr['duplicate_rows']:,}** | {pct_or_na(rr['duplicate_rows'], rr['raw_rows'])} | Trùng `record_id` tương đương nội dung nghiệp vụ |",
            f"| Dòng cách ly (`outputs/data/quarantine.csv`) | **{rr['quarantine_rows']:,}** | {pct_or_na(rr['quarantine_rows'], rr['raw_rows'])} | Vi phạm khóa ngoại, định dạng ngày/số hoặc miền giá trị |",
            "",
            "### Phân bổ trạng thái trong tập sạch (`clean.csv`)",
            "",
            "| Trạng thái (`status`) | Số giao dịch | Tỷ lệ trên tập sạch | Ghi nhận doanh thu/giá vốn |",
            "|---|---:|---:|---|",
        ]
    )
    for st_name in ("COMPLETED", "CANCELLED", "RETURNED"):
        cnt = metrics["status_breakdown_clean"].get(st_name, 0)
        note = "Tính theo công thức Decimal + ROUND_HALF_UP" if st_name == "COMPLETED" else "Ghi nhận r = 0, c = 0, g = 0"
        lines.append(f"| `{st_name}` | {cnt:,} | {pct_or_na(cnt, rr['clean_rows'])} | {note} |")

    lines.extend(
        [
            "",
            "## 3. Phân rã Lý do Cách ly (`quarantine.csv`)",
            "",
            f"- Tổng số dòng bị cách ly duy nhất: **{rr['quarantine_rows']:,}** dòng (mỗi dòng chỉ đếm 1 lần dù có thể mang nhiều lý do).",
            "",
            "| Lý do cách ly (`reason`) | Số lượt ghi nhận |",
            "|---|---:|",
        ]
    )
    for rsn, cnt in sorted(metrics["quarantine_reason_counts"].items(), key=lambda x: (-x[1], x[0])):
        lines.append(f"| `{rsn}` | {cnt:,} |")

    lines.extend(
        [
            "",
            "## 4. Ngoại lai Hợp lệ được Giữ lại",
            "",
            "- Không tự xóa bất kỳ giao dịch hợp lệ nào chỉ vì số lượng hoặc doanh thu lớn.",
            f"- Ngưỡng Tukey IQR trên `quantity` (`P75 + 1.5*IQR`): **{metrics['qty_iqr_upper_bound']}** -> Có **{metrics['outlier_qty_count']:,}** dòng gắn cờ `is_outlier_qty = 1` được giữ lại.",
            f"- Ngưỡng Tukey IQR trên `revenue` của giao dịch `COMPLETED` (`P75 + 1.5*IQR`): **{metrics['rev_iqr_upper_bound']} VNĐ** -> Có **{metrics['outlier_revenue_count']:,}** dòng gắn cờ `is_outlier_revenue = 1` được giữ lại.",
            "",
            "## 5. Đối soát Trước/Sau Hợp nhất Bảng & Events",
            "",
            f"- Tổng hợp `events` trước khi nối: **{ev.get('total_event_rows', 0):,}** sự kiện thuộc **{ev.get('distinct_records_with_events', 0):,}** `record_id` phân biệt.",
            f"- Trong tập sạch (`clean_enriched.csv`): **{metrics['clean_records_with_events']:,}** giao dịch có sự kiện (`event_count > 0`) và **{metrics['clean_records_without_events']:,}** giao dịch không có sự kiện (`event_count = 0`, `event_score_mean` để trống/NA).",
            "- Sự kiện thuộc về giao dịch bị cách ly không kéo giao dịch đó vào bảng phân tích.",
            "",
            "| Chỉ tiêu đối soát | Trước nối (`clean.csv`) | Sau nối (`clean_enriched.csv`) | Tổng hợp `(month, store_id)` | Kết luận |",
            "|---|---:|---:|---:|:---:|",
            f"| Số giao dịch | {jr['clean_rows']:,} | {jr['enriched_rows']:,} | {mr['total_transactions']:,} | {'KHỚP 100%' if jr['rows_matched'] and mr['matched'] else 'LỆCH'} |",
            f"| Tổng doanh thu (VNĐ) | {int(Decimal(jr['revenue_before_join'])):,} | {int(Decimal(jr['revenue_after_join'])):,} | {int(Decimal(mr['total_revenue'])):,} | {'KHỚP 100%' if jr['revenue_matched'] and mr['matched'] else 'LỆCH'} |",
            f"| Tổng `revenue_target` đã nối (VNĐ) | — | — | {int(Decimal(mr['sum_revenue_target'])):,} | Không nhân bản chỉ tiêu |",
            "",
            "## 6. Tổng hợp Tài chính Tập sạch 2025",
            "",
            f"- **Tổng doanh thu (`SUM(revenue)`):** {int(Decimal(metrics['total_revenue'])):,} VNĐ",
            f"- **Tổng giá vốn (`SUM(cogs)`):** {int(Decimal(metrics['total_cogs'])):,} VNĐ",
            f"- **Tổng lợi nhuận gộp (`SUM(gross_profit)`):** {int(Decimal(metrics['total_gross_profit'])):,} VNĐ",
            f"- **Thời gian xử lý toàn bộ pipeline Skill 01:** {metrics['elapsed_ms']} ms",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Skill 01: Data Preparation & Reconciliation")
    parser.add_argument("--input-dir", default=".", help="Thư mục chứa dữ liệu nguồn (Read-Only)")
    parser.add_argument("--output-dir", default="outputs", help="Thư mục lưu đầu ra")
    parser.add_argument(
        "--sources",
        nargs="+",
        default=list(DEFAULT_SOURCES),
        help="Danh sách tệp nguồn giao dịch",
    )
    args = parser.parse_args()

    res = run_data_prep(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        sources=args.sources,
        write_outputs=True,
    )

    if res.status != "PASS":
        print(f"[STOP] {'; '.join(res.logs)}")
        return 1

    rr = res.gate_checks["gate2"]["row_reconciliation"]
    jr = res.gate_checks["gate2"]["join_reconciliation"]
    mr = res.gate_checks["gate2"]["monthly_store_reconciliation"]
    print("=== KET QUA TASK 2 (SKILL 01: DATA PREP) ===")
    print(f"Gate 1: {res.gate_checks['gate1']['status']} | Gate 2: {res.gate_checks['gate2']['status']}")
    print(
        f"Doi soat dong: raw={rr['raw_rows']:,} == clean={rr['clean_rows']:,} + "
        f"quarantine={rr['quarantine_rows']:,} + duplicates={rr['duplicate_rows']:,} (matched={rr['matched']})"
    )
    print(
        f"Doi soat noi bang: rows_before={jr['clean_rows']:,}, rows_after={jr['enriched_rows']:,}, "
        f"rev_before={int(Decimal(jr['revenue_before_join'])):,}, rev_after={int(Decimal(jr['revenue_after_join'])):,}"
    )
    print(
        f"Doi soat (month, store_id): groups={mr['monthly_store_groups']}, "
        f"tx={mr['total_transactions']:,}, rev={int(Decimal(mr['total_revenue'])):,}, "
        f"sum_target={int(Decimal(mr['sum_revenue_target'])):,}"
    )
    print(f"Thoi gian chay: {res.metrics['elapsed_ms']} ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
