# 固定 RKHS 的非线性端点控制：代表场、可达性与识别边界 V1

## 0. 结论与范围

在已知且固定的向量值 RKHS、状态方程、时间区间及能量度量下，给定整条有限点路径可以精确投影出唯一最小能量场；只给初始点与终点，还必须寻找路径。后者通常是非线性边值优化，可能不可达，可能有多条全局最优路径。Hamiltonian 方程只是在相应正规性条件下的必要条件，不能把任意边值方程解称为全局最优，更不能称为历史 LLM 权重。

本稿允许奇异 kernel Gram，证明路径范围与积分能量的充要条件、连续流不能合并/分叉、近合并能量下界，并给出两个全局最优解的明确例子。已知控制无关 Itô diffusion 的扩展只给附加正则条件下的必要 FBSDE。全稿为推导与原始论文相关章节阅读：0 进程、模型、数组、求解器、数值测试或云执行；不修改 KL 实验、审计器或接受门。

标准 RKHS 插值、landmark Hamiltonian 与随机一阶变分用于本研究的识别和接口审计，不主张新的基础数学。原始来源与实际阅读范围见末节。本文的奇异范围、反例及边界论证均自足给出。

## 1. 已知对象与控制合同

取 $T>0$，$n$ 个标记点，状态维数 $d$，$m=nd$。$\mathcal H$ 是实、可分的向量场 Hilbert 空间，元素为 $\mathbb R^d\to\mathbb R^d$ 的 $C^1$ 函数；评价连续，并有已知有限常数 $C_0,C_1$ 满足

\[
 |u(0)|\le C_0\|u\|_{\mathcal H},\qquad
 \sup_x\|Du(x)\|_{\rm op}\le C_1\|u\|_{\mathcal H}.
 \tag{1}
\]

于是 $|u(x)|\le(C_0+C_1|x|)\|u\|_{\mathcal H}$，且
$\operatorname{Lip}(u)\le C_1\|u\|_{\mathcal H}$。连续嵌入 $C_b^1$ 是更强的充分条件；仅逐个场为 $C^1$，不能推出这里的统一界。

控制 $U\in L^2([0,T];\mathcal H)$ 强可测，各点使用同一个场：

\[
 \dot q_i(t)=U_t(q_i(t)),\quad q_i(0)=x_i,\qquad
 {\cal E}(U)=\frac12\int_0^T\|U_t\|_{\mathcal H}^2dt.
 \tag{2}
\]

$\int\|U_t\|dt\le\sqrt{2T{\cal E}(U)}$。可积 Lipschitz 系数及线性增长保证全区间 Carathéodory 解存在、唯一。所有等式都是实数等式，导数关系为几乎处处；F64/F32 近似不自动满足它。

向量核 $\mathcal K(x,y)\in\mathbb R^{d\times d}$ 满足
$\mathcal K(x,y)=\mathcal K(y,x)^\top$。定义

\[
 E_q:\mathcal H\to\mathbb R^m,\quad E_qu=(u(q_i))_i,\quad
 E_q^*a=\sum_i\mathcal K(\cdot,q_i)a_i,\quad
 K(q)=E_qE_q^*=[\mathcal K(q_i,q_j)]_{i,j}\succeq0.
 \tag{3}
\]

核及导数、标记点/坐标、时间单位、度量和目标必须预先定义；仅 $(x_i,y_i)$ 不给出 (3)。

有限线性参数情形取固定已知 $B(x)$、$u_\theta(x)=B(x)\theta$、$M\succ0$，参数成本为 $\theta^\top M\theta$。纵向堆叠 $B_q$ 后，

\[
 K_M(q)=B_qM^{-1}B_q^\top. \tag{4}
\]

若参数到场不单射，应明确以参数 Hilbert 空间计费，或先取诱导的最小参数范数商空间；不能把相同场叫作相同参数。这里允许 $\theta(t)$。要求一份静态权重在所有时刻共享，是更小的控制类；逐时代表式并不自动满足该约束。

## 2. 给定路径的精确代表场，包括奇异情况

### 2.1 固定位置与速度

固定 $q$ 和 $v\in\mathbb R^m$。由
$a^\top K(q)a=\|E_q^*a\|_{\mathcal H}^2$，

\[
 \ker K(q)=\ker E_q^*,\qquad
 \operatorname{Ran}K(q)=\operatorname{Ran}E_q. \tag{5}
\]

第二式可由正交补相同得到，因为 $\operatorname{Ran}E_q$ 是有限维闭空间。因此 $E_qu=v$ 可解当且仅当 $v\in\operatorname{Ran}K(q)$。可解时

\[
 u_q^{\min}=E_q^*K(q)^\dagger v,\qquad
 \|u_q^{\min}\|_{\mathcal H}^2=v^\top K(q)^\dagger v. \tag{6}
\]

证明：$KK^\dagger v=v$，所以 (6) 可行。任意其他可行 $u$ 的差 $w=u-u_q^{\min}$ 属于 $\ker E_q$；而 $u_q^{\min}$ 属于 $\operatorname{Ran}E_q^*=(\ker E_q)^\perp$。因此

\[
 \|u\|_{\mathcal H}^2=v^\top K^\dagger v+\|u-u_q^{\min}\|_{\mathcal H}^2. \tag{7}
\]

这证明唯一最小 Hilbert 元素，不证明所有可行场唯一。系数
$a=K^\dagger v+z$、$z\in\ker K$ 全给同一个场，故奇异时系数一般不唯一。$K=0$ 时仅 $v=0$ 可行，最小场为零。$K\succ0$ 才等价于任意速度都可插值且系数唯一；一般 RKHS 不自动非退化。

### 2.2 完整路径

对绝对连续路径 $q:[0,T]\to\mathbb R^m$、$q(0)=x$，定义

\[
 I(q)=
 \begin{cases}
 \frac12\int_0^T\dot q^\top K(q)^\dagger\dot q\,dt,
 &\dot q(t)\in\operatorname{Ran}K(q(t))\ \text{a.e.},\\
 +\infty,&\text{否则}.
 \end{cases} \tag{8}
\]

该路径可由有限能量控制 (2) 精确产生，当且仅当范围条件成立且积分有限。充分方向取

\[
 U_t^q=E_{q(t)}^*K(q(t))^\dagger\dot q(t). \tag{9}
\]

评价算子随位置连续，有限矩阵伪逆 Borel 可测，所以 (9) 强可测。积分条件保证 $L^2(\mathcal H)$；它在给定路径上具有正确速度，ODE 唯一性保证其流产生的正是该路径。必要方向逐时用 (7)，对任意产生此路径的控制得到

\[
 {\cal E}(U)=I(q)+\frac12\int_0^T\|U_t-U_t^q\|_{\mathcal H}^2dt. \tag{10}
\]

唯一性是 $L^2$ 意义下、即几乎处处的场唯一。不需要秩恒定，也没有对伪逆求导。有限线性参数版为
$\theta_t^q=M^{-1}B_{q(t)}^\top K_M(q(t))^\dagger\dot q(t)$。

**范围成立不等于有限能量。** 取 $d=n=T=1$，
$\mathcal H=\{u_\theta(x)=\theta\tanh x\}$、$\|u_\theta\|=|\theta|$，
$q(t)=1-t$。几乎处处 $t<1$ 有 $K(q)=\tanh^2(q)>0$；但

\[
 I(q)=\tfrac12\int_0^1 \frac{dt}{\tanh^2(1-t)}=+\infty,
\]

因为 $0<\tanh s\le s$。开区间秩恒定仍不能省略积分条件，变秩或小特征值附近更不能假定普通逆有界。

## 3. 只给端点仍是路径优化

硬问题的精确等价形式是

\[
 \inf_{U:\ q(0)=x,\ q(T)=y}{\cal E}(U)
 =\inf_{q\in AC,\ q(0)=x,\ q(T)=y}I(q). \tag{11}
\]

一边用控制生成路径再投影；另一边由 (9) 构造控制。等价式没有消除右边的路径未知量，且 $K$ 随路径变化。不能把一次 $K(x)^\dagger(y-x)$ 当作非线性端点问题的普遍解。

在 (1) 的全域条件下，若至少有一个有限能量硬可行控制，则最小值可达到。取能量有界的最小化序列 $U^r$；它在 $L^2(\mathcal H)$ 有弱收敛子列。Gronwall 给出对应路径统一有界，Cauchy–Schwarz 给出统一 $1/2$-Hölder 模，因此可取一致收敛子列 $q^r\to q$。对每个固定 $t$，

\[
 \int_0^t E_{q^r(s)}U^r_sds-\int_0^t E_{q(s)}U^r_sds\to0
\]

由 $\|E_{q^r}-E_q\|_{\rm op}\le C_1\|q^r-q\|_{\mathbb R^m}$ 和统一 $L^1$ 控制界得出。剩余积分用弱收敛检验函数
$1_{[0,t]}E_{q(s)}^*a\in L^2(\mathcal H)$ 取极限。故极限仍满足动力学与端点；范数弱下半连续给出最优性。这个存在性结论以**硬可行且有限能量**为前提，不给唯一性。

### 两个全局最优解的明确例子

取 $\mathbb R^2$ 的 $J=\begin{pmatrix}0&-1\\1&0\end{pmatrix}$，光滑紧支撑函数 $\chi$ 在单位圆附近等于 1，固定
$V(x)=\chi(|x|^2)Jx$，$\mathcal H=\{\theta V\}$、范数 $|\theta|$。
从 $x=(1,0)$ 到 $y=(-1,0)$。所有轨迹保持半径 1，所以其角速度就是 $\theta(t)$；端点要求

\[
 \int_0^T\theta(t)dt=(2k+1)\pi,\quad k\in\mathbb Z.
\]

Cauchy–Schwarz 给出
$\mathcal E\ge (2k+1)^2\pi^2/(2T)$。常值
$\theta_+=\pi/T$ 和 $\theta_-=-\pi/T$ 分别走两条半圆，均达到全局最小值 $\pi^2/(2T)$。$V$ 光滑有界、全域 Lipschitz，满足 (1)。即使两个历史权重都为静态常量，起终点与最小能量仍不能区分它们。

## 4. Hamiltonian 两点边值方程与终端符号

取软终端代价 $\Psi(q(T))$，最小化
$J(U)=\mathcal E(U)+\Psi(q(T))$。本稿使用**最大化** Hamiltonian

\[
 H(q,p,u)=p^\top E_qu-\tfrac12\|u\|_{\mathcal H}^2.
 \tag{12}
\]

对 $u$ 完成平方得到唯一最大点 $u=E_q^*p$ 和

\[
 H_{\rm red}(q,p)=\tfrac12p^\top K(q)p. \tag{13}
\]

由约束作用量
$\int_0^T[\|u\|^2/2+p^\top(\dot q-E_qu)]dt+\Psi(q(T))$
取变分，得到

\[
 \dot q=K(q)p,\qquad
 \dot p=-\tfrac12\nabla_q[p^\top K(q)p],\qquad
 q(0)=x,\quad p(T)=-\nabla\Psi(q(T)).
 \tag{14}
\]

其中对 $\nabla_q$ 固定 $p$。场形式与逐坐标形式分别为

\[
 \dot p_i=-DU_t(q_i)^\top p_i,\qquad
 \dot p_{i,a}=-\sum_{j,b,c}p_{i,b}
       \partial_{x_a}\mathcal K_{bc}(q_i,q_j)p_{j,c}.
 \tag{15}
\]

核对称性使 (13) 关于第一、第二核变量的两项相等，抵消 $1/2$；不能漏掉一半或把 $p$ 也随 $q$ 微分。这些导数必须有定义并实际可取得。

对 $\Psi(q)=\kappa\|q-y\|^2/2$，

\[
 p(T)=\kappa(y-q(T)). \tag{16}
\]

例如一维常数平移场 $K=1$ 给
$p=\kappa(y-x)/(1+\kappa T)$，$q(t)=x+tp$，确认符号推动状态朝目标。这个解析核对没有执行数值实验。

硬端点则是 $q(0)=x,\ q(T)=y$；$p(T)$ 是未知乘子，不是自动等于 $y$ 或零。若端点约束在控制变量上的乘子记 $\mu$，则此符号约定下 $p(T)=-\mu$。给定最终答案并不等于给定了向后方程的 costate 终值。

### 正常性与异常极值不能混淆

软问题没有硬端点/控制约束时，一阶最优性可直接按上面的正常形式推导。硬问题需要端点约束的正常乘子；一个可检验的充分条件是控制到终点映射的导数满射。沿给定 $U,q$，令

\[
 A_t=D_q(E_qU_t),\qquad
 \dot\Phi(t,s)=A_t\Phi(t,s),\quad\Phi(s,s)=I .
\]

线性化终点算子与它的 Gram 为

\[
 D{\cal F}_U[v]=\int_0^T\Phi(T,t)E_{q(t)}v_tdt,\qquad
 G_{\rm lin}=\int_0^T\Phi(T,t)K(q(t))\Phi(T,t)^\top dt. \tag{17}
\]

$G_{\rm lin}\succ0$ 等价于导数满射。$K(q(t))\succ0$ 在某个正长度区间成立是充分条件；瞬时秩不满也可能由时间变化得到满射。该条件只讲局部线性化，并不证明任意目标全局可达或最优唯一。

若正常性不能保证，一般 multiplier 形式是
$H_\alpha=p^\top E_qu-\alpha\|u\|^2/2$，$\alpha\ge0$，且乘子不全为零。$\alpha>0$ 可缩放回 (12)；$\alpha=0$ 的异常形式只要求 $E_q^*p=0$，不能除以 $\alpha$ 或强行写 $u=E_q^*p$。给定路径的 (6)–(10) 仍成立，但它的最小范数系数不自动是一条满足 (14) 的 costate。

若 $K\succ0$，路径 Lagrangian 是 $\dot q^\top K^{-1}\dot q/2$，Legendre 变量 $p=K^{-1}\dot q$，通常的 Euler–Lagrange 推导与 (14) 相同。奇异/变秩时应使用范围约束与正常/异常区分，不对无定义的逆套公式。

因此，即便一个数值 shooting 方法找到 (14) 的解，还需核真实端点、可行性、成本与局部/全局最优性。核评价、$\partial\mathcal K$、ODE 积分、端点残差和求解器的全部工作都存在；把反向传播换成 costate 并不等于消除了导数或计算成本。

## 5. 有限能量连续流不能精确合并或分叉

取同一控制 $U$ 下两个解，初距 $r_0=|x_i-x_j|>0$，
$r(t)=|q_i(t)-q_j(t)|$。在首次可能碰撞之前，几乎处处

\[
 -L(t)r(t)\le\dot r(t)\le L(t)r(t),\qquad
 L(t)=C_1\|U_t\|_{\mathcal H}.
\]

积分后再取首次碰撞时刻的极限，得到对所有 $t\le T$

\[
 r_0e^{-\int_0^tL(s)ds}\le r(t)\le
 r_0e^{\int_0^tL(s)ds}. \tag{18}
\]

左端严格正，排除了有限时间碰撞。若两个初始完整状态相同，ODE 唯一性保证它们始终相同，因此同一确定场也不能让它们分叉。

记 $E=\mathcal E(U)$。由 Cauchy–Schwarz，

\[
 \left|\log\frac{r(T)}{r_0}\right|
 \le C_1\sqrt{2TE}. \tag{19}
\]

当 $C_1>0$，要求最终距离 $\delta>0$ 给必要能量下界

\[
 E\ge \frac{\log^2(\delta/r_0)}{2C_1^2T}. \tag{20}
\]

特别地，若只要求 $r(T)\le\varepsilon<r_0$，
$E\ge\log^2(r_0/\varepsilon)/(2C_1^2T)$。让 $\varepsilon\downarrow0$ 时下界发散。$C_1=0$ 必须单列：空间上是常量平移场，点间距离不变，不能除以零。多对点可以取各下界的最大值，但这些只是必要条件。

例如一维 $x_1<x_2$、$y_1>y_2$，任意连续共同 Lipschitz 流都不可行，即使初终点彼此不同、某选定核在这些位置上的 Gram 满秩。路径中交换顺序需要碰撞，故瞬时插值满秩不等于全局端点可达。

以上结论约束的是**同一场驱动的完整连续状态**。两个文本得到相同答案并不构成反例：若观测输出是非单射 readout $R(q(T))$、降维投影或 token argmax，两个不同完整状态可以有相同观测。不同随机噪声、不同控制策略、未计入的 cache/Cell ID 也不满足同一确定完整状态合同。不能把 (20) 不加分析地迁移到带 diffusion 的系统。

## 6. Hepta reset/hybrid 必须另立跳跃边界

若允许已知时刻 $\tau$ 的跳跃

\[
 q(\tau^+)=\mathcal R(q(\tau^-)),
 \tag{21}
\]

非单射 $\mathcal R$ 可以合并不同状态，连续段的有限能量不会禁止这次合并；但路径不再属于 (8) 的全区间 AC 类。应逐连续区间使用 RKHS 结论，并单独定义 reset 映射、触发/时序、允许的模式、跳跃成本、消息一致性、完整状态以及对应误差预算。若跳跃免费且可任意指定端点，原最小连续能量问题已被改变，不能沿用旧最优值证明。

对固定跳跃时刻、可微已知 $\mathcal R$ 和成本 $\ell(q^-)$，上述最大化 costate 约定给局部必要条件

\[
 p(\tau^-)=D\mathcal R(q^-)^\top p(\tau^+)-\nabla\ell(q^-). \tag{22}
\]

它来自对跳跃约束及两侧作用量的端点变分。若触发时刻/模式也要优化，还需相应变分与横截条件；(22) 不是任意 hybrid 系统的完整最优性定理。相同完整状态使用同一确定 reset 仍不会分叉；需要区分隐藏标签、随机输入或不同规则。

## 7. 物理 Cell 直和、共同 costate 与全度量

若控制 Hilbert 空间是正交直和
$\mathcal H_1\oplus\cdots\oplus\mathcal H_s$，动力学使用合场
$U=\sum_a U^{(a)}$，能量为
$\frac12\int\sum_a\|U_t^{(a)}\|_a^2dt$，则

\[
 E_q=(E_{1,q},\ldots,E_{s,q}),\qquad
 K(q)=\sum_a E_{a,q}E_{a,q}^*=\sum_a K_a(q). \tag{23}
\]

若各块满足 $\operatorname{Lip}(U^{(a)})\le C_a\|U^{(a)}\|_a$，Cauchy–Schwarz 给出合场常数 $C_{\rm tot}=(\sum_a C_a^2)^{1/2}$；§5 必须对合场与总能量使用相应常数。

这里“直和”是控制/参数的正交性；即使不同分量代表相同函数，也应保留控制空间合同或明确取商。正常极值使用一个共同 $p$：

\[
 U_t^{(a)}=E_{a,q(t)}^*p(t),\quad
 \dot q=\sum_aK_a(q)p,\quad
 \dot p=-\tfrac12\sum_a\nabla_q[p^\top K_a(q)p]. \tag{24}
\]

给定路径时也有共同系数 $K^\dagger\dot q$，但它未必是正常 costate。各 Cell 必须绑定相同的 $q$、样本顺序、父模型/基、时间点、度量和目标。它们是参数/场子空间，不是可任意互换的异构样本分片。两个 Cell 各自独立拟合完整目标后把解相加，通常会重复目标，而不是实现 (23)。

对固定有限参数的完整 SPD 矩阵 $M$，正确 kernel 是 (4)，也可写成

\[
 K_M(q)=\sum_{a,b}B_{a,q}(M^{-1})_{ab}B_{b,q}^\top. \tag{25}
\]

只有 $M$ 对这些物理块为块对角时，才可改成
$\sum_a B_{a,q}M_a^{-1}B_{a,q}^\top$。例如两个标量分量、$B_q=(1,1)$、
$M=\begin{pmatrix}1&\rho\\\rho&1\end{pmatrix}$、$0<\rho<1$：精确实现速度 $v$ 的最小瞬时代价是 $(1+\rho)v^2/4$；丢掉交叉块会错误得到 $v^2/4$。

一般 $M$ 的最优参数是 $\theta=M^{-1}B_q^\top p$，不同物理 Cell 之间会耦合。Whitening 可以改变计算坐标，但也可能混合原物理所有权，不能把这种变换当作原 Cell 无通信独立更新。以上 $M$ 逐时作用、时间成本仍为积分；若还耦合不同时刻，必须建立相应非局部时间算子，不能继续无说明使用瞬时 Hamiltonian。

这些公式说明在固定数学合同内可以分工计算 kernel/场贡献；它们本身不是分布式系统、通信成本、异步一致性或速度优势的实验。需实际计入核值/导数计算、公共状态与 costate 分发、汇总、精确身份绑定、存储舍入和失效处理。

## 8. 已知、控制无关 diffusion：只给必要 FBSDE

令 $Q\in\mathbb R^m$，$W$ 为 $r$ 维 Brownian motion，使用其增广自然滤过；考虑 Itô 模型

\[
 dQ_t=E_{Q_t}U_tdt+\sigma(t,Q_t)dW_t,\quad Q_0=x,
\]
\[
 J(U)=\mathbb E\left[\tfrac12\int_0^T\|U_t\|_{\mathcal H}^2dt+\Psi(Q_T)\right].
 \tag{26}
\]

$\sigma$ 已知、不依赖控制。下述推导需要状态对控制可微、变分极限可与期望交换、伴随 BSDE 解及乘积公式可积。**有限期望能量本身不自动保证全部条件。**

一组可直接使用的更强条件是：$\mathcal H$ 连续嵌入 $C_b^1$；所考察的最优候选 $U$ 在时间与概率上本质有界，但允许任意有界适应方向的双侧扰动；$\sigma$ 对状态为 $C^1$、全局 Lipschitz、一阶导有界，$\int|\sigma(t,0)|^2dt<\infty$；$\nabla\Psi$ 全局 Lipschitz。再生核/评价导数具有上述连续性。此时有限维状态和一阶变分具有所需矩，伴随方程沿候选具有有界线性系数、平方可积终值。更弱的候选若满足同样变分/伴随可积性，也可用以下推导，但须单独验证，不能省略。

设适应变分 $V$ 引起 $Y$，则

\[
 dY_t=[A_tY_t+E_{Q_t}V_t]dt+
       \sum_{\ell=1}^r D_q\sigma_\ell(t,Q_t)Y_t\,dW_t^\ell,\quad Y_0=0,
\quad A_t=D_q(E_qU_t)|_{q=Q_t}.
 \tag{27}
\]

定义 $(P,Z)$，$Z\in\mathbb R^{m\times r}$，满足

\[
 dP_t=-\left[A_t^\top P_t+
       \sum_{\ell=1}^rD_q\sigma_\ell(t,Q_t)^\top Z_{t,\ell}\right]dt
       +Z_tdW_t,\quad P_T=-\nabla\Psi(Q_T).
 \tag{28}
\]

Itô 乘积公式使 $A$ 项与 diffusion 导数项相消，给出

\[
 \mathbb E[P_T^\top Y_T]=
 \mathbb E\int_0^T P_t^\top E_{Q_t}V_tdt.
\]

因此

\[
 DJ(U)[V]=\mathbb E\int_0^T
 \langle U_t-E_{Q_t}^*P_t,V_t\rangle_{\mathcal H}dt.
 \tag{29}
\]

任意有界适应双侧方向的一阶最优性推出
$U_t=E_{Q_t}^*P_t$，从而必要耦合系统为

\[
 \boxed{
 \begin{aligned}
 dQ_t&=K(Q_t)P_tdt+\sigma(t,Q_t)dW_t,\\
 dP_t&=-\left[\tfrac12\nabla_q(P_t^\top K(Q_t)P_t)
                    +(D_q\sigma(t,Q_t))^*:Z_t\right]dt+Z_tdW_t,\\
 Q_0&=x,\qquad P_T=-\nabla\Psi(Q_T).
 \end{aligned}} \tag{30}
\]

其中 $[(D_q\sigma)^*:Z]_a=\sum_{b,\ell}\partial_{q_a}\sigma_{b\ell}Z_{b\ell}$。
当 $\sigma$ 也与状态无关时，这一项恒为零；其他可验证的特殊抵消也可能使其为零，但仅“控制无关”不足以删项。在确定性分支 $\sigma=0$、$Z=0$ 时回到 (14)；二次终端成本仍是 $P_T=\kappa(y-Q_T)$。

本节证明的是必要条件；非线性的 $K(Q)$ 并没有提供凸性、全局充分性、全局唯一 FBSDE 解或零成本求解算法。硬约束 $Q_T=y$ a.s. 还需要单独的随机可达性、有限能量与终端乘子理论，不能直接宣称 $\kappa\to\infty$ 收敛到有限能量解。若滤过含额外不能由 $W$ 表示的随机性，伴随中可能还要正交鞅；若 diffusion 依赖控制、存在控制限制或跳跃，(27)–(30) 也不能原样套用。

## 9. 静态共享权重与当前 KL 头部编辑

### 9.1 时间共享不能由逐时最小化代替

若要求一份 $\theta$ 在整个区间共享，即 $\dot q=B(q)\theta$，即使完整路径已给定，逐时 (9) 的系数也可能随时间变化，从而不属于该控制类。最简单的例子是 $B(x)=1$、$T=1$、$q(t)=t^2$：它有有限能量时变速度 $2t$，却没有常数 $\theta$ 能产生这条路径。

给定 $q$ 且 $v=\dot q\in L^2$，静态情况仍有独立的精确线性合同。令
$A_t=B_{q(t)}M^{-1/2}$，
$\mathcal A z=(A_tz)_{t\in[0,T]}$，
$G=\int A_t^\top A_tdt$、
$g=\int A_t^\top v_tdt$。
有限维 $g\in\operatorname{Ran}G$；最小二乘残差为

\[
 r_{\min}^2=\int_0^T|v_t|^2dt-g^\top G^\dagger g. \tag{31}
\]

只有 $r_{\min}^2=0$ 才有静态精确解。此时最小参数范数解是
$\theta^*=M^{-1/2}G^\dagger g$，控制能量
$Tg^\top(G^\dagger)^2g/2$。证明就是
$\ker G=\ker\mathcal A$ 与正交投影；这并不让仅给端点时的未知路径消失。有限精度残差接近零也不能替代式 (31) 的实数零。

### 9.2 与现有固定 body、稀疏 head 合同的连接

当前三行 head、128 维隐藏特征的接口，在 body 固定、前缀特征已经取得后，是
$\Delta W h_i=D_i$ 与保护条件 $\Delta W k_j=0$。评价位置/特征固定，Gramian 不随未知状态轨迹变化；它是 (6) 的线性评价/最小范数思想的静态实例。保护投影、精确可达性和共同参数恢复可以在那里严格闭合。

这项连接只说明**为什么固定特征的头部编辑能线性求解**。它不把全模型 body 权重变成固定系数，也不把现实 Transformer 的全部权重依赖变成 $B(x)\theta$。若 attention、归一化、非线性层或共享权重使所谓 $B$ 依赖于待求参数，(4) 的已知系数前提已失效；把约束丢掉后在更大参数场类里求解只是放松问题。

若改用已知父参数处的 Jacobian/神经切线特征，代表式只直接求解那个固定线性化合同；必须另核原非线性模型的余项、导数取得成本与实际输出。状态初值 $x$ 与历史参数初值不是同一个对象，不能互换。

实际 F32 存储的 head 增量、理想实数 logits、native 浮点计算以及未见前缀保持仍须分别核验。已拟合或已曝光的有限前缀不提供总体保持或新测试结论。本稿没有新增这类实验。

### 9.3 对原 PFT 问题的具体判定

| 已给信息 | 能严格完成的事 | 仍未被消除的未知量 |
|---|---|---|
| 固定核、位置与速度 | 范围检查、唯一最小范数代表场 | 所有核内可行历史、模型外行为 |
| 固定核与完整可行路径 | 式 (9) 与精确能量分解 | 路径如何从端点选择、历史场是否最小 |
| 固定核、仅初末状态 | 写出路径优化与正常 Hamiltonian BVP | 可达性、路径、乘子、异常分支、全局比较 |
| 已知控制无关 diffusion 与软目标 | 满足附加条件时写必要 FBSDE | 适应过程、伴随解、全局充分性和求解成本 |
| 仅 LLM 输入与答案 | 可以提出带明确模型/正则的逆问题 | 特征/动力学/参数辨识、实现语义、全部历史权重 |

因此，端点信息可以定义一个新的受约束构造目标；它没有决定唯一历史权重。选择最小能量也不普遍保证唯一端点路径，§3 的两条最优半圆已给精确反例。正常 costate 是求解中的未知对偶过程，不是由最终答案直接读取的参数场。

物理 Cell 可以在固定共同合同下计算 kernel 或参数块贡献；需要真实公共状态、共同对偶与正确全度量。HIA/运行时可用于实现受审查的数值和身份门，但语言不能补充缺失的辨识信息，也不能替代非线性边界、跳跃规则或全分布误差证明。

## 10. 原始来源与实际阅读边界

**[R1] Mario Micheli and Joan A. Glaunès (2014), _Matrix-valued kernels for shape deformation analysis_, Geometry, Imaging and Computing 1(1), 57–139.**

作者托管的原论文：
https://www.ams.jhu.edu/~mmiche18/PUBLICATIONS/Micheli_GIC.pdf

出版方原 PDF：
https://archive.intlpress.com/site/pub/files/_fulltext/journals/gic/2014/0001/0001/GIC-2014-0001-0001-a002.pdf

本次读取标题/出版信息及 §5.1–5.4 的相关正文，完整核对 Lemma 5.1、Proposition 5.2、Corollary 5.3、Theorem 5.4 和 Proposition 5.5 的陈述/论证，以及式 (66)–(70)。该原始研究文献提供已有 landmark/RKHS/Hamiltonian 结构的来源；本文没有把它对非退化核的假设推广成一般核自动可逆。没有声称全文审阅 83 页，也没有引用其转引书中未读定理作为本文未展开的前提。

**[R2] Marco Fuhrman, Ying Hu, Gianmario Tessitore (2013 preprint), _Stochastic maximum principle for optimal control of SPDEs_, arXiv:1302.0286v1.**

作者原始论文：
https://arxiv.org/pdf/1302.0286

本次读取摘要/介绍与 §4.2 第一伴随方程，特别是 (4.16)–(4.17)，核对 diffusion 导数和终值的结构。该论文使用的成本/伴随符号和本文最大化约定不同；本文通过 (27)–(29) 自行给出有限维控制无关 diffusion 的符号证明。没有将其 SPDE 主定理当作本稿无限维控制问题的免验证定理，也没有声称审完 27 页全部证明。

另检索 Peng (1990) 原论文 DOI https://doi.org/10.1137/0328054，但实际入口只返回摘要/出版信息，未取得全文。因此**不引用其未读定理来补齐本稿条件**。没有使用二手问答、博客或未经读取的“常识定理编号”作为证明依据。

## 11. 状态与交付边界

本稿保留了已知系数、范围、能量、正常性、随机可积性、共享权重、完整状态与输出 readout 的区别。它闭合的是这些条件下的数学推导及反例，不是全 LLM 权重的识别或一个已运行的去中心化训练系统。新科学执行为 0；先前 KL 审计源码和任何实际产物均未修改。本稿以独立未引用 Git payload 保全，由主线程决定审阅、发布与后续 Library 保存。
