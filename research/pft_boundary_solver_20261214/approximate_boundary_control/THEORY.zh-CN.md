# 近似 backward 势到实际参数控制路径的误差

2026-12-14。独立补充；不修改已冻结的 finite_boundary_control、uniformization、interval 或 native 源。本补充处理有限状态参数编辑 CTMC，不把神经元电位状态自动等同参数状态，不提供一般 LLM 的高效求解结论。

## 1. 已有基础与本补充的范围

熵控制、指数变换和 Doob 变换都是已有方法。正式先例包括 [Todorov, PNAS 2009](https://doi.org/10.1073/pnas.0710743106) 及其[作者大学保存的正式排版全文](https://lazowska.cs.washington.edu/emo.pnas.pdf)，以及 [Kappen, Physical Review Letters 2005](https://doi.org/10.1103/PhysRevLett.95.200201)。[Chetrite 与 Touchette, Annales Henri Poincaré 2015](https://doi.org/10.1007/s00023-014-0375-8) 也研究广义 Doob 变换与路径测度；这里只读取其出版社摘要，不把未读取的正文当作本节公式证据。

仓库已冻结的 finite_boundary_control 给出了正终端 likelihood、精确 backward 势、有限 Cell 分解和实际可写控制族的条件。本补充独立证明：计算出来的势不精确时，什么信息足以控制**整条路径律**、终端分布和原熵控制目标。下面的有限状态证明自足，不宣称这些一般概率不等式是新的通用算法。

主结论使用一个对随时间整体缩放不敏感的量：

\[
\omega=\operatorname{osc}_i\log\frac{\widehat h(T,i)}{g(i)}
+\int_0^T\operatorname{osc}_i
 \frac{(\partial_t+A(t))\widehat h(t,i)}{\widehat h(t,i)}\,dt.
\tag{1}
\]

在下述条件下，近似势实际生成的路径律 \(\widehat Q\) 与精确最优路径律 \(Q_*\) 满足

\[
D(\widehat Q\|Q_*),\ D(Q_*\|\widehat Q)\le\omega^2/8,\qquad
\|\widehat Q-Q_*\|_{\rm TV}\le\tanh(\omega/4),
\tag{2}
\]

且原目标差恰为 \(\beta D(\widehat Q\|Q_*)\)。这是路径级结论，不只是一条边的速率误差。

## 2. 时间依赖、正性、初态和允许控制

状态集合 S 有限，时间为 \([0,T]\)，\(A(t)\) 是已知的 row-convention 参考生成元：

\[
A_{ij}(t)=q_{ij}(t)\ge0\ (i\ne j),\qquad
A_{ii}(t)=-\sum_{j\ne i}q_{ij}(t).
\]

速率可随时间变化且可测；假设

\[
\Lambda(t)=\max_i\sum_{j\ne i}q_{ij}(t),\qquad
\int_0^T\Lambda(t)\,dt<\infty. \tag{3}
\]

用非齐次 Poisson 支配即可构造无爆炸的参考路径律 P。无需不可约，也无需全部边为正。所有出现的受控速率在参考零边上仍为零。

固定 \(0<g_{\min}\le g(i)\le g_{\max}<\infty\)，令

\[
h(t,i)=E_P[g(X_T)\mid X_t=i].
\]

有限维 backward 方程 \(\partial_t h+Ah=0,\ h(T)=g\) 几乎处处成立，且 \(g_{\min}\le h\le g_{\max}\)。精确受控速率为

\[
r^*_{ij}(t)=q_{ij}(t)h(t,j)/h(t,i). \tag{4}
\]

近似势 \(\widehat h(t,i)\) 对每个 i 绝对连续，并在整个紧时间区间上正。有限状态与连续性给出真实正下界和有限上界

\[
0<m\le\widehat h(t,i)\le M<\infty. \tag{5}
\]

数值使用时不能只宣称存在 m，必须取得有效下界。定义实际候选速率

\[
\widehat r_{ij}(t)=q_{ij}(t)\widehat h(t,j)/\widehat h(t,i),\qquad
\widehat r_{ii}=-\sum_{j\ne i}\widehat r_{ij}. \tag{6}
\]

其出口速率不超过 \((M/m)\Lambda(t)\)，所以也无爆炸。两个受控过程与参考过程具有相同支持；有限路径密度都可按跳时和生存因子书写。

P、\(Q_*\)、\(\widehat Q\) 使用相同初态。可以固定 \(X_0=x_0\)，也可以保持一个给定分布 \(\rho\)。后者必须对每个初态条件化：

\[
\frac{dQ_*}{dP}=\frac{g(X_T)}{h(0,X_0)}. \tag{7}
\]

使用一个全局归一化常数会改变初态分布，不是这里的问题。若实际控制还受共享参数、稀疏编辑、幅度、owner 写入等限制，(6) 必须属于该允许集合；保留边支持本身不保证可实现。

## 3. 不精确势的精确路径 likelihood

令

\[
R(t,i)=\frac{\partial_t\widehat h(t,i)+(A(t)\widehat h(t))_i}
                   {\widehat h(t,i)}. \tag{8}
\]

在 (3)–(5) 下，\(\max_i|R(t,i)|\) 可积：各分量的导数可积，分母至少 m，生成元项由可积出口速率控制。

**命题 1。** 对几乎所有有限跳路径，

\[
\boxed{\displaystyle
\log\frac{d\widehat Q}{dP}
=\log\frac{\widehat h(T,X_T)}{\widehat h(0,X_0)}
-\int_0^T R(t,X_t)\,dt.}
\tag{9}
\]

**证明。** 记过程跳时为 \(\tau_\ell\)。相同初态因子相消，跳路径密度之比为

\[
\sum_\ell\log\frac{\widehat r_{X_{\tau_\ell-},X_{\tau_\ell}}
                            (\tau_\ell)}
                           {q_{X_{\tau_\ell-},X_{\tau_\ell}}
                            (\tau_\ell)}
-\int_0^T(\widehat r^{\rm out}_{X_t}-q^{\rm out}_{X_t})\,dt.
\]

第一项的每个对数是
\(\log\widehat h(\tau_\ell,X_{\tau_\ell})
-\log\widehat h(\tau_\ell,X_{\tau_\ell-})\)。
沿分段常值状态路径对 \(\log\widehat h\) 作链式展开，跳和等于

\[
\log\widehat h(T,X_T)-\log\widehat h(0,X_0)
-\int_0^T\frac{\partial_t\widehat h(t,X_t)}
                         {\widehat h(t,X_t)}\,dt.
\]

又有

\[
\widehat r_i^{\rm out}-q_i^{\rm out}
=\sum_{j\ne i}q_{ij}\left(\frac{\widehat h_j}{\widehat h_i}-1\right)
=\frac{(A\widehat h)_i}{\widehat h_i}.
\]

相加即得 (9)。有限可积速率使固定时间点发生跳跃的概率为零，故可测时间系数和几乎处处导数不会引入额外点质量。□

式 (9) 说明：一般近似势产生的是带有**路径积分残差**的倾斜，并非只按近似终端值倾斜。把非零 R 丢弃会改变路径律。

## 4. 归一化消去未知初始势误差

定义终端 log 误差与路径量

\[
e_T(i)=\log\frac{\widehat h(T,i)}{g(i)},\qquad
Y=e_T(X_T)-\int_0^T R(t,X_t)\,dt.
\]

由 (7)、(9)，条件于 \(X_0=x\)，

\[
\log\frac{d\widehat Q^x}{dQ_*^x}=Y-c_x,\qquad
c_x=\log\frac{\widehat h(0,x)}{h(0,x)}.
\tag{10}
\]

因为左侧是两个概率律的密度，

\[
c_x=\log E_{Q_*^x}e^Y. \tag{11}
\]

这一步消掉了单独估计初始 h 误差的需要；它并不允许随意更改初态分布。Y 的所有可能值位于

\[
\left[\min_i e_T(i)-\int_0^T\max_iR(t,i)\,dt,\quad
      \max_i e_T(i)-\int_0^T\min_iR(t,i)\,dt\right],
\]

该区间宽度恰为 (1) 的 \(\omega\)。不同初态可以用更小的可达集合缩紧，但使用整个 S 始终是有效上界。

## 5. 有界 log 振幅给双向 KL、TV 和目标差

**引理。** 任意概率律 \(\mu\) 和范围宽度不超过 \(\omega\) 的实随机变量 Y，令 \(d\nu/d\mu=e^Y/E_\mu e^Y\)。则

\[
D(\nu\|\mu),D(\mu\|\nu)\le\min(\omega,\omega^2/8),\qquad
\|\nu-\mu\|_{\rm TV}\le\tanh(\omega/4).
\tag{12}
\]

**KL 证明。** 令 \(F(s)=\log E_\mu e^{sY}\)。有
\(F''(s)=\operatorname{Var}_{\mu_s}Y\le\omega^2/4\)。
最后一个方差界可由 \(E(Y-a)(b-Y)\ge0\) 推出
\(\operatorname{Var}Y\le(EY-a)(b-EY)\le(b-a)^2/4\)。
因此

\[
D(\nu\|\mu)=F'(1)-F(1)=\int_0^1sF''(s)\,ds\le\omega^2/8,
\]

\[
D(\mu\|\nu)=F(1)-F'(0)=\int_0^1(1-s)F''(s)\,ds\le\omega^2/8.
\]

归一化常数的对数位于 Y 的上下界之间，故归一化 log 密度绝对值不超过 \(\omega\)，给出较粗的线性界。这里 \(F(0)=0\)。

**TV 证明。** 设归一化密度 z 的上下界为 \(a,b\)，则
\(a\le1\le b,\ b/a\le e^\omega\)。函数 \((z-1)_+\) 的区间弦界给出

\[
E_\mu(z-1)_+\le\frac{(b-1)(1-a)}{b-a}.
\]

固定 \(\kappa=b/a\)，右侧在 \(a=1/\sqrt\kappa\) 最大，最大值为
\((\sqrt\kappa-1)/(\sqrt\kappa+1)\le\tanh(\omega/4)\)。
常数密度的情形为零。这里 TV 采用 \(\sup_E|\nu(E)-\mu(E)|=\frac12\|\nu-\mu\|_1\)。□

将引理用于 (10)–(11)，逐初态得到 (2)。相同初态混合时，KL 是条件 KL 的 \(\rho\) 平均，TV 不超过条件 TV 的平均，所以同一 \(\omega\) 仍适用。

令 \(\Phi=-\beta\log g\) 并保持原目标

\[
\mathcal J(Q)=E_Q\Phi(X_T)+\beta D(Q\|P).
\]

相同初态下逐项代入 (7) 可得

\[
\mathcal J(\widehat Q)-\inf_Q\mathcal J(Q)
=\beta D(\widehat Q\|Q_*)
\le\beta\min(\omega,\omega^2/8). \tag{13}
\]

若另有受限允许集合 \(\mathcal C\) 且 \(\widehat Q\in\mathcal C\)，则

\[
0\le\mathcal J(\widehat Q)-\inf_{Q\in\mathcal C}\mathcal J(Q)
\le\beta D(\widehat Q\|Q_*).
\]

这是对受限最优值的上界；一般不等于该 KL。若候选不可写入，则没有实际可行候选的目标差结论。

对任何范围为 \([a,b]\) 的路径函数 F，

\[
|E_{\widehat Q}F-E_{Q_*}F|
\le(b-a)\tanh(\omega/4). \tag{14}
\]

终端事件和有界终端损失也适用，终端 KL 不超过路径 KL。对无界连续参数误差，不可省略另需的矩或范数条件；当前有限参数集合的直径可以显式代入。

## 6. 从有效数值界进入 \(\omega\)

若已知 \(|e_T(i)|\le a_T\)、\(|R(t,i)|\le a_R(t)\)，则

\[
\omega\le2\left(a_T+\int_0^T a_R(t)\,dt\right)=2a,
\]

所以双向 KL \(\le a^2/2\)、TV \(\le\tanh(a/2)\)、目标差 \(\le\beta a^2/2\)。实际最好分别包围 R 的最大与最小，避免把整体缩放误差算成路径误差。

一个更贴近计算输出的条件是已取得

\[
|\widehat h(T,i)-g(i)|\le\delta_T<g_{\min},\qquad
|(\partial_t+A)\widehat h(t,i)|\le d(t),\qquad
\widehat h(t,i)\ge m(t)>0.
\]

则

\[
\operatorname{osc}e_T\le
\log\frac{g_{\min}+\delta_T}{g_{\min}-\delta_T},\qquad
\operatorname{osc}R(t)\le2d(t)/m(t). \tag{15}
\]

所有不等式要针对整个时间区间与所有需要的状态；有限点的高精度一致不是这些全域上界。

正下界也可由真实生成元下的加性 residual 得到。记
\(e=\widehat h-h\)、\(d_{\rm vec}=(\partial_t+A)\widehat h\)，参考转移算子为 \(P(t,s)\)。Duhamel 恒等式为

\[
e(t)=P(t,T)e(T)-\int_t^T P(t,s)d_{\rm vec}(s)\,ds.
\]

由于 Markov 算子在无穷范数下收缩，

\[
\|e(t)\|_\infty\le\delta_T+\int_t^T d(s)\,ds=:\delta(t). \tag{16}
\]

若 \(\delta(t)<g_{\min}\)，则可取 \(m(t)=g_{\min}-\delta(t)\)。这是确定性的全时间误差界，不要求蒙特卡洛估计。

如果 residual 实际用近似生成元 \(\widetilde A\) 算出，真 residual 还包含
\((A-\widetilde A)\widehat h\)。需要一个完整算子或逐边有效误差界；一个方向的 JVP 误差不会自动给出它。两生成元行和都为零时，可先减去任意状态常数再界定这一项，从而利用势的状态振幅缩紧。

## 7. 共同缩放 gauge：大 residual 不一定意味着错控制

对任何正、绝对连续的标量函数 c(t)，置
\(\widetilde h=c(t)\widehat h\)。它产生完全相同的速率，因为比值中的 c 相消；但

\[
\widetilde R(t,i)=R(t,i)+c'(t)/c(t),\qquad
\widetilde e_T(i)=e_T(i)+\log c(T).
\]

两者的状态振幅均不变，所以 \(\omega\) 不变。路径公式中端点缩放与积分 \(\log c(T)-\log c(0)\) 恰好相消。

例如 g=1、h=1 而 \(\widehat h(t,i)=(1+t)^{16}\) 对所有 i 相同。实际控制严格等于参考控制，KL、TV、目标差全为零；终端 log 误差为 \(16\log2\)，未取振幅的 residual 积分也为 \(16\log2\)。由此得到的粗绝对值界会很差，但不能把大 absolute residual 当成控制错误的必要条件。

## 8. 真正全时间的势值逼近也足够

不能把“只在几个点检查势”与“整个时间和状态域都有势值误差界”混为一谈。后者即使没有小 derivative residual，也能控制路径律。

设
\[
e(t,i)=\log(\widehat h(t,i)/h(t,i)),\qquad
\delta_e(t)\ge\operatorname{osc}_i e(t,i).
\]

则原支持上每条边满足

\[
\left|\log\frac{\widehat r_{ij}}{r^*_{ij}}\right|
=|e(t,j)-e(t,i)|\le\delta_e(t). \tag{17}
\]

对相同初态且相同边支持的非爆炸跳过程，路径密度公式取期望，并用跳计数的 compensator，得到

\[
D(\widehat Q\|Q_*)
=E_{\widehat Q}\int_0^T
 \sum_{j\ne X_t}
 \left[\widehat r_{X_tj}\log\frac{\widehat r_{X_tj}}{r^*_{X_tj}}
       -\widehat r_{X_tj}+r^*_{X_tj}\right]dt.
\tag{18}
\]

这里的可积性由正有限比值和 (3) 保证；更一般使用时应显式检查右侧可积。令 \(u=e^s=\widehat r/r^*\)，则

\[
u\log u-u+1=e^s(s-1)+1
=\int_0^s v e^v\,dv
\le\tfrac12 e^{\delta_e}\delta_e^2
\quad (|s|\le\delta_e).
\]

因此

\[
D(\widehat Q\|Q_*)\le
\frac12\int_0^T\Lambda_*(t)e^{\delta_e(t)}\delta_e(t)^2dt,\qquad
\Lambda_*(t)\le\frac{g_{\max}}{g_{\min}}\Lambda(t).
\tag{19}
\]

右侧记为 B，则目标差 \(\le\beta B\)，TV \(\le\sqrt{B/2}\) 并截到 1。后一 TV 界可以直接由二分事件的 log-sum 不等式及 Bernoulli KL 二阶导数 \(\ge4\) 证明：\(D\ge2\,{\rm TV}^2\)，无需把它作为未经证明的工具。

若全时间绝对势误差 \(\|\widehat h(t)-h(t)\|_\infty\le\delta_h(t)<g_{\min}\)，可取

\[
\delta_e(t)=\log\frac{g_{\min}+\delta_h(t)}
                           {g_{\min}-\delta_h(t)}. \tag{20}
\]

例如 \(\widehat h=(1,1+a\sin(\nu t))\)、h=1、\(0<a<1/2\)，其导数可随 \(\nu\) 很大，但 (19) 仍只依赖 a 和跳率预算。不能据此声称 residual 路线是所有有效路径误差界的必要条件。

## 9. 有限 snapshots 可以全部正确，路径仍明显错误

采用两状态吸收参考链 \(q_{01}=1,q_{10}=0\)，\(X_0=0,T=1,g=1\)，所以精确 h=1、\(Q_*=P\)。定义

\[
b(t)=210t^2(1-t)^2(2t-1)^2,\qquad
\widehat h(t,0)=1,\quad\widehat h(t,1)=1+b(t). \tag{21}
\]

在三个 snapshots \(t=0,1/2,1\)，两分量与精确 h 完全相同，且候选速率也等于参考速率。整个区间内仍严格正。

置 \(u=t(1-t)\in[0,1/4]\)，则 \(b=210u^2(1-4u)\)，最大值在 \(u=1/6\) 为 \(35/18\)，所以 \(\widehat h\in[1,53/18]\)。直接积分多项式得

\[
\int_0^1 b(t)\,dt=1.
\]

候选吸收速率为 \(1+b(t)\)。因而“整个区间没有跳跃”事件的概率分别是

\[
P(N_T=0)=e^{-1},\qquad
\widehat Q(N_T=0)=e^{-2},
\]

从而

\[
\|\widehat Q-P\|_{\rm TV}\ge e^{-1}-e^{-2}>0.23. \tag{22}
\]

这不是数值偶然。对任意有限观测时刻，可以在两相邻时刻之间放入正光滑 bump，保持所有观测点值不变，同时改变积分危险率。点样本不能排除它。

本例还能完整核对 (9)。令 \(B(t)=\int_0^t b(s)ds\)。一条在 \(\tau\) 吸收的路径，其 log 密度比既是
\(\log(1+b(\tau))-B(\tau)\)，也是端点减 residual 积分；不吸收的路径为 \(-1\)。这里 \(R_0=b,\ R_1=b'/(1+b)\)。全过程最多一个跳，不需要用离散时间样本冒充连续路径。

## 10. 按时间刷新势时，不能遗漏 refresh 跳项

真实实现可能每隔一段时间替换近似势。若 \(\widehat h\) 仅分段绝对连续，在确定性时刻 \(s_1,\dots,s_m\) 改值，记

\[
J_k(i)=\log\widehat h(s_k+,i)-\log\widehat h(s_k-,i).
\]

固定刷新时刻发生 CTMC 状态跳的概率为零。沿路径的分段链式法则给出

\[
\log\frac{d\widehat Q}{dP}
=\log\frac{\widehat h(T,X_T)}{\widehat h(0,X_0)}
-\int_0^T R(t,X_t)dt-\sum_kJ_k(X_{s_k}). \tag{23}
\]

因此 (1) 应增加 \(\sum_k\operatorname{osc}J_k\)。单纯标记 epoch 没有消掉这项。若刷新只是全局标量缩放，则该项的振幅为零，且实际速率不变。

一个精确反例：沿用吸收参考链，在 \(t<1/2\) 用 \((1,2)\)，在 \(t\ge1/2\) 用 \((2,1)\)。实际速率分别为 2、1/2。无跳路径的直接 log 密度比为 \(-1/4\)。只用端点和分段 residual 得到 \(\log2-1/4\)，遗漏了刷新状态 0 的 \(J=\log2\)，相差一个密度因子 2。

本节只处理预先确定的有限刷新时刻。自适应/随机刷新、刷新恰与状态事件同刻、或每条边使用不同版本时，需要按实际可预测强度定义控制；不能直接套用这条确定时刻公式。

## 11. stale snapshot、不同 owner 和实际允许的控制族

共同时间标签、相同 epoch 或不同 epoch 的存在本身，都不证明消息对应当前真实状态，也不证明每条边使用同一个势函数。两个状态的双向参考边都为 1 时，若正向用势 \((1,2)\) 得到速率 2，而反向用另一版本 \((1,1)\) 得到速率 1，则两方向比值的乘积为 2。任何同一势生成的两个相反边必须乘积为 1；这里没有可用于 (9) 的共同势。

更一般，在双向连通图上，边 log 比值来自一个势差，当且仅当相反边互为负且每个循环的 log 比值和为零。证明是选根节点沿路径积分构造 log 势；循环条件使构造与路径无关。标签校验不能替代这些数值与状态条件。

这不等于断言异步实现永远无法量化。若实际可预测速率 \(\widetilde r(t,\text{history})\) 有相同参考支持、可积出口预算，并有**逐路径、逐边**的有效界

\[
\left|\log\frac{\widetilde r_{ij}}{r^*_{ij}}\right|\le d_{\rm edge}(t),
\]

则 (18)–(19) 仍适用，把 \(\widehat r\) 替换为 \(\widetilde r\)。例如已经证明势误差 \(\delta_e\)，再证明实际量化/执行/控制族投影相对目标速率的 log 误差不超过 \(\xi\)，可取 \(d_{\rm edge}=\delta_e+\xi\)。

这个办法不要求不一致边比值能积成势，却要求真正约束实际执行的强度。若写入删除了正边、引入参考零边、实际状态延迟没有量化，不能未经检查继续用有限 log 比值界。单纯加延迟时间也不够：CTMC 状态会跳跃，沿实际状态路径的势值不一般具有统一时间 Lipschitz 常数。

如通过控制 family 映射只能得到 \(\widetilde r\)，应将它代入目标，而不是把不可写的理想速率代入后宣称已达到收益。这里没有用不成立的“KL 三角不等式”拼接误差。

## 12. 与局部解析神经元和 Cell 因子的实际连接

假设参考参数编辑生成元确实为 \(A_0=\sum_kA_k\)，近似势的语义函数为

\[
\widehat h(t,\theta)=\sum_r c_r\prod_k\widehat u_{kr}(t,\theta_k).
\]

令各局部 residual 为
\(\zeta_{kr}=(\partial_t+A_k)\widehat u_{kr}\)。
利用 product rule 和 Kronecker 和，精确有

\[
(\partial_t+A_0)\widehat h
=\sum_r c_r\sum_k\zeta_{kr}\prod_{\ell\ne k}\widehat u_{\ell r}.
\tag{24}
\]

若真实 A 包含已知误差/耦合 E，还要加 \(E\widehat h\)。于是有效的全域局部界 \(|\zeta_{kr}|\le d_{kr}\)、\(|\widehat u_{kr}|\le M_{kr}\) 给出

\[
\|(\partial_t+A)\widehat h\|_\infty
\le\sum_r|c_r|\sum_k d_{kr}\prod_{\ell\ne k}M_{\ell r}
  +\|E\widehat h\|_\infty. \tag{25}
\]

有符号 c 的消去不会取消绝对误差，整体分母正下界仍要独立核验。将 (25) 和终端误差、正下界代入 (15)，再经 (2)、(13)，才完成“局部解析计算误差 → 参数控制目标”的条件链。

这一链要求区分三层：

1. 实数语义函数的值、时间导数和 residual 的全域误差；
2. 机器求 product/sum/ratio 的实际误差，以及计划切换造成的刷新；
3. owner 实际执行强度与可写控制参数的偏差。

此前 interval oracle 给固定输入、固定计划的矩阵作用/JVP 严格包围，并未自动证明所有 t 上的函数值/时间导数；固定方向 JVP 也不是完整算子界。若计算计划依赖 t 而在阈值处换阶，应证明其连续性或记录 (23) 的跳项。有限点 mpmath 比较、通过源码 SHA 和通过 epoch 校验，都不能替代这些数学条件。

## 13. 离散时间使用 snapshots 的另一种明确语义

如果实际系统只在网格上更新，参考核为 \(P_k\)，可以直接定义一个合法归一化核

\[
\widehat K_k(i,j)
=\frac{P_k(i,j)\widehat h_{k+1}(j)}
       {(P_k\widehat h_{k+1})(i)}.
\]

记离散 backward defect
\[
d_k(i)=\log\frac{(P_k\widehat h_{k+1})(i)}{\widehat h_k(i)}.
\]

对有限网格路径严格 telescoping 得到

\[
\log\frac{d\widehat Q}{dP}
=\log\frac{\widehat h_N(X_N)}{\widehat h_0(X_0)}
-\sum_{k=0}^{N-1}d_k(X_k).
\]

所以本补充的同一个引理可用
\(\omega=\operatorname{osc}\log(\widehat h_N/g)+\sum_k\operatorname{osc}d_k\)。
如果省略真实分母而使用 \(P_k\widehat h_{k+1}/\widehat h_k\)，其行和一般不为 1。

这是一个明确的**网格路径律**结论。它不证明由这些 snapshots 在间隔中保持某些 CTMC rates 所生成的连续路径律也正确。

## 14. 边界情形与不能省略的前提

T=0 时，保持初态的路径只有一个状态；精确控制没有作用。真实路径 KL 为零，即使 (1) 在不同初态之间给出非零的保守上界。单状态或参考零生成元同样可使所有实际速率相同；bounds 不要求在每个退化情形取等。

\(\omega=0\) 时，Y 条件于初态为常数，归一化后密度严格为 1，故两个路径律相同。它不要求 \(\widehat h=h\)，共同缩放就是反例。

g 含零、分母趋零、爆炸速率、改变初态、允许控制不匹配、参考图遗漏真实边，均不在上面结论的既定条件内；应重新定义并分析问题。这里的正软终端 likelihood 不保证以概率一得到目标答案。

本补充闭合的是一个可检查的误差传递环节：一旦真实全域势/残差、机器执行和控制族条件具备，就能给路径和目标误差。它没有证明这些界在一般大模型参数维度下能以低成本获得，也没有把输入 x 当成训练 checkpoint 的初始参数。
