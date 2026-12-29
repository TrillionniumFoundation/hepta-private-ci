# 标量全局控制的参数 envelope：从最优份额到 encoder 训练

## 1. 结论与准确对象

对同一个固定可行三角域 K={u,v≥0:4u+v≤1}，设连续参数 p 保持原同质四过程、均匀目标、完整创新、严格单调门与唯一连续最优。记

\[
F(p,u,v)=H_p^{-1}(R(p,u,v)),\qquad
V^*(p)=\max_{(u,v)\in K}F(p,u,v).
\]

在目标对 p 连续可微、隐式根斜率严格为正的参数邻域内，精确 envelope 为

\[
\boxed{D_pV^*(p)
=\frac{D_pR(p,u^*,v^*)-D_pH_p(V^*)}{H_p'(V^*)}.}
\tag{1}
\]

右端所有 p 导数均固定最优 controls (u*,v*)，但必须继续微分 late 隐式值、decoder、成本、概率 law、协方差/创新标准化和时钟。`stop_gradient` 只应用于作为 argmax 输出的 controls，不应用于这些目标组成部分。

这给出可训练的最优值层。它不要求 u*(p) 或 v*(p) 在活动集接缝处可微，也不把固定 profile 的全局控制解升级成神经参数 θ 的全局最优。当前 stdlib scalar_control.py 仍是数值 forward 控制器；本文没有实现或执行自动微分、训练或新数值资格。

## 2. 定理与证明

假设 p₀ 附近的 F(p,q) 与 D_pF(p,q) 对 (p,q) 连续，q∈K；K 紧且与 p 无关。假设 q*(p₀) 唯一。H 的斜率下界由原 ρ>λ≥0、Δ>0 给出；因此两个隐式根都对其输入和参数连续可微。原严格凹性给出唯一 argmax。

**定理。** V* 在 p₀ 可微，D_pV*(p₀)=D_pF(p₀,q*(p₀))。若邻域内都唯一，则 q*(p) 连续，V* 的上述梯度也连续。在参数域边界，仅对可行方向声明相应单侧/相对导数。

证明：任意 p_n→p₀ 的最优点序列有紧性子列。目标连续使任何极限点都是 p₀ 的最优点；唯一性迫使极限为 q*(p₀)，故 argmax 连续。对小扰动 h，最优性给出

\[
F(p_0+h,q^*(p_0))-F(p_0,q^*(p_0))
\le V^*(p_0+h)-V^*(p_0)
\]
\[
\le F(p_0+h,q^*(p_0+h))-F(p_0,q^*(p_0+h)).
\]

对 p 作在紧集上一致的一阶展开，再用 argmax 连续，两个界均等于 D_pF(p₀,q*(p₀))h+o(‖h‖)。这就是此处所需的 Danskin envelope 结论。

先在固定 q 时微分 H_p(F)=R，得到 D_pF=(D_pR−D_pH_p(F))/H'_p(F)，再用 envelope，得到 (1)。不能先把优化后的等式直接微分、任意扔掉 D_pq*；也不能在边界假设 ∂_qF=0。固定 K 的最优性已经处理活动约束，证明不需要控制点的导数。证毕。

若预算改写成物理动作域 K(p)，(1) 不能直接省略可行域变化。可以先用固定份额坐标把预算映入目标，这时 B、执行量和成本的依赖必须全留在 partial；或使用带约束乘子的参数 envelope。整数 units、动作取整和可行集合跳变不属于本连续定理。

## 3. 原模型的完整方向导数

以下 dot 表示沿任意参数方向、固定 controls 的导数。记 c=service_cost、d=cB、α=51B/160、s=u+v，且

\[
D=-(g(u)-1)^2-3g(u)^2,\quad
C_l=-(g(s)-1)^2-3g(u)^2-dv,\quad H_p(L)=C_l.
\]

H_p(x)=(1+Δρ)x+Δλ logcosh x。定义“只动参数、固定 x”的

\[
\dot H_p(x)
=(\rho x+\lambda\log\cosh x)\dot\Delta
+\Delta x\dot\rho+\Delta\log\cosh x\dot\lambda.
\tag{2}
\]

则

\[
\dot D=2(1-4g(u))\dot g(u),
\quad
\dot C_l=2(1-g(s))\dot g(s)-6g(u)\dot g(u)-v\dot d,
\]
\[
\boxed{\dot L=\frac{\dot C_l-\dot H_p(L)}{H_p'(L)}.}
\tag{3}
\]

令 z=D−L、S=√(1+δ(1−δ)z²/Δ)，以及

\[
w_D=\delta[1-\beta(1-\delta)z/S],\quad
w_L=(1-\delta)[1+\beta\delta z/S].
\]

直接微分均值、方差和风险的 Δ 因子，得到

\[
\begin{split}
\dot R={}&w_D\dot D+w_L\dot L-4u\dot d\\
&+\left[z-\frac{\beta(1-2\delta)z^2}{2S}\right]\dot\delta
-\Delta(S-1)\dot\beta
-\frac{\beta(S-1)^2}{2S}\dot\Delta.
\end{split}
\tag{4}
\]

最后

\[
\boxed{\dot V^*=\frac{\dot R-\dot H_p(V^*)}{H_p'(V^*)}.}
\tag{5}
\]

(4) 的时钟项同时包括风险项前的 Δ 与方差标准化中的 1/Δ，不能只保留其中之一。其简化用到 S²−1=δ(1−δ)z²/Δ。若 decoder 或成本另有时钟依赖，仍须由 dot g、dot d 加入；(4) 的显式项并没有覆盖它们。

原归一化 g_α(r)=(1−e^(−αr))/(1−e^(−α))，固定 r 时

\[
G(r):=\partial_\alpha g_\alpha(r)
=\frac{r e^{-\alpha r}(1-e^{-\alpha})-(1-e^{-\alpha r})e^{-\alpha}}
{(1-e^{-\alpha})^2}.
\tag{6}
\]

因此 dot α=(51/160)dot B，dot d=c dot B+B dot c，dot g(r)=G(r)dot α。B 既改变执行成本，也改变原归一化服务曲线的分子与分母；只微分 cB 会漏掉质量项。式 (6) 是实数式，稳定数值实现需要独立资格。

## 4. 七个原参数的可实现梯度表

设 h₀=H'(V*)、h₁=H'(L)、k=51/160，
T_D=2(1−4g(u))G(u)，T_C=2(1−g(s))G(s)−6g(u)G(u)。表中 controls 和所有数值都在精确最优点，参数列为相互独立坐标。

| 参数 | h₀ ∂V*/∂参数 |
|---|---|
| B | k w_D T_D + w_L(k T_C−cv)/h₁ −4cu |
| service_cost c | −B(4u+w_L v/h₁) |
| δ | z−β(1−2δ)z²/(2S) |
| β | −Δ(S−1) |
| ρ | −Δ(V*+w_L L/h₁) |
| λ | −Δ(logcosh V*+w_L logcosh L/h₁) |
| Δ | −(ρV*+λ logcosh V*)−w_L(ρL+λ logcosh L)/h₁−β(S−1)²/(2S) |

该表只适用于原 g 的 B 依赖和原共用 driver 定义。额外共享 decoder 参数走 (2)–(5) 的 dot g 等方向项；不得在拓展模型中把这里的零显式依赖强加给真实 flow。λ=0、β=0、c=0 及 B/Δ 的代码边界只作域内方向导数，不为数值差分越过原 guard。

## 5. law 与协方差依赖不能消失

更一般的固定有限支持 law π_i(p)>0、Σπ_i=1，后继 Y_i(p,q)。在固定 controls 下令 m=Σπ_iY_i、v=Σπ_i(Y_i−m)²，则

\[
\dot m=\sum_i\pi_i\dot Y_i+\sum_iY_i\dot\pi_i,
\]
\[
\dot v=2\sum_i\pi_i(Y_i-m)\dot Y_i
+\sum_i(Y_i-m)^2\dot\pi_i.
\tag{7}
\]

这里使用 Σ dot π_i=0。设早期实际费用 C₀，S=√(1+v/Δ)，则

\[
\dot R=\dot m-\dot C_0-\Delta(S-1)\dot\beta
-\frac\beta{2S}\dot v
-\frac{\beta(S-1)^2}{2S}\dot\Delta.
\tag{8}
\]

原八后继 π=(δ/4,…,δ/4,(1−δ)/4,…,(1−δ)/4) 代入即为 (4)。概率是固定参数时才可令 dot π=0；学习 law 或共享 θ 改变它时，冻结 probability 会给错目标梯度。

若保留创新坐标，设中心化 ξ_i(p)、Σ=E[ξξᵀ]≻0、b=E[(Y−m)ξ]、z_c=Σ⁻¹b。完整性给 v=bᵀΣ⁻¹b。于是

\[
\dot v=2z_c^T\dot b-z_c^T\dot\Sigma z_c.
\tag{9}
\]

dot b 与 dot Σ 必须包括 π、ξ、中心化、白化及 Y 的参数依赖。完整基的协变形式使用 z_cᵀΣz_c/Δ；只在 Σ=ΔI 的标准化坐标中等于 ‖z_c‖²。参数依赖的非正交变基下，丢掉 dot Σ 或仍取裸坐标 Euclidean norm 会改变目标。正确的矩形式 (7) 已包含这些效应，不必额外重复计算一次协方差导数。

这一消去只适用于完整创新。若有非零正交余项，完整 Var(Y) 与原投影风险不同，不允许用 (7) 改换不完整 Z-driver。非均匀目标 law 也可能破坏四过程对称归约；此时通用 envelope 可用于相应真实可行域上的精确最优值，但原二维 scalar solver 不自动成为其全 20 维解。

## 6. 训练接线、活动集与实际近似

若公共 encoder 给 p=p_θ(h)，且所有 θ 依赖都包含在 p 中，则

\[
\nabla_\theta V^*(p_\theta(h))
=(D_\theta p_\theta(h))^T\nabla_pV^*.
\tag{10}
\]

共享 θ 同时影响 decoder、law、成本或时钟时，必须把所有路径相加；若还有未纳入 p 的直接依赖，用固定 controls 的相应 partial 再加一次，不能遗漏或重复。参数化应使所有 profile 保持严格准入；guard 是域检查，不能替代其内部目标导数。

公共 h 在早期不含隐藏 J；late 行只在真实 J 揭示后选取。对条件 law 的平均/方差先进入 R，再求 H⁻¹。学习一个 law 模型的最优值梯度不等于识别了真实人口条件 law；不能用逐样本隐藏目标反向决定早期公开动作。

活动集切换会使 q*(p) 不可微，但不妨碍上述唯一最优值 envelope。此结论只覆盖 V* 输出。若下游损失显式使用 q*，或用 train-law argmax 去优化另一个 eval-law 目标，不能删除 D_pq*；需要适当的 KKT/隐式策略敏感度，且切换处可能没有普通导数。神经 actor 若仅输出动作、其参数不进入 profile/目标，则 stop-gradient 精确 planner 不会凭空训练该 actor；摊销策略须另设模仿或真实策略值目标。

实际 F64 得到的是 q_hat 和近似根。把 q_hat 停梯度并使用 (5) 得到固定该可行策略的近似参数 partial，不自动等于精确 ∇V*，也不等于有限步求解程序的导数。只有额外已知强凹常数 μ、参数偏导对 controls 的 Lipschitz 常数 L_pq、真实可行性与 gap 上界 Γ 时，才可写条件性界

\[
\|G(p,\hat q)-\nabla_pV^*(p)\|
\le L_{pq}\sqrt{2\Gamma/\mu},\qquad G=\partial_pF.
\tag{11}
\]

还须加入隐式根及导数算术误差。严格凹性或小 observed value gap 本身不给 μ、L_pq；值误差也不能自动界定梯度误差。当前控制器两个 formal 标志仍为 False。

## 7. 来源与状态

依托固定 31d 上游理论和本文前件建议理论 `93791a350410146a46c097c19698c5cd77a35a28`（15510 B / SHA256 2b1501cc0a3fd0ed075c4dbf0185e6ae32332bda17c331dabceac742d9541861），对应建议 core `a59274ac959d18b63229b4a6a2065436dac16f27`（11850 B / 1275ec18a835694e23a1108ae8acc595fad50be01bc327fb7f4b4f0ce3884d34）。协方差身份另接固定 moment_ndu_risk THEORY 的完整基定义；没有借用其历史数值收据证明新梯度。

本件是新 SOURCE_ONLY 推导与实现约定，不修改已经交付的 core、qualifier 或任何实验菜单；0 候选 import/执行、0 参考数值、0 模型/训练、0 H、0 ordinary ref 写入。
