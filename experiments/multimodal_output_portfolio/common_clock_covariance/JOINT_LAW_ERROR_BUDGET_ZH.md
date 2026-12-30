# 联合 law、递归 critic 与策略损失的误差传播

日期：2026-12-18（America/New_York）。以下是本次模型的解析推导，不是新增采样结果，也不声称这些一般性质首次提出。

## 1. 模型和条件

考虑有限 horizon 的 entropic 递归控制。风险状态为 \(\eta\ge0\)，下一风险状态为 \(\eta D\)，逐路径折扣满足 \(0\le D\le\bar d_h\le1\)。转移 law 共同记录下一充分状态、奖励、折扣、持续时间、费用和完成事件。

\[
\mathcal C_\eta^P[X]=-\eta^{-1}\log E_P e^{-\eta X}\quad(\eta>0),
\qquad \mathcal C_0^P[X]=E_PX,
\]
\[
Q_h^P[V](s,\eta,a)
=\mathcal C_\eta^{P_{h,s,a}}
 \left[r+D\,V(s',\eta D)\right].
\]

比较系统采用同一资源单位、合法动作集、停止/终端规则、状态解释和允许的策略类。各上确界只在声明的共同状态、风险和动作域上取。范围假设必须覆盖候选 continuation 的所有正概率后继，不能用有限样本极值替代。

以下 Bellman 结论还假定动作集有限，或存在相应可测最大化/近似选择；允许的策略类能够按状态/历史逐时拼接。仅仅两模型使用“相同策略类”并不足够：固定共享神经参数造成的跨状态耦合可能破坏这种闭合性。本文的有界 outcome TV 界也不直接适用于未截断 Gaussian 回报。

## 2. 同一 law 下的非扩张性

若 \(\|X-Y\|_\infty\le\epsilon\)，由单调性与常数平移等变性，
\[
|\mathcal C_\eta^P[X]-\mathcal C_\eta^P[Y]|\le\epsilon.
\]
所以
\[
\|Q_h^P[V]-Q_h^P[W]\|_\infty
\le\bar d_h\|V-W\|_\infty.
\]

\(D\) 可以随机且与奖励和下一状态相关；这里需要逐路径上界，不能无条件换成平均 \(E[D]\)。

## 3. 联合分布误差

在同一可测空间上设 \(X\in[a,b]\)，\(R=b-a\)，
\(\mathrm{TV}(P,Q)=\sup_A|P(A)-Q(A)|\le\delta\)。则
\[
|\mathcal C_\eta^P[X]-\mathcal C_\eta^Q[X]|
\le\Lambda(\eta,R,\delta),
\]
\[
\Lambda(\eta,R,\delta)=
\begin{cases}
\eta^{-1}\log(1+\delta(e^{\eta R}-1)),&\eta>0,\\
\delta R,&\eta=0.
\end{cases}
\]

证明：\(f=e^{-\eta X}\in[m,M]=[e^{-\eta b},e^{-\eta a}]\)，而
\(|E_Pf-E_Qf|\le\delta(M-m)\)。两个期望均至少为 \(m\)，故较大者与较小者之比至多 \(1+\delta(M/m-1)\)。取对数即得。零风险情形由极限或有界期望的 TV 界给出。

在 \(\delta=1\) 时此界等于完整范围 \(R\)。正风险实现应使用 expm1、log1p 或稳定的 log-domain 计算；具体浮点域另行规定。若还存在同一 coupling 下的逐路径 outcome 表示差 \(\epsilon\)，可再加该项；没有共同 outcome 解释或 coupling 时不能直接套用“同一个 X”的界。

## 4. 动态规划值误差

假定每层全部合法动作的联合 law 误差至多 \(\delta_h\)，相关完整
\(r+D V(s',\eta D)\) 均落在宽度 \(R_h\) 的区间。定义
\[
L_h=\sup_{\eta\ {\rm 在该层可达域}}\Lambda(\eta,R_h,\delta_h).
\]
共享动作集上的最大值不放大 sup 范数误差，因此
\[
E_h:=\|V_h^{P,*}-V_h^{Q,*}\|_\infty
\le L_h+\bar d_h E_{h+1}.
\]
若终端评价误差至多 \(\epsilon_H\)，则
\[
E_0\le
\sum_{h=0}^{H-1}\left(\prod_{j=0}^{h-1}\bar d_j\right)L_h
+\left(\prod_{j=0}^{H-1}\bar d_j\right)\epsilon_H.
\]

停止可编码为吸收转移。预算或停止 mask 不同则不满足共享动作集条件。若实现另有每层 uniform 数值/算子误差 \(\zeta_h\)，相应项替换为 \(L_h+\zeta_h\)。梯度残差、有限网格误差和浮点评分误差是不同对象，必须分别建立到 uniform 误差的联系。

## 5. Critic 到策略的损失

固定真实模型及可行域，假定实际决策器消费的分数满足
\[
\|\widehat Q_h-Q_h^{P,*}\|_\infty\le e_h.
\]
它求 \(\widehat Q_h\) 的精确可行最大值时，真实最优动作与所选动作的真实最优 continuation 分数差至多 \(2e_h\)：在两个动作上各用一次误差界，再使用所选动作的估计分数不低于最优动作的估计分数即可。

由单调性和第 2 节，递归得到
\[
0\le V_0^{P,*}-V_0^{P,\widehat\pi}
\le2\sum_{h=0}^{H-1}
\left(\prod_{j=0}^{h-1}\bar d_j\right)e_h.
\]
若求解器只保证估计分数在最大值的 \(\tau_h\) 内，每层项变为 \(2e_h+\tau_h\)。只有同一动作集、状态映射和终端语义下，才能将反馈 owner 的 improvement margin 当成此处的 \(\tau_h\)。

小经验 proper-loss 不自动给出上述 uniform critic 界。还须控制条件 law 的统计误差、特征逼近、参数估计、状态压缩、风险插值和实现误差。本轮 mean anchor 只直接修复零风险均值边界；正风险区间另行评价。

## 6. 实现边界

- Encoder 应保留动作、预算和联合 continuation 所需信息；cosine 或重建误差本身不决定 \(e_h,\delta_h\)。
- 应保留 reward、duration、discount、cost、successor 的配对原件；相同边缘统计不保证相同联合递归算子。
- 固定生成 law、policy、child-target 版本后训练 critic。若目标 \(X_\eta=r+D V_{\rm child}(s',\eta D)\) 依风险而变，均值 anchor 应来自实际 \(E[X_0]\)，不能混合风险 rows。
- 本文仅处理 entropic 特例。一般依赖 \(Z\) 的 NDU driver 另需创新坐标、鞅表示和 driver 稳定性条件。
- 共享参数导致跨状态动作耦合时，逐状态自由最大化可能超出允许策略类；此处 Bellman 界不能消除那项参数类约束。

固定来源：[NDU 主线规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/docs/learning/NDU_FBSDE_SPEC.md)、[递归控制前沿](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9a87046655d881b34b52817bd753d9cffdc3b17a/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218)、[本轮冻结 mean-anchor 对照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/295198863a476b79378098d87fc356d25941c3bd/experiments/multimodal_output_portfolio/ce_mean_anchor_v2)。
