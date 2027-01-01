# 连续时间 First-Passage、Reset 与全局 NDU 的截断桥

日期：2026-12-31，America/New_York。修订 r2：明确 simple reset 与批量跳跃的平方补偿条件，并区分内部 reset 与吸收外部值。原 r1 和独审反例保留。本文为解析推导，未执行模型、head、梯度、随机样本或原生代码。它补充离散时间 FIRST_PASSAGE_RESET_TRUNCATION_BRIDGE_ZH.md，不把整数时步常数直接移植到连续时间。

## 1. 固定对象与合法截断

在同一概率空间、滤过、信息与费用规则下固定合法策略 π。令 τ∈[0,∞] 为真实吸收/终止时刻，ρ>0 为实际目标使用的折扣率。假设渐进可测运行收益满足 |r_t|≤R，终止支付满足 |g_τ|≤G。定义

\[
Y_\tau=\int_0^\tau e^{-\rho t}r_t\,dt
+\mathbf1_{\{\tau<\infty\}}e^{-\rho\tau}g_\tau.
\]

τ=∞ 时终值项为 0；有界运行收益保证积分绝对收敛。合法截断 C_Tπ 在 τ≤T 时与原策略相同；在 τ>T 时执行原任务允许的强制停止，其支付 h_T 是 F_T 可测且 |h_T|≤G：

\[
Y_T=\int_0^{\tau\wedge T}e^{-\rho t}r_t\,dt
+\mathbf1_{\{\tau\le T\}}e^{-\rho\tau}g_\tau
+\mathbf1_{\{\tau>T\}}e^{-\rho T}h_T.
\]

两条路径在 T 前共享状态、观测、收益与费用。若强制停止不是原动作、需额外费用或改变此前轨迹，必须先修改上述对象再给界。内部 reset 仅改变状态及后续法则，不自动等于 τ。

记 C=R/ρ，H=max{C,G}。则 |Y_τ|,|Y_T|≤H，因为 C(1−e^{-ρs})+Ge^{-ρs} 是 C 与 G 的凸组合。若 NDU 接口要求非负收益，可共同平移 H，所需区间长度为 2H。

## 2. 连续时间的精确统一残差常数

在 {τ>T} 上令 x=e^{-ρ(τ−T)}；τ=∞ 时 x=0，有限 τ>T 时 0<x<1。相减给出

\[
|Y_\tau-Y_T|
\le e^{-\rho T}\{C(1-x)+Gx+G\}
=e^{-\rho T}\{(C+G)+(G-C)x\}.
\tag{1}
\]

因此

\[
B_{\rm ct}=\max\{C+G,2G\},\qquad
|Y_\tau-Y_T|\le e^{-\rho T}B_{\rm ct}\mathbf1_{\{\tau>T\}}.
\tag{2}
\]

这是仅依据 R、G、ρ 的最佳统一常数（允许极限意义）。C≥G 时，取运行收益 +R、强制支付 −G，并令剩余时间趋于无限，残差趋于 C+G。G>C 时，原终值 +G、强制终值 −G，且剩余时间趋于 0，残差趋于 2G。C=G 时 (1) 与 x 无关。这一最优性允许不同合法任务达到上界，不表示某个既定任务允许独立选择 g、h 符号。

离散剩余时间至少一格，x≤γ；连续时间的 x 可任意接近 1。因此离散常数 max{C+G,R+(1+γ)G} 不能直接使用。R=0、原终值 +G、强制终值 −G、剩余时间趋于 0 就给出连续极限 2G。

若 r∈[0,R] 且 g,h∈[0,G]，剩余原支付位于 [0,H]，强制支付位于 [0,G]，所以可用 B_same=H。三者同为非正时乘 −1 得同一界；混合收益与损失不满足此条件。

## 3. 尾概率、剩余拉普拉斯变换和 Wasserstein 界

定义

\[
q_T=P(\tau>T),\quad
\ell_T(s)=E[e^{-s(\tau-T)}\mathbf1_{\{T<\tau<\infty\}}],
\quad s>0.
\]

令 a=C+G、b=G−C。相同路径构成合法耦合，由 (1) 得

\[
W_1(\mathcal L(Y_\tau),\mathcal L(Y_T))
\le e^{-\rho T}\{a q_T+b\ell_T(\rho)\},
\tag{3}
\]

\[
W_2(\mathcal L(Y_\tau),\mathcal L(Y_T))^2
\le e^{-2\rho T}\{a^2q_T+2ab\ell_T(\rho)+b^2\ell_T(2\rho)\}.
\tag{4}
\]

右侧分别为非负随机上界的一阶、二阶矩，不假设 τ 与终值独立。(4) 允许用两个 resolvent 得到比单一尾概率更紧的预算。粗界为

\[
W_1\le e^{-\rho T}B_{\rm ct}q_T,\qquad
W_2\le e^{-\rho T}B_{\rm ct}\sqrt{q_T}.
\tag{5}
\]

若 b<0，(3)、(4) 的 ℓ_T(ρ) 系数为负，保守上界必须使用这一项的下界。b² 项始终用 ℓ_T(2ρ) 的上界。若可靠区间运算给出负的二阶矩上界，输入界或实现有错，不能以 max(0,·) 隐藏。

标准 NDU 中间目标为

\[
F(P)=m(P)-\beta\Delta
\bigl(\sqrt{1+\mathrm{Var}(P)/\Delta}-1\bigr),
\quad\beta\ge0,\ \Delta>0.
\]

已有全局二阶 Wasserstein 界 L=sqrt(1+β²Δ)，因此

\[
|F(\mathcal L(Y_\tau))-F(\mathcal L(Y_T))|
\le L e^{-\rho T}B_{\rm ct}\sqrt{q_T}.
\tag{6}
\]

这是 F 的误差，不自动等于单调变换 G(U)=F 后 U 的误差；若需 U 的数值界，须另给 G 的逆 Lipschitz 常数。单调性本身只保持最优策略集合。

## 4. 固定有限状态连续时间链：两个 resolvent

对固定平稳策略，令 A 为真实存活状态上的有限维 killed subgenerator：非对角元非负，A1≤0。k=−A1 为实际吸收率，μ 为初始存活状态分布（可为次概率）。

\[
q_T=\mu e^{TA}\mathbf1,\qquad
\ell_T(s)=\mu e^{TA}(sI-A)^{-1}k.
\tag{7}
\]

证明：μe^{TA} 是 T 时仍存活的未归一质量，剩余吸收密度为 e^{tA}k；积分 e^{-st}e^{tA}k 即得 (7)。s>0 时 resolvent 存在，即使有永不吸收的闭合类；该类对 q_T 有贡献，对 ℓ_T(s) 贡献为 0。代入 s=ρ、2ρ 得 (4)。

A 必须包含内部 reset 的实际转移；错误地把内部 reset 出流计入 k 会虚构吸收率。含 reset 支付时还要在运行/跳跃收益对象中真实计账；本节原式只覆盖第 1 节声明的积分收益及终值，不暗含无界的额外跳跃报酬。

一般适应策略不能共用固定 A。时间非齐次策略需要相应演化算子；历史策略需在充分状态上建模。有限 hidden state 本身不保证控制器的 belief/收益状态有限个。

## 5. 一般 killed semigroup 与连续状态 Reset

固定策略与真实停止规则下，若扩展状态构成非爆炸强马尔可夫过程，定义

\[
P_t^k f(x)=E_x[f(X_t)\mathbf1_{\{t<\tau\}}],
\quad R_s^k f=\int_0^\infty e^{-st}P_t^k f\,dt.
\]

令 h_s(x)=E_x[e^{-s\tau}\mathbf1_{\{\tau<\infty\}}]。逐路径积分并取期望得

\[
h_s=\mathbf1-sR_s^k\mathbf1,\quad
q_T=P_T^k\mathbf1(x),\quad
\ell_T(s)=P_T^k h_s(x).
\tag{8}
\]

强马尔可夫性用于最后一式。X 未包含合法信息、剩余额度、累计收益等闭合所需变量时，不能用此式替代真实过程。

带内部跳跃 reset 的扩散可有形式生成元

\[
\mathcal L f(x)=b(x)\cdot\nabla f(x)
+\tfrac12\mathrm{tr}(\sigma\sigma^\top(x)\nabla^2f(x))
+\lambda(x)\int[f(\mathcal R(x,\xi))-f(x)]\,\nu_x(d\xi).
\tag{9}
\]

令存活域为 D。式 (9) 的内部 reset 版本要求核支撑满足 R(x,ξ)∈D；τ 对应真实吸收边界。若允许跳跃直接离开 D 并触发吸收，求 h_s 的非局部方程必须使用外部吸收值 h_s=1，再与内部值一起计算积分；不能误用外部值为 0 的 killed 测试函数生成元。在适当正则性、吸收边界规则下，h_s 是概率表示的有界解，满足 (L−s)h_s=0，吸收边界值 1。无界域还需与概率表示一致的解类别/边界条件；仅写 PDE 不足以宣称唯一。必须验证系数、边界、reset 核及 stopping rule 的实际身份。

## 6. 统一尾界需要所有 continuation 的保证

单个策略 τ<∞ a.s. 不提供策略类统一收敛速度。一个充分条件是：对每个可达存活状态及每段已存活历史之后的合法 continuation，条件期望剩余吸收时间均≤M，其中 0<M<∞。条件 Markov 不等式给每经过 2M 时间仍存活的概率≤1/2；归纳得

\[
\sup_\pi P^\pi(\tau>T)\le2^{-\lfloor T/(2M)\rfloor}.
\tag{10}
\]

策略类须允许对应 continuation。仅在初始点有 Eτ≤M 不足以推出 (10)。

可用共同 Lyapunov 函数 V 验证条件：在真实存活域 0≤V≤M，在吸收边界非负，所有允许控制 a 满足 L^aV≤−1。若 V 属于相应生成元/扩展生成元的有效域，停时 Dynkin 公式及局部化/极限交换合法，则

\[
E[V(X_{\tau\wedge t})]+E[\tau\wedge t]\le V(x)\le M.
\]

非负性及单调收敛给 Eτ≤M；同一条件在每个可达状态和 continuation 下成立时，再得 (10)。L^aV 必须包括真实内部 reset。若 reset 可无限延后停止，可能不存在这种共同 V，不能假定其存在。

## 7. 有限规划与全局差距

设 Π_T 是原任务允许、至迟 T 停止的策略子类，Π 为原合法类，且存在合法 C_T:Π→Π_T⊂Π。令 Ω_T 为统一的 (6) 右侧。若 π_hat∈Π_T 且

\[
\sup_{\pi\in\Pi_T}F(\pi)-F(\widehat\pi)\le\eta,
\]

则原任务差距≤η+Ω_T，因为

\[
\sup_{\pi\in\Pi}F(\pi)
\le\sup_{\pi\in\Pi}F(C_T\pi)+\Omega_T
\le\sup_{\pi\in\Pi_T}F(\pi)+\Omega_T.
\]

若只以截断分数选择未截断 full policy，然后部署完整路径，比较最优者与所选者各需一项误差，一般为 η+2Ω_T。模型 W2 误差、F32 写入及数值比较区间另计，不能由未知 η 包办。

连续时间的有限 horizon 不意味着有限策略树，动作时刻及观测仍可能连续。现有 1,446 个 H=3 树的完备性来自另外固定的离散动作/观测信息结构，不由本节推出。

## 8. Reset 的跳跃成本须另行计账

每次 reset 若产生额外支付 c_t(ξ)，完整收益应加点过程积分。设标记计数测度 N 的可预测补偿测度为 λ_tν_t(dξ)dt，0≤λ_t≤Λ、|c_t(ξ)|≤K，ν_t 为概率核，c 可预测，过程非爆炸，且每时刻至多一个 mark，即 N({t},Ξ)≤1。这个 simple 条件保证平方跳跃等于逐 mark 平方之和；有界总强度本身不保证这一点。截断前跳跃支付逐路径共享。遗漏部分为

\[
J_T=\int_{(T,\tau]}\!\!\int e^{-\rho t}c_t(\xi)N(dt,d\xi).
\]

补偿鞅分解及 L2 等距给

\[
\|J_T^{\rm mart}\|_2^2
\le K^2\Lambda\int_T^\infty e^{-2\rho t}P(\tau\ge t)\,dt
\le K^2\Lambda e^{-2\rho T}q_T/(2\rho).
\]

有限变差部分路径上满足

\[
|J_T^{\rm drift}|
\le (K\Lambda/\rho)e^{-\rho T}\mathbf1_{\{\tau>T\}}.
\]

由 L2 三角不等式，原 (5) 扩展为

\[
W_2\le e^{-\rho T}\sqrt{q_T}
\left[B_{\rm ct}
+K\left(\sqrt{\Lambda/(2\rho)}+\Lambda/\rho\right)\right].
\tag{11}
\]

无需 reset 与终止独立。吸收那一跳若已计入 g，积分须排除同一支付，避免双计；强制停止的额外成本纳入 h 的真实界。Λ、K 须为真实全域约束，不能用观察最大值替代。

随机跳跃数量使确定性支持 [-H,H] 一般失效；(11) 是 W2 结果，不能沿用原有界支持 TV 结论。若 reset 由边界触发而没有有界 dt 强度，本节不适用，须直接控制计数测度的二阶尾部。


批量 reset 的一般化：将同一时刻的全部支付聚合为一个标量跳跃过程 A=M+B。若其补偿鞅满足 d⟨M⟩_t≤Vdt，有限变差补偿满足 |dB_t|≤Ddt，且上述界在真实过滤下成立，则同一证明给遗漏支付的 L2 界

\[
\|J_T\|_2\le e^{-\rho T}\sqrt{q_T}
\left(\sqrt{V/(2\rho)}+D/\rho\right).
\tag{11a}
\]

因此用 V、D 版本替代 (11) 的 K、Λ 部分可覆盖同时多次 reset。simple 有标记过程取 V=K²Λ、D=KΛ。仅有每 mark 上界和平均总强度不够：每个率 1/8 的 Poisson 时刻同时产生 8 个单位支付，总 mark 强度仍为 1。取 ρ=1、T=0、τ=∞，聚合折扣收益均值为 1、方差为 4，L2 范数为 √5，超过错误套用 simple 常数所得 1+1/√2。该反例为解析计算，没有执行新模拟。

## 9. 零折扣与实际应用缺口

ρ=0 时 C=R/ρ 与上述折扣常数不适用。对不含额外跳跃支付的原对象，若 τ<∞ a.s. 且剩余时间有二阶可积尾部，同一耦合给出

\[
W_2\le R\|(\tau-T)_+\|_2+2G\sqrt{q_T}.
\tag{12}
\]

统一误差需要策略类的统一平方尾可积性；仅有统一 q_T→0 不足以控制无折扣累计收益。若已有统一几何尾如 (10)，可再积分给剩余时间二阶矩界。跳跃成本仍须另行计账。

本证明没有为 HeptaTrader 选择方便的折扣率或假定费用为零。真实系统仍需支付/成本、实际吸收和内部 reset、合法强制停止、观测与控制滤过、统一尾部或真实生成元，以及有限规划到原参数预算的可实现映射。解析证明本身不是模型质量提升或生产采用。
