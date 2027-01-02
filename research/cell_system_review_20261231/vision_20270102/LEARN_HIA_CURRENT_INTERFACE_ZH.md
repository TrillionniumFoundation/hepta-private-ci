# 现有 LEARN HIA 接口与下一条真实学习链

固定源码：47fdfaeba6d0ded3531f61427654b7a1766bfb77。本增量接续既有七族实验计划；八份完整源码读集另存。本次没有执行模型、编译或原生资格。

## 已有实现

plasticity.rs 已导出时间对齐的 TemporalCreditContractV1、TemporalEligibilityActionV1、TemporalFeedbackV1 和 FrozenTemporalCreditProposalV1。已有 Routed、Shuffled、Scalar、NoEligibility 四种对照。冻结接口拒绝截止后的反馈，只交付因果前缀；完整审计接口的 transcript_digest 可含未来记录，源码明确禁止用作截止时刻的特征或选择信号。

real_time_credit.rs 区分 reward discount、state response、parameter update interval 和 eligibility decay 四时标；动作、结果发生、反馈可见、截止分别记录。时机函数只计算条件，机会的持久消费仍归原 owner。

| 已有 native 操作 | 入口与边界 |
| --- | --- |
| 时间信用累计、组投影、L1 限制 | temporal_credit_native.rs 的 Accumulator，op 1/2；host 保留身份、排序和可见计数 |
| 时间衰减 | real_time_credit_native.rs 的 decay，op 3；Q48 工作精度、Q24 输出及范围检查 |
| 奖励加权 | weighted，op 4；按结果发生时刻折扣，保持符号和幅度边界 |
| 状态响应 | blend，op 5；保持凸区间和端点语义 |
| 更新时机 | due，op 6；只接受规范 0/1，非法哨兵不能当 true |

封装均调用 codex_utils_hia_native::neuron_temporal_credit。frame 的版本、长度、保留字、输入回显和输出界已有检查。代码连接不等于本次重新取得了全部后端资格。

## 内核适配仍有具体工作

通用 EligibilityTraceSampleV1::from_checkpoint 接受 SparseCheckpoint。时间信用允许显式输入向量，但声明不自动变成 HCSN 或 Gaussian 的有效参数信用。

Sparse 继续绑定原 checkpoint 与动作。HCSN 须从真实连续状态、reset/事件历史和可编辑参数组构造信用；局部导数要明确事件边界与数值近似，扰动或解析差分要记录观测和费用。Gaussian/Phase/Pair 须绑定模型、联合后验和同历史迁移；本轮反例说明旧后验读出未必足以恢复编辑后状态。Program/事实记忆的离散变化沿原 artifact 路径处理，不能假定连续权重 delta 描述全部更新。

这些是共同 Cell 协议下的适配器，不是新的最终效用主体。已有投影、衰减和 L1 算术应直接复用。

## 下一条完整实现链

1. 选择一种已资格核和一个可重放任务。沿原 action receipt 取得动作时 checkpoint；独立 observer 提供 outcome 和可见时间。冻结 model、generation、group map、clock domain/boot、截止与编辑 mask。
2. 用现有时间信用产生组 delta，补对应内核的真实信号来源。以四种已有 arm 和明确的符号反转对照，在相同更新次数、范数、算力和信息权限下比较。
3. 经 CellUpdatePortV1 从原 base bundle 生成实际 artifact。changed_parameters 与 candidate_artifact_digest 仅是声明；须核内容、mask 外保持、格式、可解释参数变化和同历史恢复。无有效更新走 NoUpdate。
4. 经 AgentdLearningPlasticityProducerV1 接到原长期 runtime owner。该 façade 没有 writer、trust root 或采用权限。SharedParameter 路径明确使用 Unix milliseconds，不能直接传入其他接口的 Unix microseconds。
5. 经独立评价与 Selection20 产物绑定，由下一不同 run 冷读确切候选字节，产生行为与独立效果。编辑、迁移、调用、通信、验证、失败和恢复费用全部计入。

## 两个任务出口

连续预测沿已有 HCSN 视频 V2 入口，保留复制和参数/成本可比的 MLP，比较向量、标量、错配及无 eligibility 的学习曲线。现有六个 test captures 已进入开发报告；新机制的确认采用独立任务或预先注册的新鲜确认流，不能重命名旧开发集。

共享隐环境控制沿已验证的完整窗口后验，绑定联合 law、固定未来端点、原风险账本和行动 owner。先比较同信息的精确 Bayes/解析控制，再检验有代价的学习更新。输入恢复、数学 fixture 和真实新任务分别计数。

先完成合法更新与合法 NoUpdate 的完整恢复，再扩大细胞数和代次数。同一起点和预算下，新改进程序更能产生有用后继，才进一步支持改进能力自身提升。
