# 原 InitialState forward 的动态 NDU 训练接合

本目录保存一个已经执行的固定有限图研究结果。六个 Python 模块复用原 InitialStatePortfolio.costs，不改原 encoder、refine、readout 或路径枚举源码。它把每个上下文的 21 个停止路径组织为五个决策节点和十六个末端节点，分别构造策略目标 Jπ 和规范化平滑 Bellman 目标 S。

## 实际结果

唯一原任务 rog/1a2c059651b-49c7-12364 已成功退出，输出完整且持久，stdout/stderr 均读到 EOF。没有重派或科学入口重放。

| 项目 | 原始观察 |
|---|---:|
| fresh 模型初始化 | 6 |
| 原 costs forward | 6 |
| backward 尝试／完成 | 4／4 |
| 案例／通过检查 | 6／134 |
| Linear 调用 | 684 |
| 每个模型参数 | 29 Tensor／13,046 scalar |
| Jπ 参数梯度对照 | 29 |
| S 参数梯度对照 | 27，另 actor 两项确为 None |
| 两种目标各自最大绝对梯度差 | 2.7755575615628914e-17 |
| 原 Jπ | -0.2899123893866776 |
| 固定 1/1024 梯度步后的新 Jπ | -0.28944272771445273 |
| 该次实际增益 | 0.00046966167222489696 |

候选使用另一 fresh 模型，不修改原模型；没有学习率搜索，计划允许增益为零或负。source/input/runtime 核对和保存数据接合由 Root 另作 142 项检查，不计入 134 项模型资格检查。

## 目标与梯度语义

每个停止分数为原负重建代价，并包含固定每步费用；实际分数须位于 [-4,0]，超域拒绝。等待 κ=1/16、平滑温度 τ=1/8 均预先固定。Jπ 使用原 actor 的五个实际 logits，因此反向保留输出代价与动作概率两条信用路径。S 不依赖 actor 参数，所以两个 actor 梯度应当缺席。

对照模型重新初始化并加载相同参数，执行新的原 forward；独立标量公式提供终值与 logits 的 cotangent。它检查全局 NDU 的信用组合，神经 body 的导数仍由同一个 autograd 实现提供。保存结果含梯度形状、内容摘要及逐项误差，不含全部原始梯度坐标。

参数变更案例在实际 capture 后修改 actor.bias，再进入 value 时按原绑定拒绝；首错与已有 forward 计数保留。报告／梯度副本别名测试及重复入口拒绝均使用原对象，未追加模型 forward。

## 完整材料

固定输入与源码清单为 INPUT.json 和 SOURCE_FREEZE.json。DESIGN_ZH.md、CONTRACT_ZH.md、RUNNER_PROTOCOL_ZH.md、ANALYTIC_ORACLE_ZH.md 保留执行前说明；其 SOURCE_ONLY 字样描述冻结时点，本 README 与原始记录说明后来的实际执行状态。

[原始结果、任务和接收证据](../../../data_audit/qualification/ndu_initial_state_dynamic_282018_r334/README.md)保存完整 676,254 B 原结果、外层包装、环境身份、逐页传输和失败拒绝观察。原源码包 Git blob 为 7b0c620a444c8ed680194b34ebe0953141196362，原执行包为 cb8034f4a9827d9e9501b7827025caf65f8491bf。

这是四维合成特征上的动态 NDU 接合与一次参数更新。自然媒体质量、条件律校准、全部参数的全局最优和原生预算仍须各自实现与测量。固定有限图温度不代表连续控制收敛；相应条件见 [单调离散化](../../../experiments/multimodal_output_portfolio/continuous_allocation_v1/MONOTONE_SCHEME_ZH.md)。
