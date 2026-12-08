# 权重编辑、分布式 Cell 与基础模型形成条件

研究检查点：2026-12-06。本文区分已读源码、已执行实验、数学推导和待验证设计；后续实现仍在推进。它没有宣布全部 blocker 闭合。

## 1. 当前可以成立的目标

Hepta 可以沿着一条具体路径构建在线学习系统：从实际 Agent 调用取得有来源绑定的输入、动作和结果；经过真实 Memory 与训练授权，把适合某个语义接口的数据送入 Cell；在独立评价和当前权限仍有效时发布候选；由受约束的路由器组成可调用的网络。这个结构允许固定特征的局部模型使用直接线性求解，也允许不同 Cell 使用不同更新方法。

“用户越多，必然形成综合全部大模型优点的新 foundation model”还需要额外机制和证据。用户数量本身既不保证新信息，也不保证标签正确、表示充分、信用分配可靠或组合后的泛化。现有代码和本轮结果只能支持分阶段验证，不能推出上述必然性。

当前一个明确的表示瓶颈在真实代码中：`CalibratedCellActivationProfileV1` 把两个动作的 legal、veto、confidence、OOD、utility，加上 risk one-hot 和最低 confidence，编码成 14 个 Q24 数值；任务正文不进入该投影。真实教师虽读到完整 `task_context`，这个 Cell 仍看不到正文语义。依据：固定版本的 [calibrated_cell_activation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b93fdebbc7253ac300cc1e8879595bc2bde6b5b5/codex-rs/hepta-agentd/src/calibrated_cell_activation.rs) 与 [operator_action_sample.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b93fdebbc7253ac300cc1e8879595bc2bde6b5b5/codex-rs/hepta-infer-worker-host/src/operator_action_sample.rs)。

这使得首个本地 deadline 实验必须明确限定为固定特征的接入验证。其 8 个输入有 12 个恒定坐标，另外两个坐标互为反向变化；只有一个变化自由度，加截距后秩为 2。任务把所需的 deadline 差值直接提供给这个投影。这能验证真实调用到训练的完整数据路径，不能验证任意文本任务的语义学习。输入、失败版本和独立审查见 [冻结协议](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/76d2cfd0d1657ffb7c036aefea2c885bb4a2d12d/qualification/decentralized_learning_20261206/local_teacher_deadline_protocol)。

## 2. 最新权重编辑能替代哪一部分训练

检索截至本检查点，只依据作者论文、会议出版页和作者代码。不同版本的样本数、硬件及基准不能混为一个结果。

| 方法与版本 | 已核实的机制 | 对 Hepta 的实际含义 |
|---|---|---|
| UltraEdit，TMLR 2026，作者实现固定 commit `4cbd796dc605dafb97777e83821a8670d3f68f17` | `cache` 计算交叉熵并调用 `.backward()`，收集 hidden states 与 value gradients，随后用归一化和线性求解构造编辑。 | 可以研究减少迭代重训；不能把 training-free 解释为完全没有反向梯度。 |
| StableEdit，ICML 2026 | 对 value gradients 做持续统计归一化，增加 warm-up/full whitening，并分析其与 ridge 编辑的稳定性。 | 为编辑统计和数值稳定提供线索；尚不能替代 Hepta 全网络、异步调度和浮点实现的证书。 |
| RLSEdit，IJCAI 2026 | 对持续 key/value 二次目标做 Woodbury 递推，保留软约束；论文评价到 10K edits。 | 最贴近固定语义特征下的局部 Cell 更新；仍需审计 key/value 来源、目标、锚点和特征变化。 |
| GLIME，EMNLP 2026；9 月预印本 | 把编辑与生成偏好优化结合，并使用 replay 和梯度约束。 | 较新的编辑工作仍在处理生成泛化与遗忘，没有据此得到通用的免梯度预训练方案。 |

主来源：[UltraEdit 作者仓库](https://github.com/XiaojieGu/UltraEdit)、[精确版本的编辑实现](https://github.com/XiaojieGu/UltraEdit/blob/4cbd796dc605dafb97777e83821a8670d3f68f17/editor/ultraedit.py)、[TMLR 正式论文](https://openreview.net/forum?id=GoJLp3BlRV)、[StableEdit 出版页](https://proceedings.mlr.press/v306/ma26f.html)、[RLSEdit 出版页与论文](https://ijcai.org/proceedings/2026/265)、[GLIME 正式出版页](https://aclanthology.org/2026.emnlp-main.170/)及[作者预印本](https://arxiv.org/abs/2609.36748)。本检查点没有在 Hepta 硬件上复现这些完整 LLM 编辑基准。RLSEdit 出版页当时的代码字段仍是占位文本，不能据此声称已运行作者实现。

应当分别测量三个问题：固定表示上的局部读出能否直接求解；已经存在的模型能否低成本修改一部分行为；表示、推理与长期信用分配是否也能用同样机制学出。第一个问题在适当模型类里有明确答案。后两个问题不由一个闭式更新公式自动解决。

### 2.1 固定特征的精确可解部分

设冻结特征向量为 $x_i\in\mathbb R^d$，监督目标为 $y_i\in\mathbb R^r$，$a_i\ge0$。选择固定先验 $W_0$ 和 $\lambda>0$：

$$
L_t(W)=\frac12\sum_{i\le t}a_i\|Wx_i-y_i\|_2^2
       +\frac\lambda2\|W-W_0\|_F^2.
$$

定义 $G_t=\lambda I+\sum a_i x_i x_i^T$ 和 $B_t=\lambda W_0+\sum a_i y_i x_i^T$。由于 $G_t$ 正定，唯一最优解是

$$W_t=B_tG_t^{-1}.$$

这来自把梯度设为零后的线性方程，不需要用迭代 BP 来寻找这个特定最优解。实现通常应解线性方程或维护分解，而非显式形成逆矩阵。对一个加权新样本，令 $P=G^{-1}$，则

$$P^+=P-\frac{aPxx^TP}{1+ax^TP},\qquad
W^+=W+\frac{a(y-Wx)x^TP}{1+ax^TP}.$$

这些是固定目标的代数恒等式。它们本身不保证标签正确、特征有用、浮点 downdate 安全或模型对未来分布泛化，也不把权重改动变成运行时权限。这里的推导用于确定可验证的局部模型类，不把它当作全部 LLM 编辑论文的同一个目标函数。

这部分在仓库中已有实际实现，不是等待用新编辑论文替换的 BP 循环：`cell_head_ridge.rs` 形成父体正则化的 Gram/RHS，调用 Cholesky 求解器，检查数值条件估计与相对残差，再舍入冻结到 Q24。逐样本路径使用 FP64 累加；action-only statistics 路径先用 i128 Q48 维护可合并/相减统计，再进入 FP64 求解。训练器当前限于不超过 64 个非偏置特征和 256 行样本，输出还有参数变化及保留约束。其“solver multiply-adds”属于声明的运算项计数，不能误读成 BP 迭代次数。来源：[实际 ridge 路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a29f43b78d28153f4a33b45578d19972d51ea17d/codex-rs/hepta-neuron/src/cell_head_ridge.rs)、[实际统计路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a29f43b78d28153f4a33b45578d19972d51ea17d/codex-rs/hepta-neuron/src/cell_head_action_only_statistics.rs)。实数目标的最优性不等同于舍入后任意 Q24 目标的精确最优性。

单样本更新的主要矩阵成本通常随 $d^2+rd$ 增长，统计状态随 $d^2+rd$ 增长；它不再随历史样本数量线性增长，但并非与特征宽度无关。举一个纯算术例子：增广输入宽度 15、输出宽度 2 时，保存 FP64 的 $G$ 和 $B$ 需要 $(15^2+2\cdot15)\cdot8=2040$ 字节，尚未计入参数、分解、来源、撤回和审计存储。这不是当前原生实现的实测内存报告。

### 2.2 逐次修改先验会改变问题

若每个 Cell 每次把上一轮 $W_t$ 当作新的 ridge 中心，再把这些结果作为同一固定先验目标的解合并，通常不成立。目标已经加入路径依赖。递推等于集中求解的前提是先验、样本权重、语义编码和累计统计定义一致。

一个标量反例足够说明问题。令初始权重为 0、正则强度为 1，两个样本的输入都是 1，标签依次为 1、0。若每步只用当前样本，并以当前权重为 ridge 中心，结果依次为 1/2、1/4；交换样本次序则得到 0、1/2。固定原始先验的集中解却是 1/3。三个答案对应不同目标，不能宣称逐次编辑天然顺序无关。新的编辑方案必须先写清累计目标，再决定能共享哪类统计。

### 2.3 无损保留与任意新编辑不能同时无条件满足

这是一个直接的线性代数障碍。假设要严格保护旧 key 矩阵 $K_0$，要求 $\Delta W K_0=0$。若新 key $k$ 落在 $K_0$ 的列空间，则存在 $c$ 使 $k=K_0c$，因此 $\Delta Wk=0$。这时不能同时要求它产生非零新目标变化。

当受保护方向覆盖整个输入空间时，可用的严格零空间甚至只剩零更新。软保护、容量扩展、路由、外部 Memory 或改变表示可以形成不同折中；它们需要自己的代价和评价。不能把有限旧 key 上的保持解释为所有输入上的行为完全不变。

### 2.4 真正缺失的输入信息不能靠改权重恢复

设完整任务上下文为 $C$，Cell 只看到 $X=E(C)$，正确动作是 $Y$。如果两个需要相反动作的上下文被 $E$ 映成同一个 $X$，任何只依赖 $X$ 的确定性读出都会对至少一个出错。在这对上下文条件等概率的别名组内，最小 0/1 分类错误率是 $1/2$；若该组在部署分布中的总概率为 $m$，它对总体风险的贡献下界是 $m/2$。允许任意实向量预测时，平方损失的最佳读出是条件均值，最小残差为 $\mathbb E\,\mathrm{tr}\,\mathrm{Cov}(Y\mid X)$；标量目标时即条件方差的期望。若把输出限制成硬 one-hot，最小平方风险则是最小 0/1 风险的两倍，不能混用这两个模型类。

增加样本、RLS 步数或换一个权重编辑名字不会消除这个别名问题。需要让表示包含有关信息，或让路由器获得可区分的上下文。这个推导说明为什么当前 14D 输入接口是一般 Agent 模仿的真实 blocker；它不是根据几次拟合失败推出的经验猜测。

## 3. 多用户统计可以怎样组合

在同一个冻结语义空间中，每个参与者可以提交其被允许使用的局部统计 $S_j=\sum a_i x_i x_i^T$、$T_j=\sum a_i y_i x_i^T$。若各集合不重复、权重定义一致，则

$$G=\lambda I+\sum_jS_j,\qquad B=\lambda W_0+\sum_jT_j$$

得到与集中目标相同的正规方程。全局先验只能计算一次；把每个参与者已经加过的 ridge 项直接求和，会把先验重复计入。

要在 Hepta 中使用这个等价性，消息至少要绑定特征编码器及版本、坐标顺序和单位、候选动作含义、目标/损失、先验、样本集合或去重承诺、样本权重及当前允许用途。哈希可以绑定这些声明，但不能证明声明内容真实。实际来源权限、当前撤回状态和真实观测关联仍需要所有者协议。

如果两个 Cell 使用已知可逆变换 $x'=Tx$，则 $S'=TST^T$、$T_{yx}'=T_{yx}T^T$，读出变为 $W'=WT^{-1}$。完整目标还必须一起变换先验和正则度量：$W_0'=W_0T^{-1}$，原 $\lambda I$ 对应 $\lambda TT^T$，从而 $G'=TGT^T$、$B'=BT^T$。若仍使用同一个各向同性 $\lambda I$，一般已经改变目标；正交 $T$ 才保持该度量不变。一般不同大模型的隐状态空间没有现成的同构；仅维度相同不足以直接合并统计。神经网络的同一函数还可能有不同的隐藏单元排列和缩放。

一个最小反例：网络 A 的隐藏表示为 $(x,0)$、输出权重为 $(1,0)$；网络 B 为 $(0,x)$、输出权重为 $(0,1)$。两者都输出 $x$。分别平均隐藏层和输出层参数后，输出却变为 $x/2$。因此“把各模型好的权重平均起来”甚至不保证保留两个完全相同的函数。这是本稿的简单代数反例，不是某个合并论文的实测结果。

更可审查的接口是让 Cell 交换有版本的任务表示、概率或动作分布、工具状态和数值消息，并用校准后的路由或蒸馏学习组合；对真正共享编码器的 Cell，再使用上述可加统计。异构教师可以贡献数据，但贡献的是它们在被观察任务上的行为，不等于取得其未暴露的全部内部能力。

## 4. 用户数量、组织形成与可检验的增长条件

一个可执行组织机制需要明确的规则：哪些任务送到哪个 Cell；何时新建、合并、冻结或淘汰一个 Cell；如何在独立结果上分配贡献；哪些变化必须通过旧任务保留集；怎样限制错误传播与计算、网络成本。仅允许进程数量随用户增加，并未定义这些机制。

在固定线性表示下，信息增长首先取决于 $G$ 的受支持方向。如果新增用户重复同一方向，某些特征方向仍没有辨识信息。如果新用户带来的是相关副本、错误标签或无关噪声，样本数增加甚至可能恶化真正任务的结果。对非平稳数据，还必须声明窗口、衰减和漂移规则；改用遗忘因子后，目标就不再是全部历史样本的同权集中解。

可以把“形成组织”变成几个可否证命题：在冻结的成本预算和未来任务集上，增加独立参与者能否提升效用；分工路由是否优于同成本的统一小模型或简单集成；新建 Cell 是否带来可重复的边际改善；在撤回、掉线和分布变化后是否仍满足已声明服务与权限要求。每条都应有失败结果和资源成本，而不能以节点数、梯度数或成功响应数量代替。

多教师意见冲突时，统一输出的最优选择取决于任务上下文和评价函数。没有上下文的平均会把专长稀释；若路由器知道哪位教师在哪类任务可靠，才可能选择或组合它们。学习这个可靠性映射本身需要未用于训练路由器的结果证据。所谓“所有模型长处的并集”至多是待验证的任务覆盖目标，不能从多教师接入数量推出。

## 5. 高效 Neural Circuit 的三个独立条件

一个有用的通信边需要同时满足信息、成本和动力学条件。少发消息只解决字节数量，接收方能否根据收到的信息完成任务是另一项检验；局部状态有界也不能代替任务正确性。

### 5.1 先确认接收方能获得任务所需的信息

已完成的 receiver 实验固定了 576 组拟合配置、1,728 个头和 1,152 次 SVD，原拟合 wall 为 297.473945 秒。随后单独冻结并执行 fresh 阶段，使用 12,288 个唯一新任务 episode；跨父体与通信策略实际做了 73,728 个 episode forward。后者不能冒充 73,728 个独立新任务。原始拟合与审计见 [fit 检查点](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b977d75a3483ea57641b266db36f11fc7eb02b5c)。

按预先声明的两目标 MSE 都不超过 0.05、且六个种子全部满足的门槛，只有 12/96 组通过，84 组失败；wide 条件下全部 48 组失败。Z/H 两类表示在所测配置下全部失败；通过集中在 late 条件下的 T/U 配置。完整原数据、重复计数、零预测比较和失败均见 [fresh 原始报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09b16696ebf020675d32b47ae6ddd865fba6156/qualification/decentralized_learning_20261206/information_readout_receiver_results/fresh_attempt_01/README.md)。

这些结果足以否定“当前所测组合全部足够好”。有限解码器失败没有证明表示的信息论上绝对不足；同样，一些配置通过也没有证明对任意任务充分。要得到不可恢复性下界，需要另外构造两个在接收端不可区分、但要求不同输出的合法历史，或给出有声明分布的条件方差下界。

事件触发还会通过“有没有收到消息”、到达时刻和端口身份传递信息。这些都必须进入消息语义与实际成本口径。把 3 个 FP32 数值称作完整传输成本，会遗漏 mask、时间、路由、认证和重传等开销。本轮报告的 144B、960B 等数值属于声明的 payload 范围，不是网络总字节成本。

### 5.2 常数状态流式实现需要实际计时与数值检查

本轮对已有开发数据上的 T 读出做了流式状态实现：144 个预选行中，140 个满足原数值容差，4 个不满足；没有降低原容差、重新拟合或重跑 fresh。FP64 累加顺序与原 FP32 dense 实现的舍入差异保留为真实结果。

在所测 Python 实现中，流式路径的批量延迟并未获得优势。例如 dense 策略下，affine 约为原 dense 的 24.84–25.34 倍耗时，RFF 约为 16.98–17.77 倍。该实现减少了某些每 episode 动态状态，却增加了解释器循环开销；这两个事实都要报告。完整 168 个归档成员、逐行比较与配对计时见 [原流式报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/776bbdff878d0d28956ba092375c5b512d2a9529/qualification/decentralized_learning_20261206/streaming_readout/results_attempt_01/README.zh-CN.md)。

一个合理的下一步是冻结原生内核和明确的浮点运算契约，再比较累计 CPU、每次消息处理和最终出结果延迟。编译实现的潜在优势尚未在这些结果中实现，不能把预期的 C/Rust 加速算作已经获得的收益。

### 5.3 稳定性需要覆盖实际闭环与版本变化

既有 HCSN 实数参考的 12 个保守 M2 条件全部失败，其中只有六个不同 recurrence 设置，两个父体家族共享相同 recurrent 参数。严格有理计算得到的 epsilon 位于 $[2^{-1065},2^{-1064})$。另有代数证明表明，继续使用相同的 shortest-path minorization 公式时，即使收紧 drive 区间和指数数值精度，也有 $\epsilon<2^{-54}$ 的结构上限，而已有 feedback witness 均超过 1/100。因此不能通过给同一公式增加计算精度来声称解决问题。来源：[完整区间资格](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/731fc73cc2f989f128184c2cfcffe3ac87e79e3a/qualification/decentralized_learning_20261206/hcsn_interval_gain)。

这个失败针对比较矩阵，不是实际非线性网络不稳定的证明。新的条件推导保留 signed self-feedback：

$$J_{ii}=A(u_i)+\phi'(r_i)[A'(u_i)s_i]c_{ii}^T.$$

先把两个有符号项相加，再在零质量空间求共同范数，才可能保留被旧非负包络丢掉的抵消。在当前三角 cross 拓扑中，若每个 self-family 确有共同收缩常数，有限的 feedforward 增益可以由 Cell 间权重吸收；但仍要报告范数条件数。条件推导见 [signed self metric](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76d2cfd0d1657ffb7c036aefea2c885bb4a2d12d/qualification/decentralized_learning_20261206/hcsn_interval_gain/HCSN_SIGNED_SELF_METRIC_01.zh-CN.md)。

随后的唯一 v2 运行已经完成并发布完整原始结果：对 48 个 self blocks、两条路径实际送验的 96 个候选，全部为预声明的 uniform fallback，并以精确年龄方向增益 19 或 8 被反驳；没有 PASS。提名阶段实际做了 177 次数值 LP，35 个候选完成五个 q，1 个完成两个 q，60 个未调用 LP。数值 infeasible 没有严格对偶证明，已知的 uniform 负例也不排除其它正权重或证明网络不稳定。36 成员归档、原成本、5,173 项存储审计及主审逐成员身份复核见 [完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e4ed53a0ae57869e999d2d3f3c5c2e45c34e7439/qualification/decentralized_learning_20261206/hcsn_signed_self_certificate/results_attempt_01)。

全域严格收缩是一种可能过强的充分条件。对固定参数和相同后续输入，它会让初态对读出的影响按 $q^t$ 衰减。它适合有界增益和稳健性推导，也意味着在有限精度与正检索 margin 下有任务记忆 horizon。参数记忆、外部 Memory、受控中性子空间或持续输入是不同机制；设计时需要明确选择，不能同时宣称统一指数遗忘和无限期稳健保存任意初态。

## 6. HIA 当前有用的边界

HIA 可以承担小型、受约束内核和验证器的公共执行语义。当前实际资格是一项整数 row-gain checker：24 个冻结输入上 VM 与 native 结果一致，候选和 baseline 是同一个 artifact，没有可归因的候选收益。有限输入一致不能替代全输入机器码等价证明；涉及 12 个参数和乘法的该例，也不能冒称落在更小的 SafeCore 证明子集内。来源：[HIA row4 原始资格](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/776bbdff878d0d28956ba092375c5b512d2a9529/qualification/decentralized_learning_20261206/hia_circuit_row4)。

这类语言适合进一步规定消息数据布局、固定点舍入、边界检查、成本模型，以及本地可验证的小算子。它也可把一个已定义的证书检查过程编译到不同后端。若要成为大规模 Neural Circuit 的数值执行层，还需要真实的张量/浮点算子、内存与并发语义、后端误差和性能证据；当前整数资格没有覆盖这些条件。

HIA 语法不能让缺失的语义特征出现，也不能自动解决贡献评价、长期信用分配或跨模型表示对齐。它的价值应由可核验语义、编译边界和实际成本体现，而不是由语言名字推导成新学习范式。

## 7. Proof-of-useful-work 必须连接四种不同证据

应分别说明：一次执行是否真实发生；它是否按声明的算法和资源约束运行；结果是否改善独立任务；该改善是否足以在特定共识模型中获得信用。这四个问题需要不同证据。输入、输出和 artifact 的哈希能够约束身份，不能单独证明结果正确或有用。一个诚实执行了错误目标的作业，仍可有完整日志和正确哈希。

对局部训练，可以预先规定一个有界效用函数 $U$、未用于训练和选择的评价任务集合、同成本基线及保留任务集合。令候选和基线在相同合法条件下的效用差为 $\Delta U$；再计入捕获、表示、教师、训练、验证、存储和通信成本。允许领取的贡献应取决于符合该协议的改善证据，而不是上传次数、用户账号数或矩阵乘法数量。若要估计群体期望，还需说明抽样、独立性和区间估计条件；本轮小批次没有提供这种群体保证。

一个简单的攻击说明为什么“用户越多”不能直接换算信用：同一条轨迹复制成一千个身份，集中目标的有效新信息可以仍然只有一条。若按身份和成功调用付费，系统会奖励复制；若按训练集上的拟合改善付费，标签或样本的挑选又会影响分数。去重、独立挑战、可追溯的授权和反复领取约束各自解决一部分问题，不能互相替代。这里是机制推导，不声称本轮已经攻破某个部署中的付费系统。

当前 Hepta 接入工作将真实 FinalUse、原生调用、完整终态、Memory 来源、ModelUpdate、候选 artifact 和当前撤回检查连接起来，意义是使这些身份和用途可审计。MemoryVerified 证明的是指定存储和来源关联满足规则；教师仍可能给出错误答案。候选可在 DENY_ALL 条件下进行影子预测，也不等于取得对外动作权限或链上奖励资格。

Trillionnium-Chain 的原审计检查点为 [f8b0bdc8d51aed373884e3d4656b55c000efd3c2](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/f8b0bdc8d51aed373884e3d4656b55c000efd3c2)。[联合资格清单](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f8b0bdc8d51aed373884e3d4656b55c000efd3c2/config/pon/joint-consensus-qualification-v1.json) 的总资格仍是 `HOLD_NO_GO`，以下 13 项仍为 open：adversarial-credit-tail、all-legal-resource-cost、chain-growth、chain-quality、common-prefix、complete-delivery、dynamic-participation、honest-progress-tail、joint-initial-state、lifetime-composition、mixed-resource-calibration、native-to-model、time-target-credit。本文没有把有限原生测试或训练成功当作这些证明的替代。

新的 [共同交付 pacer 归约](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f80400e25aa5f5cb7f2e14d3b1f82ccc3a880f43/formal/pon-nakamoto-v1/DELAYED_DELIVERY_PACER_V1.zh-CN.md) 已将必要事件写成 $A-J_{\rm del}\ge K_b-B_0-B_H$，避免直接减去通常过大的全局单块权重上界。它进一步给出同一过滤下的资源桥和服务曲线充分条件。这个解析改进保留真实共同交付、旧父流水线、初始库存、残态势能与适应起点预算的证明义务；13 项资格没有因此改变。

需要闭合的实际接口，是把一个具体原生执行的成本、完成/未知状态、时序、参与者假设和信用计算映射到该模型中的同一对象。即使原生训练完全可重放，也仍需证明模型的调度和对手假设成立，以及协议在这些条件下满足相应共识性质。若某个假设在生产网络中没有实现手段，应调整目标或协议，不能通过把状态字段改成 PASS 来消除它。

## 8. 如何证明比 BP 更快

应比较达到同一预先声明质量和保留约束所付出的总成本，而不是单独比较一个矩阵更新与完整训练流程。至少拆出教师调用、轨迹捕获、语义编码、统计构造、目标向量求取、求解/编辑、独立评价及发布。若某个编辑器需要 value gradients 或内部目标优化，它们属于编辑成本；若采用缓存，则首次缓存、复用次数、失效和存储成本都需报告。

令完整流程中可被新更新方法替代的时间占比为 $f$，该部分获得的倍数为 $s$。即使其它部分完全不变，总加速也只有

$$S_{\mathrm{total}}=\frac1{(1-f)+f/s}.$$

这是一项成本恒等式。例如，若局部拟合只占总时间的 1%，即使将其耗时降为零，整体加速上限也只是 $1/0.99\approx1.0101$。这是说明口径的假设例子，不是本轮实测比例。在线多用户系统还可能受教师延迟、内存带宽、网络扇出和验证成本限制，不能只由求解器的理论复杂度推断吞吐量。

对冻结编码器的线性或小型数值 head，直接求解可以省去迭代优化，并且给出可独立检查的正规方程残差，这是值得使用的明确优势。它对特征维度有二次状态成本；维护逆或分解时还需处理病态性和撤回。扩宽表示、更新底层编码器或改变 action ABI 时，旧统计未必仍然有效。对 HCSN 的 recurrent 参数，固定读出的闭式最优解也不会自动给出跨时间的全网络最优解。

对一般非线性网络，局部编辑与全参数 BP 通常优化不同的目标、使用不同的信息和保留约束。要声称替代，就需在相同模型、任务、资源预算和独立生成评价上显示等价或更好的结果；若只比较事实编辑任务，则结论应留在事实编辑范围。当前本轮没有完成真实大模型的同条件 BP 对照，因此没有宣称 Hepta 已获得替代全部 BP 的训练时间优势。

评价还必须防止把提示中已经泄漏的答案当成学到的能力。ACL 2025 的 [The Mirage of Model Editing](https://aclanthology.org/2025.acl-long.745/) 在其评价范围内展示了 teacher forcing 和输出长度相关的问题，并强调自由生成测试。这里引用的是评价设计的风险，不把该论文对当时方法的结果扩大成所有后续编辑器的永久上限。首个 deadline 批次也明确把标签规则、工程特征和实际教师响应分开记录，不能借其低维、可计算标签证明开放任务的泛化。

## 9. 当前推进顺序与验收条件

截至本检查点，已发布的 common 分支为 [a29f43b78d28153f4a33b45578d19972d51ea17d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a29f43b78d28153f4a33b45578d19972d51ea17d)。它包含 immediate Memory 接收、真实候选数值预测、独立本地 launcher，以及 Dense Cell 来源谱系、发布和影子使用的代码与各自原生证据。Dense 资格的实际源基于 b93 加最终 20 文件；不能把这一组件测试称作整合头的全仓测试。完整头的 CI 仍为 pending/queued。原始真实在线教师批次只有两条成功配对，后续调用被配额挡住，未拟合；这些导出文件不用于复活私有权限。

| 工作项 | 已有证据或明确边界 | 下一项可判定的验收 |
|---|---|---|
| x230 主机、Mac fallback | 首个 Agent 为 Hepta；x230 已完成 a29 的五个目标 binary 构建、CLI 边界检查，以及独立安装后的实际 Agentd 注册、就绪和正常停止；前两次 UUID/硬链接前置拒绝保留。该机既有 127.0.0.1:11434 元数据接口当前拒绝连接。Mac 的实际 Agentd 本地配置启动及正常退出也已通过，两机本地真实 generation 仍为 0。 | 按已授权的 Mac fallback，在合格入口完成一次有新身份的本地兼容性探针，完整保留请求、真实 stop、原生终态和私有来源绑定。 |
| 本地真实教师接入 | Ollama 原 Responses 转换丢失 done_reason，不能用输出 token 数代替停止原因；正在实现原始 Chat NDJSON 的自有适配器。 | 先通过严格形状、拒绝、并发、未知效果和 Memory 测试，再执行单独冻结的 probe 与 8 项 4/4 批次。 |
| Cell 发布和影子使用 | 最终 20 源文件与 276 成员原生归档已发布并核对；实际当前性、父体谱系、撤回与过期检查通过声明的组件资格，原超时和 scoped fix 越界失败均保留。 | 接到新的真实采样结果与正式使用协议，继续保持当前性与来源边界；影子结果本身不获得对外动作权限。 |
| 一般任务语义表示 | 当前已接通动作模仿 profile 为 14D 工程特征；共享 Encoder 接口本身允许其它表示，不能说所有 Hepta Cell 都被限制为 14D。 | 接入有固定身份的实际语义编码器；用正文变化但旧 14D 相同的合法任务，检验新表示是否解决别名，并在未来任务上评价。 |
| Cell 组织与通信 | 现有 fresh 实验存在大量失败；流式 Python 路径没有获得速度收益。 | 先修正信息接口或实现瓶颈，冻结新的独立任务和成本预算，再检验更多 Cell 的边际效用。 |
| Circuit 稳定性 | 旧保守证书失败已有结构解释；唯一有符号 v2 搜索与 96 个实际 uniform 候选的负结果已完整发布。 | 区分 passive-family 必要条件、有限搜索限制与反馈作用，并将有限任务时域的误差和读出 margin 接到实际语义；不重复验证已知 fallback 负例。 |
| PoUW 与共识 | 完成、正确、有用和共识信用仍为不同命题；13 项 Chain HOLD 未消失。 | 逐条给出模型映射、可实现假设、原生证据及必要证明；训练日志不代替共识证明。 |

要达到更广泛的基础模型目标，还需要可训练的语义表示、跨任务泛化、长期信用分配、稳定的多专家组合，以及在独立任务上持续超过合理基线的证据。这些要求不由用户数、Cell 数或在线时间自动满足。当前推进以可运行实现、精确推导和有边界的实验逐项处理，保留真实失败，并据此选择下一次修改。

## 来源与复核范围

仓库链接均固定到本文已使用的 commit；论文优先使用正式出版页、作者预印本和作者代码。本稿中的 RLS 恒等式、先验顺序反例、零空间障碍、表示别名下界、简单参数平均反例和 Amdahl 成本式是明确写出的数学推导，没有冒充新跑出的实验。实验计数和结论指向原始资格目录；同一输入在不同配置或重试中的执行不累计成新的独立样本。文中待执行工作会在新检查点补充，不改写这个检查点的状态。
