# 同时满足三项硬预算的全局 NDU 规划

本节把固定风险阈值的解析 teacher 推进为带硬约束的有限状态规划。优化目标为

\[
J(\pi)=\mathbb E_\pi R-\gamma\operatorname{CVaR}_{\alpha}(-R)-c\mathbb E_\pi N,
\qquad\alpha=19/20,\quad\gamma=1/4,\quad c=1/100.
\]

\(N\) 包括每次 continuation 和最后一次 terminal decision。均值、风险、调用数的父策略预算分别为 \(\underline\mu,\overline v,\overline n\)。初始费用为零的全 STOP 策略给出 \(J=-c\)，但父策略均值为正时，它不满足均值预算。

附带程序完成了六个合成有限 DAG 的交叉验证：精确策略混合顶点枚举、occupancy LP、精确对偶残差界，以及数值策略的有理数路径重放。真实 Hepta 159 参数实验保持原有七组标签和全部冻结条件。

## 1. 固定阈值的线性规划

CVaR 的阈值表示为

\[
\operatorname{CVaR}_{\alpha}(L)=\min_{\eta\in\mathbb R}
\left\{\eta+\frac{\mathbb E(L-\eta)_+}{1-\alpha}\right\}.
\]

参考原始形式：[Rockafellar and Uryasev, Optimization of Conditional Value-at-Risk, Journal of Risk, 2000](https://doi.org/10.21314/JOR.2000.038)。令 \(\lambda=\gamma/(1-\alpha)=5\)，定义

\[
F_\eta(\pi)=\mathbb E R-\lambda\mathbb E(-R-\eta)_+-c\mathbb E N-\gamma\eta.
\]

于是 \(J(\pi)=\max_\eta F_\eta(\pi)\)。固定父策略 VaR 的支撑目标是其中一个阈值，相关推导见 [GLOBAL_NDU_AND_GREEDY_GAP.zh.md](../ndu_eta/GLOBAL_NDU_AND_GREEDY_GAP.zh.md)。

固定一个 transition law。状态包含决策所需的充分统计量、精确累计费用和剩余步数。有限 horizon 使图成为 DAG。令 \(x(s,a)\) 为状态动作对的期望访问次数，流量约束为

\[
Dx=\nu,\qquad x\ge0.
\]

矩阵每列在本状态为 \(+1\)，在后继状态为 \(-P(s'\mid s,a)\)；terminal 动作没有后继。初始质量为 \(\sum_s\nu(s)=1\)。对 terminal 动作定义

\[
m(s,a)=\mathbb E[R\mid s,a],\qquad
h_\eta(s,a)=\mathbb E[(-R-\eta)_+\mid s,a].
\]

对 continuation 动作两项为零。费用已经进入最终 \(R\)，每个动作在调用成本中记一次，故 \(\mathbb E N=\mathbf1^Tx\)。固定阈值的 LP 为

\[
\begin{aligned}
\max_{x\ge0}\quad &(m-\lambda h_\eta-c\mathbf1)^Tx-\gamma\eta\\
\text{s.t.}\quad &Dx=\nu,\\
&m^Tx\ge\underline\mu,\\
&\mathbf1^Tx\le\overline n,\\
&h_\eta^Tx\le(1-\alpha)(\overline v-\eta).
\end{aligned}\tag{1}
\]

最后一条提供 CVaR 预算的一个阈值见证；某阈值不可行不表示所有阈值都不可行。

可行 occupancy 可以恢复为随机 Markov 策略：访问质量为正时取 \(\pi(a\mid s)=x(s,a)/\sum_bx(s,b)\)，零质量状态指定任一合法动作。按 DAG 拓扑顺序归纳，恢复策略的真实访问次数恰好等于 \(x\)。该结论要求状态充分；遗漏累计费用或 Belief 的别名状态需要先修复。

## 2. 有限阈值的全局性

**定理。** 所有合法 terminal loss 形成有限集合 \(\mathcal Z\)。在上述有限 horizon 和充分状态条件下，公共环境上下文可被策略区分。记 (1) 最优值为 \(L(\eta)\)，不可行时为 \(-\infty\)。则

\[
\max_{\pi:\mu_\pi\ge\underline\mu,\ v_\pi\le\overline v,\ n_\pi\le\overline n}J(\pi)
=\max_{\eta\in\mathcal Z}L(\eta).
\tag{2}
\]

左侧策略类为该可观测有限 DAG 上的随机策略，包含原有有限参数 greedy head 能表示的策略。

**证明。** 对任意左侧可行策略，取其离散 loss 分布的 VaR 阈值 \(\eta_\pi\in\mathcal Z\)。该阈值使 CVaR 表示取等，故 \(F_{\eta_\pi}(\pi)=J(\pi)\)，其风险预算等价于 (1) 的阈值预算。该策略的 occupancy 在 (1) 可行，所以右侧至少等于左侧。

反之，任意 (1) 可行解恢复的策略满足均值和调用数预算；真实 CVaR 不超过指定阈值的见证值，因此风险预算也满足。又有 \(J(\pi)=\max_tF_t(\pi)\ge F_\eta(\pi)\)，所以左侧至少等于右侧。有限 DAG 的 occupancy 集紧致，目标和真实统计量连续；可行时最大值存在。证毕。

因此，枚举全部合法 loss atoms 并求解 LP 能得到全局停止条件；也可用有效上界排除不会超过已知可行解的 atoms。实际成本取决于 atoms 数量与 LP 规模，有限性本身不意味着低成本。

### 约束值函数不能套用无约束插值

无约束 \(G(\eta)=\max_\pi F_\eta(\pi)\) 的方向 Lipschitz 上界仍是 (1) 的上界。但 \(L(\eta)\) 的可行域随阈值改变，不能用两个受约束 LP 值直接套用无约束公式。

程序中的 terminal-only 例子以 STOP 为父策略、风险预算为零。\(\eta=0\) 可行，而 \(\eta=-1\) 和 \(\eta=1\) 均不可行。常量零 loss 的阈值见证为 \(\eta+20(-\eta)_+\)，只有 \(\eta=0\) 不大于零。这排除了将受约束值函数假设成普通有限 Lipschitz 函数。

## 3. 精确可行性与对偶残差界

将三个不等式写为 \(Ax\le b\)，目标系数为 \(q=m-\lambda h_\eta-c\mathbf1\)。取任意自由向量 \(y\) 和非负向量 \(z\)，定义

\[
r_j=[q_j-(D^Ty)_j-(A^Tz)_j]_+,\qquad r_{\max}=\max_jr_j.
\]

每条路径最多有 \(H+1\) 次动作，包括 terminal。对每个可行 occupancy，

\[
q^Tx-\gamma\eta\le\nu^Ty+b^Tz+(H+1)r_{\max}-\gamma\eta.
\tag{3}
\]

**证明。** 逐项有 \(q\le D^Ty+A^Tz+r_{\max}\mathbf1\)。与非负 \(x\) 内积，代入流量等式、不等式及 \(\mathbf1^Tx\le H+1\)，即得 (3)。因此浮点对偶向量即使不精确满足对偶约束，该残差修正仍有效。

实现将浮点对偶系数按实际 binary64 值转为 `Fraction`，把负的 inequality multiplier 截为零，再在原始有理数矩阵上计算所有残差。核验对象是原始 LP，而非求解器的 tolerance。

程序也不直接采用数值 LP 向量的 success 标志：先把每个状态的非负 action masses 归一化为确切随机策略，再用有理数 transition probabilities 重放完整 DAG，重新计算 mean、pooled CVaR 和 calls。任何预算违反都单独保留。

## 4. 已执行结果

固定源码 SHA256 为 `0df290ed2f8524798f224983839e22a8e41167a1d954e4a8b93be8929dd027ed`，预先保存的协议 SHA256 为 `6b4f19bc0312fa676e45733169ecc61c5b7fa27df341553ae2b23c8bb825a0eb`。完整结果见 [CONSTRAINED_NDU_QUALIFICATION.json](CONSTRAINED_NDU_QUALIFICATION.json)。

| 固定合成例子 | 父策略 J | 全局可行随机策略 J | 可行确定性策略最优 J |
| --- | ---: | ---: | ---: |
| noisy_half_read | -0.0400 | -0.0400 | 不存在 |
| randomization_required | 0.2850 | 0.2850 | 不存在 |
| three_budget_case | 0.3025 | 0.3525 | 不存在 |
| redundant_read_is_removable | 0.2975 | 0.3400 | 0.3400 |
| eta_feasibility_is_not_Lipschitz | -0.0100 | -0.0100 | -0.0100 |
| two_world_shared_eta | 0.1400 | 0.2400 | 0.2400 |

参考实现遍历 **69,450 个有理数线性系统**。策略 simplex 有一个等式和三个不等式，其顶点正支持最多为四个策略；程序枚举全部不超过四的支持和适当大小的 active sets，并逐项检查可行性。独立 occupancy 表示由 state-action 流量构造。

九个可行阈值 LP 与精确参考一致，对偶上界与精确最优值的最大差为 \(27/197032483697459200\)，约 \(1.37\times10^{-16}\)。九个数值策略的精确路径重放均满足预算。九次故意破坏对偶向量的检查中，未修正数值全部低于真实最优值，(3) 的修正全部保持有效上界。总 self CPU 为 3.9133 秒，环境为 NumPy 2.3.5、SciPy 1.17.0。

这些构造例子检验规划实现和理论边界；真实模型质量仍由冻结的 checkpoint 实验决定。

## 5. 双 law 的共同策略与参数接口

Learned law 和 independent law 必须验证同一个固定策略。分别在两套 occupancy 图中自由选择动作，通常会得到两个不同策略。单 law 的 (2) 提供性能上界，两份独立最优解不自动形成共同可部署解。

共同策略可用有限 history 表述：枚举公共可观测 history 上的确定性策略树，使用同一个混合向量 \(w\)。每个 law 只改变 outcome coefficients。固定各自阈值 \(\eta_\ell\) 后，所有 mean、risk witness、calls 预算对 \(w\) 线性。若优化最坏 law 的 NDU，引入 \(t\) 并解

\[
\max t,\qquad t\le F_{\ell,\eta_\ell}(w)\ \text{对所有 law }\ell.
\]

对各 law 的合法 loss atom 集取笛卡尔积。对任意共同策略，分别取各自 VaR，使所有 CVaR 见证同时取等；第二节的双向论证仍成立，得到全局等价性。共享 history 策略树避免按不可观测 law 标签换策略。可以用 perfect-recall 的 sequence-form 压缩公共决策，但 history 随 horizon 增长的成本仍需计入。上述共同策略扩展在此给出推导，六组执行检查覆盖的是前四节的固定 law 形式。

有限参数 greedy head 另有表示能力约束。规划集合给出目标与上界，具体修改仍需检查能否实现目标动作。当前工作顺序是：恢复费用、Belief 与 terminal risk normalization；冻结 teacher、修改域与预算；直接求解和 matched Adam 共享特征、半径和数据；参数冻结后在两套 law 下重放完整分布；验收失败则 owner 恢复确切父级参数和控制 profile。159 residual 参数归零恢复其声明的解析父策略，完整 E6 的控制语义需要另行核对。
