# Fresh128 事后精确归因：已完成的计算与保存范围

固定源码、协议和独立审阅先发布在 e5156772fe932e5fa88e26cb65a8a3b0b298b28e，随后唯一分析进程成功退出。全部 128 个原档案与 256 张 law 图通过输入绑定；56,097 个状态对应 112,194 条精确状态差分恒等式、256 条 root 占用恒等式全部通过。耗时 CPU 10.741856 秒、墙钟 10.882549 秒；没有 Actor、世界生成、权重拟合或新的策略价值计算。计算包含占用概率的前向动态规划及对原保存价值的代入验证。

## 1. 局部错误与下游传播

| 分布 / law | 总负状态 | 局部 parent advantage 为负 | 动作相同、仅下游损失 | 动作改变且局部非负、下游损失 |
|---|---:|---:|---:|---:|
| iid / independent | 289 | 130 | 159 | 0 |
| iid / learned | 288 | 131 | 157 | 0 |
| ood / independent | 267 | 173 | 93 | 1 |
| ood / learned | 265 | 170 | 92 | 3 |

两个 law 下，IID 的 6 个负 root、OOD 的 3 个负 root 都保持原起始动作，其 root 的局部 parent advantage 均为零。全部起始损失经后续状态传播而来。这里按 law 分别计数，不将相同世界或同一世界的多个状态重复充作独立样本。

## 2. 应修复哪些决策边界

在所有世界起始状态占用下的全部负贡献中，IID independent 的 READ→WAIT 占 87.2863%，learned 占 84.5448%。OOD independent 的 WAIT→READ 占 62.9330%，WAIT→SUBMIT1 占 36.4810%。

这些比例的分母包含所有世界的负贡献，包含总 root 仍改善的世界，不是仅失败世界的负贡献，也不是总净价值变化。

IID 截止状态的价值退步数为 independent 32、learned 33；OOD 为 36、33。IID 每个 law 中有一个这样的坏截止状态在候选 root 占用下概率非零，OOD 为零。固定合法集在截止状态只保留 STOP/SUBMIT0/SUBMIT1，且已核实这些分数列仅由 Belief 决定。保持表示、Belief 和合法集时，单独编辑 Q147 不能改变该点的动作。恢复该点需要针对 Belief 或共享表示的合法修复。

四个分量的保存 binary64 字完全满足 head 分离：full 的 continuation 分数等于 Q-only，full 的终止分数等于 Belief-only，另两个分量等于 charge-zero。尽管分数分量分离，argmax 选择与后续占用仍产生效用交互。原解析/梯度参考的全部保存动作逐项相同。

## 3. 数学含义

固定 finite DAG、共同 law/reward 与模型参数仅通过动作影响任务效用时，
ΔV(s)=A_parent(s,π_new(s))+P_new ΔV(s)，
ΔV(root)=Σ_s d_new(s)A_parent(s,π_new(s))。
本项按精确有理数核对这两条恒等式。它解释固定两 law 的完整合成任务，不是一般非线性递归 NDU 或生产交易的因果证明。

只修 root 当前动作会漏掉本轮全部负 root。只修 Q 又会漏掉固定截止合法集上的 Belief 错误。后续候选需联动表示、Belief 与 continuation 决策，并完整验证策略后果。

## 4. 原始记录保存状态

EXECUTION_STDOUT.json 是完整、未经改写的成功工具 stdout；EXECUTION_TRANSPORT_RECEIPT.json 保留原 session/chunk、冻结身份及完成状态。执行环境在原 /tmp 的 RESULT.json 和私有逐状态贡献被复制归档前断开，当前尚未确认这些文件的持久保存。因此这里不将 stdout 说成完整原结果文件，也不声称私有贡献文件已经归档。

全部原始输入、完整前向与无损精确值已在 Fresh128 完整包保存，SHA-256 fbb3bdd25f13dac45b2c2db8907d0cb640affe2a1de5250b35625fce5b4b2548；它们足以在需要时重建本项确定性诊断。重建应另记来源，不充作新的 Actor 或独立科学实验。
