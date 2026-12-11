# 完整 HX equity 在匹配成本 reset 控制中的全局最优性

本文件只补充证明，不新增数值实验，也不改动任何已冻结代码或结果。它将
`hx_same_generator_reset_review_v4.md` 中的条件式连接，升级为下述**明确
保守参数域、冻结现金流、固定 reset 与正等待时间**下的全局验证定理。
这是经典随机控制验证法在本模型上的专门化，不声称新的一般控制定理。

结论是：在本文假设下，原完整有限债务期限 HX equity，延拓为负 margin
上的零值，确实是该 regenerative 控制问题的最优值；每个 active episode
首次到达零 margin 时干预、等待固定时间、再从固定正 margin 释放的策略
达到最优。证明比较所有下文允许的非预知干预策略，不仅比较常数阈值。

这里的“全局”不包括控制者改变金融合同、重新给债务定价、改变扩散系数、
选择 reset 位置、缩短不应期、控制等待阶段，或优化一族随 b 改变的
现金流。证明中 b 和整个函数 f_b 始终是同一个固定对象。

## 1. 来源与记号

金融输入来自
[He and Xiong (2012), Rollover Risk and Credit Risk, Journal of Finance](https://www.princeton.edu/~wxiong/papers/rollover.pdf)：
Eq. (1) 给资产扩散；Eqs. (2)–(4) 给总债务与单位债务、股权现金流；
Eqs. (5)–(8) 给债务折现与回收；Eq. (11)、smooth fit 和 Eq. (12)
给 equity 方程及候选边界。下文的重复 reset、正等待期和匹配干预成本是
本项目定义的控制扩展，不是原论文中已有的神经动力学或反复违约机制。

设

\[
r>0,\quad\delta>0,\quad\sigma>0,\quad m>0,\quad
C>0,\quad P>0,\quad
0\le\alpha\le1,\quad0\le\pi<1,\quad\ell\ge0.
\]

固定原模型的一个实数边界 b>0，定义

\[
D=\frac{\sigma^2}{2},\qquad
\nu=r-\delta-D,\qquad
q=r+\ell,\qquad
c=\frac Cm,\quad p=\frac Pm,\quad R=\frac{\alpha b}{m},
\]

\[
A=(1-\pi)C+p,\qquad
\mathcal L=D\partial_{xx}+\nu\partial_x,\qquad
x=\log(V/b).
\]

C、P 是总量；c、p、R 是每单位债务量。股权源项中的
(1−π)C 保持总票息尺度，不再次除 m。q 只用于债务折现；控制收益、
equity 与等待阶段使用 r。m 是债务期限，τ 是下面新定义的不应期，两者
不是同一时间参数。

定义特征根

\[
\eta=\frac{\sqrt{\nu^2+2r\sigma^2}-\nu}{\sigma^2},
\qquad
\gamma=\frac{\sqrt{\nu^2+2r\sigma^2}+\nu}{\sigma^2}.
\]

于是

\[
\eta>1,\quad\gamma>0,\quad
D\eta\gamma=r,\quad D(\gamma-\eta)=\nu,\quad
D(\eta-1)(\gamma+1)=\delta.                       \tag{1}
\]

其中 η>1 也可由特征多项式在 1 处的值
D+ν−r=−δ<0 直接得到。

## 2. 定理的实质假设

除上述正性外，要求：

1. **冻结债务价格与现金流。** d_b(x,m) 是以原 b 为 default 边界、
   原合同参数定价的完整有限期限债务。所有竞争策略使用同一个 d_b 和
   同一个 f_b，不因神经控制策略改变而重算债务。
2. **保守回收域。**
   \[
   0\le R<\min(p,c/q).                            \tag{2}
   \]
3. **精确 smooth-fit 条件。** b 是原无限期 equity 的正 smooth-fit 根；
   等价地，以下加权矩为零：
   \[
   \int_0^\infty e^{-\eta y}f_b(y)\,dy=0.          \tag{3}
   \]
   这里是实数模型的精确条件。浮点求出的近似根与有限容差测试不等于
   已经给出了一个区间认证的精确根。
4. **固定 reset law。** a>0 是固定 reset log-gap；τ>0 是固定、
   强制且无运行收益的不应期。控制者只能选择 active 状态的干预时间。

条件 (2) 是充分条件，不是原模型所有可接受参数的必要条件。没有满足
它的样本不能一律判为无效。b 的存在在这里是条件，不从“任意合同参数”
自动推出。

## 3. 有限期限债务的单调性与现金流的停止侧定义

令未被控制的 log diffusion 为

\[
X_t^x=x+\nu t+\sigma W_t,\qquad
T_x=\inf\{t\ge0:X_t^x\le0\}.
\]

对 x>0，债务现金流可写成单个首达时刻的函数：

\[
d_b(x,m)=\mathbb E[B(T_x)],
\]

\[
B(t)=
\begin{cases}
\dfrac cq(1-e^{-qt})+Re^{-qt},&0\le t<m,\\[4pt]
\dfrac cq(1-e^{-qm})+pe^{-qm},&m\le t\le\infty.
\end{cases}                                                   \tag{4}
\]

它包含 default 前票息、到期前 default 时的 R，以及存活到 m 时的 p。
我们把 T=m 归入到期支付；对 x>0 首达时刻在固定 m 没有原子，因此该
约定不影响 d_b。x=0 的边界值另外定义为 d_b(0,m)=R。

在 (2) 下，t<m 时

\[
B'(t)=e^{-qt}(c-qR)>0,
\]

而 t=m 的向上跳跃为 e^{-qm}(p−R)>0。m 之后 B 为常数。因此 B
单调不减，且

\[
R\le B(t)\le B_{\max}:=\max(p,c/q).
\]

在同一 Brownian path 上，x_2>x_1 蕴含 T_{x_2}≥T_{x_1}：
从零开始的连续路径必须先经过 −x_1，才能经过 −x_2。因此 d_b
单调不减。Brownian 首达分布的连续性与有界收敛还给出 d_b 连续、
d_b(0+,m)=R；在 x>0 它具有原债务 PDE 所需的光滑性。

在 active 正半线上保留原源项

\[
f_b(x)=\delta b e^x+d_b(x,m)-A,\qquad x\ge0.       \tag{5}
\]

对于允许延迟干预到负 margin 的竞争策略，必须指定原金融停止问题没有
使用的那部分状态空间。本控制问题**明确规定**

\[
\boxed{f_b(x)=\delta b e^x+R-A,\qquad x\le0.}       \tag{6}
\]

式 (6) 是冻结 R 的控制模型延拓；不能称作原论文对企业已经违约后
现金流的经济定义。

由 δb>0、d_b 单调可知，f_b 在整个实线上连续且严格递增。
取 M=A+B_{\max}>0，可用统一界

\[
|f_b(x)|\le\delta b e^x+M,\qquad x\in\mathbb R.    \tag{7}
\]

由 η>1，(3) 的积分绝对收敛。若 f_b(0)≥0，则 f_b(y)>0 对 y>0
成立，与 (3) 矛盾，所以

\[
f_b(0)<0.                                        \tag{8}
\]

由于 f_b(x)→∞，严格单调还给出唯一的正零点 z_*，其两侧 f_b 的
符号分别为负、正。

### 与已冻结的 admissibility 说明的区别

旧 `hx_admissibility_and_splice_review.md` 使用过另一个停止侧延拓
\((\delta+\alpha/m)b e^x-A\)。对 x≤0，它不大于 (6)，在 x=0 与
(6) 相等；二者都为负。本文保留旧文件不改，明确以 (6) 为当前控制
问题定义。原正半线 equity、边界矩、局部曲率与七组域分类不受这项
停止侧选择影响。采用旧的更低延拓，也可通过同一验证法得到相同最优
阈值值函数，但不能把两条不同的运行现金流写成同一个函数。

## 4. smooth-fit 矩如何给出严格正 equity

设

\[
S(x)=\int_0^x e^{-\eta y}f_b(y)\,dy,\qquad x\ge0.
\]

对 0<x≤z_*，积分内源项为负，故 S(x)<0。对 x>z_*，由 (3)

\[
S(x)=-\int_x^\infty e^{-\eta y}f_b(y)\,dy<0.
\]

因此

\[
\boxed{S(x)<0\ \text{对每个有限 }x>0,\qquad S(\infty)=0.}        \tag{9}
\]

equity ODE 可因式分解为

\[
D E''+\nu E'-rE+f_b=0
\quad\Longleftrightarrow\quad
D(\partial_x-\eta)(\partial_x+\gamma)E=-f_b.
\]

取 H=E'+γE，使用 E(0)=E'(0)=0 得

\[
H'-\eta H=-f_b/D,\qquad H(0)=0,
\]

\[
\boxed{
H(x)=E'(x)+\gamma E(x)
=-\frac{e^{\eta x}}D S(x)
=\frac1D\int_0^\infty e^{-\eta t}f_b(x+t)\,dt>0
}\quad(x>0).                                                   \tag{10}
\]

最后一个等号使用了零矩 (3)。因此

\[
\boxed{
E(x)=e^{-\gamma x}\int_0^x e^{\gamma z}H(z)\,dz>0
}\quad(x>0).                                                   \tag{11}
\]

这里没有从 H>0 直接跳到 E'>0。若需要后一个性质，可另外利用
f_b 严格递增，得到 (10) 的 H 严格递增；再由

\[
\gamma E(x)
\le H(x)(1-e^{-\gamma x})
\]

推出 \(E'(x)=H(x)-\gamma E(x)\ge e^{-\gamma x}H(x)>0\)。
全局验证本身只需要 (11)。

边界曲率也直接满足

\[
E''(0+)=-f_b(0)/D>0.                              \tag{12}
\]

这一符号与先前的必要域诊断一致：若一个候选根反而有 f_b(0)>0，
它在零边界右侧产生负 equity，不能满足当前定理。

### 增长与原完整 HX 解的识别

由 (7)、(10) 和 (1)，

\[
0<H(x)\le
\frac{\delta b}{D(\eta-1)}e^x+\frac{M}{D\eta},
\]

\[
\boxed{
0\le E(x)\le
b(e^x-e^{-\gamma x})+\frac Mr(1-e^{-\gamma x})
\le b e^x+\frac Mr.
}                                                            \tag{13}
\]

同样 \(0\le E'(x)\le H(x)\le C_0(1+e^x)\)，其中 C_0 有限且只依赖
本次固定参数。公式 (11) 解原 ODE、两个初值，并具有 (13) 的增长。
两个满足 E(0)=0 和 O(1+e^x) 增长的 ODE 解之差，只能是
c_1e^{\eta x}+c_2e^{-\gamma x}；η>1 排除 c_1，零边界排除 c_2。
所以这里构造的 E 就是原完整有限期限现金流的 killed resolvent，
不是一个替代的永久债务近似：

\[
E(x)=\mathbb E_x\int_0^{T_x}e^{-rt}f_b(X_t)\,dt,\qquad x>0.      \tag{14}
\]

式 (14) 亦由 Itô、(7)、(13) 和
\(\mathbb E_x[e^{-rt}e^{X_t}]=e^x e^{-\delta t}\) 得到。

反过来，对这个具有 (13) 增长的 killed 解，积分
\((e^{-\eta x}H)'=-e^{-\eta x}f_b/D\) 至无穷，给出
\(E'(0)=D^{-1}\int_0^\infty e^{-\eta y}f_b(y)\,dy\)。
因此原 smooth fit 与 (3) 等价；这一步需要增长条件，不能只从局部
初值任意选择一个带 \(e^{\eta x}\) 爆炸模态的解。

## 5. 允许控制、等待态与收益

设 \(\mathcal A_\tau\) 为以下策略集合。策略由非预知的干预时刻
\(\zeta_1,\zeta_2,\ldots\) 构成，均为满足通常条件、使 W 保持
Brownian motion 的过滤族中的停止时刻；允许与 W 独立的初始随机化。
只能在 active 时干预，也允许永不干预，或在有限次之后不再干预。

每次干预发生时：

1. 当场支付同一个固定成本 K；
2. 进入强制长度 τ 的 waiting 状态，该阶段无运行收益、无控制；
3. 在释放时刻 \(\rho_n=\zeta_n+\tau\) 从同一个 log-gap a>0
   重新激活，继续相同的 \(\mathcal L\) 与 f_b。

active 状态在两次干预之间没有零点吸收约束，允许经过 x≤0。
这使得最优性真正比较“继续等待”和“立即干预”。但债务函数 d_b
仍按第 2 节冻结，不能以当前策略取代 d_b 定义里的 T_x。

由于

\[
\zeta_1\ge0,\qquad
\zeta_{n+1}\ge\zeta_n+\tau,\qquad
\rho_n\ge n\tau,                                  \tag{15}
\]

任意有限时间只有有限次干预，不能出现 Zeno 聚集。无需额外假设
每个 episode 都会 hit：当 ν>0，永远不 hit 的正概率事件完全允许。

给定固定 K，active 初态 x 的收益定义为

\[
J_\vartheta(x)=\mathbb E_x\!\left[
\int_0^\infty e^{-rt}\mathbf 1_{\mathrm{active}}f_b(X_t)\,dt
-K\sum_{n\ge1:\zeta_n<\infty}e^{-r\zeta_n}
\right],\qquad\vartheta\in\mathcal A_\tau.          \tag{16}
\]

下面取

\[
s=e^{-r\tau}\in(0,1),\qquad
\boxed{K=sE(a)>0}.                                \tag{17}
\]

先由固定的模型计算一次 K，然后在 (16) 的所有竞争策略之间固定它。
K 不是在每个干预点按当前状态重新计算的函数。

## 6. 定理

在第 1–2 节假设及第 5 节控制类下，定义

\[
\mathcal V(x)=
\begin{cases}
E(x),&x>0,\\
0,&x\le0,
\end{cases}
\qquad
\mathcal W(u)=e^{-ru}E(a),\quad0\le u\le\tau,       \tag{18}
\]

其中 u 为等待**剩余时间**，入等待时成本已支付。则

\[
\boxed{\mathcal V(x)=\sup_{\vartheta\in\mathcal A_\tau}J_\vartheta(x)}
\quad\text{对每个 }x\in\mathbb R.                  \tag{19}
\]

处于等待阶段、剩余时间 u 的最优续值为 \(\mathcal W(u)\)。
一个达到 (19) 的策略是：若初态 x≤0，立即干预；每次从 x>0 激活后，
在首次到达 0 时干预；强制等待 τ；再从 a 激活并重复。若首达时刻
为无穷，该 episode 永久保持 active。没有主张最优策略的唯一性。

### 6.1 QVI 与等待匹配

由 (8)、(6) 可知 x≤0 时 f_b(x)<0。由 (11)，
\(\mathcal V\ge0\)，且 x>0 时严格大于零。于是

\[
\max\left\{
\mathcal L\mathcal V-r\mathcal V+f_b,\quad
-K+s\mathcal V(a)-\mathcal V
\right\}=0.                                       \tag{20}
\]

具体地，x>0 的第一项为零、第二项为 −E(x)<0；x<0 的第一项为
f_b(x)<0、第二项为零。\(\mathcal V\) 在零点 C1、两侧 C2，二阶
导数可以有跳跃。式 (20) 在两开区间为经典方程；零点按相接/黏性意义
理解。下面的验证使用 C1 的广义 Itô，不要求凭空给 \(\mathcal V''(0)\)
指定一个同时等于两侧的数。

在等待期 du/dt=−1，故

\[
(-\partial_u-r)\mathcal W=0,\qquad
\mathcal W(0)=\mathcal V(a),\qquad
-K+\mathcal W(\tau)=0.                             \tag{21}
\]

正号是等待剩余续值，不应再次扣除已经支付的 K。若用 elapsed age
\(\xi\)，等价表达是 \(\mathcal W=e^{-r(\tau-\xi)}E(a)\)。

### 6.2 所有允许策略的收益都可积

每个 active episode 从 y 开始，用强 Markov 性并丢掉“本 episode
还未干预”的指示，可得其期望折现 exp-state 积分至多 e^y/δ。
初始 episode 用 y=x，后续 episode 用 y=a，并乘释放时刻折现。
由 (15)，

\[
\mathbb E_x\int_0^\infty
e^{-rt}\mathbf 1_{\mathrm{active}}e^{X_t}\,dt
\le\frac{e^x}{\delta}
+\frac{e^a}{\delta}\sum_{n\ge1}e^{-rn\tau}
=\frac{e^x}{\delta}
+\frac{e^a}{\delta}\frac{s}{1-s}.                  \tag{22}
\]

因此 (7) 的绝对运行收益积分有限。成本则有逐路径界

\[
K\sum_{n\ge1}e^{-r\zeta_n}\le\frac K{1-s}.          \tag{23}
\]

所以 (16) 对整个控制类都良定义、有限，不需要事后剔除收益发散策略。

### 6.3 显式的终端项消失条件已由模型推出

对任意确定 T>0，强 Markov 性给出

\[
\begin{aligned}
\mathbb E_x[e^{-rT}e^{X_T}\mathbf1_{\mathrm{active}}]
&\le e^x e^{-\delta T}
+e^a\mathbb E\sum_{n:\rho_n\le T}
e^{-r\rho_n}e^{-\delta(T-\rho_n)}\\
&\le e^x e^{-\delta T}
+e^a\lfloor T/\tau\rfloor e^{-\min(r,\delta)T}.       \tag{24}
\end{aligned}
\]

第一行逐个释放 episode 比较未再次干预的事件与自由扩散；第二行只用
释放次数至多 \(\lfloor T/\tau\rfloor\) 和
\(r\rho+\delta(T-\rho)\ge\min(r,\delta)T\)。

令 \(Z_T\) 在 active 时等于 \(\mathcal V(X_T)\)，在 waiting 时等于
\(\mathcal W(u_T)\)。由 (13)、\(0\le\mathcal W\le E(a)\)，

\[
\begin{aligned}
0\le\mathbb E_x[e^{-rT}Z_T]
\le\;&b\left[e^x e^{-\delta T}
+e^a\lfloor T/\tau\rfloor e^{-\min(r,\delta)T}\right]\\
&+\left(\frac Mr+E(a)\right)e^{-rT}
\longrightarrow0.                                \tag{25}
\end{aligned}
\]

这个界对同一初态和固定参数下的所有允许策略统一成立。它明确用到
r>0、δ>0 和 τ>0；不是仅写一句“假设 transversality”。

### 6.4 验证与一个非负策略损失恒等式

\(\mathcal V\) 的一阶导数在零点连续，所以广义 Itô 公式没有零点
local-time 项。active 状态的 \(\mathcal V'\) 有 O(1+e^x) 增长；
任意有限时间的 episode 数有确定上界，每个自由 log diffusion 的
指数二阶矩有限。因此有限时域内的随机积分是可积零均值 martingale。
等价地，可先停止在有限状态区间，再用这些矩界去掉局部化。

定义

\[
g(x)=
\begin{cases}
0,&x>0,\\
f_b(x),&x<0.
\end{cases}
\]

active 非退化扩散在单点 0 的 Lebesgue 占用时间为零，g(0) 的选择
不影响时间积分。每次干预的“续值跳跃减成本”为

\[
\mathcal W(\tau)-\mathcal V(X_{\zeta_n-})-K
=-\mathcal V(X_{\zeta_n-})\le0.
\]

等待期折现 \(\mathcal W\) 不变，释放处 (21) 保证值连续。于是，对
包含至 T 干预成本、使用事件之后阶段状态的有限时域收益 \(J^T_\vartheta\)，

\[
\begin{aligned}
J^T_\vartheta(x)+\mathbb E_x[e^{-rT}Z_T]
=\mathcal V(x)
&+\mathbb E_x\int_0^T e^{-rt}\mathbf1_{\mathrm{active}}g(X_t)\,dt\\
&-\mathbb E_x\sum_{\zeta_n\le T}
e^{-r\zeta_n}\mathcal V(X_{\zeta_n-}).
\end{aligned}                                                     \tag{26}
\]

初态立即干预按 \(\zeta_1=0\) 同样计入。使用 (22)–(25) 和非负项的
单调收敛，令 T→∞，得到更明确的验证式

\[
\boxed{
\begin{aligned}
\mathcal V(x)-J_\vartheta(x)
={}&
\mathbb E_x\int_0^\infty
e^{-rt}\mathbf1_{\mathrm{active},\,X_t<0}
[-f_b(X_t)]\,dt\\
&+\mathbb E_x\sum_{\zeta_n<\infty}
e^{-r\zeta_n}\mathcal V(X_{\zeta_n-})
\ge0.
\end{aligned}
}                                                               \tag{27}
\]

等式也证明右边两个非负损失的期望有限。它分别量化负 margin 继续
运行的损失，以及在正值状态提前干预的损失。

定理的阈值策略只在正 margin 内 active，并在零值状态干预，所以
(27) 两项均为零。它由 (15) 合法，无 Zeno。故达到
\(J_{\vartheta_*}(x)=\mathcal V(x)\)，证明 (19)。初态若已在 waiting，
没有可选控制，先折现至释放即可得到 \(\mathcal W(u)\)。

## 7. 与固定阈值 renewal 恒等式、成本导数的关系

令

\[
H_r(x)=e^{-\gamma x},\qquad
\varrho=1-sH_r(a)>0.
\]

对 x≥0、原固定零阈值策略，以及任意外部常数成本 \(\widetilde K\)，
强 Markov 性给出既有恒等式

\[
U^{\widetilde K}(x)
=E(x)+H_r(x)\frac{sE(a)-\widetilde K}{\varrho},
\qquad
N_r(x)=\frac{H_r(x)}{\varrho}.                       \tag{28}
\]

其中 N 是同一过程的折现累计干预数；初态 x=0 包含当场的一次干预。
固定 b、f_b、a、τ、r 与这条策略，有

\[
\left.\partial_{\widetilde K}U^{\widetilde K}(x)\right|_{\rm fixed\ policy}
=-N_r(x).                                          \tag{29}
\]

原边界上的 smooth fit 满足

\[
(U^{\widetilde K})'(0)
=-\gamma\frac{sE(a)-\widetilde K}{\varrho}.
\]

因此只在 \(\widetilde K=sE(a)\) 时保留原 smooth fit，且 U=E。
本文增加的是：在第 2 节的明确参数域内，这个匹配点不仅代数上成立，
而且是固定成本控制问题对所有允许策略的最优值。

三个导数问题应区分：

| 所求导数 | 本文支持的结论 |
|---|---|
| 固定原策略与固定 f_b，对外部成本求偏导 | 严格式 (29) |
| 同一固定 f_b 问题下，改变外部成本并重解最优控制 | 需要最优值可微性或 envelope 条件；本文没有将 (29) 自动升级为此总导数 |
| 沿金融参数或 b 的匹配成本族改变模型 | b、债务价格、f_b、E、K 等路径都可能改变，必须保留相应导数；不能只写 −N |

例如 a、τ 固定，而金融参数 θ 同时改变 r、b 和 f_b 时，

\[
\frac{dK}{d\theta}
=s\frac{dE(a)}{d\theta}-\tau sE(a)\frac{dr}{d\theta};
\]

这里 \(dE/d\theta\) 包含原现金流和边界的变化。若 a 是固定物理
reset V 的映射而不是固定 log-gap，还要加入 a 的导数。这些路径已由
价敏实现分别定义；当前证明不赋予它们外部成本偏导的简化语义。

## 8. 与已经保留的七组 admissibility 结果的对应

本节只转录已冻结
`hx_admissibility_diagnostic_results.json` 的记录，不运行新的模型或
重新选择样本。该文件 SHA256：

`b9990e898dfc15762c887e983ae40e68583e9412c61ed32ac880e392cb8a4ec7`。

各组共有 r=.08、δ=.02、σ=.23、C=6.39、P=61.68、α=.6、π=.27。
下表 \(\Delta_R=\min(p,c/q)-R\)；显示值经过舍入。

| m | liquidity ℓ | b | f_b(0) | Δ_R | 与当前定理的关系 |
|---:|---:|---:|---:|---:|---|
| .02 | 0 | 94.70541824 | −245.60804441 | +242.83745277 | 记录落在保守充分域 |
| .02 | .2 | 106.47407842 | +107.68713410 | −2053.15092396 | 局部反证；不满足定理 |
| .2 | .01 | 82.54886473 | −63.76712851 | +60.75340580 | 记录落在保守充分域 |
| 1 | .01 | 67.44151539 | −24.53096046 | +21.21509077 | 记录落在保守充分域 |
| 2 | .02 | 62.84612956 | −15.39393854 | +11.98616113 | 记录落在保守充分域 |
| 10 | 0 | 44.55725253 | −7.26811980 | +3.49456485 | 记录落在保守充分域 |
| 10 | .2 | 70.76498464 | −5.17150123 | −1.96375622 | 本充分定理不覆盖，仍全局未判定 |

因此已有的五组充分域记录获得了一个明确的**实数模型条件式全局验证**；
这不把有限精度记录提升成区间算术证明。原五/一/一分类不变，原失败
与未判定行全部保留。

m=.02、ℓ=.2 的失败行有

\[
R=3194.2223525294776>p=3084,\quad
f_b(0)=107.68713409783095,
\]

\[
E''(0+)=-4071.3472248707353.
\]

它在充分小的正 x 上 E(x)<0，不能用当前匹配构造赋予非负停止值；
若 reset a 选在该负值区间，匹配 K 甚至为负。这里没有声称该行在
所有 a 都为负，也没有证明该金融参数下替代的最优停止结构是什么。

m=10、ℓ=.2 虽有负边界现金流，但 \(R>c/q\)，本证明中的债务
单调现金流论证失去充分条件。它可能仍有适当的非负值与最优结构；
当前定理不作判定。

## 9. 已闭合的范围与未继承的结论

本证明闭合的局部模型链为：

**完整有限债务期限 HX 现金流 → 固定原 b 的 killed equity →
同一半线扩散的正延迟 reset → 匹配 K 下的全局控制值与折现事件数。**

其新增内容是正性、停止侧、等待态、允许控制类、可积性、显式
transversality 与全策略验证的完整条件。它没有改变上一版已执行的
scalar/time/semantics 资格，也没有新增一项数值成功计数。

仍不由该定理推出的事项包括：

- 债务随竞争干预策略自洽重定价后的金融均衡最优性；
- 任意外部 K、τ=0、δ=0、时变系数或任意回收域的同一结论；
- 移动双吸收壁、反射上壁或反馈改变 drift 后仍能原样使用该值函数；
- 将 equity 与事件数称为彼此独立的恢复力/恐慌力，或把事件数当作
  vanilla put；
- 全网络训练收敛、权重编辑取代全部训练、任务质量或时间优势。

如果以 E 或 N 的梯度修改实际 drift，实际 generator 已经改变；
若改变 f_b、边界、reset 或等待规则，必须重新建立相应控制合同和
验证。本文的正向结论是一个完整且可审计的同生成元固定参数子类，
不是把这些不同模型的资格相加。
