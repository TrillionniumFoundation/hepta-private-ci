# 从共同质量恢复接入同参数递归 NDU 训练

## 0. 范围与结论

本附录是独立静态方法设计，不修改冻结 producer、输入、门槛、预算或原负结果，不产生候选，不执行模型、求解器、codec 或数值案例。ROOT 已报告：原 metadata stage 历史 UNKNOWN 并退役后，以新运输完成正常 stage，再首次启动原冻结科学菜单。本附录不消费该新科学作业的候选数值。

下一条训练路径应先取得按原三分配律和全部质量门接收的共同 checkpoint θF，再从同一 θF、同一真实公开历史图及同一可训练参数子类，为 mean 与原 implicit NDU 构造等预算局部提案，最后用实际 checkpoint、三律 codec 结果和严格递归区间逐个验收。恢复模型改善不替代质量验收，NDU 代理梯度也不替代实际目标改善。

目前不能预设 θF 存在。旧目标训练入口还硬绑定原始基点与公开分组，因此新 θF 需要新准入接口，不能直接送入旧入口。[S1, S2]

## 1. 原问题与阶段交界

令 c 为原八个 train context，m 为四个模态，ℓ 为 continuous_q、fine64_q、legacy_hamilton16 三律。对同一个共享模型 θ，

$$
Q_{c,m}^{\ell}(\theta)
=\sum_{\omega=0}^{72}p_{c,\omega}^{\ell}(\theta)
 \varphi_{c,m,\omega}(\theta).
$$

每个 p 来自该律的实际因果分配，每个 φ 来自实际输出字节解码后的原质量定义。全部原约束仍为 96 个位置：

$$
Q_{c,m}^{\ell}(\theta)\ge\kappa_{c,m}.
$$

三个律共享同一模型，不能把 context、分支或分配律替换为彼此独立的控制。原 baseline 在 continuous/fine 下并非共同可行点，因而不能从严格可行 trust region 假设开始。此处只引用已有独立接收，不重新计算。[S7]

当前 signed-κ 恢复包定义

$$
H(\theta)=\max_{c,m,\ell}(\kappa_{c,m}-Q_{c,m}^{\ell}(\theta))_+,\qquad
S(\theta)=\sum_{c,m,\ell}(\kappa_{c,m}-Q_{c,m}^{\ell}(\theta))_+.
$$

H=0 与全部原质量门通过等价，正式 θF 还要求域、完整动作、文本、实际参数编辑和原字保护通过。当前 H0>0 的有限 filter 要求

$$
H_1\le H_0,\qquad
H_1\le15H_0/16\quad\text{或}\quad S_1\le S_0-H_0/16.
$$

**命题 1。** 对完整可比较的实际质量结果，该 filter 严格减小 (H,S) 的字典序。

证明：若 H1<H0，首坐标下降；若 H1=H0，第一分支不可能成立，第二分支给出 S1<S0。H0>0 必不可少。H0=0 时此 filter 只保持质量可行，不证明 NDU 改善。

Q≥Q0 是旧方法附加条件，当前 signed-κ 包仅作诊断。一次 filter 通过不证明最终达到 H=0，有限候选均失败也不证明共同可行集合为空。阶段 I 的出口须保留：共同可行 θF、部分恢复、无可接纳恢复、固定菜单未完成。[S1]

阶段 II 沿用明确的主目标 J=J^{C,implicit}，即 continuous_q 下原 implicit profile 的八个 context 汇总；其他两 profile、其他两律完整报告。不能平均三个 profile 后称为原目标，也不能把一律改善说成三律改善。若未来增加 legacy 或 fine 部署目标硬门，应由新合同显式声明。[S1, S2, S6]

## 2. 旧训练入口的实际绑定限制

旧 shared_ndu_step.py 的可执行前提包括：

1. trainable_checkpoint 把完整 checkpoint SHA 固定为 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8。
2. public_skeleton 按实际公共输出字节分组后，要求基线恰好七组。
3. propose_fixed_pair 再次核对同一原始 checkpoint。
4. soft_graph 逐次比较实际基点 head、state、policy 字节，把该基点反馈作为常量。[S2]

这些门保证旧实验来源一致性。新接口应显式接收 ROOT 已正常接收的 θF、layout、全部 train tree、真实公开分组，再执行同等逐字准入；不应简单删除旧身份门。

新接口还应支持实际组数，并保留整个 cohort 中共享公共历史的别名。若跨 context 的 root 公共键相同，其条件混合须按原滤过构造。只有逐字证明 root 键两两不同后，才可使用逐 context 的等价分解。context 标签、相同潜变量或 opaque 标签都不是公开历史相同的证据。

θF 上反馈、codec 输出与分区必须重新绑定。原 48 条质量 VJP 来自 θ0 的固定反馈代理，不能成为 θF 上的新 NDU 梯度。

## 3. 固定合法 DAG 上的同参数伴随

以下为实数命题。F32 前向及有限精度 VJP 是数值实现，不能由此称为序列化目标的精确导数。

固定真实公开 DAG、固定 profile、固定根值线性组合系数和拓扑。节点 v 的后继值为 x_i，raw weight 为 w_i≥0，W=Σw_i>0，p_i=w_i/W。当某 w_i=0 时，下述导数限于可行单侧扰动，或限于已明确选取且 W>0 的光滑延拓；不暗示允许负概率。写

$$
m=\sum_i p_ix_i,\quad s^2=\sum_i p_i(x_i-m)^2,\quad
a=1+dt\,\beta,\quad b=dt\,\eta,
$$

$$
F(u)=au+bu^3=m-\alpha s^2,\qquad D=F'(u)=a+3bu^2.
$$

原 implicit profile 是 α=1/4、β=1、η=1/8、dt=1/8，所以

$$
F(u)=\tfrac98u+\tfrac1{64}u^3,\qquad D\ge\tfrac98.
$$

在当前桥的合法 x_i∈[0,1] 域内，

$$
A_i=\frac{\partial u}{\partial x_i}
=\frac{p_i[1-2\alpha(x_i-m)]}{D},
$$

$$
B_i=\frac{\partial u}{\partial w_i}
=\frac{(x_i-m)-\alpha[(x_i-m)^2-s^2]}{WD}.
$$

证明：固定 p 时 ∂s²/∂x_i=2p_i(x_i-m)。对 raw weight 有 dp_j/dw_i=(1_{i=j}-p_j)/W；对隐式等式微分即得两式。Σ_i w_iB_i=0，符合整体倍增权重不改变概率。[S3, S4]

从所需根值线性组合设置根伴随 λ，每条边向 child 累加 λ_v A_i。重复 DAG 节点必须累加所有入边。对同一参数排列 θ，

$$
\nabla_\theta J=
\sum_{\text{terminal }t}\lambda_t\nabla_\theta\phi_t+
\sum_{\text{branch }v}\lambda_v\sum_iB_{v,i}\nabla_\theta w_{v,i}.
$$

adapter、flow、head、policy 中同一参数的每次使用都属于这个和。不能逐节点独立优化后拼接极值。floor-mixture q=(1+11p)/16 应沿其实际权重链回传，B 不是把 q 当作 softmax logits 的导数。

旧 soft_graph 将 F32 policy tensor 转为 F64 后保持 p/p.sum 的连接，再形成 floor-mixture；组内 raw leaf mass 与根 group reach 同时进入权重向量。因此共同 leaf mass 在两层的不同用途均须参与同一次 VJP。只回传 terminal、只回传 policy 或提前 detach 都改变目标导数。[S2]

该命题要求 θ↦φ、θ↦w 在该点可微、profile 固定且全部 RHS/值域合法。四模态最小质量出现 tie 时，不能把框架给出的数值方向自动称为唯一解析梯度。应记录 tie，允许有限提案接受实际检验，但未处理的不可微点不适用下文光滑 Armijo 命题。

当前桥内部 running reward 为零，fee 已在 terminal 扣一次。它不自动提供 learned profile、一般 running reward、随机 edge reward 或高阶导数；独立 signed-interval 理论也不能未经实现准入而改变当前 [0,1] 域。若将来根值组合系数、running reward 或 profile 依赖 θ，必须另加相应导数项，不能沿用这里只含 terminal/raw-weight 两路的公式。[S2–S4]

## 4. 文本保护与真实参数子类

当前包保护 adapter_w、adapter_b、head0_w、head0_b 共 291920 个 F32 words，逐字复制包括负零；其余 535203 words 可变。充分性来自实际 text-initial-memory 路由：文本 head 使用 initial state，后者只由固定输入、adapter、mask 得到；可变 flow 不直接改变该初始文本记忆。[S1, S5]

若从 θF 继续同一保护，研究的是原模型的受限参数子类。不能称全部 827123 参数都更新，不能把受限子类无改进当作完整模型无改进，也不能声称基础 encoder 已训练。当前输入是 bank 的固定 preencoded embedding；训练 adapter 和训练原始多模态 encoder 是不同任务。

每个最终 checkpoint 仍应逐字验证保护块；不能依靠零方向而执行 add-zero。若解除保护，需另行处理 κ_text=1 的全支持等号边界。soft text score 不替代实际 target bytes 相等门。

参数半径也有两种参照。当前恢复 cap 约束 θF−θ0；未来从 θF 再走一步，不应把只核 θarm−θF 的 1/8 当成已核 θarm−θ0 的原 1/8。若沿用原总半径，应保留

$$
\|\theta_{\rm arm}-\theta_0\|_2\le1/8
$$

以及新合同声明的局部步长门，并分别保存 θ0→θF、θF→θarm、θ0→θarm 的实际 F32 编辑。名义基底范数和 box 投影不能替代最终 word 级范数。[S1]

## 5. 代理局部改善究竟能证明什么

设固定公开图、合法域内的代理目标为可微的 Jhat，且其梯度在邻域有 Lipschitz 常数 L_J。令 g=∇Jhat(θF)。对 d 满足 gᵀd>0，Taylor 下界给出

$$
\widehat J(\theta_F+\lambda d)\ge
\widehat J(\theta_F)+\lambda g^\top d-\tfrac12L_J\lambda^2\|d\|^2.
$$

因而在 0<λ≤2(1−η)gᵀd/(L_J||d||²) 时满足 η∈(0,1) 的代理 Armijo 改善。该结论没有说固定三尺度菜单一定包含这样的 λ，也没有说 F32 投影后的参数等于该实数路径。

若第 i 项代理质量有已证梯度 Lipschitz 常数 L_i，且同邻域内存在真实统一误差界

$$
|\widehat Q_i(\theta)-Q_i^{\rm actual}(\theta)|\le\epsilon_i,
$$

则充分的实际质量保持条件是

$$
\widehat Q_i(\theta_F)+\lambda a_i^\top d
-\tfrac12L_i\lambda^2\|d\|^2\ge\kappa_i+\epsilon_i.
$$

这是条件性充分条件。现有 48 VJP 和保存 Gram 不提供 L_i、ε_i，也不提供 θF 的新导数；不能把线性残差非负当成这条不等式已证。F32 更新、codec 量化、Hamilton 计数边界及公共分区变化都须分别处理。当前最小可执行保证仍来自完整实际端点验收，而不是虚构这些常数。

## 6. 固定公开图上的代理误差传递界

下面给出可复用的严格界，同时说明它为何尚不是当前实验的误差证书。设 R 为原 implicit 单节点算子，所有后继值位于 [0,1]，p、q 为同一 child 菜单上的概率分布。用 TV(p,q)=Σ|p_i−q_i|/2。

**命题 2。**

$$
|R(x,p)-R(y,q)|
\le \tfrac89\|x-y\|_\infty+\tfrac{10}{9}\operatorname{TV}(p,q).
$$

证明分两步。固定 p 时，CE=m−αVar 的各 x 导数为 p_i[1−2α(x_i−m)]≥0，导数和恰为 1，因此 CE 对后继向量的 sup norm 是 1-Lipschitz。F 的逆为 8/9-Lipschitz，得到第一项。

固定 x，在 p 与 q 的线段上，概率微分的系数可写为 f_m(x)=x−αx²+2αmx。若 support 范围长度为 R0≤1，f_m 在 support 上单调，且其振幅不超过 R0(1+αR0)≤5/4。零总质量的概率差与该系数配对不超过 (5/4)TV；再乘逆函数的 8/9 得到 10/9。[S3, S4]

若两层图及全部公共别名匹配，terminal sup 误差≤ε，根条件概率 TV≤δ0，每个对应 child 的条件概率 TV≤δ1，则包含根 STOP 的保守界是

$$
|J_{\rm actual}-J_{\rm proxy}|
\le \tfrac89\epsilon+\tfrac{80}{81}\delta_1+\tfrac{10}{9}\delta_0.
$$

证明：child 误差≤8ε/9+10δ1/9；根输入包括直接 STOP terminal，因此其 sup 误差≤ε+10δ1/9。再用命题 2。八 context 的固定概率平均保持该统一界。

这个界需要对应公共历史上的条件概率误差，不是只给总体 leaf TV 就成立。归一化到低 reach 公共组可能放大条件误差。它也要求相同的图/别名；公共分组变化不能悄悄纳入一个零 ε、零 δ 的“误差很小”结论。

**分区反例。** 此处明确使用 F(u)=u 的 mean-variance profile，并限定 0<α≤1/2；它不是原 implicit cubic profile 的数值反例。取四个等概率叶值 (0,0,0,1) 和两层图。在第一种公开信息中四叶合为一个 child，根只有该 child；值为 1/4−3α/16。在第二种中两组分别为 (0,0) 与 (0,1)，根各占一半；值为

$$
\tfrac14-\tfrac{3\alpha}{16}+\tfrac{\alpha^2}{16}-\tfrac{\alpha^3}{64}.
$$

在上述 0<α≤1/2 范围内，差为 α²(4−α)/64>0；α=0 时差为0。叶概率与 payoff 完全相同，唯公开分组不同，因此该 mean-variance 递归确实依赖公共分组。这一纸面反例不产生新的实验数据，不是原 implicit profile 的已执行案例，也不是对实际 catalog 分区的断言。

对无条件模态质量 Q，叶概率/叶质量的两项精确分解已经足够；分区不是额外的 ΔQ 加数。对递归 J，分区另影响条件递归，必须按真实完整 cohort 重建。两种任务不可混淆。

## 7. 一个可实施的后继局部方向模型

只有正常接收共同可行 θF 后，才准备新的目标任务。最直接的共同模型是以实际质量为中心，用 θF 上重新计算的固定反馈代理导数预测增量：

$$
Q^{\rm model}_i(\theta_F+d)=Q^{\rm actual}_i(\theta_F)+G_i^\top d.
$$

这使 c=0 在 θF 已通过的所有原质量线性门中可行，但不声称代理绝对质量等于实际质量。令 d=Bc，共同基底 B 先施加四块文本 mask，再按新基点实际 headroom 与 L2 规则归一化，两目标使用完全相同的 B。保留 coefficient L1 帽、box 和原总参数半径的名义模型；最终 F32 word 仍单独验收。

一个明确的局部提案问题是

$$
\max_c\ g_{\rm arm}^{\top}Bc-\tfrac{\zeta}{2}\|Bc\|_2^2,
\quad
G_i^\top Bc\ge\kappa_i-Q_i^{\rm actual}(\theta_F),\quad
\|c\|_1\le1,
$$

并加入新合同明确的 box/总半径约束。这里 ζ≥0 只是固定的提案正则化参数，不能改称原 NDU 的偏好系数。模型无可用非零方向时保留零方向，不能靠删质量行、改 κ 或加资源强行制造成功。

48 条旧 θ0 VJP 不足以形成该新 G。若沿用当前两类质量代理，则 θF 的 48 条质量 VJP 要重新产生并保存，fine 实际门仍独立评估；不能把共享 continuous 代理说成 Hamilton 真导数。两个目标的梯度也必须在 θF 重新计算。

为避免质量基底恰好缺少目标方向，可在新合同中预先固定共同扩展族：48 条新质量方向，加 mean 与 implicit 两条新目标方向，两目标共同使用这 50 列。它是新的方向族，不是 48 列模型的等价预条件；不得在观察候选得分后才添加有利于某一目标的列。所有新增 GᵀB 和目标收缩都应重新计算、保存并计费。

该建议不是当前冻结菜单。它需要新的有限迭代/精度/内存/工作预算合同。若新公共图允许逐 context 的等价分解，8 个图各 6 个质量 VJP 加 2 个目标 VJP 共 64 次；若有跨 context alias，必须按完整 cohort 建图并重新预算图保留或重建成本，不能直接沿用旧逐 context 调度。

有限 QP 或投影只产生方向，不证明局部最优、KKT 点或可行集合非空。正行缩放在精确 Hildreth 中不改变对应 primal 轨迹；变量换元或方向族扩展则可能改变有限算法。它们的作用应分别报告，不能混为“归一化已解决收敛”。

## 8. 有限实际接纳给出的严格结论

未来目标任务先冻结两臂全部参数端点，再逐个重建实际树。可以预先采用与当前尺度形式相同的 λ∈{1,1/2,1/4}，每臂三点，共六个新 checkpoint；θF 作为两臂共同已接收 anchor。所有新点仍逐一检查原三律、96 κ、文本、动作支持、合法递归域、保护字节和实际参数编辑。跨 cell 或分区变化应如实报告，但在完整实际门通过时不能被暗中当成原科学失败。

设主目标的严格区间为 J(θ)∈[Lθ,Uθ]。一个充分接纳条件是

$$
L_{\rm candidate}>U_F
$$

且完整实际门全部通过。由区间包含性立即得到真实主目标严格改善；这条结论不需要声称代理线性模型准确、不需要固定实际分区，也不需要声称有限求解器收敛。反过来，区间重叠仅表示该固定精度下不能认证严格改善，不能改写为数学相等或无改善。

两臂须共用 θF 原字、train 数据、公共图来源、允许参数、共同基底、方向模型约束、迭代上限、λ 菜单及端点验收。profile 作为唯一目标差别之一应预先固定，不能让 mean 使用更弱的模型或更少资源。

保留三个角色：

- A：完整合格 mean 家族中按 mean 目标选择的推荐；
- B：完整合格 mean 家族中主 NDU 最强的对照，若固定区间不能全序排序则显式保留未决关系；
- C：合格 NDU 家族的推荐。

若要证明 C 严格胜过整个 mean 家族，充分门是

$$
L_C>\max_{\theta\in\mathcal F_{\rm mean}}U_\theta,
$$

其中 mean 家族包含共同 anchor θF。只比较 C 与 A 不足以排除 mean 家族中另一个端点 NDU 更强。保存全部家族、所有失败项和固定 tie 规则；重复 checkpoint 也保留其角色身份，不借去重减少既定菜单。

若没有新的合格严格改善点，出口是 NO_ACCEPTED_OBJECTIVE_IMPROVEMENT，保留 θF。该出口不等于 θF 为局部或全局最优。若 θF 本身未获正常独立接收，目标任务根本不进入。

恢复可能牺牲效用以达到原质量约束。因此所有三 profile / 三律均需同时报告 θ0→θF、θF→θarm、θ0→θarm 的比较。只证明 θarm 比 θF 好，不自动证明它比 θ0 好。heldout 不进入任何提案、修复、λ 或家族选择；候选冻结后的 heldout 和 cold-load 是另行固定的独立验收。

## 9. 实施次序与未闭合项

推荐的最小次序只有一条：

1. ROOT 接收恢复阶段的真实完整结果，判断是否存在共同 θF；没有 θF 时保留恢复问题，不启动目标臂。
2. 新身份的基点适配器接收 θF 及其真实 train 树，重建完整公共 DAG，并明确受保护参数和总编辑参照。
3. 在该同一基点重新计算质量和目标 VJP，建立两臂共同的有限方向模型；零方向始终作为模型与实际 fallback。
4. 预先冻结全部两臂端点，完整重建三律真实输出；以原 κ 和严格主目标区间接纳。
5. 独立接收完整文件和数值关系后，才讨论 heldout、cold forward、发布采用或下一轮。

闭合的是本附录中的条件数学：固定 DAG 的共同参数伴随、原 filter 的严格下降性质、固定图误差传递界、有限区间接纳所给的真实改善，以及公平 mean 家族比较所需的充分门。它们不证明新基点存在、不提供尚未计算的 VJP、没有给出真实 proxy 误差常数，也没有执行新模型或新目标臂。

现有固定 catalog / 固定 leaf law 的政策类全局上界，不能直接充当可变 generator、变化 leaf payoff 和变化公共分区的 full-θ 上界。局部方向模型、有限候选或一次严格改善都不是全局最优证明。本文也不将可实现共享 θ 的非矩形策略类替换为逐节点可独立选择的 Bellman 控制类。

## 来源标识

[S1] 本次冻结 run_signed_kappa_restoration.py，Git 437d509f24305e894c3ca8e2935832ae36a74a27，77758 B；signed_kappa_restoration.py，Git e4e26ebb2498bf8839db8e6d6c92059269591c31，43360 B；INPUT Git 7ac4e79a850053cfec9774ebfc7f9cdc5b5d16db。

[S2] shared_ndu_step.py，Git bcdbd667b56a6ae5ea01c13283308801ca33bbc1，25353 B，SHA256 dfac038e23e2a509ceef3d93f55d16519545cc071bbe71b34ae822f5ac8dae13。

[S3] neural_ndu_bridge.py，Git 9ec11c09d1b2016801296f6d8518a77df92aaa7b，8779 B，SHA256 d4afc85ea18350bbc712fe5e8224efa8369e6b99da2a29a084f77c4a9262e9e6。

[S4] recursive_ndu_adjoint.py，Git 12d44ff17840810bf24348e1d89343cb5563cf9f，8999 B，SHA256 25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71。

[S5] neural_media_model.py，Git 281650ab9c84f747bf87d44b771c5837e12ae51b，42699 B；neural_media_tree.py，Git ae8ae423f7811f6b896e9da2039fe07a426b9b0f，24665 B。

[S6] actual_ndu_assessment.py，Git 496220f29ebef58f818ae9a0331ce38c8f664295，21617 B；本文使用其原三律三 profile 的实际评估语义，不执行该模块。

[S7] ROOT 已报告正常接收的 full-θ baseline / paired-step 实际质量：continuous/fine/legacy 原 κ 通过数分别为 baseline 16/16/32、mean 18/18/23、NDU 17/17/27，原选择为空。本附录没有重算这些数据；相关原件为 BASE/full_theta_rational_receiver_v1/actual_one/RESULT.json 及后继三层接收记录，原负结果不改判。
