# Hepta Cell／RSI 系统审计与下一阶段开发决策

日期：2027-01-01（America/New_York）。

**执行证据入口：**本轮修改、实际命令、运行设备、测试终态与发布状态统一见同目录 [README.md](README.md) 及其执行回执；全树结构清单见 [STRUCTURAL_INVENTORY.json](STRUCTURAL_INVENTORY.json)，基线差异见 [BASELINE_DELTA.json](BASELINE_DELTA.json)。本文负责解释当前能力、研究判断与闭合标准，不把计划、排队、历史实验或静态审查记为本轮执行。

## 一、三个核心问题的直接回答

**第一，Hepta 可以继续发展为以 cell 为基本计算单位的状态化学习系统，但当前证据尚未证明真正 RSI，也没有证明全面超越现有 agent。** 现有代码已经具备具体 kernel、持久状态、类型化角色、原 owner、来源绑定、可重放提交和受约束参数提案。它能够承载比提示词角色编排更细粒度的内部学习。决定成败的不是 cell 命名，而是输入是否保留任务信息、局部信用是否指向正确参数、改变后的参数是否真实被消费，以及收益能否持续出现在未见任务上。[执行契约][S1] [参数产品][S18]

需要把三个目标分开验收：改变状态或参数属于适应；多轮任务中同时保持旧能力并学习新能力属于持续学习；更新器、课程或结构搜索规则自身产生更好的后继学习过程，才开始检验递归自我改进。记系统为参数、图、记忆策略和更新器的组合 \((\theta,G,M,U)\)，仅证明 \(\theta'\) 优于 \(\theta\) 不足以证明 \(U'\) 优于 \(U\)。后者须在未参与选择的新任务序列上，以包含候选搜索和评价开销的总预算比较。

**第二，基本干细胞应选择统一契约下的多种具体计算内核。** 保留当前 **7 family、11 role、17 个合法绑定**；这是一套软件职责分类，不是生物细胞数量的复刻。下一步不需要先增加几十种生物名称，而需要让现有职责有各自可测的因果作用。Sparse、Temporal／TemporalV2、Program、PhaseBelief，以及外部记忆和模型端口可以共存；只有具备独立状态、更新规律、端口或评价需求的新机制，才值得增加内核或角色。[分类实现][S2]

**第三，framework 的基础层仍适用，应做有明确边界的演进，当前不支持推倒重写。** 原 journal、witness、scope、generation、frontier、artifact、独立评价和效果权限已经解决大量系统问题。需要补强的是异构内核组合、真实反馈协调、参数采用、跨代切换、多速率调度和端到端成本核算。重写这些底层会扩大未验证面积；在已有 owner 上贯通一个小闭环，比再造一套研究运行时更有价值。[共享运行时][S12] [Cell population][S21]

### 审计覆盖与版本边界

本轮产品源码基线为 `079a89e8b0dc18b7b3ac67614453c6badc859322`。已核对的后继 `b63d56340a6d74e00c911b47ea61b2954d67c285` 仅改变五份 Phase 文档；再到 main `1ef4a55eee19780eb85b834518f5424c65b94bc8` 的 16 笔提交改变 152 个研究路径，两段差异均未改变产品源码或构建路径。最新部分观察理论明确了不可控参数后验与可执行控制的区别；Active455 六项普通测试明确没有真实 ActiveSession／模型／provider／生产 bank 调用。这些增量不关闭参数提案到后继采用的缺边。完整差异见 [BASELINE_DELTA.json](BASELINE_DELTA.json)；后续源码若改变，资格需要重新判断，不能自动继承。

结构盘点覆盖基线全部 **54,104 个受跟踪 blob 路径**，登记抓取时 **6,480 个远端 head**；40 个模块、54 个 Cargo 绑定的目标路径全部可达，根 HIA 源文件 191 个，HCSN 有文件的子目录 204 个。检测到 3,187 组相同 blob、10,424 个额外重复路径，可能包含刻意保存的 fixture、冻结源和证据原件，不能仅凭重复统计删除。这里是全树结构覆盖；深度语义审查集中在 cell、learning、相关 owner 和关键 HIA／HCSN 路线，**没有逐文件或逐分支完成全部语义审计**。大量研究资料本身也说明，必须通过固定索引和真实消费者来判断成熟度，不能以文档数量衡量能力。

## 二、干细胞、分化与现有分类

### 共同契约是什么

统一 stem 可以表示为身份／血缘、表型、短时状态、可塑参数、资格迹、记忆引用、端口约束和资源预算的组合。对应实现应继续使用 `CellKernelV1` 的 runtime／frontier 验证与 `step`，由具体 checkpoint 保存其真实状态；`CellRoleKernelV1<K>` 绑定职责、目标与测量规约，owner 决定提交、去重和恢复。[内核契约][S1] [角色包装][S2]

共同契约至少保持六件事：输入及原操作身份；明确的事件时间和时钟 epoch；完整状态及其 schema；参数／编码器／读出版本；候选更新与真实采用的分离；资源、消息和外部效果约束。教学信号应与驱动输入分开，防止未来标签泄漏进推理。不是每种内核都有 Sparse 的 eligibility，也不是每种状态都适合 Q24：TemporalV2 的 Q61 持久态、Phase 的完整 F64 概率位模式必须保留，低精度输出投影不能倒灌成权威状态。

选择具体内核时应遵守任务结构：稀疏竞争和局部三因子学习优先使用 Sparse；非均匀事件间隔与长时间常数优先比较 TemporalV2；已经明确定义的有限程序适合 Program；具有已声明生成律、观测 likelihood 和预测目标的隐状态任务适合 PhaseBelief。连续年龄、未知参数后验等需求若超出现有状态的充分性，应增加正确状态或独立 profile，不能靠给同一状态增加标签解决。外部语义 encoder、情节事实存储和工具执行器保留自己的真实接口，不应为追求统一外形而被伪装成神经微分方程。

### 七族十一角色的确切对应

| Family | 已有主要 role | 下一阶段应证明的能力 |
|---|---|---|
| Perception | Representation | 真实输入形成保留任务信息且可校准的表示 |
| Memory | MemoryRead | 来源可追溯、可撤销、能抗干扰的读取与保持 |
| Prediction | Predictor | 对声明目标和真实时间尺度给出有用预测 |
| Control | Value、Decision、Planner、Router | 在合法动作和实际费用下选择计算与行动 |
| Action | ActionProposal | 提议与真实效果、独立结果正确对应 |
| Verification | Evaluator | 独立、稳定地测量候选与基线差异 |
| Learning | Plasticity | 正确信用形成有界候选并改善后继行为 |

以上十个主要绑定，加上 **Communication 分别绑定七个 family**，合计十七。Communication 不是第八族，也不是重放时忽略 family 的通配符。现有十七绑定测试主要证明身份、请求、指标与提交重放隔离，并不证明十七种智能功能分别训练成功。[绑定矩阵和测试][S3]

应将“功能族数量”“动力核数量”“实际 cell 实例数量”分别管理。同一 kernel 可执行不同职责，同一职责也可比较不同 kernel。先保持七族接口，再在同预算下比较单核与异构核、固定图与可分化图。实例数按任务收益、通信和恢复成本决定；把参数复制到更多实例，或者只改变 role 字段，不能计作功能分化。

### 当前已发生的真实分化

Phase 已有 **horizon-only shadow differentiation**：从原 owner 的完整四相后验建立两个实际子定义，保留过滤律，将预测目标改为当前与 1.6 秒后。固定历史资格中，两个子代实际输出不同 Q24 信号并选择不同候选；同 horizon、只换身份的对照保持数值和策略相同。新增 F32 参数为零，这是读出目标的真实分化，不是新增知识。[实现][S6] [固定资格][S7]

该资格的四个新案例包含在原固定候选 **512 passed／1 skipped** 中；恢复是同进程 drop／reopen。原有 Phase 新进程测试通过，不等于新 forecast payload 已获得独立跨进程资格。两种 horizon 的新校准、父代 fence／切换、daemon 准入、真实任务收益仍分别开放。不能沿用旧文档“horizon 变化尚未实现”的断言，也不能把已有分化扩张为任意 rate／emission 改变后的合法历史继承。

## 三、各族实际进度与下一项 HIA 开发

以下“已有”以实现和固定证据为依据；“下一项”是待交付工作。角色包装、数值核、真实 owner 调用、任务收益是不同成熟度。

| 族 | 当前实际进度及边界 | 下一项具体开发与验收 |
|---|---|---|
| **Perception** | 共享编码 owner、共享 feature batch、Rust 数值 head 和版本绑定已存在。`shared_encoder.rs` 与 `cell_head.rs` 都支持最高 4096 输入维；旧 neuron feature 合同仍有 512 上限，不能混成一个接口。`CellHeadV1::evaluate` 仍使用 Rust `i128`；已有 HIA affine 接在 `ModalityProjectorV1` 的 `hia-native` 路径，数学形式共用不等于 head 已调用同一 HIA 路径。维数上限也不证明语义充分或整个链零拷贝。[S4] [S5] [S36] | 冻结一个真实文本／感知输入域和 encoder，接一个小型局部 adapter。HIA 先处理有界投影、归一化，再单独资格化 affine head 的接入；比较冻结头、普通 adapter、候选局部更新，记录所有 encoder 调用与旧任务漂移。 |
| **Memory** | [generation-bound 召回][S32]、[engram][S33]、[normalized-delta 快记忆][S34]和[整数 memory model][S35]已有实际实现；通用 `MemoryReadAdapterV1` 仍包装 `RetrievalReceipt`，并未自动统一所有新记忆语义。[S9] | 把一个新 recall／readout 接到明确原 owner，保留来源、撤销和代际检查。HIA 先复现 Q12 readout 或有界回放评分；事实存储和证据所有权留在宿主。用相似事件、冲突更新、延迟提问、冷恢复验收。 |
| **Prediction** | Tabular action-conditioned world model、TemporalV2、Program、PhaseBelief 有不同的真实状态机制。Phase 已有完整 F64 后验、明确物理时间和上述读出分化；Gamma／Gaussian 等研究需各守自身资格。[S6] [S10] [S24] | 优先把现成完整 Phase HIA 图接到原 typed owner；再比较未知参数、变点和模型失配。分别评下一观察 NLL、目标时刻隐态风险和实际决策收益，不能用一个评分替代另一个。 |
| **Control** | NDU 的可行性、效用聚合与候选比较，native cell head 路由，durable circuit 都存在。部分 role qualification seam 与普通任务消费者仍需区分；一次 activation 不等于完整多速率组织调度。[S11] | 先闭合资源敏感 router：原生 head 求值、持久化 route、调用被选 child、回收实测结果／成本。HIA 处理确定 tie-break、margin、合法 mask 与成本单位；相同调用预算比较固定／随机／学习路由。 |
| **Action** | Cell 有 prepare／infer／decide／commit；原生产 outbox 有真实 effect 的 dispatch／reconcile；native terminal capture 会复核来源、原 Decision 和独立 Observer 证据。它们不是自动完成全部 Cell 动作信用绑定。[S14] [S30] | 固定一个可重复工具任务，将原操作、实际 effect、拒绝／未定／重试、最终观察对应起来。HIA 只做有界候选选择，不返回外部效果权限；同操作重放不得重复执行效果。 |
| **Verification** | role metric、证据结构、独立评价、proposal registry 和 canary 均有实现。结构正确不等于观察真实；本轮补上累计退化数不得倒退的运行时检查。[S18] | 冻结未来窗口、基线、误差／拒答规约，以错误结果和缺失来源检验拒绝能力。HIA 可下沉整数计数与阈值比较；独立性、事实来源和接受权限不由数值核代替。 |
| **Learning** | Sparse 历史资格迹可由原 Cell journal 提取，向量调节、参数组映射、有界候选、独立评价和锚定 registry 已有；shared terminal owner 可以复用这些资源提交参数提案。[S15] [S16] [S17] [S19] | 先实现一条真实反馈到原动作 NDU 的协调，再做一个获准 delta 的实际 materialization／adoption／下一轮消费。HIA 对照 `eligibility×modulator`、组投影、截断和舍入；其他 kernel 必须提供自己的合法资格迹，不能冒用 Sparse checkpoint。 |

### 历史成果应如何影响现在的选择

已知四相生成律的三传感器研究保存了两批共 **12,000 个独立 episode**；同一轨迹的 Python／HIA 重放不增加任务样本。它证明了限定生成律下相位年龄和连续时间的用途，候选与精确四相 Bayes 基准一致。后来的两传感器、17 F32 Rust／完整 HIA profile 是另一个合同，不能直接继承旧任务分数。[历史 Phase 面板][S24]

历史负结果同样重要：自然字节直接读出 NLL 约 4.752–4.770，同池 bigram 为 2.377333；另一些约 0.1B／0.5B／1B 的解析场，比紧凑 1,438 参数核更慢或更差。这些是固定源保存的旧结果，本轮没有重跑。它们要求先解决表示、信息保留和因果读出，再扩大参数；不能从“真实写入了大量 F32”推出学习了相应规模的知识。[自然字节记录][S26] [扩参记录][S25]

## 四、两条学习路线的交界仍未贯通

### 路线 A：terminal 结果驱动的训练、发布与消费

原 `shared_terminal_runtime.rs` 已提供 TrainBound、TrainSupportedBound、Publish、Load、Predict。source binding 将 authenticated Decision 与当前 Memory Replay source 对应，要求完整记录集合及原 Generator 身份；native terminal capture 校验独立 Observer 结果。训练测试确实通过原 owner 写 artifact、加载后预测，并验证源撤销后的失效；测试使用构造的数据和身份，所以证明的是功能路径，不是部署收益。[共享 owner][S12] [来源关系][S13] [训练测试][S29]

因此不能再写“项目没有真实训练／发布 owner”或“模型从不被实际消费”。这条路线的剩余任务是让普通任务协调器连续供应经过认证的真实样本，在未见任务中验证收益。它没有因此自动消费另一条路线的 parameter proposal。

### 路线 B：原 Cell 动作资格迹驱动的参数提案

`witnessed_plasticity_action` 从历史提交取得**原动作** eligibility、目标、有效 weights identity 和 generation；后来 Cell 前进时，原资格迹保持不变，当前 journal head 单独重新验证。`new_with_cell_history` 已接入非测试 bootstrap，不能称为仅有测试的接口。NDU projection 则需要预先绑定该动作 subject；resolver 保留原 subject、modulator 和参数基线。[历史资格迹][S15] [Cell source][S16] [证据 owner][S17] [真实 bootstrap][S31]

共享运行时已有 `ProposeParameter` 分支和原 writer transaction，能复用当前 artifact、ledger、witness 与 verifier。产品层生成完整有界候选并保存独立评价和 anchor，明确不授予选择、安装、训练或激活权。现有 shared 参数测试主要覆盖路由和拒绝，不能当作这条原生组合的正向全闭环。[参数宿主][S19] [产品权限][S18]

目前审读范围内的具体缺边有三组：第一，未找到普通任务中的独立 Outcome／Credit 自动生成与原 Cell action subject 对齐的 NDU projection；测试里构造的 modulation 不能替代它。第二，普通 shared-terminal descriptor compose 尚未自动装配 opt-in 参数资源，也没有证明普通任务自动发出有效参数请求；固定 per-action resolver 不能自行滚动到后续动作。第三，未找到将获准 `parameter_deltas` 还原成真实新参数 payload，再经过选择、发布和下一代 Cell 消费的完整非测试 materializer。`CellUpdatePortV1` 仍是 proposal 接口。[bootstrap][S20] [候选端口][S22]

### 下一条最小完整闭环

选择**一个 Sparse Cell、一个有界任务、一次参数组编辑**。保存原 commit query；独立 Observer 产生真实结果，NDU projection 精确绑定该动作；通过原 shared writer 获得有效 proposal 和独立 anchor；专用 adopter 读取获准候选及不可变基线，按固定参数映射产生新 payload，交现有 artifact／选择 owner。宿主用新完整定义表打开下一代 run，实际 inference request 与新 commit 共同证明新权重被消费，同时保留旧版对照、撤销和回退记录。

协调器应在 owner 外按阶段推进，避免持有 journal mutex 等待异步推理或提案回复。既有 run 继续绑定原定义，不能在旧 journal 身份下静默换权；新代应明确绑定基线、参数映射、采用决定和时钟。一次闭环只关闭对应功能接线；之后仍须验证因果学习、多轮保持和更新器改进。

materializer 的必要合同是“哪个基线的哪些坐标，以何种单位和舍入发生了多少变化”。必须检查坐标映射、完整参数长度、允许 mask、信赖域与基础版本，保留无变化候选作为对照；零 delta 或相同实际字节不能计作新能力。正向验收还应挑选能观察该参数影响的输入，既比较新旧输出，也检查下一个真实请求绑定的参数身份，避免只证明 registry 多了一条记录。反向验收应在源撤销、错误 generation、缺失 anchor 时停止采用，并证明原运行状态可继续恢复。

## 五、HIA 与数学工作应怎样推进

HIA 的价值是让关键数值行为、布局、资源和执行身份可审查，并在真实宿主链上减少成本。它不会自动生成正确反馈，也不会把来源摘要变成事实真实性。每一候选应分别给出数学条件、独立 reference／反例、真实 native 执行、原 owner 消费及任务收益；适用的 `core_admission`、`behavior_equivalence`、`encoding_check`、`lowering_refinement` 各自记账，unsupported／unknown 不能写成通过。

完整 Phase 研究图已经真实执行传播、观测、归一化和 forecast；固定历史资格有 179 个不同数值样例及 ABI／域检查。现有 Rust Phase owner 仍使用 Rust 数值实现，研究 `.so` 不能直接当生产 `.a` 使用。下一项应冻结生产借用缓冲 ABI、wrapper、编译器 profile 和 backend identity，再跑原 journal 的提交、拒绝、待定读回与冷恢复。若数值后端有位差，需新 profile／代际或经过验证的迁移，不能偷偷沿用旧状态身份。[HIA 集成审查][S27]

本轮 mixed 接入 Program 和 PhaseBelief 的改动沿用各自 checkpoint、frontier 和 step，不将它们转成 Sparse；Program／Phase 错配和 non-Sparse eligibility 必须拒绝。恢复还要保留原事件时间、观察年龄与 deadline，同 operation 重放可返回原回执，新的同刻事件仍服从具体内核的时间合同。另一修改规定 canary 的 `regression_count` 是截至当前 sequence 的累计退化步数，下降报告在修改任何状态前拒绝，可同 sequence 纠正；延迟补记仍允许向上跳。`successful_steps` 仍指按计划接纳的观察步数，不改为零退化步数。实际测试终态只以本轮执行回执为准。

### 两个有用但边界明确的理论工具

对光滑局部损失 \(F\)，若梯度为 \(L\)-Lipschitz，局部教学产生方向 \(g\)，且

\[
\langle\nabla F,g\rangle\ge\alpha\|g\|^2,\qquad \alpha>0,
\]

则 \(F(\theta-\eta g)\le F(\theta)-\eta(\alpha-L\eta/2)\|g\|^2\)。在 \(0<\eta<2\alpha/L\) 内有下降保证。关键义务是方向对齐；把更新改写成 HIA 并不证明它。事件阈值、reset、拓扑切换可能破坏光滑假设，须分段处理。小型可微任务可用精确梯度作诊断，较大任务以独立未来收益作接受依据。

对当前有界 Q24 仿射行，令 \(Q=2^{24}\)、\(H=8Q\)，原始整数和及输出为

\[
S=Qb+\sum_i x_iw_i,\qquad y=\operatorname{trunc}_0(S/Q).
\]

同时编辑输入和参数时，定义

\[
B=Q|\delta b|+\sum_i\bigl(|w_i|\,|\delta x_i|+|x_i+\delta x_i|\,|\delta w_i|\bigr).
\]

便有 \(|y'-y|\le\lceil B/Q\rceil\)；\(|S|+B<(H+1)Q\) 是编辑后输出仍在合法整数范围的充分条件。它尊重**累加后一次向零截断**，不能替换成逐项舍入或饱和。固定输入时令 \(\delta x=0\) 即可得到参数编辑界。本轮 [独立整数 oracle](evidence/affine_native/prepare_affine_audit.py) 检查相应算术；这不是语义损失界、全输入编译器证明或采用凭据。现有 `compile_affine_weight_edit_v1` 的线性约束编辑也仅保护明确给出的锚点，未来未见输入仍需评价。[权重编辑][S23]

## 六、十二篇原始研究：可以借鉴什么，如何证伪

以下筛选覆盖截至日期可核验的 2024–2026 原始研究，以出版社在线日期或正式会议年份标记。生物实验支持特定机制的存在或因果作用；计算模型支持其任务范围内的结果。两者都不能直接证明 Hepta 的通用 RSI。

| 原始论文、日期和正式来源 | 具体意义 | Hepta 的等预算消融 |
|---|---|---|
| Gao 等，*Continuous cell-type diversification in mouse visual cortex development*，Nature，2025-11-05。[DOI](https://doi.org/10.1038/s41586-025-09644-1) | 发育 atlas 显示类型持续多样化，应区分稳定类型、阶段和状态；不能据生物类型数决定软件类别数。 | 七族接口不变，比较固定表型、连续表型、受控 split／merge；固定总参数、活动计算和通信量。 |
| Francioni 等，*Vectorized instructive signals in cortical dendrites*，Nature，2026-02-25。[DOI](https://doi.org/10.1038/s41586-026-10190-7) | 小鼠任务中树突／胞体相对信号含细胞特异奖励／误差信息，干预损害学习。 | 全局标量、按 cell 向量、置乱教学三组，同更新范数／次数；检验原动作信用，而非未来标签输入。 |
| Ellenberger 等，*Backpropagation through space, time and the brain*，Nature Communications，在线 2025-12-26，2026 卷。[DOI](https://doi.org/10.1038/s41467-025-66666-z) | GLE 以局部失配和连续动力近似时空信用分配，有明确模型条件。 | 局部迹、GLE 类近似、完整 BPTT 比较方向、收益、内存与时延；准确声明使用的灵敏度。 |
| Cone、Clopath、Costa，*Theoretical frameworks for credit assignment via behavioral timescale synaptic plasticity*，Nature Communications，2026-11-14，Article in Press。[DOI](https://doi.org/10.1038/s41467-026-79000-y) | 秒级相关／plateau 的 gBTSP 模型有深度与回路相关的信用传播限制。 | 单步、单时间常数、多时间常数迹；独立扫描延迟和深度，保持反馈样本与更新预算相同。 |
| Ding 等，*Functional connectomics reveals general wiring rule in mouse visual cortex*，Nature，2025-04-09。[DOI](https://doi.org/10.1038/s41586-025-08840-3) | 功能相似性与连接结构相关，模型中定向消融比随机消融更伤性能。 | 同度数随机图、响应相似图、相似加互补探索图；固定活动边数并做连接消融。 |
| Choi 等，*Motor learning and dopamine-dependent striatal synaptic plasticity are controlled by astrocytic MEGF10*，Nature Communications，2026-02-23。[DOI](https://doi.org/10.1038/s41467-026-69129-1) | 胶质机制参与活动／多巴胺相关突触清除和运动可塑性。 | 将慢维护与即时推理分开，比较固定图、随机剪枝、贡献驱动替换；同替换次数和恢复成本。 |
| Chang 等，*Sleep microstructure organizes memory replay*，Nature，2025-01-01。[DOI](https://doi.org/10.1038/s41586-024-08340-w) | 非 REM 子状态区分新旧回放，选择性干预影响近期记忆。 | 无回放、混合回放、分时新旧回放；相同 replay 样本／计算，比较保持与再学习。 |
| Abbaspoor 等，*Experience reorganizes content-specific memory traces in macaques*，Nature Neuroscience，2026-07-29。[DOI](https://doi.org/10.1038/s41593-026-02357-2) | 旧 assemblies 漂移较低、连接及再激活更强，新旧耦合可保持。 | 对经验年龄与稳定性显式建模；同记忆字节／读次数比较机械重放与组合迁移。 |
| Dohare 等，*Loss of plasticity in deep continual learning*，Nature，2024-08-21。[DOI](https://doi.org/10.1038/s41586-024-07711-7) | 已研究网络会丧失学习新任务的能力，少量单元更新可缓解；遗忘与失去可塑性不同。 | 不重置、随机重置、低贡献重置；同重置量，测新任务学习速度、有效秩、旧任务损失。 |
| Behrouz 等，*Nested Learning: The Illusion of Deep Learning Architectures*，NeurIPS 2025。[正式论文集](https://proceedings.neurips.cc/paper_files/paper/2025/hash/4309616aaed8e848009bc4a7ef73b493-Abstract-Conference.html) | 嵌套优化和不同上下文／时间尺度提供可实现模型，self-modifying 命名不等于开放式 RSI。 | 快状态、参数、巩固、元更新异频与同频对照；计入所有内层更新及状态内存。 |
| Zweiger 等，*Self-Adapting Language Models*，NeurIPS 2025。[正式论文集](https://proceedings.neurips.cc/paper_files/paper/2025/hash/6b41e04c41726e2a60e456d0a2b961ab-Abstract-Conference.html) | SEAL 生成微调数据／指令并按更新后表现学习，包含梯度微调。 | 手写、随机、学习的编辑策略，同候选／评价预算；不能援引为完全无梯度直接构权的证明。 |
| Chavlis、Poirazi，*Dendrites endow artificial neural networks with accurate, robust and parameter-efficient learning*，Nature Communications，2025-01-22。[DOI](https://doi.org/10.1038/s41467-025-56297-9) | 受树突采样启发的稀疏 ANN 在所测图像任务中有效，不是 agent 验证。 | 单区室与稀疏多区室，同参数、FLOPs、激活内存和训练数据；同时测抗扰与保持。 |

对这些机制的正确利用方式是提出可失败的假设。例如，若向量教学置乱后收益不变，就应检查是否真正使用信用信息；若新旧分时回放仅因多用数据获益，便没有证明时序机制；若相似性连接只复制专家，则应增加互补性或放弃该规则。允许负结果改变路线，才能让仿生成为研究方法。

## 七、八项具体阻塞与闭合标准

这里定义的是当前目标下八类可交付义务，不声称它们穷尽未来所有研究问题。每项只在声明模型、任务、平台和预算内关闭，未知结果不会因别的测试通过而转为成功。

| 编号 | 已有基础与尚缺工作 | 必须出现的闭合证据 |
|---|---|---|
| **B1：真实输入到 Cell 的信息链** | 4096 encoder／head 已配套，缺选定真实输入域上的信息充分性与任务收益。 | 固定原始输入、预处理和 encoder 身份；真实调用与消费；同预算紧凑／无共享／adapter 对照，OOD 与拒答报告；不能只喂人工已识别状态。 |
| **B2：独立反馈到原动作信用** | 历史 eligibility、独立 terminal capture 和 NDU resolver 已有，缺普通任务的自动因果协调。 | 独立 Outcome 绑定原 action subject，迟到反馈仍取原迹；错 subject／错代／重复／撤销拒绝；NDU 实测调节量进入原 proposal，反馈置乱对照失效。 |
| **B3：参数提案到后继实际消费** | 原 shared writer／registry 已有，缺正向 bootstrap、materializer 与 adopter。 | 同原 owner 正向提案和独立 anchor；完整新参数 payload；授权选择与发布；下一代真实请求消费新 digest 并计算输出；冷恢复、撤销、回退及旧版对照。 |
| **B4：异构 kernel 与 HIA 原 owner 资格** | 本轮 mixed 加入 Program／Phase；研究完整 HIA 图已有，生产后端连接仍需资格。 | 正确 typed 解包，错核不写状态，non-Sparse 信用拒绝；实际 HIA ABI／native 调用；原事件时间和 deadline 恢复；后端身份、当前编译器及独立数值对照全部绑定。 |
| **B5：分化后的合法状态与切换** | forecast horizon 分化已实现；任意动力／权重变化、父代退出和路由切换不能继承该资格。 | 明确区分历史重放、已证迁移、未来分段模型；真实父／子状态和在途消息 cut；epoch／fence／回退；新 horizon 或模型的校准，错映射拒绝。 |
| **B6：记忆保持与长期可塑性** | 召回、快记忆、回放候选机制存在，未形成统一长期收益证据。 | 来源撤回、冲突、精确事实、冷恢复均正确；顺序任务中旧能力非劣且新任务学习速度不衰退；相同 replay／重置／写入预算的消融。 |
| **B7：组织调度与实际规模成本** | 原 circuit、route、队列和成本端口可复用，单个 `CellPopulationRunV1` 的 cohort 上限为 1024；缺目标负载下多速率组合的整体资格。[S21] | 固定 arrival／top-k 下先按 64、256、1024 实例测实际吞吐、p95／p99、队列年龄、内存、WAL、恢复和通信。4096 实例须先定义合法的多 population／cohort 组合、跨组调度及总预算，再做系统测量；不能突破单 owner 上限。丢失／超龄／取消有明确定义，收益计入全部调用成本。 |
| **B8：多代学习器改进** | 参数编辑、局部理论和候选评价是基础，尚无通用 RSI 证明。 | 多代 \(U\to U'\) 的固定协议；全新任务族、独立评价和保持门；固定更新器、人工／随机搜索及强 agent 同预算对照；完整失败和搜索成本；收益必须来自后继学习效率。 |

本轮 canary 计数修复关闭了“已承认的累计退化可被后来报告抹掉”的具体缺陷，不能证明观察器没有漏报；mixed 修改关闭的是异构执行容器的一段能力缺口，不能替代 B4 的 HIA／部署资格。把小缺陷真实关掉、保留大义务，才能避免用一个通过数字宣称原目标全部完成。

## 八、开发顺序与研究运行方式

**第一阶段优先 B2→B3。** 由一个协调器把现有独立反馈、Cell 历史和共享 writer 连起来，完成一次真实新参数消费。并行推进 B1 的输入诊断，以及 B4 的纯数值和 typed 生命周期资格；这些可以在明确契约下独立工作。不要先把所有七族同时换算法，否则失败时难以定位是输入、信用、数值还是采用造成。

**第二阶段再扩大分化和记忆。** 在可用闭环中比较向量教学、多时间尺度资格迹、分时回放和受控 renewal，每次只改变一个关键机制，先关掉机制验证它是否真的贡献收益。B5 的跨代切换必须早于高频 split／merge；B7 的资源计量必须早于“更多 cell 更智能”的结论。只有稳定地完成这些任务，才将学习器／课程生成本身作为 B8 的受评对象。

每个实验先冻结任务族、训练／开发／未来划分、随机化、最小有意义收益、保持容忍度、预算和失败计分。统计单位用独立 episode 或任务族，不把同一轨迹的数千 step、多个数值对照或重复执行当作独立样本。探索可快速迭代，确认使用未参与候选选择的数据；多个指标同时要求改善时，采用预先声明的联合标准，不能事后只挑获胜项。

具体接受规则可按四个维度组织：新任务收益的置信下界超过预先规定的最小改进，受保护任务损失不越过容忍度，总成本不超预算，恢复与来源约束全部满足。阈值需依据任务价值和观测方差预注册，不能在这里随意指定一个通用百分比。对更新器尤其要报告学习曲线或达到固定质量所需的交互量，而非只比较最后一次分数；所有被拒候选耗费的算力、数据和人工介入都计入。一次不显著或负结果应促使检查信用、表示和统计功效，而不是无限延长同一个实验直到偶然通过。

计算资源按用户要求优先经 HeptaRuntime 使用 Colab／Kaggle。整数界、反例、状态机和 ABI 检查用 CPU；真实 encoder／adapter／RL 训练才分配相应加速器。保存实际 job、runner、依赖、输入、stderr、执行终态、成本和结果原件；未知成本写 unknown，失败后用新冻结身份修复，不能覆盖失败或用运行时长代替研究进展。持续工作应由“假设—推导—反例—实现—实验—采用”的产出推进，而非固定时长空转或定时重复搜索。

当前最有价值的系统方向，是让已有原 owner 和多种具体 kernel 形成可检验的学习组织：每次分化有真实计算差别，每次更新有独立反馈，每次采用能在后继计算中看见，每次收益都承担完整成本。这条路径能够检验 Hepta 是否优于现有范式，也允许证据在不成立时及时改变架构选择。

## 固定源码与历史证据索引

除明确列出历史提交的实验及后继文档外，以下链接固定到本轮产品基线；本轮新增修改及测试以开头执行入口为准。

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-neuron/src/cell_kernel.rs
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-neuron/src/cell_role.rs
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-neuron/src/cell_role_journal_tests.rs
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-neuron/src/shared_encoder.rs
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-neuron/src/cell_head.rs
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-neuron/src/phase_belief_forecast.rs
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/research/hcsn/20270101_phase_type_stem/evidence/rust_phase_forecast_v1/README_ZH.md
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-cell-roles/src/memory_read.rs
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-bellman-operator/src/world_model.rs
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-intelligence/src/cell_circuit_route.rs
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-agentd/src/native_terminal_capture.rs
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-neuron/src/cell_journal_plasticity.rs
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-agentd/src/plasticity_cell_source.rs
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-agentd/src/plasticity_owner_evidence.rs
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-intelligence/src/plasticity_product.rs
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-agentd/src/shared_terminal_parameter_plasticity.rs
[S20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-agentd/src/shared_terminal_process_bootstrap.rs
[S21]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-neuron/src/cell_population.rs
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-neuron/src/cell_update.rs
[S23]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-neuron/src/weight_edit.rs
[S24]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/research/hcsn/20270101_phase_type_stem/README_ZH.md
[S25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/hcsn_foundation_20261227/RESULTS.md
[S26]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/hcsn_continuation_20261229_r2/INTEGRATION_ZH.md
[S27]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b63d56340a6d74e00c911b47ea61b2954d67c285/research/hcsn/20270101_phase_type_stem/HIA_OWNER_ADAPTER_REVIEW_ZH.md
[S29]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-agentd/src/shared_terminal_runtime_training_tests.rs
[S30]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-memory/src/production_writer.rs
[S31]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs
[S32]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-memory-retrieval/src/generation_bound.rs
[S33]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-memory-retrieval/src/engram.rs
[S34]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-memory-retrieval/src/fast_memory.rs
[S35]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-neuron/src/memory_model.rs
[S36]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079a89e8b0dc18b7b3ac67614453c6badc859322/codex-rs/hepta-neuron/src/multimodal_stem.rs
