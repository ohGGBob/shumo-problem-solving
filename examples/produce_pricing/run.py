#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生鲜定价补货离线例题。全部数据为合成数据；不依赖第三方库、不联网。"""
import argparse
import csv
import hashlib
import json
import math
import random
import shutil
import statistics as stats
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent.parent / "scripts"
SEED = 0
TRAIN, CALIBRATION, TEST = 60, 20, 20
CALIBRATION_QUANTILE = 0.90


class Day(NamedTuple):
    day: str
    price: float
    sales: float
    wholesale: float
    loss: float


def synthetic_days():
    rng = random.Random(SEED)
    for i in range(TRAIN + CALIBRATION + TEST):
        price = rng.uniform(8, 22)
        sales = 3000 * price ** (-1.6) * rng.uniform(0.88, 1.12)
        yield Day((date(2025, 1, 1) + timedelta(days=i)).isoformat(), price, sales,
                  rng.uniform(4, 9), rng.uniform(0.05, 0.15))


def save_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(rows)


def save_text(path, text):
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def save_json(path, data):
    save_text(path, json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n")


def load_days(path):
    with path.open(encoding="utf-8", newline="") as f:
        rows = [Day(row[0], *map(float, row[1:])) for row in list(csv.reader(f))[1:]]
    dates = [row.day for row in rows]
    if len(rows) != TRAIN + CALIBRATION + TEST or dates != sorted(set(dates)):
        raise ValueError("合成样例必须包含预定行数，日期有序且不重复")
    return rows


def fit(rows):
    """训练集上作 log-log 线性回归，并用训练残差的乘子均值校正反变换。"""
    x = [math.log(row.price) for row in rows]
    y = [math.log(row.sales) for row in rows]
    x_mean, y_mean = stats.fmean(x), stats.fmean(y)
    slope = math.fsum((u - x_mean) * (v - y_mean) for u, v in zip(x, y)) / math.fsum((u - x_mean) ** 2 for u in x)
    scale = math.exp(y_mean - slope * x_mean)
    correction = stats.fmean(row.sales / (scale * row.price ** slope) for row in rows)
    return scale * correction, slope


def predict(model, price):
    scale, elasticity = model
    return scale * price ** elasticity


def backtest(training, calibration, test):
    """拟合、经验误差带校准和测试分隔；测试期价格视为已知计划价。"""
    model = fit(training)
    baseline = stats.fmean(row.sales for row in training)
    errors = sorted(abs(row.sales - predict(model, row.price)) for row in calibration)
    radius = errors[math.ceil(CALIBRATION_QUANTILE * len(errors)) - 1]
    forecasts = []
    for day in test:
        point = predict(model, day.price)
        forecasts.append((day.day, day.price, day.sales, point, baseline, max(0, point - radius), point + radius))
    return model, radius, forecasts


def contribution(model, price, wholesale, loss):
    return predict(model, price) * (price - wholesale / (1 - loss))


def optimize(model, wholesale, loss, low, high):
    """枚举域端点和可行驻点，不假定解析驻点必在区间内。"""
    if not (0 <= loss < 1 and wholesale > 0 and 0 < low < high):
        raise ValueError("成本、损耗率或价格边界不合法")
    slope = model[1]
    candidates = [low, high]
    if slope < -1:
        stationary = slope / (slope + 1) * wholesale / (1 - loss)
        if low < stationary < high:
            candidates.append(stationary)
    price = max(candidates, key=lambda p: contribution(model, p, wholesale, loss))
    sales = predict(model, price)
    return price, sales, sales / (1 - loss), contribution(model, price, wholesale, loss)


def svg_curve(curve, optimum):
    """一张给正文用的矢量图；曲线与标记均用同次求解的数据。"""
    x0, x1 = curve[0][0], curve[-1][0]
    y0 = 20 * math.floor(min(y for _, y in curve) / 20)
    y1 = max(y0 + 20, 20 * math.ceil(max(y for _, y in curve) / 20))
    left, right, top, bottom = 88, 686, 75, 344
    x = lambda v: left + (v - x0) * (right - left) / (x1 - x0)
    y = lambda v: bottom - (v - y0) * (bottom - top) / (y1 - y0)
    chart = ['<svg xmlns="http://www.w3.org/2000/svg" width="720" height="415" viewBox="0 0 720 415" role="img" aria-labelledby="title desc">',
             '<title id="title">Expected contribution by price</title>',
             '<desc id="desc">A modeled contribution curve over the observed training price range with its constrained optimum marked.</desc>',
             '<rect width="720" height="415" fill="white"/>',
             '<g font-family="Arial, sans-serif" fill="#192e42">',
             '<text x="88" y="36" font-size="22" font-weight="bold">Expected contribution by price</text>',
             '<text x="88" y="59" font-size="13">Synthetic case | CNY/day | Training price range only</text>']
    for i in range(5):
        v = y0 + i * (y1 - y0) / 4
        chart.append(f'<path d="M{left},{y(v):.2f} H{right}" stroke="#dce5ec"/>')
        chart.append(f'<text x="{left - 12}" y="{y(v) + 4:.2f}" text-anchor="end" font-size="12">{v:g}</text>')
    for i in range(5):
        v = x0 + i * (x1 - x0) / 4
        chart.append(f'<text x="{x(v):.2f}" y="{bottom + 20}" text-anchor="middle" font-size="12">{v:.1f}</text>')
    chart.append(f'<path d="M{left},{top} V{bottom} H{right}" stroke="#192e42" fill="none"/>')
    points = " ".join(f"{x(p):.2f},{y(value):.2f}" for p, value in curve)
    px, py = x(optimum[0]), y(optimum[3])
    chart += [f'<polyline points="{points}" fill="none" stroke="#126782" stroke-width="2.6"/>',
              f'<path d="M{px:.2f},{bottom} V{py:.2f}" stroke="#aa3d16" stroke-dasharray="4 4"/>',
              f'<circle cx="{px:.2f}" cy="{py:.2f}" r="5" fill="#aa3d16" stroke="white"/>',
              '<text x="387" y="397" text-anchor="middle" font-size="14">Selling price (CNY/kg)</text>',
              '</g>', '</svg>']
    return "\n".join(chart) + "\n"


def metric(value, unit):
    return {"value": value, "unit": unit}


def build(root):
    for directory in ("data", "out", "report/figures"):
        (root / directory).mkdir(parents=True)
    source = root / "data" / "synthetic_daily.csv"
    save_csv(source, ("date", "price_yuan_per_kg", "sales_kg", "wholesale_yuan_per_kg", "loss_rate"), synthetic_days())
    rows = load_days(source)
    training, calibration, test = rows[:TRAIN], rows[TRAIN:TRAIN + CALIBRATION], rows[TRAIN + CALIBRATION:]
    model, radius, forecasts = backtest(training, calibration, test)
    save_csv(root / "out/holdout_predictions.csv", ("date", "price", "actual_kg", "estimate_kg", "mean_baseline_kg", "lower_kg", "upper_kg"), forecasts)
    model_mae = stats.fmean(abs(r[2] - r[3]) for r in forecasts)
    baseline_mae = stats.fmean(abs(r[2] - r[4]) for r in forecasts)
    coverage = 100 * sum(r[5] <= r[2] <= r[6] for r in forecasts) / len(forecasts)
    target_pct = 100 * CALIBRATION_QUANTILE

    wholesale = stats.fmean(row.wholesale for row in training)
    loss = stats.fmean(row.loss for row in training)
    low, high = min(r.price for r in training), max(r.price for r in training)
    optimum = optimize(model, wholesale, loss, low, high)
    prices = [low + (high - low) * i / 400 for i in range(400)] + [high]
    curve = [(price, contribution(model, price, wholesale, loss)) for price in prices]
    gap = optimum[3] - max(value for _, value in curve)
    save_csv(root / "out/price_curve.csv", ("price_yuan_per_kg", "contribution_yuan_per_day"), curve)

    scenarios = [("reference", 1.0, 1.0), ("wholesale_low", 0.9, 1.0), ("wholesale_high", 1.1, 1.0),
                 ("loss_low", 1.0, 0.8), ("loss_high", 1.0, 1.2), ("joint_low", 0.9, 0.8), ("joint_high", 1.1, 1.2)]
    stress = []
    for label, wholesale_factor, loss_factor in scenarios:
        w, l = wholesale * wholesale_factor, loss * loss_factor
        stress.append((label, w, l, *optimize(model, w, l, low, high)))
    save_csv(root / "out/sensitivity.csv", ("scenario", "wholesale_yuan_per_kg", "loss_rate", "price_yuan_per_kg",
                                            "sales_kg", "replenish_kg", "contribution_yuan_per_day"), stress)
    results = {
        "data": {"train_days": metric(TRAIN, "天"), "calibration_days": metric(CALIBRATION, "天"), "test_days": metric(TEST, "天")},
        "validation": {"mae": metric(model_mae, "kg/日"), "baseline_mae": metric(baseline_mae, "kg/日"),
                       "coverage_pct": metric(coverage, "%"), "radius": metric(radius, "kg/日"),
                       "calibration_quantile": metric(target_pct, "%"),
                       "coverage_shortfall": metric(target_pct - coverage, "个百分点"),
                       "grid_gap": metric(gap, "元/日"), "predictions": [r[3] for r in forecasts]},
        "pricing": {"elasticity": metric(model[1], ""), "min_price": metric(low, "元/kg"), "max_price": metric(high, "元/kg"),
                    "price": metric(optimum[0], "元/kg"), "sales": metric(optimum[1], "kg/日"), "stock": metric(optimum[2], "kg/日"),
                    "contribution": metric(optimum[3], "元/日"), "loss_pct": metric(100 * loss, "%"),
                    "stock_balance": metric(optimum[2] * (1 - loss) - optimum[1], "kg/日"),
                    "stress_min": metric(min(r[3] for r in stress), "元/kg"), "stress_max": metric(max(r[3] for r in stress), "元/kg")},
    }
    save_json(root / "out/results.json", results)
    save_json(root / "out/sanity_rules.json", {
        "ranges": [{"key": "pricing.price.value", "min": low, "max": high},
                   {"key": "pricing.elasticity.value", "max": 0},
                   {"key": "pricing.stock.value", "min": 0},
                   {"key": "pricing.stock_balance.value", "min": -1e-6, "max": 1e-6},
                   {"key": "pricing.loss_pct.value", "min": 0, "max": 20},
                   {"key": "validation.*mae.value", "min": 0},
                   {"key": "validation.coverage_pct.value", "min": 0, "max": 100},
                   {"key": "validation.grid_gap.value", "min": -1e-9, "max": 0.01}],
        "distinct": [{"key": "validation.predictions", "min_unique": 2}],
    })
    save_text(root / "report/figures/fig_price_contribution.svg", svg_curve(curve, optimum))
    shutil.copyfile(HERE / "report.template.md", root / "report/main.template.md")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True, help="写入新目录或空目录，不覆盖既有项目")
    args = ap.parse_args()
    root = args.out.resolve()
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        ap.error(f"输出目标不是空目录: {root}")
    try:
        build(root)
        def run(script, *argv):
            subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS / script), *argv], cwd=root, check=True)

        run("sanity_check.py", "out/results.json", "--rules", "out/sanity_rules.json")
        report = ("report/main.md", "--json", "out/results.json", "--template", "report/main.template.md")
        run("check_results.py", *report, "--render")
        run("check_results.py", *report)
        run("figcheck.py", "report", "--paper", "report/main.md")
        files = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in root.rglob("*") if p.is_file()}
        save_json(root / "out/manifest.json", {"data": "synthetic", "seed": SEED, "sha256": files})
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        print(f"[例题] 未完成: {e}", file=sys.stderr)
        return 1
    print(f"[例题] 已生成数据、验模记录、图表与 Markdown 报告: {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
