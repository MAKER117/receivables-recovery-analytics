#!/usr/bin/env python3
"""Unit tests for Receivables Recovery Analytics financial invariants."""

import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from analytics_engine import run_analytics  # noqa: E402


class TestReceivablesAnalytics(unittest.TestCase):
    def test_financial_invariants_and_exports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            summary = run_analytics(out_dir, num_accounts=3000, seed=117)

            self.assertEqual(summary["accounts_count"], 3000)
            self.assertGreater(summary["events_count"], 7500)

            # Sum of aging buckets MUST match global balance
            sum_buckets_actual = round(sum(b["saldo_actual_usd"] for b in summary["aging_buckets"]), 2)
            self.assertAlmostEqual(sum_buckets_actual, summary["saldo_actual_total_usd"], delta=0.10)

            sum_buckets_rec = round(sum(b["recuperado_usd"] for b in summary["aging_buckets"]), 2)
            self.assertAlmostEqual(sum_buckets_rec, summary["monto_recuperado_total_usd"], delta=0.10)

            # Balance conservation: initial == recovered + remaining
            self.assertAlmostEqual(
                summary["saldo_inicial_total_usd"],
                summary["monto_recuperado_total_usd"] + summary["saldo_actual_total_usd"],
                delta=0.20,
            )

            # PTP conversion rates in [0, 1]
            for ch in summary["ptp_by_channel"]:
                self.assertGreaterEqual(ch["tasa_cumplimiento_ptp"], 0.0)
                self.assertLessEqual(ch["tasa_cumplimiento_ptp"], 1.0)

            # Output files created & call list sorted DESC by expected value
            self.assertTrue((out_dir / "executive_recovery_report.html").exists())
            csv_path = out_dir / "prioritized_call_list.csv"
            self.assertTrue(csv_path.exists())
            with csv_path.open(encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 3000)
            evs = [float(r["valor_esperado_usd"]) for r in rows]
            scores = [float(r["score_propension"]) for r in rows]
            self.assertEqual(evs, sorted(evs, reverse=True))
            self.assertTrue(all(0.0 <= s <= 100.0 for s in scores))


if __name__ == "__main__":
    unittest.main(verbosity=2)
