#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""数值范围、边界、加和及退化检查。不代替人工判断单位或模型口径。

库用法（qN.py 中）：
    from sanity_check import check_number, check_bounds, check_distinct, summary
    check_number("time_h", hours, low=0, high=24, expect="续航须在 0–24 h")
    check_bounds("weight", weights, low=0, high=1, close_sum=1.0)
    check_distinct("y_pred", predictions, 2)
    summary()

命令行（键可带 * 通配，支持嵌套的点分键名）：
    python sanity_check.py out/results.json --rule "q1_optimal=0,1000" --nonneg q1_error
    python sanity_check.py out/results.json --bounds "weight_*:0,1,sum=1" --distinct "y_pred_*:2"
    python sanity_check.py out/results.json --rules out/sanity_rules.json
    规则文件格式见 references/validation-checklist.md，可和原 CLI 规则一起使用。
"""
import argparse
import json
import math
import re
import sys
from numbers import Real
from pathlib import Path

_F = []  # 累积失败项
_P = []  # 累积通过项


def check(name, ok, msg, expect=""):
    """记录一次校验结果。"""
    if ok:
        _P.append(name)
        return True
    _F.append((name, msg, expect))
    return False


def _finite(value):
    """布尔值不算数值；拒绝 NaN、无穷和超出浮点表示范围的整数。"""
    try:
        return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)
    except OverflowError:
        return False


def _in_range(value, low, high, eps):
    return (low is None or value >= low - eps) and (high is None or value <= high + eps)


def check_number(name, value, low=None, high=None, expect="", eps=1e-9):
    """有限数值须在 [low, high]（可省略任一界）。"""
    if not _finite(value):
        return check(name, False, f"不是有限数值: {value!r}", expect)
    return check(name, _in_range(value, low, high, eps),
                 f"{value} 不在预期范围 [{low}, {high}]", expect)


def check_bounds(name, values, low=0, high=1, close_sum=None, eps=1e-3, expect=""):
    """批量数值须在 [low, high]；配置加和时，两项均通过才返回 True。"""
    arr = list(values)
    if not arr:
        return check(name, False, "空数组", expect)
    bad = [v for v in arr if not _finite(v)]
    if bad:
        return check(name, False, f"包含非有限数值: {bad[:5]}", expect)
    bad = [v for v in arr if not _in_range(v, low, high, eps)]
    ok = check(name, not bad, f"越界值={bad[:5]}", expect)
    if close_sum is not None:
        total = sum(arr)
        sum_ok = check(f"{name}.sum", abs(total - close_sum) <= eps,
                       f"加和={total} 应≈{close_sum}", f"{name} 各分量应和为 {close_sum}")
        return ok and sum_ok
    return ok


def check_distinct(name, values, min_unique, expect=""):
    """数组须有足够多取值；允许有限数、字符串和布尔标签。"""
    arr = list(values)
    if not arr:
        return check(name, False, "空数组", expect)
    if any(not (isinstance(v, (str, bool)) or _finite(v)) for v in arr):
        return check(name, False, "出现非有限值或非标量标签", expect)
    uniq = len(set(arr))
    return check(name, uniq >= min_unique, f"唯一值数={uniq}（要求≥{min_unique}）",
                 expect or "若输出退化，须解释恒定解或排查模型")


def _match_rule(key, pattern):
    if "*" not in pattern:
        return pattern == key
    return re.fullmatch(re.escape(pattern).replace(r"\*", ".*"), key) is not None


def _flatten(data, prefix=""):
    for k, v in data.items():
        name = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            yield from _flatten(v, name)
        else:
            yield name, v


def validate_results(data, rules):
    """对 results.json 字典批量应用规则 (key, low, high, sum)。"""
    fields = list(_flatten(data))
    for key, low, high, close_sum in rules:
        matched = [(n, v) for n, v in fields if _match_rule(n, key)]
        if not matched:
            check(key, False, "无匹配键", "检查键名/通配符")
        for n, v in matched:
            if isinstance(v, list):
                check_bounds(n, v, low, high, close_sum, expect=f"规则 {key}")
            elif close_sum is not None:
                check(n, False, "加和规则只适用于数值数组", f"规则 {key}")
            else:
                check_number(n, v, low, high, expect=f"规则 {key}")


def validate_distinct(data, rules):
    """对 results.json 应用多样性规则 (key, min_unique)。"""
    fields = list(_flatten(data))
    for key, min_unique in rules:
        matched = [(n, v) for n, v in fields if _match_rule(n, key)]
        if not matched:
            check(f"distinct:{key}", False, "无匹配键", "检查键名/通配符")
        for n, v in matched:
            if isinstance(v, list):
                check_distinct(n, v, min_unique)
            else:
                check(f"distinct:{n}", False, "多样性规则只适用于数组")


def _load_object(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} 顶层必须是 JSON 对象")
    return data


def _rules_from_file(path):
    data = _load_object(path)
    if set(data) - {"ranges", "distinct"}:
        raise ValueError("规则文件顶层仅允许 ranges / distinct")
    ranges, distinct = data.get("ranges", []), data.get("distinct", [])
    if not isinstance(ranges, list) or not isinstance(distinct, list):
        raise ValueError("ranges / distinct 必须是数组")
    for item in ranges:
        if not isinstance(item, dict) or set(item) - {"key", "min", "max", "sum"} or "key" not in item:
            raise ValueError("ranges 每项须含 key，且只允许 min / max / sum")
    for item in distinct:
        if not isinstance(item, dict) or set(item) != {"key", "min_unique"}:
            raise ValueError("distinct 每项须含 key 和 min_unique")
    return ([(i["key"], i.get("min"), i.get("max"), i.get("sum")) for i in ranges],
            [(i["key"], i["min_unique"]) for i in distinct])


def _parse_rules(args):
    rules, distinct = _rules_from_file(args.rules) if args.rules else ([], [])
    for spec in args.rule:
        key, low_high = spec.split("=", 1)
        low, high = low_high.split(",")
        rules.append((key.strip(), float(low), float(high), None))
    rules.extend((key.strip(), 0, None, None) for key in args.nonneg)
    for spec in args.bounds:
        key, remainder = spec.split(":", 1)
        low, high, *extra = remainder.split(",")
        if len(extra) > 1 or (extra and not extra[0].startswith("sum=")):
            raise ValueError(f"{spec!r} 格式须为 key:min,max[,sum=S]")
        rules.append((key.strip(), float(low), float(high), float(extra[0][4:]) if extra else None))
    for spec in args.distinct:
        key, minimum = spec.split(":", 1)
        distinct.append((key.strip(), int(minimum)))
    if not rules and not distinct:
        raise ValueError("未执行任何检查：请提供非空 --rules 文件或 CLI 规则")
    for key, *_ in rules + distinct:
        if not isinstance(key, str) or not key.strip():
            raise ValueError("规则 key 须为非空字符串")
    for key, low, high, total in rules:
        limits = [value for value in (low, high, total) if value is not None]
        if not limits or not all(_finite(value) for value in limits):
            raise ValueError(f"{key}: 须指定至少一个有限的 min / max / sum")
        if low is not None and high is not None and low > high:
            raise ValueError(f"{key}: min 不能大于 max")
    for key, minimum in distinct:
        if type(minimum) is not int or minimum < 1:
            raise ValueError(f"{key}: min_unique 须为正整数")
    return rules, distinct


def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except AttributeError:
            pass
    ap = argparse.ArgumentParser(description="量级、边界与输出退化 sanity check")
    ap.add_argument("results_json", help="results.json 路径")
    ap.add_argument("--rules", help="项目规则 JSON（ranges / distinct）")
    ap.add_argument("--rule", action="append", default=[], help="key=min,max")
    ap.add_argument("--nonneg", action="append", default=[], help="须非负的 key")
    ap.add_argument("--bounds", action="append", default=[], help="glob:min,max[,sum=S]")
    ap.add_argument("--distinct", action="append", default=[], help="glob:min_unique")
    args = ap.parse_args()
    _F.clear()
    _P.clear()
    try:
        rules, distinct = _parse_rules(args)
        data = _load_object(args.results_json)
    except (ValueError, OSError) as e:
        print(f"[sanity] 无法执行: {e}", file=sys.stderr)
        return 1
    validate_results(data, rules)
    validate_distinct(data, distinct)
    return summary()


def summary():
    """库用法：在脚本结尾调用，打印校验结果。"""
    print(f"\n[sanity] 通过 {len(_P)} 项，失败 {len(_F)} 项。")
    for name, msg, exp in _F:
        print(f"  ✗ {name}: {msg}" + (f"  (预期: {exp})" if exp else ""))
    for name in _P:
        print(f"  ✓ {name}")
    if _F or not _P:
        print("[sanity] 存在未通过项。" if _F else "[sanity] 没有执行检查。")
        return 1
    print("[sanity] ✓ 已配置检查全部通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
