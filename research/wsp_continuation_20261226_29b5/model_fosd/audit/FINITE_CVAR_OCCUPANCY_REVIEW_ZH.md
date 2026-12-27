# 有限时域 NDU/CVaR 的占用测度归约：来源与正确性审查

日期：2026-12-26。目的：核查“枚举终止损失原子上的阈值，每个阈值解一个占用测度 LP”是否成立。本轮只做文献与数学审查，没有新建优化器、调用模型或产生新数据。

## 结论

该归约在完整、有限、可观测信息充分的模型下成立。必须明确：策略类允许在增广状态上随机化；损失原子来自该模型中所有合法策略可能到达的终止结果；初始分布、概率核、费用及基线约束都固定且已知。得到的是这个有限模型中不受神经参数化限制的策略最优值。

这不能直接证明 147 个共享头参数里存在同样好的解，不能称为真实市场最优，也不能将父策略或已有候选访问过的少量原子当成完整搜索空间。

## 一手来源与已知先例

| 来源 | 与本问题的关系 | 需要保留的区别 |
|---|---|---|
| Rockafellar–Uryasev，Optimization of Conditional Value-at-Risk，Journal of Risk 2(3)，2000，21–41；作者稿日期 1999-09-05 | 引入通过阈值与正部期望优化 CVaR 的表达式 | 该稿为便于论证对分布连续性作了假设，不能只依赖这篇处理本任务的离散概率原子 |
| Rockafellar–Uryasev，Conditional Value-at-Risk for General Loss Distributions，Journal of Banking and Finance 26(7)，2002，1443–1471；作者稿日期 2001-11-28 | Theorem 10 将最小化公式扩展到一般分布；离散情形允许按正确比例切分分位点原子的质量 | 有原子时不能把 CVaR 简化成无条件的 E[L\|L≥VaR] |
| Carpin–Chow–Pavone，Risk Aversion in Finite Markov Decision Processes Using Total Cost Criteria and Average Value at Risk；arXiv 2016-02-16，ICRA 2016 作者稿 | 第 VI 节将累计费用与阶段加入状态，用占用测度表示终止费用分布，再固定阈值求线性问题 | 其总费用场景使用时域截断、费用离散化和阈值搜索近似；“固定阈值 LP”已有先例，完整代价状态仍可能很大 |
| Křetínský–Meggendorfer，Conditional Value-at-Risk for Reachability and Mean Payoff in Markov Decision Processes；arXiv 2018-05-08，LICS 2018 | Figure 4 / Theorem 5.6 给出候选终止奖励阈值与流量 LP 的可行性对应；也说明联合期望与 CVaR 约束可能需要随机策略 | 本轮的固定有限时域可通过吸收终止状态变成 weighted reachability；增加任务决策数约束是线性的扩展，仍须声明策略类 |

一手全文：

- [2000 作者稿](https://sites.math.washington.edu/~rtr/papers/rtr179-CVaR1.pdf)
- [2002 一般分布作者稿](https://sites.math.washington.edu/~rtr/papers/rtr187-CVaR2.pdf)
- [2002 期刊记录](https://www.sciencedirect.com/science/article/pii/S0378426602002716)
- [2016 arXiv](https://arxiv.org/abs/1602.05130)
- [2016 作者实验室稿](https://stanfordasl.github.io/wp-content/papercite-data/pdf/Carpin.Chow.Pavone.ICRA16.pdf)
- [2016 第 VI 节可读作者稿](https://robotics.ucmerced.edu/sites/g/files/ufvvjh1576/f/page/documents/mainversion2.pdf)
- [2018 全文](https://arxiv.org/html/1805.02946v1)
- [2018 会议记录](https://lics.siglog.org/archive/2018/KretnskMeggendorfer-ConditionalValueatR.html)

下面是针对当前 E6 合同的推导，不能把它当作上述论文已运行过的 E6 实验。

## 1. 有限模型与信息合同

设时域 H 有限，所有动作与转移分支有限。z 是足以确定未来条件分布、合法动作、原策略行为和最终损失的增广状态。它可包含阶段、公开历史或充分统计量、原 F64 charges，以及精确累计费用。

如果只是隐藏的物理状态 Markov，而该状态对控制器不可观测，不能让 LP 策略直接读取它。可用公开历史树或充分的 belief 状态构造有效模型。有限时域、有限分支使完整公开历史树仍然有限，尽管规模可能呈指数增长。

概率核必须采用当前被验证的语义。对这次 E6 实验，这意味着每行原始 F64 概率先转 Fraction 再归一化；单步费用为 F(float(child.charges−state.charges))；任务 N 包含终止在内的策略决策节点数。换成一个理想连续过程或十进制费用模型，是另一个优化问题。

将所有终止结果写为有限集合
\[
\mathcal L=\{\ell_1,\ldots,\ell_K\},\qquad L=-R.
\]
这里必须包括所有合法策略的终止损失支持，不只是基线、Direct、Adam 或 guard 的已访问支持。

## 2. 线性占用测度

对每个阶段 t、增广状态 z、合法动作 a，令
\[
x_t(z,a)=\Pr_\pi(Z_t=z,A_t=a).
\]
非负性和流量约束为
\[
\sum_a x_0(z,a)=\mu_0(z),\qquad
\sum_a x_{t+1}(z',a)
 =\sum_{z,a}P_t(z'|z,a)x_t(z,a).
\]
终止后的吸收步骤不再计入任务 N。可以直接在有限 DAG 上写流守恒，不必显式增加虚拟的后续动作。

终止原子概率 \(y_i=\Pr(L=\ell_i)\) 是 x 的线性函数，且 \(\sum_i y_i=1\)。于是
\[
m(x)=-\sum_i\ell_i y_i,\qquad n(x)=\mathbb E[N]
\]
都线性。任何允许历史依赖和随机化的策略产生这样的流；反过来，在正占用状态设
\[
\pi_t(a|z)=\frac{x_t(z,a)}{\sum_bx_t(z,b)}
\]
即可恢复同样的终止分布。零占用状态可以任取合法动作。额外约束下，LP 解未必给出确定性策略。

## 3. 固定阈值的 LP

采用损失上尾质量 \(1/20\) 的标准 CVaR：
\[
\operatorname{CVaR}_{0.95}(L)
 =\min_{\eta\in\mathbb R}
 \left[\eta+20\sum_i y_i(\ell_i-\eta)_+\right].
\]
这里的原子按适当的分位点质量切分；不是简单把 VaR 点的全部概率都放进尾部。

固定 \(\eta\in\mathcal L\) 后，定义
\[
r_\eta(x)=\eta+20\sum_i y_i(\ell_i-\eta)_+.
\]
正部系数已是常数，所以 \(r_\eta\) 对占用测度是仿射函数。给定同一初始分布、同一 law 下的基线值 \(m_B,n_B,c_B\)，可以加入
\[
m(x)\ge m_B,\quad n(x)\le n_B,\quad r_\eta(x)\le c_B
\]
并最大化
\[
m(x)-\frac14r_\eta(x)-\frac1{100}n(x).
\]
每个固定 \(\eta\) 都是线性规划。均值、任务次数和风险保护是三个约束；J 的加权目标不会代替其中任何一个。

## 4. 为什么枚举完整原子集是精确的

对任何固定策略的有限损失分布，阈值函数是分段线性凸函数，其斜率只在损失原子处改变。最小值可以在某个原子上取得；即使最小值是一整个区间，也可以选取端点原子。因此
\[
\operatorname{CVaR}_{0.95}(L_x)
 =\min_{\eta\in\mathcal L}r_\eta(x).
\]

风险约束的可行域满足
\[
\{x:\operatorname{CVaR}(L_x)\le c_B\}
 =\bigcup_{\eta\in\mathcal L}\{x:r_\eta(x)\le c_B\}.
\]
固定阈值 LP 的每个可行点都满足真实风险上限；反过来，任何满足风险上限的策略，都可用它的最优阈值进入至少一个 LP。

目标最优值也一致。对任意 LP 可行点，
\[
m(x)-\tfrac14r_\eta(x)-\tfrac1{100}n(x)
 \le J(x).
\]
对原问题的任意最优策略 \(x^*\)，选取使 \(r_{\eta^*}(x^*)=\operatorname{CVaR}(L_{x^*})\) 的原子 \(\eta^*\)，它在对应 LP 中可行且目标等于 \(J(x^*)\)。两个方向合起来，所有固定阈值 LP 的最大目标值，等于完整有限模型中这类受约束随机策略的最优 J。

这是覆盖性与最优值等价证明；它不意味着一个固定阈值足够，也不意味着“把阈值作为连续变量”后仍是一个普通 LP。

## 5. 容易越界的六点

**CVaR 对分布概率的性质。** 在固定损失原子上，CVaR 是关于概率向量的若干仿射函数的最小值，因此是凹的。不能把“CVaR 对固定随机样本下的组合损失是凸的”误用到决策会改变分布概率的情况。CVaR 上限可行域一般不是一个凸多面体；这里通过有限个 LP 的并集处理它。

**完整支持。** 从当前策略的 rollout 缓存提取原子，只能得到受限子问题。新的动作可能到达未见过的费用与终止损失，漏掉它们会使“全局最优”的结论失效。

**全局混合风险。** 如果目标是多个 public world 的联合混合分布，必须把 public world 身份与其初始概率纳入同一个模型，并对这个混合使用一个共同阈值。逐 world 求 CVaR 后取平均，通常不是全局 CVaR；逐 world 选不同阈值也不自动给出 pooled 风险保护。

**原策略输入与扩展控制器。** 增广历史、精确累计费用、随机化等能力，可能超过当前固定 Actor 的状态表示和 argmax 架构。最优流量不是一组神经网络权重，更不是一个自动满足 147 参数编辑预算的解。已有 shared147 不相容证明不会被这个归约推翻。

**静态风险与动态风险。** 此处优化的是从固定初始分布出发的整个终止损失的静态 CVaR。它不等同于逐阶段嵌套 CVaR，也不保证重新开始优化任意中途状态时仍选择相同策略。应把策略解释为预先承诺的完整控制器。

**模型与成本。** 该最优性只针对绑定的有限概率核。独立 law、真实环境偏差、数值模型误差、构图/求解/部署推演开销都不在这个结论里。原任务 J 未给内部求解 CPU 定价；若希望优化算力成本，必须先给它一个明确的计价模型，而不是用任务 N 自动代替。

## 6. 对当前 WSP 工作的用途

这个归约可以给出一个明确的、较宽策略类的模型内上界或可行性参考，帮助区分“目标本身不可行”“现有表示/权重支持不可表达”“编辑器未找到可表达解”。但要把参考策略编译回现有 Actor，还需要一个独立、受预算约束的表示与权重可实现性问题，以及完整前向和留出验证。

没有穷尽全部合法增广状态、没有终止原子覆盖证据、没有 LP 原始/对偶验证或策略恢复验证时，不能宣布已经求得这个最优值。本轮没有实现或运行新的通用优化器；第三项已冻结 FOSD 实验继续按原协议完成，不能用这份理论备注替换其结果。
