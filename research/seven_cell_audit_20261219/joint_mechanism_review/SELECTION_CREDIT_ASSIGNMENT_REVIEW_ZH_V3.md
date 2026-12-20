# Hepta v2：joint 与普通枚举差距的源码机制审查与三臂后续设计

**状态：本次只读源码审查与新实验设计草稿。未训练、未运行模型、未重新读取确认标签，未改变任何旧源码、协议、确认结果或主对比。**
本稿核对的九个文件均逐 SHA 匹配原 `423817d64e5f07251c0dc9d9bf4f0b75506e46af` 冻结清单；清单 SHA 为 `fdce1a21015579df60a5f06136682574f1b2efe58b5ceaec41416cc48705708e`。
具体核对范围及各文件 SHA 见同目录 `SOURCE_REVIEW_RECEIPT_V1.json`。

## 1. 当前可以确定的结构事实

| 层次 | 冻结实现 | 可以支持的判断 | 尚不能支持的判断 |
|---|---|---|---|
| 模型表达 | MEM 是 11 特征、2 输出的仿射头；PRED 是 hidden=6 的 GRU，读取完整 6 步序列及任务上下文 | 两个自适应方法使用相同模型类别，MEM/PRED 的输入信息有重叠 | 不能单凭 joint 的劣势证明 GRU 容量不足、七类分化失败或需要增加第三可塑点 |
| 候选生成 | MEM 单独对标签做 CE；PRED 单独对相同标签做 CE；组合评分使用两者 margin 之和 | 局部训练目标与系统采用目标不相同，存在可证明的重复计信号问题 | 不同目标并不意味着每个实际更新都使系统变差 |
| 选择规则 | joint 只选 source 或双组件；enumeration 可选 source、任一单组件或双组件 | 同源候选、同分数下，枚举的有限 gate 分数必不劣 | 不保证独立评价、后续任务或整条轨迹都不劣 |
| 采用方式 | enumeration 的双组件仍走真实 `adopt_group`；单组件走单点采用 | 原子采用能力与 all-or-none 选择政策已经分离 | 不能把普通枚举重命名为新协同学习算法 |
| 预算与测量 | 每个 adaptive arm 每个 released batch 生成同样两个候选，并完整评价四组合；dense MAC 与时钟分开 | 枚举没有凭空多训练一组候选或增加同轮四组合评分 | 相同 dense MAC 不等于相同 wall time、能耗或整个流程的物理成本 |

以上对应 `initial_pair/propose/margins/combinations`、`fit_case` 与 `decide/adopt_selected`。[S1] [S2] [S3]
各 arm 在分歧后会产生自己的参数轨迹；PRED 候选完整复制父代 Adam moments 和 step，只有被采用的候选状态进入下一轮。因此之后不能把不同 arm 的同一轮编号视为同一个模型上的选择实验。[S2] [S5]

## 2. 为什么两个“独立学对”的细胞仍可组合错误

令单样本二元 NLL 为
\[
\ell(y,z)=\log(1+e^z)-yz,\qquad z=m_\theta(x)+q_\phi(x).
\]
系统目标是 \(J(\theta,\phi)=\frac1n\sum_i\ell(y_i,m_i+q_i)\)。它的两块梯度分别为
\[
\nabla_\theta J=\frac1n\sum_i[\sigma(m_i+q_i)-y_i]\nabla_\theta m_i,
\qquad
\nabla_\phi J=\frac1n\sum_i[\sigma(m_i+q_i)-y_i]\nabla_\phi q_i.
\]
当前 `propose()` 的两项单体梯度则分别使用 \(\sigma(m_i)-y_i\) 和 \(\sigma(q_i)-y_i\)。
这不是数值误差；即使所有运算精确，优化的函数也不同。PRED 的 one-hot `allowed_mask` 在本实验中使 coarsened NLL 等于普通单标签 CE。[S1] [S4] [S5] [S6]

**严格常数反例。** 令真实 \(P(Y=1)=p=3/4\)，两个细胞获得相同信息，且分别达到各自单体最优。
两者的最优 margin 都是 \(z_* = \log3\)。相加以后输出 \(2\log3\)，对应概率 \(9/10\)。
该组合相对 Bayes 最优的超额风险为
\[
R(2\log3)-R(\log3)
=\operatorname{KL}(\operatorname{Bern}(3/4)\Vert\operatorname{Bern}(9/10))
=\tfrac14\log(625/432)>0.
\]
这是总体期望结论，也适用于一个恰含 3/4 正标签、特征恒定的有限评价面板；它没有宣称随机抽到的每块面板都相同。
当前 MEM 只读首事件和任务交互，PRED 读完整序列，二者并未被构造成相互独立或互补的残差专家。[S1]
因此这个反例给出了需要验证的机制，不能直接证明它就是原 v2 全部损失差的原因。

## 3. 同一反例也说明 all-or-none 的有限选择损失

取 source 的两 margin 均为 0；两个提案各为 \(\log3\)。四组合风险满足
\[
G_{10}=G_{01}=R(\log3)<G_{11}=R(2\log3)<G_{00}=\log2.
\]
第二个严格不等式由 \(G_{11}-G_{00}=\frac12\log(25/27)<0\) 给出。
若 current 与 old 面板都为上节同一风险，old anchor 为 source 风险，则所有提案通过旧任务上限。
当 \(0<\epsilon<\frac12\log(27/25)\) 时，joint 会采用 11；enumeration 会采用一个单组件，获得严格更低的 gate NLL。
这不需要噪声、更多搜索预算、额外模型容量或非原子事务；也不表示该人为反例就是已运行确认案例。

一般地，固定 source、两个提案、面板、anchor 和阈值，定义
\[
\mathcal A=\{00\}\cup\{s:\ G_s\le G_{00}-\epsilon,\ O_s\le A+\tau\}.
\]
source 必须先通过自身旧任务 guard。源码中的 joint 及 strong sequential 最终 mask 都属于 \(\mathcal A\)，enumeration 对它取 argmin，因此
\[
G_E\le G_J,\qquad G_E\le G_S.
\]
strong sequential 接受第二步时，当前 mask 已更新；最终分数不高于首次通过阈值的中间分数，故满足同源可行性。无需用浮点连减推导恰好 \(2\epsilon\) 的增强关系。[S2]

对另一个风险函数 \(R\)，准确恒等式是
\[
R_J-R_E=(G_J-G_E)+[(R_J-G_J)-(R_E-G_E)].
\]
只有另行建立所有候选的统一误差 \(|R_s-G_s|\le\eta\)，才可推出 \(R_E\le R_J+2\eta\)。当前 raw NLL 协议没有这样的已证统一界。
时间上的反例也直接存在：本轮真实最优为 \(\log3\)，下一任务真实最优改为 \(2\log3\) 时，先前选择 11 的模型在下一任务可能更好。
因此有限 gate argmin 与长期支配是不同命题；实际 arm 的 source/Adam 状态分歧使此边界更加直接。

## 4. 组合相互作用与旧任务 guard 应分开定位

在同一面板，设 \(\Delta m=m_1-m_0\)、\(\Delta q=q_1-q_0\)，则
\[
I=R_{11}-R_{10}-R_{01}+R_{00},\qquad
|I|\le\frac1{4n}\sum_i|\Delta m_i\Delta q_i|.
\]
证明来自 \(0<\ell''(y,z)\le1/4\) 对二维更新矩形的积分。每个样本项的符号与 \(\Delta m_i\Delta q_i\) 相同。
两块都沿相同 logit 方向移动时会出现非负交互项，但它本身不说明联合更新一定失败。
current/old 各半的 gate 使用两块相应交互及上界的等权平均；原 `combinations()` 已记录这些量。[S1] [S3]

即使改成条件系统目标，两块候选同时训练到各自冻结同伴最优，也不保证二者一起采用更好：从 \(m_0=q_0=0\) 出发仍可得到上节两个 \(\log3\)。
局部目标修正后仍需完整组合评价和旧任务 guard。
一个可用的充分条件是两个单点改善之和加交互上界小于负阈值，并且实际 11 通过 old guard；现有四组合已经算完时，应使用实际分数而非拿该上界代替实测。

现有门只保护固定 task-0 面板；task-1/2 的保持被测量，但没有加入同一个保护门。
gate 对“当前释放任务 + task-0”各赋一半权重；主指标则逐 phase 对已引入任务和两种输入族取平均，再按 correlation、seed 汇总。
这两个分布/权重并不总相同；最后两批标签也没有补训。它们是既定实验设计，不能在结果出来后换权重美化结果。[S3] [S7] [S8] [S9]

## 5. 哪一部分可以严格证明下降

对固定线性特征 \(A=[\Phi,\Psi]\)、margin 参数 \(w\)，令 \(z=Aw\)、\(J(w)=n^{-1}\sum_i\ell(y_i,z_i)\)。
\[
\nabla^2J(w)=n^{-1}A^T\operatorname{diag}(\sigma(z_i)(1-\sigma(z_i)))A
\preceq B:=A^TA/(4n).
\]
因此 \(L=\|A\|_2^2/(4n)>0\) 时，同步梯度步 \(w^+=w-\eta\nabla J(w)\)、\(0<\eta\le1/L\) 满足
\[
J(w^+)\le J(w)-\eta\|\nabla J(w)\|^2/2.
\]
若 \(A=0\)，梯度为零，目标保持不变。
更一般地，对正定块步长矩阵 \(D\)，若 \(\lambda_{\max}(D^{1/2}BD^{1/2})\le1\)，代入矩阵二次上界即得
\[
J(w-Dg)\le J(w)-g^TDg+\tfrac12g^TDBDg\le J(w)-\tfrac12g^TDg.
\]
两个线性块应广播同一个 \(\delta_i=\sigma(m_i+q_i)-y_i\)，分别乘各自特征/eligibility；这是同一系统目标的梯度。
若沿用每颗细胞两列 logits 的参数化，设计矩阵必须包含对应的负/正特征列；不能把 scalar-margin 参数的 Lipschitz 常数直接套给原学习率。
这些是固定特征的实数算术结论。GRU 内参改变时，特征也改变；其 Hessian 还有非线性二阶项，完整 BPTT/Adam 不继承上述全局凸性、步长常数或每步下降保证。
同一个输出误差信号也不免除时间上的 BPTT/eligibility 计算和成本。

## 6. 最小改进假设与现有 API 可行性

**待验证假设：** 保持模型、训练数据、候选数量、gate 和普通 enumeration 选择器不变，用一轮条件系统 CE 的 Gauss–Seidel 候选生成，减少重复计信号并改善新独立确认 NLL。
预声明主顺序为 MEM→PRED：
\[
M_1\leftarrow\operatorname{fit}_{8\ \mathrm{SGD}}\operatorname{CE}(M+\operatorname{stopgrad}(Q_0),y),
\quad
Q_1\leftarrow\operatorname{fit}_{8\ \mathrm{Adam}}\operatorname{CE}(\operatorname{stopgrad}(M_1)+Q,y).
\]
第二步必须绑定实际第一步生成的 \(M_1\)，不是旧的 \(M_0\)。反顺序可以另设预声明次要 arm，不能按旧确认或当轮 gate 挑更有利的顺序。
这里的“残差”是条件 logit 目标，不是将标签替换为 \(y-q\) 或把概率直接加到 logits。

在常数 \(p=3/4\)、\(m_0=q_0=0\) 的理想精确块拟合中，第一块得到 \(m_1=\log3\)，第二块最优为 \(q_1=0\)，组合正好输出3/4。
这给出了与旧独立目标及旧伙伴 Jacobi 更新不同的可证明辨识性质。
若每个块更新确实不增加同一训练目标，按更新后的伙伴依次更新就不增加该训练目标；有限8步、既定学习率和非凸 GRU Adam 则没有自动满足这一前提。
旧任务保持、独立确认、未来轨迹以及原子采用效果仍须分别检验。

**以下是新增接口的限定设计。隔离 candidate 正在实现；截至本稿冻结尚未执行资格检查或方法效果实验。**

| 位置 | 最小接入方式 | 需要的绑定与核验 |
|---|---|---|
| Semantic 本地训练 | 用 `head.predict(features)+frozen_peer_logits` 计算 `LocalObjective.loss_and_gradient`，再调用 `LocalHead.gradient_step` | offset `[rows,2]` 全有限、顺序与 train 相同；父权重/peer 不写；新接口不改变旧协议调用 |
| GRU `Model.loss_and_grads` | 拟议 `logit_offset` 只加入损失输入，原 `forward` cache 和 BPTT 接收该组合损失导数 | offset 不进入 recurrent state、不产生 peer 梯度；须在 forward 之前消费该关键字；组合 logits 也要通过有限值检查 |
| Temporal 候选包装 | 复制父 params、Adam moments/step，在隔离候选上继续完整 episode 训练 | receipt 绑定 offset SHA、伙伴 identity、父参数/optimizer、数据、新 learning-rule/profile；零梯度不得假造 Adam step |
| 候选编排 | MEM 成功完成并固定 \(M_1\) 后，才生成 PRED 的 offset 并训练 \(Q_1\) | 记录顺序与伙伴依赖；第一阶段失败时不制造第二阶段成功；全部失败工作计成本 |
| 选择与采用 | 两种 proposal 方法均评价00/10/01/11并使用同一个 enumeration | mask11仍真实`adopt_group`；单点也按其实际搭配评分，不因其训练时使用另一伙伴而豁免重评 |

现有 API 已提供本地 head 梯度步和完整 GRU 反传；新增内容集中在损失入口及伙伴/时序绑定。[S4] [S5] [S6]
实施应先在隔离新模块核对组合 CE 的有限差分/解析梯度与不可变父快照，再进入新冻结实验。新 schema 必须区分旧单体更新、Jacobi 旧伙伴与 Gauss–Seidel 更新，不能沿用旧 learning-rule 身份掩盖变化。

## 7. 小型、可执行的新实验草案

先做一次采用的机制实验，避免候选质量与十轮轨迹分歧同时变化；长期任务流需要后续独立协议。

1. **先冻结输入选择。** 使用旧 v2 全部8 seeds×3 correlations的 `initial` post-warmup checkpoint，按原清单全收，不按旧确认分数筛选。只读模型/optimizer/manifest，不读旧确认标签。
2. **新数据命名空间。** 草案保留 `2026122061–2026122068` 对应八个source seed；正式freeze前核未被其他研究使用。新RNG key同时包含新data seed、原teacher seed、rho、task、panel role；teacher不变，输入和Bernoulli抽样使用新key。不能以旧key重新生成旧数据冒称新确认。
3. **固定数据量。** 每case：task-1 train24行、task-1 gate32行、独立task-0 guard32行。source在新guard上固定自己的anchor。确认用task0/1×Gaussian/Laplace，每面板64行；全部模型/决策封存后才生成新确认标签。
4. **固定三种方法和搜索。** 三臂为独立单体CE的MEM8/PRED8、独立单体CE的MEM36/PRED8、Gauss–Seidel MEM→PRED的MEM8/PRED8。每臂只生成一对候选；学习率、clipping、old tolerance、gate epsilon沿用旧协议，不由本轮结果选择。三臂使用同一个enumeration；joint决策只作为同候选的次要诊断，无额外训练。本次不加入反顺序或按gate挑选顺序。
5. **新主对比。** 主要比较固定为GS8/8→enumeration减独立36/8→enumeration的确认NLL，检验接近等额dense MAC下的方法表现。次要比较为GS8/8减独立8/8，固定两块更新步数以定位目标与伙伴时序的影响。两项均按任务/输入族等权、correlation等权、最后source seed等权；不得看结果后改换主基线。保留全部seed方向、HOLD、各mask、guard原因、实际update/Adam步数、采用方式和成本。
6. **检验失败也交付。** 三臂都无改善、GS较差、组合不有限、old guard拒绝都应原样保留。该实验不要求all-or-none的名称赢过枚举。

它使用新的独立确认数据，但重复使用既有模型初始化；不能与旧v2合并成两组完全独立的新初始化研究。
独立单位仍为八个source seed；correlation、任务、输入族和行数不是额外seed。raw NLL保持描述统计；没有预声明有界评分时不附Hoeffding或显著性声明。

**真实预算。** 按旧形状 `n=24,T=6,h=6`，一次MEM/PRED前向分别为528/29,808 dense MAC。
MEM→PRED需要Q0前向及M1前向作为伙伴offset；按不复用缓存的实现，共额外30,336。拟议实现复用已经计费的真实post-MEM前向作为M1，不重复执行该528 MAC，须保留原缓存来源、内容身份和成本记录。
旧8+8训练口径是 \(18\cdot528+8\cdot76,488=621,408\)；不复用M1时新条件生成法是651,744；采用上述已计费缓存时是651,216。这是按冻结算子清单推导的拟议预算，仍需实际工作回执核对。[S1] [S3]
三臂候选生成的dense MAC上限均固定651,744；不以dummy工作填满预算，也不将相同上限说成相同实际工作量。
已在任何本轮训练前将MEM36/PRED8固定为主要普通对照，其dense MAC为650,976；与复用M1的GS相差240 MAC，约0.037%，因此称近等计算而非完全相等。它是不同步数的独立对照，不保证比8/8更好，不能事后与8/8择优替换主基线。
四组合gate、确认、失败前向/反传、模型读写、CPU/wall和缓存复用分别计账。主机制比较可检验目标一致性，但效率优势还必须在这些真实成本下成立。

## 8. 既有记录还能够回答什么

对每个已有事件的**共同source、共同候选和共同面板**，可以复核四个gate分数、old guard、counterfactual masks及有限选择损失 \(G_J-G_E\)。
可区分：joint因gate或old guard留在00而枚举选择单点；joint采用11但单点分数更低；或两规则结果相同。两种拒绝原因可以同时成立，不能强迫互斥分类。
也可用保存的更新方向和train数组计算单体/组合的一阶方向导数、同向logit变化与交互项；这些新增前向/反传应另计成本。
这些属于已完成研究的复核或事后机制诊断，不是新确认，也不能给不同source轨迹间的差距强行赋予单一因果解释。
原四组合分数并未执行全部后续分叉；无法从它们恢复未实际训练过的未来候选。长期反事实策略实验仍需新冻结执行。

固定old面板被多次使用；32行gate与 \(10^{-12}\) 阈值只是经验改善门，没有建立统计显著性。
四候选的枚举可能产生更多选择偏差，而其较低gate值也可能反映真实改善；源码本身无法为二者分配原负结果中的百分比。
原协议的8个seed仍是采样单位；不能用同seed下的面板、任务、行或轮数制造更多独立重复。

建议保留普通四组合枚举和真实原子采用，将下一项方法论实现集中到**组合目标一致的候选生成及伙伴时序绑定**。
先核新梯度/身份/预算，再进行一次采用的独立确认；随后才扩大到延迟反馈与保持约束下的长期轨迹。
新假设可能仍不优于普通单体proposal；这种结果必须保留，不能通过修改旧负结果、削弱基线或追加细胞数量替代证据。

## 固定源码依据

- [S1] `joint_continual_support.py`：输入、单体proposal、组合margin、交互界、dense MAC。
- [S2] `joint_continual_selection_v2.py`：有限可行集、顺序选择、argmin、真实adoption mode。
- [S3] `joint_continual_study_v2.py`：任务流、反馈时序、训练/gate、候选封存及回执。
- [S4] `semantic.py`：LocalHead、CE梯度和本地训练循环。
- [S5] `temporal.py`：候选克隆、Adam状态、训练回执。
- [S6] `hepta_pred1/models.py`：coarsened NLL、GRU forward/BPTT与Adam。
- [S7] 原 `joint_continual_protocol_v2.json`：冻结主指标、seed、guard、预算和限制。
- [S8] `joint_continual_study.py::confirm_case`：v2复用的确认与phase汇总。
- [S9] `joint_continual_evidence_v2.py::aggregate`：完整case检查及seed等权聚合。

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/423817d64e5f07251c0dc9d9bf4f0b75506e46af/scripts/hepta_cells/joint_continual_support.py
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/423817d64e5f07251c0dc9d9bf4f0b75506e46af/scripts/hepta_cells/joint_continual_selection_v2.py
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/423817d64e5f07251c0dc9d9bf4f0b75506e46af/scripts/hepta_cells/joint_continual_study_v2.py
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/423817d64e5f07251c0dc9d9bf4f0b75506e46af/scripts/hepta_cells/semantic.py
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/423817d64e5f07251c0dc9d9bf4f0b75506e46af/scripts/hepta_cells/temporal.py
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/423817d64e5f07251c0dc9d9bf4f0b75506e46af/scripts/hepta_pred1/models.py
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/423817d64e5f07251c0dc9d9bf4f0b75506e46af/research/seven_cell_audit_20261219/joint_continual_protocol_v2.json
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/423817d64e5f07251c0dc9d9bf4f0b75506e46af/scripts/hepta_cells/joint_continual_study.py
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/423817d64e5f07251c0dc9d9bf4f0b75506e46af/scripts/hepta_cells/joint_continual_evidence_v2.py
