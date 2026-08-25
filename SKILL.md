---
name: open-repo-wiki
description: Generate deep, structured repository wiki documentation (Qoder RepoWiki-style). Use when the user asks to create/generate/update a repo wiki, organize repository documentation, or produce architecture docs for a codebase. Produces an overview, a catalog plan (spec), source-cited content pages, and per-module knowledge cards under .openrepowiki/.
---

# Open Repo Wiki

为一个代码仓库生成深度结构化 Wiki 文档，产出形态对齐 Qoder 官方 RepoWiki（overview + catalog-plan + 带行号级源码引用的内容页 + 模块知识卡），但完全开源、可在任意支持 SKILL.md 的 agent 环境中运行。

## 核心原则（必须遵守）

1. **先规划后写作**：`catalog-plan.json` 是写作契约（Spec），未经用户确认不得进入批量写作。
2. **零幻觉**：所有行号引用 `file://相对路径#Lx-Ly` 必须来自真实读取过的文件；没读过的代码不得描述其内部行为；正文/图表中出现的类名与方法名必须在仓库中可查证（用 `scripts/verify_symbols.py` 校验）。
3. **领域不变量贯穿**：侦察阶段提炼出的系统级约束（依赖方向、状态机、关键分层）写入 `wiki_plan.yaml` 的 notes，并在所有相关页面中体现。
4. **检查点可恢复**：每完成一页立即更新 `progress.json`，中断后可从断点继续。
5. **广度与深度兼顾**：子系统页引用文件数 ≥6（深度页通常单页引用 10-16 个文件）；只读 2-3 个文件就下笔会遗漏关键子主题（如注意力后端、并行控制器这类旁支系统）。

## 输入参数（从用户消息中提取，缺省值如下）

| 参数 | 缺省 | 说明 |
|---|---|---|
| `<repo>` | 当前工作区根目录 | 要生成 Wiki 的目标仓库（必须是 Git 仓库） |
| `<lang>` | `zh` | 产出语言，`zh` 或 `en` |
| `<out>` | `<repo>/.openrepowiki` | 产出目录 |
| scope include/exclude | 空 | 用户指定的文件白/黑名单（.gitignore 语法） |
| depth | `deep` | `deep`=完整流水线；`pages-only`=仅内容页跳过知识卡 |

## 产出目录布局（镜像官方 `.qoder/repowiki`）

```
<out>/
├── wiki_plan.yaml                 # 干预配置（与官方 /knowledge-plan 格式兼容，可回灌官方 IDE）
├── progress.json                  # 写作检查点：{completed:[], pending:[], failed:[]}
├── generation-report.md           # 收尾报告
└── <lang>/
    ├── meta/
    │   ├── overview.md            # 项目综合概览
    │   └── catalog-plan.json      # 目录规划（Spec）
    ├── content/                   # Wiki 内容页，文件名=页面名，父子关系=目录层级
    │   ├── 项目概述.md
    │   ├── 核心模块详解/
    │   │   ├── 核心模块详解.md    # 父节点也有一页（综述+导航）
    │   │   └── 子页面.md
    └── knowledge/<lang>/<模块>/   # 知识卡（可选）
        ├── _module.yaml
        ├── 概述.md  架构设计.md  技术栈.md  编码规范.md  特殊配置与命令.md
```

---

## Phase 0 — 范围扫描

运行（不要手工替代）：

```bash
python3 <skill_dir>/scripts/scan_scope.py <repo> [--include PATTERN]... [--exclude PATTERN]...
```

脚本输出 JSON 报告：文件总数、语言分布、入口/构建/文档文件清单、建议排除路径。据此：

- 文件数 > 10000：向用户提出排除建议（`**/test/**`、vendored 目录、生成产物等），确认后带 `--exclude` 重跑。
- 非 Git 仓库或无提交：提示先 `git init && git commit`。
- 记下语言分布与关键入口文件，供 Phase 1 使用。

## Phase 1 — 仓库侦察，产出 overview.md

**必读**（按存在性）：`README*`、`AGENTS.md`/`CLAUDE.md`、`docs/` 顶层设计文档、构建文件（`CMakeLists.txt`/`WORKSPACE`/`BUILD*`/`pyproject.toml`/`package.json`/`go.mod`/`Cargo.toml`/`pom.xml`）、主入口文件、`CONTRIBUTING.md`。再按 Phase 0 报告抽样各顶层目录的代表性文件，建立模块地图。

产出 `<out>/<lang>/meta/overview.md`，结构：

1. 一段定位描述（是什么、解决什么问题、规模）
2. **核心能力**（4-8 条，每条一句话点出机制）
3. **架构全景**：一个 `graph TB` mermaid 图（入口层→核心层→执行层→外部依赖，子图分层）+ 一段运行时主干文字
4. **仓库组成**：顶层目录 → 职责的两列表格
5. **工程质量**：语言版本、lint/CI、贡献约定（有据可查才写）
6. **结论**：提炼 2-3 个设计支柱

同时提炼**系统级不变量**清单（候选：模块依赖方向与违反、面/层划分、核心状态机、跨模块复用的关键约束），每条注明来源文件，供 Phase 2 写入 notes。

## Phase 2 — 目录规划（Spec，强制用户确认）

按 [references/catalog-plan-schema.md](references/catalog-plan-schema.md) 产出 `<out>/<lang>/meta/catalog-plan.json`。规划准则：

- 顶层固定骨架：**项目概述、快速开始、架构总览、核心模块详解（含子页）、配置系统/配置指南、API与入口点/协议与API、测试与验证、开发者指南**，其余按仓库特性增补（部署、监控、仿真、客户端生态等）。
- 嵌套不超过二级；父节点页面写综述并导航子页。
- 每页 `prompt` 是写作意图（写什么、分析到哪一层），`dependent_files` 是写作前必读文件清单（6-12 个，必须是侦察中确认存在的真实路径；子系统页覆盖该主题目录的代表性文件而非仅入口文件）。
- 叶子页数量参考：中小仓库 8-15 页，大仓库 20-35 页；宁可页少而深。

同时按 [references/wiki-plan-template.yaml](references/wiki-plan-template.yaml) 产出 `<out>/wiki_plan.yaml`：`notes` 写 Phase 1 提炼的不变量（含来源），`documents` 为页面白名单（title/goal/parent），`scope` 与 Phase 0 一致。

**向用户展示目录树与 notes，等待确认**。用户调整后更新两个文件。这是全流程唯一的强制确认点。

## Phase 3 — 内容页写作（长任务）

**运行模式选择**：

- 叶子页 ≤10：当前会话顺序写作。
- 叶子页 >10：向用户说明预计篇幅，建议用 Goal（长任务）模式执行；无论何种模式都必须维护 `progress.json`：
  ```json
  {"completed": ["项目概述"], "pending": ["..."], "failed": [], "updated_at": "..."}
  ```
  每轮写 2-3 页后立即更新检查点；中断恢复时先读 `progress.json` 与 `catalog-plan.json`，跳过已完成页。

**每页写作流程**（顺序不可颠倒）：

1. **广度采样**：先列出本页主题相关目录的文件清单，确认 `dependent_files` ≥6 个；不足时从清单中补选（同目录的实现族、变体、配置入口优先）。
2. 读该页 `dependent_files` 全部文件（大文件分段读关键区）；必要时补读被引用的其它文件。
3. 按 [references/page-template.md](references/page-template.md) 的骨架写作，硬性要求：
   - 页首 `<cite>` 块列出本文引用的文件（`[路径](file://路径)`）。
   - 完整章节集：简介/项目结构/核心组件/架构总览/详细组件分析/依赖关系分析/性能考量/故障排查指南/结论/附录（关键路径索引）。
   - 每个论点附行号级引用 `[描述](file://相对路径#Lx-Ly)`；行号必须与实读一致，跨段取 `起始-结束`；禁止拿 import 区充当整文件论据。
   - 每个二级章节末尾附 `**章节来源**` 列表；图后附 `**图表来源**`。
   - 每页 ≥3 个 mermaid 图（总览 `graph` + 链路 `sequenceDiagram` + 组件关系 `classDiagram`/分支 `flowchart`）。
   - **符号真实性**：写入图/表/正文的每个类名与方法名，先 `grep -n "def 名\|class 名"` 验证存在；不得凭语义推测命名。
   - 关键组件用表格列「组件 | 位置 | 关键成员/职责」。
   - 结尾有「结论」与「附录：关键路径索引」小节。
   - 深度页 250-400 行；引用 `wiki_plan.yaml` notes 中与本页相关的不变量。
4. 写入 `<out>/<lang>/content/<层级路径>/<页面名>.md`，更新 `progress.json`。

**局部干预**（对标官方 /knowledge 的 Modify/Supplement/Rewrite）：用户说「重写/补充/修改某页」时，只重走该页的写作流程（可带用户给出的新提示与补充材料），更新 `progress.json` 与该页内容，不动其它页。

## Phase 4 — 知识卡（可选，`depth=pages-only` 时跳过）

按 [references/knowledge-card-templates.md](references/knowledge-card-templates.md)：

1. 按源码目录划分模块（根项目 + 每个一级源码子系统；子系统内可再按目录分子模块），产出 `<out>/knowledge/<lang>/<模块>/_module.yaml`。`depends_on` 必须反映真实构建/导入依赖方向（读 BUILD/CMake/import 验证），`scope` 是目录列表。
2. 每模块 5 张卡，**单行高密度**（每张卡 1-3 句话，信息密度优先，禁止空话）：概述、架构设计、技术栈、编码规范、特殊配置与命令。命令必须可在仓库中实际执行。

## Phase 5 — 校验与收尾

1. 运行双重校验（发现失效引用或幻觉符号必须修正后重跑，直至两项全过）：
   ```bash
   python3 <skill_dir>/scripts/verify_citations.py <out>/<lang>/content --repo <repo>
   python3 <skill_dir>/scripts/verify_symbols.py <out>/<lang>/content --repo <repo>
   ```
2. 生成 `<out>/README.md` 目录索引页（按 catalog 树列出所有页面链接）。
3. 产出 `<out>/generation-report.md`：页面数、字数、校验结果、已知缺口（未覆盖目录、低置信页）。
4. 向用户汇报产出位置与后续可选操作（补齐页面、回灌官方 `wiki_plan.yaml`、git 提交 `.openrepowiki/` 分享给团队）。

---

## 与官方 Qoder RepoWiki 的对照

| 官方 | 本 Skill |
|---|---|
| `/knowledge-plan` 生成 `wiki_plan.yaml` | Phase 2 自动生成同格式文件，可拷入 `.qoder/repowiki/` 回灌官方流程 |
| `meta/catalog-plan.json` | 同格式产出 |
| 内容页固定骨架 + 行号引用 | `references/page-template.md` 复刻并增强（新增性能考量/故障排查/附录章节与符号真实性规则） |
| Knowledge Cards（`_module.yaml` + 5 卡） | Phase 4 复刻 |
| （未提供）引用/符号真实性校验 | `verify_citations.py` + `verify_symbols.py` 双校验，实测可检出 LLM 写作中的幻觉符号 |
| 增量更新（代码变更检测） | 不支持自动检测；用户指出变更范围后用「局部干预」重写受影响页 |
| 团队云同步 | 用 git 提交 `.openrepowiki/` 替代 |

## 注意事项

- 不修改目标仓库的任何源码；只写 `<out>/` 目录。
- 官方产出的 `repowiki-metadata.json`（UUID 关系表）是 IDE 内部索引，本 Skill 用 `progress.json` + `README.md` 索引替代，不追求兼容。
- 大仓库控制成本：优先保证核心模块页的深度，边缘目录可合并成单页。
