# 随机分支 NDU 的严格小步长一致性、停止与质量承诺

## 0. 本次结论及原证明范围

在明确的共同有界值域、正概率转移、局部矩与尾部条件下，v4 的时间缩放递归具有严格的小步长一致性。扩散项产生 \(-\alpha\nabla V^\top a\nabla V\)；有限强度 STOP/reset 产生 \(\lambda\,\mathbb E[(J-V)-\alpha(J-V)^2]\)。两类风险不能互换，随机 mark 的均值差平方不能遗漏。

本稿分别证明测试函数的一步一致性与误差阶，以及已有光滑解、相同边界、统一误差常数条件下的时间离散误差界。本项目完整退化、跳跃、资源/承诺边界及共享参数模型的 viscosity 比较、一般解收敛和全局训练最优，仍未证明。

原 v4 理论 Git：82228d44b48068e83b2d8a78d478507707253e1b。continuous_time_ndu_scaling_v2 的 ROOT_NORMAL Git：478a47af3b67370dd69e92809de07571084bfe4c，SHA256 a330cab004dfffe59894afeacc9375a5177844a4185ab18a7fd724322f7dee69。其20个确定性 case、4092步有理包围和有限 N 比较保留；该实际结果自身明确不验证随机 HJB、encoder Markov 性或多模态质量。本次不运行科学案例，不把确定性20例扩成随机全局证明。

本稿的具体公式和误差证明为项目独立推导。Duffie–Epstein 原文提供连续时间递归效用与 Brownian variance multiplier 的背景；本稿具体 mean–variance/cubic 递推不直接继承其全部存在性结论。[1]

## 1. 一步随机核与时间单位

固定 episode 内共享参数 \(\theta\)，在当前真实可观察状态 \(x\)、时间 \(t\)、允许控制 \(u\) 下取 \(h>0\)。状态需保留预测未来所需的 encoder/belief 状态、各流 prefix/cache、资源和承诺。初始 encoder 向量本身不证明充分性。

定义
\[
f(v)=\beta v+\eta v^3,\quad F_h(v)=v+hf(v),\qquad
T_h^u\varphi=F_h^{-1}\{hr^u+C_\alpha(Y_h^u[\varphi])\},
\tag{1}
\]
\[
C_\alpha(Y)=\mathbb EY-\alpha\operatorname{Var}Y,\qquad
\alpha,\beta,\eta\ge0.
\]
β 是偏好衰减率，η 是 cubic 系数，质量阈值仍记 κ；r 是当前信息下确定的 utility 速率。随机即时收益须按真实联合 law 纳入 Y 或状态，不能漏掉它与 continuation 的协方差。

令有限类型 emission/reset/STOP 的强度为 \(\lambda_j^u\ge0\)，\(\Lambda^u=\sum_j\lambda_j^u\le\bar\Lambda\)。冻结当前系数的一步核为：

- 概率 \(p_{0,h}=1-h\Lambda^u\) 继续，\(Y_h=\varphi(t+h,x+\xi_h^u)\)；
- 概率 \(p_{j,h}=h\lambda_j^u\) 发生事件 j，\(Y_h=J_{j,h}^u[\varphi]\)。

要求 \(h\bar\Lambda\le1\)。也可用 \(p_{j,h}=h\lambda_j+O(h^2)\)、概率总和为1的正核，余项对控制统一。冻结 hazard 下 \(p_{0,h}=e^{-h\Lambda}\)，\(p_{j,h}=(\lambda_j/\Lambda)(1-e^{-h\Lambda})\) 是一个例子；它不自动编码真实多事件路径。

reset 的领先值为 \(J_j=\varphi(t,R_j^u(x,\zeta))\)；STOP 为 \(J_j=G_j(t,x,\zeta)\)。mark 可随机，所有矩用同一条件 law。停止 payoff 只评价一次，不在停止后重复施加 inverse。


扩散矩条件专指**无事件分支**：
\[
\mathbb E\xi_h^u=b^u h+O(h^2),\qquad
\operatorname{Cov}\xi_h^u=a^u h+O(h^2),\quad a^u\succeq0.
\tag{2}
\]
若经验 covariance 已含有限幅 jump，不能再把它称为 a 并另加 jump 二阶项。有限幅事件必须保留为非局部 transition。矩条件 (2) 单独不够，所需尾部和更高阶条件见第3节。

单位必须一致：r 为 utility/time，β 为 \(1/\mathrm{time}\)，η 为 \(1/(\mathrm{time}\cdot\mathrm{utility}^2)\)，α 为 \(1/\mathrm{utility}\)，λ 为 \(1/\mathrm{time}\)。一步方差 \(O(h)\) 时保持 α 固定才有有限风险率；额外乘 h 会抹掉一阶风险，改为 α/h 通常会发散。

原 implicit profile 在 h=1 对应 \(\beta=1/8,\eta=1/64,\alpha=1/4\)。细分时间应改变 F_h，不应每步仍固定 \(9v/8+v^3/64\)。固定正的每步 STOP 下限也不能与有限物理 hazard 的 h→0 极限并存。

## 2. 共同有界值域、单调性及稳定性

取共同区间 \(I=[L,U]\)，\(D=U-L\)，所有 continuation、reset、STOP 及终端值落在 I，并要求
\[
2\alpha D\le1. \tag{3}
\]
对同一概率空间上 I 值的 X,Y，沿 \(Z_s=X+s(Y-X)\) 有
\[
\frac{d}{ds}C_\alpha(Z_s)
=\mathbb E[(1-2\alpha(Z_s-\mathbb EZ_s))(Y-X)].
\]
系数非负、期望为1，所以 Cα 单调、保持常数，且
\[
|C_\alpha(Y)-C_\alpha(X)|\le\|Y-X\|_\infty,\qquad
L\le C_\alpha(Y)\le U. \tag{4}
\]
这是全部混合分支的共同区间，不是仅无事件分支的窄支持。概率 \(O(h)\) 的有限幅 STOP 仍影响全局支持宽度。一般 mean–variance 在无界域不单调；附录给出条件失效的反例。

\(F'_h(v)=1+h\beta+3h\eta v^2\ge1+h\beta\)，故全实轴逆解唯一，Lipschitz 常数不超过 \((1+h\beta)^{-1}\)。inverse 存在仍不代表稳定域已保持。充分的不变区间条件是
\[
f(L)\le r_{\min},\qquad f(U)\ge r_{\max}, \tag{5}
\]
其中所有控制均有 \(r_{\min}\le r^u\le r_{\max}\)。由 (4)，RHS 位于 \([L+hr_{\min},U+hr_{\max}]\subseteq[F_h(L),F_h(U)]\)，所以一步值仍在 I。

时间包围可改为
\[
2\alpha(U_{t+h}-L_{t+h})\le1,\quad
F_h(L_t)\le L_{t+h}+hr_{\min,t},\quad
F_h(U_t)\ge U_{t+h}+hr_{\max,t}, \tag{6}
\]
并要求全部下一步分支值（包括该步 STOP/reset）落在 \([L_{t+h},U_{t+h}]\)，立即停止值则核在 \([L_t,U_t]\)。固定对称 I=[−M,M] 的一个充分条件为 \(4\alpha M\le1\)、\(|r|\le R\le\beta M+\eta M^3\)。有限时域也可用终端幅度加 TR 建立较大的时间包围后再核 α。任意 loss 标度不一定同时满足这些条件。

同一固定核、同一 r 下，
\[
\|T_h^u\varphi-T_h^u\psi\|_\infty
\le(1+h\beta)^{-1}\|\varphi-\psi\|_\infty. \tag{7}
\]
在可按状态拼接的控制类上取 sup 仍成立。不同 u 会改变核，应先比较同一 u 再取 sup，不能对不同 law 直接作 pathwise 比较。


## 3. 随机局部一致性定理

以下常数在考察的 t,x,u 上统一。假设 (1)–(6)，所有测试值在合法共同域内，h≤1。记
\[
\mathcal A^u\varphi=\varphi_t+b^u\cdot\nabla\varphi+
\tfrac12 a^u:D^2\varphi.
\]
不对有限幅 J 作空间 Taylor 展开。

**足够的弱矩条件，阶 \(p=3/2\)。** 除 (2) 外，要求
\(\mathbb E\|\xi_h\|^3\le C_3h^{3/2}\)；\(\varphi,\varphi^2\) 有统一有界的前三阶空间导数、二阶时间导数及一阶时空导数。事件 j 的 q=1,2 两阶 moment 满足
\[
|\mathbb E J_{j,h}^{\,q}-\mathbb E J_j^{\,q}|
\le C_J h^{p-1}. \tag{8}
\]
有限组 λ 有统一界，概率误差为 O(h²)。Taylor 余项给
\[
\mathbb E\varphi(t+h,x+\xi_h)
=\varphi+h\mathcal A^u\varphi+O(h^{3/2}),
\]
并对 \(\varphi^2\) 同样成立。(8) 的 \(O(\sqrt h)\) 即足够。

**达到 \(p=2\) 的更强条件。** 测试函数及平方具有有界四阶空间、二阶时间及二阶空间的一阶时间导数；再要求 signed 三阶张量
\[
\mathbb E[\xi_h^{\otimes3}]=O(h^2),\qquad
\mathbb E\|\xi_h\|^4=O(h^2), \tag{9}
\]
以及 (8) 的 O(h) 精度。此时余项为 O(h²)。对称有界创新或适当 moments 的 Euler–Gaussian 核满足局部矩结构；边界、合法状态和实际 learned kernel 仍须另验。仅有绝对三阶 \(O(h^{3/2})\) 不支持 O(h²)。


令 \(v=\varphi(t,x)\)，定义
\[
M=\mathcal A^u\varphi+\sum_j\lambda_j^u(\mathbb EJ_j-v),\quad
\Gamma=\nabla\varphi^\top a^u\nabla\varphi+
\sum_j\lambda_j^u\mathbb E(J_j-v)^2. \tag{10}
\]
上述任一 p 条件给
\[
\mathbb EY_h=v+hM+O(h^p),\quad
\operatorname{Var}Y_h=h\Gamma+O(h^p), \tag{11}
\]
\[
T_h^u\varphi=v+h\{r^u+M-f(v)-\alpha\Gamma\}+O(h^p). \tag{12}
\]
**证明。** 展开混合核的一、二阶矩。平方矩一阶项减去 \(2vM\)，时间与漂移抵消，留下 diffusion quadratic variation 与全部 jump 差值平方。将 RHS 与 \(F_h(v)\) 相减，用 inverse 单调性及有界 \(f'\) 即得 (12)。附录给出逐项 remainder 常数。

尤其
\[
\mathbb E(J_j-v)^2=\operatorname{Var}(J_j)+(\mathbb EJ_j-v)^2. \tag{13}
\]
随机 STOP 仅换成均值会丢第一项；只保留 mark variance 又丢第二项。两种漏项均以 O(h) 影响极限。

**反例边界。** \(\xi_h=\pm1\) 各概率 h/2、其余0，均值0且方差h完全精确，但极限为有限幅 jump。偏斜创新 \(\xi_h=\sqrt h\,Z\)，Z=2 概率1/3、−1 概率2/3，有精确均值0、方差2h，局部 cubic 测试却产生 \(2h^{3/2}\)。因此 (2) 单独不能识别 Brownian 极限，更不能保证 O(h²)。附录给有界测试函数版本。

## 4. 对应 HJB/PIDE 与停止语义

若合法控制类可按状态拼接，且余项对 u 一致，则
\[
\frac{\sup_uT_h^u\varphi-\varphi}{h}
=\varphi_t+\sup_u\mathcal H^u[\varphi]+O(h^{p-1}),
\]
其中
\[
\mathcal H^u[V]=b^u\cdot\nabla V+\tfrac12a^u:D^2V+r^u
-\beta V-\eta V^3-\alpha\nabla V^\top a^u\nabla V
+\sum_j\lambda_j^u\mathbb E[\Delta_jV-\alpha(\Delta_jV)^2].
\tag{14}
\]
reset 取 \(\Delta_jV=V(t,R_jx)-V(t,x)\)；STOP 取 \(G_j-V(t,x)\)。候选方程是 \(V_t+\sup_u\mathcal H^u[V]=0\)，加原义终端/资源边界。这里 Γ 定义没有额外的1/2；Gaussian 项的1/2只在二阶生成器中。


对确定 reset 差值 d，非局部函数 \(d-\alpha d^2\) 对后继值的导数为 \(1-2\alpha d\)。其符号由整个 I 控制，不能因 reset 概率 λh 很小就忽略变号。条件 (3) 同时保证它对 remote value 非减、对当前 V 非增；\(-f(V)\) 也对 V 非增。这是 proper/单调结构的必要准备，并不独自证明比较原理。

**有界 hazard 与自由停止。** 有界 λ 的随机停止保留在 (14) 中。若原控制允许当前立即 STOP，且停止值确定，则候选障碍方程为
\[
\max\{G_{\rm stop}-V,\;V_t+\sup_u\mathcal H^u_{\rm continue}[V]\}=0. \tag{15}
\]
continue 算子仍含原允许的 reset 等事件。不能在有界 λ、统一余项的定理内悄悄令 λ→∞，或把固定每步 STOP 概率称为有限 hazard。

reset 后仍有 continuation，因此其非局部项不能替换为外生 G。若允许即时可控 reset，需定义相应干预算子和准变分不等式；它不是同一个 STOP 障碍，且不由本稿的有限强度定理自动覆盖。

预算若 \(dB=-c\,dt\)，可在完整状态生成器中纳入 \(-c\cdot\nabla_B V\)，不能再扣第二遍。事件若整块耗费 k，应在 reset map 中取 \((x,B)\mapsto(Rx,B-k)\)，风险项使用同一个完整状态差值，并排除不可支付动作。某资源耗尽时若必须停止，给 Gstop 边界；仍有合法零成本动作时须用对应受限控制/state-constraint边界。终端净收益与阶段成本不能重复记账。


## 5. 固定 Ξ 的质量承诺增广

v4 在有限树中证明：对同一物理策略，非负有界可观察终端质量的期望门，可用单位盒内真鞅承诺 \(K_0=\kappa,\ K_\tau\le Q\) 表达。该等价性不证明真实滤过有纯 Brownian 表示，也不保证任意预指定 Ξ 能实现承诺。

作一个明确子模型：\(dK=\Xi\,dW\)，K 为有界真鞅，当前子问题固定 Ξ；物理状态 \(dX=b^u dt+\sigma^u dW\)，预算确定性消耗。X,K 用同一 Brownian 向量。则
\[
\Gamma_D(V)=\|(\sigma^u)^\top\nabla_XV+\Xi^\top\nabla_KV\|^2, \tag{16}
\]
\[
\mathcal L_D^uV=b^u\cdot\nabla_XV-c^u\cdot\nabla_BV
+\tfrac12(\sigma^u(\sigma^u)^\top):D_{XX}^2V
+(\sigma^u\Xi^\top):D_{XK}^2V
+\tfrac12(\Xi\Xi^\top):D_{KK}^2V. \tag{17}
\]
冒号为同形状矩阵内积。把两套噪声当独立，会漏掉生成器和风险中的交叉项。第3节的矩及余项条件必须对完整联合增量成立。


仅在当前状态冻结 Ξ 推导 π 的 Merton 子问题，与整个 episode 预指定 Ξ，是不同限制。后者通常缩小可行承诺类，不能宣称仍等价于所有原期望质量策略。联合优化 Ξ 须明确单位盒、真实信息、终端承诺及统一矩/紧性条件；无界 Ξ 下不能默认 sup 的误差一致。

有界连续真鞅某坐标到达0或1后须保持该值，故边界对应 Ξ 行为零。任意裁剪 K 通常改变鞅及生成器。原逐 context κ、终端 \(K_\tau\le Q\) 和可实现性均要另验。隐藏终端 Q 只能按 v4 的真实评分 mark 或正确条件期望质量模型处理，不能把风险 payoff 也换成均值。

### 有跳跃信息时的承诺

若 emission/reset/评分揭示使条件质量跳变，一般承诺需
\[
dK=\Xi\,dW+\sum_j\int\gamma^K_j\,\bigl(N_j(dt,d\zeta)
-\lambda_j\nu_j(d\zeta)\,dt\bigr). \tag{18}
\]
以未补偿物理 jump map 表示生成器时，连续 K 漂移为
\(-\sum_j\lambda_j\mathbb E\gamma_j^K\)，jump 同时把 K 送至 \(K+\gamma_j^K\)。因此 (17) 增加补偿漂移，(14) 的 jump 差值使用完整 \((X,B,K)\) 目的地；Γ 中补偿漂移抵消，仍有 \(\sum_j\lambda_j\mathbb E(\Delta_jV)^2\)。

若漏掉补偿漂移，一般不再是承诺鞅。离散近似也须满足相同一阶矩；若要求每步**精确**承诺等式，需另外核实际分支承诺的加权和，不能仅凭连续漂移的 O(h²)近似误差代替。边界0/1的真鞅还要求所有正强度可达 marks 的对应承诺跳幅为零。有限幅随机资源/承诺变动必须留在同一个联合 law 中。

受控损失的 stochastic target 文献展示了增广状态/控制及边界条件的重要性，其辅助控制可能无界。[4] 本项目的固定 Ξ、有界控制一致性定理没有自动覆盖该更大类。


## 6. 共享 θ、Merton 子问题与真实训练/推理

本稿的逐状态 sup 仅适用于原本可按观察历史拼接的控制类。同一个共享网络 θ 必须同时在所有节点、contexts 和模态产生策略；不能把各状态各自的最优 head 拼成一个 θ。

对固定 θ，若 actor 已指定 \(u=\pi_\theta(t,x,K)\)，方程是该 law 的递归评价，不应再对任意 u 取 sup。若原系统允许额外的 runtime 分配控制，可仅对这些真实允许控制取 sup。把 θ 加入状态并规定 \(\dot\theta=0\) 只是记账；若又把 θ 放进每个状态的内层 sup，仍然错误。共享训练对应外层
\[
\sup_{\theta\in\Theta_{\rm feasible}}
J^\theta(0,E_\theta(\mathrm{input}),K_0),
\tag{19}
\]
同一 θ 跨任务约束不改变，encoder 初值及 kernel/payoff 对 θ 的依赖都须反传。

在 v4 的共同噪声 Merton 子模型中，固定 Ξ 后风险为
\(\|V_zS^\top\pi+\Xi^\top\nabla_KV\|^2\)。其交叉线性项为
\[
S\Xi^\top(\nabla_KV_z-2\alpha V_z\nabla_KV).
\]
只有真实同时加权增量、已列二次成本、相应正定矩阵及合法控制域下，才能沿用 v4 的完成平方/投影解。随机挑一个生成器的 covariance 不是同时加权的 covariance。若 reset map 或强度随 π 非线性变化，jump 项通常破坏该二次结构，不能继续套闭式 portfolio 权重。

有限分支一步值 \(U=F_h^{-1}(hr+\sum_ip_i y_i-\alpha[\sum_ip_i y_i^2-m^2])\)，\(m=\sum_ip_i y_i\)，有
\[
\frac{\partial U}{\partial y_i}
=\frac{p_i[1-2\alpha(y_i-m)]}{1+h\beta+3h\eta U^2}. \tag{20}
\]
条件 (3) 下这些导数非负，总和为 \(1/F_h'(U)\)。独立概率坐标的分子为 \(y_i-\alpha y_i^2+2\alpha m y_i\)，还要经过 simplex/softmax 链；group mass 与 conditional law 的两条依赖均需保留。它提供可审的反传合同，不证明非凸训练找到全局最优。

若控制输出的是事件类型概率 q，可另定义事件时钟 ν，并用 \(p_{j,h}=\nu hq_j\)、no-event 概率 \(1-\nu h\)。这与每一微步直接按 q 发射/STOP 是不同模型；原固定正概率 floor 不能原样当有限 hazard。所有时间分段必须对应真实经过时间，多层计算子节点不能无记录地重复算同一 h 的偏好。


连续时间稀有分支质量为 O(h)，旧有限目录的统一正 group-mass 下界不能直接沿用。实现应明确零概率分支、条件 normalization 与 mass 的导数；保留固定旧 floor 来回避分母，会改变 hazard 极限。

HIA 的实际用途是承载可核合同：utility/time 单位、episode 固定 θ、实际观察滤过、共同噪声 ID、条件 drift/covariance、jump/STOP 类型与 marks、hλ positivity、同一有界值域和 α 门、阶段/终端成本归属、预算/承诺边界、精度误差与真实时钟。编译器/运行时可拒绝不满足合同的图。语言不会自行识别 encoder 的充分统计量、证明原始数据 law、补出 viscosity 比较原理或完成外层全局优化。

## 7. 一致性与收敛之间仍缺什么

**已有光滑解时的条件误差定理。** 若精确解 v 满足相同方程、终端/边界，所有 u 的 (12) 在全时域一致，且精确时间离散值始终在稳定域内，则
\[
e_n\le (1+h\beta)^{-1}e_{n+1}+C h^p,\qquad
e_0\le e_N+CT h^{p-1}. \tag{21}
\]
p=3/2 给 \(O(\sqrt h)\)，p=2 给 O(h)。这是附录中直接用 (7) 的证明，不要求从20个确定性例推测随机误差常数。若 terminal、插值、inverse 或概率量化每步有误差 \(\varepsilon_h\)，还要累计 \(T\varepsilon_h/h\)。

固定 Q64/Q80 或固定1024计数在有限菜单上可以严格包围，但不能在 h→0 时自动满足 \(\varepsilon_h/h\to0\)。F32/整数概率把小于分辨率的 λh 量化为0，会改变极限生成元。需要显式量化误差条件或随 h 提升精度；本稿不更改原 benchmark 的实际 law。

**一般 viscosity 收敛未在此闭合。** Barles–Souganidis 的原定理需 monotone、stable、consistent 方案，以及极限方程的比较/强唯一性。[2] 本稿给出了指定稳定域内的这些局部算子性质，但项目仍需：

- 实际 admissible kernel 的统一局部假设、Markov/非预见性和可测选择；
- 资源、承诺、终端与停止边界的正确 viscosity 解释及一致近似；
- 有限幅 reset 的非局部一致性、远端值与 tails 的处理；
- 适用解类上的比较原理、存在性/唯一性，以及足以交换控制 sup 的条件；
- 非凸共享类保留、实际参数/策略近似和约束可行恢复。

非局部方程的测试函数、半松弛极限和比较有额外技术要求，不能只引用局部 PDE 定理。Barles–Imbert 原文正是针对这类 viscosity 结构的发展。[3] 此处引用其框架，不宣称已逐项验证本项目全部假设。

在适当紧性和闭图条件下，质量可行域上的 V 也可能只得到上半连续；本稿未为真实连续模型证明这项正则性，终端承诺边界还可能不连续。不能把 v4 的有限树取到性自动提升为连续的经典 PDE 解。若 outer θ 可行集随 h 的质量模型变化，即使 Jθ 一致近似，也还需可行集的极限封闭与 recovery 条件；固定 κ 不能被偷偷放松。只有同一固定可行集上已有 \(\sup_\theta|J_h^\theta-J^\theta|\to0\)，才可直接推出对应 sup 值收敛，仍非训练算法全局收敛。


## 8. 最小后续检查的范围

后继优先做“假设必要性”的小型精确有理菜单，而非再扩大确定性 N 或装成随机全局验证。取 dyadic \(h=4^{-n}\)，使 \(\sqrt h=2^{-n}\) 也是有理数；核同均值/协方差的 rare jump 与 diffusion、偏斜三阶 moment、随机 reset 的 total variance、α固定/乘h/除h的尺度，以及值域外的单调性反例。期望和方差完全按有限概率向量求和，不使用 Monte Carlo、模型或 GPU。

这些检查只验本稿给出的公式、反例与有限 case，不验证 learned kernel、viscosity 比较、原32κ可行性或共享网络全局最优。执行源/原件/预算需独立冻结后由 ROOT 唯一运行；本主文没有实际执行结果。原20个确定性案例和旧上下界均不改。

## 原始来源

[1] Darrell Duffie and Larry G. Epstein. *Stochastic Differential Utility*. Econometrica 60(2), 353–394 (1992). [DOI](https://doi.org/10.2307/2951600)；[作者存档原论文](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。本次读取了原 PDF 的相关 variance multiplier 与递归效用段落；不把该文当作本稿具体 jump/cubic 模型的自动证明。

[2] G. Barles and P. E. Souganidis. *Convergence of approximation schemes for fully nonlinear second order equations*. Asymptotic Analysis 4(3), 271–283 (1991). [出版社与 DOI](https://journals.sagepub.com/doi/abs/10.3233/ASY-1991-4305)；[原论文扫描](https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf)。已读取第2节的假设和 Theorem 2.1，引用其条件框架。

[3] Guy Barles and Cyril Imbert. *Second-order elliptic integro-differential equations: viscosity solutions’ theory revisited*. Annales de l’Institut Henri Poincaré C 25(3), 567–585 (2008). [DOI](https://doi.org/10.1016/j.anihpc.2007.02.007)；[出版社原 PDF](https://ems.press/content/serial-article-files/16773)。已读取非局部定义、稳定性/比较问题的引言与适用范围。

[4] Bruno Bouchard, Romuald Elie and Nizar Touzi. *Stochastic Target Problems with Controlled Loss*. SIAM Journal on Control and Optimization 48(5), 3123–3150 (2009). [出版社原文记录](https://epubs.siam.org/doi/10.1137/08073593X)。本次出版社摘要与原论文首段检索可读，作者 PDF 打开失败；只据已读部分说明增广控制与边界需另处理，未声称阅读全文。

[5] Harold J. Kushner. *Numerical Methods for Stochastic Control Problems in Continuous Time*. SIAM Journal on Control and Optimization 28(5), 999–1048 (1990). [出版社原文记录](https://epubs.siam.org/doi/10.1137/0328056)。原摘要给出 Markov chain approximation 的背景；本稿更高阶矩和非局部 NDU 误差由附录独立证明，不借该摘要补全项目条件。
