#!/usr/bin/env python3
"""verify_citations.py — Phase 5 行号引用校验。

扫描产出 Wiki 的 Markdown 中所有 `file://路径` 与 `file://路径#Lx[-Ly]` 引用，
校验：文件存在（相对目标仓库根）、行号不超文件行数、区间合法（x<=y）。

用法:
  python3 verify_citations.py <content_dir> --repo <repo_root> [--sample N]

退出码: 0=全部通过；1=存在失效引用。纯标准库，Python >= 3.8。
"""
import argparse
import os
import re
import sys
from collections import defaultdict

# 匹配 markdown 链接中的 file:// 引用，兼容 (file://path) 与 (file://path#Lx-Ly)
CITE_RE = re.compile(r"\((?:file:)?//([^\s)#?]+?)(?:#L(\d+)(?:-L(\d+))?)?\)")


def line_count(path):
    try:
        with open(path, "rb") as f:
            return sum(1 for _ in f)
    except OSError:
        return None


def scan_file(md_path, repo, cache):
    problems = []
    try:
        text = open(md_path, encoding="utf-8").read()
    except OSError:
        return [(md_path, 0, f"无法读取: {md_path}", "")]
    for m in CITE_RE.finditer(text):
        rel, start, end = m.group(1), m.group(2), m.group(3)
        if rel.startswith("http"):
            continue
        line = text.count("\n", 0, m.start()) + 1
        target = os.path.normpath(os.path.join(repo, rel))
        if not os.path.isfile(target):
            problems.append((md_path, line, "文件不存在", rel))
            continue
        if start is None:
            continue
        if target not in cache:
            cache[target] = line_count(target)
        total = cache[target]
        s, e = int(start), int(end or start)
        if total is None:
            problems.append((md_path, line, "无法统计行数", rel))
        elif s > total or e > total:
            problems.append((md_path, line,
                             f"行号越界 L{s}-L{e}（文件共 {total} 行）", rel))
        elif s > e:
            problems.append((md_path, line, f"区间倒置 L{s}-L{e}", rel))
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("content_dir", help="Wiki content 目录（或任意 md 目录）")
    ap.add_argument("--repo", required=True, help="目标仓库根目录")
    ap.add_argument("--sample", type=int, default=0, help="只校验前 N 个 md 文件（0=全量）")
    args = ap.parse_args()

    mds = []
    for root, _, names in os.walk(args.content_dir):
        for n in sorted(names):
            if n.endswith(".md"):
                mds.append(os.path.join(root, n))
    if args.sample > 0:
        mds = mds[: args.sample]

    cache, all_problems, total_cites = {}, [], 0
    per_file = defaultdict(int)
    for md in mds:
        text = open(md, encoding="utf-8").read()
        total_cites += len(CITE_RE.findall(text))
        all_problems.extend(scan_file(md, args.repo, cache))

    print(f"扫描文件数: {len(mds)}")
    print(f"引用总数: {total_cites}")
    print(f"失效引用: {len(all_problems)}")
    if all_problems:
        print("\n== 失效明细 ==")
        for md, line, why, rel in all_problems[:100]:
            print(f"  {os.path.relpath(md)}:{line}  [{why}]  {rel}")
        return 1
    print("全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
