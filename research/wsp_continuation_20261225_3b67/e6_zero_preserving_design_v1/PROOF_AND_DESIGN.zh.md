# 保留 E6 原决策语义的权重编辑：动作边界、占用与 NDU 证书

状态：源码审查、数学推导与证书接口准备。没有执行新 Actor、world、DP、PMF、fit、TEST、Core 或 native 调用；没有生成参数、修改 checkpoint、提交 PR 或改变现有实验。源码证据编号 S1–S13 见 `SOURCE_EVIDENCE.public.json`，完整已读原件留在 `source_evidence.private/`。本文中的定理有明确条件，不把这些条件写成已经取得的实验结果。

## 1. 应先修复实验基线的语义，再讨论求解器

原 E6 与旧 zero159 的区别已经能由源码确定，不需要再运行模型。S1 的 `NumpyPolicy.predict` 先计算

\[
h=\tanh(W_1[\mathrm{public}_{43},\mathrm{mass}_{33},\mathrm{bank}_9]+b_1),\qquad o=W_2h+b_2,
\]

然后返回实际浮点分数

\[
s^0=(0,o_0,o_1,o_2,1-2p_E,2p_E-1),\qquad p_E=\operatorname{sigmoid}(o_3).
\]

原推理包含 sigmoid 的 clip、原矩阵乘加、合法 mask 和最低索引 argmax。S9 在原 Actor 调用后重建四个 head 输出，并逐个比较 F64 位模式。S11 强制此 checkpoint 为 renewal、grid=31、W1 形状 (48,85)、W2 形状 (4,48)。本次没有重新打开 checkpoint，以上是固定加载器和已读推理源码的合同。[S1, S9, S11]

旧 zero159 的前三个 continuation 分数确实等于 parent；但它的终端分数变为

\[
(0,-d-\rho,d-\rho),\quad d=\mathrm{float}(2p_{\mathrm{table}}-1),
\]

其中 posterior 来自 `posterior("learned", key)`，而不是原 Actor 的第四个 head；\(\rho\) 是费用、固定 η 和尾风险系数生成的 shift。`decode` 的零参数分支只跳过残差 matvec，并不恢复原终端 decoder。[S7, S10]

因此对任意已定义的评价泛函 F，有恒等分解

\[
F(\pi_\delta^{159})-F(\pi_{E6})=
\underbrace{F(\pi_0^{159})-F(\pi_{E6})}_{\text{改变 decoder/基线的影响}}
+\underbrace{F(\pi_\delta^{159})-F(\pi_0^{159})}_{\text{同一新 decoder 内的编辑影响}}.
\]

降低旧二次目标主要针对第二项；第一项不会因为残差球内近最优而自动消失。这个分解解释了为什么“有精确 LS 证书”与“相对原 E6 通过质量门”可以同时一真一假，但不单独确定任何模块存在权重缺陷。

### 1.1 同字参数的结构性零差

S10 的 `action` 对 `label == "e6"` 使用原 Actor 行动；所有其他 label 进入同一 features、learned posterior、decode 路径。`zero159` 选择内部全零数组，其他 label 只用于查参数及缓存键。`evaluate` 的 law 决定转移和终端收益概率，不作为非 E6 decoder 的输入。[S10]

所以在同一 public world、law、η、原参数和数字环境下，若 D、A 与 zero 的传入参数词完全相同，则其行动、完整 payoff PMF、mean、CVaR 和 NDU 决策调用数相同。证明是从根到有限 DAG 的归纳：同一已达状态输入相同、行动相同，后续核及费用相同。缓存命中数、宿主执行时间和标签元数据可以不同，不属于这个质量恒等式。

这个命题的参数相同前提由原结果保管者的既有候选字节核验提供；本文没有打开 TEST 结果来重新核验它。它表明在该前提下增加 TEST 样本不能制造真实的 D>A 策略差。它不评价未被选中的非零候选。整回合常数混合的 CVaR 几何及保存分布上的调用数障碍由另一项根代理说明处理，本文不重新拟合混合权重。

## 2. 零编辑合同必须覆盖整个原 forward

新的原权重路线可固定 renewal 表、confusion、全部状态和时序规则、W1/b1、第四个输出行、sigmoid 与六动作 decoder，仅允许前三行 Q readout 的已有权重改变。其 3×(48+1)=147 个逻辑坐标是三个 hidden48+bias 行。外部已准备的 head147 方案负责实际参数写回与实验；本文不另建该 writer 或 solver。

应分别保存三个层次的声明：

1. **零编辑的原字身份**：原 checkpoint 与保护张量原字不变，使用同一 Actor、依赖、数字环境与输入；零编辑应直接采用原对象或原字副本，不能靠计算 `old + 0` 代替此合同。
2. **完整 forward 记录身份**：mass、bank、public features、hidden、四个输出、belief、六个分数、mask 和最终行动的实际原字一致。只比收益、argmax 或 Python 数值相等不足以证明这一层；signed zero 也包含在原字门中。
3. **非零编辑的真实执行语义**：实际存储参数的差值、真实 Actor 输出及行动必须另验。拟合用的 `parent + delta @ hidden` 不是重写 W2 后 BLAS 执行的逐字等价证明。

若原参数词为 \(\theta^0\)，提议为 d，实际写入为 \(\theta'=\operatorname{RN}(\theta^0+d)\)，真正的编辑变量应取
\(\Delta=F(\theta')-F(\theta^0)\)，即两个存储词提升为精确有理数后的差，而不是把计划 d 当作写入差。147 域的半径、归一和坐标顺序须另有自己的合同，不能无声明继承旧 159 域的半径。

在以下推导中，状态 s 可以是 `(physical_state, exact_fee)` 的增广节点，但原 forward 仍只接受原 public/state。exact_fee 是评价语义的一部分，不在这里偷偷变成新增 head 输入。如果不同 exact_fee 节点映射到相同原 hidden，新的147头必须承担这种共享表示约束。

## 3. 原策略单元：哪些权重改动会跨越动作边界

固定一个状态的原六个有限 F64 分数，把每个词精确解释为有理数。令 \(x_s=(h_s,1)\in\mathbb Q^{49}\)。对三个 Q 行的实际参数差 \(\Delta\in\mathbb Q^{147}\)，定义理想响应

\[
\ell_a(\Delta)=\Delta_a^\top x_s\quad(a=1,2,3),\qquad
\ell_a(\Delta)=0\quad(a=0,4,5).
\]

这里是精确仿射模型；真实推理误差另记为

\[
\nu_s(a)=s'_s(a)-s^0_s(a)-\ell_a(\Delta).
\]

冻结的终端行确实经过实际原字门时，三个终端的 ν=0。非零 Q 编辑的 ν 包含原矩阵归约与新的舍入差，不能预设为零。

### 3.1 最低索引 tie 的完整半空间

欲使合法行动 a 成为理想仿射分数的 argmax，对每个其他合法 b 必须同时满足

\[
g_{ab}+r_{ab}^\top\Delta
\begin{cases}>0,& b<a,\\ \ge0,& b>a,\end{cases}
\quad
g_{ab}=s^0(a)-s^0(b),\quad r_{ab}^\top\Delta=\ell_a(\Delta)-\ell_b(\Delta).
\]

这是充要条件：低索引对手平分时会胜出，高索引对手平分时不会。把所有边都改成严格大于或统一正 reserve 会改变原策略边界。特别在父策略原有平分处，正 reserve 可能把零编辑排除；保护原策略的约束应保留原严格/弱语义。

若另有逐行动实际误差证书 \(|\nu_s(a)|\le e_s(a)\)，则以 \(e_s(a)+e_s(b)\) 取代右侧 0，可得到机器行动保持的充分条件，严格/弱关系不变。这是保守条件，不是无需检查 actual Actor 的替代品；区间跨边界应标为未证，不能容差接受。

### 3.2 单对边界给出无需训练的必要半径

对一条 \(g+r^\top\Delta\ge0\)（或严格 >0）及球 \(\|\Delta\|_2\le R\)，由 Cauchy–Schwarz，最大可增加量为 \(R\|r\|_2\)。因此 g<0 且

\[
g^2>R^2\|r\|_2^2
\]

时必不可达；若该边要求严格且两边相等，也不可达。r=0 时，负 g 或严格零 g 直接构成与半径无关的证据。其余情况只表示这一条边未排除，不能声称整个系统可行。

Q 与冻结终端比较时 \(\|r\|^2=\|x_s\|^2\)；两个不同 Q 行比较时为 \(2\|x_s\|^2\)；两个冻结终端比较时为0。这三种情况能明确区分“本半径不足”“需要共同约束”与“该编辑域根本不能改变”。在 tick=6，合法 mask 只剩三个终端，所以任何纯 Q readout 编辑都不能改变那里的原 E6 行动。[S2]

### 3.3 共同线性约束的精确不可能证据

把若干约束写为 \(g_i+r_i^\top\Delta\ge0\)，并记录其中严格的索引。若存在有理 \(y_i\ge0\)，满足 \(\sum_i y_i r_i=0\)，同时

- \(\sum_i y_i g_i<0\)；或
- \(\sum_i y_i g_i=0\)，且至少一个严格约束的 \(y_i>0\)，

则没有任何 Δ 能满足它们。这是直接把假设不等式相加所得的证据，不依赖浮点 solver 的 infeasible 状态，也不依赖半径。相同输入、冻结终端与 mask 却要求互斥行动，是这种冲突的常见特例。数值求解器可以提出 y，但必须逐列精确复核；本文没有运行此求解器。

权重可达性仍与真实 F64 行动隔一层。上述线性证据针对明确的仿射参数模型；要将不可达结论扩展到机器执行，需纳入已证明的 ν 界，或针对机器词的单独推理。不能把理想模型的不可能性未经说明升级为所有浮点实现的不可能性。

## 4. 用原 E6 终端 winner 锚定 teacher，不重写 belief decoder

令 \(T_s\) 为原 E6 在三个终端中的实际 winner（含最低索引 tie），其原 score 为 t_s。所有纯 Q 编辑的实际终端选择都只能是 T_s；因此有效动作集为 \(D_s=C_s\cup\{T_s\}\)，其中 C_s 是合法 continuation。

在一个明确声明的 law 上，给定固定 η，令

\[
U_\eta(s,a)=\mathbb E[R-5(-R-\eta)_+\mid s,a],\qquad c=1/100.
\]

终端 U 已包含累计环境费用，尚未扣当前决策调用价。V 包含当前及未来调用价。受限最优值满足

\[
Q^*(s,T_s)=U_\eta(s,T_s)-c,\qquad
Q^*(s,a)=\mathbb E[V^*(s')\mid s,a]-c,\qquad V^*(s)=\max_{a\in D_s}Q^*(s,a).
\]

任取预先固定的正尺度 A_s（例如全部取1），令

\[
y_s(T_s)=t_s,\qquad
y_s(a)=t_s+\frac{\mathbb E V^*(s')-U_\eta(s,T_s)}{A_s}.
\]

于是 \(Q^*(s,a)=U_\eta(s,T_s)-c+A_s(y_s(a)-t_s)\)。理想 score 的 argmax 与受限 Bellman argmax 一致。当前共同调用价抵消，未来调用价仍在 V 内；费用已进入 child 的 exact_fee，不能再重复扣环境费。

此处可以用 declared-law posterior 计算评价效用 U；它没有取代实际 Actor 的 p_E，也没有改变任何终端 score。原 E6 本身属于 D_s 定义的策略类，因此

\[
I_\eta=V^*_{root}-V^{E6}_{root}\ge0.
\]

若编辑策略 π 的受限 surrogate regret 有有效上界 B，则
\(J_\eta(\pi)-J_\eta(E6)\ge I_\eta-B\)。证明目标是对原 E6 的改善，而不是对另一个 decoder 的改善。求出 y 不等于147个共享坐标能实现它；原终端自由度、特征共享、预算和数值误差仍需分别保留。

这套锚定与外部 head147 已提出的 teacher 思路一致。本文进一步关注向量预算优势、可验证的单次边界干预及源语义失配，不重复其固定 λ/Gram/Adam 实验。

## 5. 比标量 teacher 更直接的三个预算优势

先固定一个有限增广 DAG、完整条件核、原 E6 策略 π0 和 η。以下是 declared-law 条件定理，不是对未知真实市场或 TEST 外总体的保证。原源码把读取时机定义为 due boundary 的当前隐变量，最终目标为 tick=6；这些时序必须进入同一 DAG，不能换成旧 source-time 观测问题。[S2]

分别定义三个从状态开始的值函数：

- M：终端完整净 reward 的期望；环境费用已经包含在终端 reward 内。
- T：终端 \((-R-\eta)_+\) 的期望。
- N：从当前节点起的决策调用数期望，包含当前一次调用。

终端行动的 Q_M、Q_T 由其完整收益分布给出，Q_N=1；continuation 的 Q_M、Q_T 是 child 值的条件期望，Q_N=1+E[N_child]。这里不在每一条 continuation 上再次扣已计入终端 reward 的费用。

对任一 k∈{M,T,N}，用原 E6 的 continuation value 定义

\[
A_k^0(s,a)=Q_k^{\pi_0}(s,a)-V_k^{\pi_0}(s).
\]

对任何同一核上的确定策略 π，令 μ^π(s) 是访问 s 的概率，则严格恒等式为

\[
V_k^\pi(root)-V_k^{\pi_0}(root)
=\sum_s\mu^\pi(s)A_k^0(s,\pi(s)).\tag{1}
\]

证明：将左侧的状态差写为本步优势加后继状态差，再沿有限 DAG 展开。每个中间值恰被相邻两层抵消，终端后继值为0。随机策略也可把优势换成该状态的条件行动平均，前提是随机化因果且转移核定义相同。

### 5.1 充分的逐状态安全集合

若候选在所有可能被其访问的节点上都选择满足

\[
A_M^0\ge0,\qquad A_T^0\le0,\qquad A_N^0\le0
\]

的行动，则 mean 不减、固定 η 的 hinge 期望不增、calls 不增。这三个约束不能由只提高 \(A_J^0=A_M^0-5A_T^0-.01A_N^0\) 替代。

若 η0 同时是基线**完整混合分布**的 CVaR95 最小点，则

\[
\operatorname{CVaR}_{.95}(\pi)
\le\eta_0+20T_{\eta_0}(\pi)
\le\eta_0+20T_{\eta_0}(\pi_0)
=\operatorname{CVaR}_{.95}(\pi_0).
\]

配合 mean/calls 两门即可推出 NDU 不减。若 η 不是基线最小点，不能删掉基线的 surrogate 松弛：\(\eta+20T_\eta(\pi_0)-\mathrm{CVaR}(\pi_0)\)。固定 η 的 hinge 不增仍不足以证明相对真实 CVaR 不增。

对于多个 world 的冻结混合，应先把 world 作为根的外生分支，使用一个对应该混合的 η；不能平均每个 world 单独的 CVaR。对多个 law 可以分别立条件证书，但 actual head 不能读取 law-ID。当前设计没有读取旧独立 law/TEST 数值来构造这些证书。

逐状态三门是**充分而非必要**条件。某个局部 action 的调用增加可能被其他节点的减少抵消；若安全集合只余原行动，这不构成全局无改进的证明。需要更宽的占用约束时，必须再核共享策略、表示族和真实执行，不能把无限制 occupancy LP 的解直接称作神经权重最优解。

## 6. 可直接实施的最小新增路线：同层边界干预证书

只拟合任意状态最优 teacher，仍可能把大量计算花在不可达、低占用或无关的分数上。一个与现有147写回互补的小切片，是先固定少量希望改变的动作，并证明该改变的向量效应，再检查共享权重能否实现。

### 6.1 单次干预集合

令 S 是完整结构 DAG 中的反链：任何合法根到终端路径最多经过 S 中一个节点。固定某个 tick 的节点集合天然满足此条件，因为每个 continuation 都使 tick 严格增加。[S2, S7, S10]

构造候选策略 π：只在 S 中允许改变行动，其余完整节点均执行原 E6，包括改变 action 后新到达、原 E6 没访问的后继。于是到达 S 之前没有编辑，故
\(\mu^\pi(s)=\mu^{\pi_0}(s)\) 对所有 s∈S 成立；经过 S 后再无编辑，后续值就是基线 E6 的值。代入(1)，得到三个**精确**变化

\[
\Delta V_k=\sum_{s\in S}\mu^{\pi_0}(s)A_k^0(s,a_s),
\qquad k=M,T,N.\tag{2}
\]

这允许在求权重之前，使用原 occupancy 和每个备选行动接回原 E6 的条件值，计算该有限动作计划的质量向量。它不是把 μ0 当作一般候选 μ 的近似；等式依赖反链和完整的“其他节点保持”合同。

同一 tick 的 S 可以跨固定 world forest；每个 world 的外生权重一起进入 μ0。必须先冻结 S、候选行动、law、费用/调用定义和 η 规则，不能从曝光 TEST 中选择最有利的节点或 η。

### 6.2 与真实 readout 的连接

对 S 中的目标行动加入第3节的严格/弱半空间；对所有其他完整支持节点加入保持原 E6 行动的半空间。理想线性方案只提出 Δ。实际保存后的参数须再次检查：

1. 全部保护张量与源码、原零边界、实际 Δ 的预算；
2. 原 Actor 在完整目标支持上的真实分数、mask、tie 与计划行动相符；
3. 反链性质以及改变 action 后的全部正概率后继仍在已核保护支持内；
4. 向量优势、occupancy、η 与所声明 law 同源，式(2)的实际数值前提齐全。

缺任何一步时，只能返回未证。即使第2步只发生一个非 S 行动改变，式(2)也不再直接适用，不能忽略该节点的质量贡献。可以改用完整候选 occupancy 核(1)，但那是新的明确范围，不是自动接受。

实际求解可以先做单对必要半径和冻结终端冲突筛查，再求小规模共同约束的候选；这不需要 BP。一般多行动选择加共享权重是离散控制与线性/球约束的联合问题，不能宣称一个普通 LS 或一次 LP 已给全局最优。本文提供证书接口，不新增147参数求解器、不调用现有 solver，也不选择新训练 world。

### 6.3 为什么这比再降低 MSE 更有针对性

式(2)直接面向 mean、tail 和 calls，能够拒绝“拟合改善但带来更多调用”的动作计划。其 value 只需评价原策略的 continuation，而不是为所有状态重新求任意最优 teacher；在已固定完整图上，可用一次按拓扑顺序的三个分量回代，复杂度与边数线性同阶。此处只陈述算法结构，没有新的操作次数或耗时测量。

这一路线仍可能不可行：共享 hidden 无法区分目标状态、半径不足、非 S 节点的保护冲突、或者可实现的动作计划没有向量收益。得到这种证据应停在明确的结构限制，而不是把同一目标继续训练更久。

## 7. 占用分布与首次分歧的保守边界

如果两策略在原 E6 的**全部正概率可达历史**上都选择同一行动，则其根 PMF、mean、tail、calls 相同。证明是用相同的外生随机性耦合两者：只要没有首次行动分歧，状态、费用与后继完全一致。仅抽样记录上的相同不足以覆盖“全部”。

更一般地，对同一 law 耦合两策略直至首次分歧。记该事件概率为 p。若完整基线 occupancy 已知，则并集界给出

\[
p\le\min\left(1,\sum_s\mu^{\pi_0}(s)\mathbf1\{\pi(s)\ne\pi_0(s)\}\right)=:\bar p.
\]

这里可以计到基线终止为止；首次分歧以前候选与基线必有同一路径，故上界不需要假装两策略分歧后的 occupancy 相同。完成后的两条轨迹可任意耦合。

S10 的完整评价范围为 R∈[−3,1]、N∈[1,7]。因此

\[
|\Delta\mathbb E R|\le4\bar p,\qquad
|\Delta\mathbb E N|\le6\bar p.
\]

对 L=−R∈[−1,3]，任意 η 的 hinge 是1-Lipschitz，且在没有分歧时两损失相等。于是 \(|T_\eta(\pi)-T_\eta(\pi_0)|\le4\bar p\)。对 η 取 inf 并利用 CVaR 自身的4单位范围，得到

\[
|\Delta\mathrm{CVaR}_{.95}|\le\min(4,80\bar p),\qquad
|\Delta J|\le\frac{203}{50}\bar p+\min(1,20\bar p).
\tag{3}
\]

式(3)给保守影响范围，不给改善方向。尤其当 \(\bar p=0\) 时，所有性能差精确为0；在完整可达策略单元内增加分类 margin 可以增强数值鲁棒性，却不能凭空增加固定 law 上的 NDU。获得收益必须在至少一条正概率决策边界上改变动作，并验证其后果。

本耦合前提要求同一 causally sufficient 历史、核、可用观测和预算语义。如果新增传感器、改变 due/source 时间、重置隐状态或使用隐藏 law-ID，则不是同一耦合问题，式(3)不能直接继承。

## 8. teacher、表示、优化与机器误差应分别记账

对第4节的新锚定 teacher，令实际学生分数误差 \(e_s(a)=s'_s(a)-y_s(a)\)，终端锚误差为0。若 π 是实际分数的贪心策略，则同 law 的受限 regret 严格为

\[
V^*_{root}-V^\pi_{root}
=\sum_s\mu^\pi(s)[V^*(s)-Q^*(s,\pi(s))]
\le2\sum_s\mu^\pi(s)A_s\max_{a\in C_s}|e_s(a)|.
\]

这类 identity 的旧 fixed-decoder 版本已经有独立 `lsq159_regret/REGRET_PROOF.zh.md`。本设计改变的是基线与终端锚定，而非否认旧证明。需要分开的误差来源是：

| 项 | 可以由什么证据约束 | 旧 LS 通过不能推出什么 |
|---|---|---|
| 受限终端自由度 | 同 law、同 η 的 free 与固定 T0 teacher 差 | Q 头能修复 deadline 的冻结终端选择 |
| 表示与共同参数冲突 | 输入/分数别名见证、精确半空间矛盾、半径必要界 | 多加训练步能表达互斥动作 |
| 目标坐标选择 | T0 与原 terminal words、baseline value 和 teacher 完整绑定 | 换用 table posterior 后仍是原 E6 的零编辑 |
| LS 目标编译 | 实际 G/b/c、权重、对称化和 ridge 的完整数值范围 | 保存二次型近最优等于逐行实数 MSE 近最优 |
| 受约束优化 | 原 exact residual/ball/gap 证书 | 小 gap 等于 NDU、三预算或校准通过 |
| 目标/参数写入 | 实际 F64 residual 和保存参数词 | 计划 delta 等于写入后的参数差 |
| Actor 推理 | 真正分数词与理想仿射响应的 ν | 重写 W2 等于 parent 加残差的计算顺序 |
| 占用转移 | μ^π、完整支持或第6节反链证书 | teacher occupancy 等于 student occupancy |
| law 和总体差异 | 另行冻结的外部验证与统计合同 | learned-table 证明覆盖未知真 law / 新总体 |

S8 的拟合权重是每个 TRAIN world 等权、其合法 continuation 行-动作对再等权；它不是 student occupancy。若 D_s 为目标混合中的候选占用，w_s 为拟合行权，形式上由 Cauchy–Schwarz 可得与 \(\sum_s(D_s A_s)^2/w_s\) 有关的转换常数；D_s>0 而 w_s=0 时，不能声称有该转换证书。很多低占用或零概率正式节点降低平均 MSE，并不意味着少数关键边界变得更好。[S7, S8]

连续分数的精确优化证书也不能识别因果缺陷。旧实验失败可以与多种原因相容：原 decoder 改写造成基线退化、目标重视错误节点、冻结特征不够、原终端自由度不够、calls 价格不符合实际预算、law 错配或近边界舍入。新设计应先从可观测的分解项提出证书，而不是从失败结果反推某组权重“必然坏了”。

## 9. 六类 Hepta Neuron 问题在这个实际导出中的边界

| 研究问题 | 本次实际可见的接口 | 原 E6 Q-only 编辑能做什么 | 必须另证的部分 |
|---|---|---|---|
| 状态表示 | public43、mass33、bank9，经固定 W1/b1/tanh 成 hidden48；physical state 的 pending、broken、history、费用和 due 时序由任务代码给出 | 在原 hidden 上重排 WAIT/READ/REPAIR 的线性分数；不新增信息 | 若两个决策需要不同动作却在全部可编辑响应上别名，readout 无法区分。需输入/状态或 representation 合同改变，不能靠重复同一 LS 消除 |
| First-Passage / Reset | E6 加载器只接受 renewal；执行已存的 `(duration,drive)` transition 表，按 observation_tick 做 emission 和归一；其他 family 的 GRU reset 不属于本 E6 路径 | 保留表/更新语义；可诊断下游动作是否忽略已存在的信息 | 本导出没有给出一个可独立定位的“FP/reset trainable tensor”。需要从表工件追到解析算子/编译来源，才能声称定位那一层。不能把 GRU 分支 reset gate 当作 E6 的 reset 权重 |
| Call/Put 双通道 | bank 是三个未来 horizon × 三个阈值的 tail probability；终端 SUBMIT_0/1 是同一个 p_E 的两条分数表达式 | 固定两个终端词，防止在 Q 编辑中无意破坏其关系 | 这份导出不是两个独立金融期权定价 head 的证据。“Call/Put”与这里的 tail/二元终端关系须先有明确映射，不能仅凭名字宣布某一行权重有错 |
| Belief | 原 p_E 来自第四 readout+sigmoid；table posterior 来自 complete history 与未来传播；两者是不同函数 | Q-only 域保留原 p_E，能研究如何在其既有终端限制下改善采样/等待 | 改 belief 会改变 terminal winner，属于另一个编辑域。与 table posterior 不同不等于已证明真实失校准，更不能借 teacher 偷换 forward |
| Continuation Q | 三个现有线性 readout，实际原 Actor 的 matvec/加法顺序固定 | 直接构造边界半空间、必要范数下界、共同矛盾证据；或与外部147 writer 对接候选 | 共享特征可达性、真实写入差、真实 Actor 的机器边界、改变动作后的完整占用必须分别闭合 |
| NDU 价值控制 | net reward 完整 PMF、CVaR95、inclusive decisions N；J=mean−CVaR/4−N/100 | 在明确 law 上用向量优势和固定 η 的安全上界编译动作计划；同时保留 mean/tail/calls 门 | scalar teacher/LS gap 不授预算资格；风险对 pooled distribution 求，η 的选择和价格变更不能暗改原目标 |

接口事实来自 S1–S4、S7、S9–S12。特别是 legacy_task 只向本加载器提供 public_features；S11 未加载旧 task 的 source-time 动力学。当前 E6 的观测到达与 target_tick=6 来自 joint_task；把两个任务混用会产生语义缺陷，不是普通权重误差。

在本 phase 没有重新读取任何 W1 数值，因此不沿用别的文档里关于某个特征列恰好为零的断言作为新证据。若未来有固定原件证明某列为零，它只能加强这里的可观测性/别名分析，不能替代其他实际 forward 门。

## 10. 给 Agent 的最小证书接口，而非新的执行权限

`certificate_algebra.py` 只接收调用方已经提供的有限原字记录或有理系数，使用标准库：

- 检查两个保存的零编辑记录是否同字、同 binding、同 mask/tie；记录本身的真实性由外部原执行回执负责。
- 从六个 score 词和 hidden49 词生成逻辑147坐标的严格/弱半空间，标注只属于理想仿射模型。
- 复核单条边的球不可达条件、非负线性组合的矛盾，返回证据或未证。
- 给出第4节锚定的精确坐标，及第7节首次分歧影响的有理上界。

模块没有文件/网络读取、模型导入、solver、权重 writer、Runtime tool 注册、交易执行或自动采用入口。所有结果的 `decision` 为 null。它不能把 caller 提供的 hash 当作已认证的 native provenance，也不能把一个数学返回值变成质量 ACCEPT/REJECT 或 rollback 权限。

实际 HeptaRuntime 已有原生 patch/restore 与受限质量/回滚生命周期；本接口不宣称这些能力此前不存在。当前固定 ACT2 B-only quality profile 不能凭加一个参数名就覆盖 E6 147 域。若后续接线，仍需管理员声明新的候选/缓存/原 Actor 评价合同；数值 receipt、动作质量与采纳权限分开。未知 invocation 保留原 intent，不盲目重发或执行 inverse。

建议的后续最小研究单位是：**先冻结一个非 TEST 的支持和同层动作计划，给出第6节的向量证书，再交现有147写回实现验证可达性**。它不要求再开一次同目标的大训练，也不能跳过真正的支持/机器门。此建议在本文件中没有被执行或预先授权为实验。

## 11. 本次完成与没有完成的边界

已完成：完整已读原 source 的原字保存；zero159/E6 语义差与相同参数标签的结构结论；原 action tie 半空间、范数/组合矛盾证据；原终端锚定；三分量 performance-difference；同层反链干预；首次分歧风险界；六模块接口和可辨识性分析；只读纯代数接口源码及 AST 解析。

未完成：没有新参数或数值证书实例，没有求解第6节计划，没有运行任何新的实际/合成数学 fixture，没有新模型、world、DP、PMF、RN、Core、native、BP 或 TEST 读取。保存的旧 source 文件中包含 TEST 函数定义，不等于执行其读取路径。没有改现有159或外部147源、协议、结果及分支；没有把已曝光结果当成新的盲测。

原159失败应转化为一个可检验的新约束：**零编辑先是原 E6；任何有收益的编辑必须跨越真实可达动作边界；跨越后要有向量质量证据，不能只拿分数拟合证书**。没有满足这条链的候选继续保持未采用。
