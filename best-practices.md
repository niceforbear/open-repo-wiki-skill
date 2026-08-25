# Best Practices — Generating Repo Wiki with open-repo-wiki-skill

使用本 Skill 输出高质量 Repo-Wiki 的操作指南，由多轮真实仓库运行沉淀。

## 1. Six-phase pipeline: execute in order, skip nothing

| 阶段 | 产物 | 关键纪律 |
| --- | --- | --- |
| Phase 0 扫描 | 文件数/语言分布 | 用 `scripts/scan_scope.py`，只统计 git tracked 文件 |
| Phase 1 侦察 | `overview.md` | 先读 README + 启动入口，再决定架构不变量 |
| Phase 2 目录规划 | `catalog-plan.json` + `wiki_plan.yaml` | 先把系统级不变量写进 notes，再列页面 |
| Phase 3 内容页 | `<lang>/content/*.md` + `progress.json` | 每页先读骨架再动笔；progress.json 跟踪 |
| Phase 4 知识卡 | `knowledge/<lang>/<模块>/` 5 件套 | 命令类内容必须来自仓库真实文件 |
| Phase 5 校验对比 | `verify_citations` + `verify_symbols` | 双重校验全过才算完成 |

**最佳实践**：`wiki_plan.yaml` 的 notes 是防止后续页面漂移的锚。写页时若发现与 notes 矛盾，以源码为准并回改 notes，不要默默偏离。

## 2. Sampling strategy for large repositories

超大仓库（>5000 文件）不要试图一轮全量覆盖：

1. **先定不变量，再选页面**。先确立系统的核心架构不变量（进程模型、通信拓扑、主循环、缓存机制、内存布局、依赖方向等），首轮页面全部围绕它们展开，页面之间互相印证而非各自为政。
2. **首轮 6 页公式**：项目概述 + 核心架构 + 一条端到端链路 + 三个核心子系统。这套组合在任何仓库都能形成自洽的最小知识闭环。
3. **目录按全量规划，写作按首轮抽样**，用 `progress.json` 的 pending 列表保留续写接口。

## 3. Collect verified line numbers before writing each page

每写一页前，用 grep/Read 采集该页所有引用目标的确切行号，写页时只允许使用已验证的行号：

- 类/方法定义：`grep -n "^class \|^def \|    def "` 取行号。
- 大文件（>2000 行）只读关键区段，不整读。
- 采集结果先列清单（类名 → 行号），再按清单写页。

**反面教训**：整文件范围引用（`L1-L<总行数>`）易产生 off-by-one——带尾换行的文件按 `splitlines()` 计数可能比直觉行数少 1。**规则：永远不写 `L1-L<总行数>` 这类引用**，终点行号必须来自实际读取。

## 4. Breadth floor: avoid missing side subsystems

只读入口文件会系统性遗漏不在主干链路上的关键设计（如后端选择器、并行控制器、参数钩子这类旁支子系统）。**规则**：

- 写子系统页前先列出该主题目录的文件清单，从中选定 ≥6 个 `dependent_files`（同目录的实现族、变体、配置入口优先）。
- 深度页目标 250-400 行、≥3 张图（总览 `graph` + 链路 `sequenceDiagram` + 组件关系 `classDiagram`/分支 `flowchart`），每图后附「图表来源」。

## 5. Two kinds of hallucination — check both

LLM 写作有两种幻觉，显性的行号失效只是其一：

1. **失效引用**：行号越界或指向错误内容。用 `verify_citations.py` 检出，0 失效才算完成。
2. **幻觉符号**：图中/表中的类名方法名凭语义推测命名，源码根本不存在——比行号失效更隐蔽，肉眼审读发现不了。用 `verify_symbols.py` 检出（提取反引号符号与 mermaid 图内标识符，全词边界在仓库代码文件中验证）。

**写页纪律**：写入图/表的每个符号先 `grep -n "def 名\|class 名"` 验证存在。

## 6. Knowledge cards: commands must be real

知识卡 5 件套（`_module.yaml` + 概述/架构设计/技术栈/编码规范/特殊配置与命令）中，**特殊配置与命令卡风险最高**：

- 命令只允许来自仓库内真实文件（贡献指南、Makefile、CI 配置、README），并标注出处文件与行号。
- 仓库没有 Makefile/CONTRIBUTING 时，要先搜索确认命令的实际出处（常在文档站的 mdx 文件里），不能凭惯例补写。
- 找不到依据的命令宁可留白，不编造。

## 7. Definition of done

- `python3 scripts/verify_citations.py <wiki>/<lang>/content --repo <repo>`：**0 失效**。
- `python3 scripts/verify_symbols.py <wiki>/<lang>/content --repo <repo>`：**0 疑似幻觉符号**（对报出的条目逐个人工核实，确属仓库外部概念则在文中避免代码形态）。
- `progress.json` 与页面清单一致。

## 8. Engineering notes

- **progress.json 编辑**：小改动也可能破坏 JSON 闭合性，编辑后必须复查数组/花括号闭合；损坏时整体重写比逐处修补可靠。
- **工作区外写入**：若产出目录在当前工作区之外，先写暂存区，最后一次性同步，避免半途写入造成残缺状态。
- **多语言仓库**：扫描时记录语言分布，catalog 规划按主语言聚焦，次要语言组件放 pending。
- **对比评估要实读**：用 `compare_official.py` 得到的是结构指标；判断内容质量必须逐页实读双方文档，结构满分不等于深度达标。

---

## Quick checklist / 速查清单

写页前：□ 骨架行号已采集 □ notes 不变量已对照 □ dependent_files ≥6（先列目录清单）
写页中：□ 11 章节齐全 □ ≥3 图且有图表来源 □ 无 `L1-L<总行数>` 引用 □ 图中符号已 grep 验证
写页后：□ progress.json 更新且 JSON 有效
收尾时：□ verify_citations 0 失效 □ verify_symbols 0 幻觉 □ 报告含结论 □ 产出已落位
