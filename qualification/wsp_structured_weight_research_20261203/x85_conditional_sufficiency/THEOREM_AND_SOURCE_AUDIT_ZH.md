# X85 是否遗漏了决策状态：固定 cce6 own-law 生成器的条件充分性

## 结论与证据层级

对固定 cce6 renewal 检查点、已绑定的六 tick public 支持、`joint-current-at-due-fixed-deadline-v1` 任务，以及原 explicit-reduction 数值语义，源码支持下面的条件命题：**完整 X85 是该 supplied own-law 加性有限图的决策充分表示**。该结论来自源级状态更新的闭合性，不来自“没有找到冲突状态”，也不是对真实市场或未知真实 law 的充分性声明。

本稿只做源码阅读、SHA 核对、AST 定义索引和模型元数据读取。没有调用生成器、滤波器、模型、状态对扫描或 DP；没有新参数或新策略。`SOURCE_INDEX.json` 保存全部 13 个原 source 的字节身份、原 Git blob SHA 与定义位置，完整模型身份为 cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b。

因此，这里不把“源级条件充分性”写成已执行的新数值认证。若未来要给已有 16 图添加逐字的 quotient 认证，需另立固定源码、输入和预算；本稿最后给出判据，当前不执行。

## 1. 冻结对象与 X85 布局

固定模型的 `family=renewal`、`core.kind=full_distribution_ctmc`、`n_grid=31`，实际质量向量含 31 个内部网格位置及两个端点位置，共 33 维。`joint_deploy.NumpyPolicy` 以同一个已存的 transition-table 集和 confusion 构造全部未来计算。这里不重新解释或重新生成表，也不把表当作真实物理规律的证明。

`value_graph.semantic_inputs` 的完整输入为 `[public_features, mass, bank]`。零起始坐标如下。

| 坐标 | 保留的量 | 原源码 |
|---|---|---|
| 0–11 | tick/6、budget/3、elapsed/9、原 charges、broken、pending 存在、剩余 pending slots/2、last symbol、last reliability、latency price、repair price、failure probability | `semantic/legacy_task.py::public_features` |
| 12–35 | 六段 duration/2、reliability、read price、read delay/2 | 同上 |
| 36–41 | 六段 exogenous drive | `semantic/joint_task.py::public_features` |
| 42 | public prior distance | 同上 |
| 43–75 | 当前完整 33 维 renewal 质量 | `semantic/joint_deploy.py::NumpyPolicy.represent` |
| 76–84 | 到 min(t+1,6)、min(t+2,6)、6 三个边界的三阈值预测 | 同上 |

这不是只输入一个 scalar Belief 的网络。完整 current mass 已在 X85 中；网络另输出的 B49 sigmoid 标量可能对它作失真的读出。银行式的九个 future threshold 特征在固定表、当前 mass、public schedule 下是派生量。

冻结 IID/OOD 支持在 `qualification/wsp_renewal_upper_paired_20261129/paired_world.py::DOMAINS` 与 `public_contract`：duration 属于正的有限二进制四分数集合，drive 属于 {-1,0,1}，read delay 属于 {1,2}，deadline 和 target tick 都固定为 6，初始 budget 为 3。不能把下面的浮点可恢复论证推广到 `validate_public` 单独允许的任意极小 duration；本命题使用更窄的实际研究支持。

## 2. 必须先分清的三种状态语义

**观察时间。** 当前任务的 READ 在 completion boundary 观察当前隐藏符号，不是在 request/source tick 观察过去符号。`joint_task.due_request` 返回 due tick；`successor` 将 `observation_tick=due` 写入 history；`represent` 与 `Oracle._uncached_mass` 都在完成第 i 个时间推进之后，才对 i+1 时刻的观察条件化。历史 source tick 不进入滤波。

**物理 renewal 与设备 REPAIR。** 33 维物理质量通过固定 CTMC transition tables 推进。外层 action 3 REPAIR 只把 `broken=False` 并增加费用；它没有修改物理质量、重新初始化 prior 或清空观察。action 2 READ 失败导致的是设备 broken。不能把这个 REPAIR 误当成 First-Passage 模型的物理 reset，也不能把 GRU 的 reset gate 与它混为一谈；本模型不是 GRU family。

**终止目标。** action 4/5 是提交二元 deadline-six 标签的两条终止通道，reward 是该固定终止时刻符号的 ±1 期望；action 0 为零收益 STOP。早提交仍预测 X6 的符号。研究图 action 5 不能直接称为金融 Put，原加性收益也不是一般递归 NDU/risk profile。

## 3. 可闭合的源级状态

令 P 为 public 中所有影响本图转移、费用及特征的数值 schedule；固定表、confusion 与网格是全实验共享常量。对一个非终止、由原 `initial/successor` 可生成的状态 s，定义

\[
\sigma(s)=(P,t,b,\mathrm{broken},\mathrm{pending\ due},c,m,\ell,r),
\]

其中 c 是原 stored charges，m 是 stored current mass，ell/r 是 last symbol/reliability。pending due 使用“无 pending”这一独立状态，不能把无 pending 与 due 相同的某个数合并。

elapsed 由固定 P 的前 t 个 duration 按相同顺序累加得到；保留它或从 P,t 重建在原生成器域内等价。这里保留 c 很重要：图中的即时费用实际是 `float(after.charges-state.charges)`，不能在逐字讨论中把它擅自替换成一个理想精确 price 总和。相同 c 与同一动作、price、duration，给出相同加法及减法序列。

全部 X85 字相同蕴含这些有效量相同：t 只取 0..6、b 只取 0..3，两个 finite encodings 分别可唯一识别；pending flag 和以二为分母的剩余 slots 精确保留 due；duration/2 在上述支持中精确且可逆，read delay/2 同理；其余 schedule、charges、last 两量和 mass 直接保留。

public id、packet 文件名/摘要不是此 own-law 图的输入。`value_graph.build` 不执行 Owner 的实际 packet I/O；`public_contract` 固定 `not_opened_*` 和全零 packet SHA。若换成会打开不同真实 packet 的 Owner 世界，仅有数值 X85 相同不能由本命题推出同观察结果。

## 4. 两条滤波路径的源级相等引理

`NumpyPolicy.represent` 与用于建图的 `Oracle.belief` 都从相同 `prior_mass(31, prior_distance)` 开始。`own_context.load` 为它们绑定相同 explicit `checked_mm`，而 `OwnTableLaw` 直接返回同一组模型 tables。

每个时间 i 的循环顺序相同：

1. 用相同 `table[(duration[i],drive[i])]` 左乘当前质量。
2. 若存在 observation_tick=i+1 的成功观察，构造同一 `noise(reliability) @ confusion` 的 sign-indexed emission，逐分量乘观察列。
3. 用该乘积的同一 `sum` 做逐分量归一化。

原 successor 保证 history reliability 等于 public reliability[due−1]，观察时刻唯一且不超过当前 tick。represent 使用 history 中 reliability，Oracle 使用 public 中 reliability；在这个生成域中二者一致。represent 的原位乘除与 Oracle 新分配乘除逐分量使用相同的有限 F64 运算；没有跨分量别名。`checked_mm` 返回的是显式 reduction 结果，BLAS 只作为一致性检查而不作为返回值。

因此，在绑定的数值 profile、这些操作成功且产生有限数的前提下，两条路径每个 tick 的质量字一致。重放历史不是额外隐藏状态：若两个历史在当前 tick 结束时已经得到同一个 mass，下一轮重放的旧前缀仍得到该同一个 mass，然后接相同的 suffix 运算。不同的过去 source tick 只影响日志字段，不影响这个 suffix。

此引理不证明存储 transition tables 精确行归一或来自某个真实 CTMC；原图允许其已认证的小质量误差。下面的图等价是加权图等价，不需要每行权重恰好和为 1。

## 5. 条件充分性定理与证明

**定理。** 在第 1–4 节的冻结对象、生成域及成功数值语义下，若两个非终止生成状态有逐字相同的 X85，那么它们有：

1. 相同 legal action mask；
2. 每个终止动作相同的 stored terminal reward；
3. 对每个合法 continuation 动作，逐 outcome 标签可配对的相同概率字、相同费用字，以及逐字相同的 successor X85。

因此，按 X85 字分组得到 controlled weighted bisimulation；任何只依赖 X85 的确定策略在组内有相同精确加性价值，并且该加权有限图存在依赖 X85 的 Bellman 最优策略。

**证明。** legality 只读 t、b、broken、pending 及 public read delay，已经由 X85 确定。终止 posterior 从相同 current mass 按相同 future schedule 推到 tick6，再对同一 positive mask 求和，得到相同字；stored terminal reward 也相同。

对 continuation，due 是否发生及发生的 tick 已由上述量确定。没有 completion 时，唯一 outcome 权重为 1。有 completion 时，`run_head_edit.outcomes` 用 current mass、当前 transition、due emission、同一 failure probability 生成固定的 failure/0/1 三个 outcome 标签和相同权重。`successor` 更新 budget、broken、pending、charges、elapsed、last 两量的运算一致。成功观察的历史记录虽然可保留不同旧 request/source 字段，但这些字段不参与下一次滤波；第 4 节引理给出下一 stored mass 一致，future bank 也由相同 mass 和 schedule 派生。故 successor X85 一致，费用差一致。

每个 continuation 边使 tick 恰增加 1。由 tick6 向前作有限反向归纳，组内任意 X85 策略的值相同；每动作值相同，所以可在组上按统一 first-index tie 选最优动作。证明不需要有理边质量恰好归一。这里说的“精确值”是以已存边权和费用字按有理数解释的该原图加性值。

## 6. 它能排除什么，不能排除什么

源码已经显示，当前 cce6 输入并未把 remaining tick、pending completion、设备 broken、完整 current belief mass 或未来 public schedule 整体遗漏。这使“必须先增加这些缺失输入才能解释此次收益不足”缺乏该生成器层面的依据。

但它不证明 H49 充分。固定网络先把 X85 映射到 48 个 tanh 值再加 bias；这个压缩可能识别不同 X85，线性 Q147 还受到共享超平面与原范数球约束。即使 X85 充分，H49 未必保持控制等价，Q147 也未必实现所有组上的最优动作。旧“没有发现 H 别名最优动作冲突”检查弱于 controlled bisimulation，不能替代这个区别。

它也不证明 learned B49 calibrated。33 维解析 mass 已在 X85 中，不等于第四 readout 的 sigmoid 恰好等于 deadline posterior。终止符号正确与停止阈值正确仍是两件事。六臂 MSE 近最优而收益下降的结果，不会因输入在生成器中充分而消失；目标、压缩、线性表示及可编辑球仍分别需要证据。

本命题不涵盖实际 HeptaTrader 冻结 backbone 的 pooled 表示、未知市场生成规律、换 checkpoint/physical tables、未提供的 path-dependent First-Passage payoff、ratio NDU、非线性风险聚合或额外隐含账户状态。

## 7. 后续可证伪判据：现在只给方案

若要独立认证已有 finite graph 的 X/H quotient，不调用模型或重新生成图，可对给定表示键 phi 使用下列精确判据：同 key 必须有相同 mask、每个合法 terminal reward；对每个合法 continuation 动作，比较到所有 successor phi-block 的有理边权总和，并比较有理期望即时费用。后两项足以支持**加性期望价值**的 quotient；若要风险或费用分布 profile，必须比较 `(fee,next block)` 的联合加权分布，不能只比较期望费用。

更强的逐 outcome 配对一致可直接证明该判据；若发现不同，即得到明确的 Markov/控制等价反例。反例只说该 quotient 条件失败，不自动证明最优动作必须冲突；相同 mask 下最优动作集合不交才是更直接的策略表示不可能性见证。若全部有限样本通过，结论仅覆盖这些完整图，不能从样本提升为所有未知世界。

本稿先给源级定理与这个精确判据，没有执行上述分组、比较或新扫描。
