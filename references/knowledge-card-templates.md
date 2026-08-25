# 知识卡模板（_module.yaml + 5 卡）

知识卡按源码目录划分模块，放在 `<out>/knowledge/<lang>/<模块>/`。格式与官方 Knowledge Cards 一致：一个 `_module.yaml` 加五张**单行高密度** Markdown 卡。

## _module.yaml

```yaml
schema_version: 1
module_path: <模块短名（英文，如 tokenizers / cache_manager）>
title: <模块中文名>
scope: [<该模块的源码目录相对路径，可多个>]
source_files: []          # 通常留空；仅当模块无独立目录、由离散文件组成时列出文件
depends_on: [<被本模块依赖的模块短名>]      # 方向：本模块 -> 依赖项
related_to:
    - path: <关联模块短名>   # 双向关联（非依赖），如共享协议/事件
```

规则：

- `depends_on` 必须反映**真实**构建/导入依赖方向：Bazel 看 BUILD 的 `deps`，CMake 看 `target_link_libraries`，Python 看 import，Rust 看 Cargo.toml。
- 有意为之的「反向边」（下层依赖上层设施，如 common 依赖 metrics 采集、metrics 依赖业务门面）照实写入 `depends_on`，并在对应内容页说明原因。
- 模块树与源码目录同构：根项目一卡 + 每个一级子系统一卡；子系统内目录职责独立可再分子模块卡。

## 五张卡（每张 1-3 句，单段落，禁止列表废话）

| 文件 | 写什么 | 示例（vllm 分词系统） |
|---|---|---|
| `概述.md` | 一句话定位 + 关键职责 | 「文本与 token 的双向转换层：统一 HF 与 Mistral 两类分词器为 TokenizerLike 协议，支持增量 detokenize 与多进程代理。」 |
| `架构设计.md` | 核心文件如何分工，一句话说清调用链/注册机制 | 「protocol.py 定义 TokenizerLike 最小协议；hf.py 与 mistral.py 分别实现并带缓存优化；registry.py 的 get_tokenizer 按 tokenizer_mode 选择实现…」 |
| `技术栈.md` | 依赖的外部库/框架/语言特性 | 「transformers tokenizer、mistral-tokenizer 库、fastokens 快速编码实现。」 |
| `编码规范.md` | 该模块实际遵循的命名/风格/测试约定（从代码归纳，有据可查） | |
| `特殊配置与命令.md` | 可实际执行的构建/测试/运行命令与环境变量 | |

## 质量底线

- 每张卡读完就能回答「这个模块是什么、怎么组织的、用什么写的、怎么守规范、怎么跑」。
- 命令必须可在仓库中实际执行（从构建文件与 CI 脚本中抄，不杜撰）。
- 禁止空话（如「该模块非常重要」「代码结构清晰」）；无信息可写时写最小事实。
