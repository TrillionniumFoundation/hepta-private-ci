# Hepta 与 Chain 的研究和开发进度

2026-12-26 10:37 UTC 主线复查，两个仓库均公开。所有本轮实验使用公共模拟、合成控制或源代码。新分支仅用于研究。原始任务、真实用户输入、内部推理、设备信息和权重均不作为公开提交。

## 核对了什么

| 范围 | Hepta | Chain |
|---|---:|---:|
| 固定主线 | [da9e4800](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/da9e4800954dba524804a4e5ad93ca60c29af66e) | [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e) |
| 分支名 / 不同头提交 | 5,905 / 5,901 | 429 / 427 |
| 主线文件 / 不同 blob | 20,263 / 19,308 | 41,872 / 29,470 |
| Rust / Python 路径 | 6,970 / 2,352 | 1,829 / 1,830 |
| 深入核对 | hepta-neuron/src 全部 99 个 Rust 文件，共 29,896 行。模块登记、Cargo 绑定及模块文档索引 | [18 个模块](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/43e334ae6c0b496b0ed9b8f181393a398e1dc893/qualification/cell-routing-20261226/AUDIT.md)中 39 项操作的 259 个符号引用，80 个文件 |

[目录证据](inventory.json)来自 GitHub 插件分页和子树遍历。分支摘要逐行按分支名、制表符、头 SHA、换行构成。文件摘要逐行按路径、制表符、字节数、制表符、blob、换行构成。均按字符串排序后拼接，以 UTF-8 计算 SHA256。未遍历每条分支的全部历史。分支扫描期间其他工作在前进。主线索引覆盖全树，内容审查集中于学习路径。读回的 99 个 Rust 和 3 个登记文件均重算 Git blob 与主线比对。未把索引计数或文本匹配算作功能通过。

## 主线上的实物和接口约束

[模块登记](../../docs/modules/MODULES.json)的 40 个模块均有来源根、技术文档，51 个 Cargo 映射都找到清单。只有 objective.compiler 和 cognitive.store 标注 production_implementation。[状态文档](../../docs/STATUS.md)保留保守的能力基线，不能把它当成所有开发分支的能力测量。

| 接缝 | 可直接复用 | 需要额外证据 |
|---|---|---|
| [神经元](../../codex-rs/hepta-neuron/src/sparse.rs)和[共享编码](../../codex-rs/hepta-neuron/src/shared_encoder.rs) | 时间状态、Q24 驱动和同一次不可变特征分发 | 宿主发布状态、来源和版本，普通 Agentd 实际消费 |
| [Cell 群](../../codex-rs/hepta-neuron/src/cell_population.rs)、[恢复](../../codex-rs/hepta-neuron/src/cell_inference.rs) | 原定义表、见证和时钟，结果未知时保留已准入事实 | 活租约、截止时间、旧证据与当前身份的重验 |
| [统计](../../codex-rs/hepta-neuron/src/head_learning_contract.rs) | 绑定编码、语义、归一化、目标、先验和代次，允许显式动作置换，拒绝重复样本 | ≤64 特征、≤16 动作、≤65,536 行，偏置末列、RHS 动作优先。不能直接接收首轮 108 至 588 维非偏置特征 |
| [读出](../../codex-rs/hepta-neuron/src/cell_head.rs) | 输入至多 4,096，Q24 系数和输出幅度至多 8，累加后向零截断 | 还要求 value 与非负 uncertainty 两行、摘要与代次，只有 logits 的回放没有满足完整接口 |
| [编辑](../../codex-rs/hepta-neuron/src/weight_edit.rs)和[更新](../../codex-rs/hepta-neuron/src/cell_update.rs) | 固定特征上的仿射约束和有预算的不可变提案 | 最小改动、候选选择、安装、撤回和后续受益分别验收 |
| [非线性任务头](../../codex-rs/hepta-neuron/src/task_head_native.rs) | 固定张量和特征身份的受限推理 | 任务分类无执行权，也不等于隐藏层在线训练 |

主线 [E6 独立留出](../wsp_continuation_20261225_3b67/e6_fresh_holdout_prepare_v1/actual_public_v1/RESULTS.zh.md)已完成 1,024 对世界。独立评价下混合目标增加 0.008822，同时均值下降 0.011766。六组均值都下降，预设统计门未过，原结果为 INCONCLUSIVE。[直接编辑与 Adam 记录](../wsp_continuation_20261225_e044/direct_vs_training_v1_v3/README.zh.md)保留追加残差、原头修改和负结果，不能把头部 Adam 当成全网 BP。

## 并行研究的新增量

- [e814](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18a43252fd1e8d2063bc9a665b0e61470d68f98a/research/cell_utility/neuro_joint/README.md)已有分片、Rust 状态与 HIA 消元的局部连接。[可撤销读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18a43252fd1e8d2063bc9a665b0e61470d68f98a/research/cell_utility/hia_online/README.md)的对角解适用于单一状态激活。分支随后前进到 [1920cd1b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1920cd1bcef7788cdbc4c03ff0dcd5fc8877846a)，此处未重复其原生运行。
- [e175](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd144b96d5b457be18cc000c1a712e29fef4daa0/research/cell_utility/circuit_transfer/INDEX.md)保留同一操作者四设备、树消息、重放及同预算对照。[960 个精确编辑请求](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd144b96d5b457be18cc000c1a712e29fef4daa0/research/cell_utility/circuit_transfer/INTEGER.md)有 840 个直接冲突，仅 72 个可行，主条件 0/20 通过。本轮从该提交取出 hard_exact.py、integer_edit.py 和两份测试，核对四个 Git blob 后执行 `python3 -B -m unittest test_hard_exact test_integer_edit`，9 项通过。未将其当成重新训练 960 个请求。[速度复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd144b96d5b457be18cc000c1a712e29fef4daa0/research/cell_utility/circuit_transfer/SPEED.md)在相同三遍门槛上记录 Adam 第 29 步 187.87 ms，直接法 377.41 ms。分支后续[角色实验锁](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7395c8733d5421c08f43b4e49f5fb06eff22ebe8)与本研究分开。
- [#8811](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8811)有多头、simplex、MEM 和来源锁定，基于另一研究分支，观察时主阻断 CI 失败。[#8795](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8795)提供迟到信用和原始父参数证据。[#8806](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8806)的九候选仍选原静态模型，观察时该提交三项 CI 取消。[#8809](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8809)为 Rust 整合候选，当时尚有排队项目。它们都没有合并证明。
- 本轮[跨教师复验](ROUND1.md)在固定头和有限交互上发现平均优势，但没能满足全部保持和强对照条件。[链侧独立计数复核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/846a7cdb53a23ac62e36ef532843aa224556ea0a/qualification/cell-routing-20261226/README.md)确认这不能作为支付证据。

## 尚未闭合的端到端条件

只有可授权导出的行为和实际结果才进入端侧学习。真实使用还缺同意与撤回执行、提供方训练许可、来源真实性、私有数据的跨域隔离、训练者控制关系、独立盲测、模型安装读回和长期效用。现有研究不能直接改变主线的模型选用、支付、共识或生产开关。这里仅处理公开模拟，未操作用户账号。初次审计时未连接原生 Rust 或 HIA 编译器。随后已从固定源码[重建 HIA 并执行全头复核](HIA.md)。当前未运行全仓 Rust 编译和测试。
