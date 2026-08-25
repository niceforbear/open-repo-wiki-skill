#!/usr/bin/env python3
"""compare_wikis.py — 两份 Wiki 产出的结构化对比（覆盖度、章节覆盖率、引用密度）。

对比维度：
1. 覆盖度：页面标题集合的交集/差集（基线 B 为基准）
2. 结构符合度：每页是否具备 cite 头 / 目录 / 章节来源 / mermaid / 结论
3. 引用密度：行号级引用数（file://path#Lx）
4. 篇幅分布：每页行数

用法:
  python3 compare_wikis.py <ours_root> <baseline_root> [--lang zh] [--report OUT.md]

ours_root 形如 <repo>/.openrepowiki，baseline_root 为另一份 Wiki 产出根目录（形如 <repo>/.openrepowiki）。
纯标准库，Python >= 3.8。
"""
import argparse
import os
import re
import sys

CITE_LINE_RE = re.compile(r"file://[^\s)#]+\.(?:py|cc|cpp|c|h|hh|hpp|cu|cuh|java|go|rs|proto|sh|ts|js)[^)\s]*#L\d+")
CITE_FILE_RE = re.compile(r"file://[^\s)#]+\.(?:py|cc|cpp|c|h|hh|hpp|cu|cuh|java|go|rs|proto|sh|ts|js)[^)\s]*\)")


def collect(root, lang):
    """返回 {标题: 绝对路径}，标题=md 文件名（stem）。"""
    pages = {}
    content = os.path.join(root, lang, "content")
    if not os.path.isdir(content):
        return pages
    for r, _, names in os.walk(content):
        for n in names:
            if n.endswith(".md"):
                pages[os.path.splitext(n)[0]] = os.path.join(r, n)
    return pages


def analyze(path):
    text = open(path, encoding="utf-8").read()
    lines = text.count("\n") + 1
    return {
        "lines": lines,
        "cite_header": "<cite>" in text,
        "toc": re.search(r"^## 目录", text, re.M) is not None,
        "section_source": "**章节来源**" in text,
        "mermaid": "```mermaid" in text,
        "conclusion": re.search(r"^## 结论", text, re.M) is not None,
        "line_cites": len(CITE_LINE_RE.findall(text)),
        "file_cites": len(CITE_FILE_RE.findall(text)),
    }


def summarize(pages):
    stats = {t: analyze(p) for t, p in pages.items()}
    n = max(len(stats), 1)
    return stats, {
        "page_count": len(stats),
        "avg_lines": round(sum(s["lines"] for s in stats.values()) / n, 1),
        "pct_cite_header": round(100 * sum(s["cite_header"] for s in stats.values()) / n, 1),
        "pct_toc": round(100 * sum(s["toc"] for s in stats.values()) / n, 1),
        "pct_section_source": round(100 * sum(s["section_source"] for s in stats.values()) / n, 1),
        "pct_mermaid": round(100 * sum(s["mermaid"] for s in stats.values()) / n, 1),
        "pct_conclusion": round(100 * sum(s["conclusion"] for s in stats.values()) / n, 1),
        "avg_line_cites": round(sum(s["line_cites"] for s in stats.values()) / n, 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ours_root")
    ap.add_argument("baseline_root")
    ap.add_argument("--lang", default="zh")
    ap.add_argument("--report", default=None)
    args = ap.parse_args()

    ours = collect(args.ours_root, args.lang)
    baseline = collect(args.baseline_root, args.lang)
    if not baseline:
        print(f"基线 content 目录不存在: {args.baseline_root}/{args.lang}/content")
        return 2

    ours_stats, ours_sum = summarize(ours)
    base_stats, base_sum = summarize(baseline)

    base_titles, ours_titles = set(baseline), set(ours)
    inter = base_titles & ours_titles
    coverage = round(100 * len(inter) / max(len(base_titles), 1), 1)

    # 每页结构得分（5 项各 20 分）
    def score(s):
        return 20 * sum([s["cite_header"], s["toc"], s["section_source"],
                         s["mermaid"], s["conclusion"]])
    ours_scores = {t: score(s) for t, s in ours_stats.items()}
    base_scores = {t: score(s) for t, s in base_stats.items()}

    md = []
    md.append("# Wiki 产出对比报告\n")
    md.append(f"- 本方产出(A): `{args.ours_root}`（{len(ours)} 页）")
    md.append(f"- 基线产出(B): `{args.baseline_root}`（{len(baseline)} 页）\n")

    md.append("## 1. 覆盖度（以基线页面为基准）\n")
    md.append(f"- 标题完全一致页面: **{coverage}%**（{len(inter)}/{len(base_titles)}）")
    if inter:
        md.append(f"- 已覆盖: {', '.join(sorted(inter))}")
    missing = sorted(base_titles - ours_titles)
    md.append(f"- 缺失页面: {len(missing)} 个")
    if missing:
        md.append(f"  - {', '.join(missing)}")
    extra = sorted(ours_titles - base_titles)
    if extra:
        md.append(f"- 基线没有但我们写了的页面: {', '.join(extra)}\n")

    md.append("## 2. 结构与引用指标对照（%为页面具备该要素的比例）\n")
    md.append("| 指标 | 本方产出(A) | 基线产出(B) |")
    md.append("|---|---|---|")
    for key, label in [("page_count", "页面数"), ("avg_lines", "平均行数"),
                       ("pct_cite_header", "cite 头覆盖率%"), ("pct_toc", "目录覆盖率%"),
                       ("pct_section_source", "章节来源覆盖率%"), ("pct_mermaid", "mermaid 覆盖率%"),
                       ("pct_conclusion", "结论覆盖率%"), ("avg_line_cites", "平均行号引用数/页")]:
        md.append(f"| {label} | {ours_sum[key]} | {base_sum[key]} |")

    md.append("\n## 3. 逐页结构得分（满分 100）\n")
    md.append("| 页面 | A 得分 | B 对应页得分 | A 行数 | B 行数 | A 行号引用 | B 行号引用 |")
    md.append("|---|---|---|---|---|---|---|")
    for t in sorted(ours_titles):
        os_, fs = ours_scores[t], base_scores.get(t)
        o, f = ours_stats[t], base_stats.get(t)
        md.append(f"| {t} | {os_} | {fs if fs is not None else '-'} | "
                  f"{o['lines']} | {f['lines'] if f else '-'} | "
                  f"{o['line_cites']} | {f['line_cites'] if f else '-'} |")

    md.append("\n## 4. 结论判据（人工复核指引）\n")
    md.append("- 覆盖度低属于预期（实验为抽样写作），重点看**已覆盖页面的结构得分与引用密度是否达到基线水平**。")
    md.append("- 结构得分 ≥80、平均行号引用数达到基线同页的 60% 以上，可判定 skill 的写作契约有效。")
    md.append("- 行号引用真实性请运行: `verify_citations.py <ours>/<lang>/content --repo <repo>`。")

    report = "\n".join(md)
    print(report)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(report + "\n")
        print(f"\n报告已写入: {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
