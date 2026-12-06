#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检查图文件命名、位图 DPI 和论文的本地图引用。

用法: python figcheck.py <report_dir> [--dpi 300] [--paper 论文.md|论文.tex]
支持 Markdown 内联图（含 <带空格的路径>）及 LaTeX \\includegraphics。
相对路径从论文所在目录解析。LaTeX 自定义宏、graphicspath 和 Word 图不在扫描范围内。
图注、单位和图中数据的含义仍须人工核对；有模板的正文与图注数字另用 check_results 核对。
"""
import argparse
from pathlib import Path
import re
import sys
from urllib.parse import unquote

IMG_EXT = (".png", ".jpg", ".jpeg", ".svg", ".pdf", ".tif", ".tiff", ".eps")
RASTER_EXT = (".png", ".jpg", ".jpeg", ".tif", ".tiff")
MD_IMAGE = re.compile(r"!\[[^\]\n]*\]\([ \t]*(?:<([^>\n]+)>|([^\s)]+))(?:[ \t]+(?:\"[^\"\n]*\"|'[^'\n]*'))?[ \t]*\)")
TEX_IMAGE = re.compile(r"\\includegraphics\*?(?:\s*\[[^\]]*\])?\s*\{([^}]+)\}")


def list_images(directory):
    return {p.resolve() for p in directory.rglob("*") if p.suffix.lower() in IMG_EXT and p.is_file()}


def dpi_of(path):
    try:
        from PIL import Image
        with Image.open(path) as im:
            dpi = im.info.get("dpi")
            # PNG 的 dpi 元数据有取整误差；检查横纵两轴的较小值。
            return round(min(dpi)) if dpi else None
    except (ImportError, OSError, ValueError, TypeError):
        return None


def image_refs(paper):
    text = paper.read_text(encoding="utf-8-sig")
    if paper.suffix.lower() == ".tex":
        # 忽略 TeX 注释中列出的示例图，保留转义的百分号。
        text = re.sub(r"(?<!\\)%[^\n]*", "", text)
        for match in TEX_IMAGE.finditer(text):
            yield match[1].strip(), True
    else:
        for match in MD_IMAGE.finditer(text):
            yield unquote(match[1] or match[2]), False


def resolve_reference(paper, reference, tex):
    # 不联网；远端 URL、data URI 等不能证明提交包里有这张图。
    if re.match(r"^(?:[A-Za-z][A-Za-z0-9+.-]*://|data:|//)", reference, re.I):
        return None
    path = Path(reference)
    if not path.is_absolute():
        path = paper.parent / path
    candidates = [path]
    if tex and not path.suffix and path.name:
        candidates.extend(path.with_suffix(ext) for ext in IMG_EXT)
    return next((p.resolve() for p in candidates if p.suffix.lower() in IMG_EXT and p.is_file()), None)


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except AttributeError:
            pass
    ap = argparse.ArgumentParser(description="图表规范检查")
    ap.add_argument("report_dir", type=Path, help="论文/report 目录")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--paper", type=Path, help="Markdown 或 LaTeX 成稿，用于核对实际图路径")
    args = ap.parse_args()
    if args.dpi < 1:
        ap.error("--dpi 须为正整数")
    if not args.report_dir.is_dir():
        print(f"[err] 目录不存在: {args.report_dir}", file=sys.stderr)
        return 1
    if args.paper and args.paper.suffix.lower() not in (".md", ".tex"):
        print("[err] --paper 图引用核对只支持 .md / .tex。", file=sys.stderr)
        return 1

    imgs = list_images(args.report_dir)
    issues = 0
    if args.paper:
        try:
            for ref, tex in sorted(set(image_refs(args.paper))):
                target = resolve_reference(args.paper, ref, tex)
                if target is None:
                    issues += 1
                    print(f"  ! 论文引用无对应本地图文件（相对于论文目录）: {ref}")
                else:
                    imgs.add(target)
        except (OSError, ValueError) as e:
            print(f"[err] 无法读取图引用: {e}", file=sys.stderr)
            return 1
    if not imgs and not issues:
        print("[figcheck] 未发现图片或受支持的图引用；未执行 DPI 检查。")
        return 0

    print(f"发现图片 {len(imgs)} 张，DPI 阈值 {args.dpi}")
    for p in sorted(imgs):
        flags = []
        raster = p.suffix.lower() in RASTER_EXT
        dpi = dpi_of(p) if raster else None
        if dpi is not None and dpi < args.dpi:
            flags.append(f"DPI={dpi}<{args.dpi}")
        if re.search(r"(IMG_|微信|截图|screenshot|capture|未命名|image)", p.name, re.I):
            flags.append("命名不规范(含 IMG_/截图/微信 等)")
        if flags:
            issues += 1
            print(f"  ! {p.name}: {'; '.join(flags)}")
        elif raster and dpi is None:
            print(f"  ~ {p.name}: DPI 未核验（缺 Pillow、元数据缺失或图不可读）")
        else:
            print(f"  ok {p.name}")

    print(f"[figcheck] 发现 {issues} 处问题。" if issues else "[figcheck] 已执行的检查无错误。")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
