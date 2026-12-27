# Additive lift 与 rational-grid 训练稿的独立数学审阅

结论：在两稿明确采用的固定图、固定参数域、原 Reader 算序和既有校准事件条件下，未发现需要推翻主结论的数学错误。margin perceptron 的严格次数界、满秩 Gram 最小范数提升、squared-hinge 上界与光滑常数、Q24 网格 3/2 tick 界、真实舍入下降修正、成本份额联合凹性和解析步长均成立。

有一处应精确修正的维度表述：秩不足时，目标势应逐列属于对应设计矩阵的列空间；若使用“行空间”，必须明确指对应 Gram 矩阵。另有四项实施口径应写清：分数 S 的 Q24 单位、成本份额全部系数固定与正域、期望成本比的含义，以及浮点缩放后的实际残差。它们不是新增科学资格，也不证明当前 240 行已经可参数化实现。

本审阅没有执行训练、求解器、Reader、图、flow、H 或新 fixture；没有修改原文、源码或普通 ref。下列证明是符号审阅，不冒称新实际检查通过。

## 1. 原件和审阅范围

| 原文 | 固定身份 |
| --- | --- |
| ADDITIVE_PARAMETER_CONSTRUCTION_ZH.md | commit 5309d6b4155bc883097d35a9a382a4f441ebe52e；blob 048e5a89f3691529639fa5fc8ecf519d465f4ec5；5,557 B；SHA256 a29af34a914f34c6c05c08356c7f46710918c1cf0a2de1ce5d39ce2796a15bee |
| RATIONAL_MARGIN_AND_GRID_TRAINING_ZH.md | commit cb411c89a53e43d36e7c381b72d78e66b7e0cae8；blob 463310c49c407fcd6a78c3d0e147011b94a70409；8,177 B；SHA256 cba700adbfba7712774560a2eeb68143a3bab200e578ebbbc46fbf0cd370e59b |

两份原文均完整读回、长度和 SHA 核同。以下行号对应这两份原字，不代表后继修订。

同时从此前已缓存的原始 source 核对以下完整函数块，未进行新的仓库遍历，也不把这些函数块审阅称作三个模块逐行重新审完：

- english_pair_math.py：rnd、head；7,124 B / 487f9f55e20cfb862b43979eed0df9f044b7ace49026e71005a34adda735f90c。
- english_pair_fit.py：quantized_critic、critic_projections、critic_scores；10,797 B / 6daad6bb2cff740ec70d4383c770e07ec0cc4a2e24c282e6c7bc4f39549a25b4。
- english384_head_export.py：export_head；5,609 B / f8a2af2bdbd4076b8436b1e68348be1b8f06533f6bfecb8e74ff28ba18072fc2。
- common_clock_reference.py：selected_action 及 charged root-action 注释；18,142 B / 7d846af8c44807b65ebc9185abc0c7034b2476107347d1daf61f13d9ceafeeed。

这些原函数保持 side bias=0、一个 control bias、query=key=0、value=local，和合法唯一最大值否则 slot3 的实际选择器。没有把训练中的最小索引平局规则当作部署规则。

## 2. Additive 稿逐项审阅

### 2.1 Margin perceptron

令 d_sb 是把 ψ_s 放入目标列、−ψ_s 放入竞争列的展平差向量。三个 one-hot 块给 ||ψ_s||²=3，故 ||d_sb||²=6。触发更新时 w·d_sb<1，更新为 w'=w+d_sb，因此
\[
\|w'\|^2-\|w\|^2=2w\cdot d_{sb}+6<8.
\]
若存在 ||v||=1 且对所有合法 pair 有 v·d_sb≥γ>0，则 M 次更新后
\[
v\cdot w_M\ge M\gamma,\qquad
M^2\gamma^2\le\|w_M\|^2<8M.
\]
对 M>0 除以 M 得 M<8/γ²，严格号正确。它是条件性更新次数界；不能从固定预算耗尽推出不可分。每次只选一个最高合法竞争者，不改变该证明，因为分离前件覆盖全部合法 pair。若出现没有竞争者的行，该行约束为空，应直接视为通过；当前固定行仍以真实合法菜单为准。

这里的有限离线索引只定义可训练加性势。部署仍须通过数值特征计算，不产生按隐藏世界或 gid 查询的免费表。

### 2.2 Gram 提升和最小范数

对满行秩 X，令 W0=Xᵀ(XXᵀ)⁻¹U。显然 XW0=U。任意另一解 W=W0+N 满足 XN=0，而
\[
\langle W_0,N\rangle_F
=\operatorname{tr}\big(U^\top(XX^\top)^{-1}XN\big)=0.
\]
故 ||W||_F²=||W0||_F²+||N||_F²。两侧及 control+bias 矩阵各自的最小 Frobenius 范数结论成立。这是对已经固定的势等式的最小范数，不是整个排序可行域或 L1 约束下的最优性证明。

**精确替换建议 A1（原第32行第一句）：**

> 满秩是充分条件；秩不足时，应逐列检查 U∈range(X_L)、V∈range(X_R)、B∈range(C)，等价地检查它们属于对应 Gram 矩阵的像空间。只有相容时才能用相应 Moore–Penrose 解实现原势；不相容的近似 ridge 解不能称为精确实现。

原“目标势位于行空间”若指 X 的行空间，维度并不匹配；若作者本意为 Gram 的行空间，上述替换直接消除歧义。没有据此断言实际 48/48/5 矩阵秩不足或目标不相容；本次未计算它们。

控制组如果只有 mask 不同而 c 相同，C 会有重复行，任意独立 B_g 不一定可实现。原文已正确保留该限制。最小范数不能替代 side L2、control L1、bias、整数 L1 与实际 clip 门。

### 2.3 公共缩放、残差和部署

如果提升后的每个动作 score 相对势的误差至多 ρ，那么每个 pair gap 最多损失 2ρ。对精确共同缩放 α>0，gap 至少 α(µ−2ρ)。因此量化前后误差上界 E_s 下，
\[
Q\alpha(\mu-2\rho)>2E_s
\]
确实足以保留严格目标次序，配合原 score 内带和几何条件即可。没有证明满足几何的第一个缩放一定同时满足此 gap；原文“任意小缩放不保证可实现”正确。

**实施限定 A2：** 第38行中的 z 必须是缩放后的实际 master score。若用 F64 存储执行缩放，幂二缩放在无额外舍入时可直接沿用 α(µ−2ρ)；若发生下溢或其他额外舍入，应对存储后的 master 重新界定 residual，或显式扣除该误差。最终原 Reader 全行检查仍是必要的既有接合，不因符号缩放而省略。这个限定没有指认当前任何实际参数发生下溢；当前还没有这次 lift 实际。

### 2.4 同策略价值和成本

第44行是充分条件，不得读成“只要标签相同就已经接入 NDU”。实际 score 会不同；应沿已修订的 score-erasure 操作状态同构，保持输入、paid/held、输出、P、服务、时钟、费用和失败法则，再从相同动作得到相同后续状态。score 若还被用来更新 P、预算或别的转移，单纯排序匹配不足。

建议把“查询的事件保持”明确写成：

> 查询返回的数值允许变化，但在擦除仅用于动作比较的 score 字段后，收费查询及其后继的操作状态相同；其他消费者不得依赖这些 score。

这与原文已经写出的角色限制一致，不增加新操作或新门。

## 3. Rational-grid 稿逐项审阅

### 3.1 有理 squared-hinge 上界与全梯度

令 v 在目标块为 φ、竞争块为 −φ。h=(r_+)²，r=1−(θ·v−δ)/τ。因 u↦(u_+)² 的导数为2u_+且为2-Lipschitz，
\[
\nabla h=-2r_+v/\tau,\qquad
L_h\le2\|v\|^2/\tau^2=4\|\phi\|^2/\tau^2.
\]
逐合法竞争者求和给 L_f≤4k||φ||²/τ²。Λ>0 时全损失 F=Σ(λ/Λ)f 可取对应加权 L_F；不能漏掉 whole-theta 的目标块和竞争块。

若原错误选择蕴含一个合法 pair 的 m≤δ，则该项 r≥1，从而 h≥1。该必要条件覆盖目标是或不是 slot3 的情况，不需要把“原选择器有 tie 时回3”误改为最小索引。

在 |z_a|≤1/16−E_s/Q 且 δ=2E_s/Q 时，m≥−1/8+δ，故 r_+≤1+1/(8τ)。||v||≤sqrt(1602)<41，因此
\[
\|\nabla f_s\|\le 82k_s(1+1/(8\tau))/\tau
\]
是合法保守界。函数在 hinge 接点 C¹ 且梯度 Lipschitz，但无需二阶处处存在。固定输入和有理 θ、τ、δ 后，loss/gradient 可用精确有理算术得到。

### 3.2 三个 RNE 与 E=3/2

设参数整数词为 W_L、W_R、W_C、B，θ 等于这些词除以 Q。原 side bias 必须为0。原 head 代码中 query/key 都为0；value/local 用相同点积和相同 RNE；attention relation 返回该整数 value，最后平均不引入新的误差。原 side 整数 L1≤3Q 且 |x_j|≤Q，使未截断 side score 的绝对值≤3Q，原 ±8Q clip 不会激活。

在原 final clip 不激活时，原 Q24 score 正是
\[
S_a^{24}=
\mathrm{RNE}(W_L^\top x_L/Q)+
\mathrm{RNE}(W_R^\top x_R/Q)+
\mathrm{RNE}((BQ+W_C^\top c)/Q).
\]
每个 RNE 的误差至多半 tick，故 |S_a^{24}−Qz_a|≤3/2。BQ 必须保留在第三个 RNE 内；ties-to-even 不能一般把整数 bias 从 RNE 中拆出后另加。原文已采用正确算序。

**精确口径 G1（建议补于第41–45行）：**

> 这里 S_a 指 final positive utility rescale 之前的 Q24 score；原 critic_scores 返回的完整整数还乘以 256·64。这个正公共比例不改变选择，但不能把完整返回值直接代入 |S_a−Qz_a|≤3/2。

原 bounded Q24 grid 系数可被 F64 精确表示，exporter 不再产生系数量化误差。这里只移除了系数误差，没有把三个运行时 RNE 误差也删掉。δ=3/Q 正好覆盖两个动作各3/2 tick 的差误差。

### 3.3 真正网格更新的误差和下降

D=4×801=3204。逐坐标 RNE 给 |e_j|≤1/(2Q)，因此
\[
\|e\|\le\sqrt{3204}/(2Q)<57/(2Q)=\rho.
\]
这包括四个 control bias，不包含额外八个 side bias。η=0 且原 θ 在 grid 上时 e=0；原文的单独处理正确。

在已成立的 pilot 覆盖事件上，给定 θ/pilot，固定 batch 规则且 ||Ybar||≤B。令 θ*=θ−ηYbar，η≥0。L_F 光滑性先给原 Δ_lo。又
\[
\|\nabla F(\theta^*)\|
\le\|\nabla F(\theta)\|+L_F\eta\|\bar Y\|
\le R_g+L_F\eta B.
\]
逐样本使用
\[
F(\theta^*+e)\le F(\theta^*)+
\nabla F(\theta^*)^\top e+L_F\|e\|^2/2
\]
并取条件期望，即得文中 Δ_grid。e 与 batch 相关不破坏这个一致上界；不需要声称 RNE 无偏。真实参数仍须通过 ηB+ρ 的几何安全条件，或另立投影更新证明。

### 3.4 成本口径

c_i=bar c_i+k0/n 确保
\[
n\sum_iq_ic_i=n\sum_iq_i\bar c_i+k0,
\]
完整 fixed work 没有漏掉。非负下降下界除以成本上界的方向正确；若下降下界为负，不能用同样理由把更大的分母称作可靠“每成本下界”。

**口径 G2：** 这里的性能比是“条件期望下降 / 条件期望成本（或其已证明上界）”，不是一般的 E[随机下降/随机成本]。后者需要额外联合控制，原稿没有给出，也不应隐含宣称。

## 4. §5 成本份额修正的完整核算

### 4.1 必须继承的固定域

以下不是新增资格，而是公式里的原有适用域，应在第89行附近显式列出，避免把 profile 系数随 t 改动：

> 固定 n≥1、每个 c_i>0、A_i≥0、m_hi≥0、L_F≥0、ρ≥0、R_g≥sqrt(m_hi)、统一 B 和有限常数 η_max≥0；t 属于继承原固定采样下限的 cost-share 多面体，所有参与分母的 t_i>0，H=Σt_i/c_i>0。这些系数在本次 (t,z) 优化中不随 t、z 改变。若另选 n，按固定 n 分别建立本问题，不据本段宣称 n 的连续联合凹性。

尤其，B 必须是统一 support 界；若 B 或几何安全 η_max 随 q 变化，当前函数和梯度需一起改写。原文第89行已明确 B 条件，这里补足其余原 solver 域。

### 4.2 变换恒等式

记 D=(n−1)m_hi，r=m_lo−L_F Bρ，C0=R_gρ+L_Fρ²/2。真实修正分子为
\[
\Delta_{\rm grid}=r\eta-\frac{L_F\eta^2}{2n}
  \left(\sum_iA_i/q_i+D\right)-C_0.
\]
由于 Σq_i c_i=1/H、ΣA_i/q_i=HΣA_i c_i/t_i、z=ηH，除以 n/H 得
\[
\Psi(t,z)=\frac r n z-
\frac{L_F}{2n^2}z^2
\left(\sum_iA_ic_i/t_i+D/H\right)-\frac{C_0}{n}H.
\]
所有 H 因子和 n² 均正确，没有把 fixed cost 遗落。

### 4.3 联合凹性与 profile 凹性

对正分母，z²/t_i 与 z²/H(t) 都是二次透视凸函数。它们乘以非负 B_i=A_i c_i、D，再乘负号；其余两项 az 与 −κH 仿射。因此 Ψ 关于 (t,z) 联合凹。约束 0≤z≤η_max H 是线性的，和原 cost-share 多面体共同给凸域。

Profile Φ(t)=max_{0≤z≤η_max H(t)}Ψ(t,z) 也凹：取两个可行 (t1,z1)、(t2,z2)，其凸组合仍可行；联合凹性下界该组合的值，再对组合 t 取最大即可。这里不能用“任意凹函数的逐点最大仍凹”作为理由；有效理由是这个共享凸可行图的 partial maximization。

### 4.4 解析步长和梯度

r>0 且 L_F F(t)>0 时，
\[
z^*(t)=\min\{\eta_{\max}H,\;rn/(L_F F(t))\}.
\]
若二次系数为零，目标对 z 严格递增，取 cap；若 cap=0，唯一可行 z=0。若 r≤0，Ψ≤0，独立不更新基线至少同样好，不推出真实学习无益。

固定 z：
\[
g_{t_i}=b z^2(B_i/t_i^2+Dd_i/H^2)-\kappa d_i,\quad
g_z=a-2bzF,
\]
其中 a=r/n、b=L_F/(2n²)、κ=C0/n、d_i=1/c_i。内点最优 gz=0，profile gradient 为 g_t；cap 激活时对 z=η_max H 求链式导数，加 η_max d_i gz。切换处 gz=0，两式一致。以上符号全部正确。

### 4.5 η=0 的独立选项

通用 ρ 公式在 z=0 给出 −C0H/n，这仅是保守下界，不能当作真实不更新收益。已知 θ 不变时 e=0、F 不变，独立下界为0。于是合并后的最优保证为 max(0,M)。有实际可行点 v 和有效全局 upper u 时，[max(0,v),max(0,u)] 合法。

这里的保证仍针对训练 surrogate 的期望下降率。要把新 actor 接受为更好的 output portfolio，必须另核同一完整策略的原递归 NDU、两个风险和收费/角色条件；本稿没有自动提供该接合。

## 5. 最终范围

审阅确认的是两份有限数学合同，不是 Gram 满秩、margin 可分、缩放存在、240行可实现、真实参数训练收敛、原生执行或推理收益的实际结果。新的 profile 系数尚无已接受实现，不能把原未修正的求解器输出改名为本目标最优。

建议 Root 保留两份原文，按 A1 的空间名称作精确修正，并统一 G1、G2 及 §4.1 的实施口径；A2/score-erasure 是已有实际参数与角色前件的明确化。无须因此扩展原数据、实验或资格家族。
