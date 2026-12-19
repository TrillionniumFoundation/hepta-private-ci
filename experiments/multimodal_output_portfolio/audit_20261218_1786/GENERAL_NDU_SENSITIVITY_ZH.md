# 一般 NDU 的参数敏感度与边界校准

日期：2026-12-18（America/New_York）。本文是纯推导补充，不改动冻结的 v3 源码、协议、实验 arm 或结果。结论适用于下列标量递归效用；多维效用只有在固定 scalarization 确实闭合为标量 BSDE 后才能使用本式，否则应解相应矩阵/张量线性化系统。

## 1. 固定 forward law 和 policy 时，正确的参数导数

在有限时域 `[0,T]` 上，W 为同一满足通常条件的过滤下的 d 维标准 Brownian。过滤具有所需的 Brownian 鞅表示性质；允许非平凡初始信息 F_0，例如已经观测的输入。状态 S、policy、概率 law 和过滤先固定。rho 是一个待校准标量参数，与物理时间、资源时钟及原始 NDU 的偏好规则 theta 分别定义。

考虑

\[
dU_t^\rho=-g(\rho,t,S_t,U_t^\rho,Z_t^\rho)dt
 +(Z_t^\rho)^\top dW_t,\qquad U_T^\rho=\xi^\rho.\tag{1}
\]

在基点 `rho_0`，假设 g 对 `(rho,y,z)` 为 C1，相关系数渐进可测；解映射可微，差商可在所用过程空间及积分中通过极限。这里把解映射可微作为需要证明或引用充分条件的假设，不能只由网络使用可微激活推出。取某个 `p>2`，一个便于后续表示式使用的可积性版本是

\[
K=\partial_\rho U\in S^p,\quad L=\partial_\rho Z\in H^p,
\quad \kappa=\partial_\rho\xi\in L^p,
\quad E\!\left(\int_0^T|c_t|dt\right)^p<\infty,
\]

其中 `S^p` 控制 `E sup_t |K_t|^p`，`H^p` 控制 `E(integral |L_t|^2dt)^(p/2)`。以下系数全部沿基点解求值：

\[
a_t=g_y(\rho_0,t,S_t,U_t,Z_t),\quad
b_t=g_z(\rho_0,t,S_t,U_t,Z_t),\quad
c_t=g_\rho(\rho_0,t,S_t,U_t,Z_t).
\]

假设 a、b 一致有界。对 (1) 求导得到

\[
dK_t=-(a_tK_t+b_t^\top L_t+c_t)dt+L_t^\top dW_t,
\qquad K_T=\kappa.\tag{2}
\]

这是原 BSDE 的线性敏感度方程。它适用于一般可微 driver，而不是只适用于 CE。有限维参数的各个方向分别满足相同类型的方程。

## 2. Girsanov 表示：符号、条件信息与可积性

定义

\[
\mathcal D_t=\mathcal E\!\left(\int_0^t b_s^\top dW_s\right),\quad
\frac{dQ}{dP}\bigg|_{\mathcal F_T}=\mathcal D_T,\quad
W_t^Q=W_t-\int_0^t b_sds,\quad
\Gamma_t=\exp\!\left(\int_0^t a_sds\right).\tag{3}
\]

b 有界且 T 有限，Novikov 条件成立，D 是严格正的真鞅，且具有所需的有限阶矩。a 有界使 Gamma 及其倒数有界。上述 `p>2` 的过程可积性配合 Hölder 不等式，保证 `E^Q integral Gamma_t^2 ||L_t||^2dt<infinity`，从而变换后的随机积分是真鞅。若放宽 b 的有界性，必须另外保证指数为真鞅及这些 Q 下可积条件；指数写得出来本身不够。

将 `dW=dW^Q+b dt` 代入 (2)，`b^T L` 正好消去。乘以 Gamma 后

\[
d(\Gamma_tK_t)=-\Gamma_tc_tdt+\Gamma_tL_t^\top dW_t^Q.
\]

从 t 积分到 T 并取条件期望，得到

\[
K_t=\Gamma_t^{-1}E^Q\!\left[
 \Gamma_T\kappa+\int_t^T\Gamma_sc_sds
 \;\middle|\;\mathcal F_t\right].\tag{4}
\]

特别地，`Gamma_0=1`，所以

\[
K_0=E^Q\!\left[\Gamma_T\partial_\rho\xi
 +\int_0^T\Gamma_tg_\rho(t)dt
 \;\middle|\;\mathcal F_0\right].\tag{5}
\]

只有 F_0 平凡，或明确改用给定完整初始信息的条件概率空间，才可把它写成相应的普通期望。D_0=1 且 D 为真鞅意味着 Q 与 P 在 F_0 上一致；(5) 保留输入条件，并不额外混合不同输入。正号的密度、`W^Q=W−integral b dt` 和积分项的正号组成同一套约定。

这里的 Q 是敏感度计算的辅助测度，不是重新选择真实生成 law 或修改偏好。若 U 是耦合向量，`g_y` 为矩阵、`g_z` 为张量，通常不存在单一 b 能通过一个 Girsanov 变换同时消去所有耦合项；此时不能照搬标量 Gamma/Q 公式。

## 3. Entropic 方差边界从一般方程怎样得到

固定与 rho 无关的有界终端 xi 和有界渐进可测运行效用 r，取

\[
g(\rho,t,y,z)=r_t-\frac\rho2\|z\|^2,
\qquad A_t=\int_0^tr_sds,\qquad R=\xi+A_T.\tag{6}
\]

随机 r 必须计入总回报 R。写 `V_t^rho=U_t^rho+A_t`，则

\[
dV_t^\rho=\frac\rho2\|Z_t^\rho\|^2dt
 +(Z_t^\rho)^\top dW_t,\quad V_T^\rho=R.
\]

有界 R 给出直接的条件 CE 表示

\[
U_t^\rho=-\frac1\rho\log E[e^{-\rho R}\mid\mathcal F_t]-A_t
\quad(\rho\ne0),\qquad
U_t^0=E[R\mid\mathcal F_t]-A_t.\tag{7}
\]

该二次 driver 的 g_z 在整个 z 空间并非有界，所以不把它未经核对地纳入 §1 的有界导数版本；(7) 的直接表示在本节的有界条件下独立成立，也直接允许求零风险导数。

在 `rho_0=0`，`a=0,b=0,c=−||Z^0||^2/2,kappa=0`，故敏感度表示为

\[
K_t=-\frac12E\!\left[\int_t^T\|Z_s^0\|^2ds
 \;\middle|\;\mathcal F_t\right]
=-\frac12\operatorname{Var}(R\mid\mathcal F_t).\tag{8}
\]

第二个等号来自 `M_t=U_t^0+A_t=E[R|F_t]` 的表示 `dM_t=(Z_t^0)^T dW_t` 及条件 Itô 等距。因 A_t 为 F_t 可测，也可将右侧写成 `Var(xi+integral_t^T r_sds|F_t)`。尤其

\[
\left.\partial_\rho U_0^\rho\right|_0
=-\frac12\operatorname{Var}\!\left(
\xi+\int_0^T r_sds\;\middle|\;\mathcal F_0\right).\tag{9}
\]

只使用终端 xi 的方差会遗漏随机运行效用及其与 xi 的相关性。式 (9) 的均值/方差边界是 driver (6) 和固定 law 的特例；一般 NDU 的基点值与斜率分别由原方程与 (5) 决定，不能普遍套用均值和负半方差。

## 4. Forward、偏好参数、law 或 policy 同时变化时

若同一 Brownian 下的 forward 也依赖 rho，例如 `dS^rho=B(rho,t,S^rho)dt+Sigma(rho,t,S^rho)dW`，且系数和解满足相应可微条件，状态 tangent `H=partial_rho S` 满足

\[
dH_t=(B_sH_t+B_\rho)dt+(\Sigma_sH_t+\Sigma_\rho)dW_t,
\qquad H_0=\partial_\rho S_0.
\]

此时 (2) 的源项应改为 `c=g_rho+g_s H`；若终端为 `Phi(rho,S_T^rho)`，则 `kappa=Phi_rho+Phi_s H_T`。encoder、偏好动态或生成器参数改变初态与转移时，这些项都需要计入。若 forward 还依赖 U、Z，应把 K、L 项也加入 forward tangent，并联立求解；上面的解耦示例没有代替一般耦合 FBSDE。

若选择通过随 rho 改变的路径概率密度来求导，固定同一个 F_0，并以共同参考测度定义密度 `p_rho=dP_rho/dP_*`。还须在所求导基点具有 `partial_rho p_rho=p_rho ell_rho` 的可积 score 表示，以及 H_rho、其导数和 score 乘积所需的支配/可积条件；例如参数邻域内严格正的共同 support 配合可交换求导的支配条件。仅有共同支配测度，仍可能在基点新增 support，不能自动使用 score 公式。在这些条件下，静态条件期望的导数规则是

\[
\partial_\rho E_\rho[H_\rho\mid\mathcal F_0]
=E_\rho[\partial_\rho H_\rho\mid\mathcal F_0]
 +\operatorname{Cov}_\rho\!\left(H_\rho,
 \partial_\rho\log\frac{dP_\rho}{dP_*}
 \;\middle|\;\mathcal F_0\right),\tag{10}
\]

其中 `ell_rho=partial_rho log p_rho` 在当前 law 的 support 上定义。一般 BSDE 应先在固定参考测度下重写动力与 driver，再求导；单加一个终端 score 项并不自动给出完整递归梯度。路径 tangent 与 score 可以是同一 law 变化的不同表示，同一变化不能重复计数。改变扩散系数可能使路径 law 互相奇异，不能假设任意生成器之间都可用 Girsanov 或 likelihood ratio。

若 `V(rho)=sup_pi U_0(rho,pi)`，应先对每个固定 policy 求 (5)，再使用有依据的 envelope 结论。例如固定初始输入、紧致度量策略类、连续值与斜率、一致一阶展开且最大值可达到时，右导数为

\[
V'_+(\rho_0)=\max_{\pi\in\arg\max U_0(\rho_0,\cdot)}
\partial_\rho U_0(\rho_0,\pi).\tag{11}
\]

唯一稳定最优时取该 policy 的敏感度；并列时一般只有方向导数。在上述固定 law 与可微条件下，entropic 零风险时 (11) 等于均值最优策略集合中最小总回报方差的负一半。实际参数更新不自动满足全局最优或 envelope 假设，离散 policy 切换也不自动可微。

## 5. 对 critic 边界校准和 Hepta 接线的含义

一般 NDU 的边界校准应先冻结 law、policy、driver/终端版本和初始条件，求出基点值 `u_0(s)` 与 (4) 的敏感度 `k_0(s)`，再考虑

\[
q_\psi(\rho,s)=u_0(s)+(\rho-\rho_0)k_0(s)
 +(\rho-\rho_0)^2h_\psi(\rho,s).\tag{12}
\]

若 h_psi 在基点邻域局部有界，例如连续，最后一项不改变基点值或斜率。若边界量只是估计，应传播其误差；不能把估计值当成精确恒等式。若 h_psi 是固定特征对自由参数的线性组合，损失对预测凸，且使用正 ridge，则可保留自由参数强凸拟合结构；一般非线性 NDU 残差或联合 encoder 训练并不因此变成凸问题。

仓内 `docs/learning/NDU_FBSDE_SPEC.md` 已将 Z 定义为效用对驱动噪声的敏感度，并区分参数学习梯度。式 (2) 的 K 才是指定参数方向上的效用导数；Z、L 或一次协方差回归都不能直接充当模型权重梯度。若使用非标准协方差的连续鞅驱动 M，需按实际二次变差改写公式，或先用声明的白化坐标；例如按本文列向量 Z 的约定，entropic 惩罚相应为 `−rho Z^T C_t Z/2`，其中 `C_t=d<M>_t/dt` 是二次变差对时间的密度（假设存在），和 §2 的概率测度 Q 不同。

**一手理论来源。** Ankirchner、Imkeller、dos Reis，[*Classical and Variational Differentiability of BSDEs with Quadratic Growth*](https://doi.org/10.1214/EJP.v12-462)，2007，Theorem 2.1 与公式 (4)，给出了其所列正则性假设下的参数可微性和线性导数 BSDE，并明确处理二次 driver 引出的随机、可能无界 Lipschitz 系数。[作者公开全文](https://webhomes.maths.ed.ac.uk/~gdosrei/publications/AnkirchnerImkellerReis2007.diffbsde.pdf)。本文 (2)–(5) 是按本节有界系数/可积假设直接验证的线性化与积分因子计算，(6)–(12) 是这里声明模型的推导，不将论文定理的适用范围扩大到任意神经 NDU。
