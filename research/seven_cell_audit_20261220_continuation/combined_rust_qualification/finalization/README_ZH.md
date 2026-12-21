# 七 crate 组合门禁后的 fix / fmt 封存

## 实际执行与结果边界

此包保存组合门禁之后的原 fix / fmt 执行记录及格式化 overlay。已经通过的 774 项常规测试和 1 项独立 cold 测试，对应原 combined_sources.zip；格式化后没有重跑测试。原已测源码、最终格式化源码、格式化上下文和实际日志分别保留。

| 实际命令 | 退出码 | 墙钟 | 原已测输入变化 |
|---|---:|---:|---|
| 首次 scoped just fix | 101 | 0.056973954 秒 | 0 |
| 修正本地 Git 识别后 scoped just fix | 0 | 15.875488987 秒 | 0 |
| 原仓 just fmt | 0 | 2.791795256 秒 | 29 / 473 文件 |

首次 fix 的失败原因为缩减目录的本地 Git 排除规则使 cargo fix 未识别 VCS。重试保留同一个 synthetic baseline，只调整生成目录排除规则；没有修改测试输入或远端产品历史。成功 fix 原日志仍含 4 条 Clippy warning，并非零警告通过。两次 fix 均没有改动受清单管理的 473 个文件。

原 formatter Git blob 为 bc173bb53fb2e58cf330be747635add9ec95e0a6，原 frozen-artifact policy blob 为 632a7a565ea2e00f3fed63b3ac5494620d96bd1e。fmt 只对 42 个实际选中的活跃 Rust 文件执行；29 个产生差异，合计 +203 / -104 行；其余 444 个原输入保持原字节。14 个原格式化上下文文件未改变。原 FMT_DIFF.patch、逐文件 before/after identity 和最终 473 文件清单均保留。

## 三组来源

已测试源码 ZIP 保留原 SHA256 f7147bea21a5576a7b0ac8e165ab683d08c3486033e8834df00460b3953e0097，原测试清单 SHA256 e04cad1107cb1f46c68875cd95e44af73014779fb90f8444868b5d5117cca2d2；证据树为 b4d02292fda201844d5445d44c7ce334f47b6e31。该测试输入不会被格式化后的字节替换。

29 个最终文件在 repository_overlay/ 下按真实仓库路径单独提供。映射由固定研究分支 d83101a2a45c6aa6a2092c1bbd3917bb28e02472 的 Git 树核对，并在封包时把每个原源码 Git blob、before SHA256 与已测 ZIP 逐项匹配；after Git blob 与 FMT_RESULT、磁盘原文件及最终 overlay 逐项匹配。

| 资格 workspace 路径前缀 | 仓库路径前缀 | 改变文件 |
|---|---|---:|
| codex-rs/candidate/ | research/seven_cell_audit_20261220_continuation/rust_cell_head_candidate/ | 8 |
| codex-rs/admission/ | research/seven_cell_audit_20261220_continuation/rust_cell_source_admission/ | 3 |
| codex-rs/temporal/ | research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/ | 16 |
| codex-rs/hepta-neuron/ | codex-rs/hepta-neuron/ | 2 |

14 个 formatter context 是原 policy 与 13 个冻结 qualification 路径，放在 formatter_context/，每个原 size/SHA256/Git blob 都核验。它们是 fmt 所需的历史上下文，不是新学习数据，也不是原 473 个测试输入的一部分。

## 包的使用

finalization_evidence.zip 包含所有 finalization 原记录、保存的 29 个最终源码副本、实际执行的 fix/fix-retry/fmt 脚本与输入、原测试 ZIP、原测试清单、context、映射、独立差异和封包清单。没有归档 fresh 工作目录的 .git、target、缓存、工具二进制或凭据。

final_workspace_sources.zip 单独提供最终 473 个 workspace 文件及 14 个 formatter context，共 487 个 payload，附 FINAL_WORKSPACE_MANIFEST.json。该包明确标注 tests_rerun_after_finalization=false；它使用独立的最终清单，不冒充原 REPLAY_FRESH.py 的已测输入包。要复现既有测试证据，仍使用原 combined_sources.zip 与原入口。

封包只读取已完成的记录和文件，没有调用 tests、native、fix 或 fmt。两份实际 ZIP 均在生成后逐 payload 读回校验；所有原记录、context、最终源文件在封包前后保持同一字节。整个资格仍限定于七 crate 的缩减 workspace，不是全 monorepo、第二 kernel、HIA 产品派发或 RSI 已实现的证据。
