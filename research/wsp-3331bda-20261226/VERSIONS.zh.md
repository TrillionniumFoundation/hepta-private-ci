# 研究版本、可核对的结论和适用范围

核对时间为 2026 年 12 月 27 日 03:38 UTC。以下提交按来源分别保留。没有从其他分支合并模型或将他人已读样本并入本分支的新确认。

| 项目 | 核对依据 | 影响 |
|---|---|---|
| 神经算子、事件与 NDU | [26eb2d6 的 Hepta Neuron](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-neuron/src)与[零噪声递归](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-ndu/src/recursive.rs) | 事件类型、目标单位、执行权限、统计合并与估计器的适用范围需要分别核验。有限时域递归的结果权限为 DENY_ALL。研究 J 不代表完整随机递归效用 |
| 最新主线研究 | [0767cb0 的六模块核对](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0767cb0774c4ef2829f6b432d2f503ae95d9851e/research/wsp_continuation_20261226_29b5/SIX_MODULE_AUDIT_20261226_ZH.md) | E6 有 43 维 public、33 维质量及 9 维预测，包含 binary64 charges。4,324 个网络参数和 8 个物理参数合计 4,332。HCSN QVI 另有 166 个参数。不同模型不能靠同名算子直接互换权重 |
| 主线 Direct 与 Adam | [同支持对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0767cb0774c4ef2829f6b432d2f503ae95d9851e/research/wsp_continuation_20261226_29b5/comparison/E6_Direct_Adam_Comparison_20261226_ZH.md)及[时钟门](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0767cb0774c4ef2829f6b432d2f503ae95d9851e/research/wsp_continuation_20261226_29b5/clock_scope/audit/E6_Native_Clock_Ablation_Audit_20261226_ZH.md) | 1,386 个 TRAIN 状态，三个 Q 行共用一个 49 维减量。两法都选时刻 4，均改变两个训练动作。首轮 18 组、第二轮 30 组都未过总体门。时钟选择未阻止所有从提交改为继续的反转 |
| 最新 Runtime | [92c904a 的质量包](https://github.com/TrillionniumFoundation/hepta-runtime/tree/92c904ad19a899a29a84b2d2b1113ebe1b9437bf/tools/wsp-quality)与[147 坐标事务](https://github.com/TrillionniumFoundation/hepta-runtime/tree/92c904ad19a899a29a84b2d2b1113ebe1b9437bf/tools/wsp-quality/native147_transaction_v2) | 第三轮七臂条件 FOSD 的 42 个总体包在 [Runtime 记录](https://github.com/TrillionniumFoundation/hepta-runtime/blob/92c904ad19a899a29a84b2d2b1113ebe1b9437bf/tools/wsp-quality/FOSD_HOLDOUT_NATIVE_RESULT.json)中全部返回掩码 30。独立 F64 事务在 147 个坐标中改 87 个，并核对恢复。仅处理抽出的张量视图，gzip 外壳是另一层操作 |

**权重身份一致不代表样本或决策一致。** 主线与本研究的原 E6 压缩归档均为 da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d。主线的第三轮在已查主仓版本中为设计和证明，Runtime 已有数值门记录。主线明细和独立采样没有在这里重新产生。上表只据已发布记录，不能由数值门未过推出总体必然退化。

本次[条件占优试验](e6_dominance/README.zh.md)以原件 Belief 的较高终端分作每个前缀的潜在提交。仅允许从继续提前提交，不改变原本已提交的动作。为每个公开调度单独生成候选，最多改 147 个独立坐标并重载。主线选一个跨调度复用的 49 维共同向量。两项结论的模型输入、可调自由度、参考策略、证据门和泛化要求都不同，不能横向排名，也不能把本次有限面板的正增量当作通过主线的总体门。

[本分支 Runtime](https://github.com/TrillionniumFoundation/hepta-runtime/tree/bc8bd134d7164389ea5a172b03d67cba15c3399d/experiments/weight/wsp-3331bda-20261226)包含独立编译的原生 HIA 组件、事务、恢复与 GPT 对照。实际执行的角色和假设见每份记录。Python 仍承担模型完整前向、评价器、持久化和部分数值求解，尚未提供通用模型内部图发现及在线自动部署。
