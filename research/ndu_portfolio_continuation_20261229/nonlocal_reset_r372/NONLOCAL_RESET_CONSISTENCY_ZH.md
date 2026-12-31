# R372：概率单纯形 NDU 的有限跳跃 / reset 一致性

## N0. 状态、范围和时钟

SOURCE_ONLY。本文推导 consistency，未执行新增风险求解、模型、native、训练或 provider。后附固定菜单拟使用既有、已审核的 v2 interval solver；不能把计划的通过数写成实际结果。

风险正则化时钟明确取 delta=时间步长。beta>0 固定。若风险 delta 固定为 1，或者 outer h 不按时钟缩放，得到的是另一合同；既有时钟区别原件保留。

这是外生 finite-intensity jump/Poisson 型核的一致性，不是 HCSN 全部 first-passage/reset 已获证明。内部风险对手的有效 drift/intensities 与 actor 的生成控制是不同变量。

## N1. 精确核与假设

有限 regular stencil r=1,...,R，nu_r>0、sum nu=1，xi_r in R^n，并且

\[
\sum_r\nu_r\xi_r=0,\qquad
\sum_r\nu_r\xi_r\xi_r^T=I_n.
\]

有限 jump k=1,...,K，lambda_k>0 固定，Lambda=sum lambda。对足够小 delta>0 令

\[
p_r^\delta=(1-\Lambda\delta)\nu_r,\qquad
p_k^\delta=\delta\lambda_k,
\quad \Lambda\delta<1. \tag{N1}
\]

所有坐标属于同一个完整 nominal law。若 K=0，删除 jump 坐标并令 Lambda=0；不能在 1/lambda 中代入零。

固定 real phi0、z in R^n、a_r 和 d_k，payoff 满足

\[
Y_r^\delta=\phi_0+\sqrt\delta\,z\cdot\xi_r+\delta a_r+o(\delta),
\quad
Y_k^\delta=\phi_0+d_k+o(1). \tag{N2}
\]

有限集合上的 remainder 为统一的上述阶。记 A=sum nu_r a_r。

风险为既有概率 simplex extension：

\[
\widetilde F_{p^\delta}(Y^\delta)=
\min_{\substack{q\ge0,\sum q=1\\D_{p^\delta}(q)\le\beta^2\delta}}
\left[q\cdot Y^\delta+
 \beta\delta\left(1-\sqrt{1-D_{p^\delta}(q)/(\beta^2\delta)}\right)\right].
\]

目标有限、约束非空紧；q=p 可行。

## N2. 完整重参数化和紧性

对任意可行 q 定义 eta_k=q_k/delta、H=sum eta，并写

\[
q_r=\nu_r(1-\delta H+\sqrt\delta\,v_r),
\qquad \sum_r\nu_rv_r=0,\qquad \eta_k\ge0. \tag{N3}
\]

这是精确重参数化，不省略 regular 概率总质量随 jump 改变的项。直接展开 chi 得

\[
E_\delta(v,\eta):=\frac{D_{p^\delta}(q)}{\delta}
=\frac{\sum\nu_rv_r^2}{1-\Lambda\delta}
+\frac{\delta(\Lambda-H)^2}{1-\Lambda\delta}
+\sum_k\frac{(\eta_k-\lambda_k)^2}{\lambda_k}. \tag{N4}
\]

regular 的交叉项因 sum nu v=0 恰为零。没有遗漏归一化补偿成本。

从 E_delta<=beta^2 得：

- sum nu v^2<=beta^2；
- 0<=eta_k<=lambda_k+beta sqrt(lambda_k)；
- |H-Lambda|<=beta sqrt(Lambda)（K=0 时 H=Lambda=0）。

因此所有可行 (v,eta) 都落在与 delta 无关的紧盒中。nu 固定正给每个 v_r 有界。对这个共同紧盒，1-delta H+sqrt(delta)v_r 在充分小 delta 下统一为正；这只处理 regular 坐标，不把 eta=0 或能量边界当内部。

## N3. 目标的统一展开

利用 sum q=1 消去 phi0，sum nu xi=0 消去 regular 的 sqrt(delta) 均值，N2/N3 给

\[
\frac{q\cdot Y^\delta-\phi_0}{\delta}
=A+\sum_r\nu_rv_r\,z\cdot\xi_r+\sum_k\eta_kd_k+o(1). \tag{N5}
\]

余项在 N2 的共同紧可行集合上一致：regular 的 v*a 项为 O(sqrt(delta))，H*a 项为 O(delta)，regular remainder 除 delta 后趋零，jump remainder 由有界 eta 乘 o(1) 趋零。

penalty/delta 精确为

\[
\beta-\sqrt{\beta^2-E_\delta(v,\eta)}.
\]

平方根在包括 E=beta^2 的闭区间连续；此处不能借一个只在严格能量内部成立的 Taylor 展开。

## N4. lower bound / compactness

取任意趋零步长子列及其 minimizers。N2 紧性给再取子列 (v_delta,eta_delta)->(v,eta)。连续性、N4 和约束给

\[
\sum\nu v=0,\quad\eta\ge0,\quad
E(v,\eta):=\sum\nu v^2+\sum(\eta-\lambda)^2/\lambda\le\beta^2.
\]

由 N5 及闭区间平方根连续性，scaled objectives 的子列极限等于

\[
A+\sum\nu_rv_r z\cdot\xi_r+\sum\eta_kd_k+
\beta-\sqrt{\beta^2-E(v,\eta)}.
\]

故 liminf 不小于此紧 limit domain 上的最小值。允许 eta_k=0 和 E=beta^2；没有丢失闭边界。

## N5. 完整 recovery，包括能量与 active-face 边界

任取 limit domain 中 (v,eta)。若 E<beta^2，固定该点，N4 收敛与 regular 正性使其在足够小 delta 下可行。

若 E=beta^2，beta>0，令 theta_delta=1-sqrt(delta)，对足够小 delta>0 定义

\[
v^\delta=\theta_\delta v,\qquad
\eta^\delta=\lambda+\theta_\delta(\eta-\lambda).
\]

eta_delta 是 eta 与正 nominal lambda 的凸组合，始终非负；eta=0 的 active faces 允许从内部逼近。H_delta-Lambda=theta_delta(H-Lambda)，所以

\[
E_\delta(v^\delta,\eta^\delta)
=\theta_\delta^2\left[
E(v,\eta)+
\frac{\delta\{\Lambda\sum\nu v^2+(\Lambda-H)^2\}}
     {1-\Lambda\delta}\right].
\]

括号为 beta^2+O(delta)，theta_delta^2=1-2sqrt(delta)+delta；由于 beta>0，充分小 delta 时能量<=beta^2。regular 正性仍成立，且 recovery 点趋于原边界点。N5 与 penalty 连续性使其目标趋于目标 limit。

因此 limsup 不大于 limit minimum；与 N4 组合证明极限存在。这个 recovery 同时覆盖 eta=0 与能量球边界，并未错误假设所有 jump 概率严格正。

## N6. 从 stencil v 到可解释的 u

定义 u=sum nu_r v_r xi_r。由 covariance=I，v 在 xi 列空间的正交投影为 v_r^u=u dot xi_r，满足

\[
\sum\nu v^u=0,\quad \sum\nu(v^u)^2=\|u\|^2,\quad
\sum\nu(v-v^u)\xi=0.
\]

于是 sum nu v^2=||u||^2+sum nu(v-v^u)^2，且 payoff 的一阶项只依赖 u。penalty 随能量非减，删除正交剩余不增目标；反之任意 u 由 v^u 实现。最终

\[
\boxed{\lim_{\delta\downarrow0}
\frac{\widetilde F_{p^\delta}(Y^\delta)-\phi_0}{\delta}
=A+\mathcal H_\beta(z,d;\lambda)}
\]

其中

\[
\mathcal H_\beta=
\min_{\substack{u\in\mathbb R^n,\ \eta_k\ge0\\
 \|u\|^2+\sum_k(\eta_k-\lambda_k)^2/\lambda_k\le\beta^2}}
\left[u\cdot z+\sum_k\eta_kd_k+
\beta-\sqrt{\beta^2-\|u\|^2-\sum_k(\eta_k-\lambda_k)^2/\lambda_k}\right].
\tag{N6}
\]

limit feasible set 非空紧，名义点 u=0,eta=lambda 严格能量内部。penalty 对这个欧式能量变量严格凸，故 minimizer 唯一。最小点不在能量球边界：向名义点混合距离 s 会令线性项只变 O(s)，而 sqrt 的改善为负 O(sqrt(s))。eta 非负边界则完全可能活动。

此式给风险对手的 drift u 与有效非负 jump intensities eta；没有把它们当成 actor 参数或真实已测 intensity。

## N7. 原未截断目标为何不自动恢复

原 mean-variance 公式的同一 scaled limit 为

\[
A+\sum_k\lambda_kd_k+
\beta-\beta\sqrt{1+\|z\|^2+\sum_k\lambda_kd_k^2}. \tag{N7}
\]

可直接用 mean 与 variance 的一阶展开证明。它等价于 N6 去掉 eta>=0 的无约束最小化；唯一解为

\[
u^*=-\frac{\beta z}{\sqrt{1+\|z\|^2+\sum\lambda d^2}},\qquad
\eta_k^*=\lambda_k\left(1-
 \frac{\beta d_k}{\sqrt{1+\|z\|^2+\sum\lambda d^2}}\right). \tag{N8}
\]

若 N8 每个 eta>=0，两 limit 相等。若某 eta<0，严格凸性给 N6 严格高于无约束值。即使 p_jump=delta lambda 趋零，d_k 不消失，负 intensity 问题仍保留在一阶生成元。

原 local theorem C 依赖所有分支 payoff span->0。这里最大 branch displacement 保持有限，不能借 rare probability 宣称该 locality 条件仍成立。尾质量 O(delta) 的效应本来就处于生成元阶，不能作为 o(delta) 丢弃。

## N8. 两个严格 active 例

beta=1、一个 jump lambda=7/16、d=4，A=0。

- z=0：u=0、eta=0，能量=7/16，sqrt remainder=3/4，故 H=1/4。eta 方向的 one-sided derivative 为4-4/3=8/3>0，满足 active KKT。
- z=3/4：u=-9/20、eta=0，能量=16/25，sqrt remainder=3/5，u 的梯度=3/4+(-9/20)/(3/5)=0；eta 的 one-sided derivative=4-5/3=7/3>0。值为 -27/80+2/5=1/16。

两者能量严格内部、eta 恰在非负边界。原 limits 分别为11/4-sqrt(8)<0和(11-sqrt(137))/4<0。

## N9. 整个有限步长族的精确式与误差

固定 nu=(1/2,1/2)、xi=(-1,+1)，a=0、phi0=0；regular payoff 为 +/-sqrt(delta) z，jump payoff=4。取0<delta<=1/4，z 为0或3/4。

令 P=1-(7/16)delta，B=1-7/16-(7/16)delta=(9-7delta)/16。active-prefix root 满足

\[
t_\delta^2=(1+Pz^2)/(PB).
\]

全区间 P>=57/64、B>=29/64，故 t_delta^2<=6400/1653<4，且 t_delta>=4/3>max|regular payoff|。所以两 regular outcomes 活动而 jump 永不活动；这不是观察有限行后反填分支条件。

因此 q_jump=0，且

\[
\frac{\widetilde F_\delta}{\delta}
=1-\sqrt{(1-\lambda/P)(1+Pz^2)},\quad\lambda=7/16. \tag{N9}
\]

极限就是 N8 两个有理值。若 C0^2=(1-lambda)(1+z^2)，则

\[
C0^2-C_\delta^2
=\delta\left(\lambda z^2+\lambda^2/P\right)>0.
\]

C0>=3/4；lambda z^2+lambda^2/P<=63/256+49/228<3/4。因此对该整段

\[
0<\widetilde F_\delta/\delta-\mathcal H_\beta\le\delta. \tag{N10}
\]

z=3/4 时有限 regular 对手的有效 u_delta=-z/t_delta。令 c=z^2、b=1-lambda、f(P)=P(P-lambda)/(1+cP)，则
f(1)-f(P)=(1-P)[b+(1+c)P]/[(1+c)(1+cP)]>=0。
sqrt(f(1))=3/5，使用平方差公式给
0<=u_delta-(-9/20)<=119 delta/160<delta；z=0 时 u_delta=0。
资格可用保存 q/root 区间包围，不需要新求根来核对这个有限解析式。

原有限风险符号必须与 limit 区分。z=0、delta=1/4 时 original/delta=11/4-sqrt(463)/8>0；delta<=1/16 时该值为负。z=3/4 在整个拟定 delta<=1/4 族内均为负。两种 reset 族的原 optimum jump probability 都为负，和有限 value 符号不是同一判断。

无 jump 的 z=3/4 对照删除 jump 坐标；所有 delta<=1/4 时原概率可行、Ftilde/delta=-1/4 恰成立。它检查 local 退化，不用 lambda=0 除法。

## N10. h、费用与非局部生成元的次序

若在每步风险之后，按真实阶段合同先加 delta(r-c)，再应用

\[
h_\delta(v)=v+\delta g(v)+o(\delta),\qquad
g(v)=\rho_{\rm pref}v+\lambda_h\log\cosh v,
\]

且 h 严格递增、在所需值域 remainder 与导数合同统一，则

\[
h_\delta^{-1}\{\widetilde F_\delta+\delta(r-c)\}
=\phi_0+\delta[A+\mathcal H_\beta+r-c-g(\phi_0)]+o(\delta).
\tag{N11}
\]

真实 costs 若位于别的阶段，按实际顺序分层，不移动它们来套公式。jump 的 O(1) reward/fee 属于 d_k 内部，不能又在外面重复扣；setup 独立层仍保留。未缩放的 fixed h 不满足本展开，一般出现 O(1)/delta 偏移。

对光滑全局 test phi、regular Euler increment b delta+sigma xi sqrt(delta)，A=phi_t+b dot Dphi+(1/2)tr(sigma sigma^T D2phi)，z=sigma^T Dphi；reset map R_k 的 d_k=phi(t,R_k(x))-phi(t,x)，再按真实 jump payoff/fee 加项。这里是 conditional consistency，尚非完整 nonlocal obstacle HJB 收敛。

## N11. 仍须分开的边界、支持与真实 HCSN 条件

1. 固定 lambda_k=0 的分支删除，eta_k=0；beta=0 单列均值生成元 A+sum lambda d。本文紧性证明以固定正 jump lambda 为前提。支持或强度随 state/action 退化时，需要统一版本及相应误差控制，不能把点态结论称全域已证。
2. fixed positive regular nu 与 interpolation node weights 不同。正插值形成每个真实 regular/jump payoff 后，须有足够的统一误差：用本算子的 1-Lipschitz 性，所有分支的 o(delta) 误差当然足够。N2 的 jump o(1) 更弱尺度利用了 q_jump=O(delta)，必须单独证明，不能误用于任意分支。
3. 如果 nominal probabilities 与 N1 的差为 o(delta)、支持一致且 payoff span 统一有界，可另接既有 law-L1 界控制一致性误差。高阶事件尾也须用完整尾质量证书，不能直接删除 unknown outcomes。
4. 外生有限强度 jump 不等于 first passage。离 guard 距离 O(delta) 的确定漂移轨道可在单步以概率1触发；Brownian 距离 c sqrt(delta) 的边界层有正的常数量级越界概率。这都不是统一的 delta lambda+o(delta)、lambda 有界。事件时间、reset 后完整状态、age/belief、预算和触边条件需要真实模型的独立推导。
5. 边界/STOP 值、非局部 viscosity 定义与 comparison、可测控制选择、reset maps 的 regularity、uniform state/action consistency 仍是全收敛前件。已证 local 周期定理不能仅换一个 Hamiltonian 就自动覆盖真实 budget/reset 边界。
6. 实际 HCSN 原生 400-state 转移与 finite stencil/Poisson law 是否同义，必须从其完整代码/物理时钟核对。本文没有这样的接受声明，也不是完整 neural encoder/actor 的训练 credit 证明。

## N12. 固定待执行资格

MENU_SPEC 将固定 k=1,...,12、delta=4^(-k)、sqrt(delta)=2^(-k)，三族：N8 两个 reset 例、以及 lambda=0 的 local 对照；总计36次新的有限风险求解，另有8个明确非法合同拒绝。

源冻结前/后均不运行该菜单。计划调用原样 v2 solver（root_bits=80、sqrt_bits=112、maximum_iterations=512），保存所有输入、value/q/root 区间、original flag/sign、解析平方核对和计数。生成菜单只用冻结有理式，无采样、模型、native 或训练。真正执行与正常资源资格由 Root 管理。

另固定9个 finite-prefix closed Hamiltonian 例，包含两个 active limit、local、单/多 tie、负 jump、零 payoff、beta=0 和 irrational scalar；与36个有限步长结果一起形成预定516项数学检查。仍全部为未执行计划。
