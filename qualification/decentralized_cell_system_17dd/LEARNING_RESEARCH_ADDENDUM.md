# 补充研究：可编辑性、多 teacher 学习与神经回路

本记录补充 [主审计](README.md)，所读资料截至 2026-12-02。以下区分论文结果、实际仓库源码与本项目的设计推论；没有启动新的模型训练或 WSP 搜索，也没有将论文结果记成本系统的性能。

## 1. 应把“可编辑性”设计成结构目标

[Training Vision Models for LLM-Driven Weight-Space Programming](https://arxiv.org/pdf/2611.26408)（2026-11-19）提供了与本项目直接相关的证据。其 Edit-Ready Training 在前期模拟 head 编辑，再把编辑后误差反向传播到网络；后续 LLM 编辑阶段禁止梯度训练。因而它支持“提前设计或训练便于局部编辑的表示”，并不是从头到尾取消 BP。其视觉分类/重标记协议不能直接外推到本项目的长期 agent 学习。本次核对了论文方法段与公开摘要，未复现实验。

对 Hepta 的设计含义是：固定 feature ABI、受限的可写 head、明确保留参数、可求解的局部目标和真实新旧对照，应成为 Cell 的基本接口。跨 Cell 组合之前，要知道输出是什么，而不只是知道它是某个长度的向量。闭式 readout 已提供一个可用实现，但表示空间中新概念的形成仍需要另一套学习机制。

“权重编辑”也不是“零梯度”的同义词。例如 AlphaEdit 官方 [compute_z.py](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py) 在优化目标隐向量时使用 Adam、`loss.backward()` 和 `opt.step()`。参数矩阵的最后一步有解析更新，不代表整条编辑流程没有反向传播。本次读到的是该官方文件的 main 页面；未将其冒称为固定版本的完整独立复现。

## 2. 会话状态更新与长期模型学习需要不同账目

[TTT layers](https://arxiv.org/html/2407.04620v4) 将隐藏状态本身作为模型，内层更新是自监督梯度步骤；论文还明确讨论外层网络对这个更新过程求导。[Titans](https://arxiv.org/html/2501.00663v1) 的神经记忆包含梯度、动量和衰减，并利用矩阵运算及 scan 并行化。它们为快速可变记忆提供了具体路线，也显示“更新能写成前向算子”与“学习过程不再需要梯度”是两件事。

在本项目中，至少要区分三种变化：

| 变化 | 合理持久化范围 | 独立判断 |
| --- | --- | --- |
| 单会话/用户的工作状态 | 精确的来源、状态版本、作用域与有效期 | 是否改善当前上下文处理；是否允许跨用户使用 |
| 一个 Cell 的局部参数 | 父 artifact、训练数据与固定目标、实际更新收据 | 是否泛化、是否保持原能力、是否值得采用 |
| 共享表示或回路结构 | 新 feature ABI/图版本、依赖与重新计算策略 | 哪些旧缓存/统计已失效，新增结构是否真实增加有用能力 |

将三者都记成“训练了一次”会重复计算工作，也会掩盖用户私有状态被带入共享模型的路径。短期状态有效并不自动意味着长期参数已获得新能力。

## 3. 多 teacher 的正面证据与仍缺的环节

[ACLArena](https://arxiv.org/html/2609.23989v1)（2026-09-21）的一个方案先用多域轨迹训练共享基底，再冻结它，为各阶段保留经 RL 训练的 LoRA 专家；推理使用执行上下文中的交互环境选择专家。这提供了“共享基底加隔离专长”的实证支持。它的路由并不是从零自发发现任意神经拓扑，也不是一个无前期训练的系统。本次重点核对了方法第六节及其上下文。

[Continual Policy Distillation from Distributed Reinforcement Learning Teachers](https://arxiv.org/html/2601.22475v1) 在 Meta-World 中把分布式专门 teacher 蒸馏到带 MoE 和 replay 的中央模型。它支持专长汇集和保持策略；实验中的中央学生与去中心化共识训练、全球贡献奖励有不同的信任与计算假设。不能把其结果称为所有现有大模型长处已被统一。

对本项目，更具体的路线是按真实工具环境、输入语义和任务族形成可比较的 Cell family。先在各自任务中学会有用策略，再评估路由和共享。互相冲突的行为不必强行写入同一组参数；可保留专家残差，并在合适的真实上下文中选择。不同 tokenizer、动作空间或 feature 坐标下的权重不能只靠名称相同就平均。

仅被动模仿也有一个确定的限制：[DAgger 原文](https://proceedings.mlr.press/v15/ross11a.html) 讨论了动作改变后续观察分布的 imitation-learning 问题。Cell 一旦自己采取不同动作，就可能遇到 teacher 日志没有覆盖的状态。因此需要来自实际环境的独立结果，或在 Cell 所到状态上的新、被允许的 teacher 反馈；不能把 teacher 轨迹上的低拟合误差等同于独立执行成功。

这不是“不可能融合能力”的证明。它说明应评估可检验的能力组合，并在不调用外部 teacher 的推理条件下测试自己的系统。更多用户提供更多覆盖与并发资源是否改善质量，仍要由任务分布、重复率、表示容量、选择规则和成本共同决定。

## 4. 仓库已有三因子 plasticity，但生产来源未接通

在已发布 `64b790b87e799adfa184652a9a32020ff10b4a1d` 中，
[plasticity.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/64b790b87e799adfa184652a9a32020ff10b4a1d/codex-rs/hepta-neuron/src/plasticity.rs)
（Git blob `214926801c933008e3f376ef2edc7e0201ac1609`，SHA256
`31efd0443c1417b7c618ac13ce554d0c48ba9b2683e61227386ad1557441deb4`）实现了有界三因子统计：先将 eligibility 与 modulator 分别投影到参数组，形成乘积更新，再施加每组和全局的 trust-region 上界。该模块明确不读写被选参数，返回 `DENY_ALL`。

本次对该固定提交的 `codex-rs` 运行精确 Git 文本搜索：`IndependentModulatorV1` 的生产引用仅见类型定义、getter、积累/校验/摘要与 re-export；字面构造见其测试文件。字段私有且无生产构造器，也没有找到对 `accumulate_plasticity` 的外部生产调用。此结论限定于这一固定提交及该精确 API，不声称其他所有 plasticity 路线不存在。

因此不能把当前这套算子说成已在用户轨迹上进行真实在线参数学习。下一接口应从真实结果 owner 得到有明确定义的学习信号、保留其来源和时序，再进入实际参数更新与候选采用。直接增加 `from_digest(values, hash)` 只能制造调用者声明，不能证明信号独立或有用。

数学上，三因子形式本身也不证明某个全局任务损失下降。要称其为目标梯度的估计，需要额外说明 eligibility 与目标的关系、modulator 的条件期望和采样过程。当前 trust region 限制改动大小，没有单独给出这些关系。

## 5. 高效回路需要共享计算与独立采用同时成立

已验证的数值 batch 将一次真实 encoder 前向复用于多个 head。正在推进的持久接线采用两个层次：共享 computation 保存一次结果和成本；每个成员保留自己的原始 admission/fence，再决定能否完成或采用。某成员超时，不意味着共享计算没有发生；其他成员成功，也不赋予该成员新的权限。

这是运行时设计，不是学习到有效拓扑的证明。拓扑还需要在明确的候选空间中提出新连接，测量独立收益及实际执行成本，并满足保持约束。当前 direct/单个 ReLU edge 的训练目标比较只是起点。结构增长若改变 feature 坐标，必须按主审计的精确反例重新判断旧统计能否复用。

现有 source-owner 准入的进一步审计已发布在
[8d147847 的 Replay owner 记录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/8d147847cbfc2f8c85bef54a9ff0de162aef41f4/evidence/replay-owner-row-admission-20261202-17dd)。
原 Generator 的事件事实、source owner 的精确用途许可、admission owner 的本次 cohort membership，应分别保留。合法的新 cohort membership 仍不自动产生新的贡献 credit。

## 6. 当前应避免的实验替代

更长的运行并不能代替上述缺失的关系。本轮先使用源码检查、精确推导和能区分具体实现边界的原生控制。只有真实来源、更新及评估路径接通后，模型实验才回答模型问题；测试通过数量、编译耗时和实验持续时长都不作为能力提升指标。

下一项有价值的模型对照应冻结数据来源、目标 Cell/父模型、训练与独立评估划分，以及全部成本规则；比较不更新、受限 readout 更新和一个明确的新表示/结构提案。该对照当前没有被启动，本记录也没有预报它会通过。
