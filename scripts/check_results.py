#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""论文数字对账：找出论文里、但不在 results.json 中的"野数字"。

用法:
    python check_results.py <论文.md|论文.tex|论文.docx> [--json out/results.json] [--tol 0.01]

原理:
    论文里出现的数字（百分比、小数、带单位数、整数、区间端点），凡不能在
    results.json 中找到"数值上一致"的对应项，就标为待核对——它可能是手抄、
    凭记忆、或来自未落盘的探索脚本（违反"数值单一来源"铁律）。

说明:
    - 默认只做启发式存在性筛查，不做语义核对；保留历史百分比兼容比较。
    - 容忍误差 --tol（相对误差），默认 1%。
    - Markdown 成稿可以通过 --template 锁定结果键与单位，同一模板可加 --render 生成成稿：
        python check_results.py report/main.md --json out/results.json --template report/main.template.md --render
      去掉 --render 即核对；支持 {{result:q1.mae:2}}，目标键须含 {"value": 数值, "unit": "kg"}。
"""
import argparse
import json
import os
import re
import sys
from decimal import Decimal
from itertools import zip_longest
from pathlib import Path


def read_text(path):
    if path.lower().endswith(".docx"):
        try:
            import zipfile
            with zipfile.ZipFile(path) as z:
                xml = z.read("word/document.xml").decode("utf-8", "ignore")
            return re.sub(r"<[^>]+>", " ", xml)
        except Exception as e:  # noqa
            print(f"[warn] 无法读 docx(需 python-docx 或手动导出文本): {e}", file=sys.stderr)
            return ""
    with open(path, encoding="utf-8-sig", errors="ignore") as f:
        return f.read()


def extract_numbers(text):
    """兼容模式：以一次匹配提取数值，保留负号及紧邻单位的值。"""
    nums = []
    # 只排除 ASCII 标识符内部的数字（q1_mae），中文不充当左侧屏障。
    number = (r"(?<![A-Za-z0-9_.])"
              r"(-?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)"
              r"(?!\d|\.\d)(?:[ \t]*([%％]))?")
    for match in re.finditer(number, text.replace("−", "-").replace(r"\%", "%")):
        value = float(match[1].replace(",", ""))
        # 保留兼容模式的疑似年份过滤；按键模式不猜测数字含义。
        if not match[2] and match[1].isdigit() and 1950 < value < 2100:
            continue
        nums.append(value / 100 if match[2] else value)
    return nums


def load_json_numbers(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    flat = []

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif type(o) in (int, float):
            try:
                value = float(o)
            except OverflowError:
                return
            if -float("inf") < value < float("inf"):
                flat.append(value)

    walk(data)
    return flat


def matches(value, ref_list, tol):
    for r in ref_list:
        if r == 0:
            if abs(value) < 1e-9:
                return True
            continue
        if abs(value - r) / max(abs(r), 1e-9) <= tol:
            return True
        # 百分比↔小数互转
        if abs(value - r * 100) / max(abs(r * 100), 1e-9) <= tol:
            return True
        if abs(value * 100 - r) / max(abs(r), 1e-9) <= tol:
            return True
    return False


# 源模板与成稿分离：占位符绑定唯一的点分指标键，不再按数值袋猜测语义。
_EVIDENCE = re.compile(r"\{\{result:([A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)(?::([0-9]|1[0-2]))?\}\}")


def render_evidence(template, results):
    """把 {{result:metrics.mae:2}} 渲染为 results 中该键的数值和单位。"""
    if not isinstance(results, dict):
        raise ValueError("按键对账要求 results.json 顶层是对象")

    def substitute(match):
        key, digits = match.groups()
        current = results
        for part in key.split("."):
            if not isinstance(current, dict) or part not in current:
                raise ValueError(f"结果键不存在: {key}")
            current = current[part]
        if not isinstance(current, dict) or not {"value", "unit"} <= current.keys():
            raise ValueError(f"{key}: 必须提供 value 和 unit（无量纲填空字符串）")
        value, unit = current["value"], current["unit"]
        if type(value) not in (int, float) or not Decimal(str(value)).is_finite():
            raise ValueError(f"{key}: value 须为有限数值")
        if (not isinstance(unit, str) or unit != unit.strip()
                or any(not c.isprintable() or c in "|{}" for c in unit)):
            raise ValueError(f"{key}: unit 须为单行单位，不含 Markdown 表格分隔符")
        number = str(value) if digits is None else format(Decimal(str(value)), f".{digits}f")
        return number + ("" if unit in ("", "%") else " ") + unit

    rendered, count = _EVIDENCE.subn(substitute, template)
    if "{{result" in rendered:
        raise ValueError("有未解析的占位符；应写作 {{result:指标键:小数位数}}（0–12 位）")
    if not count:
        raise ValueError("模板没有任何结果占位符，未执行按键对账")
    return rendered, count


def evidence_check(paper, template, results_path, render=False):
    """由 Markdown 源模板生成成稿，或与已存在的成稿逐行核对。"""
    paper, template, results_path = map(Path, (paper, template, results_path))
    if paper.suffix.lower() != ".md" or template.suffix.lower() != ".md":
        raise ValueError("--template 目前仅支持 Markdown 源模板和成稿")
    if paper.resolve() in (template.resolve(), results_path.resolve()):
        raise ValueError("成稿路径不能与源模板或结果文件相同")
    expected, count = render_evidence(template.read_text(encoding="utf-8-sig"),
                                      json.loads(results_path.read_text(encoding="utf-8-sig")))
    if render:
        with paper.open("w", encoding="utf-8", newline="\n") as out:
            out.write(expected)
        print(f"[对账] 渲染 {count} 处结果引用: {paper}")
        return 0
    actual = paper.read_text(encoding="utf-8-sig")
    if actual != expected:
        for line, (want, got) in enumerate(zip_longest(expected.splitlines(keepends=True),
                                                        actual.splitlines(keepends=True)), 1):
            if want != got:
                print(f"[对账] 第 {line} 行与模板渲染不一致。请检查结果键、单位和有效位，再重新渲染。")
                print(f"  预期: {(want or '').strip()[:120]}")
                print(f"  实际: {(got or '').strip()[:120]}")
                break
        return 1
    print(f"[对账] {count} 处结果引用与模板一致。未绑定的正文判断仍须人工核验。")
    return 0


def main():
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="论文数字 vs results.json 对账")
    ap.add_argument("paper", help="论文 .md/.tex/.docx")
    ap.add_argument("--json", default=None, help="results.json 路径；默认依次查 上级 out/、同级 out/（init_project 骨架）")
    ap.add_argument("--tol", type=float, default=0.01, help="兼容模式相对误差，默认 0.01")
    ap.add_argument("--template", help="Markdown 源模板：按结果键、单位和显示精度核对成稿")
    ap.add_argument("--render", action="store_true", help="由 --template 生成/更新 Markdown 成稿")
    args = ap.parse_args()
    if args.render and not args.template:
        ap.error("--render 需要 --template")
    if not 0 <= args.tol < float("inf"):
        ap.error("--tol 须为非负有限数")

    base = Path(args.paper).resolve().parent
    candidates = [base.parent / "out" / "results.json", base / "out" / "results.json"]
    jpath = Path(args.json) if args.json else next((c for c in candidates if c.is_file()), candidates[0])
    if args.template:
        try:
            return evidence_check(args.paper, args.template, jpath, args.render)
        except (ValueError, OSError) as e:
            print(f"[err] 按键对账未完成: {e}", file=sys.stderr)
            return 1

    try:
        paper_text = read_text(args.paper)
        ref = load_json_numbers(jpath)
    except (OSError, ValueError) as e:
        print(f"[err] 对账未完成: {e}", file=sys.stderr)
        return 1
    if ref is None:
        print(f"[err] 缺少结果文件，未对账: {jpath}", file=sys.stderr)
        return 1
    if not paper_text.strip() or not ref:
        print("[err] 论文无可读文本或结果文件没有数值，未对账。", file=sys.stderr)
        return 1
    # 去掉参考文献段，避免卷期/页码被误判为野数字
    ref_idx = -1
    for kw in ["参考文献", "References", "REFERENCES", "引用文献"]:
        m = re.search(rf"^#*\s*{kw}\s*$", paper_text, re.MULTILINE)
        if m:
            ref_idx = m.start()
            break
    body_text = paper_text[:ref_idx] if ref_idx >= 0 else paper_text
    # 去掉正文引用键 [1] [2-4]，它们不是结果数字
    body_text = re.sub(r"\[\d+(?:[-,]\d+)*\]", " ", body_text)
    paper_nums = extract_numbers(body_text)

    print(f"论文数字（去重）: {len(set(round(n, 6) for n in paper_nums))} 个")
    if not paper_nums:
        print("[err] 未提取到可供核对的论文数字；请人工检查或使用 --template。", file=sys.stderr)
        return 1
    print(f"results.json 数字: {len(ref)} 个")
    wild = sorted({round(n, 6) for n in paper_nums if not matches(n, ref, args.tol)})
    print(f"\n[对账] 论文中存在、但 results.json 找不到对应项的数字（共 {len(wild)} 个）:")
    if not wild:
        print("   ✓ 兼容筛查未发现未匹配的数字；未核验指标含义或单位。")
    else:
        for v in wild[:60]:
            print(f"   ! {v}")
        if len(wild) > 60:
            print(f"   ... 其余 {len(wild)-60} 个略")
        print("\n处理建议: 这些数字要么补进 export_results.py 重新落盘，要么确认来自题面/文献（在文内标注来源）。")
    return 1 if wild else 0


if __name__ == "__main__":
    raise SystemExit(main())
