# 吸收 Poisson 单活节点：固定有限时域实现

## 1. 新模型与原字来源

本包是 `ndu.modal4.absorbing-poisson.finite-horizon.v1`。作者只复制固定原字、读取源码、做 AST/compile 与封包；没有导入或运行候选、实例有理求值、risk、QP、ODE、模型、目标、H 或 Git。原局部 adapter、B2、text v2、N7 和原失败记录不改。首次实际由 root 决定。

输入仍是旧 B2 shared phase 的 P18_08、P31_06 两个已曝光 development rows。`inputs/B2_RESULT.original.json` 固定为 1,311,551 bytes / SHA256 `1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a`。原 jump_input、jump_model、resource_port、rate_solve、risk、QP、strict exp 逐字继承。读取完整原 JSON，保留 static15 与四模态各两 paid 输出的原 hard joint Fraction、两原子 law、费用和身份；不用后来 text v2/N7 的数值修改输入。

现金坐标保持局部 adapter 原定义：

\[
C=\mathrm{static}_{15}+\mathrm{critic},\quad
c_m=\mathrm{dynamic\_root}+\mathrm{current}_m+\mathrm{terminal}_m-\mathrm{static}_{15},
\]
\[
Y_{mj}=G^{gross}_{mj}-c_m,\quad G_0=G^{gross}_{stop15},\quad
\text{reported utility}=u-C.
\]

\(Y_{mj}-C\) 与原同分支完整净收益精确相同，由旧输入/model 函数核对。这不表示新递归 utility 等于原 cubic C0。耗散作用于内部 u；若另改净坐标 y，必须同时改为 \(-\rho(y+C)-\kappa(y+C)^3\)。本版不做该坐标变换。旧 event/current/terminal 费已在 Y 中扣一次，不再放入 running driver。新 \(\frac12\sum r_m^2\) 是单独声明的 opportunity-time rate cost，不冒称原硬件价格已校准。

只有 alive 和八个吸收终点；首次事件后停止 driver，无事件则在 T 输出 G0。控制是各模态独立标记时钟的非负强度，不是一次 categorical action 概率。law、payoff、偏好、控制集、时间单位在整个递归中固定。

## 2. 递归方程与资源

两个正原子 F64 词先视作精确二进制有理数，再除以原总质量。使用同一 normalized law，不把 native 归一后机器字或 covariance=1 当作精确 law。系数是同一 root 的公开 JSON F64 重编码词，与原六个 native input words 的来源区分。

\[
a_m(u)=\sum_jw_{mj}(Y_{mj}-u),\quad
v_m(u)=\sum_jw_{mj}(Y_{mj}-u)^2,\quad g(s)=-A\tanh^2\sqrt{s}.
\]

v 是非中心二阶跳幅，不是条件方差。条件 payoff 确定时，随机等待的补偿跳变仍有该二阶强度。

新增明确准入 k=u_cap=d=1、B=1：

\[
\mathcal C=\{r\in[0,1]^4:\sum r_m\le1\},\quad
J(u)=\max_{r\in\mathcal C}\{r\cdot a(u)-\tfrac12\|r\|^2+g(r\cdot v(u))\},
\]
\[
H(u)=J(u)-\rho u-\kappa u^3,\quad U'(s)=H(U(s)),\quad U(0)=G_0,\quad s=T-t.
\]

资源仍取原18轴 prefix/controller/finish/branch/fixed_limits。每轴 residual 是四个 branch 工作量的最大值；每支 q_step=16 且 residual q_step=16，因此 k=1，其余轴比值≤1。实际返回仍须核新增容量门。\(\sum r\le1\) 来自 budget，不是把四个 cap 的和4改写为1。推荐 witness 另逐18轴验证 \(\sum_m work_{m\ell}r_m\le remaining_\ell\)。这不是整台机器的并发调度或实测时间保证。

零速率是等待，正 u 仍耗散；本方程不含任意时刻的即时 Stop。报告原同现金坐标 Static15 只是分列，不自动合并、采用或声称改善。

## 3. 固定时域与两个共同域

预先固定 \(T=1/4,N=4,h=1/16\)，是无量纲机会时间，不冒称四分之一秒。新增实际准入为

\[
0\le\rho\le1/8,\quad0\le\kappa\le1/16,\quad0\le A\le1/4.
\]

这些上界对照原偏好源的声明域，但运行时核精确 F64 词，不借普通浮点 sigmoid 证明实数端点。payoff/Stop/common≤512 bit、law≤128 bit、系数为≤64 bit dyadic。未满足真实失败，不更换参数。

先保存原 `poisson_bounds.build_contract` 的完整紧盒返回，再生成带新 profile 和父返回 pin 的 expanded contract；原返回不变。

\[
I=[-1/4,1],\qquad J=[-13/16,1].
\]

I 包含0、全部 Y 和 G0。下端 idle 使最优 H 向内，上端全部控制向内，故 I 是最优不变盒。任意策略不能借 idle 保证同一下界。独立共同策略下解为

\[
L_{all}(s)=-1/4-s(A+C_{max}),\quad C_{max}=\tfrac12\sum d_m\bar r_m^2=2.
\]

所以 \(L_{all}(T)\ge-13/16\)。Cmax=2 是明确安全松界，没有暗改旧 helper 为 simplex 上更紧的1/2。全部固定可行策略与最优解均在 J。

由原风险证明 \(-A\le g'\le0,\ 0\le g''\le4A/3\)。对含全部比较值与 payoff 的盒 [l,b]，若 \(2A(b-l)\le1\)，

\[
\partial_{Y_{mj}}h_r=r_mw_{mj}[1+2g'(S)(Y_{mj}-u)]\ge0,\quad -K\le h'_r\le-\rho.
\]
\[
K=\Lambda(1+2AD)+\rho+3\kappa M^2,\quad
M_H=\Lambda D+C_{max}+A+\rho M+\kappa M^3.
\]

本加强域 \(\Lambda=1\) 给

\[
K_I\le31/16,\quad M_I\le59/16,\quad K_J\le71/32,\quad
1-2A\operatorname{diam}(J)\ge3/32.
\]

因此 \(hK_I\le31/256<1/8\)，单步流误差

\[
R_h=K_IM_Ih^2/2\le1829/131072<1/64.
\]

N=4 是满足选定先验 \(hK_I\le1/8\) 的最小整数，不是看结果增点。若暂忽略 oracle 宽度，四步区间的累计流余项≤\(8R_h\le1829/16384\)。实际还包括 oracle 和舍入；不能只报此先验项。

## 4. 表示误差、严格风险与局部全域解

每个新 u 都精确重算 a(u)、v(u)。继承 nearest-Q24、tie 向正无穷，故每坐标误差≤2^-25。两能量非负、\(|g'|\le A\)，

\[
E(u)=\sum_m\bar r_m(|a_m-\hat a_m|+A|v_m-\hat v_m|)
\le4(1+A)2^{-25}
\]

是每个可行控制的一致误差。完整 E 与原 moment 都保留。nominal 解不冒称 exact-input 解，grid gap 也不是完整误差。

逐字继承的 `rate_solve.solve` 对正能量用33节点，零能量用原解析1节点分支。每节点的原 risk、QP、候选 risk 全部单独保留，包括192-bit sqrt、两次 strict exp、风险范围交、QP exact primal/dual/KKT。全域 upper 使用网格曲率余项、相邻 cell upper、quadratic upper，和 E 组合后给 true J 下上界及同一 feasible witness 的 true objective lower。局部驻点不能替代全局 upper。

未改256-bit QP 或192-bit risk 门。本固定域还给适用性解释：\(|a|\le5/4,v\le25/16\)，正 Q24 grid 能量≥2^-29。grid 上 gp 的 dyadic/解析交端点分母整除 \(3\cdot2^{192}\)，QP marginal 分母整除 \(3\cdot2^{216}\)，量值小，所以 word<256 bit。k=d=1 的 exact active-set price 最多再除自由坐标数 n≤4；候选正能量分母至多 \(12\cdot2^{240}\)，离192-bit sqrt 下界为0的危险尺度 \(2^{-384}\) 有余量。原函数仍核实际门，这个源级证明不替代运行返回。

原输入 Fraction 不要求 Q24。512-bit payoff/Stop、128-bit归一 law 和之后 outward192 的 value 限制分母增长；moment 新存储门8192 bit、E≤32768 bit。原 helper 的4096-bit输入门不放宽：进入它的 J bounds、feasible lower 先固定192bit向外舍入，完整 exact J 返回在前。超界真实失败，不增加 int limit、bit、节点或另换数据。所有 typed Fraction descriptor 仍必须通过原完整回读门。

## 5. Interval Euler 与真实持有策略

当前 \([l_k,b_k]\subset I\) 时，解左、右与精确中心 \(z_k=(l_k+b_k)/2\)。首格三个值相同，只复用一个完整返回；以后因 R_h>0、严格 hK<1 和非退化 I 保持正宽，每格三个点。两行各1+3+3+3=10 oracle。没有跨格缓存或用旧 anchor 解冒充新点。

先保存 J 原 bounds 和所选 witness lower，再 lower 向下/upper 向上到192bit。原 `h_from_solver` 减一次 exact \(\rho u+\kappa u^3\)；原返回先存，随后显式与已证 \([-M_I,M_I]\) 相交，空交拒绝。

\[
[l_{k+1},b_{k+1}]=[l_k+hH^-(l_k)-R_h,\ b_k+hH^+(b_k)+R_h]\cap I.
\]

原 `interval_euler_step` 返回先存，再 outward192 与已证 I 相交。raw/outward/intersection/扩张/width bound 全保存；每步额外宽度≤2^-191。此相交用分析证明的不变盒，不是隐去失败的经验 clip。

每个完整 remaining-time cell 持有同一中心 z_k 的 feasible witness。中心无额外舍入，\(E_k=(b_k-l_k)/2\) 已包括此前全部区间误差。true gap \(\delta_k\) 包含 Q24 E、risk/exp/QP 宽度、grid 项和 J 向外舍入。最优轨迹速度取 I 的 M_I，策略比较取 J 的 K_J，不能混用。

\[
D_{k+1}\le\frac{D_k}{1+\rho h}
h[\delta_k+(K_J-\rho)E_k]
\tfrac12(K_J-\rho)M_Ih^2,\quad D_0=0.
\]

调用原 `held_policy_loss_step(...,mode='dissipative')` 后完整保留，再把 D 上舍入192bit作为下一格输入。J 单调门未过就拒绝，不自动换增长公式或扩域。保存 witness 的18轴工作、原 solver return 及持有区间。

最终最优 \(U(T)\in[l_N,b_N]\)，真实指定策略 W 满足 \(0\le U-W\le D_N\)，因此

\[
W(T)\in[l_N-D_N,b_N]\cap J.
\]

空交拒绝，两个最终区间都只扣同一 exact C。不需要另数值解 policy ODE，也不以点估计冒充策略实际收益。日历策略按反 remaining-time 顺序返回，第k格对应 \([T-s_{k+1},T-s_k)\)。

## 6. 实际结论范围

若将来成功，将得到两行固定新模型的完整有限时域 value enclosure、可行分段常速率策略和其真实 regret 上界。不要求 gap 很小、不据改善与否定义成功、不声称 exact optimal feedback、原 full-generator 最优、硬 codec 梯度、未见数据泛化或实测硬件价格。

数学先验不保证 Python、磁盘 fsync、归档能在预算内完成。任何资源/格式/条件失败必须保留 requested/returned/retained 区别和原成功前缀；不重试、不换数据、不增 N 或精度。全流程仍未执行。
