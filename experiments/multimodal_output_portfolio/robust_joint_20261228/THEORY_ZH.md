# 固定有限联合支持上的 anytime 置信集合与稳健 entropic backup

日期：2026-12-28；源码基线 dcf21de7635ae7f295f87748bee040bc49f62bd5。
本附录推进现有 native_joint_20261223 的 C2：处理按轨迹自适应采集的联合样本、同批数据学得 continuation，以及已声明但暂未观察到的坏结果。
它不重复已有独立分阶段有限 Bellman 定理，也不把未知总体支持、自然生成校准或一般 NDU 求解标记为闭合。
本文件为远端接续版本；本地工作环境离线后，已知源码由本轮工具文本重建，实验另行重新执行，未假定两端原始结果字节相同。

## 1. 统计对象与不可省略的条件

事先固定有限 row 家族 j=1,...,M，每个 row 表示同一冻结 kernel 下的阶段/状态/动作；固定完整联合支持
Omega_j={(r_i,s'_i):i=1,...,K_j}。零次观察的合法原子仍在支持中。
隐藏的真实概率 P_j 可以在某些已声明原子上为零；支持允许保守的有限超集。
reward 与 successor 始终成对，不能以两个边际代替。

在全局决策步 t，row 选择 J_t 只能依赖结果产生之前的信息。
条件于完整过去和本次所选 row，实际联合结果必须仍满足

\[
 \Pr(X_t\in A\mid\mathcal F_{t-1},J_t=j)=P_j(A)
 \quad(A\subseteq\Omega_j).
\]

这里不要求各 row 独立，也不要求访问序列独立；需要的是完整的条件 kernel 不变。
实际生成器参数、输入状态抽象、任务评分、reset 规则、decoder 或环境变化后，不能继续套用旧 P_j。
不同历史映射到同一状态但仍改变下一步 law，意味着 Markov 状态不足，亦违反此式。
人工写入的版本字符串只能检测已申报改变，不能证明没有静默漂移。

完整支持不能用已观察到的原子集合代替。连续原始 reward 不满足有限支持前提；若先固定量化器，定理仅覆盖量化后的 law。
量化误差、状态压缩误差和未观察的总体尾部仍需独立界。未采样 row 不存在经验中心；实现明确拒绝，由调用者选择已声明 fallback 或完整 simplex，不填零。

## 2. 对自适应访问和所有样本数同时有效的 TV 球

令 P_hat_{j,n} 为 row j 的前 n 次访问经验律，TV 约定为半个 l1 距离。
固定总失败预算 0<alpha<1。对 K_j>=2 定义

\[
 d_{j,n}=\min\left\{1,\sqrt{
 \frac{\log[(2^{K_j}-2)M\pi^2 n^2/(6\alpha)]}{2n}}
 \right\};\qquad d_{j,n}=0\text{ if }K_j=1.
\]

**命题 1。** 在上述条件下，以概率至少 1-alpha，对所有 row 和所有已经达到的访问次数同时有

\[
 \operatorname{TV}(P_j,\widehat P_{j,n})\le d_{j,n}.
\]

**证明。** 固定 row j 和非平凡原子子集 A。每次选中该 row 时，
1{X in A}-P_j(A) 是条件均值为零、区间宽度为一的增量；未选中时增量为零。
Hoeffding 条件矩母函数界给出非负超鞅

\[
 L_t(\lambda)=\exp\left\{\lambda\sum_{k\le t:J_k=j}
 [1\{X_k\in A\}-P_j(A)]-\lambda^2N_j(t)/8\right\}.
\]

在第 n 次访问时停止，用有界停止时间近似及 Fatou 引理可得
E[L_tau 1{tau<infinity}]<=1。Markov 不等式并取 lambda=4d 给出
Pr(tau_n<infinity, P_hat(A)-P_j(A)>d)<=exp(-2nd^2)。
有限集合上 TV(P,Q)=max_A[Q(A)-P(A)]；补集已包含反方向，所以不再额外乘二。
对 2^K-2 个非平凡子集 union bound，再分配
alpha_{j,n}=6alpha/(M*pi^2*n^2)，对 row 与 n 求和恰好不超过 alpha。
当未裁剪半径超过一时 TV<=1 确定成立；单原子完整支持亦确定无误差。证毕。

这是朴素 alpha-spending 构造，宽度为 O(sqrt((K+log M+log n+log(1/alpha))/n))。
并未声称它达到更精细 confidence sequence 的 log log n 速率。
不能在看到结果后删掉 row、原子或修改失败预算来获得较窄结论。

## 3. 一个 law 事件同时覆盖所有 continuation

在命题 1 的同一个事件上，真实 P_j 位于球
B_j={q>=0,sum q=1,TV(q,P_hat)<=d}。
对任意有限 continuation v，设置 x_i(v)=r_i+v(s'_i)，并固定正 eta：

\[
 C_\eta(x;q)=-\eta^{-1}\log\sum_iq_i e^{-\eta x_i},\qquad
 C^-_j(v)=\inf_{q\in B_j}C_\eta(x(v);q),\quad
 C^+_j(v)=\sup_{q\in B_j}C_\eta(x(v);q).
\]

于是 C^-_j(v)<=C_eta(x(v);P_j)<=C^+_j(v) 对**全部 v 同时成立**。
可以将本层/未来层同批数据训练出的随机 v_hat 代入，不需要将它误当作独立固定目标。
关键代价是控制完整 finite law，而不是只控制一个数据依赖 payoff 的均值。
这个结果不允许数据依赖地改写实际动力学 P_j；训练 generator 后必须开始新 kernel epoch。
实数事件也覆盖所有正 eta，但优化目标在一个策略比较中仍须固定，不能把改效用尺度冒充质量提高。

## 4. TV 球上的精确极值：未见坏原子有实际作用

因为 -log(.)/eta 严格递减，最小化 CE 等价于最大化线性指数矩。
因此可以不用通用非线性优化器：

1. 取一个最小 payoff 原子作为接收者，包括当前经验质量为零的原子。
2. 按 payoff 从大到小，依次从其他原子移走质量给接收者。
3. 总移动量不超过 d；供体耗尽或接收者质量达到一后停止。

反向排序并向最大 payoff 原子转移，给出 CE 的上界。
**命题 2。** 这个算法在声明有限支持的 TV 球上给出实数算术精确上下极值。

**证明。** 任意可行 q-p 可拆为等总质量的正负部分，其总质量 t<=d。
正部分的每单位收益最多是最大指数值；全部给达到该值的一个原子即可实现上界。
负部分应先从指数值最低的原子拿走，这是有容量上限的线性背包，交换论证给出排序贪心最优。
转移总量继续增加不会降低指数矩，直到 d 或可转移质量用尽。最小指数矩同理。证毕。

核心复杂度 O(K log K) 时间、O(K) 内存；最坏 law 的排序不依赖 eta 的大小，只需 eta>0。
测试使用带绝对值辅助变量的 SciPy LP 独立核验，而不是重复同一排序算法。
代码使用 F64 稳定指数计算，未提供有向舍入误差界；源码通过不等于总体条件已验证。

## 5. 多步控制的有用推论

给定完整有限时域模型、固定已知终端 g、同一可行状态/动作表及完整 kernel family，
用 max_a C^-_{t,s,a}(v)、max_a C^+_{t,s,a}(v) 分别反向得到 V^- 和 V^+。
令 pi^- 为下界递归中选出的完整贪心策略。
在命题 1 的 law 事件上，利用 CE 对 continuation 的单调性逐层归纳：

\[
 V^-\le V^{\pi^-}_{P}\le V^*_{P}\le V^+,
 \qquad V^*_{P}-V^{\pi^-}_{P}\le V^+-V^-.
\]

这不要求跨阶段样本独立；三个递归都只依赖同一个覆盖所有 continuation 的 law 事件。
矩形 row 球允许对手在不同节点取不同 law，可能比“一个固定未知世界”保守，但包含真实世界足够推出上述界。
STOP 必须有真实已知收益或自己的合格联合 row，预算/输出义务必须包含在状态/合法动作表。
本目录实现 row 置信集合和极值原语；没有将这条推论说成已接通多步生产 planner。

## 6. 失效触发和不能关闭的部分

遇到下列情形必须停止沿用旧区间：观察到声明支持之外的 (reward,successor)；改变 kernel/model/objective/量化器；
state aliasing 使历史继续影响条件 law；只保留成功样本；用未来结果选择是否记入当前样本；无法界定完整 row 家族。
实现拒绝已申报的版本不一致、越界原子、空 row、缺失 successor continuation 和非法数值。
仍不能从这些拒绝逻辑中推断自然数据的全支持或 stationarity 已成立。

固定风险模型、全模态自然 decoder、HCSN 边界敏感度、端到端 law-changing 梯度与 HIA 数值后端仍是各自独立任务。
任何接口接入都不得把此 Python 参考结果自动写为现有 native population_error_bound，除非数据 owner 真正满足全部条件。

## 7. 评价口径和相关一手资料

单次训练样本决定一个策略，条件 CE 的平均后悔可衡量训练选择误差；它不是训练随机性揭示之前的 root CE。
实验同时对训练重复的经验策略混合和真实 outcome law 做 entropic 聚合，报告 root CE；两种指标明确区分。
混合比例来自有限重复样本，所以该 root CE 仍是诊断估计，不是精确积分了全部可能训练数据的理论数值。

- Howard, Ramdas, McAuliffe, Sekhon (2021), *Time-uniform, nonparametric, nonasymptotic confidence sequences*, Annals of Statistics 49(2):1055–1080, DOI [10.1214/20-AOS1991](https://doi.org/10.1214/20-AOS1991)；[作者论文](https://arxiv.org/abs/1810.08240)。该文给出更精细的 time-uniform 方法；本附录的朴素 alpha-spending 界已完整自行证明，未借用其较优速率。
- 已有 NDU/Merton/联合生成与分阶段置信界来源见 [前一轮理论](../native_joint_20261223/THEORY_ZH.md) 和 [有限时域附录](../native_joint_20261223/FINITE_HORIZON_SPLIT_ZH.md)。
