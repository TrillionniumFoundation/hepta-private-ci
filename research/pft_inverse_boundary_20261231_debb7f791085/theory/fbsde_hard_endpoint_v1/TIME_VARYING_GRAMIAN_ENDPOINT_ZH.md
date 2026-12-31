# 耦合线性动力学的硬读出终点与精确控制能量

日期：2026-12-31（America/New_York）。本文件继续同目录的[积分器硬终点证明](HARD_ENDPOINT_AND_NOISE_SCHEDULE_ZH.md)与[固定读出/通道证明](LINEAR_READOUT_ENDPOINT_ZH.md)，将已知动力学推广到确定性时变线性系统。全部结论在下述模型中证明；用于实际参数编辑时，动力学、读出、控制通道、噪声和物理度量须先给定。

## 1. 模型及终端读出 Gramian

固定 T>0、确定性 x∈R^d、目标 y∈R^m。考虑

\[
dX_t=A(t)X_tdt+B(t)u_tdt+\Sigma(t)dW_t,\qquad X_0=x,\qquad LX_T=y.
\]

A 可测且在 [0,T] 上可积，L∈R^{m×d} 固定。R(t) 为确定性可测对称矩阵，存在常数 0<r_-≤r_+<∞ 使 r_-I≼R(t)≼r_+I。假定 B R^{-1/2} 和 Σ 平方可积。允许控制渐进可测，费用为

\[
J(u)=\frac12\mathbb E\int_0^T u_t^\top R(t)u_tdt<\infty.
\]

Φ(s,t) 是 \(\partial_s\Phi(s,t)=A(s)\Phi(s,t)\)、Φ(t,t)=I 的状态转移矩阵。定义白化控制 v=R^{1/2}u 和

\[
e_t=L\Phi(T,t)X_t-y,\quad e_0=L\Phi(T,0)x-y,
\]
\[
C(t)=L\Phi(T,t)B(t)R(t)^{-1/2},\qquad D(t)=L\Phi(T,t)\Sigma(t).
\]

由 \(\partial_t\Phi(T,t)=-\Phi(T,t)A(t)\)，乘积公式给出

\[
de_t=C(t)v_tdt+D(t)dW_t,\qquad e_T=LX_T-y.
\]

因此，不能只看 LΣ 判断噪声是否影响终点；状态耦合要通过 Φ(T,t) 一并传播。

终端读出的剩余可控 Gramian 是

\[
G(t)=\int_t^T C(s)C(s)^\top ds
=\int_t^T L\Phi(T,s)B(s)R(s)^{-1}B(s)^\top\Phi(T,s)^\top L^\top ds.
\]

本定理假设 **G(t)≻0 对每个 t<T 成立**。这要求每个正长度的末段都能控制全部 m 个终端读出方向，不要求 B(t) 在单个时刻满行秩。G(T)=0，G 绝对连续，且 G'(t)=−C(t)C(t)ᵀ 几乎处处。若某些读出方向根本不可控，先使用固定子空间判定或另行处理；不能将本节的逆任意换为数值截断伪逆。

## 2. 必要充分条件和最优反馈

定义非负扩展实数

\[
I_G=\int_0^T\operatorname{tr}\!\left(G(t)^{-1}D(t)D(t)^\top\right)dt.
\]

**定理。** 在上述全部假设下，硬读出终点 \(LX_T=y\) 可由有限能量适应控制达到，当且仅当 \(I_G<\infty\)。可达时

\[
\boxed{J_{\rm hard}^*
=\frac12e_0^\top G(0)^{-1}e_0+\frac12 I_G.}
\tag{1}
\]

唯一最优控制（按 L²(dt×P) 等价类）为

\[
\boxed{
u_t^*=-R(t)^{-1}B(t)^\top\Phi(T,t)^\top L^\top G(t)^{-1}
\big(L\Phi(T,t)X_t^*-y\big),\quad t<T.}
\tag{2}
\]

唯一性是给定模型、目标和费用下的最优控制唯一性；它不识别未知模型的原始参数。

## 3. 全控制类必要性

对任意有限 κ>0，定义

\[
P_\kappa(t)=\big(\kappa^{-1}I+G(t)\big)^{-1},\qquad
V_\kappa(t,e)=\frac12e^\top P_\kappa(t)e+
\frac12\int_t^T\operatorname{tr}\!\left(P_\kappa(s)D(s)D(s)^\top\right)ds.
\]

Pκ≼κI，时间导数满足 \(P_\kappa'=P_\kappa CC^\top P_\kappa\)。对任意允许控制，e 的二阶矩在 [0,T] 有界；由于 C,D 平方可积，Itô 恒等式中的随机积分期望为零。配方得到

\[
\boxed{
J(u)+\frac{\kappa}{2}\mathbb E\|e_T\|^2
=V_\kappa(0,e_0)+
\frac12\mathbb E\int_0^T
\|v_t+C(t)^\top P_\kappa(t)e_t\|^2dt.}
\tag{3}
\]

任何满足硬终点的允许控制都满足 \(J(u)\ge V_\kappa(0,e_0)\)。对每个 t<T，Pκ(t) 随 κ 按 Loewner 序单调增加到 G(t)^{-1}。迹积分的被积函数非负、单调，因此单调收敛定理给出 (1) 右侧作为全控制类下界。若 I_G=∞，任何有限能量适应控制均不可行；这不是仅对某一惩罚反馈族的发散观察。

(3) 同时给出有限误差预算的可核查下界：若 \(\mathbb E\|e_T\|^2\le\varepsilon\)，则对每个 κ>0，

\[
J(u)\ge V_\kappa(0,e_0)-\kappa\varepsilon/2.
\]

这里仅声明下界；一般矩阵情形的误差预算最优参数须继续求解，不能直接套用标量各向同性公式。

## 4. 达到性与唯一性的完整证明

若 I_G<∞，对每个 t<T 定义

\[
Y_t=G(0)^{-1}e_0+\int_0^tG(s)^{-1}D(s)dW_s,\qquad
e_t^*=G(t)Y_t,\qquad v_t^*=-C(t)^\top Y_t.
\tag{4}
\]

在任何 [0,t]、t<T 上，G(s)^{-1} 有界，故随机积分定义良好。由乘积公式，

\[
de_t^*=-C(t)C(t)^\top Y_tdt+D(t)dW_t
=C(t)v_t^*dt+D(t)dW_t.
\]

费用计算不需要 G(t)、G(s) 或 C(t)C(t)ᵀ 彼此交换。Itô 等距、非负 Tonelli 换序和 \(\int_s^TCC^\top dt=G(s)\) 给出

\[
\begin{aligned}
\mathbb E\int_0^T\|v_t^*\|^2dt
&=e_0^\top G(0)^{-1}e_0\\
&\quad+\int_0^T\int_s^T
\operatorname{tr}\!\left(
C(t)^\top G(s)^{-1}D(s)D(s)^\top G(s)^{-1}C(t)
\right)dtds\\
&=e_0^\top G(0)^{-1}e_0+I_G<\infty.
\end{aligned}
\tag{5}
\]

因此 u*=R^{-1/2}v* 属于允许类。由原状态积分方程构造 X*，其变换读出恰好满足 (4)。

还须证明实际终点取值，不能只声称系数 G(T)=0。对 s≤t，0≼G(t)≼G(s)，所以

\[
G(s)^{-1}G(t)^2G(s)^{-1}
\preceq \|G(t)\|_{\rm op}\,G(s)^{-1}.
\]

于是

\[
\mathbb E\left\|
G(t)\int_0^tG(s)^{-1}D(s)dW_s
\right\|^2
\le \|G(t)\|_{\rm op} I_G\longrightarrow0.
\]

确定性项 G(t)G(0)^{-1}e₀ 也趋零。由于 v* 平方可积、C,D 平方可积，变换状态的漂移时间积分和噪声积分均在 T 有连续延拓。故 e_T*=0 几乎处处，(5) 达到 (1) 的下界，且反馈即 (2)。

硬终点约束在控制 Hilbert 空间中为仿射集，白化费用为严格凸平方范数，因此最优控制按 L² 等价类唯一。该证明没有使用终端奇异 Girsanov 密度，也未交换未经控制的奇异极限与优化。

## 5. 积分器链：噪声必须按可控方向选择退火速度

设 r≥1，状态为 r 阶积分器链，

\[
dX_j=X_{j+1}dt+\sigma_j(T-t)^{\alpha_j}dW_j,\quad j<r,
\]
\[
dX_r=u\,dt+\sigma_r(T-t)^{\alpha_r}dW_r,
\]

各 W_j 独立，目标只要求 X₁(T)=y，费用为 ½E∫u²dt。对 σ_j≠0 的通道先要求 α_j>−½，保证原模型噪声平方可积。记 τ=T−t，则

\[
C(t)=\frac{\tau^{r-1}}{(r-1)!},\qquad
G(t)=\frac{\tau^{2r-1}}{(2r-1)((r-1)!)^2},
\]
\[
D_j(t)=\frac{\sigma_j\tau^{\alpha_j+j-1}}{(j-1)!}.
\]

因此

\[
I_G=\sum_{j:\sigma_j\ne0}
(2r-1)\left(\frac{(r-1)!}{(j-1)!}\right)^2\sigma_j^2
\int_0^T\tau^{\,2(\alpha_j+j-r)-1}d\tau.
\]

**精确条件：每个非零噪声通道必须满足 \(\alpha_j>r-j\)。**

可达时，令 \(e_0=\sum_{j=1}^rT^{j-1}x_j/(j-1)!-y\)，最小费用为

\[
\boxed{
J^*=\frac{(2r-1)((r-1)!)^2e_0^2}{2T^{2r-1}}+
\sum_{j:\sigma_j\ne0}
\frac{(2r-1)((r-1)!/(j-1)!)^2\sigma_j^2
T^{\,2(\alpha_j+j-r)}}{4(\alpha_j+j-r)}.}
\tag{6}
\]

该推论由明确的 C、G、D 代入定理直接得到。独立噪声假设避免不同通道中的相关抵消；相关噪声须回到完整 D Dᵀ 计算。

### 二阶系统的具体含义

位置 p、速度 q 满足 dp=qdt+σ_pτ^αdW_p、dq=u dt+σ_qτ^βdW_q，只要求 p(T)=y。此时 G=τ³/3。非零位置噪声要求 α>1；非零速度噪声要求 β>0。费用为

\[
J^*=\frac{3(p_0+Tq_0-y)^2}{2T^3}
+\frac{3\sigma_p^2T^{2\alpha-2}}{4(\alpha-1)}
+\frac{3\sigma_q^2T^{2\beta}}{4\beta},
\]

仅包括非零噪声通道的项，且各对应退火条件必须成立。

直接位置噪声即使取 0<α≤1、使噪声幅度趋零，硬位置终点仍无有限能量适应控制。原因由精确公式给出：末段位置控制能力 G 缩小得更快。单纯检查“Σ(t)→0”或套用一阶积分器的 α>0 条件会得到错误判定。

固定速度噪声 β=0 时，虽然 LΣ=0，状态耦合使 D=τσ_q；其 I_G 被积项为 3σ_q²/τ，仍对数发散。这是必须传播终端读出、不能忽略动力学耦合的反例。

## 6. 物理度量与坐标变换

G 的定义显式保留 \(B R^{-1}B^\top\)。在变换保留第1节可积性与度量界限时，改用非正交编辑坐标 u'=M(t)u，必须同时变换 B'=BM^{-1} 与 R'=M^{-T}RM^{-1}；直接计算得到

\[
B'R'^{-1}B'^\top=BR^{-1}B^\top.
\]

因此读出 Gramian 和最小物理费用保持不变。变换后擅自令 R'=I 会改变优化问题。

对绝对连续、处处可逆且 S、S^{-1} 有界的确定性状态变换 X'=S(t)X，正确变换为

\[
A'=SAS^{-1}+\dot S S^{-1},\quad B'=SB,\quad
\Sigma'=S\Sigma,\quad L'=LS(T)^{-1}.
\]

因为 \(\Phi'(T,t)=S(T)\Phi(T,t)S(t)^{-1}\)，得到相同的 e₀、C、D、G。这里的坐标不变性要求完整同步变换；仅对一部分权重做变换、却保留旧读出或噪声，不属于同一个问题。

## 7. 硬终点的控制能量与 FBSDE 伴随终值必须分别检查

第4节的 \(Y_t=G(t)^{-1}e_t^*\) 对每个 t<T 定义良好。若要求这一自然乘子过程属于 S²，即 \(\mathbb E\sup_{t\le T}\|Y_t\|^2<\infty\)，并在 T 有平方可积终值，则必要且充分条件是

\[
I_2=\int_0^T\|G(t)^{-1}D(t)\|_F^2dt<\infty.
\tag{7}
\]

充分性由确定核 Itô 等距和 Doob 不等式得到；必要性由
\(\mathbb E\|Y_t\|^2=\|G(0)^{-1}e_0\|^2+\int_0^t\|G^{-1}D\|_F^2ds\)
及 S² 的一致二阶矩界得到。I₂ 比 I_G 更强，不能用控制能量有限替代此门。

对应原状态的自然伴随是

\[
\lambda_t=\Phi(T,t)^\top L^\top Y_t,\qquad
Z_t^\lambda=\Phi(T,t)^\top L^\top G(t)^{-1}D(t),
\]
\[
d\lambda_t=-A(t)^\top\lambda_tdt+Z_t^\lambda dW_t,\qquad
u_t^*=-R(t)^{-1}B(t)^\top\lambda_t.
\tag{8}
\]

G(t)≻0 蕴含 L 满行秩；Φ 及其逆在有限时段有界。因此这些确定线性映射在其像空间上有一致上下范数界，I₂<∞ 也恰好保证这个自然伴随的 S² 及 Zλ 的 H² 条件。其终值是 \(\lambda_T=L^\top Y_T\)，其中 Y_T 是硬约束的随机乘子。不能先令 LX_T−y=0，再把有限惩罚式的 κ 倍残差直接置零，声称硬约束伴随必须为零。

积分器链中，

\[
G(t)^{-1}D_j(t)
=(2r-1)\frac{((r-1)!)^2}{(j-1)!}\,
\sigma_j\,\tau^{\alpha_j+j-2r}.
\]

所以对每个非零独立噪声通道，这个自然伴随满足 S²/H² 所需且充分的条件是

\[
\boxed{\alpha_j>2r-j-\frac12.}
\tag{9}
\]

这与硬终点有限控制能量条件 \(\alpha_j>r-j\) 不同。r=1 恢复 α>½ 对比 α>0。二阶链中，仅速度噪声按 τ¹ 退火时，硬位置终点已有有限能量控制，但自然完整伴随的 I₂ 发散：后者要求 β>3/2。该结论限定于这里的自然伴随及指定 S²/H² 空间，不排除另行定义的奇异终端解空间。

## 8. 接入 PFT / Hepta 时应固定的量

本定理把全控制类问题化为已知矩阵 Φ、G 和噪声积分，仍然需要计算这些矩阵。它没有由一个 prompt/答案对恢复未知 A、B、L、Σ 或原始 LLM 权重。

- 已知线性模型：检查末段读出可控性 G(t)≻0，再检查 I_G；由 (2) 给出反馈。
- 非线性模型沿参考轨迹的一阶变分：冻结得到的 A、B、L 只能给线性参考解；实际终点还须计入线性化余项。参考轨迹改变后，相关算子和成本随之改变。
- 部分读出或共享评分头：先固定真正的终端目标。共享头的正 margin 是差分不等式，不能把任意独立 score 等式代入后声称已解决原目标。
- Hepta cell / neuron 的耦合：控制可以经过若干中间状态才影响输出；积分器链例子表明，退火条件取决于传播方向和剩余控制能力。first-passage、reset、跳跃及状态依赖扩散需要各自的动力学与信息合同。

G(t) 的维度是预先定义的读出维度 m；公式不等于其构造、存储、通信或矩阵求逆成本可以忽略。本文能量是二次控制费用，不是设备能耗或训练 FLOPs。

## 9. 并发结果、文献与本次证据

本次发布前，仓库并发提交 [b0610a0 的因果 Cell Gramian 定理](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b0610a0eac917c1b06166dd80ae1a25d9db631e2/research/pft_stable_transport_20261230_9712/diffusion_and_runtime_diagnostics_v1/causal_cells/CAUSAL_CELL_GRAMIAN_FBSDE_V1_ZH.md) 已给出允许变秩和各 Cell 不同延迟的更一般判定。root 完整读取其351行正文及87行独立审阅，同时读完同提交的扩散/容差正文。本文件第2节在消去 A 后对应其无延迟、G 正定特例；保留这里的自含证明以核对状态转移、物理坐标与非交换矩阵运算。新增具体接口是 r 阶动力链的方向性退火阶数、原状态伴随方程及其更强的平方可积终值条件。两条推导相容，不将并发结果或较早文献重复计为新的实验成果。

已知线性系统的随机桥控制表示见 Chen 与 Georgiou，*Stochastic Bridges of Linear Systems*，IEEE Transactions on Automatic Control 61(2), 526–531 (2016)，[DOI](https://doi.org/10.1109/TAC.2015.2440567)。既有奇异终端桥研究及书目核验范围见同目录[已有文献定位](HARD_ENDPOINT_AND_NOISE_SCHEDULE_ZH.md#8-已有随机桥文献定位)。本文件给出适用于仓内边界问题的完整有限惩罚下界、达到性、耦合噪声判定与积分器链推论，不作首创性声明。

本次新增模型加载、forward、训练、Gram 数值构造、云科学任务和 native 执行均为 0。结论来自上述解析推导；发布后的独立数学复核另存，不用原实验结果替代本定理的证明。
