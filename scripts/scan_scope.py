#!/usr/bin/env python3
"""scan_scope.py — Phase 0 范围扫描。

扫描目标仓库，输出 JSON 报告：文件总数、语言分布、入口/构建/文档文件清单、
顶层目录概况与建议排除路径。优先使用 `git ls-files`（天然尊重 .gitignore），
非 Git 仓库时回退到 os.walk + 默认排除。

用法:
  python3 scan_scope.py <repo> [--exclude PATTERN]... [--include PATTERN]...

纯标准库，Python >= 3.8。
"""
import argparse
import fnmatch
import json
import os
import subprocess
import sys
from collections import Counter

LANG_BY_EXT = {
    ".py": "Python", ".cc": "C++", ".cpp": "C++", ".cxx": "C++", ".c": "C",
    ".h": "C/C++头文件", ".hh": "C/C++头文件", ".hpp": "C/C++头文件",
    ".cu": "CUDA", ".cuh": "CUDA", ".java": "Java", ".go": "Go",
    ".rs": "Rust", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".js": "JavaScript", ".jsx": "JavaScript", ".proto": "Protocol Buffers",
    ".sh": "Shell", ".bzl": "Bazel", ".cmake": "CMake", ".rb": "Ruby",
    ".php": "PHP", ".swift": "Swift", ".kt": "Kotlin", ".scala": "Scala",
}
BUILD_FILES = {
    "CMakeLists.txt", "WORKSPACE", "BUILD", "BUILD.bazel", "MODULE.bazel",
    "pyproject.toml", "setup.py", "setup.cfg", "package.json", "go.mod",
    "Cargo.toml", "pom.xml", "build.gradle", "build.gradle.kts",
    "Makefile", "meson.build", "requirements.txt",
}
ENTRY_HINTS = {"main.cpp", "main.py", "__main__.py", "cli.py", "app.py",
               "server.py", "main.go", "main.rs", "index.ts", "index.js"}
DOC_NAMES = {"README.md", "README.rst", "README", "README_zh.md", "AGENTS.md",
             "CLAUDE.md", "CONTRIBUTING.md", "docs"}
DEFAULT_EXCLUDES = [
    ".git/*", "bazel-*", "3rdparty/*", "third_party/*", "vendor/*",
    "node_modules/*", "**/__pycache__/*", "*.egg-info/*", ".openrepowiki/*",
    ".qoder/*", "dist/*", "build/*",
]
NOISE_DIRS = {"node_modules", "__pycache__", ".git", "bazel-bin", "bazel-out",
              "bazel-testlogs", ".openrepowiki", ".qoder"}


def git_ls_files(repo):
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z"], cwd=repo, capture_output=True, timeout=120
        )
        if out.returncode == 0:
            return [p for p in out.stdout.decode("utf-8", "ignore").split("\0") if p]
    except Exception:
        pass
    return None


def walk_files(repo):
    files = []
    for root, dirs, names in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in NOISE_DIRS]
        for n in names:
            rel = os.path.relpath(os.path.join(root, n), repo)
            files.append(rel.replace(os.sep, "/"))
    return files


def matches_any(path, patterns):
    return any(fnmatch.fnmatch(path, p) or fnmatch.fnmatch(os.path.basename(path), p)
               for p in patterns)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--include", action="append", default=[])
    args = ap.parse_args()

    repo = os.path.abspath(args.repo)
    if not os.path.isdir(repo):
        print(json.dumps({"error": f"repo not found: {repo}"}))
        return 2
    is_git = os.path.isdir(os.path.join(repo, ".git"))

    files = git_ls_files(repo)
    source = "git ls-files" if files is not None else "os.walk"
    if files is None:
        files = walk_files(repo)

    excludes = DEFAULT_EXCLUDES + args.exclude
    kept = [f for f in files if not matches_any(f, excludes)]
    if args.include:
        kept = [f for f in kept if matches_any(f, args.include)]

    lang = Counter()
    top_dirs = Counter()
    build_found, entry_found, doc_found = [], [], []
    for f in kept:
        ext = os.path.splitext(f)[1].lower()
        if ext in LANG_BY_EXT:
            lang[LANG_BY_EXT[ext]] += 1
        top = f.split("/")[0] if "/" in f else "(root)"
        top_dirs[top] += 1
        base = os.path.basename(f)
        if base in BUILD_FILES:
            build_found.append(f)
        if base in ENTRY_HINTS and f.count("/") <= 2:
            entry_found.append(f)
        if base in DOC_NAMES and f.count("/") <= 1:
            doc_found.append(f)

    # 建议排除：文件数占比高且特征明显的顶层目录
    suggestions = []
    total = max(len(kept), 1)
    for d, c in top_dirs.most_common():
        if c / total > 0.35 and d.lower() in {
            "tests", "test", "testdata", "third_party", "vendor", "generated",
            "golden", "fixtures", "examples",
        }:
            suggestions.append({"pattern": f"{d}/**", "files": c})

    report = {
        "repo": repo,
        "is_git": is_git,
        "file_source": source,
        "total_tracked_files": len(files),
        "files_in_scope": len(kept),
        "over_limit_10k": len(kept) > 10000,
        "language_distribution": dict(lang.most_common()),
        "top_level_dirs": dict(top_dirs.most_common(25)),
        "build_files": sorted(build_found)[:50],
        "entry_candidates": sorted(entry_found)[:20],
        "doc_files": sorted(doc_found)[:20],
        "has_docs_dir": any(f.startswith("docs/") for f in kept),
        "exclude_suggestions": suggestions,
        "applied_excludes": excludes,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
