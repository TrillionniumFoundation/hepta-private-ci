# 最终原 formatter 差异的独立只读审阅

**结论：PASS_IMPORT_ONLY_FORMAT_DELTA，无实质阻断。** 已逐段人工读完全部 29 文件的实际 diff，并从封存的实测源码 ZIP 重建原字节，与最终工作树及保存的 final_sources 逐文件对照。全部变化限于 `use`／`pub use` 的拆分和排序；没有函数体、条件分支、常量、类型字段、权限检查顺序、存储顺序或测试行为的修改。

## 核验数字与方法

| 范围 | 结果 |
|---|---|
| 原源码清单 | 473 个文件，逐项与实测源码 ZIP 的大小及 SHA-256 一致 |
| formatter 活跃范围 | 42 个 Rust 文件 |
| 实际变化 | 29 文件，203 行新增、104 行删除 |
| 原字节未变 | 444 个源码文件，其中 13 个属于活跃范围 |
| 冻结上下文 | 原 policy 加 13 个 qualification 路径，共 14 文件全部不变 |
| 独立读取 | 528 个不同文件，前后 SHA-256 全部一致 |
| 新执行 | 测试 0、编译 0、formatter 0；未运行 Git 命令或更改 ref/index |

独立核验进程 `1a296e9e686-d253-24c8` 实际 succeeded / exit 0。原格式化进程 `1a296e16d28-d253-2463` 的实际状态也已只读核对为 succeeded / exit 0。

29 个文件逐一通过两项对照：

1. 将 import 分组展开成保留可见性、完整路径、alias、self 和 glob 的绑定集合，同一连续 import 区段内的集合相等。
2. 去除这些 import 区段后的剩余源码字节相等；带属性的 import 保留在原字节比较中。原函数体、模块声明、wire schema、错误处理、调用与写盘顺序均保持原样。

使用的 import 分析只接受本次实际出现的有限语法，并结合对全部 diff hunk 的人工审阅。它不构成通用 Rust parser 或新增编译资格。独立生成的完整 unified diff 与原 FMT_DIFF.patch 逐字一致。

## 固定记录与最终源码范围

| 对象 | SHA-256 |
|---|---|
| 原 FMT_RESULT.json | `6478647e6e55350107c7d0f954f21a600bfd7f32ae3e1c1832d7338a4ba9dded` |
| 原 FMT_DIFF.patch | `80fd0d7c3cbe4a11c984ebe2e049c272adf020efe992c2e7929374b99666652c` |
| 最终 473 文件 FINAL_SOURCE_MANIFEST.json | `e8c373d4614c9a407d8600634b4faa0ef27dacb15833f521c13515a4ce1e411d` |
| 原 REPLAY_MANIFEST.json | `e04cad1107cb1f46c68875cd95e44af73014779fb90f8444868b5d5117cca2d2` |
| 14 文件 FORMAT_CONTEXT_INPUTS.json | `a4d8a4e034083b76f89acdbb1cbd5c0bc317e0d2d6eb081c71640a0f7c49e454` |

原 formatter Git blob 为 `bc173bb53fb2e58cf330be747635add9ec95e0a6`；原 policy Git blob 为 `632a7a565ea2e00f3fed63b3ac5494620d96bd1e`。二者按实际文件重算一致，未修改 policy 以扩大或缩小格式化范围。

完整 29 个文件的 before SHA-256/Git blob、after SHA-256/Git blob、大小、行差分和非 import 内容指纹均在 REVIEW_RESULT.json 的 changed_sources 中。其余 444 个文件仍以原实测清单为身份。部分关键最终对象：

| 工作树路径 | 最终 Git blob |
|---|---|
| codex-rs/admission/source_admission.rs | `48e726afd8e390170314776e8f624c536f58f0cc` |
| codex-rs/candidate/credit_update.rs | `da1f0665277435048928e35c155c7706be356787` |
| codex-rs/temporal/training.rs | `c109427bb77ade428d406ec3c0e586d3d1e536ce` |
| codex-rs/temporal/training_run.rs | `cce025aa7699ca34fceeb23345e4b9111796f478` |
| codex-rs/temporal/training_profile.rs | `e0b78b171af169c69577b870bfba0b2159b5ff8a` |
| codex-rs/temporal/training_wire.rs | `362d4aa22b09980e8d2c2321967f4e1cdc5e0140` |

## 实测档案与最终格式化档案分别保留

- 原实测源码 ZIP：1,437,417 字节，SHA-256 `f7147bea21a5576a7b0ac8e165ab683d08c3486033e8834df00460b3953e0097`，Git blob `148ee4f34fb5e28fbab76379ff5b8e9f0eb1cea4`。
- 原完整测试证据 ZIP：2,055,003 字节，SHA-256 `5d44b24113df8b369445fa72ab8d9f88d3650f860443e875da84e19438d5e39d`，Git blob `d3f264a7a005601c3322a89ef4c4fe3e7b7ef3fa`。本次按整个档案字节复核，保持原封存身份；该 ZIP 明确不包含 finalization。
- 最终源码有上述 29 项字节差异，`same_bytes_as_tested=false`。原 `tests_rerun_after_fix_or_fmt=false` 保持不变。此次审阅不把格式化结果重新计为测试，也不重写原测试 ZIP 的资格。

## 独立交付

报告与检查文件位于 `/home/qian-qi/hepta-seven-cell-4f93-combined-format-independent-review-v1`，在原 finalization 目录之外。仅上传以下 Git blob，不更改 ref：

| 文件 | Git blob |
|---|---|
| REVIEW_RESULT.json | `f7ea695ceb3bedbda05b0689b86b0e6fec7baf71` |
| CHECK.py | `fb86ecec308fc5ac2d10087cd040b8c9adccae47` |
| REFERENCE_INPUTS.json | `e7e2520986ae587cc45af94f090f81cf3e99a3fe` |

独立结果 SHA-256 为 `a654b42c4ca4ae217c58b2adb85c85ac222f27a2878936e64ed46d2af73dcf71`。本结论只覆盖这次固定格式差异；此前各切片关于生产权限、真实轨迹、采用、收益和 RSI 的未闭合边界不受影响。
