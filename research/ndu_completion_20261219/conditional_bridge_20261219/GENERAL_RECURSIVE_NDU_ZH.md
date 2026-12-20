# 一般递归 NDU：同一前向生成过程的 HJB、局部参数梯度与边界

## 结论与阅读约定

Encoder 可以把多模态输入映射到受控生成过程的初始状态。在一个明确、固定的随机系统与标量递归效用定义下，动态输出组合选择可以写成随机递归控制问题。HJB 给出条件成立时的最优价值刻画，BSDE 变分与伴随方程给出当前参数处的训练梯度。这是不同的数学结论：梯度并不自动求得全局最优权重，写出 HJB 也不等于已经求解高维模型。

本文要求固定有限时域、同一真实前向过程、完整成本与可行动作集。所谓真实前向过程，指实际执行、训练求导和评估采用同一已声明转移机制。若连续 SDE 只是实际 token 生成器的近似，还须另证或测量近似误差。本文没有把扩散过程直接认定为 Qwen 的离散 token 法律，也没有新增模型训练结果。

递归效用、递归控制动态规划和 BSDE 属于既有框架，主要来源为 [Duffie–Epstein 1992](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)、[Peng 1992](https://doi.org/10.1080/17442509208833749) 与 [El Karoui–Peng–Quenez 1997](https://doi.org/10.1111/1467-9965.00022)。本文的符号、乘积公式、反馈链和解析核算已在本次工作中重推；不把标准结论表述为新最优性定理。

## R1. 固定有限时域、同一前向 SDE 与标量 BSDE

取固定 $T<\infty$、固定概率空间和 $d$ 维标准 Brownian motion $W$。令 $X_t\in\mathbb R^n$ 为足以决定后续转移与效用的状态，$a_t\in A(t,X_t)$ 为可行动作，$\theta\in\mathbb R^p$ 为参数。给定输入 $I$：

$$
X_0=E_\phi(I),\qquad
dX_t=b(t,X_t,a_t;\theta)\,dt+
\sum_{j=1}^d\sigma^j(t,X_t,a_t;\theta)\,dW_t^j.
\tag{R1.1}
$$

$\phi$ 可以是 $\theta$ 的一部分。参数在 encoder、转移、策略和终端评价中共享时，各条依赖都须计入。状态可以含媒体表示、已有候选、解码进度和预算；把这些对象装入向量并不自动证明 Markov 充分性。若完整历史仍影响转移，应扩充状态、使用 belief state，或承认该方程只是近似。

标量效用 BSDE 定义为

$$
Y_t=G(X_T;\theta)+
\int_t^T f(s,X_s,a_s,Y_s,Z_s;\theta)\,ds
-\int_t^T Z_s^\top dW_s,
\tag{R1.2}
$$

即 $dY=-fdt+Z^\top dW$。全文使用这个符号约定，并最大化初始效用。

**$Z_t\in\mathbb R^d$ 是效用的 martingale integrand，描述效用对 Brownian 新信息的即时暴露，不是媒体 latent。** 媒体 latent 应是 $X$ 的相应分量并使用其他符号。$Y$ 是标量偏好值，不是生成媒体；多输出组合及其相关性存在于前向状态和动作中，再由明确的标量偏好评价。

固定输入且 $\mathcal F_0$ 平凡时，$J(\theta,a)=Y_0$ 为确定数。若输入在 $\mathcal F_0$ 已可见，则 $Y_0(I)$ 是条件效用；跨输入聚合另见 R10。

## R2. 经典 HJB 与标量 comparison 验证

在确定性 Markov 系数、固定 $\theta$、合适的动态规划和 comparison 条件下，令

$$
V(t,x)=\sup_{a\in\mathcal A_{t,x}}Y_t^{t,x;a}.
$$

若 $V$ 是适当增长类中的经典解，则

$$
\partial_tV+\sup_{a\in A(t,x)}
\left\{
b^\top\nabla V+
\frac12\operatorname{tr}(\sigma\sigma^\top D^2V)+
f(t,x,a,V,\sigma^\top\nabla V)
\right\}=0,
\qquad V(T,x)=G(x).
\tag{R2.1}
$$

这里仅为简写而省略系数的 $\theta$。动作影响扩散时，既影响二阶项，也影响 driver 内的 $Z=\sigma^\top\nabla V$；最大化时不能把该 $Z$ 固定为与动作无关。

验证需要实际条件。对任意可行 $a$，沿同一真实状态定义

$$
\widehat Y_s=V(s,X_s^a),\qquad
\widehat Z_s=\sigma(s,X_s^a,a_s)^\top\nabla V(s,X_s^a).
$$

HJB 给出非负 slack：

$$
r_s=-[V_t+\mathcal L^{a_s}V+
f(s,X_s^a,a_s,\widehat Y_s,\widehat Z_s)]\ge0.
$$

Itô 公式于是给出

$$
d\widehat Y_s=
-[f(s,X_s^a,a_s,\widehat Y_s,\widehat Z_s)+r_s]\,ds+
\widehat Z_s^\top dW_s,\qquad
\widehat Y_T=G(X_T^a).
$$

在标量 BSDE comparison 可用、各项可积且解存在唯一的条件下，非负 driver slack 导致 $\widehat Y_t\ge Y_t^a$，故 $V$ 上界所有可行策略。若存在可测选择 $a^*(t,x)$ 达到逐状态 supremum，其闭环 SDE 有可行解且满足相同可积性，则 $r=0$、$V=Y^{a^*}$，从而得到相对于该控制类的最优性。

这些条件包括价值解、comparison、动作选择、闭环适定性和约束可行性。只有 viscosity solution 时，应使用相应的动态规划、comparison 和验证理论，不能在没有经典导数的点上直接套用光滑 Itô 推导。随机系数、非 Markov 数据或完全耦合 FBSDE 也不能无条件沿用这个确定性经典 PDE。

## R3. 预算的边际价值与硬可行域

若状态为 $(S,B)$，剩余预算满足

$$
dB_t=-c(t,S_t,B_t,a_t)\,dt,
$$

则 HJB 中预算漂移的贡献恰为

$$
-c(t,s,B,a)\,\partial_BV(t,s,B).
\tag{R3.1}
$$

资源成本通过剩余预算的边际价值影响动作。该式只对应所声明的预算动态；随机费用、一次性调用费用或整数 token 预算，应使用相应的随机或离散转移。

硬约束还需 $B_t\ge0$、$a_t\in A(t,S_t,B_t)$ 及正确边界条件。$B=0$ 时只能选择仍可行的零成本动作或合法交付/停止动作。需要预留一次性费用的动作，须在执行前检查可支付性。仅在目标中减去一个费用罚项，不证明路径上的预算约束成立。

组合权重、候选资格、可用模型、模态兼容性和实际费用必须进入动作集或状态。可行 portfolio 不应包含尚未生成、无法交付或未完成准入的输出。

## R4. 停止必须使用真实当前候选的障碍

允许提前交付时，定义

$$
K(t,x)=\sup_{o\in\mathcal C_{\mathrm{available}}(t,x)}
g_{\mathrm{deliver}}(t,x,o).
\tag{R4.1}
$$

$\mathcal C_{\mathrm{available}}$ 只含当前实际存在且可交付的候选，评价计入已发生和交付所需的真实成本。不能把未生成的 oracle 最佳输出、未见目标答案或未来可能取得的成绩当作当前停止价值。没有合法候选时，须明确停止是否禁止，或是否存在已经实现的可行 fallback，不能凭空赋予可交付候选。

在相应递归控制与最优停止条件下，障碍问题具有形式

$$
\max\left\{
K-V,\ 
\partial_tV+\sup_{a\in A(t,x)}
[\mathcal L^aV+f(t,x,a,V,\sigma^\top\nabla V)]
\right\}=0.
\tag{R4.2}
$$

因此 $V\ge K$；继续区域满足 HJB，停止区域满足 $V=K$ 和相应不继续条件。终端条件须与交付规则兼容；若到 $T$ 强制从当前候选交付，通常应使用该时点的真实交付价值。障碍与状态约束的正则性、可行性和 comparison 也须成立，不能由这个形式式子代替。

**后面的梯度公式使用固定、与参数无关的 $T$。** 如果停止时间 $\tau_\theta$ 是参数相关的命中时间，不能仅把上限 $T$ 改成 $\tau_\theta$，再忽略停止边界和终端时间的变化。需要独立的停止时间/边界敏感性论证，或针对实际停止策略的适当离散 score 推导。固定停止规则的局部评估与优化参数相关停止规则是不同问题。

## R5. 充分的适用条件

下面是一组方便的充分条件，不声称最弱：

1. 有限固定 $T$；采用自然 Brownian filtration 或具有相应 martingale representation 的过滤。初始信息按 R10 条件化。求导时，噪声的基础概率律和输入采样律固定。
2. 在当前参数的邻域内，前向系数及闭环组合对状态全局 Lipschitz、线性增长；相关状态与参数一阶导数连续并有足够控制。控制扰动保持适应性与可行性。
3. 标量 driver 对 $(y,z)$ 满足足够的 Lipschitz 条件，并对 $(x,a,y,z,\theta)$ 可微；终端函数可微。允许有控制的多项式增长，但须由相应高阶矩或局部化补足证明。
4. 解、变分和伴随存在于足够的可积空间，能够交换一阶极限与期望。乘积公式中的局部 martingale 须能取零期望；仅写“局部 martingale”还不够。
5. 一个易检查的较强条件是沿轨迹的 $f_y,f_z$ 有界，加上前向状态、终端导数和变分的充分高阶矩。若采用 BMO、单调性、局部 Lipschitz 或二次增长条件，则应另证所需适定性、稳定性和 uniform integrability。

一般递归 driver 不一定满足这组简单条件。特别是 R10 的二次 entropic driver 不属于全局 Lipschitz-$z$ 类，不能跳过 quadratic BSDE 的条件。

本文的 Gaussian 例具有显式可核验的有限矩、常数 $f_y,f_z$ 和多项式终端；非线性确定例另作局部化。这些例子不替代一般神经 driver 的适用性证明。

## R6. BSDE 一阶变分、正号权重与交叉项抵消

所有导数沿同一基准轨迹求值。记

$$
\xi=\delta X,\quad \eta=\delta Y,\quad \zeta=\delta Z,\quad
\beta=\delta a,\quad v=\delta\theta.
$$

先把 $\beta$ 当作显式可行控制变分，反馈情形见 R9。前向线性化为

$$
\begin{aligned}
d\xi_t={}&(b_x\xi_t+b_a\beta_t+b_\theta v)\,dt\\
&+\sum_j(\sigma_x^j\xi_t+\sigma_a^j\beta_t+
\sigma_\theta^jv)\,dW_t^j,\qquad
\xi_0=\delta E_\phi(I).
\end{aligned}
\tag{R6.1}
$$

线性化 BSDE 为

$$
\begin{aligned}
d\eta_t={}&-
(f_x^\top\xi_t+f_a^\top\beta_t+f_y\eta_t+
f_z^\top\zeta_t+f_\theta^\top v)\,dt+\zeta_t^\top dW_t,\\
\eta_T={}&G_x^\top\xi_T+G_\theta^\top v.
\end{aligned}
\tag{R6.2}
$$

定义

$$
d\Gamma_t=\Gamma_t f_y(t)\,dt+
\Gamma_t f_z(t)^\top dW_t,\qquad \Gamma_0=1.
\tag{R6.3}
$$

两个系数均是正号，原因是本文采用 $dY=-fdt+ZdW$。标量情形下

$$
\Gamma_t=\exp\left[
\int_0^t f_y\,ds-\frac12\int_0^t\|f_z\|^2ds+
\int_0^t f_z^\top dW_s
\right]>0
$$

在相应解存在的范围内成立。$\Gamma$ 通常不是常数，也不是总期望等于一的概率权重；$f_y$ 造成递归边际效用的累积。

乘积公式完整地给出

$$
\begin{aligned}
d(\Gamma_t\eta_t)
={}&\Gamma_t\,d\eta_t+\eta_t\,d\Gamma_t+d[\Gamma,\eta]_t\\
={}&-\Gamma_t(f_x^\top\xi_t+f_a^\top\beta_t+
f_\theta^\top v)\,dt\\
&+\Gamma_t(\zeta_t+\eta_tf_z)^\top dW_t.
\end{aligned}
\tag{R6.4}
$$

交叉变差 $d[\Gamma,\eta]=\Gamma f_z^\top\zeta\,dt$ 抵消 BSDE 中的 $-\Gamma f_z^\top\zeta\,dt$；$f_y$ 项也抵消。不能漏掉交叉变差后再人为删除 $\delta Z$。

若 $\mathcal F_0$ 平凡并满足 R5，则

$$
\boxed{
\delta Y_0=
\mathbb E\left[
\Gamma_T\,\delta G+
\int_0^T\Gamma_t
(f_x^\top\xi_t+f_a^\top\beta_t+f_\theta^\top v)\,dt
\right],\quad
\delta G=G_x^\top\xi_T+G_\theta^\top v.
}
\tag{R6.5}
$$

非平凡 $\mathcal F_0$ 时，右侧改为条件期望；或者在目标明确为 $\mathbb E Y_0$ 后对两边再取期望。$\Gamma$ 在该一阶公式中沿基准轨迹求值，没有额外的 $\delta\Gamma$ 项；再次微分这个对偶权重会进入其他阶数或改变所计算的对象。

## R7. 前向状态的加权伴随及完整一阶公式

取 $P_t\in\mathbb R^n$、$Q_t^j\in\mathbb R^n$，定义

$$
\begin{aligned}
dP_t={}&-\left[
b_x^\top P_t+\sum_{j=1}^d(\sigma_x^j)^\top Q_t^j+
\Gamma_t f_x
\right]dt+\sum_{j=1}^dQ_t^j\,dW_t^j,\\
P_T={}&\Gamma_TG_x(X_T;\theta).
\end{aligned}
\tag{R7.1}
$$

这是作用于前向状态变分的加权伴随；$P$ 的方程本身沿终端条件反向求解。注意 $f_y,f_z$ 已通过 $\Gamma$ 和 $Q$ 进入系统，不应再任意增添一份同样的加权项。

对 $P_t^\top\xi_t$ 使用 Itô 公式，漂移中的 $b_x$ 和 $\sigma_x^j$ 项抵消，剩下

$$
\begin{aligned}
d(P_t^\top\xi_t)\big|_{dt}
={}&\left(b_a^\top P_t+
\sum_j(\sigma_a^j)^\top Q_t^j\right)^\top\beta_t\\
&+\left(b_\theta^\top P_t+
\sum_j(\sigma_\theta^j)^\top Q_t^j\right)^\top v
-\Gamma_t f_x^\top\xi_t.
\end{aligned}
\tag{R7.2}
$$

代入 R6.5，得到

$$
\boxed{
\begin{aligned}
\delta Y_0
=\mathbb E\Bigg[
&P_0^\top\delta X_0+\Gamma_TG_\theta^\top v\\
&+\int_0^T
\left(b_a^\top P+\sum_j(\sigma_a^j)^\top Q^j+
\Gamma f_a\right)^\top\beta\,dt\\
&+\int_0^T
\left(b_\theta^\top P+\sum_j(\sigma_\theta^j)^\top Q^j+
\Gamma f_\theta\right)^\top v\,dt
\Bigg].
\end{aligned}
}
\tag{R7.3}
$$

非平凡 $\mathcal F_0$ 时同样使用条件期望，或对所声明的外层目标再聚合。式中每项都有不同来源：encoder 初值、漂移、扩散、直接 driver、直接 terminal 和控制变化。尤其，控制或模型参数改变扩散时，$\sigma_\theta^\top Q$ 不能省略。

可记

$$
H(t,x,a,y,z;P,Q,\Gamma)
=P^\top b+\sum_j(Q^j)^\top\sigma^j+\Gamma f.
\tag{R7.4}
$$

则控制梯度是 $H_a$、直接参数梯度是 $H_\theta$。这些偏导在基准 $(x,a,y,z)$ 固定时计算；$Y,Z$ 的变分已由 R6 的对偶消去。把总导数 $dY/d\theta$、$dZ/d\theta$ 再塞进这里的 $f_\theta$，会重复计数。

## R8. Encoder 初值和模型参数的训练接口

在控制已固定，或已按 R9 吸收到 reduced coefficients 后，记这些系数为 $\bar b,\bar\sigma,\bar f$。对目标 $J(\theta)=\mathbb E Y_0^\theta$，

$$
\boxed{
\nabla_\theta J=
\mathbb E\left[
(D_\theta E_\phi(I))^\top P_0+
\Gamma_TG_\theta+
\int_0^T
\left\{
\bar b_\theta^\top P+
\sum_j(\bar\sigma_\theta^j)^\top Q^j+
\Gamma\bar f_\theta
\right\}dt
\right].
}
\tag{R8.1}
$$

其中 $P,Q$ 必须由同一 reduced system 的 R7.1 求得。若某组 encoder 参数 $\phi$ 仅通过 $X_0$ 影响系统，则该组梯度简化为

$$
\nabla_\phi J=
\mathbb E[(D_\phi E_\phi(I))^\top P_0].
\tag{R8.2}
$$

若参数共享到后续转移、策略或评价，仍须补齐 R8.1 的其他项。随机输入时不能把 $\mathbb E[(D_\phi E)^\top P_0]$ 随意拆成两个期望的乘积。

在一个正确的 adjoint 实现中，向量–Jacobian 积可把当前参数的所有坐标梯度一次性积累出来，不必逐参数求一条独立变分轨迹。但是，这只给出**当前参数处的梯度**；它没有直接反解全部最优权重。仍然需要重复的前向/BSDE 估计、对偶计算、参数更新和真实留出验证。

数值实现还须区分：直接对完整离散求解器自动求导，与使用解析 adjoint 后只计算系数偏导，是两种完整求导路线。后一路线中的 $P,Q,\Gamma$ 及被固定的状态用于对偶乘积，不应又被当作待求总导数的支路。对回归近似的 BSDE、时间离散和有限样本求导，首先得到相应近似问题的梯度；其与连续系统的误差和估计偏差须另行控制。

## R9. 闭环反馈必须使用 reduced derivatives

令反馈为 $a_t=\pi_\theta(t,X_t)$，先假定它不直接依赖待解的 $Y_t,Z_t$。定义

$$
\bar b(t,x;\theta)=b(t,x,\pi_\theta(t,x);\theta),\qquad
\bar\sigma^j(t,x;\theta)=\sigma^j(t,x,\pi_\theta(t,x);\theta),
$$

$$
\bar f(t,x,y,z;\theta)
=f(t,x,\pi_\theta(t,x),y,z;\theta).
$$

则

$$
\begin{aligned}
\bar b_x&=b_x+b_a\pi_x,
&\bar b_\theta&=b_\theta+b_a\pi_\theta,\\
\bar\sigma_x^j&=\sigma_x^j+\sigma_a^j\pi_x,
&\bar\sigma_\theta^j&=\sigma_\theta^j+\sigma_a^j\pi_\theta,\\
\bar f_x&=f_x+\pi_x^\top f_a,
&\bar f_\theta&=f_\theta+\pi_\theta^\top f_a.
\end{aligned}
\tag{R9.1}
$$

这里 $\pi_\theta$ 表示对参数的 Jacobian，$\pi_x$ 是对状态的 Jacobian；$f_x,f_a$ 等标量函数梯度采用列向量约定。由于策略仅依赖 $(t,x,\theta)$，$\bar f_y=f_y$、$\bar f_z=f_z$。

R7.1 的 drift 必须用 $\bar b_x,\bar\sigma_x,\bar f_x$，R8.1 用对应的 $\theta$ 偏导。等价地，若坚持保留未 reduced 的伴随，就必须在 R7.3 中保留

$$
\delta a_t=\pi_x\,\xi_t+\pi_\theta v.
$$

不能既把 $\pi_x\xi$ 丢掉，又继续使用未 reduced 的状态导数。附录的独立反馈例专门检查了这一遗漏。

若策略直接依赖实际待解的 $(Y,Z)$，前向方程会变成耦合 FBSDE；上面的简单 reduced-chain 公式一般不完整，需要另推耦合变分和伴随。一个只是把 critic 网络输出作为 $(t,x,\theta)$ 的显式函数输入的策略，则可在完整链式法则下仍归入 $\pi_\theta(t,x)$。

这些公式需要局部可微且可行的参数化。simplex 边界、投影拐点、硬选择和非光滑动作映射不能仅凭符号 Jacobian 视为已经满足条件。

## R10. 初始信息、跨 context 聚合与两个特例

### 条件效用与总体目标不能混用

如果输入 $I$ 在 $\mathcal F_0$ 已知，R6.5 是

$$
\delta Y_0(I)=
\mathbb E\left[
\Gamma_T\delta G+\int_0^T\Gamma_t\,\delta f_{\mathrm{direct},t}\,dt
\ \middle|\ \mathcal F_0
\right],
\tag{R10.1}
$$

其中 $\delta f_{\mathrm{direct}}=f_x^\top\xi+f_a^\top\beta+f_\theta^\top v$。这不是自动对 context 风险再次聚合后的目标。

在固定输入分布下，下列目标通常不同：

$$
J_{\mathrm{mean}}=\mathbb E_I[Y_0(I)],
\qquad
J_{\mathrm{outerCE}}=-\frac1\rho
\log\mathbb E_I[e^{-\rho Y_0(I)}].
\tag{R10.2}
$$

例如两个等概率输入的确定效用分别为 $0,1$ 时，前者为 $1/2$，后者为 $-\rho^{-1}\log[(1+e^{-\rho})/2]<1/2$，只要 $\rho>0$。

对 $J_{\mathrm{mean}}$，条件公式再取外层期望，仍可取 $\Gamma_0=1$。对 $\mathbb E_I[\psi(Y_0(I))]$，相应对偶初值应改为 $\Gamma_0=\psi'(Y_0(I))$。若外层函数本身显式依赖参数，还须加入其直接参数项。

对固定 $\rho$ 的外层 CE，初值权重是

$$
\Gamma_0(I)=
\frac{e^{-\rho Y_0(I)}}{\mathbb E_I[e^{-\rho Y_0(I)}]}.
\tag{R10.3}
$$

后续仍沿 R6.3 传播，初值不再强制为一。若输入采样律也随参数改变，还要推导相应分布项；本文固定输入律，不把改变 sampling law 的效果藏入 encoder 梯度。

### Affine driver 恢复折扣权重

若

$$
f(t,x,a,y,z)=r(t,x,a)-\delta y
$$

且 $\delta$ 为固定常数，则 $f_y=-\delta$、$f_z=0$，从而

$$
\Gamma_t=e^{-\delta t},\qquad
Y_0=\mathbb E\left[
e^{-\delta T}G(X_T)+
\int_0^T e^{-\delta t}r(t,X_t,a_t)\,dt
\right].
\tag{R10.4}
$$

这是一般递归公式退回普通折扣评价的检查。若另含 $\nu^\top z$，则还出现 stochastic exponential：

$$
\Gamma_t=e^{-\delta t}
\exp\left(\nu^\top W_t-\tfrac12\|\nu\|^2t\right).
\tag{R10.5}
$$

此时不能仅保留 $e^{-\delta t}$。附录 A 的检查器专门保留非零 $\nu$，并检查漏掉该项造成的梯度偏差。

### Entropic CE 只是一个二次特例

固定 $\rho>0$，在自然 Brownian filtration 与适当 quadratic BSDE 条件下，取

$$
f(t,x,a,y,z)=-\frac{\rho}{2}\|z\|^2.
\tag{R10.6}
$$

本文的符号约定于是给出

$$
Y_t=-\frac1\rho\log
\mathbb E[e^{-\rho G}\mid\mathcal F_t].
\tag{R10.7}
$$

例如 $G$ 有界时，可从有界正 martingale
$M_t=\mathbb E[e^{-\rho G}\mid\mathcal F_t]$ 的表示直接构造解：
$Y=-\rho^{-1}\log M$，其 Itô drift 为
$+\frac{\rho}{2}\|Z\|^2$，与 R10.6 一致。无界终端情形需要相应的指数矩、解类和稳定性条件；不能只凭形式指数就宣称一般结论成立。

这里 $f_y=0$、$f_z=-\rho Z$。若 $\mathcal F_0$ 平凡，则

$$
\Gamma_t=\frac{M_t}{M_0},\qquad
\Gamma_T=\frac{e^{-\rho G}}{\mathbb E e^{-\rho G}},
\quad
\delta Y_0=\mathbb E[\Gamma_T\delta G]
\tag{R10.8}
$$

适用于该固定 driver 下的连续可微变分。非平凡 $\mathcal F_0$ 时，分母首先是条件期望；再采用 R10.3 的外层 CE 权重，才恢复跨 context 和轨迹共同聚合的全局 entropic 权重。

只有在这一明确的 entropic 定义、固定 $\rho$ 和固定概率目标下，最大化 CE 与最小化 $M=\mathbb E e^{-\rho G}$ 具有相同全局最优点。它们的梯度尺度、有限样本估计和优化更新仍可不同。一般含非零 $f_y$、状态/控制依赖或其他递归结构的 NDU，不能都替换成这个终端指数目标。

因此，已做或拟做的 terminal-CE 实验只能被称为该特例的实验；它没有检验全部一般递归 NDU。

## R11. 局部梯度、离散 token 与最大值原理的边界

R7–R9 是局部一阶敏感性。对于可行的最大化问题，一个局部最优参数只需在可行方向上满足 $\delta J\le0$；内点的梯度为零仍不证明全局最优。一般神经参数化、真实输出语义收益和动作空间没有自动继承 Merton 特例中的凹性或解析可解结构。

尤其，控制影响扩散且动作域非凸时，任意动作替换通常需要 spike variation；其扩散状态变化为 $\sqrt{\varepsilon}$ 量级，二阶项可与目标的一阶变化同阶。一般递归问题还会涉及 $z$ 的改变。不能把 R7 的一阶 $H_a=0$ 或局部梯度，宣布为足够的全局 maximum principle。[Hu 2017](https://link.springer.com/article/10.1186/s41546-017-0014-7) 对非凸控制域和含 $z$ 的递归问题给出了包含这些效应的必要条件；“global maximum principle”这一名称也不意味着无条件的全局充分性。R2 的全局验证依赖其另行列明的全部条件。

离散 token 的采样不能机械地 pathwise 求导。token ID 对 logits 的普通导数几乎处处为零，并不意味着输出分布的期望对参数没有导数。对共同支撑上规范化、可微且可交换求导的真实轨迹法律 $q_\theta$，一般有

$$
\nabla_\theta\mathbb E_{\tau\sim q_\theta}[\ell_\theta(\tau)]
=
\mathbb E_{q_\theta}\left[
\nabla_\theta\ell_\theta(\tau)+
\ell_\theta(\tau)\nabla_\theta\log q_\theta(\tau)
\right].
\tag{R11.1}
$$

完整生成轨迹的 log probability 需要实际使用的逐步条件概率、合法 token 的归一化以及终止机制；不能在另一个采样分布生成后直接套用 on-policy 公式。参数相关硬 top-k、门限或支撑变化还需要相应可微性/边界处理。连续 relaxation 的梯度一般属于 relaxation 目标，不能默认等于真实离散目标的梯度。

| 系统部分 | 合法的局部处理 | 不可直接作出的推断 |
| --- | --- | --- |
| 固定噪声基础律的可微连续扩散 | 状态变分或等价 adjoint | 再加同一转移法律的 score 会自动更准确 |
| 真实 categorical token 采样 | 对真实法律的 score、精确边缘化，或已证明的估计器 | 把 token ID 当连续变量求导就是 exact gradient |
| 连续与离散混合系统 | 对所选择条件分解逐项推导 | 每部分各套一遍公式而不检查重复计数 |
| 数值 BSDE/神经近似求解器 | 声明离散、回归和有限样本误差 | 一次求解即得到连续问题的全局最优权重 |

一般离散递归效用也要从其实际条件递推推导梯度；Brownian $\Gamma$ 不能直接贴到任意 token controller 上。若以 jump process 或其他混合过程描述生成，必须使用对应 generator、martingale 和伴随结构。

## R12. Markov 情形下 $P,Q$ 与价值导数的一致性

令 $u(t,x)$ 为一个固定光滑反馈策略的评价函数，而非未经证明的最优价值。假定具有对 $\nabla u$ 再使用 Itô 公式所需的正则性，例如适当增长控制下的 $C^{1,3}$，并满足该 reduced policy 的评价 PDE。沿同一轨迹，

$$
Y_t=u(t,X_t),\qquad
Z_t=\bar\sigma(t,X_t)^\top\nabla u(t,X_t).
$$

对 $\Gamma_t\nabla u(t,X_t)$ 使用乘积公式，可以识别

$$
\boxed{
P_t=\Gamma_t\nabla u(t,X_t),\qquad
Q_t^j=\Gamma_t
\left[D^2u(t,X_t)\bar\sigma^j(t,X_t)
+f_{z_j}(t)\nabla u(t,X_t)\right].
}
\tag{R12.1}
$$

同时它们满足使用 reduced derivatives 的 R7.1。第二项来自 $\Gamma$ 本身的 Brownian 部分；即使 $u$ 对状态是线性的，$Q$ 也通常不为零。只有在相应 Hessian 或 $f_z$ 确实为零时，才能删除各自对应的项。

R12.1 也解释了 R8 中的扩散参数项：它同时感受价值曲率和递归效用的新信息暴露。不能仅用 $Q=\Gamma D^2u\,\sigma$ 代替完整表达。附录两套解析检查均保留非零 $f_z$，并量化删除该项的错误。

## 附录 A. 32 坐标 Gaussian 检查与局部非线性 driver

源文件：[check_recursive_ndu.py](check_recursive_ndu.py)。原结果：[recursive_ndu_checks.json](recursive_ndu_checks.json)。另一代理只读审阅后，使用新输出路径执行所得结果为 [recursive_ndu_independent_checks.json](recursive_ndu_independent_checks.json)。重跑未覆盖原件，也不被计算为额外的一组独立模型实验。

Gaussian 家族为

$$
dX_t=b\,dt+s\,dW_t,\quad X_0=x,\qquad
f=rX-\delta Y+\nu Z,\quad
G(X_T)=aX_T-\frac{\gamma}{2}X_T^2.
\tag{A.1}
$$

令 $\mu=b+\nu s$、$m_T=x+\mu T$、
$I_k(T,\delta)=\int_0^T t^ke^{-\delta t}dt$。直接 Gaussian 积分给出

$$
Y_0=e^{-\delta T}
\left[a m_T-\frac{\gamma}{2}(m_T^2+s^2T)\right]
+r[xI_0(T,\delta)+\mu I_1(T,\delta)].
\tag{A.2}
$$

这里

$$
\Gamma_t=e^{-\delta t}
\exp(\nu W_t-\tfrac12\nu^2t),\qquad
\mathbb E[Q_t]=-\gamma s e^{-\delta T}+\nu\mathbb E[P_t].
$$

检查器对 $(x,b,s,a,\gamma,r,\delta,\nu)$ 八个坐标比较解析导数、Simpson 伴随积分和中央差分；共四组参数、32 个坐标。覆盖了 $\delta=0$、正负 $\nu$、不同期限及 $s=0$ 的已声明案例，不将其外推为任意参数范围的数值稳定性证明。另有 $X_0=\phi^2$ 的 encoder 链式检查。

| 核算 | 独立重跑的最大绝对误差 |
| --- | ---: |
| 解析梯度与伴随积分 | $3.419486915845482\times10^{-14}$ |
| 解析梯度与中央差分 | $1.8820445202294422\times10^{-11}$ |

如果删掉 $Q$ 中的 $\nu P$ 项，四个案例的扩散梯度绝对错误分别为 $0.1269561$、$0.2168320$、$0.0536674$、$0.1250042$。因此检查不是只比较一个本来就为零的扩散项。

还核对了确定性的非线性递归例：在实际路径附近取 $f=\alpha Y^2$、终端 $G=g$，并令 $1-\alpha gT>0$。解及对偶为

$$
Y_t=\frac{g}{1-\alpha g(T-t)},\qquad
\Gamma_t=
\left[\frac{1-\alpha g(T-t)}{1-\alpha gT}\right]^2,
$$

$$
\frac{\partial Y_0}{\partial g}=(1-\alpha gT)^{-2},\qquad
\frac{\partial Y_0}{\partial\alpha}
=\int_0^T\Gamma_tY_t^2dt
=\frac{g^2T}{(1-\alpha gT)^2}.
\tag{A.3}
$$

使用 $(\alpha,g,T)=(0.2,0.4,0.75)$ 时，整条解路径在 $[0,1]$ 内，最大值约 $0.425532$；可在该区间外作光滑 Lipschitz 扩展，不改变这个局部例。正确终端梯度为 $1.1317338162064283$，忽略递归权重而使用 $1$ 会产生 $0.13173381620642832$ 的错误。这只验证所声明的局部非线性例，不是任意二次 driver 的全局适定性结论。

## 附录 B. 独立闭环反馈的 48 坐标检查

在读取附录 A 检查器之前，另一代理独立写成了不同的解析家族：

$$
a=(a^1,a^2)=(kX+d,s),\quad b=a^1,\quad \sigma=a^2,\quad X_0=e,
$$

$$
f=\alpha Y+\beta Z+cX+\eta a^1+h,\qquad
G(X_T)=\tfrac12gX_T^2+qX_T+r.
\tag{B.1}
$$

这是线性 Gaussian 前向系统和对 $(Y,Z)$ 线性的 scalar BSDE，终端为二次函数。这里 $Y$ 不必是 Gaussian；“Gaussian”指可精确积分的前向状态。

反馈吸收后，漂移是 $kX+d$，driver 的状态系数是 $c+\eta k$、常数项是 $h+\eta d$。在指数倾斜下，

$$
m_t=e\,e^{kt}+(d+\beta s)\frac{e^{kt}-1}{k},\qquad
v_t=s^2\frac{e^{2kt}-1}{2k}.
$$

因此

$$
Y_0=e^{\alpha T}
[\tfrac12g(m_T^2+v_T)+qm_T+r]
+\int_0^T e^{\alpha t}
[(c+\eta k)m_t+h+\eta d]dt.
\tag{B.2}
$$

该检查器的四组参数均有 $k\ne0$；其中含 $1/k$ 的表达式没有在本次检查中验证 $k=0$ 的连续延拓。不能将四例通过写成 $k=0$ 或任意参数区域均已覆盖。

评价函数对状态是二次式，写成 $u_x=A(t)X+B(t)$ 后，

$$
P_t=\Gamma_t[A(t)X_t+B(t)],\qquad
Q_t=\Gamma_t[A(t)s+\beta(A(t)X_t+B(t))],
$$

$$
\Gamma_t=\exp(\alpha t+\beta W_t-\tfrac12\beta^2t).
\tag{B.3}
$$

所比较的十二个坐标覆盖以下不同来源：

| 参数 | 伴随表达中的梯度 |
| --- | --- |
| 初值 $e$ | $P_0$ |
| 反馈斜率 $k$ | $\int_0^T\mathbb E[P_tX_t+\eta\Gamma_tX_t]dt$ |
| 反馈截距 $d$ | $\int_0^T\mathbb E[P_t+\eta\Gamma_t]dt$ |
| 扩散 $s$ | $\int_0^T\mathbb E[Q_t]dt$ |
| driver 状态系数 $c$ | $\int_0^T\mathbb E[\Gamma_tX_t]dt$ |
| driver 常数 $h$ | $\int_0^T\mathbb E[\Gamma_t]dt$ |
| terminal 二次系数 $g$ | $\tfrac12\mathbb E[\Gamma_TX_T^2]$ |
| terminal 线性系数 $q$ | $\mathbb E[\Gamma_TX_T]$ |
| terminal 常数 $r$ | $\mathbb E[\Gamma_T]$ |
| driver 递归系数 $\alpha$ | $\int_0^T\mathbb E[\Gamma_tY_t]dt$ |
| driver 信息暴露系数 $\beta$ | $\int_0^T\mathbb E[\Gamma_tZ_t]dt$ |
| driver 控制系数 $\eta$ | $\int_0^T\mathbb E[\Gamma_t(kX_t+d)]dt$ |

源文件 [recursive_bsde_feedback_check.py](recursive_bsde_feedback_check.py) 为 8,221 字节，SHA256 为 127d17d89eeb059c29c4d550ac2a18ccebb196b1e81fa45bf658eec6ee70d0a5。原始结果 [recursive_bsde_feedback_checks.json](recursive_bsde_feedback_checks.json) 为 8,792 字节，SHA256 为 90a4e12bc16adb2b5cac650a437b5b72a46e6b7b5635b705c4bd5ecf51f70118。两份文件以原始字节复制入本目录，没有重写或重新序列化。

根代理独立审阅相同源身份后，另存 [recursive_bsde_feedback_root_checks.json](recursive_bsde_feedback_root_checks.json)。结果一致；这次重跑不被当作新增加的 48 个独立坐标。

四组参数共 48 个坐标，以 64 节点 Gauss–Legendre 积分计算伴随表达，与直接 Gaussian 目标的复步导数和中央差分比较，并另外检查 policy-evaluation PDE、伴随 drift 与 terminal coefficients：

| 检查 | 原核算最大绝对误差 |
| --- | ---: |
| 伴随梯度与复步导数 | $1.6653345369377348\times10^{-15}$ |
| 伴随梯度与中央差分 | $1.348705591652788\times10^{-10}$ |
| policy-evaluation PDE 残差 | $1.3322676295501878\times10^{-15}$ |
| 加权伴随 drift 残差 | $2.220446049250313\times10^{-16}$ |

故意遗漏的两项也保留了可见负结果：

| 案例 | 删除 $Q$ 中 $\beta P$ 后的扩散梯度错误 | 丢弃闭环状态链后的 encoder 梯度错误 |
| --- | ---: | ---: |
| 1 | 0.1122527050 | 0.0096691733 |
| 2 | 0.0736074924 | 0.0072447715 |
| 3 | 0.8919186103 | 0.3022337886 |
| 4 | 0.1797152167 | 0.0423402507 |

这些结果核对局部敏感性和固定策略 PDE，**不是** HJB 的最优策略求解。该家族的扩散在状态上为常数，虽然对参数/动作可变；它没有数值覆盖任意状态依赖扩散，也没有覆盖非光滑、停止或离散 token 的梯度。






