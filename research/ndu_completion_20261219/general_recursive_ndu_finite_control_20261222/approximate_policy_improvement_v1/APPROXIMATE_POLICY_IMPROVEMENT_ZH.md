# 有条件预算的有限一般 NDU：近似策略改进与训练证书
版本：source-only v1。本文只处理固定参数、完整有限条件 law 的控制问题；不运行模型、既有资格、H、宿主或编译器。新的四个有理数 fixture 也尚未运行。

## 1. 与已接受原语的精确接点

本包接续两份已存在的定义，不改变它们：[B1] 的条件预算 DP 负责根约束的可拼接化，[N1] 的有限一般递归算子负责效用。它们是两个不同的递推。

[N1] 对动作的完整联合 atoms 使用 p_i、可观察后继、指定中心噪声 m_i、驱动 f_i、物理费用和终端契约。它计算
\[
 \bar y=E_p y,\quad \Sigma=E_p[mm^\top],\quad z=\Sigma^{-1}E_p[my],
 \quad F_i=y_i+h f_i(y_i,z),\quad A(y)=\operatorname{clip}_{[\ell,u]}E_pF.
\]
指定噪声维度为零时 z=0 是该模型的定义；有噪声时必须证明协方差下界。保留 n_i=y_i−\bar y−z^\top m_i，以及 F 的回归 z_F、正交残差 n_F 和裁剪修正；不能把这些残差删掉后仍称同一 driver。[N2] 的 step 返回这些字段。

已接受的有限 ReLU profile 通过全部分段的导数下界核比较性。一般可导情形，未裁剪的第 j 个偏导为
\[
p_j\{1+h f_{j,y}+h(E_p f_{i,z})^\top\Sigma^{-1}m_j\}.
\]
这些括号在整个比较盒上非负是充分条件；ReLU 断点需覆盖两侧斜率。固定区间裁剪保序且 1-Lipschitz。只有 Lipschitz 上界不够推出比较性。本文不重跑旧反例，也不把 Expected/Entropic 默认枚举替换为新 driver。

资源向量中的 \(\eta=5\) moment 是期望的终端标记；一般 NDU 目标 U 可以使用另一个已声明的递归 f。本文不把“提高 U”“降低 moment”及四项硬约束互相替代。

## 2. 状态、目录与条件假设

固定一个参数/数值/费用 epoch θ。状态 x 至少包含足以执行的公开历史，或已证明充分的商状态；同时包含剩余 path budget β、条件资源承诺 b、horizon/rank，以及该模型真正需要的风险、累计支付、缓存、Emit 状态。使用历史作为状态是允许的，但不能把同一编码值自动当成同一状态。

在每个 x，给出非空有限目录 C(x)。目录元素 a 不只是动作名，还包括：
1. 一个完整联合条件 law，所有真实正质量分支和固定信息时序；
2. 每个公开可区分后继 e 的条件承诺 b_e 与剩余 β_e；
3. 真正可执行的控制、decoder、终端和全部费用契约；
4. 每个后继的同一目录及严格下降的 rank。

同一公开后继内的隐藏 atoms 必须共享同一可执行 continuation/预算承诺；不能让 actor 看到隐藏 m、label 或尚未揭示的结果。动作可以内含已声明的随机化，但它的实际联合 law 和抽签时序须进入 A。一般 f(y,z) 下不能用“各动作效用的概率平均”代替该随机动作的 backup。

以下是定理的条件，不是给神经系统自动签发的事实：
- 真 backup A_xa 在相应 continuation 盒内保序，且
  |A_xa(v)−A_xa(w)|≤L_xa max_e|v_e−w_e|，L_xa≥0。
- 真终端、所有真 policy/最优值以及 critic 使用的向量均在这些盒内。不同 atoms 指向同一后继时使用同一个值。
- 同一目录 C 已按第 6 节证明预算可行、信息合法、可拼接；没有遗漏被称为“目录内可选”的动作。
- 近似 backup \(\widehat A\) 与真 A 的比较采用相同菜单、后继映射、单位和时序，并有有效缺陷界 η_xa≥0，覆盖下文实际比较的向量。统一盒界足够，经过证明的更小覆盖域也可以。
- 所有用于取 max 的数值和误差界都可复核。训练 minibatch 的最大残差不是全目录上界。

记 U^σ 为真模型中执行 σ 的效用，V*_C 为该可行目录内最优值。有限性与比较性使 backward max 和拼接成立：[B1] 的预算归纳先给可行性，[N1] 的比较归纳再给 V*_C。它不是神经网络全局最优，也不是任意连续预算分配的最优。

## 3. Bellman 残差、模型缺陷与 argmax 误差分别传播

给定 critic v̂。终端有 \(|\widehat v_t-g_t|\le\varepsilon_t\)。非终端定义
\[
 \widehat T\widehat v(x)=\max_{a\in C(x)}\widehat A_{xa}(\widehat v_{e}),
 \qquad |\widehat v_x-\widehat T\widehat v(x)|\le\rho_x .
\]
actor σ_x∈C(x) 满足
\[
 0\le\widehat T\widehat v(x)
      -\widehat A_{x\sigma_x}(\widehat v_e)\le\alpha_x .
\]
α 是同一可行菜单的 backup max gap；不能把被预算剔除的动作、隐藏不可区分的续行动作或未付费搜索当成同一个 max。ρ、η、α 都须非负，未知值不填零。

**定理 1（有限目录近优界）。** 按 rank 从低到高计算
\[
 E^*_t=E^\sigma_t=\varepsilon_t,
\]
\[
 E^*_x=\rho_x+\max_{a\in C(x)}
 \{\eta_{xa}+L_{xa}\max_{e\in\operatorname{succ}(x,a)}E^*_e\},
\tag{1}
\]
\[
 E^\sigma_x=\rho_x+\alpha_x+\eta_{x\sigma_x}
 +L_{x\sigma_x}\max_{e\in\operatorname{succ}(x,\sigma_x)}E^\sigma_e .
\tag{2}
\]
则
\[
 |V^*_C(x)-\widehat v_x|\le E^*_x,\quad
 |U^\sigma(x)-\widehat v_x|\le E^\sigma_x,\quad
 0\le V^*_C(x)-U^\sigma(x)\le E^*_x+E^\sigma_x.
\tag{3}
\]
无后继的固定终端值可视为人工终端节点；它的真实端点误差必须计入，不能因 Emit 已返回而置零。

**证明。** 终端由假设。对最优值，
\[
|\,\max_a A_{xa}(V^*_{C,e})-\max_a\widehat A_{xa}(\widehat v_e)\,|
\le \max_a\{\eta_{xa}+L_{xa}\max_e E^*_e\}.
\]
再与 critic 残差三角不等式相加，得到 (1)。actor 满足
\(|\widehat v_x-\widehat A_{x\sigma_x}(\widehat v_e)|\le\rho_x+\alpha_x\)；
把真 child 值插入同一动作并用模型缺陷、Lipschitz 界，得到 (2)。
预算可行与可拼接性已证明 σ 属于 C，故最优值不小于其值；两条绝对误差相加给 (3)。归纳终止。□

此证明用真 A 的比较性确立最优控制语义；Lipschitz 只负责误差传播。若 \(\widehat A\) 仅用于有限点的残差和选动作，定理并不另靠它的比较性；若声称近似模型自己的 DP 最优，则也须证明它的比较性。现有有限 step 会独立拒绝不满足其 profile 比较门的模型。

若所有末端深度相同为 H，全部 L_xa≤L、ρ_x≤ρ、α_x≤α、η_xa≤η，终端误差≤ε，则
\[
 V^*_C-U^\sigma\le
 2L^H\varepsilon+\sum_{k=0}^{H-1}L^k(2\rho+\alpha+2\eta).
\tag{4}
\]
若深度不齐且允许 L<1，不能直接以 L^H 压低较早终端误差；应使用 (1)–(2)，或先把短路径补成真实恒等 backup 的统一深度图并相应取 L≥1。L=1 时是 2ε+H(2ρ+α+2η)；L>1 时不能宣传折扣收缩。

目录外的最优值还需要
\[
 V^*_{\rm full}-U^\sigma
 =\underbrace{V^*_{\rm full}-V^*_C}_{\Delta_{\rm catalogue}}
 +(V^*_C-U^\sigma).
\tag{5}
\]
除非给出目录内近优可行 policy 的明确 witness，\(\Delta_{\rm catalogue}\) 未知。增大安全裕量或减少预算分配目录可能扩大它；不能让效用误差界替它背书。

## 4. 相对一个已有可行 policy 的改进证书

较小 Bellman 最优残差并不是唯一可用证书。对 incumbent π，假设在 σ 可能到达的每个增广状态上都有一个合法、预算可行的 π-continuation witness。只有根 π 可行并不够：新的 b_e 可能容不下原 π。

设
\[
 |\widehat v_x-\widehat A_{x\pi_x}(\widehat v_e)|\le r^\pi_x,\quad
 e^\pi_t=\varepsilon^\pi_t,\quad
 e^\pi_x=r^\pi_x+\eta_{x\pi_x}+L_{x\pi_x}\max_e e^\pi_e .
\tag{6}
\]
同定理 1 的 policy 归纳给 \(|U^\pi_x-\widehat v_x|\le e^\pi_x\)。
从实际已算的候选 backup 得
\[
 \widehat d_x=\widehat A_{x\sigma_x}(\widehat v_e)-\widehat v_x,\quad
 m_x=\widehat d_x-\eta_{x\sigma_x}
          -L_{x\sigma_x}\max_e e^\pi_e-e^\pi_x .
\tag{7}
\]
于是
\[
 A_{x\sigma_x}(U^\pi_e)-U^\pi_x\ge m_x. \tag{8}
\]

**定理 2（安全的近似 policy improvement）。** 若每个相关状态的 m_x≥0，则 U^σ≥U^π。若 m_x 有负值，令 D_t=0，
\[
 D_x=\big[-m_x+L_{x\sigma_x}\max_eD_e\big]_+ ,
\tag{9}
\]
则 \((U^\pi_x-U^\sigma_x)_+\le D_x\)。

**证明。** (8) 先用候选动作的模型界和 critic child 误差下界 A_σ(U^π)，再用自身误差上界 U^π，直接得到。若后继 U^σ≥U^π，真 backup 保序，再用 (8) 得到当前非减。一般情形令 w_e=min(U^σ_e,U^π_e)，它仍在盒内。保序给 A_σ(U^σ)≥A_σ(w)，而 Lipschitz 给 A_σ(U^π)−A_σ(w)≤L max_eD_e。与 (8) 相加并取正部给 (9)，按 rank 归纳。□

若某状态的动作、联合 law、全部 child budget 分配、单位、时序和后继状态索引确实完全相同，则其**相对原 continuation 值**的真 advantage 恰为零，可用这个已证明恒等式替代 (7) 的保守负下界。只相同动作名、相同编码或没有测出的缺陷不能这样处理。

(7) 不是必要条件；不通过只是不获证。某个 child 严格改善也不保证根严格改善：裁剪可能有平台。一个直接停止门是给两完整可行 policy 分别评值，取得
\[
 \underline G=(\widehat U^\sigma-E^\sigma)-(\widehat U^\pi-E^\pi)>\tau>0 .
\tag{10}
\]
也可在明确的非裁剪线性段用已认证的非负敏感度传播正收益；必须记录哪些权重严格为正。没有公共 incumbent continuation witness 时可改用两套独立根值区间作 (10)，不能伪造逐状态 π。

## 5. 完整联合 law / g(y,z) 的可计算模型误差

这里给出充分界，而非把未知库函数、encoder 或机器误差当作 0。先固定所有动作的真实/近似后继对齐和 continuation 盒。设同一有限 atom 索引下 p、q 是概率系数，\(\delta=\frac12\sum_i|p_i-q_i|\)。指定噪声分别 m_i、m̂_i，且 E_p m=E_q m̂=0；仅相同可观察状态转移概率并不等于相同联合噪声模型。

假设 |y_i|≤Y、||m_i||≤M、||m̂_i−m_i||≤ε_m，真 Σ 的最小特征值≥κ>0。可用
\[
 e_b=2\delta MY+\varepsilon_mY,\qquad
 e_\Sigma=2\delta M^2+\varepsilon_m(2M+\varepsilon_m)
\tag{11}
\]
分别界回归右端和协方差差；经过完整验证的更紧界也可替换。若 e_Σ<κ，则
\[
 \|\widehat z-z\|\le
 \frac{e_b}{\kappa-e_\Sigma}
 +\frac{e_\Sigma MY}{\kappa(\kappa-e_\Sigma)}
 =:\varepsilon_z .
\tag{12}
\]
**证明。** 概率差的总变差给 Σ|p−q|=2δ；用 ||my||≤MY 与 ||mmᵀ||≤M²，再把 m 替换为 m̂ 得 (11)。矩阵最小特征值扰动给 ||Σ̂⁻¹||≤1/(κ−e_Σ)，逆矩阵恒等式给 ||Σ̂⁻¹−Σ⁻¹||≤e_Σ/[κ(κ−e_Σ)]，而 ||E_pmy||≤MY；代入两项分解得到 (12)。□

维度为零只适用已声明的 z=0 模型；不能用它回避一个真实的噪声通道。若 (11) 太粗而不满足下界，应报告不可认证，或另提供可检查的更紧矩阵界。

固定 h、同一裁剪区间。若在全部相关 (y,z,ẑ) 上：
- |f̂_i(y,z)−f_i(y,z)|≤ε_f；
- f_i 对 z 的 Lipschitz 上界为 L_z；
- 真 \(F_i(y)=y_i+h f_i(y_i,z(y))\) 在 atom 间的跨度统一≤S_F，
则一个充分 backup 缺陷上界是
\[
 \bar\eta_{xa}=\delta S_F+h(\varepsilon_f+L_z\varepsilon_z),\qquad
 |A_{xa}(y)-\widehat A_{xa}(y)|\le\bar\eta_{xa}.
\tag{13}
\]
**证明。** 插入 E_q F_true。概率项由有限标量 TV 不等式界为 δS_F。第二项逐 atom 用 driver 差和 z 差，q 权重和为 1；同一区间投影不扩大差。若改了 clip 的端点，还要加最大端点差；若改了 h，还要另计步长差乘 driver 范围。□

(11)–(13) 首先比较两个**精确数学表达式**。如果实际使用的 \(\widehat A^{machine}\) 并非上述 q、m̂、f̂ 的精确求和/求逆/投影，而是浮点算子，还需有效包围
\[
 |\widehat A^{machine}-\widehat A^{ideal}|\le\varepsilon_{\rm eval},\qquad
 \eta_{\rm total}=\bar\eta+\varepsilon_{\rm eval}. \tag{13a}
\]
浮点回归/线性求解误差可以放进 ε_z 或 ε_eval，但只能计一次；softmax、库函数、聚合次序和最终舍入都需覆盖。固定 dtype、少量样本 ULP 或库函数名称不提供这个全域界。只有本包的精确有理数参考，才因其定义及 checked 算术而使用 ε_eval=0。

S_F≤2(Y+hF_max) 是粗的可用界。ε_f 的定义必须覆盖 z 与 ẑ 之间的范围，包含 encoder 特征、固定参数、算子/浮点与状态映射变化；不能只用训练点的平均拟合误差。decoder/终端误差单列为 ε_t，不能和 driver 残差重复或漏算。概率系数相同但 m 的尺度变化，会改变 z 和 backup：新 fixture F2 专门检查这一点。

若出现真实正分支未列入目录、后继无法匹配、未证明中心化或协方差下界，则不能应用 (11)–(13)。可以先构造有公开映射的支持并集；零概率项的数值省算不允许删掉真实正支的预算 obligation。现有 step 只接收正 atoms，支持并集与零项投影是外层准入证明责任。

## 6. 条件资源裕量是另一份证书

对每个 resource 坐标 j，真条件聚合为
\[
 K_{xa,j}(b_e)=\sum_i p_i[c_{i,j}+(T_i b_{e(i)})_j],\qquad T_i\ge0 .
\tag{14}
\]
b 可以包含负的差值预算；T 的非负性而不是 b 的符号支撑归纳。给定完整可执行 child witnesses \(C^{\sigma}_{e}\le b_e\)，立即有真父资源≤K(b_e)。

假设所有候选分配满足 |b_{e,k}|≤B_k，资源模型误差逐 atom 为 |c−ĉ|≤ε_c、|T−T̂|≤ε_T，真 \(c_i+T_i b_{e(i)}\) 的第 j 坐标跨度≤S_R,j，则
\[
 K_{xa,j}(b_e)\le \widehat K_{xa,j}(b_e)+\zeta_{xa,j},\quad
 \zeta_{xa,j}=\delta S_{R,j}+\varepsilon_{c,j}
                   +\sum_k\varepsilon_{T,jk}B_k .
\tag{15}
\]
推导与 (13) 的概率插入相同；第二项用三角不等式，不要求 b 非负。序列化、舍入或网格承诺误差另给向外界，须明确在 child promise 还是 ζ 中计入，不能双计或漏计。

**可行接受门必须是**
\[
 \widehat K_{xa}(b_e)+\zeta_{xa}\le b_x \quad\text{逐坐标}, \tag{16}
\]
以及每个真实正支的物理费用上界 κ_i≤β_x、实际后继剩余预算与 β_x−κ_i 相接。期望或 TV 很小不能掩盖一条超资源支。c 是从当前真实状态新增的支出，已支付的 shared prefix 按缓存身份只记一次；未证明可重用的缓存、换头或重编码不能算成免费。root 基准差、费用单位、input-common/branch/选择/加载/decoder 费用必须重绑定到本 epoch；unknown 不取零。

**证明。** 子状态由归纳已满足各自真实承诺。T_i≥0 使 C_e≤b_e 在每个 atom 的资源变换后仍成立；求真期望，再用 (15)–(16) 得父资源≤b_x。path 约束不取期望，逐正支与 rank 归纳独立保持。终端 decoder 及最终费用是基例。□

原 same-μ 根约束通过 [B1] 的 terminal marks 同时进入这个向量：对于 C 的 n 个公开评估输入，
\[
 w_i^k=(1-\epsilon)/n+\epsilon1_{\{i=k\}},\quad
 G_{jk}=\sum_{i\in C}w_i^k(r^\sigma_{ij}-r^{base}_{ij})\le0 .
\]
四个 r 为 moment、负 quality、pixel、完整费用。主训练分布 P 的权重是另一个固定根 law。把这 4n 项逐顶点一起运送，才是“同一 μ”的约束；不能分别挑最坏 policy 或把每个状态单独最坏化。真实 label/target 可用于离线评分，但不能成为控制信息。

F3 给出：效用模型、critic、argmax 全部准确，仍能因资源模型差 1/100 而违规。缺少 (16) 时，任何“根效用误差很小，所以硬门可行”的论证都不成立。这不是重复旧网格不连续反例。

### 6.1 固定根 μ 不等于逐时刻重选 adversary

本文定理对一个固定的真完整 law 和已认证可行目录成立。若根不确定集 \(\mathcal W\) 不具矩形性，不得把 \(\inf_{\mu\in\mathcal W}U^\pi_\mu\) 替换为每时刻、每 history 独立的条件 inf。把所有根顶点硬约束运送为预算向量是一种精确做法，但它不自动把一个 robust utility 目标变成逐时刻 inf 型 NDU。

一个全正概率的最小反例：第一次观察 A/B，各概率 1/2；末端 Y∈{0,1}。根允许两个 law 的凸包：
\[
 P_1(Y=1|A)=1/4,\quad P_1(Y=1|B)=3/4;\qquad
 P_2(Y=1|A)=3/4,\quad P_2(Y=1|B)=1/4.
\]
任一根 law 都有 E Y=1/2。因此原 expectation driver 的固定根最坏值是 1/2。两个 history 各自取更差的条件核，却得到 1/4；对应的联合 law 不在原凸包。每个局部 backup 都保序、精确、L=1，仍无法纠正“换了优化问题”。这是集合拼接错误，不是 critic 残差。

可选的合法接法是：证明原不确定集及信息时序确实矩形；或显式保留根 law 选择和它的剩余一致性约束，证明新的增广状态/游戏递推与原根问题等价；或只在根比较各固定 μ 的完整 policy。普通 Bayes 后验或一个后验集合本身未必保存跨 history 的耦合，不能仅凭“加了信念”就宣称第二种接法已经完成。

若对所有根 μ 的**同一个**可行候选 policy 都有统一值界与改进证书，可直接在根取 inf 保持该界；但分别为每个 μ 找到不同的 actor，不给一个公共可执行 policy 的证书。两个已观察训练输入上的根门比较也不提供以上矩形性、状态充分性或全域误差界。

## 7. 可接现有 step 的训练与停止算法

输入是一个固定 epoch 的完整有限模型与预算目录，不是 minibatch 经验表。以下顺序不引入新 Owner：

1. **绑定。** 固定参数、encoder 信息映射、输入分布/IDs、完整 law、driver、终端 decoder、baseline 和全部费用。保留 objective/parameter/law/information/admissibility/units/cost 七项来源。未证明 Markov 的编码退回公开历史；无法表示合法 child 承诺则拒绝该目录。
2. **预算先筛。** 构造有限 child-budget 分配与真实正支预算证明；用 (16) 筛出非空 C(x)。保留被拒动作及 margin/未知原因。目录外最优差保持 unknown。
3. **critic 训练。** 可以用拟合、抽样或任意优化器产生 v̂，但证书阶段必须覆盖所有已宣称的状态、动作、终端和预算分配。v̂ 在盒外时重新构造明确的 clipped critic 并重算残差；不能只截误差数。
4. **实际 backup 评价。** 对每个动作，把 critic child 值填入 [N2] 的 step 输入，取得 value、bracket_lower/upper、lipschitz、z、residual、euler_z、euler_residual、projection_correction 和费用。solve 的 DP child 值不是当前 critic 值，不能冒用其 action rows 计算 ρ。完整保存所有拒绝与已发生工作。
5. **actor 与误差。** 同一 C 上算完整 max、ρ、α；结合有来源的 η，按 (1)–(2) 求界。或对已有可行 continuation π 用 (6)–(9)。仅随机搜索或 minibatch argmax 时，未验证的 gap 保持 unknown。
6. **接受与停止。** 先要求全部预算/信息/支路门，再要求 (10) 或一个完整证明的非减证书。未过时可保留仍属本 epoch 可行的 incumbent；如果它的费用/状态契约也已变，不能自动回退。预算耗尽或误差不能收紧时返回“未获改进证书”，不宣称训练收敛。若只需要近优，停止阈值是 E*+Eσ≤τ 加上已证明的目录差界，而不是训练 loss 看起来平稳。

若 backup 只有已认证区间 [l_a,u_a] 而非精确有理值，则 max backup 被 [max_a l_a,max_a u_a] 包围；可取 ρ 为 critic 到该区间两端距离的最大值，α=max_a u_a−l_σ。它们都须向上包围并非负；这给真实近似 backup 的合法界，不能把一次 F64 排序当成 α=0 证书。实际派发成本包括完整证书扫描，不把它算成免费训练后处理。

新源码 approximate_ndu_bounds_v1.js 只做这些**给定有来源界之后**的有理数公式归约；它不签发 η、比较性、状态充分性或完整资源 law。四个新 fixture 直接调用既有 step 14 次，不调用旧 20-case 入口、旧 42 个断言、solve 或枚举。它们演示：(i) 带 critic 误差的可证提升，(ii) 指定噪声模型差，(iii) 效用准确但成本越界，(iv) 完美 critic 下 argmax gap 的紧例。第 6.1 节另外给出非矩形根 law 的手算反例，不暗增一次运行。

## 8. 固定 generator 优化与权重更新的区别

定理 1–2 在固定 θ 的模型内成立。encoder 或 decoder 权重更新 θ→θ′ 会同时改变状态映射、联合 law、f、终端与费用；一次梯度下降或 600 步训练不自动给出这些界。

若旧 policy 可以合法提升为 θ′ 模型中的同一公开历史规则，而且其新资源证书有效，设在 θ′ 内已认证
\(U_{\theta'}^{\sigma}-U_{\theta'}^{\pi}\ge G\)，并独立证明
\(|U_{\theta'}^\pi-U_\theta^\pi|\le D_\theta\)，则
\[
 U_{\theta'}^\sigma-U_\theta^\pi\ge G-D_\theta . \tag{17}
\]
**证明。** 加减 \(U_{\theta'}^\pi\) 后分别用两条界。D_θ 可用固定 policy 的逐步模型/终端误差归纳求得，但必须覆盖全相关历史与参数变化。□
G>D_θ 才给跨 epoch 的严格改进；或者分别构造新旧根值区间直接比较。旧 policy 无合法提升、菜单改变或新费用未知时，(17) 不适用。

encoder 聚合可以接入同样误差分析：必须在每个编码纤维的所有合法公开历史上，有共同动作/预算菜单、可实现后继映射和统一联合模型/终端误差。只检验两个输入、状态位图或输出摘要，不提供这个量化。目标训练误差、梯度无偏性、样本方差和本文件的完整 Bellman 证书是不同对象。

## 9. 实现边界与来源

当前 Rust opt-in profile [R1] 的有限状态/atoms/有理数帽可以承载某些小目录的 step；它没有实现通用 4n 条件预算 frontier、真实神经 driver 的全域比较/机器误差验证，也没有自动认证 encoder 商状态。本包不声称已补齐这些生产接线，更不把两个训练 context 的通过推广到 P1078/C512 或未暴露域。

所有新增运行结果字段在本次交付时为 null。正文证明与手算 oracle 是源码审阅内容，Root 可在审源后单独运行固定入口。现有 source 与 actual 不改；任何新失败都应保留完整 partial 和首错。

- [B1] CONDITIONAL_BUDGET_DP_ZH.md，blob 1ae6f0c09df6af5d8196b511666b96aefee5d2fd；完整包索引 75e5a6617b6c932efc24c1409ba915fa339cbd56。原三 fixture 的 Root 实际 42 assertions 是独立历史事实，本包不重放。
- [N1] FINITE_RECURSIVE_NDU_ZH.md，blob 97445b8e5bf430b83ab6fe966c68ff7f89651e66，[固定正常引用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9cedb2a584a0144911efed109effbd9bbe5bfb57/research/ndu_completion_20261219/general_recursive_ndu_finite_control_20261222/source_v2/FINITE_RECURSIVE_NDU_ZH.md)。
- [N2] 同一 ref 的 [finite_ndu_control_v1.js](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9cedb2a584a0144911efed109effbd9bbe5bfb57/research/ndu_completion_20261219/general_recursive_ndu_finite_control_20261222/source_v2/finite_ndu_control_v1.js)，blob f38cc5c357a99052ebf306d0df23a4a2c4f87f9e；ndu_exact_arithmetic_v1.js，blob 8a735bd822d2e6f08fecffc31048d6222daf7d9f。原 v2 20-case actual 为 ec987174a994c78df958d3e2163c0bbc848cfcda，不作为本包运行结果。
- [R1] RUST_OPT_IN_ZH.md，blob a4920d8c1397d51612ed0046662b8653fbd2adb4。这里只引用已全文读取的接口/帽说明，不冒称本轮新读或编译全部 Rust 源。

完整 SHA256、大小、路径、阅读范围和新运行边界见 SOURCE_BINDINGS.json。本文的有限证明直接由以上已冻结定义推导，没有将预印本摘要或未读取论文当成附加定理前提。
