# 参数 FBSDE 的有限误差成本与可行扩散调度

状态：完整解析推导待独立复核。本稿不运行模型、数组、数值求解器或云任务，不改变任何已冻结的科学实验门。它接续 `LQ_FBSDE_HARD_ENDPOINT_LIMIT_V1_ZH.md`（SHA-256 `c4aa9ec3f983afec214d6a6c70d0442de26185f0ebfb3c1072f77c8f9a454d16`）给出两个正向接口：固定正噪声下用有限误差预算确定控制代价；允许另行设计扩散时，精确判断硬端点是否有有限能量解。

## 1. 固定对象、过滤与代价

给定确定的有限实矩阵 A∈R^(m×d)、初始参数 θ0∈R^d、目标 y∈R^m、T>0、ν>0。B 是同一过滤上的标准 q 维 Brownian motion。Σ:[0,T]→R^(d×q) 为确定性可测函数，满足 ∫||Σ(t)||F²dt<∞。状态为

\[
d\theta_t=u_t\,dt+\Sigma(t)\,dB_t,\qquad \theta_0\text{ 给定}.
\]

控制非预知、渐进可测，准入要求 E∫||u_t||²dt<∞。运行成本记为

\[
C(u)=\frac1{2\nu}\mathbb E\int_0^T\|u_t\|^2dt.
\]

这些条件保证漂移积分和 Ito 积分在 T 有连续延拓，且 E sup_t||θ_t||²有限。后文的有限终端罚使用

\[
V_\kappa=\inf_u\{C(u)+\tfrac\kappa2\mathbb E\|A\theta_T-y\|^2\},\qquad \kappa\ge0.
\]

所有误差均为该已知线性观察算子的期望平方误差。它不等于 token accuracy、概率 KL、逐样本保护或真实模型端到端风险。参数先验 θ0 也不等于自然语言初始 input。

## 2. 一般确定扩散的有限罚解

令 Q=AᵀA，e=Aθ0−y，Fκ=I+νTκQ，Hκ=I+νTκAAᵀ，并定义

\[
P_\kappa(t)=\kappa Q[I+\nu\kappa(T-t)Q]^{-1}.
\]

有限 κ 的精确值为

\[
\boxed{
V_\kappa=\frac\kappa2e^\top H_\kappa^{-1}e
+\frac12\int_0^T\operatorname{tr}
\bigl[P_\kappa(t)\Sigma(t)\Sigma(t)^\top\bigr]dt.}
\tag{1}
\]

反馈仍为

\[
u_t^\kappa=-\nu\kappa[I+\nu\kappa(T-t)Q]^{-1}
(Q\theta_t-A^\top y).
\tag{2}
\]

**证明。** 任意中间状态 (t,θ) 的候选值由 `κ(Aθ−y)ᵀ[I+νκ(T−t)AAᵀ]⁻¹(Aθ−y)/2` 加上从 t 到 T 的噪声积分给出。其 Hessian 为 Pκ(t)。二次系数满足 Riccati 方程 Pκ′=νPκ²；噪声积分的时间导数在几乎处处等于 −tr(PκΣΣᵀ)/2。因此候选满足带确定性可测扩散的 HJB 积分形式。它在时间上绝对连续、在 θ 上二次光滑；带绝对连续时间项的 Ito 公式适用。

沿任意准入控制积分配方得到

\[
C(u)+\tfrac\kappa2\mathbb E\|A\theta_T-y\|^2
=V_\kappa+\frac1{2\nu}\mathbb E\int_0^T
\|u_t+\nu\nabla_\theta V(t,\theta_t)\|^2dt.
\tag{3}
\]

有限 κ 下梯度的仿射系数有界，状态二阶矩和 Σ 的平方积分保证随机积分具有零期望。线性反馈 (2) 有有限能量并使右端平方项为零，故 (1) 是全准入类的最优值。Σ 不必与 Q 交换；trace 中保留完整协方差。若 Σ=σI 且 q=d，噪声积分正是原稿的 `σ² logdet(Fκ)/(2ν)`。证毕。

## 3. 硬端点有限能量的充要条件

以下先要求 y∈range(A)。记

\[
P=A^\dagger A,\qquad a=A^\dagger y,\qquad
z_0=P\theta_0-a,
\]

其中 P 是 range(Aᵀ) 的正交投影。硬条件 AθT=y 等价于 PθT=a。定义允许为无穷的量

\[
I_\Sigma=\int_0^T\frac{\|P\Sigma(s)\|_F^2}{T-s}\,ds.
\tag{4}
\]

**命题。** 存在准入控制使 AθT=y 几乎处处，当且仅当 IΣ<∞。可行时唯一的最小期望二次能量控制（按 dt×P 几乎处处识别）为

\[
u_t^*=\frac{a-P\theta_t}{T-t},\qquad 0\le t<T,
\tag{5}
\]

且

\[
\boxed{C_{\rm hard}^*=\frac{\|z_0\|^2}{2\nu T}
+\frac{I_\Sigma}{2\nu}.}
\tag{6}
\]

### 必要性与统一下界

在 Q 的每个正特征值 λ 上，Pκ(t) 的特征值为 κλ/[1+νκ(T−t)λ]，随 κ 单调增加到 1/[ν(T−t)]；在 ker(A) 上恒为零。式 (1) 的第一项在兼容条件下趋于 ||z0||²/(2νT)。对噪声非负积分使用单调收敛，得到

\[
\lim_{\kappa\to\infty}V_\kappa
=\frac{\|z_0\|^2}{2\nu T}+\frac{I_\Sigma}{2\nu}.
\tag{7}
\]

任意硬可行控制的终端罚对每个 κ 都为零，因此 C(u)≥Vκ。若 IΣ=∞，有限能量硬控制不存在；若有限，(7) 给出所有硬控制的共同下界。该证明未将奇异反馈预先视为准入控制。

### 构造、终点延拓与取得

当 IΣ<∞，对 t<T 定义

\[
Z_t=(T-t)\left[\frac{z_0}{T}
+\int_0^t\frac{P\Sigma(s)}{T-s}\,dB_s\right],
\tag{8}
\]

并令

\[
\theta_t=a+Z_t+(I-P)\theta_0
+\int_0^t(I-P)\Sigma(s)\,dB_s,
\quad u_t=-\frac{Z_t}{T-t}.
\tag{9}
\]

每个严格小于 T 的时间段上的随机积分平方可积。对 (8) 使用 Ito 乘积公式可得 `dZ=−Z/(T−t)dt+PΣdB`，所以 (9) 满足原状态方程及初值。Ito 等距和 Tonelli 给出完整能量：

\[
\mathbb E\int_0^T\|u_t\|^2dt
=\frac{\|z_0\|^2}{T}
+\int_0^T\int_0^t\frac{\|P\Sigma(s)\|_F^2}{(T-s)^2}\,ds\,dt
=\frac{\|z_0\|^2}{T}+I_\Sigma<\infty.
\tag{10}
\]

因此 u 确实准入。令 τ=T−t，有

\[
\mathbb E\|Z_t\|^2
=\frac{\tau^2\|z_0\|^2}{T^2}
+\tau^2\int_0^t\frac{\|P\Sigma(s)\|_F^2}{(T-s)^2}\,ds
\le\frac{\tau^2\|z_0\|^2}{T^2}+\tau I_\Sigma\longrightarrow0.
\tag{11}
\]

有限能量漂移与平方可积扩散在 T 有连续延拓。该延拓的观察分量与 Z_t 的 L² 极限一致，故 Z_T=0 几乎处处，而 AθT=y。式 (10) 的成本达到 (7) 下界，得到 (6)。可行控制集合在相同噪声路径下是仿射凸集，平方范数严格凸，故最优控制在该 Hilbert 空间意义下唯一。证毕。

若 A=0、y=0，则 P=0、IΣ=0，u=0 即为最优。若 y 不在 range(A)，无论扩散如何，硬端点均不可达。

## 4. 两种可行扩散，以及 FBSDE 解空间的额外门

**仅在未观察方向加噪声。** 若 PΣ(t)=0 几乎处处，则 IΣ=0。最优控制为常数 `(a−Pθ0)/T`，观察端点精确取得，未观察分量仍可随机。这个自由度不能被解释为原始未知权重已识别：它恰是观察没有确定的方向。

**在终点附近衰减噪声。** 对 rank(A)=r>0，取

\[
\Sigma(t)=\sigma_0\left(\frac{T-t}{T}\right)^\alpha I,
\qquad \sigma_0>0,\quad\alpha\ge0.
\tag{12}
\]

当 α>0 时，

\[
I_\Sigma=\frac{\sigma_0^2r}{T^{2\alpha}}
\int_0^T(T-s)^{2\alpha-1}ds
=\frac{\sigma_0^2r}{2\alpha},
\]

故硬端点最优成本为

\[
\frac{\|z_0\|^2}{2\nu T}
+\frac{\sigma_0^2r}{4\nu\alpha}.
\tag{13}
\]

α=0 则恢复固定正噪声，IΣ发散。α>0 是改变扩散合同后的新问题，不是固定正噪声结论的反例。未观察方向的终态协方差在 (12) 下为 `σ0²T(I−P)/(2α+1)`，观察方向的终态方差为零。

仅令 Σ(T)=0 或 Σ(t)→0 不足以保证有限能量。例如取 `Σ(t)=σ0 I/sqrt(log(eT/(T−t)))`，t<T，终点处定义为零。它平方可积且趋于零，但 (4) 的尾积分是常数倍 `∫dτ/[τ log(eT/τ)]`，仍然发散。单个终点的函数取值不影响任何这些积分。

有限控制能量还不自动保证标准有限终端二阶矩的伴随过程。按硬反馈取 Y=−u/ν，有

\[
Y_t=\frac{z_0}{\nu T}
+\frac1\nu\int_0^t\frac{P\Sigma(s)}{T-s}\,dB_s,
\qquad Z_t^{\rm adj}=\frac{P\Sigma(t)}{\nu(T-t)}.
\tag{14}
\]

若希望 Y 在 T 有平方可积终值，且 `E∫||Zadj||F²dt<∞`，还需要且对这个显式过程等价于

\[
I_2=\int_0^T\frac{\|P\Sigma(s)\|_F^2}{(T-s)^2}\,ds<\infty.
\tag{15}
\]

对 (12)，这要求 α>1/2；0<α≤1/2 虽然有有限控制能量和精确状态端点，该伴随过程不满足上述平方可积终值合同。式 (14) 中的 `Zadj` 与状态误差 Z 不同。

当 (15) 成立，硬约束的伴随终端条件对应某个随机拉格朗日乘子 `Y_T∈range(Aᵀ)`，例如可写成 `Aᵀ[(A†)ᵀY_T]`。不能把有限罚条件 `Y_T=κAᵀ(Aθ_T−y)` 在已取得硬端点后直接代入为零；κ→∞的奇异极限与先令 residual=0 不可交换。这里没有声称所有硬约束 BSDE 解空间都等价。

## 5. 固定正噪声下的有限误差—能量边界

本节恢复 Σ=σI、σ>0、q=d，要求 r=rank(A)>0。令 y⊥为 y 在 range(A) 正交补的分量，ε_floor=||y⊥||²。对有限 κ 的最优反馈定义

\[
R(\kappa)=\mathbb E\|A\theta_T^\kappa-y\|^2
=\|H_\kappa^{-1}e\|^2
+\sigma^2T\operatorname{tr}(AA^\top H_\kappa^{-1}).
\tag{16}
\]

用 AAᵀ 的 r 个正特征值 λj和相应单位特征向量 uj，记 ej=ujᵀe、aj=νTκλj，则

\[
R(\kappa)=\varepsilon_{\rm floor}
+\sum_{j=1}^{r}\left[
\frac{e_j^2}{(1+a_j)^2}
+\frac{\sigma^2T\lambda_j}{1+a_j}\right].
\tag{17}
\]

这是连续严格递减函数，R(0)=||e||²+σ²T tr(AAᵀ)，极限为 ε_floor。直接对有限罚值求导给 `2Vκ′=R(κ)`；每个观察方向的正噪声项保证严格递减，即使 ej=0 也成立。

定义期望误差预算问题

\[
C^*(\varepsilon)=\inf\{C(u):
\mathbb E\|A\theta_T-y\|^2\le\varepsilon\}.
\tag{18}
\]

若 ε≥R(0)，零控制可行，C*(ε)=0。若 `ε_floor<ε<R(0)`，存在唯一有限 κ>0 使 R(κ)=ε，并有

\[
\boxed{C^*(\varepsilon)
=V_\kappa-\frac{\kappa\varepsilon}{2}
=\sup_{\lambda\ge0}\left[V_\lambda-
\frac{\lambda\varepsilon}{2}\right].}
\tag{19}
\]

**证明。** 对任意预算可行 u 和 λ≥0，有限罚最优性给 `C(u)≥Vλ−λR(u)/2≥Vλ−λε/2`。取 R(κ)=ε 的反馈，该不等式取等，因此达到下界并解出预算问题。对偶目标的导数是 `[R(λ)−ε]/2`，在唯一 κ 处变号，故 supremum 也在同处取得。无需另加未证明的抽象强对偶假设。证毕。

若 ε<ε_floor，代数上不可行。若 ε=ε_floor，误差非负分解要求可观察端点精确取得；固定正噪声且 r>0 的硬端点无有限能量解，故本准入类下 (18) 仍不可行。rank 0 可单独处理：R恒为 ||y||²，预算足够时零控制最优。

令 δ=ε−ε_floor↓0，则 (17) 给出

\[
R(\kappa)-\varepsilon_{\rm floor}
=\frac{\sigma^2r}{\nu\kappa}+O(\kappa^{-2}),
\qquad
\kappa\delta\longrightarrow\frac{\sigma^2r}{\nu}.
\tag{20}
\]

将 κ 代回 (19)，不可达分量的线性罚完全抵消，得到

\[
C^*(\varepsilon)
=\frac{\sigma^2r}{2\nu}\log\frac1\delta+O(1).
\tag{21}
\]

兼容 y 时 δ=ε。这把硬端点发散变成了有限容差的定量成本边界；它不是一次已运行的 κ 搜索，也不保证离散控制、浮点参数或真实 token 输出达到该期望误差。

## 6. 对本线方法选择的具体用途

若研究对象是固定观察下的确定性最小改动，可以直接使用已证明的仿射最小范数提升，不必人为加入会使硬端点成本发散的观察方向噪声。若保留固定正噪声，必须显式给出误差预算及其成本，而非宣称有限罚已经取得逐路径精确解。若选择重新设计扩散，可按 (4) 检查控制能量，再按需要采用的伴随解空间检查 (15)。

这些选择都要求已知 A、θ0、目标及成本合同。它们选择可行候选或概率律，不恢复观察本身未确定的历史大模型参数。计算这些式子仍依赖矩阵求解、投影或梯度/协态信息，不应称作消除了所有优化或计算成本。

在 Hepta Neuron 接口中，Σ 调度、可见子空间 P、误差预算、共同父状态和代价系数都属于任务身份；分布式节点必须处理同一对象。HIA 可以实现这些固定算术和边界检查，但离散化、最终 F32 bits、原生误差、跨节点合并、独立质量与通信成本仍需各自验证。本稿不放宽现有新 KL 科学协议的任何 margin、保护阈值、样本数或接受门。

本文所有公式由列出的模型自含推导。有限 κ 的二次随机控制背景沿用前稿已注明的 Bismut (1976) 与 Kappen (2005) 元数据范围；没有把本稿列为新的文献优先性主张，也没有声称阅读那些论文的全部证明。
