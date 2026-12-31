# 当前 main 的 Cell 与 PFT 接口源码补充审计

2026-12-31。固定 `hepta-private-ci@d321a7b47afde4d6a5f220e1c0631d5949fdc642`，直接完整读取四个实现文件，共 42,202 字节；各文件本地 Git blob identity 与 GitHub 返回值一致。本项是源码静态审阅，没有新增运行或修改这些接口。

## 当前源码确认的接线状态

`cell_mixed.rs` 的 `CellMixedKernelV1` 与对应 checkpoint enum 仍只有 Sparse、Temporal、TemporalV2；`step`、frontier 和恢复分派完整覆盖这三个变体。这里没有 HCSNStem 变体。因此“该 mixed kernel 尚未包含 HCSNStem”现在有本次固定 main 源码依据，不再仅依赖旧审计文档。这不等于否认其他路径已有独立 HCSNStem 实现。

`cell.rs` 的 `decide_cell` 调用当前 kernel、完成 calibration 和资源检查后，从允许候选中选取最大正 activation，平局按既定顺序处理，输出选中项为 1,000,000 ppm 的 one-hot policy。`ndu_snapshot_digest` 被放入 tick 绑定身份；这个函数没有执行完整方差 NDU 的全局资源分配。过期、资源超限或校准拒绝会保留 Abstain。这是具体入口的现状，不是整个仓库不存在其他 NDU 研究求解器的断言。

## PFT 候选和分片是真实实现，但其验收对象要准确

`pft_boundary_candidate.rs` 已实现绑定、固定 handoff 解码、完整参与者及参数计数、终态/预算、候选 payload、保留证据和 lineage 一致性，再交给现有 artifact owner 发布。它要求 2–16 个逻辑 owner；四份求解/线性/forward/worker 记录各不超过 1 MiB，候选 payload 不超过 64 MiB。该模块明确把数学线性检查和部署后的非线性 forward 交给 admitted host 独立验证；本函数核对保留记录的身份和声明，不重新解释或计算残差。调用 `prepare` 成功不能替代求解正确性、独立任务性能或生产激活。

`pft_parameter_shards.rs` 已实现 F32/F64 小端分片、预先固定的模型布局、每个 owner 的连续编号、总参数覆盖、每片至多 64 MiB、有限长度完整读取及内容身份对照。`VerifiedPftParameterShardsV1` 表达已经核对所给读取流，不保证这些分片将来能被发现/取回，也不验证 tensor 数值语义或独立效用。该模块不打开远端路径、不存储分片，也不赋予激活权。

由此，近期工程路径可准确拆成：固定 checkpoint/布局/观测 → 真正数学求解及独立 forward → 已有候选/分片发布 → 独立任务评价 → 采用与后继消费。当前文件已经覆盖中间的身份和发布环节；它们没有自动关闭两端的观测、求解、效用及真实网络可用性。

## 固定来源

| 文件 | Git blob | 来源 |
|---|---|---|
| cell_mixed.rs | a82bb75106c6b684bfc8e6d595aa79dbb1097e17 | [当前 mixed kernel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/codex-rs/hepta-neuron/src/cell_mixed.rs) |
| cell.rs | 6d73fd5a3aca796a641265f447b0e9567698573d | [当前 Cell 决策入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/codex-rs/hepta-neuron/src/cell.rs) |
| pft_boundary_candidate.rs | a8c6982c199c69b6594e17ac9e304d6845e00c41 | [PFT 候选绑定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs) |
| pft_parameter_shards.rs | 0d85e9f710ca1d6f7f1244eb573aebee4f4b9c1c | [PFT 参数分片](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs) |

四份源码取得记录保留在本轮证据目录，报告只发布准确实现边界与固定来源，不重复发布这些原仓文件。
