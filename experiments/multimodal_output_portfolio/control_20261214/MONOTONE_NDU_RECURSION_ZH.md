# 用条件 CE 构造单调的离散 NDU 递归

## 方法选择与适用范围

针对 GENERAL_NDU_SENSITIVITY_ZH.md 中显式 quadratic Euler 可能非单调的问题，可以注册一个不同的离散 profile：

\[
\boxed{T_k(u)=c_k+d_k\,\mathrm{CE}_{\eta_k,p_k}(u),\qquad
d_k=e^{-\beta_k\Delta t_k}\in(0,1].}
\]

这里 βₖ≥0，Δtₖ≥0，cₖ 是当前条件下已知的净即时效用，pₖ 是完整条件结果分布；ηₖ>0 是冻结偏好参数，或由已声明状态与固定外部目标决定的可预测函数。η=0 可用条件期望极限定义。终端效用、资源约束和评价标准保持其注册含义。

该算子对未来效用逐坐标单调，并有明确的 sup 范数稳定性。它改变有限 Δt 的目标，不能把新值当作旧 Euler 值的另一种算法实现。它是一种特定的递归效用选择，不是任意 learned NDU generator 的通用替代。

**本文运行范围仅为解析推导及一个公式代入例。** 没有修改冻结源码、协议、结果或 Rust，没有训练、参数搜索或性能实验；没有将推导、直接代入或以后独立记录的数值核验称为实际模型效果。

## 1. 条件算子及其严格性质

固定当前信息 Fₖ。设 pᵢ≥0、∑pᵢ=1，uᵢ 有界，η>0，且 c、d、η 在当前信息下已知。定义

\[
M=\sum_i p_i e^{-\eta u_i},\qquad
F=\mathrm{CE}_{\eta,p}(u)=-\frac1\eta\log M,\qquad
\widetilde p_i=\frac{p_i e^{-\eta u_i}}{M}.
\]

倾斜概率非负且归一化。以下对 u 的单调性把 p、c、d、η 固定；如果这些系数本身随 u 变化，其额外导数不能省略。

### 单调性

\[
\frac{\partial F}{\partial u_i}=\widetilde p_i,\qquad
\boxed{\frac{\partial T}{\partial u_i}=d\widetilde p_i\ge0.}
\]

pᵢ>0 且 d>0 时该偏导严格为正。也可直接证明：若 u≤v，则 exp(−ηu)≥exp(−ηv)，求和、取 log 后乘负数得到 CE(u)≤CE(v)。该证明适用于条件期望版本，不依赖有限支持可微性。

### 平移与 sup 范数 Lipschitz 性

对当前信息下已知的常数 a，CE(u+a)=CE(u)+a，因此 T(u+a)=T(u)+da。若 ε=∥u−v∥∞，则 v−ε≤u≤v+ε。结合单调性，

\[
\boxed{|T(u)-T(v)|\le d\|u-v\|_\infty.}
\]

跨状态使用 ess sup 后，Lipschitz 常数至多为 ess sup d≤1。若每步 d≤d̄<1，固定无限期算子在相应完备有界函数空间中才有严格 contraction；d=1 时这里只证明非扩张，不能宣称无限期唯一不动点。

### 有界性

若 L≤uᵢ≤H，则 L≤CE(u)≤H，故 c+dL≤T(u)≤c+dH。有限 horizon 下，若 |cₖ|≤Cₖ、|G|≤Ḡ、dₖ≤1，后向归纳给出

\[
|U_k|\le\sum_{j=k}^{N-1}C_j+\bar G.
\]

若 cₖ=rₖΔtₖ、|rₖ|≤R 且总时间≤T，则界为 R(T−tₖ)+Ḡ，独立于划分步数。单靠每步有界但不按 Δt 缩放的费用，不能获得细化网格时的统一界。

这些性质可传给相同条件下的一组 admissible 确定动作算子的 supremum：每个 Tᵃ 单调且 Lipschitz≤d̄，则 supₐTᵃ 同样如此。动作集和边界条件须先由资源/输出合同定义，不能通过改变效用放宽可行性。

## 2. 按条件信息嵌套的时间一致性

给定 filtration F₀⊂…⊂Fᴺ 和固定策略下的条件转移，定义

\[
U_N=G,\qquad U_k=c_k+d_k\left[-\frac1{\eta_k}
\log\mathbb E(e^{-\eta_k U_{k+1}}\mid F_k)\right].
\]

cₖ、dₖ、ηₖ 为 Fₖ 可测，依照同一冻结 profile 使用。若某时刻的 continuation 满足 Uₖ₊₁≤Vₖ₊₁ 几乎处处，条件单调性给出 Uₖ≤Vₖ；继续归纳将排序传到所有更早时刻。相同 continuation 给出相同的此前值，局部可测事件上的相同部分也可拼接。这就是该嵌套定义的递归时间一致性。

从 k 到 m 的评价是各条件算子的顺序复合；在中间时刻 ℓ 分开再复合，得到同一评价。这不要求 ηₖ 在所有时间相同，但要求未来继续执行已声明的状态依赖规则，不能中途改用另一套偏好或目标重算原承诺。

对控制问题，Bellman 策略拼接还需要充分状态、可适应策略和允许拼接的可行集合。全局 chance constraint 仍须使用已推导的动态失败预算状态；单调 CE 不会自动解决全局约束的动态可行性，也不允许路径预算超支。

## 3. 动作 lottery 与环境随机性属于联合分布

若策略按 π(a|s) 抽动作，环境再按 K(o|s,a) 产生结果，则

\[
p_{a,o}=\pi(a\mid s)K(o\mid s,a),\qquad
\mathrm{CE}=-\frac1\eta\log\sum_{a,o}
\pi(a\mid s)K(o\mid s,a)e^{-\eta u_{a,o}}.
\]

不能改成对各动作条件 CE 的 π 加权均值，那会改变策略抽签所承受的风险。多模态同时变化应属于同一联合结果，不能仅凭各模态边际拼成独立分布。

这里 c、d、η 假定在抽签前由当前条件确定。若动作导致不同的即时随机费用、持续时间或折扣，须在正确条件层或完整分支 payoff 中注册；不能把未揭示的随机量当作 Fₖ 已知常数拉到 CE 外。对已选定的确定动作，可使用该动作的 cᵃ、dᵃ 和条件核；随机策略须明确抽签层的评价规则。

## 4. p、u、c、d、η 的完整参数导数

假定有限支持固定、pᵢ>0，所有参数可微，且 ∑dpᵢ=0。对 log-sum-exp 求总微分：

\[
\boxed{dF=\sum_i\widetilde p_i\,du_i
-\frac1\eta\sum_i\frac{\widetilde p_i}{p_i}\,dp_i
+\frac{\sum_i\widetilde p_i u_i-F}{\eta}\,d\eta.}
\]

概率项也可写成 −η⁻¹∑ᵢp̃ᵢdlog pᵢ。若部分 pᵢ=0，应使用未除以 pᵢ 的形式
\(-(\eta M)^{-1}\sum_i e^{-\eta u_i}dp_i\)，并处理单纯形边界的可行方向。进一步，

\[
\boxed{dT=dc+F\,dd+d\,dF.}
\]

噪声、状态或 continuation 的参数导数进入 duᵢ，策略与转移的参数导数进入 dpᵢ；不能只保留 p̃ 加权的 terminal derivative。若 d=exp(−βΔt)、c=rΔt，则

\[
dd=-d(\Delta t\,d\beta+\beta\,d\Delta t),\qquad
dc=\Delta t\,dr+r\,d\Delta t.
\]

状态依赖 η 的导数须经固定映射传播，如 dη=Dₛη·dS+∂θη·dθ。η→0 的连续极限为

\[
F\to\mu_u,\qquad dF\to\sum_i p_i du_i+\sum_i u_i dp_i
-\tfrac12\operatorname{Var}_p(u)\,d\eta.
\]

η 直接项的符号可由 KL 恒等式核对：

\[
\mathrm{KL}(\widetilde p\Vert p)
=\eta\left(F-\sum_i\widetilde p_i u_i\right),\qquad
\frac{\partial F}{\partial\eta}
=-\frac{\mathrm{KL}(\widetilde p\Vert p)}{\eta^2}\le0.
\]

因此，让优化器通过降低 η 提高自己的效用分数，可能只是改变风险偏好，而非改善外部结果。以上导数用于敏感度、固定目标下的状态链式传播或另行注册的偏好标定；不授权训练器改写评分。η、β、终端评价和成本权重应绑定固定外部目标及快照。

## 5. 原 Euler 反例的精确代入

固定 p=(0.1,0.45,0.45)、u=(0.9,−0.9,−0.9)、η=0.8、β=0.35、Δt=0.2，且 c=rΔt=0。这里只直接计算公式，不新增实验或选择参数。

\[
M=0.1e^{-0.72}+0.9e^{0.72}=1.8976651151754966,
\]

\[
F=-\log(M)/0.8=-0.8007803046526966,\qquad
d=e^{-0.07}=0.9323938199059483.
\]

| 量 | 直接计算值 |
|---|---:|
| 新 T=d·CE | −0.7466426071605767 |
| 原 Euler：(1−βΔt)E[u]−ηVar(u)/2 | −0.78624 |
| 新 ∂T/∂u₁ | **0.023915958176866425** |
| 新 ∂T/∂u₂、∂T/∂u₃ | 各 0.45423893086454087 |
| 三个新偏导之和 | 0.9323938199059482≈d |
| 原 Euler ∂J/∂u₁ | **−0.0366** |

倾斜概率为 (0.025650060807222916,0.4871749695963885,0.4871749695963885)。新算子修复该离散 profile 的排序问题；有限步长数值同时改变。精确指数折扣和完整 CE 都是新目标的一部分，不能声称旧 Euler 目标或最优策略保持不变。

## 6. 平滑 Brownian 小步的形式一致性

令 h=Δt，固定一个 admissible 动作 a。假设 X 的局部动力学为 dX=bᵃdt+σᵃdW，测试函数 v∈C¹,²，并有足够的有界性/可积性允许生成元展开。将当前 η(t,x)、β(t,x) 冻结在这一条件算子中，定义

\[
(T_h^a v)(t,x)=r(t,x,a)h+
e^{-\beta(t,x)h}\mathrm{CE}_{\eta(t,x)}
[v(t+h,X_{t+h})\mid X_t=x,a].
\]

记连续生成元 \(\mathcal L^a=b^a\cdot\nabla+\tfrac12
\operatorname{tr}(\sigma^a\sigma^{aT}D^2)\)。对当前固定 η，生成元作用于
\(y\mapsto e^{-\eta v(t+h,y)}\)，得到

\[
\mathbb E[e^{-\eta v(t+h,X_{t+h})}]
=e^{-\eta v}\!\left[1+h\left\{-\eta(v_t+\mathcal L^av)
+\frac{\eta^2}{2}|\sigma^{aT}\nabla v|^2\right\}+o(h)\right].
\]

随后取 log 并乘指数折扣，

\[
\frac{T_h^av-v}{h}\to
v_t+\mathcal L^av+r-\beta v
-\frac{\eta}{2}|\sigma^{aT}\nabla v|^2.
\]

这给出声明的局部 PDE/BSDE generator。对 admissible 动作取 supremum，还需要展开与控制集的相应一致性条件，不能仅逐个动作的点态展开就跳过极值与极限的交换。

若 η 随当前状态变化，它在这一条件期望内仍作为当前可预测系数冻结，所以此局部式不额外出现 ∇η 项。若改成在指数中使用下一状态的 η，得到的是不同算子，不能沿用上述展开。

这是平滑测试函数上的 formal consistency。它没有证明非光滑真实值函数存在、比较原则成立、学习的转移核一致，或实际离散实现收敛。

### 有跳时保留完整指数项

沿用 THEORY.md 的 “An explicit entropic driver for continuous and token-jump generation” 小节，令 e 为联合跳跃 mark，强度为 λₑ，且
\(K_e=v(t,J_e(x))-v(t,x)\)。在普通生成元的 jump 部分写成
\(\sum_e\lambda_eK_e\) 的约定下，CE 变换产生的完整项是

\[
-\frac1\eta\sum_e\lambda_e(e^{-\eta K_e}-1).
\]

所以局部方程的跳跃部分不是仅由 jump covariance 给出的二次罚项。等价地，用补偿计数过程写 BSDE 时，driver 的风险修正为

\[
-\frac1\eta\sum_e\lambda_e
(e^{-\eta K_e}-1+\eta K_e).
\]

再与普通生成元的 \(\sum\lambda_eK_e\) 合并，得到前式，补偿不能重复计算。本文的即时项和折扣另加入 r−βv。相关同步变化必须使用联合 mark；不能把同一事件拆成独立模态跳跃。

该代数要求相应指数矩可积和 generator 展开有效。THEORY 的全程指数鞅表示另有常 η、真实鞅和充分 martingale representation 前提；本文状态变化 η 的局部一致性没有扩展那项全程表示。无限活动跳跃的补偿/积分条件也不在这里自动完成。

## 7. 为什么不能把这写成已完成的 viscosity convergence proof

原始结果是 G. Barles 与 P. E. Souganidis，
*Convergence of approximation schemes for fully nonlinear second order equations*,
Asymptotic Analysis 4 (1991), 271–283，Theorem 2.1：
[期刊原文](https://doi.org/10.3233/ASY-1991-4305)；
[原论文 PDF](https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf)。

该定理在其明确的单调性、统一稳定性、弱一致性和极限问题比较原则等假设下，给出局部一致收敛到唯一连续 viscosity solution。本文只建立条件 CE 算子的单调性/有界性和上述平滑展开，尚未核对一个完整数值网格、边界处理和相应 PDE 的所有定理假设。

具体还须核验：实际概率权重及插值保持单调；网格/转移核近似与估计误差达到所需一致性；边界和资源耗尽条件正确；数值解统一稳定；极限方程具有所需比较原则。神经近似器的小 residual 不能替代这些条件。含非局部跳跃时，1991 年针对局部二阶 PDE 的定理也不能直接充当所需非局部收敛定理。

## 8. 新递归一般不能复用原 terminal exponential LP

前述 occupation LP 的 entropic profile 优化固定终端路径收益 R 的
\(\mathbb E[e^{-\eta R}]\)。固定 η、没有折扣的适当加性现金流模型，可以用条件期望塔式法则把嵌套 CE 化为同一个终端指数矩。

本 profile 有

\[
e^{-\eta_kU_k}
=e^{-\eta_kc_k}
\left[\mathbb E(e^{-\eta_kU_{k+1}}\mid F_k)\right]^{d_k}.
\]

当折扣或沿路径的 η 变化时，右侧通常包含条件矩的幂及不同指数尺度，无法直接写成旧 terminal occupation 的固定系数线性和。因此旧 LP 的强对偶和最优数值及对偶验证不自动适用；需要为新递归另建求解器与证明。

“通常”保留必要的特殊情况：若 η 只依赖初始已知 context 而在整条轨迹上冻结，原单 context 常 η 模型仍可能适用；特定的确定折扣与 η 重标度也可能另行恢复终端表示。任何此类恢复都须单独推导，不能由一个 profile 名称推断。

## 9. 具体落地顺序与本轮闭合范围

可将 c+d·CE 注册为独立的有限递归 profile，在已有 admissible action/terminal reserve 和动态失败预算状态上计算 continuation。采用稳定 log-sum-exp、非负归一化联合概率，以及本文的完整导数；概率倾斜只用于风险/梯度，不替换真实执行核或资源 occupancy。

先保持 objective、η 的状态映射、discount、成本尺度和外部质量标准冻结，再分别核验前向值、梯度、条件核误差、路径资源约束和实际输出质量。若偏好本身需要标定，必须使用另行注册的独立偏好数据及评价，不能通过修改 η/β/评分权重把原控制问题的分数人为提高。

本轮完成的是一种具体离散方法的选择及其单调性、稳定性、递归语义和导数证明。没有把原 Euler 结果改写为新 CE 结果，没有重训、改 Rust 或宣称新 profile 的实际性能已优于旧 profile；也没有将这一特定递归替代推广到任意 NDU。
