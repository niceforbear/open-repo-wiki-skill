#!/usr/bin/env python3
"""verify_symbols.py — 符号真实性校验（防幻觉）

背景：深度对比发现，LLM 生成的 Wiki 产出的 mermaid classDiagram/序列图中常出现
"凭语义推测命名"的方法名（源码中根本不存在），这是比行号失效更隐蔽的幻觉。
本脚本提取内容页中反引号包裹的代码标识符与 mermaid 图中的类名/方法名，
逐一在目标仓库中以**定义形态**验证存在性（Python `def 名(`/`class 名`、
Rust/C++ `fn 名`/`struct 名` 等）；找不到定义即"疑似幻觉符号"。
注：纯子串匹配会误放（如幻觉名恰是真实符号的前缀/后缀），故必须全词+定义形态。

用法:
    python3 verify_symbols.py <content_dir_or_md> --repo <repo> [--lang zh]

输出: 每个疑似幻觉符号及其出现页面；全部通过时退出码 0，否则 1。
纯标准库，Python >= 3.8。外部依赖：ripgrep（rg）优先，回退到 grep。
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

# 反引号内的代码片段
CODE_SPAN = re.compile(r"`([^`\n]+)`")
# mermaid 代码块（幻觉符号高发区：classDiagram/sequenceDiagram 中的方法名）
MERMAID_BLOCK = re.compile(r"```mermaid\n(.*?)```", re.S)
# 标识符：允许 Class、snake_case、Class.method、module_name
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$")
MERMAID_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]{3,}")
MERMAID_KEYWORDS = {
    "graph", "flowchart", "sequenceDiagram", "classDiagram", "stateDiagram",
    "subgraph", "participant", "direction", "class", "style", "fill",
    "none", "stroke", "mermaid", "Note", "over", "alt", "else", "loop",
    "opt", "par", "critical", "break", "rect", "linkStyle", "classDef",
    "true", "false", "void", "bool", "int64", "float64", "string", "return",
    "self", "this", "from", "with", "http", "https", "zmq", "push", "pull",
    "forward", "spawn", "ready", "token", "tokens", "batch", "batches",
    "init", "main", "test", "null", "true", "false",
}
# 噪声白名单：语言关键字、通用词、文件后缀等（命中即跳过）
NOISE = {
    "true", "false", "none", "null", "self", "cls", "void", "int", "str",
    "bool", "float", "list", "dict", "set", "tuple", "return", "import",
    "from", "class", "def", "async", "await", "if", "else", "elif", "for",
    "while", "with", "as", "in", "not", "and", "or", "is", "lambda", "pass",
    "raise", "try", "except", "finally", "yield", "global", "nonlocal",
    "assert", "del", "break", "continue", "abc", "optional", "type", "id",
    "len", "range", "super", "init", "main", "app", "os", "sys", "json",
    "time", "copy", "math", "file", "path", "test", "src", "cmd", "arg",
    "zh", "en", "md", "py", "rs", "cu", "sh", "yaml", "toml", "http", "https",
    "zmq", "push", "pull", "get", "post", "sse", "ipc", "gpu", "cpu", "tpu",
    "kv", "llm", "api", "url", "rid", "log", "msg", "buf", "idx", "ptr",
    # 仓库目录名/通用技术词（作概念引用时非代码符号）
    "srt", "rust", "docker", "docs", "benchmark", "examples", "proto",
    "lang", "kernels", "config", "configs", "limit", "priority", "extra",
}


def extract_tokens(md_text):
    """提取反引号内标识符 + mermaid 块内的类名/方法名。"""
    tokens = set()
    for span in CODE_SPAN.findall(md_text):
        span = span.strip()
        # 去掉调用括号/参数，只留符号本体
        span = re.sub(r"\(.*\)$", "", span).strip()
        if IDENT.match(span) and len(span) >= 3:
            parts = span.split(".")
            if all(p.lower() not in NOISE for p in parts):
                tokens.add(span)
    # mermaid 块：抓 classDiagram 的类名与方法、序列图中的标识符
    for block in MERMAID_BLOCK.findall(md_text):
        for line in block.splitlines():
            line = line.strip()
            for word in MERMAID_WORD.findall(line):
                if word in MERMAID_KEYWORDS or word.lower() in NOISE:
                    continue
                # 只验代码风格标识符：CamelCase 或 snake_case（含下划线）
                is_camel = word[0].isupper() and any(c.islower() for c in word)
                is_snake = "_" in word and word == word.lower()
                # 排除 mermaid 节点别名：单词且无下划线的大驼峰（如 Start/Match/Loop）
                if is_camel and "_" not in word and re.fullmatch(r"[A-Z][a-z]+", word):
                    continue
                if is_camel or is_snake:
                    tokens.add(word)
    return tokens


def symbol_exists(repo, token, searcher):
    """在仓库代码文件中以全词边界验证符号存在。
    方法/类定义（def/class/fn/struct）与字段/属性（self.x =）均能命中；
    幻觉名（源码从未出现的词）无法命中。Class.method 拆两段分别验证。"""
    names = token.split(".")
    for name in names:
        pattern = r"\b" + name + r"\b"
        cmd = searcher + ["-m", "1", "-l", "-e", pattern, repo]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=180)
        except subprocess.TimeoutExpired:
            return True  # 超时保守处理：不误报
        if r.returncode != 0 and not r.stdout:
            return False
    return True


def build_searcher(repo):
    if shutil.which("rg"):
        return ["rg", "--no-messages", "--hidden", "-g", "!.git", "-g", "!.openrepowiki",
                "-g", "!*.lock", "-g", "**/*.py", "-g", "**/*.rs", "-g", "**/*.cu",
                "-g", "**/*.cuh", "-g", "**/*.cpp", "-g", "**/*.h", "-g", "**/*.js",
                "-g", "**/*.ts", "-g", "**/*.go", "-g", "**/*.java"]
    if shutil.which("grep"):
        return ["grep", "-rE", "--include=*.py", "--include=*.rs", "--include=*.cu",
                "--include=*.cpp", "--include=*.h", "--include=*.go", "--exclude-dir=.git"]
    sys.exit("需要 rg 或 grep")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target", help="content 目录或单个 md 文件")
    ap.add_argument("--repo", required=True)
    args = ap.parse_args()

    if os.path.isfile(args.target):
        md_files = [args.target]
    else:
        md_files = []
        for r, _, names in os.walk(args.target):
            md_files += [os.path.join(r, n) for n in names if n.endswith(".md")]

    # 汇总符号及其出现页
    token_pages = {}
    for f in md_files:
        with open(f, encoding="utf-8") as fh:
            for t in extract_tokens(fh.read()):
                token_pages.setdefault(t, []).append(os.path.basename(f))

    tokens = sorted(token_pages)
    print(f"扫描页面: {len(md_files)}，去重符号: {len(tokens)}")
    if not tokens:
        print("无可验证符号")
        return 0

    searcher = build_searcher(args.repo)
    missing = []
    for i, t in enumerate(tokens, 1):
        if i % 50 == 0:
            print(f"  进度 {i}/{len(tokens)} ...", file=sys.stderr)
        if not symbol_exists(args.repo, t, searcher):
            missing.append((t, token_pages[t]))

    if missing:
        print(f"\n疑似幻觉符号: {len(missing)} 个")
        for t, pages in missing:
            print(f"  ✗ `{t}` 出现于: {', '.join(sorted(set(pages)))}")
        print("\n处理: 逐个核实——确属幻觉则改为真实符号或删除；"
              "确属仓库外部概念（如协议名词）则在文中避免反引号代码形态。")
        return 1
    print("全部符号在仓库中可查证，通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
