# 既有 trace 的 myopic risk 诊断与有限未来值

本诊断只读取既有 TRACE/RESULT 和独立复算记录，没有重新运行观察器、改变动作、训练或新增 D/E。原 trace SHA-256：`a91ee8a8e7c2f2f2c8ed25705e22e55f176c2d428119bb1ca9fc35d1c20d2db1`。所有逐 stream 目标分解与原值相符；详细数值、事件混淆、错误段、seed/family 分解在 `MYOPIC_TRACE_DIAGNOSIS.json`，短表在 `MYOPIC_TRACE_SUMMARY.json`。

## 已观察到的损失

下表为 risk−固定 margin，每步均值，validity 合计两个槽。

| 观察器 | first 数值 | latest 数值 | validity | 调用罚项 | 总目标差 |
|---|---:|---:|---:|---:|---:|
| uniform/nominal | -0.00119021 | -0.00213613 | +0.01695964 | +0.00007585 | +0.01370914 |
| gaussian/nominal | +0.00116532 | +0.00024769 | +0.00045573 | -0.00014681 | +0.00172193 |
| uniform/scale-mixture | +0.00570478 | +0.00118074 | +0.00410156 | -0.00005501 | +0.01093206 |
| gaussian/scale-mixture | +0.00454054 | +0.00055888 | +0.00126953 | -0.00009342 | +0.00627553 |

调用数是已记录动作对应的 **MEM 投影 calls**，原实验 native_calls=0。两混合核各减少169/287次投影 calls，节省远小于新增记忆损失；policy CPU没有分别计时。Uniform名义核增加调用，其数值误差反而下降，主要败在有效位，不能将所有核归为同一种原因。

两seed的四种观察器均有正目标差，几乎全部来自noise_shift；四条hold_suffix两策略动作完全一致。Uniform混合在noise_shift_iid/shared的差为+0.02150233/+0.04396703，Gaussian为+0.01993836/+0.01771465。同seed各family共享潜在抽样，12条不是12个独立同分布重复。

first错误步数，Uniform混合从margin124增至risk745，Gaussian从137增至542；最长段由25/18增至72步。first数值加有效位解释约70.6%/81.3%的记忆差距。latest错误从71/77增至928/828步，主要是错误段更多。risk的first错误起点中，41/47及24/31次为**真实HOLD时执行RESET**。真WRITE→HOLD分别180对11、179对8；真RESET→HOLD为63对4、58对1。事件分类错误本身不是目标函数。

具体例：seed2026122306、noise_shift_shared、Uniform混合，零基t=59。真实HOLD，risk RESET删掉仍正确的first=-1420。t=63两策略都WRITE1805；margin保留-1420，risk却将1805设为first。后续正确WRITE只修latest，first错误持续48步，到t=107真实RESET才结束。全trace存在162/134个“真WRITE且动作WRITE，first仍错”的步。这是实际保首写语义；t=59前两策略latest已经不同，不能将它当作完整前驱相同的一次随机干预。

## 归因边界

能确认已执行轨迹与确定性MEM持续机制。不能证明全部差距来自短视：trace没有保存完整后验矩和三动作risk表，模型失配、后验误差、有限样本及未来信息价值仍混杂。替换一次RESET后，own-state和后续决策会一起变化；本诊断没有做这种闭环反事实。

条件例：两槽有效且first正确，真WRITE已知，latest与新payload归一化差d。WRITE比HOLD多2次calls。即时规则在d²/10<2λ/5时跳过WRITE，λ=167772/2²⁴。若之后共同HOLD使错误持续L步，随后同样修复，则总差为Ld²/10−2λ/5。持续损失可能超过节省，但真实未来L不能回填在线规则。

## 最小未来值参考

保持MEM的HOLD/WRITE/RESET及现有fit，只改变CTRL计算。当前后验b、可见payload p、实际MEM m，记m_a=T_a(m,p)，原即时risk为R(b,m,a,p)。定义h为额外未来阶段数：

\[
Q_h(b,m,p,a)=R(b,m,a,p)+\gamma\sum_z P(z\mid b)
\min_{a'}Q_{h-1}(b_z,m_a,p_z,a'),\quad Q_0=R.
\]

z仅含未来**可能的可见观测和payload**；相同z对应的潜在路径先合并为b_z再取min，不能让策略看见潜在真事件。这是有限belief下、被动外生世界的闭环信息规划：未来动作可适应届时观测。h=0精确退化为原myopic，h=1/2可做独立Fraction穷举资格。实际只提交当前动作，再随真实新输入滚动重算。h有限不证明无限时域最优或新D改善。

该定义能表达“先保留首值，等待信息，再决定删除”。条件例：两槽实际都存1；后验以p=.49认为目标也是1，否则应为空。下一事件为HOLD；下一观测完全区分两个隐状态；下一payload=-1。计入原调用罚项，当前RESET≈.204、HOLD≈.208，所以myopic删掉首值；两阶段RESET≈.404、HOLD≈.21404，则保留。未来WRITE只能写-1，不能恢复1。若下一观测没有区分信息，不能给予相同收益。该例是可枚举的条件模型，不是对本轮D隐藏后验的估计。

当前七通道提供二次损失矩，但不自动证明任意有限规划belief的充分性。第一片参考应保留完整有限潜在状态分布，明确其额外空间；再证明/资格化向现有矩布局的适配。Q24尺度模型的预测采样、Gaussian16节点、IID/shared状态、OVERFLOW和未知future payload先验均须单独固定，不能把小离散参考当已实现的scale控制器。

## 下一冻结边界

先固定小离散参考h=0/1/2、gamma、严格资源上限，用独立潜在路径×可见历史策略树穷举核对；另检查相同可见分支先合并、h=0矩风险、写空槽5calls/非空4calls、非法输入零变更和预算拒绝。现有scale源码、D/E不变。

新D须等适配方法/协议及独立审核冻结：唯一新CTRL候选、horizon/场景数/tie规则、未用seeds、同流控制、future payload假设、CPU硬预算全部事先指定。记录即时及未来动作分数、belief摘要、实际前后状态、预测场景身份及成本。摘要不足以完全重放时不能声称完全重放。分开计入原observer、预测更新、分数计算、额外分布/复制状态、wall/CPU及投影MEM调用；已有D只可做开发诊断，不能转为独立E。不在看到新结果后改阈值、场景数或seeds保留旧冻结身份。
