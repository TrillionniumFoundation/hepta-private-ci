# 有限 horizon：压缩、联合模型、entropic 决策与 HIA 的条件误差界

状态：独立数学推导与静态审查；未运行模型、训练、H、CI 或新数值门。
下列一致条件是需要验证的假设，不是对当前仓库、已执行 teacher 或 HIA 后端的既成能力声明。

## 1. 目标、信息与动作合同

固定 H<∞、η>0，奖励方向的 certainty equivalent 为
$$\rho_\eta^P(X)=-\eta^{-1}\log E_P e^{-\eta X}.$$
η=0 单独定义为 E_P X。目标是同一个联合轨迹的 root CE：
$$J^\pi(h_0)=\rho_\eta\!\left(\sum_{k=0}^{H-1}r_k+G\right).$$
立即收益 r_k 已包括声明的质量增量和费用，费用仅扣一次。

h_k 是控制器当时合法可见的充分信息状态；必要时保留完整已观察历史。
下面的 additive CE Bellman 还要求过去累计净收益对当前信息可测（每步收益/费用在下一决策前记账），
并具有所声明的条件未来 law。若隐藏过去费用与未来相关，仅用普通 observation history/belief 的预测 kernel 不够：
须另行建立正确 risk-weighted information state/算子，再核本节的模型假设。
终端质量可留到终止时观察；这不要求提前获得外部 target。
z_k=φ_k(h_k) 是压缩状态。预算、剩余 horizon、合法动作 mask 等硬状态须原样保留。
每一 h 与其 φ(h) 有同一非空有限合法动作集，以及同一可行概率向量集合 U_k(z)。
U 可以是完整 simplex、确定性动作或预声明的 bounded-odds 类。
Bellman 比较类允许逐状态/时间拼接可测选择 p_k∈U，即 rectangular 类；
共享一组85/147神经参数的全局策略类不自动具有此性质。
HIA局部选择若无法由所称全局参数类实现，须另证实现性或相应 gap，不能冒称该类全局最优。
策略实施为 p∈U 后抽取动作，p须是实际执行的概率分布。

令 P_k^a(h) 是真实的 (φ_{k+1}(h_{k+1}),C_k) 联合 law，
Q_k^a(z) 是模型对同一可测坐标的 law。C 包含需要保留依赖的费用/资源随机量。
随机终端质量可并入最后一步联合输出；不会因此成为提前可用的 policy feature。
费用与 next state 的依赖不能用两个独立边际模型代替。

预先固定、对所有相关 h、合法 a 和支持点成立：

1. |G(h_H)−Ĝ(φ_H(h_H))|≤ε_G。
2. 在相同当前/下一信息与成本坐标上，
   |r_k(h,a,h',c)−r̂_k(φh,a,φh',c)|≤ε_{c,k}。
3. TV(P_k^a(h),Q_k^a(φh))≤δ_k∈[0,1]，
   其中 TV=sup_A|P(A)−Q(A)|=½||P−Q||₁。
4. 对用到的模型 continuation V，每个 (h,a) 上
   f(z',c)=r̂_k(φh,a,z',c)+V(z')
   在两 law 的支持并集内落入某个宽度≤D_k的区间。
   区间位置可随 (h,a) 变化；D_k须覆盖固定策略与最优值比较所用的 continuations。

需要共同坐标与支持并集上的奖励界，不需要两 law 的支持完全相同。
D_k约束完整 r̂+V，而非只约束立即收益、future value 或样本中观察到的范围。
有限 horizon 的全路径奖励/费用包络可给出这样的统一 D_k。
不同风险参数、不同预算 mask、不同策略类或模型支持上的非法预算转移不由本定理吸收。

## 2. 两个基础界

### 2.1 sup 范数不扩张

ρ 单调，且 ρ(X+c)=ρ(X)+c。
若 ||X−Y||∞≤e，则 Y−e≤X≤Y+e，从而
$$|\rho_\eta(X)-\rho_\eta(Y)|\le e.$$
这是同一概率 law 下的确定性界；不需要独立性。

### 2.2 联合 law 的 TV 界

若 f∈[a,b]、D=b−a，令 m=e^{-ηb}、M=e^{-ηa}。
由 TV 的定义，对任何 y∈[m,M]，
$$|E_Py-E_Qy|\le\delta(M-m).$$
两期望均≥m，因此较大期望/较小期望≤1+δ(M/m−1)，得到
$$|\rho_\eta^P(f)-\rho_\eta^Q(f)|
 \le\kappa_\eta(\delta,D)
 :=\frac{\log(1+\delta(e^{\eta D}-1))}{\eta}.$$

该常数可达：Q在 f=b 上为一点质量，
P=(1−δ)Q+δ·Dirac(f=a)，两 CE 的差恰为 κ。
δ=0 或 D=0 时为0；δ=1时为D；0≤κ≤D；
η↓0 的连续极限为 δD。数值实现须独立控制 exp/log 的浮点或区间误差。

对每个动作分别应用该界得到 partition expectation 的乘法夹逼。
同一非负概率向量 p 加权求和仍保持夹逼，所以 joint-action CE 也满足同一 κ。
D_k不必覆盖不同动作的共同绝对偏移；逐动作支持宽度的统一上界已足够。
若只掌握各边际、均值、协方差或平均测试误差，不能据此填入一个小 δ_k。

## 3. 有限 horizon 传播

模型 Bellman 算子为
$$\widehat T_k^p V(z)
=-\eta^{-1}\log\sum_a p_a
 \int e^{-\eta(\widehat r_k(z,a,z',c)+V(z'))}Q_k^a(z)(dz',dc),$$
并令 T̂_k V=sup_{p∈U_k(z)}T̂_k^p V；真实算子类似。
有限动作与通常可测性/可选性条件下定义这些策略与最优值；
若最优选择不达，可用相应 supremum 与任意 ε-optimal 选择。

固定一个压缩策略 π，其真实实施为 π_k(φ_k(h))。
以模型 continuation 拉回真实状态，先用 sup 不扩张处理
ε_{c,k}+E_{k+1}，再用 TV 界处理同一函数下的 law 变化，得到
$$E_H=\varepsilon_G,\qquad
 E_k=E_{k+1}+\varepsilon_{c,k}+\kappa_\eta(\delta_k,D_k),$$
$$\sup_h|V_k^\pi(h)-\widehat V_k^\pi(\phi_k h)|\le E_k.$$
ε_c只算同坐标收益公式误差；C 的分布/相关性变化在 δ 内，不再重复计费。

由于同一集合上的 sup 保持逐项一致误差，同样的反向归纳给出
$$\sup_h|V_k^*(h)-\widehat V_k^*(\phi_k h)|\le E_k.$$
真实最优策略可以利用未压缩的合法信息；一致 law/奖励假设正是控制这种额外信息优势的条件。
若某个 encoder fibre 内条件 law差得很远，该统一假设就不能成立。

令执行策略 π̃ 对模型的精确 Bellman 值的逐步次优性≤τ_k。
一个充分条件是
$$\widehat T_k\widehat V_{k+1}^*
-\widehat T_k^{\widetilde\pi_k}\widehat V_{k+1}^*\le\tau_k$$
对全部 z 成立。另一个充分条件，是同一不等式以
π̃自身的精确模型 continuation V̂^{π̃}_{k+1}替换 V̂*。
两种情况下，模型内反向归纳都给出
$$0\le\widehat V_k^*-\widehat V_k^{\widetilde\pi}
 \le\sum_{j=k}^{H-1}\tau_j.$$
三项相加即
$$\boxed{0\le V_k^*(h)-V_k^{\widetilde\pi}(h)
 \le2\!\left[\varepsilon_G+\sum_{j=k}^{H-1}
 (\varepsilon_{c,j}+\kappa_\eta(\delta_j,D_j))\right]
 +\sum_{j=k}^{H-1}\tau_j.}$$

τ不能只是“对某个旧 critic / incumbent 的数值向量求解得很准”；
须对应上述有效 continuation 或另给其误差界。
常数 ε_c 时相应和为 (H−k)ε_c。

## 4. Z 回归、量化与 HIA：只在一个位置收费

给定有效 continuation，定义每动作正 partition q_a：
$$q_a=E_{Q^a}e^{-\eta(\widehat r+V)},\qquad
 z^*=\min_{p\in U}p\cdot q.$$
设实现用 q̃，||q̃−q||∞≤ε_q；
输出真实可行 p̃且 p̃·q̃≤min_{p∈U}p·q̃+ξ，其中 ξ≥0为 partition 单位。
若 z*≥m>0，则
$$p̃\cdot q-z^*\le2\varepsilon_q+\xi,\qquad
 \tau\le\eta^{-1}\log\!\left(1+\frac{2\varepsilon_q+\xi}{m}\right).$$
证明只用概率权重和为1、两个 ε_q 三角项和 CE 的 log 比值。
允许共同的已知正缩放/中心化，但 m、ε_q、ξ必须在同一尺度。

可将回归、规划 continuation、向外量化与有限精度贡献先合成一个有效 ε_q/ξ，再计入 τ。
不要把同一量化误差又加进 E、再额外加一个“量化 regret”。
环境模型误差若已经由 δ/ε_c 控制，就不应在 τ重复收费。
如果 HIA 选择的真实 p 越出 U、动作 mask错误或预算被违反，以上 τ式不适用；
不同 bounded-odds 类之间还需独立的 class-approximation gap。
η=0 应改用普通 expected-Q 与 τ≤2ε_Q+ξ，不把含1/η公式直接代零。

本节 Z_θ=E_θ exp(−ηR_θ) 是正 partition，并非主线的 Z^BSDE。
有限步协方差求解得到给定联合增量的条件线性回归系数；
认定其为连续时 BSDE integrand 还需要驱动坐标、表示与离散化条件，且它不等于参数梯度。
partition critic 的函数值回归也不自动得到 encoder、transition、decoder 或权重的正确梯度。
共同坐标、可微和可交换导数/积分等条件下，完整轨迹密度 p_θ满足
$\nabla_\theta Z_\theta
=E_\theta[e^{-\eta R_\theta}
 (S_\theta-\eta\nabla_\theta R_\theta)],\quad
 S_\theta=\nabla_\theta\log p_\theta.$
这里须含实际动作/STOP、联合转移及所有声明随机模块的 score，并只计一次；
payoff path 导数另计，∇CE=−∇Z/(ηZ)。
fitted-Z 网络的反向传播或 HIA 对量化 words 的精确求解，均不自行证明此式的实现闭合。

此外，
$$-\eta^{-1}\log\sum_a p_a e^{-\eta CE_a}
 \ne\sum_a p_a CE_a$$
一般成立；左侧才是本文 joint-action CE。
仓库若采用右侧的逐动作 CE 加权目标，必须另做语义映射，不可直接套用本结论。
固定 root 折扣可先吸收进每步 r_k和 G；若使用未缩放的局部收益，
root静态折扣目标需要 η_k=ηβ^k，不能悄悄替换成每层相同η的另一递归目标。

## 5. 两个反例

### Encoder aliasing：小重构误差不保证小决策误差

H=1，两个等概率可见输入 h=±ε，encoder均输出0，重构0，MSE=ε²可任意小。
两个动作 a=±，预算均为1、两动作均合法。
选中输入符号时 C=0，否则 C=1；r=1−C，G=0，下一预算为1−C。
未压缩策略总获1；任一压缩策略与符号独立，真实收益都是 Bernoulli(1/2)。
故其 CE=−log((1+e^{−η})/2)/η，现实 regret严格大于1/2（η=0时等于1/2）。
对任一固定动作，两个 fibre成员的 (nextbudget,C) law互不相交、TV=1；
任一共同模型至少与其中一个相距1/2。因此不能从 encoder MSE推出本定理的小 δ。

一种真正足够的桥接条件是：预声明重构 ψ、统一
d(h,ψφ(h))≤e_enc、代表点联合 law 的 TV-Lipschitz常数 L_P，
以及该代表点的模型拟合界 δ_fit。
TV在共同 pushforward 下不增，故 δ≤min(1,L_P e_enc+δ_fit)。
收益/终端也分别需要相应统一 Lipschitz 或直接一致误差界。
这些常数不会由一组有限 heldout 均值自动产生。

### 三变量 parity：同均值/协方差，entropic portfolio排序相反

P+在 XYZ=+1 的四个{−1,+1}³顶点上均匀，P−在 XYZ=−1的四顶点上均匀。
二者每个边际、每个二元联合 law都相同，E X=0、Cov(X)=I₃。
但三阶联合结构不同；一般
$$E_{P_\pm}e^{-\eta w\cdot X}
=\prod_i\cosh(\eta w_i)\mp\prod_i\sinh(\eta w_i).$$
取同一有限候选集合 w=(1/2,1/2,0)、v=(2/3,1/6,1/6)，η=6 log2。
两个组合的均值均0、方差均1/2，而精确 partition为：

| law | Z(w) | Z(v) | 较大 CE 的候选 |
|---|---:|---:|---|
| P+ | 4225/256 | 2065/256 | v |
| P− | 4225/256 | 4360/256 | w |

每项都直接是四个2的整数幂之和除4；没有浮点或采样近似。
这是固定两候选 portfolio 的偏好翻转，不宣称完整对称 simplex 的最优权重必然变化。
因而只回归各模态均值/协方差，甚至全部二元 law，也不足以恢复一般 joint entropic 决策。

## 6. 与 Merton/mean–variance 类比的有限范围

若 R_w对每个同类合法 w 的振幅均≤D，令 K_w(t)=log E exp(tR_w)。
指数倾斜后的三阶 cumulant 是其第三中心矩；倾斜不改变支持区间。
因此
$$|K_w'''(t)|\le E_t|R_w-E_tR_w|^3
 \le D\,\operatorname{Var}_t(R_w)\le D^3/4.$$
最后一步可由 (R−a)(b−R)≥0 与 E(R−E R)²≤(b−a)²/4 直接得到。
对 K_w(−η)作二阶 Taylor，K_w(0)=0，再除以−η：
$$\left|CE_\eta(R_w)-\left(E R_w-\frac{\eta}{2}\operatorname{Var}R_w\right)\right|
 \le\frac{\eta^2D^3}{24}.$$
同一合法 portfolio类上 uniform 成立时，mean–variance最优候选的真实CE regret
≤η²D³/12；若二次目标仅近似求解，还需加入其实际次优性。

只有 R_w=w·R、向量 R 的 law与 w 无关（固定线性费用可并入均值）时，
该近似目标才是固定 m、Σ 的 wᵀm−ηwᵀΣw/2 二次规划。
若 w 改变生成law、encoder、core、decoder、状态分布或可行动作，就不能据此套用固定矩阵的Merton闭式。
此处是有界随机收益的有限误差比较，不是对一般连续时间Merton问题或当前NDU最优性的证明。

## 7. 应交付的验证条件与范围

- 目标明确为哪个 joint/conditional CE、风险参数、费用/discount、horizon与可拼接策略类。
- encoder保留同一硬预算/合法动作与信息时序；外部 target不能偷入部署 state。
- 在相关全部历史/动作/模型支持上，给出 ε_G、ε_c、联合TV δ与完整continuation范围 D 的有效来源。
- 模型/critic/量化的误差单位、尺度与依赖分别记账，τ必须针对实际合法执行策略。
- HIA输入 provenance、区间转 words、整数溢出、返回编码、采样 law与资源费用要各自闭合。
- 有限测试、平均MSE、单次非劣结果、native words通过，均不能替代上述 uniform 条件。
- 本文不证明当前仓已满足这些条件，也不把一次 policy-only 更新等同完整 encoder/core/decoder NDU训练。

背景来源：Howard–Matheson (1972), Risk-Sensitive Markov Decision Processes,
Management Science18(7):356–369, https://doi.org/10.1287/mnsc.18.7.356。
该原文研究指数效用的有限时域值迭代；本文的TV常数、误差记账与反例均在上文独立推导。
另可对照作者公开稿 https://publikationen.bibliothek.kit.edu/1000170285/152746520
对 cumulative 与 recursively applied 风险目标的区别；不将其无限时域结果冒作本文有限时域证明。
