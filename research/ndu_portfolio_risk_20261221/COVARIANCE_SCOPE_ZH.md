# 有限 law 的向量梯度矩与协方差范围

本模块是固定输入、固定模型参数、固定 critic 和固定有限 law 下的 NumPy moment primitive。输入是已经正确构造的每个 outcome 的梯度向量；模块不生成梯度，不验证 OCE score/pathwise 项，不执行 sampled-subgraph，不证明真实模型训练全过程的协方差或 Adam 收敛。

## 接口与输入语义

`gradient_moments.py` 的四个公开函数如下。前三个返回 `GradientMoments(mean, coordinate_variance, covariance_trace)`；两个数组形状均为 `(D,)`，trace 为标量，结果使用 float64。

| 接口 | 结果 |
|---|---|
| `gradient_moments(probabilities, gradients)` | 单次有限 law 的向量均值、每坐标 population variance、协方差 trace |
| `iid_mean_moments(probabilities, gradients, draw_count)` | iid、有放回、正整数 K 次抽样均值的同样三个矩 |
| `stratified_mean_moments(probabilities, gradients, families, draw_allocation)` | 独立 family 内有放回抽样、按 law 质量加权的均值矩 |
| `optimal_stratified_allocation(probabilities, gradients, families, total_draws)` | 固定总 draw 数下最小 trace 的整数分配，按原 family 顺序返回 int64 数组 |

`probabilities` 必须为非空 `(P,)` 的有限实数非负权重，至少一个严格为正。允许总和不为 1；先除以最大权重，再归一化，避免直接求总质量溢出。所有公式里的概率均指归一化后的值。拒绝负值、NaN、Inf、复数、字符串和布尔数组。`gradients` 必须为有限实数 `(P,D)`，且 `D>=1`；即使某行概率为零，该行也必须有限。

`families` 是非空 outcome 索引列表组成的分区，例如 `[[2,0],[3,1]]`，不是 family sizes。索引必须为整数，不能重复、重叠、越界或遗漏；概率为零的 outcome 也必须被覆盖。每个正质量 family 的 draw 数必须为正整数。零质量 family 的条件 law 不定义，故要求其 draw 数为 `0` 并完全跳过；这个 `0` 只是跳过标记。正质量但零方差 family 仍至少抽一次。所有计数须在正 int64 范围内；总预算不足以覆盖正质量 families 时拒绝。

这里将 law 当成给定的概率分布，不对归一化概率、family 质量或分配规则求导。若上游需要某个训练目标的梯度，必须先确保提供的向量已经包含全部必要贡献。

## 解析矩与独立性条件

写归一化概率为 \(p_i\)，梯度为 \(g_i\in\mathbb R^D\)。单次抽样有

\[
\mu=\sum_i p_i g_i,\qquad
v_d=\sum_i p_i(g_{i,d}-\mu_d)^2,\qquad
T=\operatorname{tr}\operatorname{Cov}(g)=\sum_d v_d.
\]

这是 population variance，不使用样本方差的 `ddof=1`。iid 均值 \(\widehat g=K^{-1}\sum_{k=1}^K g_{I_k}\) 满足

\[
\mathbb E\widehat g=\mu,\qquad
\operatorname{diag}\operatorname{Cov}(\widehat g)=v/K,\qquad
\operatorname{tr}\operatorname{Cov}(\widehat g)=T/K.
\]

对 family \(\mathcal F_f\)，质量 \(q_f=\sum_{i\in\mathcal F_f}p_i\)。在 \(q_f>0\) 时，按 \(p_i/q_f\) 条件抽样，条件均值、方差向量和 trace 分别记作 \(\mu_f,v_f,T_f\)。估计器为

\[
\widehat g_{\mathrm{strat}}
=\sum_{f:q_f>0}\frac{q_f}{n_f}\sum_{k=1}^{n_f}g_{I_{f,k}}.
\]

每族内部 iid、不同族之间独立且分配在抽样前固定时，

\[
\mathbb E\widehat g_{\mathrm{strat}}=\mu,\qquad
\operatorname{diag}\operatorname{Cov}(\widehat g_{\mathrm{strat}})
=\sum_f\frac{q_f^2}{n_f}v_f,\qquad
\operatorname{tr}\operatorname{Cov}(\widehat g_{\mathrm{strat}})
=\sum_f\frac{q_f^2T_f}{n_f}.
\]

均值式来自条件期望；方差式来自独立变量和的协方差及样本均值的 `1/n_f` 缩放。随机 family 数量、共享随机数、无放回抽样、当前样本驱动的停止或重新分配都需要另行分析。若先用独立 pilot 选分配，再抽新样本，公式是给定 pilot 后的条件矩；实际预算还须计入 pilot。

### 不平衡质量反例

三个 outcome 的概率为 `(0.495, 0.495, 0.01)`，标量梯度为 `(-1, 1, 0)`，families 为 `[[0,1],[2]]`。两种方案均使用 2 draws，均值均为 0：

| 估计器 | 方差 |
|---|---:|
| iid 2 次均值 | 0.495 |
| 每个 family 各抽 1 次，再按质量加权 | 0.9801 |

所以固定总 draw 数并不赋予任意分层方案普遍的方差优势。测试还把梯度扩展为 `(scalar, 2*scalar)`，独立核对完整向量均值、对角方差与 trace。

## 等单位成本的离散精确分配

令 \(a_f=q_f^2T_f\ge0\)，正质量 family 数为 \(F_+\)。在所有 draw 具有相同单位成本、固定整数预算 \(B\ge F_+\) 下，要解的是

\[
\min\sum_{f:q_f>0}\frac{a_f}{n_f},\qquad
n_f\in\{1,2,\ldots\},\qquad \sum_f n_f=B.
\]

先给每个正质量 family 一次，再用最大堆逐次选择最大的边际下降

\[
\Delta_f(n)=\frac{a_f}{n}-\frac{a_f}{n+1}
=\frac{a_f}{n(n+1)}.
\]

**精确性理由。** 每族的边际下降序列非负且单调不增；分配到该族的额外 draws 必须选择这个序列的一个前缀。每步所有尚未选中的边际项都不大于该序列当前首项，因此当前各族首项的最大值也是全局剩余最大值。贪心选出的 `B-F_+` 个最大下降量自然满足前缀约束，最大化总方差下降，等价于最小化目标。相等时优先较早的 family；全部剩余下降为零时，把剩余预算交给最早的正质量 family。零方差不免除正质量 family 的一次最低分配。

这是相同单位成本且已知真实条件 trace 下的离散最优性；浮点计算在近似相等的边际值处仍受舍入限制。它不证明估计 trace 的 pilot 分配也是总体最优，也不保证每个方向或坐标同时最优。

**不同成本不能沿用这个精确性结论。** 例如三个 family 的 `a=(10,6,6)`、draw 成本 `(3,2,2)`，每族一次花费 7，总成本上限 11。若按下一次下降/成本贪心，首族的 `5/3` 大于另外两族的 `3/2`，先加首族后剩余成本 1，目标为 `5+6+6=17`；给后两族各加一次花费恰好 11，目标为 `10+3+3=16`。因而按收益/成本排序也不足以解决一般整数成本约束。本接口不接收不同成本参数；模型的共享 encoder、缓存、分支深度和批处理还可能产生非可加成本。

## 全参数 trace、方向方差与 Adam 的区别

只有输入列确实包含所声明模型的全部参数坐标、且上游梯度向量正确时，返回值才是该固定状态的**全参数 trace**。若只传入 `beta[0]` 或某个参数块，它只描述该坐标或子空间。trace 等于无偏估计器的期望平方欧氏误差，但会受参数单位和重参数化影响，也不保存交叉协方差。

对给定方向 \(u\)，方向方差为 \(u^\top\Sigma u=\operatorname{Var}(u^\top g)\)。可先计算 `projected = gradients @ direction`，再将 `projected[:, None]` 传入同一接口，得到精确的有限 law 方向矩。只看已有的逐坐标方差通常无法还原该值，因为缺少交叉项。例如协方差 `[[1,1],[1,1]]` 与 `[[1,-1],[-1,1]]` 有相同对角线和 trace，但方向 `(1,1)` 的方差分别为 4 和 0。

降低 trace 不意味着协方差矩阵按半正定序变小，更不意味着每个坐标更稳定。测试中的两个等质量 families 分别沿两个坐标波动，条件方差为 9 和 1；4 draws 的 trace 最优分配 `(3,1)` 比 `(2,2)` trace 更低，但第二坐标的方差反而更高。

Adam 的更新由历史一阶矩、历史二阶矩、当前梯度及逐坐标缩放共同决定。固定状态下的原始梯度均值和 trace 不足以确定更新分布、期望上升量或有限步训练结果。这里没有跨时间协方差、数据 minibatch 随机性、critic 误差、共享参数聚合偏差、分布漂移或收敛保证。不得把这个 primitive 描述成已经解决全训练协方差。

## 数值、复杂度与验证

实现只在正概率支持上做矩运算，以最大概率 outcome 为锚点，先计算偏移均值，再对中心化残差加权平方；不使用易发生抵消的 `E[g²]-E[g]²`。累加采用 NumPy `longdouble`，其额外精度与范围由平台决定；输出仍为 float64。正权重在归一化中下溢为零时拒绝，以免悄悄改变支持；无法表示为有限 float64 的输出也拒绝。输出中的极小值仍可能舍入或下溢，输入已经损失的精度无法恢复。

全部矩计算时间为 `O(PD)`；实现保留输入规模的工作数组及 family 方差数组，空间 `O(PD+FD)`，不分配 `D×D` 协方差矩阵。分配额外需要 `O(F)` 空间与 `O((B-F_+) log F_+)` 堆操作，适用于这个小模型工具；不是大预算的次线性求解器，也不表示少于全 outcome 枚举的训练执行。

测试独立使用 Python `Fraction` 构建每个联合样本的概率和估计值，再直接求枚举分布的均值与中心矩，不调用实现的内部 helper，也不以 `1/K` 或分层解析式充当答案。它覆盖 iid、非连续分区、不同族内 draw 数、不平衡质量反例、零概率、零质量 family、大偏移、极端概率尺度、非法输入，以及遍历所有可行小预算整数分配的最优性检查。

本地运行：

```bash
cd /workspace/scratch/988f44533aa1/candidate/research/ndu_portfolio_risk_20261221
PYTHONDONTWRITEBYTECODE=1 python -m unittest -v test_gradient_moments
```
