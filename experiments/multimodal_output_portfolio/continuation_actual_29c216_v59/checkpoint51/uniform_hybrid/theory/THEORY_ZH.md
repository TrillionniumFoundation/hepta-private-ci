# 概率约束混合 NDU：零强度边界上的统一控制极限

状态：新数学推导，尚待独立同行复核；未执行项目、数学求值器或模型。本文保留四份父稿原字，具体身份见 PARENT_READSET.json。

父 ed9a1282 已给固定参数的混合扩散/有限强度跳跃生成元，父 48a56e4d 已给含最优球内余量的误差界。本稿新增一个全参数标量方程，消去统一误差界中对最小正风险参数、最小正跳跃强度、最小正主体概率的依赖。第二部分把父 6afc6650 的有限 fuel 比较与网格证明接到真正概率约束的跳跃生成元；原 signed 平方根公式只在其原合法域内与本稿相同。

## 1. 单步算子与零名义质量

对有限概率 p、h>0、β≥0，定义

\[
G^+_{h,p,\beta}(v)=
\min_{\substack{q\ge0,\ \sum q=1,\ q\ll p\\
d_p(q)\le h\beta^2}}
\left\{\sum_iq_iv_i+h\beta-\sqrt h\sqrt{h\beta^2-d_p(q)}\right\},
\qquad
d_p(q)=\sum_{p_i>0}\frac{(q_i-p_i)^2}{p_i}.
\tag{1}
\]

q≪p 表示 p_i=0 时 q_i=0。所有零名义坐标先删除再计算分母。β=0 时 q=p，算子就是名义均值。有限可行域非空且紧，目标连续，极小值取得。

每个候选目标关于 v 的线性系数是概率，因此 G+ 在整个实值空间保序、现金平移且对 sup 范数非扩张。常数输入满足 G+(c1)=c。这里没有 β·range(v)≤1 的值盒限制；也没有使用 signed q 或 clip 后归一化。

固定有限主体索引 k 与跳跃索引 j，允许 π_k≥0、λ_j≥0，满足

\[
\sum_k\pi_k=1,\qquad \sum_k\pi_kz_k=0,\qquad
\Lambda=\sum_j\lambda_j,\quad
\kappa=\sum_k\pi_kz_k^2.
\]

零 π 坐标和零 λ 坐标按上述约定删除；λ_j=0 强制 μ_j=0。主体 η 只在正 π 坐标上识别。定义

\[
N(\eta,\mu)=\sum_{\pi_k>0}\pi_k\eta_k^2+
\sum_{\lambda_j>0}\frac{(\mu_j-\lambda_j)^2}{\lambda_j},
\]

\[
\mathcal F_\beta(z,r;\pi,\lambda)=
\min_{\substack{\sum\pi\eta=0,\ \mu\ge0\\N\le\beta^2}}
\left\{\sum_k\pi_k\eta_kz_k+\sum_j\mu_jr_j+
\beta-\sqrt{\beta^2-N}\right\}.
\tag{2}
\]

删除零坐标后的有限可行域非空且紧。β=0 时 η=0、μ=λ，故 F_0=Σλr。本文允许没有跳跃、全部跳跃名义强度为零，以及部分最优 μ 为零。

## 2. 一个标量方程给出全部支持集

置

\[
A=1+\kappa+\sum_j\lambda_jr_j^2,\qquad
\Psi(\tau)=\tau^2(1+\kappa)+
\sum_j\lambda_j\min\{\tau r_j,1\}^2,\quad \tau\ge0.
\tag{3}
\]

这里 r_j<0 时 min{τr_j,1}=τr_j，平方仍随 τ 非减。每个正 r 项达到阈值后保持常数；τ²(1+κ) 严格递增。因此 Ψ 连续、严格递增，Ψ(0)=0，且趋于无穷。

**定理 1。** 存在唯一 τ≥0 使 Ψ(τ)=β²。β=0 时 τ=0；β>0 时

\[
\frac{\beta}{\sqrt A}\le\tau\le\beta,\qquad
\eta_k^*=-\tau z_k\ (\pi_k>0),\qquad
\mu_j^*=\lambda_j(1-\tau r_j)_+.
\tag{4}
\]

这些变量给出式(2)唯一的有效坐标极小点，并且

\[
\beta^2-N(\eta^*,\mu^*)=\tau^2,\qquad
\mathcal F_\beta=
\beta-\tau(1+\kappa)+
\sum_j\lambda_jr_j(1-\tau r_j)_+.
\tag{5}
\]

**证明。** β>0 时，任一球边界点与 (η,μ)=(0,λ) 作向内凸组合，线性目标变化为 O(ε)，新增负根式改善为正的 O(√ε)，故极小点严格在球内。内球罚项 β−√(β²−N) 在有效欧氏坐标 (√π η,(μ−λ)/√λ) 上严格凸；可行域凸，极小点唯一。

令 τ=√(β²−N)>0。主体驻点加 Σπη=0 的乘子给 η=−τ(z+constant)；Σπz=0 强制 constant=0。对 μ≥0 的 KKT 条件给 μ_j=λ_j(1−τr_j)_+。在 μ_j=0 时，边界导数 r_j−1/τ≥0；等号允许留在零支持侧。代入 N 恰得 Ψ(τ)=β²。

反向由该方程构造的点有 N=β²−τ²<β²，并满足全部 KKT 条件；严格凸性给全局唯一最优。由于

\[
\tau^2\le\Psi(\tau)\le A\tau^2,
\]

得到式(4)两侧界。最后直接代回目标得到式(5)。β=0 从唯一可行点单独计算，与式(5)的 τ=0 连续表达一致。证毕。

因此完整支持由 τr_j<1 决定；等号处 μ_j=0。不能用这一极限强度支持代替有限 h 概率算子的实际支持。

式(3)还证明 F 对有限参数 (π,z,λ,r,β) 连续，包括 λ_j→0、π_k→0 和 β→0：根有界于 β，任意收敛参数序列的根子列极限满足同一连续标量方程，其唯一性确定整个根序列；式(5)随后给连续性。主体零概率坐标不产生额外有效自由度。

## 3. 不依赖最小正概率的全控制误差界

考虑任意参数族 θ，其索引数固定有限，且统一满足

\[
0\le\beta\le B,\quad \Lambda\le L,\quad
|z_k|\le Z,\quad |a_k|\le A_0,\quad |r_j|\le R.
\tag{6}
\]

没有要求 β、正 λ、正 π 的共同正下界。记

\[
\bar A=1+Z^2+LR^2,\qquad \bar M=L+B\sqrt L.
\tag{7}
\]

设

\[
p_k^h=(1-h\Lambda)\pi_k,\quad p_j^h=h\lambda_j,
\]

\[
v_k^h=V+\sqrt h\,z_k+h a_k+\rho_k^h,\qquad
v_j^h=V+r_j+\rho_j^h,
\tag{8}
\]

并且对整个参数族一致有 |ρ_k^h|≤h ε_b(h)、|ρ_j^h|≤ε_j(h)。取 h 满足

\[
hL\le\tfrac12,\qquad 4hL\bar A\le1,\qquad
1-h\bar M-\sqrt h\,BZ>0.
\tag{9}
\]

L=0、B=0 等端点直接代入这些不等式，不除以零。统一有界参数总能选择足够小的正 h。

**定理 2。** 记 ā=Σπa，

\[
E_h=h\bar M A_0+\sqrt h\,BA_0+
\epsilon_b(h)+\bar M\epsilon_j(h).
\]

则对式(6)的全部参数，

\[
-E_h\le
\frac{G^+_{h,p^h,\beta}(v^h)-V}{h}
-\bar a-\mathcal F_\beta
\le E_h+2hLB\sqrt{\bar A}.
\tag{10}
\]

因此 ε_b(h),ε_j(h)→0 给出全参数一致局部极限；两余项为 O(√h) 时，归一化误差为 O(√h)。同一控制集合上取 sup 保留相同误差界。

**证明。** 对任意有限问题可行 q 写

\[
q_j=h\mu_j,\qquad
q_k=\pi_k(1-hm+\sqrt h\,\eta_k),\qquad
m=\sum_j\mu_j,\quad \sum_k\pi_k\eta_k=0.
\]

零名义质量仍强制对应 q=0。对正坐标直接展开得到父稿的精确恒等式

\[
D_h:=\frac{d_{p^h}(q)}h
=\frac{\sum\pi\eta^2+h(\Lambda-m)^2}{1-h\Lambda}
+\sum_{\lambda_j>0}\frac{(\mu_j-\lambda_j)^2}{\lambda_j}.
\tag{11}
\]

Cauchy–Schwarz 给 (Λ−m)²≤ΛΣ(μ−λ)²/λ，故

\[
0\le D_h-N\le\frac{h\Lambda N}{1-h\Lambda}
\le2hL\beta^2.
\tag{12}
\]

又有 m≤Λ+β√Λ≤M̄。归一化线性目标与 ā+Σπηz+Σμr 之差，除余项外恰为

\[
-hm\bar a+\sqrt h\sum_k\pi_k\eta_k(a_k-\bar a).
\]

加权 Cauchy–Schwarz 和 Var_π(a)≤A_0² 给前两项上界。主体余项由其真实非负质量及总质量≤1界到 ε_b，跳跃余项界到 M̄ ε_j。因此整个差的绝对值≤E_h；无须逐坐标界 η_k，也无须 π_min。

D_h≥N 表明任一有限可行点都是式(2)的可行点，且有限罚项更大，得到式(10)下界。

β>0 的上界只须把式(4)的最优点放入有限问题，不需要使整个 N 球的全部 η 都满足主体非负。对这个点 |η_k*|≤BZ，m*≤M̄，式(9)保证所有正 π 主体质量严格为正。定理1给

\[
\tau_*^2\ge\beta^2/\bar A,\qquad
\Delta:=D_h-N\le2hL\beta^2\le\tau_*^2/2.
\]

该点因此确实有限可行。增加的罚项为

\[
\tau_*-\sqrt{\tau_*^2-\Delta}
=\frac{\Delta}{\tau_*+\sqrt{\tau_*^2-\Delta}}
\le\frac{2hL\beta^2}{\tau_*}
\le2hLB\sqrt{\bar A}.
\]

这消除了父固定参数界中的小 τ 分母。β=0 则 q=p、η=0、μ=λ，直接用名义均值及同一 E_h 得式(10)，没有把 0 代入除法。证毕。

上述结论是值的一致性，不是参数梯度的一致收敛；它没有交换 h→0 与求导。控制集随 h 改变时，还要单独控制动作近似误差。

## 4. 纯跳跃推论及有限概率边界

纯跳跃时取单个主体、z=a=0，主体值为 V，跳跃值为 V+r_j。令

\[
\bar A_J=1+LR^2.
\]

只需 hL≤1/2、4hL Ā_J≤1、hM̄<1，就有

\[
0\le
\frac{G^+_{h,p^h,\beta}(V,V+r)-V}{h}
-\mathcal F_\beta(0,r)
\le2hLB\sqrt{\bar A_J}.
\tag{13}
\]

这给未归一化一步值的统一 O(h²) 误差，同时允许 β=0、λ_j=0、最优 μ_j=0。它不要求有限 h 的 q_j 与极限 μ_j 有相同的零集合。

当全部正名义跳跃满足 τr_j≤1，τ=β/√(1+Σλr²)，式(5)退化为

\[
\sum_j\lambda_jr_j-\beta\bigl(\sqrt{1+\sum_j\lambda_jr_j^2}-1\bigr).
\tag{14}
\]

β max_j r_j≤√(1+Σλr²) 是一个可检查的充分条件；父稿使用的 βR≤1 更强。超过这个域应使用式(2)或式(3)–(5)，不能在保留 signed 公式的同时删除其保序条件。

例如 λ=r=1、β=2，正确最优强度为0，F=2−√3；signed 公式为3−2√2。两者不同。这是原父稿的符号反例，此处没有重新运行数值实验。

## 5. 对输出控制与后续文件的含义

控制 a 可以改变真实联合前向漂移、噪声和事件强度，因而决定式(6)的参数；内层 η、μ 是风险评价变量。两者不能合并为同一个 output share。真实 encoder 必须保留影响这些参数、预算、可撤回性、Stop 和 Reset 合法性的状态；本稿不从压缩向量存在推出这种充分性。

对有限噪声 ξ，z_k=(σᵀ∇V)·ξ_k 仍须满足正确条件矩；扩散与稀有跳跃不可只凭变量名对接。每步必然生成 token、确定性即时 Reset、边界 first-passage 分别保持其事件/干预合同。

本稿的统一界足以把内层一步极限移过整个合法控制集合的 sup，并消除“小风险参数、稀有名义原子导致常数爆炸”这一局部值误差缺口。连续状态非局部 PDE 的比较、策略实现与实际参数族资格仍有各自条件。有限状态、有限 fuel 的完整比较与时间网格收敛在同目录 FINITE_FUEL_QVI_ZH.md 直接证明。

β 在训练中是给定的偏好合同或明确规定的状态函数；这里参数族覆盖 β→0，不是授权训练器自由把 β 降到0以获得更高自报效用。
