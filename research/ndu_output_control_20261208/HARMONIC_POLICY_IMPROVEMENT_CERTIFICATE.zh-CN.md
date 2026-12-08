# 递归 harmonic NDU 的策略改进证书

本附录补上推理控制层的一个具体接口：在同一受控生成核、同一偏好和同一
预算定义下，何时可以证明新的动态输出策略不降低根 NDU，以及近似 critic
要给出什么证据才能支持这种结论。它不把有限模型的最优性扩张成神经参数
训练的全局最优，也不声称真实多模态模型已经获得此证书。

## 1. 先固定政策实际使用的信息算子

固定 generator 参数、encoder、合法状态、动作成本、STOP 和 terminal
payoff。对继续策略 σ，写出已经明确选择的信息算子

\[
 (T_t^\sigma v)(s)=i_t^\sigma(s)+
 \frac{\beta_t^\sigma(s)}{
 \sum_{s'}K_t^\sigma(s'\mid s)/v(s')}.
\]

其中 i≥0、β>0，v 严格正。确定动作可以有自己的 i、β；若 σ 是随机 actor，
这里的 K、i、β 必须来自其实际约定的联合动作核，不能把“先观察动作再做
额外 CE”和“联合核只做一次 backup”混为一谈。随机 STOP 的信息时机也必须
另作定义；以下 STOP 是确定的当前边界，T_stop v=g，与 v 无关。

旧策略 π 和候选 σ 的真实值分别满足 U^π=T^π U_next^π 和
U^σ=T^σ U_next^σ，terminal 相同。有限状态/时域用于下面的完全精确参考。
一般状态空间可将求和换成积分，但仍需可测性、可积性和合法可预测控制。

## 2. 精确 performance difference：权重不是普通访问率

在 σ 继续的节点，定义

\[
 A_t^{\sigma,\pi}(s)=(T_t^\sigma U_{t+1}^\pi)(s)-U_t^\pi(s),
\qquad e_t(s)=U_t^\sigma(s)-U_t^\pi(s),
\]
\[
 q_t^{\sigma,\pi}=\sum_{s'}\frac{K_t^\sigma(s'\mid s)}{U_{t+1}^\pi(s')},
\quad q_t^{\sigma,\sigma}=\sum_{s'}\frac{K_t^\sigma(s'\mid s)}{U_{t+1}^\sigma(s')}.
\]

两个分母都用候选 σ 的核，只有 continuation 不同。由倒数差恒等式，

\[
 e_t(s)=A_t^{\sigma,\pi}(s)+\sum_{s'}
 D_t^{\sigma,\pi}(s,s')e_{t+1}(s'),
\]
\[
 D_t^{\sigma,\pi}(s,s')=
 \frac{\beta_t^\sigma(s)K_t^\sigma(s'\mid s)}{
 q_t^{\sigma,\pi}q_t^{\sigma,\sigma}
 U_{t+1}^\pi(s')U_{t+1}^\sigma(s')}\ge0.
\]

证明直接使用
1/q_new−1/q_old=(q_old−q_new)/(q_old q_new)，以及
1/U_old−1/U_new=e_next/(U_old U_new)。没有一阶近似。
在 σ 选择 STOP 的节点，A=g−U^π、D=0；terminal 的 e=0。

从根 w_0(s_0)=1 开始，令

\[
 w_{t+1}(s')=\sum_s w_t(s)D_t^{\sigma,\pi}(s,s').
\]

有限时域展开得到精确恒等式

\[
 U_0^\sigma(s_0)-U_0^\pi(s_0)
 =\sum_{t,s}w_t(s)A_t^{\sigma,\pi}(s).
\]

D 的行和一般不为 1，w 不是真实路径访问概率；它还依赖两策略的真实值。
因此这条等式是理论比较和有限参考的校验式，不能声称只知道旧 critic 就
已经可以算出全部 w。将 σ→π 的微小变化取极限，D 回到已有完整递归伴随
βK/(q²U_next²)，与微分公式一致。

## 3. 可执行的单边政策改进条件

如果在候选策略可到达的每个继续/STOP 节点都有 A≥0，那么由 D≥0 和
共同 terminal 边界，后向归纳给出根及这些可到达节点上的 U^σ≥U^π；
不额外保证未覆盖的不可达节点。证明无需事先计算未知的 U^σ。

在有限模型里，用真实 U^π 在每个节点选择最大 T_a U_next^π，并明确把旧 π
本身保留为合法候选，因此满足上述条件。若旧 π 是随机策略，一般必须把
这个完整混合策略作为候选，不能仅枚举纯动作后便断言“至少可以选回 π”。
对于动作无关 i、β 的联合动作核，q 对随机动作权重仿射，此时才可以缩到
纯动作而不劣于旧混合策略。这不排除真正控制 drift/noise/time allocation
的连续动作核具有内点最优。

动作相关系数的反例：明确规定混合策略的 i、β、q 都按同一动作概率平均。
两个纯动作的 (i,β,q) 分别为 (1/10,9/10,1) 和 (9/10,1/20,1/2)，纯动作
utility 均为 1；各半混合却有

\[
 U_{mix}=\frac12+\frac{19/40}{3/4}=\frac{17}{15}>1.
\]

把这个旧混合强制替换为任一纯动作会损失 2/15。该反例约束的是上面的
通用候选集合声明；本附录实际执行的 64 个模型均使用动作无关 i、β，
其原 source、results 与成立范围不受影响。

对于本文的动作无关 i、β 的有限动作模型，在有限时域 H 下，同时对所有
状态做完整 greedy improvement，每次精确评估新策略，则至多 H 轮使所有
时刻的值达到同一有限模型的 Bellman 值：第一轮
最晚阶段已最优，第二轮再向前一层，以此归纳。这是有限时域动态规划的性质；
不表示神经 actor 做 H 次 SGD 就会达到它，也不表示有限状态集覆盖真实语义。
一般控制集合也需要每轮精确优化整个已声明集合且最大值可达。只比较旧混合
与有限纯动作时，可以得到策略值不下降的保证，但不能宣称求出全部随机控制
中的最优值。

若合法动作或成本预算由状态决定，需要在同一状态空间内比较。跨分支的
非 rectangular 风险/校准约束不能直接逐节点最大化，必须引入足够的风险
预算状态或重新证明约束下的策略改进。

## 4. 用有证据的 critic 区间保守改进

假设确实已经证明旧策略 critic 的逐状态乘法误差界

\[
 e^{-\epsilon}U^\pi(s)\le \widehat U(s)
 \le e^\epsilon U^\pi(s).
\]

对某候选动作，令 q_hat=E[1/Û(S')]。于是

\[
 e^{-\epsilon}q_{hat}\le q_{true}\le e^\epsilon q_{hat},
\]
\[
 L_a=i_a+\beta_a e^{-\epsilon}/q_{hat}
 \le (T_aU^\pi)(s)
 \le i_a+\beta_a e^\epsilon/q_{hat}=R_a.
\]

旧当前值的上界是 e^εÛ(s)。只有当某动作的 L_a 不小于该上界时，才把旧
动作替换为它；否则保留旧策略。STOP 的上下界均为精确 g。这样的所有替换
满足 A≥0，从而整条新政策不降低旧政策的真实 NDU。

这里的 ε 是已证明覆盖所需状态的界，不是拟合训练误差、平均 DEV 误差，
也不是任意神经网络自报的置信度。当前连续 native state 上尚没有这种统一
证书。critic 的 value 界支持 inference 的动作决策；它仍不能替代 generator
training 所需的状态导数/完整 score 或递归伴随证据。

若 q_hat 通过 Monte Carlo 估计，且实际抽样律满足独立同分布，
1/Û∈[l,u]，对预先固定的 N 个查询各取 n 个样本，可用

\[
 r=(u-l)\sqrt{\log(2N/\delta)/(2n)}
\]

给出同时概率至少 1−δ 的 q_hat 区间 [sample_mean−r,sample_mean+r]，再与
[l,u] 相交并按上式传播。所有查询都需要纳入 N；自适应无限查询不能套用
这个固定有限 union bound。若采用自适应查询，须预设条件有效的置信界和
总 δ 分配。hash/PRNG seeds 自身不是这里的 iid 证明。

这种区间只是一个充分构造。高维输出中可能很保守，实际样本数、噪声、
状态覆盖和校准成本必须实测；不能把“存在 Hoeffding 界”当成可扩展性结论。

## 5. 近似改进的 log 误差传播

记 F(v)=log(T exp(v))。在正值域，继续节点的 Jacobian 为

\[
 \frac{\partial F}{\partial v(s')}=
 \kappa\widetilde K(s'),\quad
 \widetilde K(s')=\frac{K(s')}{qU_{next}(s')},\quad
 \kappa=\frac{\beta/q}{i+\beta/q}\le1.
\]

K_tilde 的行和是 1。沿 log U^π_next 到 log U^σ_next 的线段积分，得到精确
的 log 差分表达式，其传播矩阵非负、行和不超过该线段上的 κ 上界。
STOP 行为 0。于是，若每层真实 logged residual
log(T^σ U^π_next)−log U^π ≥−ε_t，其中 ε_t≥0，且该层 κ≤κ_t，则

\[
 \log U_0^\sigma-\log U_0^\pi
 \ge-\sum_{t=0}^{H-1}\left(\prod_{j=0}^{t-1}\kappa_j\right)\epsilon_t.
\]

正即时效用可以使 κ<1；仅把 β 取小、同时 i=0，仍有 κ=1。这个界依据真实
或有效覆盖的 residual，不是对 noisy max 的自动无偏性承诺。

## 6. 规划费用必须进入被比较的政策

真实推理 selector 若为比较动作而复制 native state、生成多个候选 continuation，
这些规划轨迹也消耗实际 CPU/GPU、时间、内存和媒体解码费用。不能只记录
最终选中动作的费用。至少应将 planning 作为显式控制阶段：预留其最坏费用，
在剩余预算中扣除已实现费用，再从正确的新预算状态选择动作，并始终预留
最终交付成本。无法给出上界的 primitive 要有已建模的预算中止规则。

如果 planner 已花费资源，旧策略的比较基线不能仍假装持有原始完整预算。
要证明相对于不规划基线的全局收益，必须比较两个包含全部 planning 开销的
完整策略；否则上述逐节点改进证明比较的是另一对问题。

generator 或 encoder 更新后，状态分布、转移核和旧 critic 误差证书一般
都改变。应重新验证或给出明确的模型变化误差界，不能把前一次 inference
证书直接沿用为 joint training 的全局保证。

## 7. 已执行的独立精确参考

harmonic_policy_improvement_reference.py 使用 64 个确定构造的三步、两状态、
两继续动作及 STOP 的正有理数模型，不抽样、不调用神经库。它已实际完成：

- 384 个节点的精确策略差恒等式，用后向真实值独立对照向前 divided difference；
  在 58 个模型里普通访问概率展开明确不等于真实根值差。
- 1152 个非负 greedy residual 检查；64 个模型在至多 H=3 轮完整策略改进后，
  所有节点值逐个严格等于独立后向 Bellman 计算。
- 768 个有理数 critic 区间动作上下界、354 次通过区间的保守替换；64 个模型
  的整条保守策略均逐状态不降低原值。区间来自人为已知精确误差的有限 fixture。

代码 SHA256：a30cee406362abefb07408aedc85df9f2b56512760097fd2c731a6c56c5e4383。
结果 SHA256：43ad245485f290deb2c62cfc7609166e8a2aa23072c6780dad30dd4f984a62be。
0 neural calls、0 random draws、0 optimizer updates、0 正式 TRAIN/DEV/TEST。
这里没有声称已测真实 planner 费用、媒体质量收益或连续状态统一 critic 误差。
