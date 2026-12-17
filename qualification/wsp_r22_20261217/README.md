# R22：Weight-Space Programming 持续研究

本目录汇集实际 checkpoint 分析、最新方法复现、严格数值推导和 HeptaRuntime 原生编辑的证据。当前主报告为 [REPORT_ZH.md](REPORT_ZH.md)，逐项验收及下一依赖为 [BLOCKERS.json](BLOCKERS.json)。

## 结果导航

| 目录 | 内容 |
|---|---|
| [current_model_audit](current_model_audit/FROZEN_GRAPH_MAP.md) | pocket4 实际模型图、服务调用链、当前 CI 七份研究源码与 joint-law 最小接口 |
| [library_contracts](library_contracts/README.md) | 固定官方 wsp-toolkit 原语复现、数值/保护/预算边界及精确序列化修复 |
| [msp_protected_ridge](msp_protected_ridge/README.md) | MSP 原始 protected-ridge 程序的六类八次真实调用与独立有理数对照 |
| [scan_final_recovery](scan_final_recovery/README.md) | 原 SCAN final64 任务完整恢复、全部直接/训练候选结果与数据暴露边界 |
| [reachability_exact](reachability_exact/README.md) | 原四态缓存的精确有理向外界、共享第一层编辑结构和 factor-gauge 反例 |
| [ndu_terminal_control](ndu_terminal_control/DERIVATION.md) | 原 256 条记录重算、统一混合排除、固定前缀下的全局价值/风险约束 |
| [cloud](cloud/README.md) | 正式 HeptaCompute readiness 与固定 registered-target 诊断 |

## Runtime 中对应的已发布实现

- [HIA 精确 dyadic guard](https://github.com/TrillionniumFoundation/hepta-runtime/tree/4ca2988afadccad7715d2bf00002d4cdbfc197c0/examples/wsp22/dyadic_linear_guard)：590 个资格案例。
- [HIA 有限原生合成](https://github.com/TrillionniumFoundation/hepta-runtime/tree/e4508f53bb5e1b7f677d58bfefb7c682b37902fa/examples/wsp22/dyadic_synthesis)：原生生成、检验和选择，285 个案例、6591 个候选。
- [真实 m1 事务与恢复](https://github.com/TrillionniumFoundation/hepta-runtime/tree/15be6ff43979a50f2dbd272d362f06a4d8af0d98/examples/wsp22/agent_transaction)：22 项宿主故障检查、原实际预算验证和完整 SHA 逆向恢复。

每个子目录保留自己的源、协议、执行记录、数值范围与 manifest。数学/工程资格与模型质量使用不同的样本单位；原公开或已使用数据不重新获得未暴露 holdout 身份。原科学任务的执行不确定性按其原 key 恢复，不以换名重跑抹去历史。

当前仍在推进实际数据恢复、原 MSP 小任务、joint-law 权重候选、实际 factor/ACT 数值条件和完整 P1 CI。主报告会随可核验结果更新；本目录没有声明所有原目标已经完成。
