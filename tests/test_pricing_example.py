"""离线例题端到端、时间留出及边界寻优回归；仅需标准库。"""
import csv
import hashlib
import importlib.util
import json
import statistics
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "produce_pricing" / "run.py"
SPEC = importlib.util.spec_from_file_location("pricing_demo", DEMO)
pricing = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pricing)


class PricingExampleTests(unittest.TestCase):
    def test_test_targets_do_not_change_model_or_intervals(self):
        days = list(pricing.synthetic_days())
        cut_train = pricing.TRAIN
        cut_cal = cut_train + pricing.CALIBRATION
        train, cal, test = days[:cut_train], days[cut_train:cut_cal], days[cut_cal:]
        changed_test = [row._replace(sales=10 * row.sales) for row in test]
        original, radius, rows = pricing.backtest(train, cal, test)
        changed, changed_radius, changed_rows = pricing.backtest(train, cal, changed_test)
        self.assertEqual(original, changed)
        self.assertEqual(radius, changed_radius)
        self.assertEqual([r[3:] for r in rows], [r[3:] for r in changed_rows])
        self.assertNotEqual([r[2] for r in rows], [r[2] for r in changed_rows])

    def test_interior_and_active_boundary(self):
        model = (2000, -2)
        price, sales, stock, contribution = pricing.optimize(model, 5, 0.2, 9, 20)
        self.assertAlmostEqual(price, 12.5)
        self.assertAlmostEqual(stock * 0.8, sales)
        self.assertGreater(contribution, pricing.contribution(model, 20, 5, 0.2))
        self.assertEqual(pricing.optimize(model, 5, 0.2, 9, 11)[0], 11)
        self.assertEqual(pricing.optimize(model, 5, 0.2, 14, 20)[0], 14)
        with self.assertRaises(ValueError):
            pricing.optimize(model, 5, 1.0, 9, 20)

    def test_run_twice_and_recompute_metrics(self):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            first, second = base / "first run", base / "second run"
            for output in (first, second):
                run = subprocess.run([sys.executable, "-X", "utf8", str(DEMO), "--out", str(output)],
                                     cwd=base, capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            manifest = first / "out/manifest.json"
            self.assertEqual(manifest.read_bytes(), (second / "out/manifest.json").read_bytes())
            checksums = json.loads(manifest.read_text(encoding="utf-8"))["sha256"]
            for relative, expected in checksums.items():
                self.assertEqual(hashlib.sha256((first / relative).read_bytes()).hexdigest(), expected)
            with (first / "out/holdout_predictions.csv").open(encoding="utf-8", newline="") as f:
                rows = [{k: float(v) for k, v in row.items() if k != "date"} for row in csv.DictReader(f)]
            actual_mae = statistics.mean(abs(r["actual_kg"] - r["estimate_kg"]) for r in rows)
            actual_coverage = (100 * sum(r["lower_kg"] <= r["actual_kg"] <= r["upper_kg"] for r in rows) / len(rows))
            ledger = json.loads((first / "out/results.json").read_text(encoding="utf-8"))
            self.assertEqual(len(rows), pricing.TEST)
            self.assertAlmostEqual(actual_mae, ledger["validation"]["mae"]["value"])
            self.assertEqual(actual_coverage, ledger["validation"]["coverage_pct"]["value"])
            self.assertIn(f"{actual_mae:.2f} kg/日", (first / "report/main.md").read_text(encoding="utf-8"))
            refused = subprocess.run([sys.executable, "-X", "utf8", str(DEMO), "--out", str(first)],
                                     cwd=base, capture_output=True, encoding="utf-8")
            self.assertNotEqual(refused.returncode, 0)
            self.assertEqual(manifest.read_bytes(), (second / "out/manifest.json").read_bytes())


if __name__ == "__main__":
    unittest.main()
