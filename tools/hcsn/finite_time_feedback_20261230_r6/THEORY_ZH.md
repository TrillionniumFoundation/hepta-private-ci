# 固定连续反馈的有限时间首达与再生接口

本文件给出时间域的自包含推导。它承接已经通过的固定 BASE 金融场，不调用金融 oracle、不运行时间积分、路径或反 Laplace。Duhamel 公式、热半群和 renewal 卷积是经典工具；这里将其连接到当前固定 HCSN 场、时间窗和误差预算。已有单 q 射击资格独立推进。

## 1. 对象和条件

固定D>0、L>0、h>0、a,x0∈(0,L)，dX=b(X)dt+sqrt(2D)dW，b=epsilon g；先在首次触及0或L时杀死。b在[0,L]连续且Lipschitz，|b|≤B。估计只使用B，不使用分片导数；接受的连续多项式及其常值延拓满足这一正则性。不同金融参数盒、移动边界、时变b不属于本合同。

令τ0、τL为首次边界命中，
\[
 F_b(t,x)=P_x(\tau_0\le t,\ \tau_0<\tau_L).
\]
在t>0、0<x<L，
\[
 \partial_tF_b=D\partial_{xx}F_b+b(x)\partial_xF_b,\quad
 F_b(t,0)=1,\ F_b(t,L)=0,\ F_b(0,x)=0.
\tag{1}
\]
角点(0,0)不兼容，不能假定闭时空矩形的时间零点导数有界。下文保留t^(-1/2)空间梯度界。令S0为无漂移Dirichlet热半群，h0=1-x/L，则
\[
 F_0(t)=h_0-S_0(t)h_0,\qquad v_0(t)=\partial_xF_0(t).
\tag{2}
\]
实际计算此基准仍需要热核/谱尾资格。

## 2. 热核梯度与 Volterra 方程

将f在(0,L)奇反射再作2L周期延拓为f_odd。S0等于全空间热核与该延拓卷积。延拓保sup范数，且
\[
 p_t(z)=(4\pi Dt)^{-1/2}e^{-z^2/(4Dt)},\quad
 \int_{\mathbb R}|p'_t(z)|dz=(\pi Dt)^{-1/2}.
\]
结合杀死热核的正性，
\[
 \|S_0(t)\|\le1,\quad \|\partial_xS_0(t)\|\le(\pi Dt)^{-1/2},
 \quad\|v_0(t)\|_\infty\le L^{-1}+(\pi Dt)^{-1/2}.
\tag{3}
\]
Duhamel及其空间导数给
\[
 F_b(t)=F_0(t)+\int_0^tS_0(t-s)[bv_b(s)]ds,\quad
 v_b=v_0+K_bv_b,
\tag{4}
\]
\[
 (K_bv)(t)=\int_0^t\partial_xS_0(t-s)[bv(s)]ds.
\]
(t-s)^(-1/2)与s^(-1/2)的乘积可积，支持积分下空间微分；实际积分不能忽略这两端奇性。

设α=B/sqrt(D)，支配核k(t)=α t^(-1/2)/Gamma(1/2)。对n≥1，Beta积分给
k^{*n}(t)=α^n t^{n/2-1}/Gamma(n/2)。n=0时直接使用K_b^0=I及q_0=v0，不将普通函数公式代入Gamma(0)。因此对q_n=K_b^n v0，
\[
 \|q_n(t)\|_\infty\le Q_n(t):=
 {1\over L}{\alpha^n t^{n/2}\over\Gamma(n/2+1)}
 +{1\over\sqrt D}{\alpha^n t^{(n-1)/2}\over\Gamma((n+1)/2)}.
\tag{5}
\]
n=0即(3)。Gamma增长保证任意有限窗的加权范数sup sqrt(t)||v(t)||内收敛，无需贴现resolvent的ρ<1。
\[
 v_b=\sum_{n=0}^\infty K_b^n v_0.
\tag{6}
\]
对两解之差反复代入K，其n次支配界含Gamma分母，趋零给唯一性。代回(4)构成弱解，固定连续Lipschitz漂移的杀死扩散/最大值原理将其识别为(1)的概率解。有限截断不自动是概率分布。

## 3. 同一个前向与状态导数

定义
\[
 F^{[N]}=F_0+\sum_{j=1}^{N}U_j,\quad
 U_j(t)=\int_0^tS_0(t-s)[bK_b^{j-1}v_0(s)]ds.
\tag{7}
\]
严格有∂xF^[N]=Σ_(n=0)^N K_b^n v0。实现必须共用这些项，实际求积/舍入误差另列。
令z=B sqrt(t/D)，积分(5)得
\[
 \|U_j(t)\|_\infty\le V_j(t):=
 {Bt\over L}{z^{j-1}\over\Gamma((j+3)/2)}
 +{z^j\over\Gamma(j/2+1)}.
\tag{8}
\]
从而
\[
 \|F_b-F^{[N]}\|_\infty\le\sum_{j>N}V_j(t),\quad
 \|\partial_xF_b-\partial_xF^{[N]}\|_\infty\le\sum_{n>N}Q_n(t).
\tag{9}
\]
N≥1时两尾在0<t≤T由T处界统一控制，时间幂均非负。这只控制级数截断，不包含计算各项积分的误差。

## 4. 完全有理的 Gamma 尾

A_n=z^n/Gamma(n/2+β)在n/2+β>0时满足A_(n+2)/A_n=z²/(n/2+β)。分奇偶，对n=N,N+1和0≤r_n=z²/(n/2+β)<1，
\[
 \sum_{j\ge0}A_{n+2j}\le {A_n\over1-r_n},
\quad
 \sum_{j\ge0}(n+2j)A_{n+2j}
 \le A_n\left({n\over1-r_n}+{2r_n\over(1-r_n)^2}\right).
\tag{10}
\]
Gamma参数为整数或半整数。Gamma(m+1)=m!，
Gamma(m+1/2)=(2m)!sqrt(pi)/(4^m m!)；用sqrt(pi)>1得到纯Fraction保守界，无新特殊函数求值。

固定合同：
\[
 D=8/25,\ \epsilon=1/10,\ L=16,\ T=6/5,\ B_*=101/1000,\ N=16.
\tag{11}
\]
真实|g|≤1，保存实多项式误差≤1e−12，故两漂移都被B_*覆盖。
B_*²T/D<1/25，故z<1/5，且1/sqrt(DT)<2。以z上界1/5、BT/L=303/40000代(9)(10)，纯有理检查的事前门为：值尾<1e−15、状态导数尾<1e−15。这是解析尾预算，不是积分实验通过门。

## 5. 金融场误差

若b、tilde b均满足|.|≤B_*，delta_b=||b-tilde b||∞，则对K_b^n-K_tilde^n作有序乘积的望远镜差，每项只替换一个乘法因子，无须算子交换。得到
\[
 \|v_b-v_{\tilde b}\|_\infty
 \le{\delta_b\over B_*}\sum_{n\ge1}nQ_n(t),\quad
 \|F_b-F_{\tilde b}\|_\infty
 \le{\delta_b\over B_*}\sum_{j\ge1}jV_j(t).
\tag{12}
\]
delta_b=|epsilon|delta_g，Q、V使用共同B_*。对本固定合同的半整数/整数Gamma分母用1/Gamma≤2，并取z≤1/5、delta_b=(1/10)delta_g，可直接得到明确的保守界：
\[
 \|F_b-F_{\tilde b}\|_\infty\le{8303\over12928}\delta_g,\quad
 \|\partial_xF_b-\partial_xF_{\tilde b}\|_\infty\le{65\over64}\delta_g.
\tag{13}
\]
两式对delta_g≥0在0<t≤T统一成立。delta_g>0时分别严格小于delta_g和2delta_g；delta_g=0时两侧均为0。
由Σ_(n≥1)n z^n=z/(1-z)^2，值的系数可取
C_F=[2(1/10)/(1-1/5)^2][T/L+(1/5)/B_*]=8303/12928；
导数系数可取
C_v=[2(1/10)/(1-1/5)^2][2/L+1/D]=65/64，其中sqrt(T/D)<2。
这些粗有理界无需数值积分或重跑原预算程序。可保守使用原FIELD total误差；无需由13点诊断外推。

同一有序乘积求导给固定D/L下有界C1漂移参数方向的敏感度级数。不覆盖D、边界位置或非光滑参数化，也未资格数值梯度。实数解析可微与离散浮点映射可微分开。

## 6. 有限不应期 renewal 卷积

令μ_x为τ0<τL的缺陷首达测度，CDF为F_b(.,x)。初始x0，每次命中0后等待h再从a重置；一旦到L则吸收。正起始距离使τ0无0原子。
\[
 M_L(T)=\sum_{k\ge0}
 (\mu_{x0}*\mu_a^{*k})([0,T-kh]).
\tag{14}
\]
kh<T才可能非零。T≤6/5、h=1/5时最多k=0,...,5共6项。一般反馈g没有“多个首达距离相加”的恒等式，需要真正卷积。

若近似也是无0原子的非负次概率测度，CDF统一误差δ0、δa，与质量≤1的测度卷积不会放大CDF sup误差；逐因子望远镜给
\[
 |M_L(T)-\widehat M_L(T)|\le
 (K+1)\delta_0+K(K+1)\delta_a/2=6\delta_0+15\delta_a.
\tag{15}
\]
同一δ时21δ。这是累计事件数界，瞬时current另需时间导数资格。

最终累计计数门必须分配总误差。若目标为eta，则至少要求
E_total≤6 delta_0+15 delta_a+E_convolution+E_upper≤eta，
其中每个delta_x需计入C_F delta_g、级数尾、热核、求积、求值舍入及任何测度修复误差；各项应定义为互不重复的来源。
在相同CDF预算delta下，必须满足delta≤(eta-E_convolution-E_upper)/21，再向各来源分配。
两个CDF各通过1e-12只给renewal部分≤21e-12，不能直接宣布最终1e-12；既有金融场的单项门也不能自动继承为最终门。

有限Volterra截断不保证正性/单调性，不能自动套(15)。合法后续方案是独立资格非负首达测度；或对有界变差有号近似证明总变差≤M≥1，此时保守替换为
Σ_(k=0)^K(δ0+kδa)M^k。
若采用时间单调化/投影修复，须另列其实现、成本与参数可微性。训练前向中没有暗中加入未声明的不可微修复。

## 7. 有限窗半轴截断

半轴采用已声明延拓并保持b≥-B_*。两模型在有限域第一次上撞L前相同；其后半轴模型增加的事件数至多是从L开始的剩余时间计数。1维比较及再生给
\[
 0\le M_\infty(T)-M_L(T)\le M_{-B_*}(L,T)
 =\sum_{kh<T}F_{-B_*}(L+ka,T-kh).
\tag{16}
\]
只对第一次上吸收计费，不逐步重复。对d>B_*t，
Phi(-z)≤exp(-z²/2)/2和常漂移首达两项给
\[
 F_{-B_*}(d,t)\le\exp[-(d-B_*t)^2/(2\sigma^2t)].
\]
d≥16、t≤6/5、σ=4/5时指数绝对值>160，因此
(16)<6e^(-160)<6/140^32<1e−67。最后一步只需e^5有限正Taylor和>140。
它小于无限时间贴现尾是因为对象和时间窗不同，不替代射击Laplace或参数梯度的尾。

## 8. 执行边界

本增量只有推导和固定有理预算检查，未运行时间/空间积分。
待完成：基准热核/谱尾与奇性时间积分；完整Volterra项的连续余项；同一实际前向的导数；renewal正性/总变差和卷积；不依赖完整节点真值表的全成本比较。
1e−15级数尾不等于最终求解器精度，也不建立训练提速或多模态能力。

相关固定证据：
- ../financial_feedback_field_20261230_r4/RESULTS_ZH.md
- ../continuous_feedback_shooting_20261230_r5/THEORY_ZH.md
- ../continuous_feedback_resolvent_20261230_r4/THEOREM_ZH.md
- ../free_boundary_renewal_network_20261230_r2/STATE_FLOW_ZH.md

2026-12-31 独立推导复审见 [独立审查](../../../research/hcsn_stem_weight_programming_20261231/FINITE_TIME_THEORY_INDEPENDENT_REVIEW_20261231.md)。本次补充了零误差、卷积索引、Gamma尾条件与最终误差分配；原冻结算术输出保持原身份，未新增模型、求积或solver执行。
