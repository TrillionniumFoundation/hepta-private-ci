# 联合经验转移接口：从边际统计接到非线性 NDU

## 本次增量解决什么

固定 main `47601b765ac1f6831bb0403a64cb42200729850b` 与本研究基线 `1d09b070c5e15400890483171d53275154f5d289` 的 `hepta-bellman-operator/src/world_model.rs` 已验证原始训练行，摘要也已绑定 outcome 与 next-state 的原配对。其数值预测接口只返回四舍五入后的平均 outcome 与 next-state 分支统计，不能从中恢复任意联合期望。既有另一分支 `PRODUCTION_WIRING_SOURCE_REVIEW_ZH.md` 已指出此接口缺口，本次是在该识别上增加实际源码。

新 `JointWorldModelV1` 保留原 `WorldModelSampleV1` 的完整行。对一个有 n 个样本的 state/action cell，预测返回规范排序的借用切片与精确分母 n，每行质量为 1/n。模型字段不对调用方开放修改，不增加运行中权重更新、在线动作选择或部署权限。

## 为什么边际统计不够

令下一状态为两个等概率状态，取 continuation 值 V=+1/2、−1/2；收益 R 的边际也在 ±1/2 上等概率。

模型 A 将 R 与 V 同号配对，模型 B 将二者反号配对。二者的平均收益均为 0，next-state 计数和概率完全相同，但

\[
E_A[(R+V)^2]=1,\qquad E_B[(R+V)^2]=0.
\]

固定风险厌恶参数为 1 时，两个 entropic 值分别是

\[
-\log E_A[e^{-(R+V)}]=-\log\cosh(1),\qquad
-\log E_B[e^{-(R+V)}]=0.
\]

这证明所缺信息会影响非线性联合目标。它不意味着每一种非线性 NDU 都要求收益/下一状态联合分布：若所需期望可分成 E[R]+E[f(S')]，相应边际就足够；若收益是给定 state/action 的确定量，也没有该随机配对问题。消费者必须先明确自己的条件核及 driver。

现有摘要可以区分 A/B，但摘要不是用于计算上述期望的样本表示；本次不改变摘要算法或声称修复摘要碰撞。

## 经验算子与精度

对保留行 \((r_i,s'_i)_{i=1}^{n}\)，新接口定义

\[
\widehat P_{s,a}=\frac1n\sum_{i=1}^n\delta_{(r_i,s'_i)},\qquad
\widehat E_{s,a}[\phi]=\frac1n\sum_i\phi(r_i,s'_i).
\]

因此对任何在这些有限行上有定义的函数 φ，都能直接计算同一经验 law 的期望。相同 next-state 下的不同收益行也分别保留。若 φ 的值是分母 Q 的整数，返回的精确经验平均可使用分母 nQ；不必先把 1/n 或均值舍成 Q32。

当前接口只交付样本和分母，不内置任意 callback、浮点风险聚合或未声明的舍入方式。后继 NDU 消费者须自己声明数值域、舍入、费用与误差。经验 law 的准确表示不推出它等于真实数据分布，也不提供未经统计前提支持的泛化界。

## 实现与边界

- 唯一公共 fit 入口接收现有 `VerifiedWorldModelDatasetV2` 和 `WorkControlV1`。该 wrapper 核对 frozen evidence digest 集合与 receipt；它没有从 owner 原记录重新推导 caller 给出的 state/action/outcome 字段。相关原注释同时改为准确的集合绑定说明。
- 新 fitter 复用原受控边际 fitter 的样本上限、唯一 sample/evidence、outcome 范围、state/action/branch 上限与摘要身份验证。原始行再按 state/action/sample ID 排序并建立只读 cell 范围。
- 保留原 n+g 逻辑工作单位，再计入 n 个联合行，末端共 2n+g；原 deadline 在整个调用期间持续流逝，已取消或超预算时不返回部分模型。逻辑单位不是 CPU 指令计数，也不是 cgroup 内存上限。
- Unsupported state/action 明确返回 OOD；返回值标记 synthetic，authority 保持 DENY_ALL。既有边际 API 与其他调用方不改语义，也不增加依赖。
- 只保留原记录已有的 outcome/next-state/sample/evidence 字段；没有虚构 Brownian innovation、真实费用、时间、reset 或 32 维质量向量。完整一般 NDU owner kernel 仍须接入这些有来源的联合字段。

## 验证安排及当前状态

新增测试覆盖同边际而不同联合值、同下一状态的收益离散、精确三分之一、排列一致性、action 隔离/OOD、原重复 evidence 拒绝、累计工作预算/取消，以及 receipt-bound 公共入口。反例的平方期望采用整数运算，不靠浮点近似判定。

源码已写入工作目录，独立代码审阅和正常 `just test -p codex-hepta-bellman-operator` 工程门正在准备。没有将未运行的测试记成通过，也没有据此将默认生产 NDU 消费链记成完成。后续按测试前像与 fmt/fix 后像分别保留身份。
