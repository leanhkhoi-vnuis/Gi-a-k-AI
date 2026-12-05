"""Bộ kiểm thử unittest chính thức (T1–T8 + Kiểm chứng độc lập KPI)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from src.skill_04_qa_replay import run_qa_and_replay


class TestDA301Pipeline(unittest.TestCase):
    """Kiểm thử toàn diện 8 tình huống bắt buộc và kiểm chứng độc lập KPI."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.result = run_qa_and_replay(input_dir=".", output_dir="outputs", tests_dir="tests")
        cls.qa_data = json.loads(
            Path(cls.result.artifacts["test_results_json"]).read_text(encoding="utf-8")
        )
        cls.by_id = {tc["test_id"]: tc for tc in cls.qa_data["test_cases"]}

    def test_t1_normalization(self) -> None:
        self.assertEqual(self.by_id["T1"]["status"], "PASS")

    def test_t2_duplicates_and_conflict(self) -> None:
        self.assertEqual(self.by_id["T2"]["status"], "PASS")

    def test_t3_quarantine_and_multi_reason(self) -> None:
        self.assertEqual(self.by_id["T3"]["status"], "PASS")

    def test_t4_valid_outliers_preserved(self) -> None:
        self.assertEqual(self.by_id["T4"]["status"], "PASS")

    def test_t5_joins_no_inflation(self) -> None:
        self.assertEqual(self.by_id["T5"]["status"], "PASS")

    def test_t6_kpi_rounding_na_and_independent_audit(self) -> None:
        self.assertEqual(self.by_id["T6"]["status"], "PASS")
        self.assertTrue(self.qa_data["independent_kpi_audit"]["all_matched_exact"])

    def test_t7_replay_batch_idempotency(self) -> None:
        self.assertEqual(self.by_id["T7"]["status"], "PASS")

    def test_t8_missing_column_stops_safely(self) -> None:
        self.assertEqual(self.by_id["T8"]["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
