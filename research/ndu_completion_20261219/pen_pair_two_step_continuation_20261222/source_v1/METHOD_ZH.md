# PEN 两步条件续算：联合 law、根风险预算与可执行控制合同

状态：SOURCE_ONLY。本文以及两个参考 JS 未执行；原 stop-readout、9 分数 risk critic、16 个回退规则、α=1/8 actor、λ=1、数据划分及已保存不利结果均不修改。下面是独立后继的数学和算法入口，不是现有实验已实现递归 NDU 的声明。

## 0. 这次新增什么

现有三菜单 critic 在 (4,4) 预测完整终点 (8,4)/(6,6)/(4,8) 的联合 moment 与两输出错误率。两步控制必须在真实走到 (6,4) 或 (4,6) 后，以新计算出的状态决定余下两个 point。首步的目标因而是“按已经冻结的第二步策略继续”的条件值，不能把三个固定终点分数直接改名为 continuation critic。[S1,S2]

本文给出三个新的接口条件：四格联合错误 law 的相容性和塔式合成；不改变根同 μ 家族的条件资源分配；受限可执行程序而不只是 σ-代数适应性。固定有限反例分别区分这些条件。一般 NDU 的有界改进下界沿已核非线性比较定理接入，不把终端 entropic 实验推广成全递归训练。[S3,S4,S5]

## 1. 原生状态、动作与付费边界

原 HcsnPenPortfolioV1 同时持有两个不可克隆 PointSession；未选择的一路不推进。step 是唯一子 refine/emit 通道，先从共享 remaining 扣 reservation 转入 held，再按成功核验的实际 child delta 结算；不合法 delta 保留 held 并关闭。付费输出 paid_mask 后不能再 refine 该路。[S1]

本文后继只允许如下有向图；符号 L/R 各表示同一路的两次真实 Refine，而非免费跳到已保存数组。

| 当前 Ready | L 后继 | R 后继 | 结束 |
|---|---|---|---|
| (4,4) | (6,4) | (4,6) | 本后继不提前结束 |
| (6,4) | (8,4) | (6,6) 的 LR 历史 | 两次付费 Emit |
| (4,6) | (6,6) 的 RL 历史 | (4,8) | 两次付费 Emit |

在 (6,4) 使用 (4,8) 作“回退”不合法：它减少已完成左 point，且原 session 没有撤销/恢复接口。可以使用可达 R→(6,6) 作局部候选参考，但它不自动继承根部旧静态 (4,8) 的可行性。根比较仍对完整原 baseline，或对另行完整评估的 incumbent。

每一路的最小真实运行状态包含：原 input16 字节、model identity、completed_points、voltage/filtered/sum/last 各24个 F32 字、decay、model_delta、spikes、Ready/Emitted/Failed、active_cell、attempted_logits、已付 output 与错误前缀。联合状态再含 paid_mask、操作历史、共享 limit/used/remaining/held、控制调用计数。控制程序还需显式登记其 encoder context（如有）、自己的记忆、critic/decoder artifact、时钟和条件风险预算。[S1,S2]

原模型账户15维的上界是
\[
B_0=(0,1,0,0,0,0,0,0,0,0,0,0,0,0,0),
\]
\[
P=(2,0,24,48,48,24,24,24,24,0,0,24,24,1,96),\quad
E=(0,0,0,0,0,0,0,0,0,480,24,0,0,0,0).
\]
两路12point加2head上界为 \(2B_0+12P+2E\)。它是原细分操作的 reservation，不是未知物理价格；某些实际 hit 费用可低于最坏值。已走 (6,4)/(4,6) 时，最后两point加两个head至少需预约 \(2P+2E\)，并保留实际失败前缀。每次 feature copy、critic、selector、新 F64 head、序列化和可能预计算另有有限账户，不能塞成原15维中的零费用。

新 stop-conditioned D 并没有替换原 PointSession 的 paid F32 Emit。保存数据实现保留原 paid head，然后另算冻结 F64 D：48维输入是先以 F32 舍入 sum/8，再接 last，并非 sum/k；之后用固定 mean/scale 和独立乘加顺序得到10类。在线接入若仍按这个 profile，必须先真实支付原 Emit，再支付新 D；不允许用免费新 D peek 决定停止，也不允许从 teacher 的 Emitted 对象复活为 Ready。[S6]

## 2. 非预见性之外还需要程序约束

固定模型和完整输入 x 下，原 PEN forward 是确定性计算，σ=0。未来隐状态是 x 的确定函数；若 x 在初始数学信息中，单靠“策略适应 F_t”不能排除策略自己免费算未来 decoder。这一逻辑不能由 LR/RL 终点相同修复。

因此定义可接受程序集合 \(\mathcal P_{\rm exec}\)：每个策略程序有固定 source/参数身份，只读取声明的已计算字段，使用指定次数/形状的 feature 和 critic 运算；每个动作只经原 step 执行，所有预计算、view/copy、读出、随机票和失败均进入所声明账户。在线输入禁止 label、测试正确性、未计算的后缀 logits 和离线最佳动作。完整 debug view 含 raw_points，并不自行实施这个限制；真正的 adapter/调用审查和计费还须落实。

可以把程序实际持有的信息记为 G_s。G_s 是计算可见信息，不声称有新的外部物理观察到达。模型评估用同一任务 law ρ(dx,dy,...)；随机性可来自任务分布、未知标签、显式生成 coin 或已绑定的机器完成过程。当前实现没有内部 Brownian，不能把跨样本不确定性作为既有神经元 Brownian。

在本文有限输入、有限控制步数与有界程序内，把完整合法程序历史作为状态可行。若使用条件模型，数学状态另含 Π_h=Law_ρ(I,Y,未观测任务变量 | G_h)；保留初始样本 I 的隐坐标，以便所有根权重标记持续绑定。给定同一个动作联合核，Π_{h'}按 Bayes 更新：对观察 o'，用 ∫Π_h(dz)K_a(dz',o'|s,z) 除以该观察的同一正质量；零质量支不作除法、不进入递推。Π_h不是把真实label交给在线policy，而是已给定模型的条件law；估计它需要另给模型误差。若只保留192神经字或一个 encoder 向量 s，须证明：相同 s/预算/时钟/风险承诺下，所有允许动作的完整下一观察、隐藏评分标记、费用、失败/截止和 stopped operator 相同。只比较最终状态字，或预测误差小，不足以证明这个条件 Markov 性。本文不授予神经 encoder 全模态充分性。

## 3. 两输出联合错误的相容性

固定冻结 decoder D，令 e_L,e_R∈{0,1}，\(r=1-(e_L+e_R)/2\)，η=5，\(t=e^{-5/2}\)。四格按 (00,10,01,11) 排列。若 \(p_{ij}\ge0,\sum p=1\)，则
\[
q_L=p_{10}+p_{11},\quad q_R=p_{01}+p_{11},
\]
\[
M=t^2p_{00}+t(p_{10}+p_{01})+p_{11}
=t^2+t(1-t)(q_L+q_R)+(1-t)^2p_{11}. \tag{1}
\]
因此 q_L,q_R,M 对应合法同一联合 law 当且仅当 q_L,q_R∈[0,1]，由
\[
p_{11}={M-t^2-t(1-t)(q_L+q_R)\over(1-t)^2} \tag{2}
\]
得到的 p11 落在
\[
\max(0,q_L+q_R-1)\le p_{11}\le\min(q_L,q_R). \tag{3}
\]
证明：必要性来自四格非负。充分性取 p10=qL−p11、p01=qR−p11、p00=1−qL−qR+p11，(3)使它们非负、和1，并由(1)得到 M。t∈(0,1)使分母严格正。□

以上四格限定两路均已产生合法付费输出的 quality profile。若模型包含没有输出的 failure/deadline，必须另固定它们的 terminal utility 与逐输出评分标记，或另加终端原子；不能在未声明映射时强塞四格，也不能删除失败后按成功条件化。本包未知失败评分仍为 null，不授予这一 profile 的完整生产准入。

当前每行动的三个 F64 分数分别 clip，不执行(3)。因此它们是排序预测，不能直接当条件转移概率。后继可估计同一个4格 simplex，再导出三个量；这是一项独立算法变更，不回改原9分数/原12例。

若计算只采用已冻结 F64 target atoms c2,c1,1，不能假定 c2=c1² 按位成立。应使用
\[
M=c_2+(c_1-c_2)(q_L+q_R)+(1-2c_1+c_2)p_{11}, \tag{4}
\]
或直接对四格与同源 exp 区间线性求和。最终 η=5 验收仍用有界外包，不把点值拟合目标改成精确指数。四格可恢复性只适用于这两个二元错误，不扩展为任意模态联合分布。

## 4. 从 terminal critic 到真正 continuation target

给同一完整公共历史 h、可执行动作 a，设 \(K_h^a(dh',d\ell,d\kappa,d\tau,d{\cal E})\) 是同一次分段执行的联合 law。它同时绑定下一可见状态、隐藏评分信息、路径费用、时长和成功/失败/截止事件。所有 positive 支必须有合法终止语义；失败不能在条件化“成功”后被删去。

设在64/46的第二步程序 \(\pi_1\) 已冻结。对固定 terminal quality，条件四格必须满足
\[
p_{44,a}^{\pi_1}(e)
=\int p_{h',\pi_1(h')}^D(e)\ K_{44}^a(dh'), \quad e\in\{00,10,01,11\}. \tag{5}
\]
这里 h' 的真正观测、合法预算和隐藏 label 后验共同决定其条件终点 law。不能对未揭示的 label/hidden atom 分别选不同 \(\pi_1\)，也不能用每行真实标签挑最优终点再声称是学习的 continuation。

**命题1（此有限任务的 entropic tower）。** 在同一 fixed η、同一 D、同一最终 r、同一真实程序/law 下，且阶段没有另一个非entropic running driver，定义 \(M_h^\pi=E[e^{-5r^\pi}\mid G_h]\)。则(5)给
\[
M_h^\pi=\sum_{h'}p(h'\mid h,a)M_{h'}^{\pi_1},\quad
U_h^\pi=-\tfrac15\log M_h^\pi. \tag{6}
\]
证明是条件期望塔性质。最小 M 与最大 U 等价，因为 −log 严格递减。□

若阶段加入已绑定净收益增量 d，永远正确的是 E[e^{-5d}e^{-5R_future}|G_h]。只有d对下一可用信息可测，或已证明相应条件独立/风险状态充分性时，才能写成 E[e^{-5d}M_{h'}|G_h]；完整联合kernel本身不允许把隐藏d与已平均的continuation强行相乘。若过去乘子D隐藏，可保留其联合后验，或用physical belief π_h(z)及σ_h(z)=E[D·1{Z=z}|G_h]。在给定Z后新kernel对更早D条件独立时，对正质量观察o，
\[
\ell_o=\sum_z\pi_h(z)K_a(o\mid z),\qquad
\sigma_{h'}(z')={\sum_z\sigma_h(z)\int e^{-5d}K_a(z',o,dd\mid z)\over\ell_o}. \tag{6a}
\]
physical π按同一K和同一ℓ更新。终点矩由σ与冻结terminal payoff相乘求和；策略依然只见其准许字段，不读取真实隐藏d。若该条件独立不成立，则把必要隐藏历史加入Z。本文quality-only实验没有新增running utility费，未知物理费仍未被设为0。

这一定理只把固定终端 entropic law 接到两步控制。仓内一般递归 NDU 的有限 backup \(F_{h,a}\) 或 continuous stopped operator \(\mathcal B_{h,a}\) 仍消费完整分段过滤信息/driver/噪声；它通常不能仅由三种 r 概率、endpoint和时长边缘律识别。原反折 clip 路径也不是条件控制求解。[S4,S5] 全部参数/terminal/driver需固定外部效用身份；critic只拟合同一目标，不准通过重标 utility 常数/尺度冒增益。

随机完成时延必须与输出、费用同 kernel。即使 entropic 形式允许把成本转成乘子 A，正确量是 E[Ae^{-5r}]，而不是 E[A]E[e^{-5r}]。若一般 stopped driver 依赖分段信息时序，还要原停止算子的等价条件；本文不从联合 endpoint/duration 自动推出它。

## 5. 同一根 μ 的条件资源，不逐节点矩形化

评价样本 i=1..n，\(\rho_i=1/n\)，原根不确定集
\[
W_\epsilon=\operatorname{conv}\{w^\nu\},\quad
w_i^\nu=(1-\epsilon)/n+\epsilon\,1_{i=\nu},\quad\epsilon=1/512. \tag{7}
\]
同 μ 的真实根门逐 ν 为候选减固定旧 baseline 的 moment、左错、右错≤0；严格 moment 门另设明确正余量或在最终外包中判严格负。每个 ν 在整个轨迹中固定，不随状态改选。

对同一物理 ρ 和完整路径定义非负评价标记
\[
Z_{\nu,0}={w_I^\nu\over\rho_I}e^{-5r},\quad
Z_{\nu,L}={w_I^\nu\over\rho_I}e_L,\quad
Z_{\nu,R}={w_I^\nu\over\rho_I}e_R. \tag{8}
\]
根上界 b 的每坐标为原 baseline 对该 wν 的期望；moment如需 margin ε0，根上界相应减 ε0。如此根约束等于 \(E_\rho Z\le b\)。I、Y和权重标记是评价代数，不能作为新增 controller 输入。

在每个公共后继 h' 分配一份 b(h')，且
\[
\sum_{h'}p_\rho(h'\mid h,a)b(h')\le b(h),\qquad
C_{h'}^\pi=E_\rho[Z\mid h']\le b(h'). \tag{9}
\]
所有坐标使用同一 joint law，隐藏 atom 属于同一个公共 h' 时必须共享策略与 b(h')。按塔性质 \(C_h^\pi=\sum p_\rho C_{h'}^\pi\)，所以(9)递推保证根门。绝对15维路径预算另在每正支检查，不用导数倾斜概率计算支出。原初根集合不矩形，不妨碍用这份增广条件承诺求有限可拼接问题；观察后不能重置为根 b。有已绑定的期望物理cost时，可追加 w_I^ν/ρ_I 乘完整累计cost的坐标，且中间累计量/未付承诺进入状态；当前未知物理价格不追加成零坐标。[S3]

**命题2（两步增广控制）。** 假设公共历史展开有限、菜单有限、正支路径费用和强制终端完整；F在共同可达盒逐坐标保序，结构菜单及条件承诺允许可见分支拼接；所有物理/程序资源和时钟门先行准入。这里可拼接目录包含该分支选择程序的实际费用；受同一低维神经参数耦合而不闭合的策略族不满足此假设。终端仅在真实标记条件期望≤b时可用；其一般NDU数值由固定外部terminal/terminal operator给出，不由预测M反推。若评分label只在离线揭示，最后一个条件核仍须对该隐藏评分原子积分，不能让动作读取它。令
\[
V_h(b)=\max_{a,\{b(h')\}}F_{h,a}\big(V_{h'}(b(h'))\big) \tag{10}
\]
并限制(9)、正支预算和可达菜单。它等于这个固定有限可执行目录中所有可行纯完整策略的最大递归 utility。

证明：有限完整策略数保证非空可行集有最大值。任取可行策略，将其真实子资源 C 作为 b(h')，塔性质给可行分配；归纳和 F 的比较性给其效用≤(10)。反向任一可行分配可选各子节点达到值的策略；公共可见拼接合法，(9)及非负概率保证根资源，F给准确候选效用。两层归纳结束。不同预算入边合并时仍须携带 b/历史，否则不是同一目录。没有用 Lipschitz 代替比较性，也没有假设可行边界附近连续。□

随机化要把真 coin/其透露时序/费用加入完整 law。terminal moment和物理期望对 root 完整策略混合线性；一般递归 F 不必等于各纯 F 的线性平均。不能把 root table LP 的最优性变成当前逐状态 gate 的最优性。

式(10)的标量目标是一个固定scalar NDU profile（例如固定ρ下的terminal CE），附带完整根μ资源门。若目标本身是固定η下的根最坏CE，须解 min_π max_ν E_ρ Z_{ν,0}：可对共同上限t作有限可行性查询，将所有moment坐标上限同时设为t，并保留其余资源门，或保留所有完整策略的向量前沿，最后才取root max。这仍没有逐节点重新选择ν。

对一般递归F的有限明确先验列表ν，要保留共同策略下的可达向量集合：同一动作a、同一公共child策略及预算分配产生 (F^ν_{h,a}((v^ν_{h'})_{h'}))_ν；先对子集合和动作取可达集合，再仅在根按指定准则选择。不能分别最大化各ν坐标再拼成不可实现向量。若不确定性是整段连续凸μ集合，一般非线性递归值不再对μ线性，顶点足够性还需独立证明；本文仅对terminal moment与期望资源使用(7)的有限顶点等价。

### 固定非矩形反例

取四样本 A0,A1,B0,B1，loss=(0,1,0,1)，第一步只揭示 A/B。原(7)上
\[
\sup_{\mu\in W}E_\mu loss=513/1024.
\]
A 格内最大条件概率落在根重权 A1：\((511/2048+1/512)/(1022/2048+1/512)=515/1026\)；B格对应根重权 B1同值。若分别取两格条件最坏并拼接，则值为515/1026，超过原根上界511/525312。没有一个根 μ 同时把两格都取到该最大；每个格的严格最大条件比只能由自己的那个根顶点达到。于是原根预算513/1024可行，而独立条件最坏拒绝。这是问题被改变，不能称原同一个 Bellman。


## 6. 可直接使用的误差与改进条件

以下结论是在同一个冻结 decoder/生成器/任务 law/外部效用 epoch 上，两个已经证明可行的程序 π、σ之间比较；不是对正在变动的神经权重作全局结论。换 D 后要重新建立该 epoch 的终端 target，并单独比较旧 D baseline，不能把旧critic残差沿用。

在共同凸值盒内，真实 backup F 的坐标导数（或各分段全部广义导数）有 \(0\le m_{s,a,j}\le\partial_jF_{s,a}\le M_{s,a,j}<\infty\)。近似 backup 的统一缺陷满足
\[
|\widehat F_{s,a}(v)-F_{s,a}(v)|\le\delta_{s,a}
\]
覆盖整盒和全部会比较的 child 向量。把节点重复 hidden atoms 先按同一公共 child 绑定；逐atom外包也可，但不称紧上确界。

令 u 是critic，真实终端边界误差上界 E_T；端点完全相同才可置0。对 baseline π 定义
\[
\widehat r_s=|u_s-\widehat F_{s,\pi}(u_{child})|,\qquad
E_s=\widehat r_s+\delta_{s,\pi}+\sum_jM_{s,\pi,j}E_j. \tag{11}
\]
反向归纳给 \(|u_s-U_s^\pi|\le E_s\)。证明：加减真实 Fπ(u)，再用统一缺陷及整盒坐标 Lipschitz。只有上界传播用 Lipschitz，策略拼接/改善方向仍依靠保序。

对实际选出的 σ，在同一可行菜单计算
\[
a_s=\widehat F_{s,\sigma}(u)-u_s-\delta_{s,\sigma}
     -E_s-\sum_jM_{s,\sigma,j}E_j, \tag{12}
\]
\[
L_T=U_T^\sigma-U_T^\pi\text{ 的已知下界},\quad
L_s=a_s+\sum_j\big(m_{s,\sigma,j}L_j^+ + M_{s,\sigma,j}L_j^-\big). \tag{13}
\]
其中 \(x^+=\max(x,0),x^-=\min(x,0)\)；若终端固定同一目标则 L_T=0。

**命题3。** 在上述共同盒、同状态/时间/可行目录内，\(U_s^\sigma-U_s^\pi\ge L_s\)。证明：由(11)得
\(F_\sigma(U^\pi_{child})-U_s^\pi\ge a_s\)。
令 Δ_j=U_j^σ−U_j^π；沿两真实向量间的线段积分导数，逐项有
\(F_\sigma(U^\sigma)-F_\sigma(U^\pi)\ge m_jΔ_j^++M_jΔ_j^-\)之和。
函数 \(x\mapsto m_jx^++M_jx^-\) 保序，Δ_j≥L_j由归纳，代入即得(13)。负 L 必须乘上界 M，不能乘下界 m。盒外、changed-menu、不同clock或未绑定资源时这条证明不可使用。□

如果 actor只保证对同一可行菜单的 \(\widehat F\) 最大值差≤ε_act，可在用该最大值替代(12)的实际 \(\widehat F_\sigma(u)\) 时再减 ε_act。ε_act不是原冻结actor步长α=1/8，也不能把预算筛掉的动作当作可选最优。

估计 law 的资源误差要独立界定。若对候选 b_j 的整个适用域，
\[
\big|E_{\rm true}C-\widehat E C\big|\le\zeta
\]
逐分量成立，才可用 \(\widehat E b+\zeta\le b_s\) 作安全门。未知ζ不能置0。资源余量小于ζ的候选要拒绝或保持unknown；值函数误差小不跨越可行边界。有限枚举全菜单能提供有限模型的真实残差；ridge训练loss或已暴露cal数据上的平均误差不能提供全域δ、ζ。

随机时长 head 的误差应使用已核QVI的同一正运输/同一Γ联合项，不能把两个独立 sup 分别相加后套Tε。成功 J_E 与failure/deadline G 是互斥边界，不能对失败再施加成功读出变换。[S5] 本两步参考没有填随机完成law，不借一般连续时间定理给未知机器误差0。

## 7. 本数据能识别什么、不能识别什么

原 teacher 对独立 stop4/6/8 保存了真实计算状态和付费输出。其 post-Emit 神经字可用于离线构造特征；mode/used/paid账不能照抄为 Ready。真实live continuation的对应状态与same-head数值还需实际binding/逐字关系，不能从文件路径猜。[S2]

现有完整固定 terminal labels 与同D三菜单足以计算：
- 指定固定终点菜单的有限经验联合错误、moment、左右错误；
- 固定程序在已保存且数值/费用适用的 state 上的确定性离线建议；
- 完整覆盖所有被选状态/动作、程序与生成器同源时的经验off-policy期望。

它们不足以识别未测随机完成时延、failure law、完整机器成本，也不足以从一个44终端critic推断“走到6点后再选择”的信息价值。相同44三分数可来自不同6点条件分布，得到不同动态最优值。固定参考 F2 给严格例：两个固定 suffix 都有 M=5/8，若付费后可见区分信号再选可得1/4；若该可见状态恒相同仍只能5/8。这里 t=1/2 是有理合成见证，不是实际η5的数值。

即使两条66最终神经字、spikes和15账一致，也不能推断全部时间历史、reset事件/费用、general driver或可见中间信息相同。只有额外证明各child是隔离确定性局部clock状态、实际操作顺序按各child相同、无外部可变依赖、且所用utility不区分总调度时序，才能在相应profile商掉LR/RL。否则保留两个历史节点。当前contract始终保留它们。

## 8. 独立后继的最小训练接口

这不是改正在运行的stop-readout。未来新epoch必须先给真实 HEADS.bin 全pin、原数据/teacher/runtime/源码、fixed external reward/driver、准许字段和费用合同。使用原A=fit前256pair训练出的D永久冻结；B=后256pair只训练controller/critic；cal128只接受或拒绝单一新程序；test256已暴露，只作预先声明诊断。不会在看到未知test结果后选特征、步长或候选。

建议最小同目标三次固定λ1学习流程（与原四次readout/risk拟合分开计）：

1. 用 B 的真实 stop6/4、stop4/6 各192字状态，分别生成64/46处两可达suffix的同D四格 one-hot target。两组各256×192→8输出ridge，标准化仅B，λ=1、截距不罚。label只生成离线target，不传在线程序。
2. 冻结两个第二步模型及确定性选择器 \(\pi_{64},\pi_{46}\)。本独立提案固定四分数先非负截断，再按原坐标顺序求和归一化，全零时固定uniform；输出finite与和的数值合同需在新执行profile中固定。每处默认R（64→66、46→48）；只在模型/程序费用与clock门合格的可达菜单中，保留预测左右错误均≤该默认行动预测值的项，再取最小预测M、平手L先；默认项必保留。44也对其已冻结R分支使用同一启发式。它只是产生一个候选，不是条件预算可行证明；最终仍须根完整门，若要在线硬保证则改用已给定条件预算的认证上界。这个simplex规则不是置信界，也不冒称欧式最近投影。若实际F64求值/量化需要变化，须另固定原字节profile和误差门。
3. 对B每行先只用已冻结的两个第二步程序从相应64/46特征作选择，随后离线label评价其所选终点，形成44两个首动作各4格的target。用common44的192字训练一次256×192→8输出ridge，然后冻结整个程序。禁止按每行label选最优后缀再反传“oracle目标”。
4. 在线仅两次相应192维critic调用：44选首路，实际付费走两point，读取新的64/46状态再选末路，实际再走两point并支付两个原Emit和两个新D读出。每次normalization/multiply/add、简单x4归一、view和动作判断计账；不给未选路做免费forward。
5. 风险估计可筛排序，但尚无δ/ζ时只产生候选；安全部署须真实条件预算上界或完整有限root验收。cal对同一原旧head静态(4,8) baseline直接算真实joint+两个输出门；比较与模型内新D的局部参考不同。cal无通过不读test，保留baseline；通过后冻结唯一程序再读已暴露test，失败照实保留。

两层用同B拟合存在估计乐观性；它没有被命名为独立风险验证。最终D不再用全fit重训，避免critic target随D漂移。新的三次ridge是最小计算提案，不保证surrogate下降、general NDU改善或群体可行性。若有经证上界才使用(11)–(13)；否则真实经验门是唯一接受依据。

### 真正路径检验提案，不代替训练或cal验收

若Root批准，预先固定 B 的首两对，即原fit pair indices256、257，选择理由仅为位置，绝不看标签/性能。对每对四路线各新start一次以核新D与原teacher投影，再另start一次运行已冻结的两步程序：共10 portfolios、20 child begins、120 point Refine、20 paid Emit、20新D终点读出；在线程序4次critic调用。另把离线拟合、全表评分和数据拷贝单独列账。

两新实际chosen route禁止预运行未选suffix，标签在两个paid输出后才用于离线评分。四路线参考是额外已付费用，不冒称在线节省。每个Ready/Emitted/held/余额/程序费用、teacher字段、LR/RL历史和全部F32/F64 words依固定profile核；有限两输入只证明机制，不能提供全B/cal/test误差上界。任何真实head/时钟/参数缺失都保留null，此文没有执行或自动授予上述新实验。

## 9. 最终同 μ 改善门与CE下界

冻结同D/程序后，完整经验集每行的真实loss来自paid输出和固定labels。共享三atom exp区间只算原已登记指数；同 μ 差按相同argument合并有符号系数后向外取整，不为baseline自身制造区间宽度。对n=128或256，ε=1/512，
\[
D_\nu={511\sum_i d_i+n d_\nu\over512n}. \tag{14}
\]
joint moment取认证上界 U=maxν upper(Dν)，两错误和各资源取自己的真实/认证上界。需要 U<0 且两输出≤0；uniform root_CE字段仍仅uniform意义。

对quality-only r∈{0,1/2,1}，0<M_old≤1；若同 μ ΔM≤U<0，对全W，
\[
CE_{\rm new}(\mu)-CE_{\rm old}(\mu)
=-\tfrac15\log(1+\Delta M/M_{\rm old})
\ge-\Delta M/(5M_{\rm old})\ge-U/5>0. \tag{15}
\]
仅用 −log(1+x)≥−x，x>−1。这给独立worst-same-μ下界，无新exp/log，不把uniform字段改名。若效用扣未知费用，M_old可能>1，需已知 B≥M_old 后改为−U/(5B)；没有B不能沿用(15)。原15操作通过也不等于未知selector/decoder/时延物理费用通过。

## 10. 本包参考核与验收

pen_two_step_joint_reference.js只执行有界有理代数，复用原makeNduRationalV1，不读取teacher/模型/label/宿主。它提供四格相容性、给定公共观测策略的塔式合成、给定联合乘子对照、可达suffix及明确模型/程序/clock上界检查；不会调用原Portfolio或宣称实际budget已经测量。

固定五case/25有意义断言包括：不相容三分数拒绝；相同root终点评分但不同条件信息价值；相同边缘不同时延/输出联合moment；64不能恢复48/paid后不可Ready/费用和clock不足；原同μ与节点矩形化不同。18 API=12返回+6指定拒绝，原20/26/29/64等资格不重跑。所有候选源码、输入、上限先冻结，实际结果槽保持null。

## 11. 来源

- [S1] production commit8017ce6505a18eede6cd6fe98d5eb8057b5fbd27，codex-rs/hepta-neuron/src/hcsn_pen_portfolio.rs，blob ac26a4f90343f55a19e6464cd8050efc78c16121；原count DP f9c5671c6a705e5f71a3a83cbf9b8b78639523d2 明示合成affine profile，未改它。
- [S2] live8合同 c3186bb65f9ad310f695cf6656ea977ab97cb596；原point b421c3b84f95dacabecfe573ca8bff83eb82b56d；真实执行原件由Root单独绑定，不用本说明替代actual。
- [S3] 已发表条件预算定理1ae6f0c09df6af5d8196b511666b96aefee5d2fd及索引75e5a6617b6c932efc24c1409ba915fa339cbd56。本文只做这个两步图的固定root标记接入。
- [S4] general recursive v2 source9cedb2a584a0144911efed109effbd9bbe5bfb57/actual ec987174a994c78df958d3e2163c0bbc848cfcda；非线性改进已完成理论与实际由原独立包保持，本文不重跑。
- [S5] 停止算子最终cadfdbdbff148ae84c26b043cfb9eb3f1efcfb54；QVI最终1882887590b861696479db730d31b6d06d659adf、合同18c4972e2dfa8f724a73b081b69560d6e722ddd3，索引9d1cb2723c3a5295d2d717b61029a061b4f11cb8；尤其同Γ联合运输和失败互斥终端条件。
- [S6] stop-readout核心17510ca6f2fbea0499da40fd286ee8f97a16bfb0、saved976f06e895f1c72ef0c393eba28d6e83ebea25ca、12例6b8795cfb5c50dc3880faf359777872e4e9b6129；最终outer255325137115c4abd823eaf1291d77872443e66b。本包不改变它们。
- [S7] 原有理核8a735bd822d2e6f08fecffc31048d6222daf7d9f；本包只引用原字节并减小可用计数帽。

这些来源限定PEN有限分类和计算分配；不是已经实现了encoder对全模态输入的充分压缩或一般连续全网NDU最优。
