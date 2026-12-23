# 必需模态的可行性、真实输出目标与下一步联合训练

本文处理已经公开的 pilot 所暴露的具体缺口：实际文本输出全部为空，而图像、声音、视频的归一化重建分数较高。它补充整体框架已有的完成约束、监督约束与梯度接口，不提出数学首创，也不修改已经冻结的三臂科学、四轮提案、原质量函数、费用、codec、接受门或比较规则。本文编写只读取固定源码、协议和公开 pilot 汇总；没有读取正式训练中途产物或 evaluation 结果，没有运行新的模型或质量实验。[P][F][D]

可实施方向是先使生成器在声明的任务上具备完成必需模态的能力，再在可行集合内优化全局 NDU。是否生成了可解码文件、是否完成请求、内容是否正确、是否节约计算，是四项分别核验的性质。Hepta 初值过程和全局控制可以共同训练，但控制器不能从一个所有可达文字头都输出空串的冻结生成器中选出非空文字。

## 1. 当前目标允许什么，尚未要求什么

### 1.1 原源码和已公开观察

原 text codec 将第一个 EOS 以前的字节输出为 UTF-8；零字节序列通过合法性检查。文本质量为归一化字节 Levenshtein 相似度，因此空输出面对非空目标时得零分。图像与视频质量为 `1 - squared_error / (length * 255^2)`；声音使用 `65535^2`。这些均是现有定义，本文保留其意义。[C]

公开 pilot 的完整训练 law 有文本空比例 1、文本质量 0、联合质量期望约 0.35915456、费用期望约 0.26098633、净值期望约 0.09816823。文本无效比例为零反映空 UTF-8 合法，不能承担完成条件。它是零更新 pilot 的观察，不预报正式三臂训练结果。[P]

原联合质量和净回报为

\[
G=\frac{q_T+q_I+q_A+q_V}{8}+\frac{\min_m q_m}{2},\qquad
R=G-c_d,\qquad c_d\in\{10/64,15/64,19/64\}.
\]

若所有路径上 \(q_T=0\)，仍可能有 \(G>0\)，而且 \(G\le3/8\)。各深度的净回报上界依次为 \(14/64,9/64,5/64\)。所以正 CE 与文字未完成完全相容；熵风险只聚合已经定义的回报，不会自动添加遗漏的任务约束。若各动作保留同一内容而仅增加费用，单调性会偏好较少 refinement；这是费用改善，不能记为内容质量改善。[C][A]

归一化分数也需要有解释性的基线。纯解析地，常值 RGB=128 对任意合法像素目标都有
\(q\ge1-128^2/255^2\)，约为 0.748；全零 PCM 对任意合法目标都有
\(q\ge1-32768^2/65535^2\)，约为 0.750。安静音频还可能使零信号获得更高分。这是由分母推出的指标性质，没有把此处的常值输出当作已执行的对照实验。[C]

更明确地，若考虑一个**不同策略类**的 always-STOP 诊断，交付空文字、灰色图像/视频和零 PCM，那么
\[
G\ge\frac{2(1-128^2/255^2)+(1-32768^2/65535^2)}8>0.280,
\quad R=G-10/64>0.124.
\]
即使目标文字为空而使 \(q_T>0\)，该下界仍成立，因为各项非负。CE 至少为逐点回报下界，所以也为正。确定性 STOP 不属于当前五动作均有正下界的神经策略类；这个代数例只解释指标，不能替代正式同类对照或声称做过基线实验。

### 1.2 完成与质量分开记账

| 层次 | 明确定义 | 推理时所需信息 | 能支持的结论 |
| --- | --- | --- | --- |
| 解码有效 | UTF-8/PNG/WAV/AVI 结构、大小和格式合法 | 实际输出字节 | 格式可读取 |
| 任务完成 | 任务指定的模态存在，长度、时长及必要字段满足要求 | 可见请求、协议与实际输出 | 满足结构性的交付要求 |
| 内容质量 | 正确性、参考相似度、时序或跨模态一致性 | 部分可在线核；参考指标需要 evaluator 目标 | 对所声明指标的质量 |
| 效用与成本 | 完整路径质量、风险聚合、资源和费用 | law、实际 ledger、预先定义的价格 | 对该目标和资源模型的表现 |

若任务允许空文字，不能强行设定“文字必须非空”。若任务要求一段描述，仅把 EOS 禁用到第一个字节，也不能证明描述正确。要求必须来自任务契约，且在训练/验证前固定。

## 2. 把约束写入 admissible output portfolio

设可见请求为 \(x\)，必需模态集合为 \(\mathcal R(x)\)，实际序列化终端缓存为 \(O\)。令

\[
C_x(O)=\prod_{m\in\mathcal R(x)} c_m(x,O_m)\in\{0,1\}
\]

表示完成条件；\(c_m\) 可以检查解码、规定的最小内容、格式和时长。另写参考质量
\(q_m(O_m,y_m)\) 与阈值 \(\underline q_m\)。若还要求参考质量，终端可行指示为

\[
F_{x,y}(O)=C_x(O)\prod_{m\in\mathcal R(x)}
\mathbf1\{q_m(O_m,y_m)\ge\underline q_m\}.
\]

应分别报告 \(C\) 和 \(F\)，避免用容易满足的长度约束代替内容质量。

以 \(\theta\) 标记生成器参数，以 \(\pi\) 标记 actor 的行为策略；共享参数时，\(\pi\in\Pi_\theta\) 还须满足该实现的可实现性关系，不能默认各节点可自由控制。给定请求、模型和策略，定义联合路径 law \(P_{\theta,\pi}\)。硬可行问题为

\[
\sup_{\theta,\pi\in\Pi_\theta} U_0^{\theta,\pi}(R)
\quad\text{subject to}\quad
P_{\theta,\pi}(F=1)=1,
\quad\text{每条路径的物理预算合法。}
\tag{1}
\]

这是一种受限全局 NDU 问题，不能先求无约束最优再把失败路径删除并重新归一化。后者改变生成 law，并隐去了真实失败概率。

### 可见状态与离线目标的边界

推理时的动作只能依赖可见请求、已观察的实际输出、公开历史、预算，以及由合法观测形成的信息状态。参考目标 \(y\) 可用于训练和离线评价，不能作为 actor 的隐藏输入。当前同一公开历史可对应不同 context/target；对该组的动作必须一致。逐隐藏 occurrence 做质量最优动作选择，只是更大策略类中的诊断。[O]

若要把参考质量当作在线硬门，必须有适用的可验证下界、明确的目标不确定集合，或承认它只是预测性门。直接访问保留目标后决定 STOP，不是可部署控制。要求对所有相容目标都成立的鲁棒门可能非常保守；其可行集合可以为空。

## 3. 当前正支持规则下的两个不可行性结论

### 命题 1：未完成初值与正 STOP 下界冲突

原整数策略对五个动作分配
\[
k_a=1+\operatorname{LR}_a(11p),\qquad
\sum_a k_a=16,\qquad \pi_a=k_a/16\ge1/16.
\tag{2}
\]
其中 LR 表示总量为 11 的最大余数分配。若根的初始缓存尚未完成必需文本，根 STOP 直接交付该缓存，则
\[
P_{\theta,\pi}(C=0)\ge\pi_{\rm STOP}(h_0)\ge1/16.
\tag{3}
\]
**证明。** 根 STOP 是失败事件的一个子事件，且有规定的正概率。其余路径能否完成不影响这个下界。

因此，在该初值条件下，原五动作都正的协议不可能满足 pathwise 完成要求，也不可能满足失败率小于 \(1/16\) 的要求。若 cohort 只有总质量 \(w\) 的请求处于这种初值，下界变为 \(w/16\)。这不需要估计协方差或运行新实验。[T]

### 命题 2：冻结生成能力为零时，调度无法修复

固定 \(\theta\)。如果所有可达的初始文字头及文字 refinement 头在实际 codec 下都输出空串，而任务要求非空文字，那么任意合法 actor 都有
\[
P_{\theta,\pi}(C=0)=1.
\tag{4}
\]
**证明。** 初始文字缓存为空；非文字动作不改变文字缓存；文字动作仍把它替换为空。对至多两次 refinement 归纳，所有终端缓存的文字都为空。

公开 pilot 已保存的完整树显示全部实际文字为空，所以此结论适用于该冻结模型、已枚举请求和可达分支。它不表示更新生成器参数后仍永远不可行，也不外推到未枚举的输入。全局 NDU 能给出参数训练的方向或接受依据，但仅改变固定生成器的输出分配无法创造缺失内容。[P][T]

### 3.1 正确的硬可行动作来自剩余可达性

设 \(h\) 保留实际输出缓存、公开历史、任务要求和剩余预算 \(b\)。对有限核，令 \(V_0(h)=C_x(O(h))\)。对于有预算的状态，逻辑可行递归为

\[
V_b(h)=\max\left\{C_x(O(h)),\quad
\max_{a\in A_b(h)}\ \min_{h'\in\operatorname{supp}K(\cdot\mid h,a)}
V_{b-c(a)}(h')\right\}.
\tag{5}
\]

第一项对应合法 STOP；若该协议在此处禁止 STOP，就去掉该项。非终端动作只有全部正质量物理后继都可完成时才属于 pathwise 安全菜单；每个动作消耗正的有限预算，递归因此终止。对参考质量硬要求，支持还须覆盖同一公开历史下相容的隐藏目标。式 (5) 的局部自由决策只是可行控制类的构造；共享神经 actor 是否能实现它，另需检查。

仅屏蔽根 STOP 不足以保证完成：预算耗尽可能仍未完成，后续 refinement 也可能覆盖此前合格的缓存。若安全菜单为空，应返回“该模型/预算下无可行交付”，不能把任意 STOP 标记为成功。资源终止、拒绝交付或转交其他机制可以是明确结果，但在完成统计中仍需记为未完成。

把 STOP 概率置零、添加修复动作、允许额外生成步或更改 integer policy 都会改变原支持/预算/树结构，必须另立后续协议。当前三臂结果继续按原定义完整比较。

## 4. 硬约束、机会约束与软罚项的不同契约

### 4.1 机会约束及动态风险预算

可声明 \(P(F=0)\le\delta\)，或每模态 \(P(F_m=0)\le\delta_m\)。后者通过并集界给出联合失败率不超过 \(\sum_m\delta_m\)，不是自动相同的约束。对当前八个请求的完整 law，固定失败定义后的 cohort 失败率可精确计算为
\[
p_{\rm fail}=\frac1{8192}\sum_{i,\ell}n_{i\ell}\,
\mathbf1\{F_{i\ell}=0\}.
\tag{6}
\]
8192 是模型质量单位，不是 iid 样本数。这是对固定 cohort 和模型的精确概率；总体新输入的机会约束需要独立的抽样/校准设计，不能从这八个请求直接推出。

把允许的条件失败预算 \(\beta(h)\) 加入状态。终端必须有
\(\beta(h)\ge\mathbf1\{F(h)=0\}\)；每个非终端要求
\[
\sum_a\pi(a\mid h)\sum_o K(o\mid h,a)\,
\beta(h,a,o)\le\beta(h).
\tag{7}
\]
后继预算按实际公开的动作和观测更新。在模型核正确、所有后续策略遵守各自预算的条件下，反向归纳给出条件失败率不超过 \(\beta(h)\)。根预算为 \(\delta\) 即得到根机会约束。零预算和所有正质量后继相结合恢复硬可行性。

式 (7) 的终端写法要求失败是否发生已被终端状态揭示。若参考质量对 actor 仍不可见，应在 evaluator 的完整状态证明中验证该指示，或在公开终端信息状态上使用 \(\beta(h)\ge P(F=0\mid h)\)；不能假装隐藏标签已变成公开观测。两种写法经条件期望给出相同的根失败界。

这是一种有限模型上的时间一致约束接口。只限制平均费用、只把一个全局 \(\delta\) 重复填写到各节点，或在看到隐藏 target 后分配不同预算，都不满足该递归。递归中的目标不确定性必须使用同一个合法信息状态；当前中间 reward 为零、终端一次记净回报的 profile 可使用普通可观测后验。一般隐藏的中间风险回报还需要相应的信息状态，见 [O]。

### 4.2 拉格朗日罚项的放置必须声明

对实际失败概率约束，一个外置拉格朗日目标为
\[
L_{\rm out}(\theta,\lambda)
=U(R_\theta)-\lambda\,[P_\theta(F=0)-\delta],\quad\lambda\ge0.
\tag{8}
\]
若把逐路径罚项放进 CE，得到另一个目标
\[
L_{\rm in}(\theta,\lambda)
=\lambda\delta-\kappa^{-1}\log E_\theta
 \exp\{-\kappa R_\theta+\kappa\lambda\mathbf1_{F=0}\}.
\tag{9}
\]
固定 \(\theta\) 对 \(\lambda\) 求导，式 (8) 为 \(\delta-P(F=0)\)，式 (9) 为
\(\delta-\widetilde P_\lambda(F=0)\)，后者使用风险倾斜概率。二者不能不加说明地互换。对多模态平均任务损失的罚项，也应分别记录实际完成率、实际质量和训练代理。[F]

有限罚重一般不提供 hard feasibility、非凸全局最优或强对偶保证。一个有用的条件例外是：可行类非空、\(U\) 的取值区间宽度至多 \(\Delta\)、任一不可行候选的失败率至少 \(p_{\min}>0\)，并且能够**全局**最大化式 (8)。此时 \(\lambda>\Delta/p_{\min}\) 会排除不可行最大值。证明是不可行目标至多 \(U_{\max}-\lambda p_{\min}<U_{\min}\)，而某个可行候选至少达到 \(U_{\min}\)。固定整数 law 可给出这种最小正质量；连续概率类未必有正的 \(p_{\min}\)，共享网络优化也没有所需的全局求解保证。当前冻结空头情形则首先缺少非空可行类。

上述有限罚重结论针对硬约束 \(\delta=0\)。对 \(\delta>0\) 不能用相同论证把机会约束内不同失败率视为同一目标；其拉格朗日解和约束最优解还需要相应条件。

大罚项还可能使 reward 超出原区间核的预定范围。原 Q32/区间证明只对其原 reward 合同有效；不能把任意罚重塞入旧 \([-1,1]\) 输入域，截断后继续引用原接受证明。新目标、范围与数值门须共同版本化。

## 5. soft proposal 与实际 law 的梯度接口

### 5.1 现有代理有四处明确差别

| 通道 | 当前 soft proposal | 当前实际序列化 law |
| --- | --- | --- |
| 文本质量 | `1 / (1 + cross_entropy)` | argmax、首 EOS、UTF-8 后的字节编辑相似度 |
| 反馈 | soft token 期望或连续 head 值的分段均值 | 实际解码结果、变长文本、有效标志和离散值的均值 |
| 动作概率 | floating softmax 输出 | 对实际 F32 word 归一化后进行正整数分配 |
| 非文本质量 | 连续归一化目标上的平方误差代理 | 字节/PCM 舍入、实际 decoder 后的精确有理数质量 |

表中是固定源码的区别，不是根据正式结果推断的失败原因。[M][T][B]

把实际 F32 概率 word 归一化为 \(\bar p\)。式 (2) 的连续中心应为
\[
\pi^{\rm center}_a=\frac1{16}+\frac{11}{16}\bar p_a
=\frac5{16}\operatorname{Uniform}_5(a)+\frac{11}{16}\bar p_a.
\tag{10}
\]
最大余数分配使每一维与该中心的差至多 \(1/16\)，而直接使用 \(\bar p\) 连这个固定的均匀探索部分都没有表示。式 (10) 是将来可声明的更匹配代理；确定性 LR 不存在由此自动得到的无偏导数。采用 center 的反传或 straight-through 仍须声明为代理，不能把它等同于实际整数 law 的梯度。

### 命题 3：EOS margin 与实际目标的局部平台

对某个实际文字头的第一个位置，记 EOS 与其他 token 的严格 logit margin 为
\[
g=z_{256}-\max_{j<256}z_j>0.
\]
若该候选头的实际 logits 变化满足 \(2\|\Delta z\|_\infty<g\)，则新头的第一个 token 仍为 EOS，文字仍为空。**证明。** 新 margin 至少为 \(g-2\|\Delta z\|_\infty>0\)。这只需首位置，不必约束被 EOS 隐去的后续位置。

再固定 cohort、codec、费用和整数分配。如果一次参数变化前后，每个可达 payload 的字节以及每个节点的整数策略质量都相同，则完整终端 law 的质量、回报和 CE 完全相同。连续中间映射在全部离散阈值上有严格 margin 时，这样的变化可以形成一个邻域；以实际 F32 执行时，只在该明确的“全部离散产物不变”条件下使用结论。其证明是有限 law 的每个求和项都未改变。

因此，soft loss 改善可以发生在实际 CE 的平台内。跨过首 EOS 还不保证 UTF-8 合法、文本非空且内容正确；改变 LR 排名或像素舍入也可以改变实际 CE，却不一定改善内容。当前整体参数的数值范围和 Hepta VJP 资格没有消除这些离散接口。

### 5.2 连续 Hepta 信用与离散信用都要接线

本节及第 8 节的联合梯度中，\(\theta\) 统一指所有实际可训练参数，包括 actor，并沿实现规定的共享关系求导。

对于可微、固定支持的有限 law，令
\(Z=\sum_\ell p_{\theta\ell}e^{-\kappa R_{\theta\ell}}\)、
\(\widetilde p_\ell=p_{\theta\ell}e^{-\kappa R_{\theta\ell}}/Z\)，则
\[
\nabla_\theta U
=\sum_\ell\widetilde p_\ell\nabla_\theta R_\ell
-\kappa^{-1}\sum_\ell\widetilde p_\ell\nabla_\theta\log p_\ell.
\tag{11}
\]
这由有限和及链式法则直接得到；递归版本的风险倾斜分支、动作权重、prior 和固定支持条件已在 [G] 中推导。当前实际整数/argmax/codec 映射不满足整套光滑假设，不能直接把式 (11) 加到原程序上并宣称精确。

Hepta 的有效位置仍是生成器内部：共享条件表示设定全部 16 个初态，4 个 macro step 的动力学改变 readout，任务和全局 continuation 的信用经实际离散 VJP 回到初态与 24 个可训练 body 参数。当前接口中
\(s_0=-0.2+0.1h\)、\(h_{\rm phase}=(s_T+0.2)/0.1\)，因而先将 readout cotangent 除以 0.1，执行全部层的反向传播，再把 initial cotangent 乘以 0.1。固定 phase 仍可把梯度传给 adapter；训练 phase 另累加 body 梯度。[D][B]

这一路径支持真实联合训练，不只是外接 scheduler；它使用反向/伴随信用，未证明 BP-free。当前 encoder bank 固定，实际训练的是 adapter/phase/base heads/actor，不能据此声称 foundation encoder 已端到端训练。当前 fixed-H 连续过程也未执行 first-passage/reset。[D]

## 6. 严格接受门能证明什么，如何提出更有用的候选

原门只接受
\[
L_{\rm new}-U_{\rm old}>2^{-32},
\quad\gamma=L_{\rm new}-U_{\rm old}-2^{-32}>0.
\tag{12}
\]
它给出未量化实际 CE 增益至少为 \(\gamma\)，适用于固定训练 cohort、原 law 和原费用。它没有证明逐模态改善、可行性或 surrogate 梯度正确。在平台内，即使 soft loss 严格降低，实际 law 不变也不会通过严格门。[A]

### 6.1 确定性重复提案的边界

令 \(P(\theta)\) 是同一批数据、同一步长、同一投影且无变化内部状态的确定性提案映射。若拒绝后保留 \(\theta\)，下一次仍调用 \(P(\theta)\)，候选必然相同。证明只需函数的确定性。当前源码每轮从保留模型重算梯度、用相同 STEP 和 box 更新，没有把拒绝的候选当成下轮初值。[B][W]

该命题是控制流诊断，不宣称已观察到正式轮次重复；真实字节是否相同仍由各自 checkpoint 和日志核验。它说明：在平台上反复从同一点作同一小步，不能靠重复次数自动积累到跨阈值的位置。

### 6.2 后续可采用有界、完整保留的候选族

保持原 actual law 时，可以另立有限提案协议：从同一保留模型，以预先冻结的若干步长或若干内部监督/soft 步数产生候选；每个候选保留完整 checkpoint、梯度、实际 law 和区间，再按训练集上的固定顺序选第一个通过式 (12) 的候选，或使用预先规定的完整区间选择规则。所有候选失败就保留旧模型。

这些内部步是未提交的工作参数，允许跨越离散平台；最后提交仍受真实门约束。只要每次提交满足同一个式 (12)，原接受增益可望远镜相加。增加候选数不保证存在改善方向，也不扩大该保证到 evaluation。候选预算、最大内部步、投影、选择顺序、完整失败保留和全部工作量需要先冻结，不能看到 evaluation 后调节。

对当前不可行生成器，还应把“可行性恢复”明确设为单独阶段。可以先按监督任务损失更新，随后从确实可行的模型开始 CE 单调优化；该阶段可能降低旧 CE，不能沿用全程旧 CE 单调的口径。另一选择是冻结一个词典序门：先减少实际失败质量，达到约束后才要求 CE 严格改善，并持续保持约束。它优化的是新契约，同样需要新的实际评分和证明。

## 7. 一个可精确表述的固定生成器子问题

冻结生成器、有限预算、cohort prior 及完整可观测历史/后验图。假设其物理联合核与 reward 合同固定、控制仅通过公开历史选择动作，中间 reward 为零，终端一次记录净回报。终端分支可以保留不同隐藏目标产生的不同 reward，不能只按相同公开输出合并 reward。[O]

令 \(d(h,a)\ge0\) 为访问公开状态 \(h\) 并选择动作 \(a\) 的概率质量，\(d(h)=\sum_a d(h,a)\)。在完整有向无环历史图上，流守恒为
\[
d(h)=\rho(h)+\sum_{g,a}d(g,a)K(h\mid g,a).
\tag{13}
\]
其中 \(\rho\) 仅在各根公开组注入固定 prior 质量。对终端联合分支 \(e\)，写
\(t_e=d(h_e,a_e)K(e\mid h_e,a_e)\)。其固定净回报、失败指示为 \(r_e,f_e\)。于是
\[
\min_d Z=\sum_e t_e e^{-\kappa r_e},\qquad
\sum_e t_e f_e\le\delta
\tag{14}
\]
连同流守恒、非负性、合法动作及物理预算，构成有限线性规划；多模态机会约束可各加一行。这里概率质量与流约束可以是精确有理数，指数目标系数是固定实数，尚未提供新的数值求解或 enclosure。

**等价性。** 给定连续随机公共策略，前向传播得到满足这些约束的 occupancy。反之，正访问质量处取 \(\pi(a\mid h)=d(h,a)/d(h)\)，零访问质量处任取合法策略；沿有限图归纳恢复同一 occupancy。终端 law 因而相同。由于 \(-\log Z/\kappa\) 严格递减，最小化式 (14) 与该策略类最大化 CE 等价。它是混合全部 cohort 终端质量后的一个 \(Z\)，不是平均各 context 的 CE。

原动作概率下界可写成线性约束 \(d(h,a)\ge d(h)/16\)，对五个动作全部保留。若考虑新的 hard mask，合法菜单和下界需要另定，不能保留“所有五动作正”的原契约却静默删 STOP。式 (3) 的不可行性也可作为该 LP 的直接推论。

这个 LP 允许任意连续随机公共策略。“公共”表示遵守所声明的信息限制，不表示训练 cohort 的带目标 law 已成为可部署的在线世界模型；后者还需要独立的模型与校准证据。原精确 16 格整数政策还要求正访问处
\(16d(h,a)/d(h)\) 为正整数，已不是上述连续 LP。共享 neural actor 还施加跨节点的可实现性关系；联合更新生成器 \(\theta\) 会改变输出、后验、核和终端系数，也不属于这一个固定 LP。

因此，LP 可用于可行性诊断、固定模型的 critic 目标或更大策略类的效用上界。较大类不可行可以排除其内的 neural 策略；较大类可行不能证明 neural 类可行。若只按隐藏 occurrence 自由选动作，或者只按相同 latent 合并不同历史，就没有这里所要求的公共策略等价性。此处只规定接口和证明，不运行 solver、不新增质量实验。

## 8. 若改成随机 decoder，真实奖励如何进入联合梯度

这是另一条未来路线，会改变当前确定性 argmax/字节 law。先声明有限或可数的固定支持随机轨迹 \(\omega\)、其真实概率 \(P_\theta(\omega)>0\)，以及对实际序列化产物评价的回报 \(R_\theta(\omega)\)。在可以交换求导与求和的条件下，
\[
\begin{aligned}
Z(\theta)&=E_{P_\theta}\exp[-\kappa R_\theta(\omega)],\\
\nabla Z&=E_{P_\theta}\left[e^{-\kappa R}
\big(\nabla\log P_\theta(\omega)-\kappa\nabla R_\theta(\omega)\big)\right].
\end{aligned}
\tag{15}
\]
**证明。** 对 \(\sum_\omega P_\theta(\omega)e^{-\kappa R_\theta(\omega)}\) 使用乘积法则。有限支持时无需额外的换序极限；一般支持需要适当的可积支配条件。

若 \(\omega\) 已记录完整的离散生成字、动作和事件，回报只由这些字、固定目标及固定费用决定，则固定 \(\omega\) 时 \(\nabla R=0\)，所有信用来自其真实概率的 score。Hepta 状态/初态通过 logits 的 \(\nabla\log P\) 获得信用。若还保留可微的直接参数依赖，才加入相应 pathwise 项；不能对同一随机变量既做完整重参数化总导数，又重复添加同一密度 score。[G]

用真实独立抽样轨迹的式 (15) 求平均，在上述条件下可无偏估计 \(\nabla Z\)。最小化正的 \(Z\) 与最大化 \(-\log Z/\kappa\) 有相同的全局最优点，所以可直接使用该目标，无需把随机比值包装成精确 CE 梯度。常用的 self-normalized 估计
\[
-\frac{\widehat{\nabla Z}}{\kappa\widehat Z}
\]
有限样本通常有偏；分母与分子独立也不能自动消除 \(E[1/\widehat Z]\) 的非线性偏差。无偏 \(\nabla Z\) 仍不意味着每个随机步都改善实际 CE、容易收敛或低方差。

原文字头可以先明确逐位置采样分布；若将来使用自回归 decoder，概率须包含各已观察 prefix 的条件 token 概率与 EOS。合法 UTF-8/长度 grammar 可以作为预先固定的条件支持，但支持随参数变化、top-k 或拒绝重采样需要重新处理概率和归一化。把连续图像/音频头继续硬舍入，却只给文字添加 score，并没有解决其他模态的参数信用。连续噪声方案也须明确概率坐标、量化事件和边界条件。

随机 decoder 的真实输出空间通常不再是原来 584 个 atom、8192 质量单位。完整枚举、抽样误差和总体泛化是不同保证；旧有限树的严格区间门不能直接移植为新采样目标的精确接受门。未来如用抽样验收，需另定样本来源、有限回报范围、误差预算及停止规则，不能把旧模型质量单位复制成 iid 数据。

## 9. 最小实用训练顺序

下面作为后续独立协议的实现设计，尚未执行新的训练；候选预算由预先固定的科学条件确定。

### 阶段 A：保持当前正式比较完整

完成已经共同冻结的三臂及六个预设差值，继续报告文字有效/空/长度、逐模态质量、joint G、完整 CE、费用、深度/STOP、接受与拒绝、参数变化及实际成本。唯一原 primary 仍是 final phase_trainable 减 final phase_fixed。本文的新完成/质量要求不回写当前规则，不从原比较删除质量不佳的 arm。[D]

### 阶段 B：在新协议中恢复必需生成能力

对声明要求非空文字的任务，先让 decoder 学会合法且相关的内容。最小接线可以使用当前 64 个位置的监督 cross-entropy，对训练目标字节及 EOS 提供直接损失；当前头并非自回归 decoder，所以这不是已经实现了基于先前 token 的 teacher forcing。也可以明确替换为已有可用 decoder，并记录新的参数、词表、输出长度、资源和任务损失。[M]

这项直接文本损失与原 \(1/(1+\mathrm{CE})\) 的质量代理不同：后者对交叉熵的导数带有 \(-1/(1+\mathrm{CE})^2\) 因子。它可能减弱某些梯度分量，但不能在未检查正式梯度之前把该因素断言为实际失败原因。原初始化给每个位置 EOS bias 0.5，也是待解释的固定设计事实，不是应事后抹去的错误。[M]

图像、声音和视频同时保留监督重建损失，并预先加入任务确实需要的内容或跨模态指标。先比较实际常值、无 refinement 和可行固定路线等有解释的基线，明确其策略类。结构性 nonempty/grammar 只能保证结构完成；它必须与实际文本质量和任务正确性分列。

可先冻结一个不依赖最终 evaluation 的共同 base 暖启，再对三种 phase 结构使用同一预设训练预算；fixed/trainable 的 body 初值和所有共同参数仍须完整对齐。phase 改变初始输出 law，不能假定 plain 与 phase 的函数初值相同。每臂都适用同一完成资格，失败的臂必须报告，不能静默剔除。小 cohort 上恢复能力只证明这条训练接线可工作；foundation 级多模态泛化需要另外的数据和模型证据。

### 阶段 C：在已声明的可行集合内联合优化

当初始及全部可达 refinement 已能满足所选完成规则，可保留正支持策略；若可行性依赖排除某些动作，则另行定义合法菜单、预算和相应概率归一化。两条路线都必须评价完整终端 law，不能只检查根初始输出。

连续部分把任务损失与 NDU continuation 信号传到 adapter、phase body 和各 decoder；动作与随机 token 使用符合实际 law 的概率信用。当前确定性 codec 版本可先采用第 6 节的有限候选族，而不是声称其代理已经精确可微。硬约束由实际 gate 检查，机会约束由精确 law 或另行有效的概率界检查；软罚项仅负责提案方向。

如果 CE 提升主要来自更早停止，应报告费用节约及内容分项；如果质量提高而计算增加，应报告完整实际成本。原 fee 未计 phase 计算，不能由相同 refinement 数、MAC 数或原 CE 推出端到端效率优势。[D][A]

## 10. 可直接落实的代码边界

以下接口是后续设计契约，不是已运行的新模块。字段应使用不可变元组、明确版本和完整原字节身份；模型质量使用正整数分子/分母，禁止命名为观测样本数。

```python
# 生成侧只接收公开请求、历史和资源；没有 reference_target 参数。
def generation_step(model_snapshot, public_state, remaining_budget,
                    admissible_actions, random_source): ...

# completion 只检查预先声明且在线可见的要求。
def check_completion(task_requirements, actual_decoded_outputs): ...

# 参考质量只在 evaluator 一侧；返回原分项及额外约束各自的结果。
def evaluate_output_law(model_law, reference_targets, evaluation_contract): ...

# 在线 action 菜单不能按隐藏 context/target 分裂同一公开历史。
def public_viability(public_model, requirements, public_state, budget): ...

# 仅生成候选；不根据 soft loss 直接修改已接受 checkpoint。
def propose_candidates(retained_checkpoint, training_packets,
                       frozen_proposal_schedule): ...

# 接受/拒绝结果绑定完全相同的候选字节和完整 actual law。
def decide_commit(previous_evaluation, candidate_evaluation,
                  frozen_constraint_contract, frozen_gate_contract): ...
```

| 必需记录 | 最小内容 |
| --- | --- |
| TaskRequirements | required modalities；各 completion predicate 的版本；允许空文本/最小时长等任务值 |
| ConstraintContract | hard/chance/soft 种类；每模态与联合阈值；质量来源；公开观测域；预算更新规则 |
| EvaluatedLaw | checkpoint、codec、任务、目标和 law 身份；全部实际 payload；精确质量/费用/失败质量；CE enclosure |
| ProposalRecord | 保留 checkpoint；每个内部候选与实际曝光；loss 和梯度的定义；参数变化；全部工作量 |
| GateDecision | 约束是否成立；实际 CE 是否改善；采用哪个阶段/门；未通过的原因；失败与拒绝原件 |

一个硬完成且 CE 单调的提交门可以先要求候选全部终端完成，再比较式 (12)。若要求逐模态质量阈值，则也在同一候选 law 上核对；要求“均值不降”与要求“每个终端合格”必须分别配置。原模型本就不满足约束时，门应返回 `baseline_infeasible` 并执行新协议声明的恢复流程，不能把这次失败改写为满足约束。

若完成谓词、阈值或合法支持改变，则 `contract_id` 必须改变，并重新验证所有实际输入、模型 law 和 gate。HIA 可以承载合法动作、资源 ledger、精确整数质量与已资格的数值核；它不会通过编译自动得到语义质量约束或正确的离散梯度。

## 11. 本轮能关闭与仍需真实证据的事项

本文关闭的是定义与接口缺口：给出正 STOP 与空初值的不可行性证明、冻结空头的控制能力上界、合法信息下的可行/风险预算递归、罚项位置的区别、EOS/量化平台、有限提案的接受性质以及随机真实奖励的梯度条件。这些是源码绑定的推导。

下一份实际训练协议必须提供可行生成器、任务相关质量证据、真实提交后的完整 law 和成本，才能关闭能力与效率缺口。只降低失败率、只通过格式门、只增加非空字节或只提高 soft surrogate，都不足以宣称多模态内容质量提升；只在八个训练请求上满足约束，也不构成全模态大模型或总体最优 portfolio 的完成证明。

## 来源与既有工作

- [P] [已公开的零更新 pilot 与模型律接线](PILOT_RESULTS_ZH.md)，及其所链接的完整独立审计聚合；本文没有读取私有正式 outcomes。
- [C] [原 canonical codecs 与质量/费用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_codecs.py)。本文对数值基线和质量上界的结论由这些定义直接推导。
- [M] [原 head、初始化、soft quality 与 soft partition](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_model.py)。
- [T] [原实际树、整数分配和实际接受规则](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_tree.py)。
- [D] [继承的三臂设计](TRAINING_PROTOCOL_DRAFT.json)；实际请求另由 [共同请求冻结](evidence/three_arm_request_freeze_v2/REQUEST_FREEZE.json) 绑定。本文不改变原 primary 或训练流程。
- [B] [当前生成器/phase 联合梯度与投影](model_bridge.py)；[W] [完整四轮及首次 evaluation 顺序](run_worker.py)。
- [A] [严格接受和量化误差证明](ACCEPTANCE_SEMANTICS_ZH.md)。
- [F] [完整框架 §14.1–14.3 的生成能力、监督约束与联合训练](../ndu_continuation_20261223/FRAMEWORK_ZH.md)。
- [G] [固定支持下的 NDU 生成器梯度接口](../ndu_continuation_20261223/NDU_GENERATOR_GRADIENT_ZH.md)。
- [O] [可观测历史的后验条件律与风险信息状态](../ndu_natural_model_law_20261223/OBSERVABLE_POSTERIOR_ZH.md)。
