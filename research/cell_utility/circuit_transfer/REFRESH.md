# 两仓复查，观测至 2026-12-26 07:10 UTC

[初始结构和语义审计](AUDIT.md) · [主线增量](main20.json) · [Chain 新根集合](latest_chain_heads.json)

Hepta 主线由 1ff1797 更新至 [e0f1509](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/research/wsp_continuation_20261225_3b67/README.zh.md)。按[增量复算](incremental.py)核对 Git 树，80 个新增路径，2 个更改，均在 research。非目录路径现为 19,791，其中 Rust 6,970、HIA 26，根 0657b009ebbe75be9d0fffa84081739d182ce3fa。Chain 主线仍为 [660e56d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。

| 上游研究记录 | 会改变什么判断 |
|---|---|
| 主线 WSP 第 20 节报告 1,386 行 4×48 GEMV 完整输出、93 项停止阈值 API、32 项继续区间、HIA 三偏置距离 32 份参考与 64 次 Core、64 次原生 | 数值核验覆盖继续扩大，仍需把共享参数在 128 个世界的终局与安装后行为对齐。上游记录有一次 Colab 固定源码 I/O，本分支未使用该运行资源 |
| [策略约简](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7c85e50f27d2b76285e895733a959f47b7901073/research/cell_utility/budget159/essential/duration/README.md)在新生成的 4,096 个环境中有 30 个可删观察，终局动作相同 | 仅说明部分查询可省。学习出更强学生仍需考查最终质量 |
| [八进程换根](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a1d5899e1d53f4d048ef5dfc04b286f6770abe1d/research/cell_utility/neuro_joint/relay/direct_bitstar/FIRST.md)报告 6,144 个实际版本，固定与轮换的最忙端平均四波 13,988.11 与 5,046.30 字节，共享命中率均为 .804388 | 轮换可降低单端峰值。此证据来自预建本地连接，不能代表公网各个所有者的延迟与自治 |
| Chain [分支复核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7d287179c26b283c5ac4eca216e5a09e5b22c3a6/qualification/trajectory-useful-learning/public_fit_next.md)与[新的归档查询预案](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0b871d53fad56166e2f0a2c1995de5c2c0ae0fca/qualification/trajectory-useful-learning/public_fit_dispatch_protocol.md) | 即使校验执行正确，学习查找策略仍须优于完整目录、频次、单专家等可用对照。预案不能记为实验完成 |

本分支另行读取了 427 个可见 Chain 分支对应的 425 个提交、423 个根树，覆盖相关目录及清单，按[独立匹配与最小覆盖证明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4adc89b9881ab1b29d7302a81c84b6fec6878a8b/qualification/trajectory-useful-learning/circuit_transfer/SLOTS.md)重新得到 31/60 上限。此次已经独立重跑了匹配，取代初次审计中只核对根的状态。没有用曝光的模拟样本补足 29 个位置。

与上游并行的开发保留在各自分支。表内上游运行数字依据原报告，本分支独立实验均另列命令和结果。主线变更、公开分支数量及 CI 状态均是有时间边界的观测。
