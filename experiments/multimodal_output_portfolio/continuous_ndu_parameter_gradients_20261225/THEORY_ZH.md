# 连续 NDU 的参数切向 BSDE、完整动力学梯度与外部风险约束

**状态：独立数学与接口文稿；未运行模型、数据、训练、数值差分或新求解器。** 本文承接已发布的共同常数风险幅度连续时钟理论 [C] 与 CE 动态承诺预算理论 [PCE]，固定它们的目标、费用时点与可见信息要求。本文不修改此前任何 H1、full400、离散门或制造解实验。

本文证明以下有限维、光滑、固定时域结论。encoder 初态、受控漂移与扩散、运行收益、终端输出及可微 Markov 策略的参数变化，可以通过同一 Brownian 空间上的前向切向方程和一个线性后向方程完整求导。递归 NDU 的反向权重一般不归一化；外部 CE 的梯度另有归一化指数权重。两者可接入明确的受约束训练目标，但这些导数本身不证明非凸训练全局最优、约束可行类非空、真实条件目标律已经学会，或离散 Hepta 已经连续化。

BSDE 的 Lipschitz 适定性及二次 BSDE 可微性已有文献基础 [P, BC]。本文的工作范围是对本项目共同常数 \(A\) 特例给出可审查的完整链、积分因子、约束梯度和误差接口，而非把已有 BSDE 理论说成新发现。

## 1. 概率、信息和参数合同

### 1.1 固定随机源与可见初始输入

先固定一个合法可见输入 \(c\)。在同一完备 Brownian 概率空间上，令 \(W\) 为 \(d\) 维 Brownian 运动，过滤为其通常增广，时域为固定的 \([0,T]\)。所有参数使用同一个概率测度、同一 \(W\) 和同一时域。参数 \(\theta\) 属于 \(\mathbb R^m\) 中一个开邻域 \(\mathcal O\)。

若初始输入 \(C\) 随机，则使用固定且不依赖 \(\theta\) 的输入分布，取 \(\mathcal F_0=\sigma(C)\)，并要求条件于 \(C\) 后仍具有本文使用的 Brownian 表示。一个充分构造是 \(C\) 与 \(W\) 独立。以下公式先条件于 \(C=c\)；第 6 节再明确输入之间的根聚合。

策略为事先给定的可微参数族
\[
a_t^\theta=\pi_\theta(t,c,X_t^\theta).
\]
它只读取合同允许的可见状态。隐藏目标、未来创新、离线正确标签不得作为策略特征。若实际策略读取一个更小的特征映射，必须把该映射及其导数写进 \(\pi_\theta\)，不能用完整状态策略的优化结果替代它。

这是声明的 Brownian 可见过滤合同。若实际观测过滤更小，须先证明相应充分 belief/innovation 表示；本文不把不可见物理噪声全部默认公开。策略可以只使用该过滤内的受限特征，但 NDU 的信息层级仍须显式一致。

这里的“固定策略”意指对每个 \(\theta\) 评价这一指定的 Markov 策略，不是在求导时暗中对所有策略重新取上确界。可学习 critic 可以作为已定义的光滑网络并入 \(\theta\)；若策略由一个同时待解的隐式最优化或 argmax 定义，其可微性须另证。

### 1.2 前向过程与闭环系数

记
\[
\begin{aligned}
X_0^\theta&=E_\theta(c),\\
dX_t^\theta&=B_\theta(t,c,X_t^\theta)\,dt+
             \Sigma_\theta(t,c,X_t^\theta)\,dW_t,\\
B_\theta(t,c,x)&=b_\theta(t,c,x,\pi_\theta(t,c,x)),\\
\Sigma_\theta(t,c,x)&=\sigma_\theta(t,c,x,\pi_\theta(t,c,x)).
\end{aligned}
\tag{1.1}
\]
\(\Sigma\) 为 \(n\times d\) 矩阵，\(\Sigma^\ell\) 表示第 \(\ell\) 列。运行字段 \(r,\rho,\kappa\) 也按同样方式合成策略，以下省略其闭环横线及输入 \(c\)。

采用以下充分假设，而不声称这些是最弱条件：

1. \(B,\Sigma,r,\rho,\kappa,g\) 对 \((x,\theta)\) 为 \(C^2\)，其一、二阶导数在所用参数邻域一致有界；系数对时间可测。\(B,\Sigma\) 本身有界且对 \(x\) 一致 Lipschitz。所有闭环策略在该邻域合法，前向强解适定。
2. \(E_\theta(c)\) 对 \(\theta\) 为 \(C^2\)。固定 \(c\) 时相应值有限；随机 \(C\) 情形，初态及前两阶导数在该邻域有一致的所有有限阶矩。其余系数界对 \(c\) 一致。
3. \(|r|\le R,\ |g|\le G,\ 0\le\rho\le\bar\rho,\ 0\le\kappa\le\bar\kappa\)，这些界对参数一致。\(R,G\ge0\)。
4. **主定理的 \(A>0\) 是共同常数，不随时间、状态、动作或 \(\theta\) 改变。** 记 \(\beta=2A\)。\(A=0\) 单独处理。
5. \(g_\theta(c,X_T^\theta)\) 是声明过滤中的终端效用。它可以是按事先固定条件目标律计算的光滑终端聚合，但不能先向控制器揭示该例未知真实目标，再把所得价值伪称为同一可见策略的值。若终端揭示引入 Brownian 之外的独立跳跃信息，应增加相应 martingale；本文单一 Brownian 表示不覆盖它。

“generator 参数导数”包括状态、动作改变引起的系数变化和合同允许的显式参数变化。实际优化中，外部偏好定义、评分标尺和风险系数应先固定；任意把 \(\rho,\kappa,A\) 或评分函数改成更有利的目标，不是同一个生成优化问题。本文列出显式偏好导数，主要是为了不漏敏感性项，不把它当作随意修改目标的授权。

这些假设没有要求扩散一致椭圆。本文研究强解对参数的导数，不从中推断某个 HJB 必然具有光滑解。若物理状态包含约束流形、预算或输入记忆，应在一个合法坐标/增广状态合同中满足上述假设；一个 encoder 向量不自动代表完整充分状态。

### 1.3 原始递归目标

对每个 \(\theta\)，定义
\[
Y_t^\theta=g_\theta(c,X_T^\theta)
+\int_t^T\!\left[
 r_\theta(s,X_s^\theta)-\rho_\theta(s,X_s^\theta)Y_s^\theta
-\kappa_\theta(s,X_s^\theta)(Y_s^\theta)^3
-A|Z_s^\theta|^2\right]ds
-\int_t^T Z_s^\theta\,dW_s.
\tag{1.2}
\]
费用已经按事先声明的时点放入运行收益或终端评分。把一项费用从根移动到非线性递归节点，通常会改变目标，不能靠代数重命名忽略。

本文不处理随参数变化的终止时刻、first passage、硬停止门、reset、量化或非光滑盒投影。它们需要专门的边界/跳跃/分段导数合同。

对 \(p\ge2\)，记
\[
\|H\|_{\mathcal S^p}=
 \left(\mathbb E\sup_{t\le T}|H_t|^p\right)^{1/p},\qquad
\|K\|_{\mathcal H^p}=
 \left(\mathbb E\left[\int_0^T|K_t|^2dt\right]^{p/2}\right)^{1/p}.
\]

## 2. 共同正区间与线性后向引理

### 2.1 指数变换及平滑延拓

令
\[
M(t)=G+R(T-t),\quad M_0=G+RT,\quad
U_t=e^{-\beta Y_t},\quad \Lambda_t=-\beta U_t Z_t.
\]
由 [C] 的有界解构造，或以下同一比较屏障，
\[
|Y_t|\le M(t),\qquad
e^{-\beta M(t)}\le U_t\le e^{\beta M(t)}.
\tag{2.1}
\]
Itô 公式给出
\[
U_t=\zeta+\int_t^T F_\theta(s,X_s,U_s)\,ds
-\int_t^T\Lambda_s\,dW_s,\qquad
\zeta=e^{-\beta g_\theta(c,X_T)},
\tag{2.2}
\]
其中
\[
F_\theta(t,x,u)=
-\rho_\theta(t,x)\,u\log u
-\frac{\kappa_\theta(t,x)}{\beta^2}u(\log u)^3
-\beta r_\theta(t,x)u.
\tag{2.3}
\]
式 (2.3) 没有 \(\Lambda\) 变量。取消二次项使用了 \(\beta=2A\)，且 \(A\) 在本定理中是共同常数。

为了证明参数可微性，不在可能达到的正区间端点使用不可微硬截断。取固定的光滑正函数 \(\chi\)，使其在包含
\([e^{-\beta(M_0+1)},e^{\beta(M_0+1)}]\)
的邻域等于恒等映射，在整条实线上有正下界、有限上界及有界前两阶导数。将 (2.3) 的每个 \(u\) 换成 \(\chi(u)\)，得到全局 Lipschitz 且 \(C^2\) 的延拓 \(\widetilde F\)。

Lipschitz BSDE 的构造可用 [P] 定理 1.2 的 Picard 法。下屏障
\(\ell_t=e^{-\beta M(t)}\) 的 backward driver 为 \(-\beta R\ell_t\)，而
\[
F(t,X_t,\ell_t)\ge-\beta R\ell_t,
\]
因为 \(\log\ell_t\le0,\rho,\kappa\ge0,r\le R\)。
上屏障 \(u_t^+=e^{\beta M(t)}\) 的 driver 为 \(\beta R u_t^+\)，并有
\(F(t,X_t,u_t^+)\le\beta R u_t^+\)。
终端值也分别在两屏障之间。标量比较得到 (2.1)，所以延拓对所有邻近参数的真实解均不活跃。

因此 \(U\) 一致有界且远离零，\(F(t,X_t,U_t)\) 一致有界。过程
\[
U_t+\int_0^t F(s,X_s,U_s)\,ds
\]
是一个具有有界终值的 martingale。BDG 不等式给出
\(\Lambda\in\mathcal H^p\) 对每个有限 \(p\) 成立；由 (2.1)，
\(Z=-\Lambda/(\beta U)\) 同样属于全部这些 \(\mathcal H^p\)。
这一步不要求 \(Z_t\) 逐点有界。

### 2.2 线性引理及证明

设 \(a\) 是有界适应过程，\(|a_t|\le K\)；\(\xi\in L^p\)，且
\(\int_0^T|b_t|dt\in L^p\)。则
\[
P_t=\xi+\int_t^T(a_sP_s+b_s)ds-\int_t^T Q_s\,dW_s
\tag{2.4}
\]
有唯一 \(\mathcal S^p\times\mathcal H^p\) 解，并且
\[
P_t=\mathbb E_t\left[
 \Gamma_{t,T}\xi+\int_t^T\Gamma_{t,s}b_s\,ds\right],
\qquad
\Gamma_{t,s}=\exp\!\left(\int_t^s a_u\,du\right).
\tag{2.5}
\]

**证明。** 令 \(H_t=\exp(\int_0^t a_sds)\)，并定义
\[
N_t=\mathbb E_t\left[H_T\xi+\int_0^T H_sb_sds\right].
\]
Brownian martingale 表示给出 \(dN_t=\widetilde Q_t\,dW_t\)。设
\[
P_t=H_t^{-1}\left(N_t-\int_0^tH_sb_sds\right),\qquad
Q_t=H_t^{-1}\widetilde Q_t.
\]
因 \(H,H^{-1}\le e^{KT}\)，Doob 和 BDG 给出所需空间估计；直接乘积求导即得到 (2.4) 和 (2.5)。两个解的差乘 \(H\) 是终值零的真 martingale，故差为零。也得到稳定估计
\[
\|P\|_{\mathcal S^p}+\|Q\|_{\mathcal H^p}
\le C_{p,K,T}\left(\|\xi\|_{L^p}
+\left\|\int_0^T|b_s|ds\right\|_{L^p}\right).
\tag{2.6}
\]
证毕。条件于初始输入时使用同一证明。

## 3. encoder、策略和动力学的切向方程

### 3.1 前向切向方程

固定参数方向 \(\nu\in\mathbb R^m\)。所有未标参数的量均在当前 \(\theta\) 处评价。记
\[
J_t=D_\theta X_t^\theta[\nu].
\]
则
\[
\begin{aligned}
J_0&=D_\theta E_\theta(c)[\nu],\\
dJ_t&=\left(B_xJ_t+B_\theta[\nu]\right)dt
+\sum_{\ell=1}^d\left(\Sigma_x^\ell J_t+
 \Sigma_\theta^\ell[\nu]\right)dW_t^\ell.
\end{aligned}
\tag{3.1}
\]
这里的下标 \(\theta\) 是固定状态 \(x\) 的偏导；不能把它与沿整条轨迹的总导数混用。闭环系数满足
\[
B_x=b_x+b_a\pi_x,\qquad B_\theta[\nu]=
b_\theta[\nu]+b_a\pi_\theta[\nu],
\tag{3.2}
\]
扩散、运行字段同理。若同一参数同时进入 encoder、动力学和策略，这些项必须全部累加。

**前向可微性证明。** 对 \(X^{\theta+\varepsilon\nu}-X^\theta\) 使用积分形式、均值公式、BDG 和 Gronwall，可得其 \(\mathcal S^p\) 范数为 \(O(|\varepsilon|)\)。将差商减去 (3.1)，余项由有界二阶导数控制，至多是
\[
C|\varepsilon|\bigl(1+|J_t|^2+
|[X_t^{\theta+\varepsilon\nu}-X_t^\theta]/\varepsilon|^2\bigr)
\]
型项。先用 \(2p\) 阶矩估计，再用同一 BDG–Gronwall 估计，差商在 \(\mathcal S^p\) 中收敛于 \(J\)。线性方程的唯一性保证导数唯一。初态二阶余项由 encoder 假设控制。对任意有限 \(p\) 都成立。

设总系数导数为
\[
\dot r_t=r_xJ_t+r_\theta[\nu],\quad
\dot\rho_t=\rho_xJ_t+\rho_\theta[\nu],\quad
\dot\kappa_t=\kappa_xJ_t+\kappa_\theta[\nu],\quad
\dot g=g_xJ_T+g_\theta[\nu].
\tag{3.3}
\]
若终端 head 还有显式参数或合法输入记忆，它们应进入 \(g_\theta\) 或增广状态，而不是被初态链覆盖后遗漏。

### 3.2 切向 BSDE 定理

在第 1 节假设下，\((U,\Lambda)\) 对 \(\theta\) 在
\(\mathcal S^p\times\mathcal H^p\) 中可微。其方向导数
\((P,Q)=(\dot U,\dot\Lambda)\) 为
\[
P_t=-\beta\zeta\,\dot g+
\int_t^T(a_sP_s+b_s^\nu)\,ds-\int_t^TQ_s\,dW_s,
\tag{3.4}
\]
其中
\[
a_s=-\rho_s(1+\log U_s)
-\frac{\kappa_s}{\beta^2}
  \left[(\log U_s)^3+3(\log U_s)^2\right]-\beta r_s,
\tag{3.5}
\]
\[
b_s^\nu=
-U_s\log U_s\,\dot\rho_s
-\frac{U_s(\log U_s)^3}{\beta^2}\dot\kappa_s
-\beta U_s\dot r_s.
\tag{3.6}
\]
\(a\) 有一个与方向和邻近参数无关的有限上界，例如
\[
|a_s|\le
\bar\rho(1+\beta M_0)
+\bar\kappa(\beta M_0^3+3M_0^2)+\beta R.
\tag{3.7}
\]

**证明。** 使用 2.1 的同一个平滑延拓。将
\(F_{\theta+\varepsilon\nu}(X^\varepsilon,U^\varepsilon)
-F_\theta(X,U)\)
先按 \(U^\varepsilon-U\) 分解，再按 \((\theta+\varepsilon\nu,X^\varepsilon)-(\theta,X)\) 分解。第一项为一个平均 \(u\) 偏导 \(a^\varepsilon\) 乘 \(U^\varepsilon-U\)，其中 \(a^\varepsilon\) 一致有界。第二项除以 \(\varepsilon\) 后记为 \(b^\varepsilon\)。

前向可微性与延拓的有界导数给出 \(b^\varepsilon\to b^\nu\) 的
\(L^p(\Omega;L^1[0,T])\) 收敛，终端差商收敛于
\(-\beta\zeta\dot g\)。引理 2.2 先给出 \(U^\varepsilon-U=O(\varepsilon)\) 及后向差商的一致矩界，进而 \(a^\varepsilon\to a\)。将后向差商减去 (3.4)，差方程的源项为
\[
(b^\varepsilon-b^\nu)+(a^\varepsilon-a)P.
\]
利用较高阶矩的 Hölder 估计及 (2.6)，该差在
\(\mathcal S^p\times\mathcal H^p\) 中趋于零。对 (2.3) 直接求偏导得到 (3.5)–(3.6)。有限维参数及邻域中的连续导数还给出通常的 Fréchet 可微性。证毕。

### 3.3 回到原效用与原 martingale integrand

由 \(U\) 的统一正下界，
\[
\dot Y_t=-\frac{P_t}{\beta U_t},\qquad
\dot Z_t=-\frac{Q_t}{\beta U_t}
+\frac{\Lambda_tP_t}{\beta U_t^2}.
\tag{3.8}
\]
这不只是对 \(Y\) 的形式求导。对 \(Z^\varepsilon=-\Lambda^\varepsilon/(\beta U^\varepsilon)\) 写出实际差商，使用 \(U^\varepsilon\) 的共同正下界，以及
\(\mathcal S^{2p}\) 与 \(\mathcal H^{2p}\) 的 Hölder 估计，可以证明 (3.8) 在 \(\mathcal H^p\) 中是差商极限。所需较高阶矩已在 2.1 和 3.2 中获得。

作为符号与作用点检查，原变量满足
\[
\begin{aligned}
\dot Y_t=\dot g+\int_t^T\big[
 &\dot r_s-Y_s\dot\rho_s-Y_s^3\dot\kappa_s
-(\rho_s+3\kappa_sY_s^2)\dot Y_s\\
 &-\beta Z_s\cdot\dot Z_s\big]ds
-\int_t^T\dot Z_s\,dW_s .
\end{aligned}
\tag{3.9}
\]
一般二次 BSDE 的这个 \(Z\)-系数并非有界确定 Lipschitz 常数；相关可微性问题已有更一般研究 [BC]。本族没有忽略它，而是通过 (3.4) 的共同常数指数变换证明所需导数。式 (3.9) 的解在上述高矩类中唯一：变回 \((P,Q)\) 后由线性引理的唯一性得到。

### 3.4 为什么扩散参数不能用漂移 score 替代

式 (3.1) 保留 \(\Sigma_\theta[\nu]\,dW\)。例如在实数路径空间，
\(X^\theta=\theta W,\theta>0\) 的二次变差为 \(\theta^2t\)；不同 \(\theta\) 的路径 law 可由二次变差区分，不能统一用一个漂移型 Girsanov 密度求导。同一 \(W\) 下的强切向却直接为 \(J=W\)。

本文从未通过改变概率测度对 \(\theta\)-dependent diffusion 求 score。后面出现的正积分因子是价值导数的权重，不是参数化物理路径 law 的 likelihood ratio。

## 4. 递归 NDU 的积分因子梯度

### 4.1 完整表示

令
\[
D_{t,s}=\Gamma_{t,s}\frac{U_s}{U_t}>0,\qquad t\le s\le T.
\tag{4.1}
\]
由 (2.1)、(3.7)，\(D_{t,s}\) 在固定时域上一致有界。将 (3.4) 的积分因子表示除以 \(-\beta U_t\)，并用
\(\log U_s=-\beta Y_s\)，得到
\[
\boxed{\quad
\dot Y_t=
\mathbb E_t\left[
 D_{t,T}\dot g+
 \int_t^TD_{t,s}
  \bigl(\dot r_s-Y_s\dot\rho_s-Y_s^3\dot\kappa_s\bigr)ds
\right].\quad}
\tag{4.2}
\]
它同时包含 encoder 初态、完整 forward、策略、decoder/head 以及被合同允许的显式 generator 参数变化。不能只对终端 head 求导，再把动力学和策略输入当作常数。

### 4.2 正权重的质量与递归耗散

对 (4.1) 用乘积公式，有
\[
dD_{t,s}=-D_{t,s}(\rho_s+3\kappa_sY_s^2)ds
-\beta D_{t,s}Z_s\,dW_s,\qquad D_{t,t}=1.
\tag{4.3}
\]
推导中的有限变差系数为
\[
F_u-F/U=-\rho-3\kappa Y^2.
\]
由于 \(D\) 有界、\(Z\in\mathcal H^2\)，随机积分是真 martingale，故
\[
\mathbb E_tD_{t,T}
+\mathbb E_t\int_t^T
 D_{t,s}(\rho_s+3\kappa_sY_s^2)ds=1.
\tag{4.4}
\]
特别地，终端梯度权重的期望不大于 1，并且一般严格小于 1。

这与普通终端 CE 的归一化权重不同。一个纯代数例子是
\(r=\rho=0,\kappa>0\)、确定终端常数 \(g>0\)：
\[
Y_t=\frac{g}{\sqrt{1+2\kappa g^2(T-t)}},\qquad
\frac{\partial Y_t}{\partial g}
=(1+2\kappa g^2(T-t))^{-3/2}.
\tag{4.5}
\]
后一个数正是 \(D_{t,T}\)，而同一确定终端常数的普通 CE 对 \(g\) 的导数为 1。这里没有做数值实验。

若 \(\rho=\kappa=0\)，则
\[
U_t=\mathbb E_t e^{-\beta(g+\int_t^T r_sds)},\quad
D_{t,T}=
\frac{e^{-\beta(g+\int_t^Tr_sds)}}{\mathbb E_t e^{-\beta(g+\int_t^T r_sds)}}.
\tag{4.6}
\]
只有这个专门情形恢复相应 \(\beta\) 的终端熵型表示。外部任务 CE 的风险参数仍可以另有固定 \(\eta\)，不应自动设成 \(\beta\)。

### 4.3 反向实现中权重的角色

式 (4.2) 已经是完整的一阶链式法则。若实现手工 VJP，\(D\) 应作为当前参数处计算出的 cotangent，乘上局部导数；不能在一个“加权局部损失”里再对 \(D\) 本身求导，否则通常把反向链重复计算。若直接对一个正确实现的完整 BSDE 目标进行自动微分，则无需手动截断这些权重；两种实现方式的合同要分清。

这条规则不允许把 \(D\) 事先固定为另一棵树、另一条 law 或另一组参数的数值。forward identity、参数身份、初态与费用合同仍须绑定。

## 5. 完整状态的物理伴随：一次反向求全部参数

前向切向适合少数方向。对大量共享参数，可把 (4.2) 进一步写成物理伴随，而不删掉扩散或策略项。以下固定 \(C=c\)，取 \(t=0\)，所有梯度按列向量记。

定义
\[
\xi^X=D_{0,T}\nabla_x g,\qquad
\ell_t^X=D_{0,t}
(\nabla_xr_t-Y_t\nabla_x\rho_t-Y_t^3\nabla_x\kappa_t).
\tag{5.1}
\]
令 \(\mathfrak p_t\in\mathbb R^n,\mathfrak q_t\in\mathbb R^{n\times d}\) 满足
\[
\begin{aligned}
d\mathfrak p_t
&=-\left[B_x^\top\mathfrak p_t+
\sum_{\ell=1}^d(\Sigma_x^\ell)^\top\mathfrak q_t^\ell
+\ell_t^X\right]dt+\mathfrak q_t\,dW_t,\\
\mathfrak p_T&=\xi^X .
\end{aligned}
\tag{5.2}
\]
该有限维 BSDE 的 driver 对 \((\mathfrak p,\mathfrak q)\) 具有有界 Lipschitz 系数。对差方程的
\(e^{\lambda t}|\Delta\mathfrak p_t|^2\) 用 Itô 公式，选择足够大的 \(\lambda\)，可吸收交叉项，得到 Picard 映射在加权 \(L^2\) 范数下的收缩。再用 BDG 与高矩终端/源项估计，获得所需 \(\mathcal S^p,\mathcal H^p\) 解。这是 [P] 的 Lipschitz 构造在此线性向量式上的应用，不要求为它引入新的物理状态。

则完整方向导数为
\[
\begin{aligned}
D_\theta Y_0[\nu]=\mathbb E\bigg[
 &\mathfrak p_0^\top D_\theta E_\theta(c)[\nu]
 +D_{0,T}g_\theta[\nu]\\
 &+\int_0^T\Big\{
   \mathfrak p_t^\top B_\theta[\nu]
  +\sum_{\ell=1}^d(\mathfrak q_t^\ell)^\top
      \Sigma_\theta^\ell[\nu]\\
 &\hspace{40mm}
  +D_{0,t}(r_\theta[\nu]-Y_t\rho_\theta[\nu]
                        -Y_t^3\kappa_\theta[\nu])
 \Big\}\,dt\bigg].
\end{aligned}
\tag{5.3}
\]
固定输入且 \(\mathcal F_0\) 平凡时，初态项本身是确定量；保留期望记号也适用于条件输入版本。

**证明。** 将 (4.2) 的总导数按 (3.3) 分为
\[
\mathbb E[(\xi^X)^\top J_T+\int_0^T(\ell_t^X)^\top J_tdt]
\]
与显式参数项。对 \(\mathfrak p_t^\top J_t\) 用 Itô 乘积公式，\(B_x\) 项、\(\Sigma_x\) 项分别抵消，留下
\[
-\ell_t^{X\top}J_t
+\mathfrak p_t^\top B_\theta[\nu]
+\sum_\ell(\mathfrak q_t^\ell)^\top\Sigma_\theta^\ell[\nu].
\]
积分并取期望得到 (5.3)。随机积分的期望为零由高矩估计和 Hölder–BDG 保证，不是忽略随机项。证毕。

式 (5.3) 中 \(\mathfrak q^\top\Sigma_\theta\) 是扩散参数的实际贡献。若将它删掉，得到的是不同的导数。若 encoder 输出既决定初态又作为全时域 held input，前者通过 \(\mathfrak p_0\) 回传，后者通过闭环系数的显式输入导数回传，两者最后汇总到同一 encoder；不能只保留其中一路。

当一个多模态状态具有共享 carry、累计读出、资源或输入记忆时，(5.2) 的 \(n\) 必须是所声明的完整可微状态宽度。只反传输出投影的坐标不是完整状态伴随。本文没有把 full400 原生 phase/reset 的梯度替换为这个连续式。

## 6. 根聚合与外部 CE 的独立梯度

### 6.1 输入之间的全局目标必须另行固定

给定输入的 \(Y_0(C)\) 不唯一决定多输入训练目标。如果明确选择均值，
\[
J_{\rm mean}(\theta)=\mathbb E_C Y_0^\theta(C),
\quad
DJ_{\rm mean}[\nu]=\mathbb E_C DY_0^\theta(C)[\nu].
\tag{6.1}
\]
如果明确选择一个固定 \(\eta_0>0\) 的根 CE，
\[
J_{\rm root}(\theta)=
-\frac1{\eta_0}\log\mathbb E_Ce^{-\eta_0Y_0^\theta(C)},
\quad
DJ_{\rm root}[\nu]=
\mathbb E_C[\omega_C\,DY_0^\theta(C)[\nu]],
\tag{6.2}
\]
\[
\omega_C=
\frac{e^{-\eta_0Y_0^\theta(C)}}{\mathbb E_Ce^{-\eta_0Y_0^\theta(C)}}.
\]
均值与根 CE 的方向权重一般不同。本文不把 (6.1) 自动称作用户所要求的全局 NDU。若初始有另一层递归聚合，须为其声明 law 与导数，并把该层 cotangent 接到 (4.2)。

若 encoder 在初始时点产生单独费用 \(c_{\rm enc}^\theta(C)\)，且合同定义聚合输入为 \(Y_0^\theta(C)-c_{\rm enc}^\theta(C)\)，就在该根层减去 \(Dc_{\rm enc}\)。不能无证明地把这笔费用移入后续 cubic driver。条件控制值若对不可数策略族优化，应使用条件本质上确界；[C] 的 ess-sup 补充和 [PCE] 已明确这一点。

### 6.2 固定外部净回报

另取事先固定的 \(\eta>0\)，在不依赖参数的联合外生 law 上定义实际净任务回报
\[
R_\theta=
G_\theta^{\rm ext}(C,X_T^\theta)
+\int_0^T q_\theta^{\rm ext}(t,C,X_t^\theta)\,dt
-c_{\rm enc}^\theta(C).
\tag{6.3}
\]
运行项可以是负费用；其真实计费位置必须固定。为推导，假定 \(R_\theta\in[L,H]\) 一致有界，\(R_\theta\) 可微，且邻域内导数有可积支配。于是
\[
\dot R=
G_x^{\rm ext}J_T+G_\theta^{\rm ext}[\nu]
+\int_0^T(q_x^{\rm ext}J_t+q_\theta^{\rm ext}[\nu])dt
-D_\theta c_{\rm enc}^\theta(C)[\nu].
\tag{6.4}
\]
闭环策略的偏导已经包含在这些系数中。

外部评分可以在离线使用隐藏真实目标。此时 (6.3) 应理解为在固定的输入、目标和生成随机源联合 law 上的函数，或先对该 law 的真实条件分布积分。其导数仍按同一外生 law 计算；这不允许部署策略读取隐藏目标。若条件目标模型本身待估计，其误差与是否按合同冻结是独立问题。

定义
\[
M_\theta=\mathbb E e^{-\eta R_\theta},\qquad
C_\theta=-\frac1\eta\log M_\theta.
\]
由有界回报和导数的支配收敛，
\[
\boxed{\quad
DM_\theta[\nu]=-\eta\,
\mathbb E[e^{-\eta R_\theta}\dot R],\qquad
DC_\theta[\nu]=
\mathbb E\left[\frac{e^{-\eta R_\theta}}{M_\theta}\dot R\right].
\quad}
\tag{6.5}
\]
这是外部回报的完整导数。它没有 (4.2) 中的 cubic 偏好耗散项，也不应复用另一目标的 terminal cotangent。

若参考门为固定 \(C_\theta\ge c_*\)，等价于
\[
M_\theta\le B_*,\qquad B_*=e^{-\eta c_*}.
\tag{6.6}
\]
若门改成与一个会随 \(\theta\) 变化的基线比较，则应对
\(M_\theta-B_\theta^{\rm base}\) 求导；基线导数不能省略。某些先前受限模型让基线对特定参数块恰好不变，这是需由实现结构证明的特例，不是通用结论。它对原输入的导数也未必为零。

### 6.3 有限类别输出的概率项

若 token 或其他有限输出不是确定光滑值，而有概率 \(p_{\theta,k}(x)\)，可在终端精确积分：
\[
m_\theta(x)=\sum_kp_{\theta,k}(x)e^{-\eta R_{\theta,k}(x)}.
\]
其完整微分为
\[
dm_\theta=
\sum_ke^{-\eta R_k}\,dp_k
-\eta\sum_kp_ke^{-\eta R_k}\,dR_k.
\tag{6.7}
\]
第一项是概率变化，第二项是每个输出的回报变化。对严格正的光滑概率可写 \(dp_k=p_k\,d\log p_k\)，但不能把零概率或变化支持强行放入这个形式。

将 sampled token、argmax、硬阈值当成连续映射直接微分，一般遗漏第一项。式 (6.7) 是终端精确积分的接口，并不证明整条含离散动作和随机停止的控制树已经满足本篇连续扩散假设。连续生成量若随后量化，需另用已有量化/反馈 law 桥或为离散 law 写正确目标；不能把不可微 codec 当作此定理的光滑 head。

### 6.4 固定参数的采样与人口目标

对同一固定参数的独立同分布样本，原矩 \(M\) 及 (6.5) 的未归一化矩导数可以用相应样本均值作无偏估计，前提是样本确实来自声明 law 且可交换微分。样本 CE 梯度的归一化分母是随机的，其比值一般不是人口 CE 梯度的无偏估计；它准确对应的是该样本目标的导数。

同理，(4.2) 若使用了近似条件期望或学习到的 BSDE，实际计算的是带估计误差的梯度。不能仅凭自动微分执行成功，就把它称作人口 NDU 的精确梯度。

## 7. 有条件的约束训练与推理接口

### 7.1 一个明确的有限参数优化问题

在已固定输入聚合、偏好与费用合同后，记第 6.1 节声明的主目标为 \(J(\theta)\)。考虑
\[
\max_{\theta\in\Theta}J(\theta)
\quad\text{subject to}\quad M_\theta\le B_*.
\tag{7.1}
\]
\(\Theta\) 是事先声明的参数可行集合；它不能通过隐含改变模型、预算或输出类来扩大。若 \(\Theta\) 为闭凸盒，主定理应用于其附近的光滑模型族，优化中的盒投影本身不算进该光滑映射。

Lagrangian 为
\[
\mathcal L(\theta,\lambda)=J(\theta)-\lambda(M_\theta-B_*),
\qquad\lambda\ge0.
\tag{7.2}
\]
因此一个形式上的 primal ascent / dual descent 接口为
\[
\theta^+=\Pi_\Theta\!\left(
 \theta+\alpha[\nabla J-\lambda\nabla M]\right),\qquad
\lambda^+=[\lambda+\gamma(M-B_*)]_+.
\tag{7.3}
\]
约束违反时增大 \(\lambda\)，符号不能颠倒。若使用 CE 形式
\(C_\theta\ge c_*\)，则使用
\(\mathcal L_{\rm CE}=J+\lambda(C-c_*)\)，对应
\(\lambda^+=[\lambda+\gamma(c_*-C)]_+\)。
两种乘子的尺度不同，不能一边用矩梯度、一边沿用未经换算的 CE 乘子。

若可微的局部最优点满足适当的约束资格条件，必要的一阶条件是
\[
M_{\theta^*}\le B_*,\quad \lambda^*\ge0,\quad
\lambda^*(M_{\theta^*}-B_*)=0,\quad
\nabla J(\theta^*)-\lambda^*\nabla M(\theta^*)\in N_\Theta(\theta^*),
\tag{7.4}
\]
其中
\(N_\Theta(\theta)=\{n:n^\top(\vartheta-\theta)\le0,\ \forall\vartheta\in\Theta\}\)。
例如在参数域内点，单个活动约束的非零梯度是常见的正则情形；有盒边界时需检查相应可行方向条件。这里没有证明神经目标为凹、约束为凸、鞍点存在或 (7.3) 收敛。一般的 KKT 必要性不能升级为全局最优。

更新式 (7.3) 也不自动保持每一步可行。若任务要求从不部署违反门的参数，必须用实际绝对矩/CE 门、被证明的保守误差上界和固定候选选择规则接纳。梯度下降使违约减少但仍未跨过门，不等于约束不可行；有限线搜失败也不等于驻点或无解。一个显式 bypass 基线属于最终候选并集，不代表受限共享神经类内部必然含有该基线。

### 7.2 与 CE 动态承诺预算的关系

[PCE] 在固定已知联合 law、合法可见过滤及指定 martingale 表示下，证明了整个净回报指数矩约束与可携带的有界 martingale 风险承诺之间的策略投影等价。本文的 (6.5) 是同一固定外部门对可微参数策略的梯度；二者分别处理“如何求参数方向”和“如何合法地逐时携带风险门”。

这种等价没有把每个输入强制相同预算。若初始输入随后揭示，根层需要合法的跨输入承诺分配，并满足根平均条件；把一个总体矩门改成所有输入逐个相同门，通常缩小策略类。共同目标与预算应按 [PCE] 的初始信息约定衔接。

若把承诺状态 \(P_t\) 和其控制 \(k_t\) 加入当前状态，可以在满足本文光滑性、固定过滤与可行边界条件的参数族中再用前向切向公式。这里不重复使用 \(P=\dot U\) 的字母定义；实现中两者应使用不同字段名。承诺 \(P_t\in[0,1]\)、端点吸收、终端支配条件以及 \(k\in\mathcal H^2\) 是真实可行性条件。一个任意 NN 输出 \(k_\theta\) 或一个随意加上的逐时幅度上限，均不自动与原风险门等价。

若推理过程使用最优控制值，条件本质上确界仍在声明的合法策略类上取值。本文只给每个指定可微策略的导数，并未解出承诺增广 HJB，也未将其压缩成一个“精确 Merton 闭式神经控制器”。

## 8. 有限近似误差与合法验收

本节是条件误差界，不给未执行算法赋予收敛阶。所有期望均为同一真实 law；“某网络的训练残差小”与“下列人口范数有已知上界”是两件事。

### 8.1 变换值的残差界

假设一个近似对象在同一过滤上确实有表示
\[
\widehat U_t=\widehat\zeta+
\int_t^T[F(s,X_s,\widehat U_s)+\varepsilon_s]ds
-\int_t^T\widehat\Lambda_s\,dW_s,
\tag{8.1}
\]
且实际使用区间上 \(|F_u|\le K\)。把两式相减并线性化，使用 (2.5)，得到
\[
|U_0-\widehat U_0|
\le e^{KT}\left(
 \mathbb E|\zeta-\widehat\zeta|
+\mathbb E\int_0^T|\varepsilon_s|ds\right).
\tag{8.2}
\]
条件输入版本在 \(\mathbb E[\cdot\mid C]\) 下成立。

若近似前向为 \(\widehat X\)，其误差可通过
\(F(s,\widehat X_s,\widehat U_s)-F(s,X_s,\widehat U_s)\)
并入 \(\varepsilon\)。但一个离散时间/回归程序未必天然具有 (8.1)；需要先构造合法插值、残差或独立离散稳定估计。不能只把日志中的均方损失命名为 \(\varepsilon\)。

### 8.2 切向值的独立误差界

令两套线性切向系数为
\((a,b,\xi)\) 和 \((\widehat a,\widehat b,\widehat\xi)\)，其中
\(|a|,|\widehat a|\le K\)。由
\[
|\Gamma_{0,s}-\widehat\Gamma_{0,s}|
\le e^{KT}\int_0^s|a_u-\widehat a_u|du
\]
以及 (2.5)，有
\[
\begin{aligned}
|P_0-\widehat P_0|\le e^{KT}\bigg\{
 &\mathbb E|\xi-\widehat\xi|
 +\mathbb E\int_0^T|b_s-\widehat b_s|ds\\
 &+\mathbb E\left[
 \left(|\widehat\xi|+\int_0^T|\widehat b_s|ds\right)
 \int_0^T|a_s-\widehat a_s|ds\right]\bigg\}.
\end{aligned}
\tag{8.3}
\]
最后一项可由两个 \(L^2\) 范数之积控制。若
\(U_0,\widehat U_0\ge\ell>0\)，同一固定 \(\beta\) 下
\[
|\dot Y_0-\widehat{\dot Y}_0|
\le \frac{|P_0-\widehat P_0|}{\beta\ell}
+\frac{|\widehat P_0|\,|U_0-\widehat U_0|}{\beta\ell^2}.
\tag{8.4}
\]
随机初始信息时，这些是条件、逐初始信息的界，之后还应按选定根聚合和相应可积性继续控制。

式 (8.3) 的误差不只有 \(U\) 误差；它还包含 \(J\)、全部参数与状态导数、条件期望和终端导数误差。均匀的值收敛不能代替梯度收敛：例如
\[
f_n(\theta)=f(\theta)+\frac{\sin(n^2\theta)}{n}
\]
均匀趋近 \(f\)，但在 \(\theta=0\) 的附加导数为 \(n\)。此前制造解四网格的值误差结果，不构成本文参数导数的资格结果。

### 8.3 外部矩、CE 和梯度的误差

设 \(R,\widehat R\ge L\)，二者及相应方向导数满足可积性。均值定理直接给出
\[
|M-\widehat M|
\le\eta e^{-\eta L}\mathbb E|R-\widehat R|,
\tag{8.5}
\]
\[
\begin{aligned}
|DM-\widehat{DM}|
\le&\ \eta e^{-\eta L}\mathbb E|\dot R-\widehat{\dot R}|\\
&+\eta^2e^{-\eta L}
 \mathbb E[|R-\widehat R|\,|\widehat{\dot R}|].
\end{aligned}
\tag{8.6}
\]
若同一配对 law 下 \(|R-\widehat R|\le\epsilon\) 几乎处处，则
\[
e^{-\eta\epsilon}\widehat M\le M\le
e^{\eta\epsilon}\widehat M,\qquad |C-\widehat C|\le\epsilon.
\tag{8.7}
\]
令 \(\varpi=e^{-\eta R}/M\)、
\(\widehat\varpi=e^{-\eta\widehat R}/\widehat M\)，则
\(\widehat\varpi/\varpi\in[e^{-2\eta\epsilon},e^{2\eta\epsilon}]\)，从而
\[
|DC-\widehat{DC}|
\le \mathbb E_\varpi|\dot R-\widehat{\dot R}|
 +(e^{2\eta\epsilon}-1)\mathbb E_\varpi|\widehat{\dot R}|.
\tag{8.8}
\]
这同时显示：只有 payoff 误差而没有导数误差界，不足以保证梯度准确。

上述配对是在同一外生随机源/law 上进行；若近似程序还改变了离散输出/反馈 law，须把概率项及其误差另纳入，不可把 law 差异藏进仅有 payoff 的界。

一个可审查的安全接纳条件是
\[
\widehat M+\epsilon_M\le B_*,
\tag{8.9}
\]
前提是 \(\epsilon_M\) 确实覆盖所声明的数值、模型/law 和必要统计误差。若界未掌握，应标作经验门或未定，不冒称严格保证。人口采样误差需另用固定策略、正确范围和独立样本的结果；训练集或被反复选用的 validation 不能未经多重性/数据划分处理就享有固定策略保证。

### 8.4 原始离散导数与连续导数是两种证据

对一个已经冻结的有限近似图做完整反向传播，可正确得到该有限图的导数；这与证明其导数收敛到 (4.2) 不是同一个命题。若下一阶段实现 Euler/BSDE 时间网格，至少应分别保留：

- 实际离散 forward 与离散目标；
- 对它的完整离散 VJP，包括 encoder、扩散、策略输入和终端概率；
- 值、切向和条件期望近似的独立误差条件；
- 实际计算与训练、约束评估、失败线搜的全部成本。

连续数学时间 \(dt\)、离散决策时钟与原生硬件调用费用不应互相替代。本篇不因为 [C] 给了一个连续时间族，就为任意物理更新或 HIA 调用补上不存在的连续极限。

## 9. 参数作用点与研究边界

| 作用点 | 必须保留的导数 | 主要合同 |
|---|---|---|
| encoder 初态 | \(J_0\) 或 \(\mathfrak p_0^\top D E\) | 完整合法初态；不能漏掉另一路 held input |
| 漂移/扩散 | \(B_x,B_\theta,\Sigma_x,\Sigma_\theta\) | 同 Brownian 强表示；不使用错误的扩散 score |
| 连续 Markov 策略 | \(\pi_x,\pi_\theta\) 进入全部闭环字段 | 仅可见特征；当前参数族在邻域合法 |
| 运行效用及偏好 | \(\dot r-Y\dot\rho-Y^3\dot\kappa\) | 评分定义与偏好事前固定；状态影响仍需微分 |
| 终端 head | \(g_x,g_\theta\)，必要时 (6.7) | 输出联合 law 先正确积分；不漏概率变化 |
| 根输入聚合 | 声明的均值、CE 或递归层 cotangent | mean conditional 不自动等于 global root |
| 外部 CE 门 | 完整 \(DM\) 或 \(DC\) | 实际净回报、固定基线与费用；与 NDU 梯度分开 |
| 风险承诺状态 | 合法增广动态的导数 | 可行端点、真实 law 和初始分配另证 |

本文已经给出的是在明确假设下的导数存在、唯一线性切向、正积分因子、完整状态伴随以及条件误差关系。它尚未实现这些连续对象的数值训练器，也没有产生新的生成收益数据。

下列部分仍不能从本文直接推出：状态依赖的 \(A\)；非 Brownian 创新；reset、年龄队列、first passage、量化及离散 gate；未知目标条件律的学习；一般 HJB 存在或比较；受限神经控制器的全局最优；以及硬件费用充分小以使复杂生成胜过便宜基线。它们各有此前独立源码与证据，本文既不否认那些既有工作，也不把它们合并为一个已完成的全模态连续证明。

## 附录 A：\(A=0\) 与可变全局标量的边界

### A.1 \(A=0\) 单独成立

当 \(A=0\) 时不使用除以 \(\beta\) 的公式。对
\(f=r-\rho y-\kappa y^3\) 在共同有界区间作平滑延拓，可直接应用第 3 节差商证明：
\[
\dot Y_t=\dot g+\int_t^T[
 \dot r-Y\dot\rho-Y^3\dot\kappa
-(\rho+3\kappa Y^2)\dot Y]ds-\int_t^T\dot Z\,dW.
\]
积分因子为
\[
D_{t,s}=\exp\left[-\int_t^s(\rho_u+3\kappa_uY_u^2)du\right].
\]
式 (4.2)、相应物理伴随和外部门继续成立。这里没有用未经控制的 \(A\downarrow0\) 数值极限。

### A.2 仅作敏感性补充：全局标量 \(A=A(\theta)>0\)

若另外声明 \(A(\theta)\) 是 \(C^2\) 的全局标量，前两阶导数在参数邻域有界，且该邻域有严格正下界和有限上界，可以重新以
\(\beta_\theta=2A(\theta)\) 作指数变换。它仍不随 \(t,x,a\) 变化，因此没有额外空间 Itô 项，但参数微分必须增加：
\[
\dot\zeta=-\zeta(\beta\dot g+\dot\beta\,g),\qquad
F_\beta=\frac{2\kappa}{\beta^3}u(\log u)^3-r u,
\tag{A.1}
\]
\[
b^\nu_{\rm new}=b^\nu+\dot\beta\,F_\beta,\qquad
\dot Y=-\frac{\dot U}{\beta U}
+\frac{\dot\beta}{\beta^2}\log U.
\tag{A.2}
\]
对应的 martingale integrand 导数还应写为
\[
\dot Z=-\frac{\dot\Lambda}{\beta U}
+\frac{\Lambda\dot U}{\beta U^2}
+\frac{\Lambda\dot\beta}{\beta^2U}.
\tag{A.3}
\]
原变量切向源项另有 \(-\dot A|Z|^2\)，所以固定 \(A\) 的 (4.2) 也不能原样照搬。

共同正区间可用 \(\beta\) 的邻域上界选择，同样的平滑延拓与差商证明适用。终端代入 (A.1)–(A.2) 后两项 \(\dot\beta g/\beta\) 正好抵消，恢复 \(\dot Y_T=\dot g\)。

这只是另一明确合同下的敏感性扩展，不是主定理允许学习偏好 \(A\) 的隐含许可。固定 \(\beta\) 的公式不能直接用于学习 \(A\)。对 \(A(t,x,a)\) 的指数变换会产生时间、空间和交叉项，不在本附录内。

## 参考文献与固定项目来源

[P] Étienne Pardoux, *Backward Stochastic Differential Equations and Viscosity Solutions of Systems of Semilinear Parabolic and Elliptic PDEs of Second Order*. 作者托管讲义，定理 1.2 的 Lipschitz 构造、标量比较及线性变分表示：
https://www.i2m.univ-amu.fr/perso/etienne.pardoux/_media/geilo.pdf 。

[BC] Philippe Briand and Fulvia Confortola, “BSDEs with stochastic Lipschitz condition and quadratic PDEs in Hilbert spaces”, *Stochastic Processes and their Applications* 118(5), 818–838 (2008), DOI
https://doi.org/10.1016/j.spa.2007.06.006 。
作者预印本：https://arxiv.org/abs/math/0701849 ，全文：https://arxiv.org/pdf/math/0701849 。
引用用于说明二次 BSDE 可微性已有更一般理论；本文没有复制其一般定理作为未经核对的 Hepta 结论。

[C] 本项目已发布的共同常数 \(A\) 连续时钟理论，固定 commit
7375be7da782e54683699cd15f6cafb0871fef7d：
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7375be7da782e54683699cd15f6cafb0871fef7d/experiments/multimodal_output_portfolio/continuous_ndu_clock_20261225/THEORY_ZH.md 。
原 THEORY SHA256 为
f2ef96449639dcb0d27db41f0c8a89bc2e12623f87b7d01461766e1db95e58a5。
其条件 ess-sup 澄清独立保留，不重写原文。

[PCE] 本项目已发布 CE 动态承诺预算理论，固定 commit
0262bd427adc24710f3d208e6f982a5a85cc568c：
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0262bd427adc24710f3d208e6f982a5a85cc568c/experiments/multimodal_output_portfolio/ce_promise_budget_20261225/THEORY_ZH.md 。
该文件对应已审 V2，SHA256
062840069c13df30300cd61c1f6fb8b666cce317566226e5e28290ca4760b3b2。
这里只用其固定可见 law 下的策略投影/承诺等价与条件验证范围，不把它说成已解数值 HJB。

**证据状态。** 本文的代数、存在性与可微性证明属于数学论证；本次新增数值实验、模型调用、训练更新、数据读取、资格运行均为 0。后续若实现数值训练与推理，须另行固定完整源码、law/费用/初态合同、资格方案及执行资源，并保留失败和误差范围。
