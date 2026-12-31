# 紧致周期域上的单调 NDU 跳扩散障碍系统：比较原理

状态：SOURCE_ONLY；这是 R377 局部一致性稿的独立后继。本文没有执行风险算子、求根、模型、训练或 provider。原 R377 的 17 件科学源、固定菜单和所有既有结果不变。

## C0. 精确结论与范围

本稿闭合一个可逐项检查的特例：连续 latent 位于平坦环面，prefix／硬预算取有限个离散状态，跳变标签有限，控制集合紧致，非局部 reset 连续，零阶严格 proper。对这个系统，任意有界上半连续粘性次解不超过任意有界下半连续粘性上解。后继 POSITIVE_SCHEME_CONVERGENCE_ZH.md 用明确的正插值离散算子构造唯一连续解并证明值收敛。

这不是一般有边界 HCSN 的首达／reset 定理，也没有证明任意 learned encoder 的状态充分性。环面的无边界条件是数学特例，不允许把真实 age、距离 guard 或有限区间的两端擅自粘合。下文证明 stationary 方程；有限终止时钟的 parabolic 问题仍须终端相容与单独论证。

## C1. 状态、物理 law 与共同动作合同

设 E 为有限模式集；模式 i=(e,b) 含有限 prefix 标签 e 和整数硬预算 b。连续状态 x 属于平坦环面 T^d。分出强制 STOP 集 E_stop；其余每个 i 有固定、非空、紧致度量控制集 A_i。A_i 可为 simplex 的紧子集，但不随 x 或 continuation value 改变。

每个非 STOP 模式有有限、固定的完整联合情景标签 k=1,...,K_i。每个标签具有以下字段：

- drift b_i(x,a)∈R^d、diffusion σ_i(x,a)∈R^{d×r}；
- 名义跳变强度 λ_ik(x,a)≥0，合计 Λ_i≤Λ_max<∞；
- reset 的连续 latent R_ik(x,a)∈T^d 和固定目标模式 j(i,k)；
- running reward r_i(x,a)∈[−R_max,0]、running cost c_i(x,a)∈[0,c_max]；
- 同一情景的 jump cost C_ik(x,a)∈[0,C_max]；
- 直接 STOP 值 g_i(x)∈[−G_max,0]。

b_i、σ_i 对 x 统一 Lipschitz，对 (x,a) 联合连续；其余系数及 R_ik 联合连续，g_i 连续。有限模式、紧域和紧动作给出共同有界性和连续模。可退化 diffusion，不要求一致椭圆。λ 可为零，不要求正概率下界。

每个 j(i,k) 的预算满足 b_j=b_i−charge_ik，其中 charge_ik 是 0,...,b_i 内的固定整数；完整情景还应保留 output、费用和其他状态的相关性。名义概率 λ 不是风险对手改变后的强度 η，物理 charge 也不是风险概率。违反预算的正质量结果不能删除后重归一。

若动作会离散改变目标模式／charge，必须给出真正符合上述连续合同的有限标签分解，或另证相应 action-graph 定理。仅有“动作网格很密”不足以处理不连续 hard threshold。连续 allocation 可以影响 b、σ、λ、R、C；不把 α·V 定义成真实 next-state value，也不把 ΣαK 的单模态抽签当作同情景联合输出。

## C2. 固定偏好与同一风险 profile

固定 β≥0、κ≥0、ρ∈R、λ_H∈R，定义

\[
 f(u)=(\kappa+\rho)u+\lambda_H\log\cosh u,\qquad
 \nu=\kappa+\rho-|\lambda_H|>0. \tag{C1}
\]

于是 f'(u)≥ν。λ_H 不是名义 jump 强度。这些参数是目标定义，不是免费调整以增大目标的控制变量。

对 z∈R^r、有限向量 d、λ≥0，采用前稿的单调包络 Hamiltonian

\[
 J(z,d;\lambda)=
 \max_{x_k\le d_k}
 \left\{\sum_k\lambda_kx_k
 -\beta\left(\sqrt{1+|z|^2+\sum_k\lambda_kx_k^2}-1\right)\right\}. \tag{C2}
\]

β>0 时，所有正强度坐标的最优值为 x_k=min(d_k,1/t)，其中

\[
 t^2(1+|z|^2)+\sum_k\lambda_k\min(td_k,1)^2=\beta^2.
\]

β=0 时直接 J=Σλd，不定义 1/t。零 λ 坐标无贡献，可删去；下文的比较保留同一有限索引，并将零强度的贡献解释为零。这里没有重跑或重证既有有限前缀数值菜单。

## C3. 四个关键定量界

设 |d_k|,|d'_k|≤D，所有 λ、λ' 非负，均在同一有限标签集合上；Λ=Σλ_k。则

\[
\begin{aligned}
 &d\le d'\ \Longrightarrow\ J(z,d;\lambda)\le J(z,d';\lambda),\\
 &|J(z,d;\lambda)-J(z',d;\lambda)|\le\beta|z-z'|,\\
 &|J(z,d;\lambda)-J(z,d';\lambda)|
       \le(\Lambda+\beta\sqrt\Lambda)\|d-d'\|_\infty,\\
 &|J(z,d;\lambda)-J(z,d;\lambda')|
       \le(D+\beta D^2/2)\|\lambda-\lambda'\|_1. \tag{C3}
\end{aligned}
\]

特别地，最后一项独立于 |z|，没有 1/min λ 的放大。这是 state-dependent intensity 接到 doubling 证明所需的界。

前三项可从已经证明的风险对偶逐式得到：

\[
 J=\inf\left\{
 u\cdot z+\sum_k\eta_kd_k+\beta-\sqrt{\beta^2-\mathcal E}:
 \eta_k\ge0,\quad
 \mathcal E=|u|^2+\sum_{\lambda_k>0}\frac{(\eta_k-\lambda_k)^2}{\lambda_k}
 \le\beta^2
 \right\}, \tag{C4}
\]

其中 λ_k=0 强制 η_k=0；β=0 单列为 u=0、η=λ。每个可行向量满足 |u|≤β，且由加权 Cauchy，

\[
 0\le\sum_k\eta_k
 \le\Lambda+\sqrt\Lambda
 \left(\sum_{\lambda_k>0}
 \frac{(\eta_k-\lambda_k)^2}{\lambda_k}\right)^{1/2}
 \le\Lambda+\beta\sqrt\Lambda .
\]

对同一可行集上的仿射目标取 inf，给单调性和两项 Lipschitz 界。没有要求风险最优点位于概率单纯形内部。

第四项不对 (C4) 的随 λ 改变可行集做未经证明的比较。直接用 (C2)：若某 x_k<−D，将其升到−D会使线性项不减、平方和不增，且仍满足 x_k≤d_k。因此最大值可在共同紧集 {−D≤x_k≤d_k} 上取得，零强度坐标任选这个集内的代表也成立。固定这样的 x，两个平方根的和至少为2，故目标差的绝对值至多

\[
 D\|\lambda-\lambda'\|_1
 +\frac{\beta D^2}{2}\|\lambda-\lambda'\|_1.
\]

在同一紧集取 max 后得 (C3)。这也证明 J 对零强度边界的连续延拓。D=0 的结论按同式成立。

## C4. 方程与实际远端值

对于有界向量函数 U，定义

\[
\begin{aligned}
 d_{ik}[U](x,a)&=U_{j(i,k)}(R_{ik}(x,a))-U_i(x)-C_{ik}(x,a),\\
 \mathcal G_i^a[U](x,p,X)
 &= b_i(x,a)\cdot p
 +\tfrac12\operatorname{tr}(\sigma_i\sigma_i^\top(x,a)X)
 +r_i(x,a)-c_i(x,a)-f(U_i(x))\\
 &\quad+J(\sigma_i(x,a)^\top p,\ d_i[U](x,a);\lambda_i(x,a)).
 \tag{C5}
\end{aligned}
\]

目标 stationary 障碍系统为

\[
 \min\{U_i-g_i,\ -\sup_{a\in A_i}\mathcal G_i^a[U]\}=0
 \quad(i\notin E_{\rm stop}),\qquad
 U_i=g_i\quad(i\in E_{\rm stop}). \tag{C6}
\]

J 已包含名义 jump 平均，不能再加 Σλd；jump cost 已在 d 内，不能再扣一次。STOP 不经过 H。上式是逐节点递归风险／H 的生成元，不是整个 episode law 一次性风险的同义改写。

粘性定义：若局部 C² 函数 φ 从上方接触上半连续 u_i 于 x，只将 p=Dφ(x)、X=D²φ(x) 代入 (C5)；所有远端 u_j(R) 保留实际 u，不换成 φ。要求 (C6) 左端≤0。下半连续上解 v 的定义相反，并有 v_i≥g_i；强制 STOP 处分别要求 u_i≤g_i、v_i≥g_i。v≥g 也可从通常 min 方程的测试定义由局部二次触下逼近推出，此处显式列出以避免把障碍条件藏在没有 jet 的点上。

## C5. 闭 jet 可用性

比较使用闭二阶半 jet。必须核非局部项，而不只套用局部 PDE 的闭性说法。

固定闭上 jet，以 x_n→x、u_i(x_n)→u_i(x)、(p_n,X_n)→(p,X) 的实际上 jet 逼近。如果 u_i(x)>g_i(x)，对充分大 n 也在 continuation 区。次解给一列 a_n，使 G_i^{a_n}[u](x_n,p_n,X_n)≥−1/n；紧性可取 a_n→a。远端 reset 连续、u 上半连续，故各远端值的 limsup 不超过 u_j(R(x,a))。取有限个远端值的收敛子列，利用 J 的单调性和 (C3)，得到 G_i^a[u](x,p,X)≥0。

对闭下 jet，固定任意 a∈A_i；实际下 jet 处 G_i^a[v]≤0。远端 v 的 liminf 至少为 v_j(R(x,a))；同样取子列并用单调性，得到极限 G_i^a[v]≤0。这对全部 a 成立。当前点值在闭 jet 定义中确实收敛，因此 −f(U_i) 和 −U_i 的两处不会遗失。

## C6. 比较定理

**定理。** 在 C1–C2 的合同下，若 u 为有界上半连续次解、v 为有界下半连续上解，并满足强制 STOP 的对应不等式，则 u_i(x)≤v_i(x) 对所有模式和 x 成立。共同有界区间可取 [−B,0]；一般有限区间只改变下述 D 常数。

**证明。** 假设

\[
 M=\max_{i,x}\{u_i(x)-v_i(x)\}>0.
\]

对 ε↓0，在所有模式与 x,y 上最大化

\[
 u_i(x)-v_i(y)-\frac{\operatorname{dist}(x,y)^2}{2\varepsilon}. \tag{C7}
\]

紧性与半连续性保证最大点。取子列，使模式 i 固定、x_ε,y_ε→x_0。比较 x=y 的值并用半连续性，得到

\[
 |x_\varepsilon-y_\varepsilon|\to0,\qquad
 |x_\varepsilon-y_\varepsilon|^2/\varepsilon\to0,\qquad
 u_i(x_\varepsilon)-v_i(y_\varepsilon)\to M. \tag{C8}
\]

距离最终位于环面的平滑单一坐标邻域，可选一致局部提升到 R^d。强制 STOP 模式由 g 连续不可能承载正 M。其余模式有 v_i(y_ε)≥g_i(y_ε)；因此充分小 ε 下 u_i(x_ε)>g_i(x_ε)，次解必须使用 continuation 不等式。

对 (C7) 使用 Crandall–Ishii–Lions 的椭圆 theorem of sums，得到 p_ε=(x_ε−y_ε)/ε 及闭 jets X_ε,Y_ε，满足

\[
 \begin{pmatrix}X_\varepsilon&0\\0&-Y_\varepsilon\end{pmatrix}
 \le\frac3\varepsilon
 \begin{pmatrix}I&-I\\-I&I\end{pmatrix}. \tag{C9}
\]

只使用这条局部矩阵引理；不引用某个一般 PIDE 收敛结论代替下面的非局部论证。依据 C5，选 a_ε∈A_i 使 G_i^{a_ε}[u]≥−ε，而 G_i^{a_ε}[v]≤0。取子列使 a_ε→a_0。此处同一个 A_i 同时用于 x_ε、y_ε，正是固定共同动作合同的用途。

对每个 jump label，由 R 连续与半连续性，

\[
 \limsup_{\varepsilon\downarrow0}
 \{u_j(R_{ik}(x_\varepsilon,a_\varepsilon))
       -v_j(R_{ik}(y_\varepsilon,a_\varepsilon))\}
 \le u_j(R_{ik}(x_0,a_0))-v_j(R_{ik}(x_0,a_0))\le M.
\]

减去 (C8) 中的当前点差，再用 C 连续，得

\[
 e_\varepsilon:=
 \max_k\big(d_{ik}[u](x_\varepsilon,a_\varepsilon)
              -d_{ik}[v](y_\varepsilon,a_\varepsilon)\big)_+
 \longrightarrow0. \tag{C10}
\]

空 jump 集令 e_ε=0。这里比较的是全部模式／位置的共同最大差，不是只比较当前选中轨迹；reset 到其他 prefix、预算或当前自身都包括在内。有限个非局部分支使逐项 limsup 可合并。未把远端函数值替换成局部测试函数。

若 u,v∈[−B,0]，则 |d|≤D=B+C_max；一般共同有界区间可按其直径加 C_max 取 D。由 (C3)，

\[
\begin{aligned}
 J_u-J_v
 &\le\beta\|(\sigma(x_\varepsilon,a_\varepsilon)
                 -\sigma(y_\varepsilon,a_\varepsilon))^\top p_\varepsilon\|\\
 &\quad+(\Lambda_{\max}+\beta\sqrt{\Lambda_{\max}})e_\varepsilon\\
 &\quad+(D+\beta D^2/2)
 \|\lambda(x_\varepsilon,a_\varepsilon)
            -\lambda(y_\varepsilon,a_\varepsilon)\|_1\\
 &\le\beta L_\sigma |x_\varepsilon-y_\varepsilon|^2/\varepsilon+o(1).
 \tag{C11}
\end{aligned}
\]

即使 p_ε 发散，强度项的系数仍不依赖 p_ε。对 b 项有同型界 L_b|x−y|²/ε；对 diffusion，用 (C9) 逐列作用于 (σ(x),σ(y)) 得

\[
 \tfrac12\operatorname{tr}(\sigma_x\sigma_x^\top X_\varepsilon
                         -\sigma_y\sigma_y^\top Y_\varepsilon)
 \le\frac{3}{2\varepsilon}\|\sigma_x-\sigma_y\|_F^2
 \le\frac{3L_\sigma^2}{2\varepsilon}|x-y|^2. \tag{C12}
\]

L_σ 同时选作 Frobenius Lipschitz 上界，避免维度常数隐去。r−c 的差为 o(1)。严格 proper 性给

\[
 -f(u_i(x_\varepsilon))+f(v_i(y_\varepsilon))
 \le-\nu\{u_i(x_\varepsilon)-v_i(y_\varepsilon)\}.
\]

综上，

\[
 -\varepsilon\le G_u-G_v
 \le (L_b+\tfrac32L_\sigma^2+\beta L_\sigma)
          |x_\varepsilon-y_\varepsilon|^2/\varepsilon
       +o(1)-\nu M.
\]

令 ε↓0，得到 0≤−νM<0，矛盾。证毕。

## C7. 有限状态特例及全局意义

令连续域退化为单点、b=σ=0，所有 reset 只改变有限模式，则上证不需要矩阵引理：直接在 u_i−v_i 的正最大坐标比较所有实际目标模式即可。有限 prefix／预算、同情景随机费用、连续 compact allocation 和 STOP 均可保留；不要求动作 Hamiltonian 凹。

结论是给定共同算子下值方程的唯一性。对其有限网格、矩形动作的递归问题，可以选全局 backup 最大值并取得该网格的全局最优；这不推出共享神经参数 θ 的全局最优。将唯一 PIDE 解认作某一连续时间随机控制模型的值，还须该模型的适定性、DPP 与同一边界／目标身份；本稿不越过这些合同。

## C8. 不能删去的条件：具体反例

1. **仅 proper、没有 strict gap 的 stationary 非唯一。** 一模式、无 jumps、b=σ=r=c=0、κ=ρ=λ_H=0，g=−1。每个常数 U∈[−1,0] 都满足 min{U+1,0}=0。有限预算标签和紧空间本身不恢复唯一性。
2. **有真实空间边界但不给边界条件。** 取 β=0、无 jumps、σ=1、b=r=c=0、κ+ρ=c_0>0、λ_H=0、g=−1，在区间 (0,1) 上，U_A(x)=−A cosh(sqrt(2c_0)x)，0≤A≤1/[2cosh(sqrt(2c_0))]，均在[−1,0]且满足 continuation 方程，STOP 不活动。不同 A 给不同解；strict proper 不能代替首达／吸收／reset 边界合同。
3. **稠密动作网格不能修复任意不连续控制。** 一模式、无连续演化／jumps，κ=λ_H=0、ρ=1、g=−2。令 r(a)=0 当 a=a_*，否则 r(a)=−1，其中 A=[0,1]、a_*为一个固定非二进有理数。完整动作最优值0；仅用 dyadic 动作的任意加密网格都得到−1。两者都是对应离散 H_h(u)=(1+h)u 的精确 fixed point。控制 mesh→0 并不蕴含值收敛。
4. **局部接触不确定远跳项。** 两个函数在当前点一个邻域内完全相等，但在一个正强度 reset 目的地值不同；它们的局部 p、X 相同，d 和 J 可以不同。因此纯局部 PDE 的一致性定理不能直接覆盖这里的非局部方程。
5. **原 F0 的负风险权重。** 既有局部稿 β=1、v=0、λ=1/4、d=1→2 的原 generator 严格下降，而 barF generator 上升。比较中 (C10)→(C11) 的单调步骤不能移植到任意原 F0 区域。只有另证同一完整值域、全部动作上的相等合同，才能转回原 profile。
6. **状态 label 与空间边界。** 周期坐标的闭合不包含真实单调 age、预算随每 tick 必减1或首次触边时 O(1) 的 reset 概率。后两者在旧局部稿已有具体反例，本稿没有将它们重命名为稀有 Poisson jump。

## C9. 引用与先后关系

核心风险定义和局部展开来自已冻结 JUMP_CAP_LOCAL_CONSISTENCY_ZH.md（blob 23a8fae4629145f4c194680d583ff65368e86086，22582 B，SHA256 5253da695c6e879e84c89ae3d089428b986afa9edcd47e520d6b42bdbb896cf1）；当前稿新增的是特定紧致非局部系统的比较证明。

唯一借用的分析引理为 Crandall, Ishii, Lions, “User’s guide to viscosity solutions of second order partial differential equations,” Bull. Amer. Math. Soc. 27 (1992), Theorem 3.2；作者提交全文 https://arxiv.org/pdf/math/9207212 ，本轮实际读了 §3 的定理及其二函数矩阵形式。半松弛极限的基本记号可见同文 §6，本稿后继将具体证明远跳部分，不把该文的局部 PDE 定理冒称本问题的全 PIDE 结论。

本文所有反例与界是纸面推导；科学执行计数为0。
