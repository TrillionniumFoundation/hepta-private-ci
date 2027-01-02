# 森林解析求值接入部分观察控制的准入条件

日期：2027-01-02。本文不修改完整观察森林代码，不运行新实验。结论是：**精确混合预测或森林配分函数，不自动成为保持隐参数先验、仅依观察行动的最优控制。** 本文给出联合路径密度的可观察控制准入、条件最优反馈共用的充分条件，以及抽取隐参数之前定义的根风险预算应使用的总体对偶关系；第 9 节进一步给出两条件环境的共同对偶二次闭式解。

## 1. 查重与本次增量

已全文核对固定 `27944c924debe7f03289d15b506e1bbffbb9ceaf` 的以下原件：

- [ARCHITECTURE_INFORMATION_CONTROL_ZH.md][architecture]：有界执行器破坏一般指数线性化、信息充分性与原任务合同。
- [partial_observation_20270101/THEORY_ZH.md][partial]：先验保持条件 E[L|Θ]=1、联合 Gibbs 改变隐参数边际、先验保持仍不足的观察适应性反例、二点漂移过滤、belief 增广后的匹配矩阵失配，以及合法有限动作组合。
- [shared_budget_feedback_20270101/THEORY_ZH.md][feedback]：完整观察、已知被动参数下的固定根对偶、路径密度、相位反馈、条件风险与事件边界。

因此，上述先验反例和过滤矩阵不是本轮新增证明，不能再次计为“关闭新的理论 blocker”。本文的新接入说明是：把观察适应性写成联合密度鞅系数的判据；说明条件最优反馈何时可共同执行；明确随机环境的根风险通常是条件 logistic 的先验平均，其原目标增量也通常不是一个总体 Bernoulli KL。所用数学仍为既有条件期望、Girsanov、过滤和凸对偶工具，不主张一般新理论或完整部分观察最优控制已实现。

## 2. 固定问题：隐参数不能由动作重新抽取

考虑有限时域 [0,T]，σ>0 已知，X₀=x₀ 固定。静态 Θ 取有限值 θ₁,…,θₘ，先验 μⱼ>0，在时刻 0 抽取且不由控制改写。被动联合律 P 下，Θ 与 Brownian 运动 W 独立，

\[
dX_t=\Theta\,dt+\sigma\,dW_t.
\]

完整滤过为 \(\mathcal F_t=\sigma(\Theta,W_s:s\le t)\) 的通常增广；可用观察滤过为 \(\mathcal G_t=\sigma(X_s:s\le t)\) 的通常增广。控制只允许 \(\mathcal G\)-可预测，并且自身已执行动作可知。本文不额外授予 Θ 标签、未来路径或独立未声明传感器。

受控模型及能量为

\[
dX_t=(\Theta+u_t)dt+\sigma\,dW_t^u,
\qquad J(u)=E_{Q^u}\!\left[C_\Theta+\int_0^T\frac{\lambda u_t^2}{2\sigma^2}dt\right],
\quad \lambda>0. \tag{2.1}
\]

C 可依赖路径且一致有界。使用联合 Girsanov 表示时，要求每个条件律 P(·|Θ=θⱼ) 下的指数密度是真鞅；有界控制是一个充分准入条件。有限能量本身不能未经检查替代真鞅条件。

若

\[
L_T^u=\exp\left\{\int_0^T\frac{u_t}{\sigma}dW_t
-\frac12\int_0^T\frac{u_t^2}{\sigma^2}dt\right\},
\]

则每个条件指数平均为 1，故

\[
\boxed{E_P[L_T^u\mid\Theta]=1,
\qquad Q^u(\Theta=\theta_j)=\mu_j.} \tag{2.2}
\]

在对应熵等式的准入下，\(\lambda D(Q^u\Vert P)\) 等于式 (2.1) 的能量。式 (2.2) 是保留环境初始边际的条件，不是禁止 Bayes 学习：新观察仍会改变当前后验。在已观察历史上开始新的未来控制，必须保留该时刻真实后验作为未来问题的初始参数分布。

这里是一个连续观察活动段模型。加入首达、reset、不应期或仅事件观察，需要保留各自相位、边界与过滤规则；本文没有将这个简化模型当成新的 HCSN 物理资格面板。

## 3. 联合路径密度的可观察控制准入

只检查 E[L|Θ]=1 还不够。下面给出适用于一个已提出密度 L 的精确弱可实施判据。

**命题。** 在第 2 节的联合 Brownian 空间上，设 \(0<a\le L\le b<\infty\)、E_P L=1，并满足 E_P[L|Θ]=1。令

\[
M_t=E_P[L\mid\mathcal F_t],\qquad
M_t=1+\int_0^t H_s\,dW_s,\qquad v_t=H_t/M_t. \tag{3.1}
\]

则 Q=LP 可由只使用原观察、漂移作用于 X 的控制弱实现，当且仅当 v 有 \(\mathcal G\)-可预测版本；对应控制为 u=σv。若另有幅度、动作集或执行限制，还必须核 u 属于这些限制。

**证明。** 对有限 Θ，分别在条件 Brownian 空间应用鞅表示，再合并即可得到 (3.1)。先验条件使 M₀=1；正上下界使 M 全程正且有界。若 v 可观察，M 是其真指数鞅。在 Q 下 \(W^Q=W-\int vdt\) 为相对于完整滤过的 Brownian 运动，且 Θ 保留 μ；因此 \(dX=(\Theta+\sigma v)dt+\sigma dW^Q\)，控制可观察。上下界还保证相应熵与能量有限。反之，可实施联合密度的 Girsanov 系数就是 u/σ；Brownian 表示唯一性给出 v=u/σ，故 v 必须可观察。∎

该命题证明的是给定候选律的弱可实施性。真实强反馈的存在唯一性、连续/有限精度执行及 owner 采用需要另外核验，不能由密度表示直接授予。

尤其应检查的是 **v 的可预测性，不是要求联合 L 本身只依赖观察**。例如常数合法控制 u=a₀ 的联合密度为

\[
L_T=\exp\left\{\frac{a_0}{\sigma^2}
[X_T-x_0-\Theta T]-\frac{a_0^2T}{2\sigma^2}\right\}.
\]

它通常显式依赖隐含 Θ，但 v=a₀/σ 是可观察常数，因而合法。相反，保持先验的逐 Θ 归一化密度，其鞅系数仍可能依赖未观察 Θ；原部分观察理论已经给出此类严格反例。[partial]

## 4. 全局 log-sum-exp 的不可实施反例

令 \(Z_\theta=E_{P_\theta}e^{-C_\theta/\lambda}\)。无条件联合 Gibbs 密度

\[
L_{pool}(\theta,\omega)=
\frac{e^{-C_\theta(\omega)/\lambda}}{\sum_j\mu_j Z_{\theta_j}}
\]

满足 \(E[L_{pool}|\Theta=\theta]=Z_\theta/\sum_j\mu_jZ_{\theta_j}\)，从而将先验改成与 μⱼZθⱼ 成比例的分布。除非各 Zθ 相等，否则违反式 (2.2)；相等也仍须检查第 3 节的可预测性。

一个全精确的例子是 Θ∈{0,1} 均匀，\(C_\Theta=\lambda\log3\,\Theta\)，与动作和路径无关。所有合法控制下 E C=λlog3/2，能量非负且 u=0 可取，所以

\[
V_{partial}=\frac\lambda2\log3.
\]

无条件 Gibbs 的 Z=(1+1/3)/2=2/3，将 Q_pool(Θ=1) 改为 1/4，虚构值 \(\lambda\log(3/2)\)。二者差为

\[
\frac\lambda2\log3-\lambda\log(3/2)
=\lambda\log(2/\sqrt3)>0. \tag{4.1}
\]

这里没有通过控制改变任何轨迹费用，所谓改善全部来自非法改先验。该例是原文先验反例的另一组精确常数，不是新实验。

如果 Θ 在动作前已经观察，且每个条件 Gibbs 控制可达并可共同可测地选择，则完整信息值为

\[
V_{full}=E_\mu[-\lambda\log Z_\Theta],
\qquad
-\lambda\log E_\mu Z_\Theta\le V_{full}\le V_{partial}. \tag{4.2}
\]

第一不等式为 Jensen；第二来自观察限制缩小控制族。已观察参数也不能把“先按条件优化再取期望”换成“先混合 Z 再取 log”。全局 log-sum-exp 一般只是放松了参数边际约束的问题的下界。

## 5. 二点漂移过滤与匹配失效

取 θ₀<θ₁、\(\pi_t=Q^u(\Theta=\theta_1|\mathcal G_t)\)、\(m(\pi)=\theta_0+(\theta_1-\theta_0)\pi\)。连续观察及已知动作给出似然比

\[
\log\frac{\pi_t}{1-\pi_t}
=\log\frac{\pi_0}{1-\pi_0}
+\frac{\theta_1-\theta_0}{\sigma^2}
\left(X_t-x_0-\int_0^t u_sds\right)
-\frac{\theta_1^2-\theta_0^2}{2\sigma^2}t. \tag{5.1}
\]

对 logistic 应用 Itô 公式，后验漂移项抵消。在同一个观察创新 Brownian 运动 I 下，

\[
dX=(m(\pi)+u)dt+\sigma dI,
\qquad d\pi=c(\pi)dI,
\qquad c(\pi)=\frac{\theta_1-\theta_0}{\sigma}\pi(1-\pi). \tag{5.2}
\]

因此增广状态 (x,π) 的噪声向量为 (σ,c)，控制方向为 (1,0)。令 R=λ/σ²，则

\[
A=\begin{pmatrix}\sigma^2&\sigma c\\\sigma c&c^2\end{pmatrix},
\qquad \lambda BR^{-1}B^\top
=\begin{pmatrix}\sigma^2&0\\0&0\end{pmatrix}. \tag{5.3}
\]

c≠0 时二者不匹配。控制是已知的动作，已从似然残差扣除；不能把后验噪声方向误当作另一个可自由施加的动作方向。

在光滑活动内域、无其他运行费且 (x,π) 为充分状态时，HJB 为

\[
V_t+mV_x+\tfrac12\sigma^2V_{xx}+\sigma cV_{x\pi}
+\tfrac12c^2V_{\pi\pi}-\frac{\sigma^2}{2\lambda}V_x^2=0.
\]

代入 V=−λlog h，得到

\[
h_t+mh_x+\tfrac12\sigma^2h_{xx}+\sigma ch_{x\pi}
+\tfrac12c^2h_{\pi\pi}
-\frac{\sigma c h_xh_\pi+\tfrac12c^2h_\pi^2}{h}=0. \tag{5.4}
\]

最后一项一般不消失，所以不能对任意费用使用同一 Cole–Hopf 线性化。c=0 的已知参数/相同漂移退化，或某类价值碰巧使该项消失，是特殊可解范围，不是一般结论。式 (5.1)–(5.4) 与既有 β 记号的过滤推导相同，本文仅按当前准入问题重列。[partial]

例如第 4 节费用下，真实分离价值为 V(t,x,π)=λlog3·π，u*=0；它满足 HJB。但 h=e^(−log3·π) 的被动线性生成元项为 c²(log3)²h/2，在 c≠0 时严格正。这个直接检查也说明正确过滤与无控制信息学习并不会恢复一般指数线性化。

## 6. 森林解析块可以怎样合法复用

### 6.1 预测与控制分别准入

当前森林入口读取已知 β、D、reset、不应期、完整位置/年龄、历史、资源和共同终点；它不包含未知 Θ、观察律或参数后验接口。[implementation] 给每个 θ 条件化后，若被动单元仍独立且费用图为森林，可以分别精确求 hθ。由真实后验混合这些条件预测是合法预测；不能据此将混合 h 的 Gibbs 律称为可执行最优控制。

共同隐参数还会使混合后的不同 Cell 相关：Σμθ∏ᵢpᵢ,θ 一般不等于 ∏ᵢΣμθpᵢ,θ。各单元混合边际不能替代联合资源事件概率。这个限制不否定当前已知完整根状态代码的正确范围。

### 6.2 条件最优反馈共用的充分条件

对同一原目标与固定 δ，假定每个条件模型的最优值 Vθ 和唯一 Gibbs 路径律可达。逐 θ 归一化 \(L_\theta=e^{-(C_\theta+\delta1_A)/\lambda}/Z_\theta(\delta)\) 保留 μ，但还需可观察的鞅系数。

一个可直接证明的充分条件是：在所有实际可能的观察历史上，后验质量为正的各 θ 给出的最优控制具有**共同的可观察版本** u*，且满足原动作/能量约束。对任何可观察策略 u，逐条件有 Jθ(u)≥Vθ，故 J(u)≥ΣμθVθ；共同 u* 逐条件取等，即

\[
V_{partial}=\sum_\theta\mu_\theta V_\theta.
\tag{6.1}
\]

在正则已知参数森林内，需检查的条件系数为 \(u_i^\theta=2D_i\partial_{x_i}\log h_\theta\)。固定 θ 的归一化常数不同不妨碍共同控制；不能反过来要求联合终端密度本身可观察。若条件反馈依赖未揭示 θ 且无法形成共同观察版本，这个充分条件失败，应回到真实 belief 控制，而不是选择一个“最佳 θ”或平均最优反馈后宣称最优。

该条件是全可达观察历史的性质；有限点上数值相同不构成适应性证明。第 4 节仅参数费用例满足共同 u*=0，因此部分/完整信息值相同，但仍不等于无条件 log-sum-exp。

## 7. 抽取 Θ 之前定义的根预算：通常没有一条总体 logit

本节先讨论 Θ 在动作前可观察的条件最优控制；若用于部分观察，必须额外满足第 6.2 节等可实施条件。否则以下风险描述的是完整信息放松，不是实际部分观察策略。

根预算为 \(Q(A)\le\varepsilon\)，定义在 Θ 抽取之前；使用一个共同固定 δ≥0。每个 θ 的未加罚条件分区为 \(G_\theta=E_{P_\theta}[e^{-C_\theta/\lambda}1_{A^c}]\)、\(B_\theta=E_{P_\theta}[e^{-C_\theta/\lambda}1_A]\)，令 qθ,0=Bθ/(Gθ+Bθ)，\(Z_\theta(\delta)=G_\theta+e^{-\delta/\lambda}B_\theta\)。固定 μ 后，

\[
q_\theta(\delta)=
\frac{e^{-\delta/\lambda}B_\theta}
{G_\theta+e^{-\delta/\lambda}B_\theta},\quad
\mathcal V(\delta)=\sum_\theta\mu_\theta[-\lambda\log Z_\theta(\delta)],
\quad q(\delta)=\sum_\theta\mu_\theta q_\theta(\delta).
\tag{7.1}
\]

Θ 的有限支持与有界费用允许直接微分，给出

\[
\mathcal V'(\delta)=q(\delta),\qquad
q'(\delta)=-\frac1\lambda E_\mu[q_\Theta(\delta)(1-q_\Theta(\delta))]
=-\frac{q(1-q)-\operatorname{Var}_\mu(q_\Theta)}\lambda. \tag{7.2}
\]

单一总体 logistic 应满足 q′=−q(1−q)/λ，因此除条件风险在该区间相同等退化情形外，不是同一方程。**共同 δ 仍可用于对偶，失去的是单条总体 logit 的闭式反演。** 在存在混合条件事件时 q 严格下降，可在真实可行范围求单调根；结构必越界参数的先验质量形成不能被有限倾斜消除的风险下界。不能分别拟合每个 θ 的 ε 后混成原根问题。

一个精确有限事件例子：两参数各占一半，q₀,0=1/4、q₁,0=3/4、δ=λlog3。条件风险为 1/10 和 1/2，总体为 **3/10**；把总体初始风险 1/2 代入单 logit 则错误得到 **1/4**。这是代数例，不是新物理实验。

原目标也须用条件平均恢复：

\[
J(Q_\delta)=\mathcal V(\delta)-\delta q(\delta)
=\sum_\theta\mu_\theta V_{\theta,0}
+\lambda\sum_\theta\mu_\theta
D_{Ber}(q_\theta(\delta)\Vert q_{\theta,0}). \tag{7.3}
\]

一般不能将最后一项换成 \(\lambda D_{Ber}(q(\delta)\Vert q(0))\)；后者由相对熵联合凸性只是下界。已知参数的当前森林代码只有一个固定 θ，式 (7.1)–(7.3) 正好退化回它原有的 logit 与 Bernoulli KL 身份，因此本节不推翻其已声明合同。

## 8. 可用范围与下一步

| 输入/目标 | 当前可采取的正确处理 |
| --- | --- |
| 已知完整参数与状态 | 沿用现有森林求值、固定根反馈与数值资格 |
| 不控制环境的被动预测 | 采用真实后验混合条件核，保留共同潜变量导致的相关性 |
| Θ 在动作前揭示、根约束在揭示前定义 | 条件求值后按原先验平均目标/风险，以同一 δ 解总体根；不用混合配分函数偷换先验 |
| 未揭示 Θ，但条件最优反馈可共同观察执行 | 按第 3、6 节证明准入；取得部分观察最优性的明确有限子类 |
| 条件反馈依赖未知 Θ、belief 匹配失败 | 建立真实 belief Bellman/HJB/FBSDE 与可验证近似；先声明状态、信息、动作与原成本 |

真正接入时需要固定观察过程、实际后验、参数边际、联合条件核、反馈适应性和根预算定义。若加入幅度约束、离散观察、reset 或私有目标，分别重建相关生成元、边界和控制合同；不能由本简单模型外推。

本文没有新增控制器、实验、任务收益或 owner 回执。未解决一般部分观察森林控制的全局闭式解、任意非线性过滤、全可达域数值资格或长期采用；它为原解析块提供可审计的准入与不能交换的运算顺序。

## 9. 两环境根风险预算的二次闭式解

本节补充两条件环境的精确根反演，只使用代数推导；模型与冻结数值资格保持不变。

### 9.1. 合同与记号

沿用本文第 3、6、7 节的合同：环境在行动前已揭示，或在所求固定对偶下，各条件最优反馈具有共同的观察可预测版本。各条件模型的 Gibbs 最优律须可实施；同一原费用、同一温度 λ>0、同一事件 A、绝对终点及原动作限制均保持不变。

两个环境的根权重为 w、1−w，取 0<w<1。权重是所声明根问题的环境分布，不随对偶倾斜。令

\[
Q_{i,0}\propto e^{-C_i/\lambda}P_i,\qquad
p_i=Q_{i,0}(A)\in(0,1),\qquad
r_i=\frac{p_i}{1-p_i},\qquad
q_0=wp_1+(1-w)p_2.
\]

pᵢ 是未加预算罚金的条件 Gibbs 风险；除非原费用允许，不能用被动概率替代它。对同一个 δ≥0，置 t=e^(−δ/λ)∈(0,1]，则

\[
q_i(t)=\frac{r_i t}{1+r_i t},\qquad
q(t)=wq_1(t)+(1-w)q_2(t).
\tag{9.1}
\]

本节求解严格内点约束 0<ε<q₀ 的共同根对偶。

### 9.2. 二次方程的独立推导

合并式 (9.1) 的分母，得到

\[
q(t)=\frac{[wr_1+(1-w)r_2]t+r_1r_2t^2}
{1+(r_1+r_2)t+r_1r_2t^2}.
\]

对 t≥0，分母严格正，因此 q(t)=ε 等价于

\[
\boxed{At^2+Bt-\varepsilon=0,\qquad
A=(1-\varepsilon)r_1r_2,\qquad
B=wr_1+(1-w)r_2-\varepsilon(r_1+r_2).}
\tag{9.2}
\]

这里 A>0。两个实根的积为 −ε/A<0，因此恰有一个正根。又有

\[
P(0)=-\varepsilon<0,\qquad
P(1)=(q_0-\varepsilon)(1+r_1)(1+r_2)>0,
\]

其中 P(t)=At²+Bt−ε，所以唯一正根严格位于 (0,1)。也可直接验证

\[
\frac{dq}{dt}=\frac{wr_1}{(1+r_1t)^2}
+\frac{(1-w)r_2}{(1+r_2t)^2}>0,
\]

从而 δ↦q(e^(−δ/λ)) 严格下降，没有第二个非负共同根对偶。

### 9.3. 闭式解与算术注意

令 Δ=B²+4Aε，则

\[
\boxed{t_* =\frac{\sqrt\Delta-B}{2A}
=\frac{2\varepsilon}{\sqrt\Delta+B},\qquad
\delta_*=-\lambda\log t_*>0.}
\tag{9.3}
\]

所有分母在上述严格内点合同下均为正。为了避免直接使用两接近正数相减，代数上可按 B 的符号选择：B≥0 时采用右侧有理化式；B<0 时采用左侧式。这只是等价表达，不是新的浮点资格声明；极端赔率、下溢、溢出及对数求值仍须遵守原精度合同。

这说明“两环境”存在二次闭式子类，并不恢复一条总体 logit。更多环境通常对应更高次数的有理方程，不能据此宣称一般根反演已取得同类闭式。

### 9.4. 边界

- ε=q₀ 时 t*=1、δ*=0；ε>q₀ 时约束不活跃，应取 δ=0，而非取负对偶。
- ε↓0 时 t*↓0、δ*↑∞。更具体地，令 m=wr₁+(1−w)r₂>0，则 t*∼ε/m、δ*=λlog(m/ε)+o(1)。ε=0 不存在本严格正密度族内的有限对偶；可能的零风险极限及其可实施性必须另行审查，不能据此宣称所有控制均不可行。
- w=0 或 1 时退化为单环境；若 p₁=p₂=p，任意 w 都给出原单一 logit：t*=ε(1−p)/[p(1−ε)]。
- pᵢ=0 或 1 不属于式 (9.2) 的严格内点赔率合同。相应条件风险分别恒为 0 或 1；概率为 1 的环境权重产生结构风险下界。应先分离这些确定项，再求剩余条件风险，不能向赔率式直接代入无穷大。

### 9.5. 原精确例的复核

取 w=1/2、p₁=1/4、p₂=3/4、ε=3/10，则 r₁=1/3、r₂=3，且

\[
A=\frac7{10},\qquad B=\frac23,\qquad
\Delta=\frac{289}{225},\qquad
t_* =\frac{17/15-2/3}{7/5}=\frac13.
\]

因此 δ*=λlog3。代回条件风险，q₁=1/10、q₂=1/2，根风险为 (1/10+1/2)/2=3/10，完全一致。这是精确分数代数检查，不是数值实验。

### 9.6. 此解关闭什么、不关闭什么

该式解决的是**两个给定条件模型、固定原环境权重的共同根对偶反演**。算出 δ* 后，仍须证明相应条件最优律符合开头的观察适应性与执行合同；隐藏环境下不能仅凭解出二次方程就实施分别依赖环境标签的控制。若只知道固定 δ* 存在共同观察反馈，结论也仅覆盖该 δ*，不自动覆盖全部对偶区间。

在条件最优律可实施且 q(δ*)=ε 时，原有拉格朗日最优性结论可直接应用：任一可行策略 u 满足 J_C(u)≥𝒱(δ*)−δ*ε，而该候选取等，其中 𝒱 是条件罚后最优值的原权重平均。原目标仍按条件 Bernoulli KL 的加权和恢复；不能改用混合配分函数或一个总体 Bernoulli KL 等式。

后续反馈继续使用同一根 δ*、原绝对终点及真实当前状态，不在每条观察历史上重新拟合 ε。本节不关闭一般部分观察可实施性、belief 匹配失效、任意多环境闭式控制或端到端能力收益问题。

[architecture]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/27944c924debe7f03289d15b506e1bbffbb9ceaf/research/hcsn/audit_fbsde_20270101_ee51/continuation_20270101/ARCHITECTURE_INFORMATION_CONTROL_ZH.md
[partial]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/27944c924debe7f03289d15b506e1bbffbb9ceaf/research/hcsn_fbsde_review_20261231/partial_observation_20270101/THEORY_ZH.md
[feedback]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/27944c924debe7f03289d15b506e1bbffbb9ceaf/research/hcsn_fbsde_review_20261231/shared_budget_feedback_20270101/THEORY_ZH.md
[implementation]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a543b6bc613d00a302ebdaf8d91d63e56b502595/tools/hcsn/stateful_linear_operator_20261231_r19/forest_budget_feedback.py
