# 固定增量审阅：typed Cell 的不可变更新提案

## 范围与结论

本稿只读核对固定提交 `f49b329c57c5ac812d5a6dbf1a5c3675b64e538c` 中的三个 Rust 文件。实际功能变更来自 `a48f144ecdaebee5101a392977599cf834d54e28`。三份完整源码均已取得，重新计算的 Git blob 身份全部匹配；未运行 Rust、训练或持久状态实验，也没有把新增测试函数计入此前 363 项执行回执。

该变更把既有 `propose_cell_update` 入口泛化为 `K: CellKernelV1`，同时要求 `CellDefinitionV1<K>` 与 `CellStateOwnerV1<K>`。因而 Temporal V2、角色绑定核和 mixed 核可以经过同一更新提案准入。原请求和候选检查保留，没有在入口里添加训练算法、权重安装或自动采用能力。

## 源码中的实际约束

- 请求绑定 cell scope、定义摘要、基础 bundle、源 frontier、原代数及恰好下一代数；数据、credit profile 和可训练 mask 的摘要不得为空。
- 数据字节数、训练步数、报告耗时和报告工作空间有显式预算；可训练参数列表非空、至多 1,024 项、无重复，并以有序编码核对 mask 摘要。
- 调用 learner 后重新读取 owner；scope、定义、frontier 和 writer epoch 必须保持，否则拒绝候选。
- 候选必须回填对应身份、非空产物摘要、非空且无重复的允许参数子集，以及预算内的执行统计；不得请求额外权限。
- 返回值是 `NoUpdate` 或不可变候选，入口没有将候选安装为 live weights，也没有改变持久检查点。这里核对预算字段，不等于该函数独立测量并证明真实物理训练成本。

这些条件继续给直接权重编译器、局部 BP 或其他 learner 提供共同交付接口；本次泛型修改并没有解决目标值如何获得、候选任务质量如何检验或如何安全 adopt。

## 三个新增测试函数的覆盖意图

新测试分别覆盖 Temporal V2、role-bound V2 以及 mixed journal。fixture 先提交两次真实测试推理，使 Q61 状态含非零小数部分，而 Q24 投影仍为 `[0,0]`；随后比较提案前后的完整持久镜像和 reopen 后的镜像。

测试 learner 返回预设 `NoUpdate`、合成候选或非法 authority wire；不是一个实际训练器。代码列出 18 类非法请求、14 类非法候选和 8 个权限位控制，另检查修改定义及混用兄弟分区的拒绝。成功候选也没有被 adopt。三个函数旨在保护分数状态、角色封印、代数和各 mixed 分区在提案过程中的不变性。

本次读取的变更集合没有独立核对到这些新增测试的执行回执，因此不能由三个 `#[test]` 推断套件已增加为 366 项通过。此前 363 项的结果仍只对应其原冻结执行身份。

## 固定来源

| 文件 | 已重算匹配的 Git blob |
|---|---|
| [cell_update.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-neuron/src/cell_update.rs) | `dd23689e9dc2bd1fb8adda51b5ed2508acb15a8d` |
| [cell_temporal_v2_mixed_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-neuron/src/cell_temporal_v2_mixed_tests.rs) | `b921b0c26798a8be4ad959bf06159acc1eead910` |
| [cell_update_typed_journal_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-neuron/src/cell_update_typed_journal_tests.rs) | `3ee56f7902f9f3db9646ae7d7983867d699bfd24` |

本稿未改上述源文件；更晚主干、MEM owner、Cell 全宽 HCSN provider、实际更新采用及自然模态宿主闭环不在此增量的完成范围。
