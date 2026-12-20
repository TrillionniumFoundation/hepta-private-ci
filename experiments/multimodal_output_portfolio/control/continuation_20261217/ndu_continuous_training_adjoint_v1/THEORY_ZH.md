# 连续时间 NDU 与固定共享参数的训练伴随

## 0. 交付性质和前置对象

本附录是连续时间模型的静态推导：证明平滑测试函数下的局部一致性，并在明确假设存在可微经典解族时给出其参数线性化与伴随表示。没有执行 Python、数学程序、模型、求解器、测试、HIA/H 或 Git ref 修改；没有改变任何冻结源、实际 checkpoint、菜单、质量阈值或已接收结果。

前置定义与边界来自两项已冻结静态交付：

- Merton 结构原稿：Git 0f36fe87f33368619266c7379ee579bb172ce78b；独立审阅 Git 23cc1a6d581ae784446df316eeb06d09f42f5540。
- Signed NDU 主文：Git c33637aa10d99fb35adb7b242b56bbd767a9edd4。

这些对象只确定算子、局部控制结构和共同值域。本文不证明当前媒体模型已经具有所假设的连续时间动力学，也不把此前确定性有限例的结果扩大成随机全局证明。

## 1. 信息、状态、控制和参数

固定有限时间区间 [0,T]。真实 actor 可访问的公开 filtration 记为 F^pub。策略仅对该 filtration 可预测；评分 target、未公开 latent 标记或未来输出不能被加入其信息集。

本定理假设存在同一个、参数无关的状态空间及坐标：状态 X 对公开信息充分，实际控制 kernel 在其中有 Markov 表示。若原始观测不是充分 Markov 状态，需要已证明的 belief/记忆增广；仅写 X=encoder(input) 不构成充分性证明。Brownian B 是该表示下的标准 Brownian/innovation。允许不增加 actor 信息的概率空间扩充来承载噪声，但控制可访问的 sigma-field 不随扩充变大。

theta 固定时，公开策略 pi_theta 连同实际生成参数给出系数 b_theta、sigma_theta、r_theta、terminal g_theta。记 A_theta=sigma_theta sigma_theta^T。关于 theta 的变分始终在同一状态坐标、同一标记空间及固定当前 x 下进行；encoder 产生的初值变化最后单独加入。

一般最优控制的点态 sup 是另一个命题：只有已证明每个原共享 theta 的真实状态转移与反馈都嵌入同一受控 kernel/动作集合，放开为任意公开反馈才是策略类放宽。若 theta 改变 kernel 而这个嵌入未建立，连“放宽后的值是原类上界”也不能自动宣称。

## 2. 算子域和步长缩放

取共同有界区间 I=[l,u]，l≤0≤u，D=u-l。所有 continuation、jump 后继值及 terminal 均在 I。固定 alpha≥0 且 2 alpha D≤1。固定 beta、eta≥0，均不学习、不依赖控制或 theta。

\[
F_h(y)=y+h f(y),\qquad f(y)=\beta y+\eta y^3.
\]

对一步真实 kernel P_h，定义

\[
{\cal T}_h\phi(t,x)
=F_h^{-1}\!\left(
h r(t,x)+E_{t,x}[\phi(t+h,X_{t+h})]
-\alpha\operatorname{Var}_{t,x}[\phi(t+h,X_{t+h})]\right).
\]

r 是给定当前状态后的确定 rate。随机 edge reward 必须放进实际后继随机值再取方差，不能用其均值替代。所有期望和方差均条件于当前真实公开信息。

2 alpha D≤1 保证固定 law 的 CE 逐 continuation 单调。它与 F_h'(y)=1+h(beta+3 eta y²)≥1 合起来给单步单调性。为保持 I，还必须验收实际 RHS∈F_h(I)。对于所有 I 内 law 统一有效的充分 rate 区间是 beta*l+eta*l³≤r≤beta*u+eta*u³；具体节点可通过实际 RHS 获得更宽准入。本文没有裁剪超界值。

alpha 保持不随 h 缩放，所以 diffusion 的 O(h) 方差留下有限风险项；若改为 alpha*h，该风险项在极限消失。反过来用 alpha/h 一般不再得到这里的有限方程。beta 和 eta 已通过 F_h 中的 h 作时间缩放。有限强度 jump 的实际发生概率为 nu(Z)*h+o(h)，不是把一个固定一步 reset 概率原样用到任意 h。

## 3. Diffusion 的严格局部一致性

先无 jump。固定 action 或固定 policy 的真实局部 kernel 满足

\[
dX_s=b(s,X_s)\,ds+\sigma(s,X_s)\,dB_s,\quad A=\sigma\sigma^\top.
\]

假设系数有界、适当 Lipschitz/连续，物理过程已存在且不爆炸；测试函数 phi 属于 C^{1,2}，phi、梯度、Hessian、时间导数有界并具有所需局部一致连续性。对 action 家族，以下余项必须对 admissible action 一致，而不是只对每个固定 action 点态成立。

Itô 公式及条件期望给

\[
E[\phi(t+h,X_{t+h})]
=\phi+h(\partial_t\phi+b\cdot\nabla\phi+\tfrac12 A:D^2\phi)+o(h).
\]

令 Y_h=phi(t+h,X_{t+h})。其随机积分部分的条件二阶矩为 h grad(phi)^T A grad(phi)+o(h)；有界 drift 积分的平方是 O(h²)，交叉项由 Cauchy–Schwarz 为 O(h^{3/2})。于是

\[
\operatorname{Var}(Y_h)
=h\,\nabla\phi^\top A\nabla\phi+o(h).
\]

这里只需要、也只声称 o(h) 一致性。没有从均值和 covariance 两个矩条件直接推出 O(h²) 局部误差；此前偏斜增量/稀有大跳反例仍有效。

令右侧 z_h=phi+h B_phi+o(h)，y_h=F_h^{-1}(z_h)。由逆 Lipschitz≤1，
|y_h-phi|≤|z_h-F_h(phi)|=O(h)。再由精确恒等式 y_h+h f(y_h)=z_h，

\[
\frac{y_h-\phi}{h}\longrightarrow B_\phi-f(\phi).
\]

因此

\[
\frac{{\cal T}_h\phi-\phi}{h}\to
\partial_t\phi+r+b\cdot\nabla\phi
+\tfrac12 A:D^2\phi
-\alpha\nabla\phi^\top A\nabla\phi-\beta\phi-\eta\phi^3. \tag{1}
\]

在 action-uniform 余项、共同域及固定 F_h 下，sup 可以通过这个局部极限；得到形式 HJB 一致性残差

\[
\partial_tV+\sup_a
\{r^a+b^a\cdot\nabla V+\tfrac12 A^a:D^2V
-\alpha\nabla V^\top A^a\nabla V\}
-\beta V-\eta V^3=0. \tag{2}
\]

(2) 不是存在、唯一性、动态规划可拼接性或数值收敛定理。它也不允许对离散完成掩码求连续 Hessian：离散模式必须保留为 mode，连续导数仅对相应连续坐标取值。

## 4. 固定 policy 的参数线性化

以下不对 sup 求导，不使用最优控制 envelope。固定基点 theta，省略下标。假设一个邻域中有满足真实 terminal/边界条件的有界经典解族 V_theta，且沿指定方向的差商在足以交换 PDE 中各项的拓扑中收敛。记

\[
W=\delta V,\quad v=\nabla V,\quad H=D^2V,\quad
M=H-2\alpha vv^\top,
\]
\[
c=\beta+3\eta V^2,\qquad
\widetilde b=b-2\alpha A\nabla V.
\]

若直接参数化 sigma，delta A=(delta sigma)sigma^T+sigma(delta sigma)^T；不将任意不保持 covariance 可行性的矩阵变化冒充真实参数方向。

对固定 policy PDE 逐项微分：

\[
\partial_t W+\widetilde b\cdot\nabla W
+\tfrac12 A:D^2W-cW+s_\delta=0,\quad
W(T,x)=\delta g(x), \tag{3}
\]

\[
s_\delta
=\delta r+\delta b\cdot\nabla V
+\tfrac12\delta A:(D^2V-2\alpha vv^\top). \tag{4}
\]

因为 delta(v^T A v)=2 grad(W)^T A v+v^T(delta A)v，所以风险调整 drift 的系数是 -2 alpha，discount 是 beta+3 eta V²。没有缺失一阶的 delta sigma 项，它已通过 delta A 进入 (4)。

delta b、delta sigma、delta r、delta g 均包括同一 theta 对 policy、generator、decoder 等的真实影响，当前 x 固定。不能再额外把状态路径敏感度重复计入同一个 source。若解族尚未证明可微，(3)–(4) 给出候选线性敏感度方程；本文并未由其可解性倒推原非线性解族必可微。

## 5. Girsanov、Feynman–Kac 与风险占用

基准物理测度为 P，定义可预测

\[
\zeta_s=-2\alpha\sigma(s,X_s)^\top\nabla V(s,X_s).
\]

sigma 和 grad(V) 的界给 |zeta|≤K_zeta；有限 T 下 E exp((1/2)∫|zeta|² ds)≤exp(K_zeta²T/2)<∞。密度

\[
L_s=\exp\!\left(\int_t^s\zeta_q\cdot dB_q
-\tfrac12\int_t^s|\zeta_q|^2dq\right)
\]

是真正的均值为 1 的 martingale。定义 dQ=L_T dP。连续情形 L_T>0，Q 与 P 等价。Q 下 B^Q=B-∫zeta ds 是 Brownian，

\[
dX_s=\widetilde b(s,X_s)\,ds+\sigma(s,X_s)\,dB_s^Q.
\]

不需要 A 可逆：所需 drift 改变量恰在 sigma 的像中。Q 是分析测度，不是新的可实施 actor、没有改变实际提交的输出 law，也不是把 Q 当作质量约束的原评估分布。

令 D_{t,s}=exp(-∫_t^s c(q,X_q)dq)。在 (3) 有界经典解及所列可积条件下，Itô 作用于 D_{t,s}W(s,X_s)，其 drift 为 -D_{t,s}s_delta。停时局部化后由有界性取极限，得

\[
W(t,x)=E^Q_{t,x}\left[
D_{t,T}\delta g(X_T)
+\int_t^T D_{t,s}s_\delta(s,X_s)\,ds\right]. \tag{5}
\]

同一证明给有界经典解范围内的线性方程唯一性：零 source、零 terminal 的差解为零。这不是原非线性 PDE 的存在/唯一性证明。

定义正测度

\[
\mu_s(B)=E^Q_{t,x}[D_{t,s}1_{\{X_s\in B\}}],
\quad \rho(ds,dy)=ds\,\mu_s(dy).
\]

因 c≥0，mu_s 总质量≤1，rho 总质量≤T-t。参数梯度是 ∫delta g dmu_T+∫s_delta d rho。也可在 P 下写 E^P[L_s D_{t,s}(...)]；不能忘记这两个不同权重。

它们是线性化方程的伴随占用：对足够光滑测试函数 psi，

\[
\frac d{ds}\int\psi\,d\mu_s
=\int\left(\widetilde b\cdot\nabla\psi+\tfrac12 A:D^2\psi-c\psi\right)d\mu_s,
\quad\mu_t=\delta_x. \tag{6}
\]

(5) 表示 W，不是把非线性原值 V 宣称为一个固定 Q 下的普通期望。Q 和 c 依赖基点 V；计算一阶 VJP 时它们属于基点 adjoint，不应再额外微分一次而重复计数。

## 6. Encoder 初值及同 theta 的训练链

固定输入 z，假设初值 x0(theta)=E_theta(z) 在共同状态坐标中可微，J(theta)=V_theta(t0,x0(theta))。则

\[
\delta J=W(t_0,x_0)
+\nabla V_\theta(t_0,x_0)\cdot\delta E_\theta(z). \tag{7}
\]

第一项已经包括 theta 在未来 dynamics、policy、rate 和 terminal 上的影响；第二项仅是初始状态的链式项。不能把 (7) 解读为基础 encoder 已经训练，也不能把预编码输入的 adapter 当作已有原始声音/图像/视频 encoder 的实测。

多个训练 context 的固定权重平均可以逐 context 相加 (7)，所有项使用同一 theta 排列。quality promise 的评估 law 与其梯度应由各自原定义决定；NDU 的风险占用 Q 不替代原 32 kappa/guard 或 heldout 的物理 law。

## 7. 有限 activity jump 的一致性

固定参数无关的 mark 空间 Z。物理 jump measure N 的可预测 compensator 为 nu(t,X_{t-},dz)dt，总质量统一≤Lambda<∞，连续时间 compensator、无同时多重原子。以未补偿形式写 reset map R：

\[
dX=b\,dt+\sigma\,dB+\int_Z(R(t,X_{-},z)-X_{-})\,N(dt,dz).
\]

这里 b 是未补偿表示的连续 drift。若实际 SDE 用 compensated jump，则必须同步改变 b 和生成元，不得保留一个额外的线性补偿项重复计算。

记 Delta phi=phi(t,R(t,x,z))-phi(t,x)。生成元与条件 covariance 展开给

\[
E[Y_h]=\phi+h(\partial_t\phi+b\cdot\nabla\phi+\tfrac12 A:D^2\phi
+\int\Delta\phi\,\nu)+o(h),
\]
\[
\operatorname{Var}(Y_h)
=h\left(\nabla\phi^\top A\nabla\phi+\int(\Delta\phi)^2\nu\right)+o(h).
\]

uniform 有限强度使两次以上 jump 概率为 O(h²)；有界 phi 及时间/状态正则控制余项。A 是连续 diffusion 部分的 covariance，不含 jump 二阶矩，否则会重复加风险。

故额外的 NDU Hamiltonian 为

\[
{\cal J}[V]=\int_Z K(\Delta V)\,\nu,\quad
K(d)=d-\alpha d^2. \tag{8}
\]

随机 mark 的平方项是 E[(V(R)-V(x))²]，含 mark 内部 variance 与均值差平方；不能只保留 Var(V(R))。

## 8. Jump 线性化与 moving map

在同一固定 mark 空间上，假设 R_theta 可微且 delta R 有界，V 在全部 R 的像上可微；nu_theta 对 theta 的方向差商在有限 signed-measure total-variation 范数中收敛为 delta nu，参数微分具有统一可积支配。原子位置移动应编码在 R_theta 中；移动 Dirac 的位置一般没有这种 TV 导数，不能同时当作普通 delta nu 再加一遍 delta R。

定义

\[
\Delta V=V(t,R)-V(t,x),\qquad w=K'(\Delta V)=1-2\alpha\Delta V.
\]

直接微分 (8)：

\[
\delta{\cal J}
=\int w[W(t,R)-W(t,x)]\,\nu
+\int w\,\nabla V(t,R)\cdot\delta R\,\nu
+\int K(\Delta V)\,\delta\nu. \tag{9}
\]

因此 (3) 的线性算子新增 jump kernel tilde nu=w nu，source 新增

\[
s_{\delta,J}
=\int w\,\nabla V(t,R)\cdot\delta R\,\nu
+\int[\Delta V-\alpha(\Delta V)^2]\,\delta\nu. \tag{10}
\]

delta nu 是在固定 x、固定 mark 下的 measure 变分，不要求写成 (delta nu/nu)nu。基准零强度处的新强度方向不能用未定义的 score ratio 硬凑；(10) 仍须由合法的单侧/双侧参数路径说明。delta R 与 delta nu 的语义不能重复表示同一 post-state 分布运动。

因为 Delta V∈[-D,D]，

\[
1-2\alpha D\le w\le1+2\alpha D.
\]

严格条件 2 alpha D<1 给正下界。临界 2 alpha D=1 允许 w=0，恰对应 Delta V=D；这只是 adjoint 中该跳转的首阶权重为零。若 w<0，线性化代数仍可能有意义，但它不再是正 Markov jump kernel，不能再使用下节的正风险占用解释，也不能取绝对值或 clamp 掩盖问题。

## 9. Jump Girsanov 的严格正与零边界

w(t,X_{t-},z) 可预测。在主假设下 0≤w≤B_w 且 nu(Z)≤Lambda，zeta 统一有界。定义 stochastic exponential

\[
dL_s=L_{s-}\zeta_s\cdot dB_s
+L_{s-}\int_Z(w_s(z)-1)(N(ds,dz)-\nu_s(dz)ds),\quad L_t=1. \tag{11}
\]

有限 activity 下它等于连续 Brownian exponential 乘

\[
\exp\!\left(\int_t^s\!\int(1-w)\nu\,dq\right)
\prod_{t<q\le s,\ {\rm jump}}w_q(z_q).
\]

允许 w=0 时乘积变零。这里不用 log(0)。L 非负；对局部化停时 tau_n，Itô 的平方公式给

\[
E[L_{s\wedge\tau_n}^2]
\le1+C\int_t^sE[L_{q\wedge\tau_n}^2]dq,\quad
C=K_\zeta^2+\Lambda\max(1,B_w-1)^2.
\]

所以有不依赖 n 的 e^{C(s-t)} 二阶界，停时 martingale 一致可积，E L_s=1。这个有界有限强度论证包含零 w；不是只写一个 formal likelihood 就假定其归一化。

定义 Q=L_T P。对可预测 jump 测试 H，用 jump 时 L_s=L_{s-}w_s 及 compensator 恒等式可验证 Q 下 compensator 为 w nu。连续 martingale 的 measure-change 恒等式给 B^Q=B-∫zeta ds 为 Q-Brownian；这些陈述按 Q-a.s. 理解。在 L=0 的路径上不作逐点除 L，因为这些路径 Q 概率为零。X 在 Q 下的生成元就是 drift tilde b、diffusion A、jump w nu。

- 若 w 有正下界，L_T>0，Q 与 P 等价。
- 若允许 w=0，只保证 Q≪P；若 P 下有正概率发生被清零的 jump，就不等价。不能把这个临界情形仍写成双向等价测度。
- w=0 不要求重新归一其他 marks；tilde nu 是连续时间强度，没发生该类 jump 的质量由等待时间/生存概率自然承担。
- Q 仍是分析测度，不宣称实际可实现 policy 能把这些 jump 消除。

在 Q 下对包含 jump 的 (3) 加上 (9) 使用同一 killed Itô 公式，(5) 和正占用表示成立，source 为 s_delta+s_delta,J。伴随弱式 (6) 新增 ∫[psi(R)-psi(x)]w nu。

## 10. 有限步 adjoint 到连续风险占用的对应

固定一步 kernel，不改变 law，只扰动未来函数 Y=V(t+h,X') 为 Y+epsilon Psi。精确导数是

\[
D\,CE[\Psi]=E[(1-2\alpha(Y-EY))\Psi].
\]

因共同 I 的单调条件，定义

\[
\widetilde P_h(dx')=[1-2\alpha(V(t+h,x')-E Y)]P_h(dx')
\]

是概率 kernel：权重非负，积分恰为 1。节点 inverse 再给 discount

\[
d_h=\frac1{1+h(\beta+3\eta u_h^2)}
=1-hc+o(h).
\]

这正是有限 DAG child adjoint 的“总量折扣 × 调整后的后继 law”，不需要把 raw-weight Jacobian 误当 bare softmax。

更具体地，对测试 psi，定义 covariance 生成项

\[
\Gamma_{\rm cov}(V,\psi)
=\nabla V^\top A\nabla\psi+\int\Delta V\,\Delta\psi\,\nu.
\]

E[Y Psi]-EY E[Psi]=h Gamma_cov+o(h)。因此 tilde P_h 的生成元为原生成元减 2 alpha Gamma_cov，恰得到 tilde b 与 w nu；d_h 给 c。该桥仍只是一步导数的局部一致性，不证明多步训练梯度、discretization、网络或 optimizer 已收敛。

## 11. STOP、首达和边界 reset

有限强度外生 STOP 可以用 marked terminal G_theta(t,x,z) 代替 V(t,R)。此时 Delta=G-V(x)，其变分是 delta G-W(x)，不是 W(R)-W(x)。对应 adjoint 中有 killing rate ∫w nu_STOP，source 加 ∫w delta G nu_STOP 及原 K(Delta)delta nu_STOP。也可把它表达为在风险调整 stopping time 收取 terminal variation；不能将 STOP 当作普通继续 reset。

首达事件通常不是 lambda*h 的有限强度 Poisson 事件。在边界附近，其概率尺度可能不同，内点 (1) 和 (8) 不提供边界定理。对固定吸收边界，必须另给 V 的边界 payoff 和 W 的相应 boundary variation；Feynman–Kac 要停止在 tau∧T，并加入边界 terminal 项。

边界 reset 还需真实的非局部 boundary relation、非爆炸/无 Zeno 条件及其线性化。若边界位置、首达集合、STOP 策略或跳转模式随 theta 改变，可能产生 shape、自由边界或 active-set 项；这些项不由 (10) 的平滑 moving interior map 自动覆盖。本文不补造这些未证明的边界导数。

## 12. 证明边界和原始文献

本文证明的是在假设表内的 local consistency、条件参数线性化及有界分析测度下的 adjoint 表示。未证明非线性 PDE 存在、viscosity 比较/唯一性、离散收敛、真实 encoder 充分、任意反馈可由共享 theta 实现或全局最优；没有产生新的实际模型分数。

原始来源仅用于定理背景及文献定位；本文件的系数、jump 零边界有界二阶证明和 moving-map 线性化均已在正文展开，不从论文标题推断未读细节：

1. I. V. Girsanov，连续过程的绝对连续测度变换，Theory of Probability and Its Applications 5(3), 285–301，DOI https://doi.org/10.1137/1105027 。本次正常读取 SIAM 原始发表记录/摘要与 MathNet 原文条目。
2. L. I. Gal'chuk，带 jump 的 semimartingale 测度变换，Theory of Probability and Its Applications 22(2), 271–285，DOI https://doi.org/10.1137/1122033 。本次读取 SIAM 原始发表记录；全文受访问限制，未把它当作本文零强度证明的已读依据。
3. M. Kac，On Distributions of Certain Wiener Functionals，Transactions of the AMS 65(1), 1–13，原始期刊目录 https://www.jstor.org/stable/i308291 ，DOI https://doi.org/10.1090/S0002-9947-1949-0027960-X 。本次核到原刊目录；AMS PDF 本次工具不可访问。这里的有界 Feynman–Kac 表示由第 5/9 节直接 Itô 验证，不借未读取全文声称更一般结论。

原固定实验、旧正值和 signed 文档、Merton 稿、checkpoint、质量失败与运行回执全部保留。
