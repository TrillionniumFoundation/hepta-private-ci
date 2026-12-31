# 完整联合 law 的耦合误差与递归 NDU：encoder 到动态控制的条件接合

状态：SOURCE_ONLY，v1.1 采用稿。v1 原件 blob fc2a433a74bc09102889f3b02a2a9bdcd3411bb7 保留；本版仅补可测度量兼容、有限动态范围和半径界自包含证明。本文给出证明与可核条件，没有运行新的模型、采样、风险求根、训练或参数更新。

## 0. 本次增量

既有研究已包含 Merton 特例 KKT、有限 Bellman、完整 encoder/transition/actor 链式法则、TV 型状态聚合误差和固定策略 S23。本稿补充一个较窄接点：**同一完整联合输出与成本耦合下的均方 readout 误差，如何控制当前 χ²-simplex 风险值，并逐层传到完整历史最优值与编码策略的值差。**

它不要求概率地板或相同支持。连续 encoder 点质量稍移时 TV 可以恒为 1，均方耦合误差仍可趋零；硬停止、预算菜单和语义阈值若不连续，则须保留离散型别、界定跨门概率，或拒绝连续 readout 界。此为已有耦合、条件期望与递归比较的项目特化，不主张这些通用方法的外部首创，也不证明当前自然多模态模型已满足前件。

## 1. 固定风险 profile、单位与可行域

P 为概率律，Y∈L²(P)。固定 β>0、δ>0：
\[
\chi_P(q)=E_P[(q-1)^2],\qquad
\mathcal D_P=\{q\in L^2(P):q\ge0,\ E_Pq=1,\ \chi_P(q)\le\beta^2\delta\},
\tag{1}
\]
\[
\Psi_{\beta,\delta}(s)=\beta\delta
 \left(1-\sqrt{1-\frac{s}{\beta^2\delta}}\right),\quad 0\le s\le\beta^2\delta,
\qquad
\mathcal R_P(Y)=\min_{q\in\mathcal D_P}
\{E_P[qY]+\Psi_{\beta,\delta}(\chi_P(q))\}.
\tag{2}
\]
q 是相对名义 law P 的**风险对手密度**，不是 decoder 概率、模态 allocation 或训练采样分布。有限支持上风险概率 Q_i=P_iq_i；P_i=0 时强制 Q_i=0，只在正支持上定义密度。允许 Q_i=0 和 χ² 球边界，以下不使用内点或活动面固定。

若 Y 的单位为效用 U，则 δ 的单位为 U²，β 为 U⁻¹；χ²、β²δ、β√δ 无量纲，βδ 与风险值同为 U。实现可先将效用/时间归一化。把 δ 取物理时间步长需要另有离散到连续缩放合同，不能将终端 δ=1 自动当物理时钟。本稿两侧使用同一 β、δ，参数变化另计。β=0 单列 q=1、\(\mathcal R_P(Y)=E_PY\)，不用除零表达。

Ψ 在球内连续、凸且非减，在球外取 +∞，球边界值为 βδ。尤其
\(\Psi'(s)=[2\beta\sqrt{1-s/(\beta^2\delta)}]^{-1}>0\)。
压缩密度使 χ² 下降，靠**非减性**保证 penalty 不增，不是把一个凹函数 Jensen 方向倒用。

\(\|q\|_2^2=1+\chi_P(q)\le1+\beta^2\delta\)。可行集为非空闭凸有界的 L² 集合，故弱紧；线性 payoff 对弱收敛连续，χ² 弱下半连续，Ψ 非减且下半连续，因此取得有限最小值。Y∈L² 保证各目标有限，不出现 ∞−∞。有限支持时也可直接用紧致性。

### 与未截断 sqrt/variance 公式的关系

去掉 q≥0 后得到
\[
E_PY-\beta\delta\{\sqrt{1+\operatorname{Var}_P(Y)/\delta}-1\},
\quad
q^{free}=1-\frac{\beta(Y-E_PY)}
{\sqrt{1+\operatorname{Var}_P(Y)/\delta}}.
\tag{3}
\]
只有 qfree 非负时它才与 (2) 相等。已合格四原子端点是 β=1/8、δ=1、固定 payoff∈[−1,0]，该单节点 β·span≤1/8 足够非负；不能据此声称随机费用与递归 continuation 的跨度也≤1。向原未截断目标迁移，需要全部相关真实/参考节点、动作及 continuation 域上的相等条件。

## 2. 两方向提升与压缩

P、P′ 是标准 Borel 空间 X、X′ 上的概率律，Γ 为任意耦合。Y(X)∈L²(P)、Y′(X′)∈L²(P′)，联合空间使用同一 (1)–(2)。

**定理 1。**
\[
\mathcal R_P(Y)=\mathcal R_\Gamma(Y\circ{\rm pr}_1),\qquad
\mathcal R_{P'}(Y')=\mathcal R_\Gamma(Y'\circ{\rm pr}_2).
\tag{4}
\]

**第一侧提升。** 对 P-可行 q(X)，取联合密度 q(X,X′)=q(X)。Γ 第一边际为 P，故非负性、均值、χ²、payoff 和 penalty 全相同，联合 inf≤原 inf。

**第一侧压缩。** 对任意 Γ-可行密度 h，取 \(q(X)=E_\Gamma[h\mid X]\)。非负与均值保持，条件 Jensen 给
\[
E_P[(q-1)^2]\le E_\Gamma[(h-1)^2],
\]
且 \(E_P[qY]=E_\Gamma[hY]\)。Ψ 非减，压缩目标不大于原联合目标，原 inf≤联合 inf。合并得等式。第二侧以 X′ 条件化，逐字重复提升/压缩，得到另一个等式。证毕。

标准 Borel 条件允许用正则条件分布表达 disintegration；证明只需条件期望。零质量行/列删去，不除以零。结论是辅助噪声不能降低同一 readout 的风险值，**不是**说两个模态的边际已唯一决定联合 law。

## 3. 中心化均方界

在 Γ 下写 D=Y−Y′，m=ED，v=Var(D)，b=β√δ。

**定理 2。**
\[
m-b\sqrt v\le\mathcal R_P(Y)-\mathcal R_{P'}(Y')
\le m+b\sqrt v,
\tag{5}
\]
\[
|\mathcal R_P(Y)-\mathcal R_{P'}(Y')|
\le |m|+b\sqrt v
\le\sqrt{1+\beta^2\delta}\,\|D\|_{L^2(\Gamma)}.
\tag{6}
\]
有 \(\|D\|_\infty\le e_\infty\) 时再与 e∞ 取 min。β=0 时 (5) 两端恰等 m。

**证明。** 定理 1 把两值放在相同 Γ 上，两优化问题有完全相同的密度可行集和 penalty。对每个可行 h，
\[
E[hD]=m+E[(h-1)(D-m)]
\in[m-b\sqrt v,m+b\sqrt v].
\]
将此加到另一问题的逐 h 目标，再取 inf 即得 (5)，不要求两个最优密度相同。二维 Cauchy 给
\(|m|+b\sqrt v\le\sqrt{1+b^2}\sqrt{m^2+v}\)。
sup 界来自 h≥0、Eh=1；亦即风险单调、平移等变、对 payoff 的 sup 范数 1-Lipschitz。证毕。

### 可用的最优密度半径加强

既有 ACTOR_LAW_CURVATURE_ZH.md A2 已有此半径界；这里补齐自包含证明，适用于本稿 L² 情形。令 h_Y 为最优密度，χ=E(h_Y−1)²。若 χ=β²δ，沿 h_ε=(1−ε)h_Y+ε 向内移动，线性项改变 O(ε)，penalty 改变 −βδ√(2ε−ε²)，故小 ε>0 时严格降值，矛盾。因而球边界不最优。χ=0 单列；χ>0 时对 h_t=1+t(h_Y−1)、t≤1 的 inward variation，最优性给
\[
2\Psi'(\chi)\chi\le-E[(h_Y-1)(Y-EY)]\le\sqrt\chi\sqrt{\operatorname{Var}(Y)}.
\]
令 k=√(β²−χ/δ)>0，则 2Ψ′(χ)=1/k，故 χ≤k²Var(Y)，移项即得
\[
\chi(h_Y)\le\frac{\beta^2\delta\,\operatorname{Var}(Y)}
{\delta+\operatorname{Var}(Y)}.
\tag{7}
\]
若 R_Y、R_Y′ 分别控制两个最优密度的中心化 L² 范数，则
\[
m-R_Y\sqrt v\le\mathcal R(Y)-\mathcal R(Y')
\le m+R_{Y'}\sqrt v.
\tag{8}
\]
左端使用 Y 的最优密度、右端使用 Y′ 的最优密度；不能两侧都换成二者的 min。例如 \(\mathcal R(Y)\le\mathcal R(Y')+E[h_{Y'}D]\)。若两边真跨度≤W，可用 \(R_W=\beta\sqrt{\delta W^2/(4\delta+W^2)}\)。粗式 (5) 只需 L²，不需有界支撑。

## 4. W2 形式和离散门边界

取 Polish 度量空间 (S,d)，可测结构为它的 Borel σ-代数；P、P′ 有有限二阶矩，相同 L-Lipschitz readout f 给 \(|D|\le Ld\)。对全部耦合取 inf：
\[
|\mathcal R_P(f)-\mathcal R_{P'}(f)|
\le\sqrt{1+\beta^2\delta}\,L\,W_2(P,P').
\tag{9}
\]
无需最优耦合达到，可取趋近 inf 的序列。若 readout 不同且
\(|f(x)-f'(x')|\le Ld(x,x')+\epsilon_f\)，RMS 差至多 \(L\|d\|_2+\epsilon_f\)。整体确定平移优先单列在 m，避免不必要的风险放大。

直接对标量 payoff 推前律使用 W2 也合法，但只比较该单节点风险，不能代替完整下一状态、成本、clock、STOP 和全动作合同。

- **TV 过粗。** P=δ₀、P′=δ_ε、f(x)=x。ε≠0 时 TV=1，而风险差与 W2 都为 |ε|；(5) 精确，v=0。
- **readout 不连续。** P_n=δ_{−1/n}、P′_n=δ_{1/n}、f=1{x≥0}。状态 W2→0，风险差恒为 1；不存在统一 L。
- **边际不够。** 一份双模态 law 在 (0,0),(1,1) 各一半，另一份在 (0,1),(1,0) 各一半。各模态边际相同，联合 readout 1{两者均为 1} 的 law 不同。

若 good 内 \(|D|\le Ld\)、bad 内 \(|D|\le W_{\rm diff}\)，可用
\[
ED^2\le L^2E[d^2\,1_{\rm good}]
+W_{\rm diff}^2\,\Gamma({\rm bad}).
\tag{10}
\]
跨门概率及幅度须真实有界。若 bad 是硬预算违规或无合法交付，小概率也不使动作合法；先保结构排除，或明确采用允许失败终止的不同模型。

## 5. shared latent 的可实施联合耦合

新定义且已选定的
\(P(h,y)=w_h\prod_m p_m(y_m\mid h)\)
与 P′：先给 latent 耦合 Γ_H，再对每个 (h,h′) 给 decoder 对耦合 Γ_m，定义
\[
\Gamma=\Gamma_H(h,h')\prod_m\Gamma_m(y_m,y'_m\mid h,h').
\tag{11}
\]
逐项积分得正确的两份完整联合边际。对**所定义的**平方和距离 \(d^2=\sum_m\omega_md_m^2\)，ω_m≥0，
\[
E_\Gamma d^2=\sum_{h,h'}\Gamma_H(h,h')
\sum_m\omega_m E_{\Gamma_m(\cdot|h,h')}d_m^2.
\tag{12}
\]
没有距离交叉项不等于风险或联合 payoff 没有跨模态协方差。若度量含交叉项必须保留；成本/耗时/失败若依赖 y，按真实机制追加，不能擅自与媒体独立。

persistent H 要保充分 belief 或完整公开历史；每步重采样是不同模型。十 logits、两 latent、两个 binary 输出仅实例化一个有限联合 law，不等于自然全模态 decoder 已完成。

## 6. 完整动态合同

第 1–5 章的单节点定理允许标准 Borel 连续媒体。第 6–9 章是另一层严格范围：完整公开历史集 H_k、参考状态集 Z_k、动作菜单及决策时域 H 全部有限；终端/阶段标量随机量可另有 L² law，但其公开历史标签须按本合同确定。本稿不把单节点连续结论直接升级为连续完整历史的策略定理。若原样连续媒体属于公开历史，就还需独立证明可测选择、动态规划、闭环适定性及边界条件，或证明所用有限摘要对该控制问题充分。

真实历史 h 包括原输入、encoder/body 全状态、已交付载荷、shared latent 的公开 belief、budget、clock、remaining steps、完成/STOP 型别及已付费用，不含在线不可见标签。z=E_k(h) 不是仅一个 embedding。同 z 历史须有相同合法动作和 STOP 资格，且等于参考模型菜单；硬预算对所有正概率后继保持。

continue 合同沿用已有动态 actor 稿：
\[
Y=r+\gamma V_{\rm next},\qquad
Q_k^a(h)=F_{k,a}\{\mathcal R_{P_{k,h,a}}(Y)-c_k(h,a)\},
\quad F_{k,a}=h_{k,a}^{-1}.
\tag{13}
\]
r、γ、下一历史可随机且相关；0≤γ≤\(\bar\gamma_k\)。c 是另列确定费用，计入 r 的费用不重复扣。setup 若为独立 implicit 层，仍保该层，不改线性扣费。STOP 直接为 g_k(h)，不自动再过 continue 的 F。

被比较同一动作使用相同 β、δ、F，在全部需要输入域 \(0\le F'\le\alpha_k\)。若两侧 F 不同，另给其共同输入域 uniform 值差 ε_F,k。head 的 identity h/δ=1 不能替代另一个真实 profile。全文以下误差因子记 c^prop，避免与费用 c 混淆。

u_k(z) 是任意参考值表，可以是真参考最优值或有明示残差的数值表。对每一真实 h 与每一共同可行动作 a，需要完整联合耦合
\[
\Gamma_{k,h,a}\ \hbox{of}\ 
(r,\gamma,E_{k+1}(h'))\quad\hbox{and}\quad
(\widehat r,\widehat\gamma,z'),
\tag{14}
\]
在该耦合下
\[
D_{k,h,a}=r+\gamma u_{k+1}(E_{k+1}h')
-\widehat r-\widehat\gamma u_{k+1}(z').
\tag{15}
\]
它覆盖原 encoder 初值所诱导的状态、reward、discount/clock 和预算型别。只对旧策略已选动作有耦合，不能支持全历史最优值比较。

## 7. 一步误差：直接 readout 与距离上界两种入口

定理 2 给
\[
b_{k,h,a}=\varepsilon_{F,k}+
\alpha_k\left(|E_\Gamma D|+
\beta_{k,a}\sqrt{\delta_{k,a}}\operatorname{sd}_\Gamma D+
|c_k-\widehat c_k|\right).
\tag{16}
\]
它界定的是**同一个 lifted baseline u** 下真核 backup 与参考核 backup 的差。可与 sup 范数界取 min，或用 (8) 加强。风险/root/outer h 数值误差另加，不能冒充 law 误差。

(16) 无需 u 的导数或 Lipschitz 性，因为直接评价完整配对 readout。有限图可以计算 Γ 的全部原子；配对样本矩仅是经验数，未经统计覆盖不能当总体矩。

只有当改用分量距离时才需要正则性。若
\[
\|r-\widehat r\|_2\le\epsilon_r,\ 
\|\gamma-\widehat\gamma\|_2\le\epsilon_\gamma,\ 
\|d(Eh',z')\|_2\le\epsilon_z,
\]
并且 \(|u|\le M_{k+1}\)、u 在同域 L_{k+1}-Lipschitz，则
\[
\|D\|_2\le\epsilon_r+
M_{k+1}\epsilon_\gamma+
\bar\gamma_kL_{k+1}\epsilon_z.
\tag{17}
\]
证明为分拆
\(D=(r-\widehat r)+(\gamma-\widehat\gamma)u(z')
+\gamma[u(Eh')-u(z')]\)
及 Minkowski。再用 (6) 代入 (16)。

折扣误差乘**绝对值**界 M，不能只用 span(u)：不同折扣会改变常量 continuation。上述随机量须在同一 Γ 下；分别正确的 reward/clock/next-state 边际不能决定它们的乘积。

## 8. 参考残差、完整最优值与实际策略的传播

只对共同合法分支定义
\[
\widehat B_ku=\max\{\widehat g_k,\ \max_a\widehat Q_k^a(u_{k+1})\}.
\]
假设全部有关真实 h、全部可行动作满足
\[
|Q_k^{a,\rm real}(u\circ E)-\widehat Q_k^a(u)|\le b_k,\qquad
|g_k(h)-\widehat g_k(Eh)|\le b_k,
\tag{18}
\]
以及在完整参考状态域
\[
|u_k-\widehat B_ku|\le\rho_k,\qquad
\widehat B_ku-\widehat Q_k^{\bar\pi_k}(u)\le\eta_k.
\tag{19}
\]
选 STOP 时第二式也成立。所有误差半径、ρ_k、η_k 均非负。ρ 是相对真实参考 backup 的数值残差，η 是实际部署动作在该 backup 下的选择 gap；critic 训练 loss、优化残差或 critic AD 都不能代替。

终层 \(|g_H(h)-u_H(E_Hh)|\le e_H\)，定义
\[
c_k^{prop}=\alpha_k\bar\gamma_k,\qquad
e_k=b_k+\rho_k+c_k^{prop}e_{k+1},\qquad
a_H=0,\ a_k=\eta_k+c_k^{prop}a_{k+1}.
\tag{20}
\]

**定理 3。**
\[
|V_k^{*,\rm real}(h)-u_k(E_kh)|\le e_k,\qquad
V_k^{\rm lift\bar\pi,\rm real}(h)
\ge u_k(E_kh)-e_k-a_k,
\tag{21}
\]
从而
\[
0\le V_k^{*,\rm real}(h)-V_k^{\rm lift\bar\pi,\rm real}(h)
\le2e_k+a_k.
\tag{22}
\]

**证明。** 对固定同一实际 law，风险单调、平移等变且对 payoff 的 sup 范数 1-Lipschitz。孩子 continuation 统一差≤e，使 Y 差≤\(\bar\gamma_ke\)，经 F 后差≤\(c_k^{prop}e\)。STOP 无下一值依赖；max 保留统一界。

对真最优值，先换孩子为 baseline u∘E，归纳误差≤\(c_k^{prop}e_{k+1}\)；同 baseline 的真/参考 backup 差≤b_k；参考 backup 与 u 差≤ρ_k，得到第一式。

对部署策略，参考所选分支至少为 \(\widehat B_ku-\eta_k\)。真同分支 baseline 再减 b_k，真实部署 continuation 再减 \(c_k^{prop}(e_{k+1}+a_{k+1})\)。用 \(\widehat B_ku\ge u_k-\rho_k\) 完成第二式。从终层有限逆向归纳，并将两式相减，得 (22)。有限菜单和单调性也保证真实全历史最优包含该 lift 策略，故左端非负。证毕。

未来 continuation 误差的系数是 αγ，**不是** αγ√(1+β²δ)；后一个风险放大只用于不同 nominal laws 的均方耦合误差。不能将已包含未来误差的 2e_k 每层再重复相加。

展开式：
\[
e_0=\Big(\prod_{i=0}^{H-1}c_i^{prop}\Big)e_H+
\sum_{j=0}^{H-1}\Big(\prod_{i<j}c_i^{prop}\Big)(b_j+\rho_j),
\quad
a_0=\sum_{j=0}^{H-1}\Big(\prod_{i<j}c_i^{prop}\Big)\eta_j.
\tag{23}
\]
有限 H 不需人为 γ<1。α>1 或物理时钟导致误差放大时如实保留。状态依赖更细界可以逆拓扑递推，但不能只取真实尚未覆盖的 visited 子图。

定理 3 针对参考 greedy/近似 greedy 部署，不声称任意一个不连续的固定参考策略都自动具有 Lipschitz 值。若要比较任意固定参考策略，须对它自己的值表另立 (16)–(19)，或有独立正则性。

## 9. 完整 encoder 初值和跨输入聚合

真实 h 从完整初值开始。E₀须保所有影响菜单、law、费用和评价的公开信息，或将丢失信息的条件差计入 (14)–(18)。同 z 历史纤维必须统一满足；只拟合旧训练分布下的平均历史不够。

本稿固定输入分布 μ，选择
\(J=\int V_0(h_0(x))\,\mu(dx)\)，即 mean conditional NDU。
对同一 μ 积分 (22) 即得训练分布加权界。single NDU over mixed input/output law 必须把输入抽样另设一个风险节点，不能互换。

在参考模型内，若 u₀ 有真实 L₀-Lipschitz 界，机器/解析**完整初态** RMS 差≤ε₀，其值表读出误差≤L₀ε₀。但这不证明不连续 greedy selector 的策略值连续，实际选择仍须 (18)–(19)。仅给媒体 embedding 误差而漏 body mass/age/escape、belief、budget、clock、remaining steps 或 STOP 型别，不是完整初态界。

本稿不靠 critic AD 充当真 credit。若继续训练 encoder 参数，需要既有完整 Z₀ 导数或真实端点路线，并为新参数版本重建 law/状态覆盖。

## 10. 明确反例与拒绝边界

1. encoder 丢掉公开 bit，而两 bit 的最优动作相反；压缩数据拟合为零不能给所有历史的误差零。
2. 仅已访问动作 A 耦合精确，未访问 B 预测任意错；不能推出全动作最优值界。
3. discount 与 next-value 边际各自精确、相关性不同，γu 的值仍不同。
4. 近似状态允许真实不可行动作，输出再接近也不存在合法 lift。
5. 语义阈值附近的状态距离小不能代替 readout 界；用 (10) 仍需真实跨门概率与幅度。
6. 原未截断负概率区不等于新 simplex profile；冻结 head 一点的 original-feasible flag 不覆盖递归值盒。
7. β/δ/h 变化不能免费吸收到 Γ；费用层次也不改变。
8. 经验耦合矩不是真总体矩；adaptive 选择需共同有效事件或新覆盖。
9. 八条 native marginal 不能唯一恢复物理 joint law；(11) 是另行定义的模型。
10. 四原子固定人工 payoff 不等于自然语义 holdout，本文没有更改其评价。

## 11. 最小实现接口与现实缺口

一个 frozen model/encoder/actor 版本至少提供：

- 完整 state/初值、历史编码、预算与 STOP 准入；
- 每个可行动作的完整 joint law，含 shared latent、真实输出、费用/clock、失败与下一状态；
- 对该对象的真实/参考耦合，或统一的 coupling-moment 上界；
- 同一 β、δ、outer h、费用所在层、terminal readout 与跨输入聚合；
- 参考 u、backup 数值残差 ρ、部署选择 gap η、同域 outer slope α；
- 若不直接计算配对 readout，真实 M/L 或跨门概率界。

HIA 可实现有限 Γ 的边际检查、中心化矩、向外根区间和 (20)；它不因此证明真实 decoder law、encoder 充分性或语义质量。Rust MP1 的预算 owner 也需实际 backup 接入才涉及控制最优性。

最小未闭合现实接口是：**同一个真实多模态 context 上，至少两个确实改变内容的可执行 allocation/refinement 动作，保留同版本联合 output+cost+feedback 与固定独立评分；其误差覆盖候选策略所需全部状态/动作。** 四原子端点资格是已执行的数学与参数接线起点，不代替这些真实条件。

## 12. 同行范围

repository_audit_v3 对定理 1–2 作纯纸面窄核，确认两方向 lifting/compression、Jensen、penalty 非减、L² 有限性、零质量支持及中心化 Cauchy；未读本整稿，未执行候选。不得将其记录为全文接受或实验 PASS。
