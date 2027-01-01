# Hepta Cell／RSI 系统审计与下一阶段开发决策

日期：2027-01-01（America/New_York）。

**执行证据入口：**本轮修改、实际命令、运行设备、测试终态与发布状态统一见同目录 [README.md](README.md) 及其执行回执；全树结构清单见 [STRUCTURAL_INVENTORY.json](STRUCTURAL_INVENTORY.json)，基线差异见 [BASELINE_DELTA.json](BASELINE_DELTA.json)。本文负责解释当前能力、研究判断与闭合标准，不把计划、排队、历史实验或静态审查记为本轮执行。

## 一、三个核心问题的直接回答

**第一，Hepta 可以继续发展为以 cell 为基本计算单位的状态化学习系统，但当前证据尚未证明真正 RSI，也没有证明全面超越现有 agent。** 现有代码已经具备具体 kernel、持久状态、类型化角色、原 owner、来源绑定、可重放提交和受约束参数提案。它能够承载比提示词角色编排更细粒度的内部学习。决定成败的不是 cell 命名，而是输入是否保留任务信息、局部信用是否指向正确参数、改变后的参数是否真实被消费，以及收益能否持续出现在未见任务上。[执行契约][S1] [参数产品][S18]

需要把三个目标分开验收：改变状态或参数属于适应；多轮任务中同时保持旧能力并学习新能力属于持续学习；更新器、课程或结构搜索规则自身产生更好的后继学习过程，才开始检验递归自我改进。记系统为参数、图、记忆策略和更新器的组合 \((\theta,G,M,U)\)，仅证明 \(\theta'\) 优于 \(\theta\) 不足以证明 \(U'\) 优于 \(U\)。后者须在未参与选择的新任务序列上，以包含候选搜索和评价开销的总预算比较。

**第二，基本干细胞应选择统一契约下的多种具体计算内核。** 保留当前 **7 family、11 role、17 个合法绑定**；这是一套软件职责分类，不是生物细胞数量的复刻。下一步不需要先增加几十种生物名称，而需要让现有职责有各自可测的因果作用。Sparse、Temporal／TemporalV2、Program、PhaseBelief，以及外部记忆和模型端口可以共存；只有具备独立状态、更新规律、端口或评价需求的新机制，才值得增加内核或角色。[分类实现][S2]

**第三，framework 的基础层仍适用，应做有明确边界的演进，当前不支持推倒重写。** 原 journal、witness、scope、generation、frontier、artifact、独立评价和效果权限已经解决大量系统问题。需要补强的是异构内核组合、真实反馈协调、参数采用、跨代切换、多速率调度和端到端成本核算。重写这些底层会扩大未验证面积；在已有 owner 上贯通一个小闭环，比再造一套研究运行时更有价值。[共享运行时][S12] [Cell population][S21]

### 审计覆盖与版本边界

本轮初始产品源码基线为 `079a89e8b0dc18b7b3ac67614453c6badc859322`。到 `b63d56340a6d74e00c911b47ea61b2954d67c285` 的后继仅改变五份 Phase 文档；再到 `1ef4a55eee19780eb85b834518f5424c65b94bc8` 的 16 笔提交改变 152 个研究路径，两段均未改产品或构建。随后主线 `35557f98c778825b6b3ecf74f8550bf2b68fc919` 的三笔提交改变 48 个路径，包含八份 mixed 源码／测试：六份与本轮逐字一致，两份是固定测试表达和导入顺序差异。我们已核对 R6 的源、依赖与案例集合，并在 merge `4d4edaf51abe4276ed7170084b6fd6791e16177b` 中保留主线八份原字节。`35557f` 到 `c89c01b0ddc8184174589f893393fe78ecd78176` 的 33 笔提交仅新增 139 个 NDU 研究路径，无现有产品改动。详见 [初始差异](BASELINE_DELTA.json)、[后续差异](MAIN_POST_1EF_DELTA_REVIEW.json) 和 [R6 独立审查](MAIN_35557_INTEGRATION_REVIEW_ZH.md)。不同运行的平台、源身份和样本数分别保留。

后续主线已固定并同步到 `035ae9492fb1b07572fdaf046dcec64ab56023cb`，发布合并提交为 `888694faf9757320134dd456e501762b01d1dd91`。合并保留主线的 Phase 生产 HIA 接点、Cargo／Bazel 锁和并行研究成果；Codespell 采用主线原检查器及分拆清单，再保留本轮拒绝未知 review basis 的回归。独立比较的 217 个配置／文件绑定、812 条诊断和 16 个警告完全一致，55 项检查器测试与固定 Ruff 检查通过。该合并已经回读验证，PR 尚未合入 main；新的 17 路径产品候选另行验收。[合并原件](evidence/main_035_integration/PUBLISHED_READBACK.json)

随后固定 `57c7b86a` 的 34 个研究路径以 `e7ca29632a23839472d292055976a93738c73629` 合并并回读。其树与已成功的 Architecture base-merge job 完全相同；新提交的 required checks 仍按自己的运行记录判断。这一增量补充了错误门控、纯先验编辑后的联合后验迁移，以及原 gate／allocator 失败记录，未改变产品源和锁。再后的 main `ff52f085` 一次增量涉及 1,803 个提交和 1,088 个实际 Git 路径，已改变产品和锁；现以 `3e92ded377c71eb9626cdbd530b0ced05c495a7e` 同步到审计分支，保留全部主线内容和本轮 canary／研究。唯一双方修改的 Codespell 测试文件无冲突合并，60 项测试通过；以下 Rust 结果仍保留各自固定版本，不能视为新 main 的完整验证。[57c 合并与研究审查](evidence/main_57c_integration/README_ZH.md)

结构盘点覆盖初始基线全部 **54,104 个受跟踪 blob 路径**，登记抓取时 **6,480 个远端 head**；40 个模块、54 个 Cargo 绑定的目标路径全部可达，根 HIA 源文件 191 个，HCSN 有文件的子目录 204 个。检测到 3,187 组相同 blob、10,424 个额外重复路径，可能包含刻意保存的 fixture、冻结源和证据原件，不能仅凭重复统计删除。这里是全树结构覆盖；深度语义审查集中在 cell、learning、相关 owner 和关键 HIA／HCSN 路线，**没有逐文件或逐分支完成全部语义审计**。大量研究资料本身也说明，必须通过固定索引和真实消费者来判断成熟度，不能以文档数量衡量能力。

固定 ff52 的重新全树清点为 **55,333 个 blob 路径、40 个模块、54 个登记 Cargo 绑定**；声明根、证据路径、技术文档和模块依赖 ID 均可达。根 HIA 源为 192 个，HCSN 有文件子目录为 206 个，重新捕获远端 head 6,480 个。`CellKernelV1`、角色定义及角色 journal 测试相对 57c 的 Git blob 均未变化，因此七族分类继续成立。[最新结构与 Cell 增量](evidence/main_ff52_review/README_ZH.md)

最新产品资格固定主线 `a2c8f0d4873f0a0d3ed225624207756048bea23e`，已以合并提交 `161651088a0ee11796e1d777128c119862ca1950` 保留其全部内容。相对 ff52 的这次增量为 85 路径（18 修改、67 新增、0 删除）；由前一完整清单推得 55,400 个 blob，这是增量核算，不是声称又逐文件完成了一轮语义审查。HIA 角色矩阵六文件修复已发 `2b83b3c2e45cca8835f81e4e4788ac985c7ed937`；跨 owner 读取的条件引理、有限调度枚举和独立复核已发 `71dd97ca169cbf4315f7551af168a06861c2d644`。

v11 的实际测试输入为 **59 个产品候选／93 个安装路径**；权威测试源码清单 SHA-256 为 `bdbdbd2370e6886136e9bd92f6055f1f4c990d1d4ed200b3fa85f3e147b8eb0e`。继承的 INPUT／ENVIRONMENT 中 `candidate_paths:51`、旧 `3e92` 和旧 manifest 字段没有修改，但不能据此认定 v11 使用旧源码；安装回执、93 个冻结文件及新 tested manifest 已逐字交叉核对。五包执行 **2,091 项最终通过、37 项未执行、4 项首次 deadline 失败后原配置重试通过**。随后原 scoped `just fix` 与最终 `just fmt` 均退出 0；产品源仅删去三处测试／支持代码的冗余 clone，按仓库要求未在 final fix／fmt 后重跑测试。最终 59 文件清单为 `22509e3726c72be794ce7041b44dbdd87a9fd4496190cfc4ac244e47b7bab745`，必须区分测试源与最终源身份。

最终 59 文件已按 19 个依赖有序阶段发布到 `b30cb88bbd565e4e2dde58d08331a04b0d078ff1`，其中 58 个实际变更，另一文件原已一致；59 个 Git blob 远端回读全部符合清单，58 个修改内容也作了逐字比较。[v11 执行与发布回执](evidence/sequence_codec_gate_v11/README_ZH.md) 保存测试源／最终源、三处 lint 差异及完整阶段索引。PR #8939 仍未合入 main。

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
| **Prediction** | Tabular action-conditioned world model、TemporalV2、Program、PhaseBelief 有不同的真实状态机制。Phase 已有完整 F64 后验、明确物理时间和上述读出分化；固定后继主线已加入可显式选择的生产 HIA 数值分支。Gamma／Gaussian 等研究需各守自身资格。[S6] [S10] [S24] [S37] | 资格化固定 HIA archive 下的原 owner／journal／forecast 生命周期；再比较未知参数、变点和模型失配。参数或状态维数改变需验证后验语义迁移。分别评价下一观察 NLL、目标时刻隐态风险和实际决策收益。 |
| **Control** | NDU 的可行性、效用聚合与候选比较，native cell head 路由，durable circuit 都存在。部分 role qualification seam 与普通任务消费者仍需区分；一次 activation 不等于完整多速率组织调度。[S11] | 先闭合资源敏感 router：原生 head 求值、持久化 route、调用被选 child、回收实测结果／成本。HIA 处理确定 tie-break、margin、合法 mask 与成本单位；相同调用预算比较固定／随机／学习路由。 |
| **Action** | Cell 有 prepare／infer／decide／commit；原生产 outbox 有真实 effect 的 dispatch／reconcile；native terminal capture 会复核来源、原 Decision 和独立 Observer 证据。它们不是自动完成全部 Cell 动作信用绑定。[S14] [S30] | 固定一个可重复工具任务，将原操作、实际 effect、拒绝／未定／重试、最终观察对应起来。HIA 只做有界候选选择，不返回外部效果权限；同操作重放不得重复执行效果。 |
| **Verification** | role metric、证据结构、独立评价、proposal registry 和 canary 均有实现。结构正确不等于观察真实；本轮补上累计退化数不得倒退的运行时检查。[S18] | 冻结未来窗口、基线、误差／拒答规约，以错误结果和缺失来源检验拒绝能力。HIA 可下沉整数计数与阈值比较；独立性、事实来源和接受权限不由数值核代替。 |
| **Learning** | Sparse 历史资格迹可由原 Cell journal 提取，向量调节、参数组映射、有界候选、独立评价和锚定 registry 已有；shared terminal owner 可以复用这些资源提交参数提案。[S15] [S16] [S17] [S19] | 先实现一条真实反馈到原动作 NDU 的协调，复用已通过的获准 bias delta materialization／publication／selection／后继 worker 消费，再补齐真实反馈、完整下一代 Cell 与实际任务评价。HIA 对照 `eligibility×modulator`、组投影、截断和舍入；其他 kernel 必须提供自己的合法资格迹，不能冒用 Sparse checkpoint。 |

### 固定 ff52 已有消费者与组合的新进度

新主线已有 `CellCompositeHeadV1` 的完整动作向量组合，以及 `SelectedCellCompositeV1` 在真实 CURRENT、独立 selector、完整 V2 provenance 和实际时钟下的前后重验证消费。`HcsnPenReadoutPairV1` 在确认两个完整模型的 encoder 字节相同后共享一次编码；`PreparedNeuronTickV1` 公开原 owner-bound prepare/preview/commit，明确丢弃候选不能退还已经付出的模型成本。这些具体实现应继续复用，特别是参数消费者已超出离线 decoder 阶段。本轮对该增量做了固定源阅读，尚未把它们的旧测试重跑或转记为新通过。[源码身份与职责审查](evidence/main_ff52_review/README_ZH.md)

### 历史成果应如何影响现在的选择

已知四相生成律的三传感器研究保存了两批共 **12,000 个独立 episode**；同一轨迹的 Python／HIA 重放不增加任务样本。它证明了限定生成律下相位年龄和连续时间的用途，候选与精确四相 Bayes 基准一致。后来的两传感器、17 F32 Rust／完整 HIA profile 是另一个合同，不能直接继承旧任务分数。[历史 Phase 面板][S24]

历史负结果同样重要：自然字节直接读出 NLL 约 4.752–4.770，同池 bigram 为 2.377333；另一些约 0.1B／0.5B／1B 的解析场，比紧凑 1,438 参数核更慢或更差。这些是固定源保存的旧结果，本轮没有重跑。它们要求先解决表示、信息保留和因果读出，再扩大参数；不能从“真实写入了大量 F32”推出学习了相应规模的知识。[自然字节记录][S26] [扩参记录][S25]

### 后继主线对 Prediction／Control 的补充

固定 `035ae949` 的并行研究进一步把预测用途落实为受成本约束的动作选择。有限、被动隐状态模型中的 Bellman reference 已保存 commit、abstain、wait、observe 四类决策，在小型完整树上给出精确值：两步例的 wait→observe 为 `139/200`，立即 observe 为 `13/20`。三次观察例的自适应策略净值为 `637/800`，始终观察三次为 `627/800`。原研究有 15 项 Fraction 检查；这些数值是本轮读取的固定主线成果，本轮没有把它们重记为新执行。下一实现应提供只读查询接口，在同一原后验上评估未来计算的价值，保留实际状态与消费游标。[原理论与 HIA 计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/035ae9492fb1b07572fdaf046dcec64ab56023cb/research/cell_system_review_20261231/pred_control_reference_r1/THEORY_AND_HIA_PLAN_ZH.md)

同一主线的 horizon reprojection 研究使用**完整历史**重建连续参数后验，保存 T64→T66／T128 的精确参照和 T129 拒绝；它既没有重置原 HIA 游标，也没有把有限 T64 原生资格扩张为无限运行。13 项原检查与 255 条短历史属于已有结果。本轮新增的后验迁移推导处理的是另一义务：模型生成律或观测律改变后，什么条件允许旧充分状态合法转为新状态。两者应组合为“保留历史时重放；有相容映射时迁移；否则显式未来初始化”的选择规则。[原迁移研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/035ae9492fb1b07572fdaf046dcec64ab56023cb/research/cell_system_review_20261231/pred_horizon_reprojection_r0/THEORY_AND_MIGRATION_ZH.md)

Gaussian/F64 的主线科学 R2 已保存 1,524 个有理数比较和完整位模式；其生产单入口仍有独立的 ABI、allocator、源绑定和 owner 隔离义务。当前应先在固定生成模型上闭合数值—owner—控制收益，再比较模型失配和学习规则，避免将研究数值正确直接记作真实任务采用。[固定当前状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/035ae9492fb1b07572fdaf046dcec64ab56023cb/research/cell_system_review_20261231/CURRENT_CELL_SYSTEM_STATUS_ZH.md)

固定 `57c7b86a` 又把编辑分为先验、动力学、读出和坐标变化。纯先验变化在支持与证据条件满足时可以重权完整联合后验并保留游标；改变动力学一般需要原历史重建或经证明的状态映射。错误门控参考还展示了均值翻转和逆概率加权方差放大的具体反例。这两项使下一步 Plasticity 的实现合同更明确：参数编辑同时携带状态语义与采样规则，收益评价统计实际更新、被拒候选和失败搜索的成本。[固定研究与原失败](evidence/main_57c_integration/README_ZH.md)

## 四、参数提案到后继 worker 的功能链路与任务学习闭环

### 路线 A：terminal 结果驱动的训练、发布与消费

原 `shared_terminal_runtime.rs` 已提供 TrainBound、TrainSupportedBound、Publish、Load、Predict。source binding 将 authenticated Decision 与当前 Memory Replay source 对应，要求完整记录集合及原 Generator 身份；native terminal capture 校验独立 Observer 结果。训练测试确实通过原 owner 写 artifact、加载后预测，并验证源撤销后的失效；测试使用构造的数据和身份，所以证明的是功能路径，不是部署收益。[共享 owner][S12] [来源关系][S13] [训练测试][S29]

因此不能再写“项目没有真实训练／发布 owner”或“模型从不被实际消费”。这条路线的剩余任务是让普通任务协调器连续供应经过认证的真实样本，在未见任务中验证收益。本轮 v11 新增了原生 parameter proposal 到实际后继 worker 的正向组合；普通任务自动生产样本和跨代 Cell 提交仍需单独接通。

### 路线 B：原 Cell 动作资格迹驱动的参数提案

`witnessed_plasticity_action` 从历史提交取得**原动作** eligibility、目标、有效 weights identity 和 generation；后来 Cell 前进时，原资格迹保持不变，当前 journal head 单独重新验证。`new_with_cell_history` 已接入非测试 bootstrap，不能称为仅有测试的接口。NDU projection 则需要预先绑定该动作 subject；resolver 保留原 subject、modulator 和参数基线。[历史资格迹][S15] [Cell source][S16] [证据 owner][S17] [真实 bootstrap][S31]

共享运行时已有 `ProposeParameter` 分支和原 writer transaction，能复用当前 artifact、ledger、witness 与 verifier。产品层生成完整有界候选并保存独立评价和 anchor，明确不授予选择、安装、训练或激活权。早期 shared 参数测试主要覆盖路由和拒绝；本轮已补充原 owner 的正向 UpdateCandidates、精确 materialization、独立 publication／selection 和后继 worker 消费。[参数宿主][S19] [产品权限][S18]

目前审读范围内的具体缺边有三组：第一，未找到普通任务中的独立 Outcome／Credit 自动生成与原 Cell action subject 对齐的 NDU projection；测试里构造的 modulation 不能替代它。第二，普通 shared-terminal descriptor compose 尚未自动装配 opt-in 参数资源，也没有证明普通任务自动发出有效参数请求；固定 per-action resolver 不能自行滚动到后续动作。第三，原 `PlasticityCandidateOwner::materialize` 的 payload 存储之外，本轮专用 bias adapter 已解释原 `parameter_deltas`、从完整真实 head 重算参数 norm，并把精确已评价字节经独立发布和选择送入下一次获准 worker。它只支持明确映射的一个 bias 坐标；普通任务的自动协调、下一代完整 Cell 定义与新 commit 尚未因此完成。`CellUpdatePortV1` 继续作为提案接口。[bootstrap][S20] [候选端口][S22]

### 本轮已经执行的正向采用组合

`native_materialized_update_is_published_selected_and_consumed_by_next_authorized_worker` 使用原签名 Decision／Outcome、NDU resolver、原 V3 generator、独立评价和 anchor，生成并保存精确已评价的 bias 字节。实际 ArtifactOwner 发布 generation 2，独立 selector 使用自己的密钥选择；后继 worker 经原 FinalUse 和两份 WAL 计算原始 Q24 score **0→2**。冷重开恢复原 receipt，没有再次执行数学计算。整个测试在 v11 中退出成功，耗时 7.677 秒。

这关闭了“已评价参数是否真正进入后继获准 worker”的具体功能缺口。输入仍为固定 128 行合成资格数据，不能把分数变化解释为真实任务效用增益；新代 Cell 定义、普通任务 producer、独立信用自动生成和原 issuer 的实际部署仍按各自合同验收。无变化、错 generation、缺 body、损坏文件和撤销／时间检查也保留各自原件。

### 下一条最小完整闭环

选择**一个 Sparse Cell、一个有界任务、一次参数组编辑**。保存原 commit query；独立 Observer 产生真实结果，NDU projection 精确绑定该动作；通过原 shared writer 获得有效 proposal 和独立 anchor；专用 adopter 读取获准候选及不可变基线，按固定参数映射产生新 payload，交现有 artifact／选择 owner。宿主用新完整定义表打开下一代 run，实际 inference request 与新 commit 共同证明新权重被消费，同时保留旧版对照、撤销和回退记录。

协调器应在 owner 外按阶段推进，避免持有 journal mutex 等待异步推理或提案回复。既有 run 继续绑定原定义，不能在旧 journal 身份下静默换权；新代应明确绑定基线、参数映射、采用决定和时钟。一次闭环只关闭对应功能接线；之后仍须验证因果学习、多轮保持和更新器改进。

materializer 的必要合同是“哪个基线的哪些坐标，以何种单位和舍入发生了多少变化”。必须检查坐标映射、完整参数长度、允许 mask、信赖域与基础版本，保留无变化候选作为对照；零 delta 或相同实际字节不能计作新能力。正向验收还应挑选能观察该参数影响的输入，既比较新旧输出，也检查下一个真实请求绑定的参数身份，避免只证明 registry 多了一条记录。反向验收应在源撤销、错误 generation、缺失 anchor 时停止采用，并证明原运行状态可继续恢复。

## 五、HIA 与数学工作应怎样推进

HIA 的价值是让关键数值行为、布局、资源和执行身份可审查，并在真实宿主链上减少成本。它不会自动生成正确反馈，也不会把来源摘要变成事实真实性。每一候选应分别给出数学条件、独立 reference／反例、真实 native 执行、原 owner 消费及任务收益；适用的 `core_admission`、`behavior_equivalence`、`encoding_check`、`lowering_refinement` 各自记账，unsupported／unknown 不能写成通过。

固定后继 main `fa4b030e0c4b46272140bdfe12559604f1ac183c` 已增加真实生产接点：启用 `hia-native` 并使用 `parse_numeric_hia` 后，原 `CellKernelV1::step` 经安全 FFI 调用完整 HIA 数值核，输入 200 字节、输出 72 字节，计算 posterior、evidence 与 forecast。静态 archive 的身份进入配置、checkpoint、clone 和 forecast；默认配置仍选择 Rust，native 失败直接拒绝。因而“Phase 没有生产调用路径”这项源码缺口已关闭。本轮已对固定 fa4 源码及原始静态产物执行原 `phase_native_*`／`phase_hia_*`：5 项全部通过，含原 owner journal、去重、后端拒绝与 clone／forecast；179 个实际 native 输入的 1,611 个输出与同次 Rust 逐位一致，独立 oracle 最大误差为 `61/2^53`。原包装作业因把 nextest 生成的 JUnit 当成源码而 exit 1，独立只读采集和 root 核对通过，未重跑 Rust。完整终态、原件与范围见 [Phase 原生 owner 资格](evidence/phase_owner_native/README_ZH.md)。历史样例重放不增加科学任务样本；恢复范围为同进程重新打开。此前只针对研究 `.so` 的接入建议已被这一主线增量推进。[生产配置与调用][S37] [原生桥][S38]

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

## 六、十九篇原始研究：可以借鉴什么，如何证伪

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
| Cosentino，*PLATE: Plasticity-Tunable Efficient Adapters for Geometry-Aware Continual Learning*，ICML 2026。[正式论文集](https://proceedings.mlr.press/v306/cosentino26a.html) | 从预训练权重构造并固定 B、Q，仅训练低秩更新 `ΔW=B A Qᵀ` 中的 A，研究无旧任务数据时的可塑性／保持权衡。 | 与当前 row-QR、直接编辑及普通 adapter 比较相同候选和计算预算；检查受保护方向上的漂移，不把该方法写成完全无需训练。 |
| Zhao 等，*Large Language Model Agents Are Not Always Faithful Self-Evolvers*，ICML 2026。[正式论文集](https://proceedings.mlr.press/v306/zhao26aw.html) | 通过干预原始和压缩经验检查决策的因果依赖；在所测框架中，压缩经验常被忽略或误解。 | 对真实 memory／learning 链做保留、删除、置乱、错误压缩和 no-update 对照；确认新内容被消费并产生收益，固定外部模型与总调用预算。 |
| Onasch 等，*Assembly-based computations through contextual dendritic gating of plasticity*，Neuron，在线 2026-08-21。[DOI](https://doi.org/10.1016/j.neuron.2026.07.028) | 计算模型用树突非线性与上下文去抑制调节可塑性，研究重叠 assemblies 的保持及跨区关联。 | 在相同权重与更新预算下，比较全局开关、按 cell 门控、按参数组门控；交错上下文时测保持、迁移、错误门控和切换延迟。 |
| Zhu 等，*Synaptic plasticity of prefrontal long-range inhibition regulates cognitive flexibility*，Neuron，在线 2026-05-12、卷期 2026-10-07。[DOI](https://doi.org/10.1016/j.neuron.2026.04.028) | 动物实验将胼胝体长程 PV 抑制的可塑性与规则切换联系起来，干预提供特定任务中的因果证据。 | 将抑制理解为受预算的竞争／保持机制是假设：比较固定竞争、状态相关门控与学习门控，检查固执旧策略和错误切换率。 |
| Perks 等，*Connectome analysis of a cerebellum-like circuit for sensory prediction*，Nature，2026-09-02。[DOI](https://doi.org/10.1038/s41586-026-10690-6) | 电鱼小脑样回路的连接分析支持抑制／去抑制参与多阶段预测与信用处理。 | Prediction 分开表示外源变化与自行动作导致的输入；同历史、动作和计算预算比较单层残差、分层残差、残差置乱，防止自身动作回声变成虚假新证据。 |
| De Haan 等，*Continual Learning through Control Minimization*，ICML 2026。[正式论文集](https://proceedings.mlr.press/v306/de-haan26a.html) | 正式摘要研究活动层的学习／保持控制及平衡状态更新，可隐式反映先前任务曲率。 | 比较有限步迭代、收敛残差与保持，计入达到平衡的全部步数；适配当前 Q24／HIA 前先界定近似误差和终止条件。 |
| Pache、van Rossum，*Mistake Gating Leads to Energy and Memory Efficient Continual Learning*，Neural Computation，在线 2026-11-05。[DOI](https://doi.org/10.1162/NECO.a.1602) | 出版作者摘要报告所测设置中更新次数减少 50–80%；这里据公开摘要，不把更新数直接等同系统总能耗。 | 对每一种错误门控记录选择概率、更新方向偏差和方差；加入固定 57c 参考的均值翻转／IPW 方差例。最终比较含 encoder、采样、验证、重试与恢复的净收益和能耗。 |

对这些机制的正确利用方式是提出可失败的假设。例如，若向量教学置乱后收益不变，就应检查是否真正使用信用信息；若新旧分时回放仅因多用数据获益，便没有证明时序机制；若相似性连接只复制专家，则应增加互补性或放弃该规则。允许负结果改变路线，才能让仿生成为研究方法。

## 七、八项具体阻塞与闭合标准

这里定义的是当前目标下八类可交付义务，不声称它们穷尽未来所有研究问题。每项只在声明模型、任务、平台和预算内关闭，未知结果不会因别的测试通过而转为成功。

| 编号 | 已有基础与尚缺工作 | 必须出现的闭合证据 |
|---|---|---|
| **B1：真实输入到 Cell 的信息链** | 4096 encoder／head 已配套，缺选定真实输入域上的信息充分性与任务收益。 | 固定原始输入、预处理和 encoder 身份；真实调用与消费；同预算紧凑／无共享／adapter 对照，OOD 与拒答报告；不能只喂人工已识别状态。 |
| **B2：独立反馈到原动作信用** | 历史 eligibility、独立 terminal capture 和 NDU resolver 已有，缺普通任务的自动因果协调。 | 独立 Outcome 绑定原 action subject，迟到反馈仍取原迹；错 subject／错代／重复／撤销拒绝；NDU 实测调节量进入原 proposal，反馈置乱对照失效。 |
| **B3：参数提案到后继实际消费** | v11 已通过原 UpdateCandidates→完整 head norm→精确 bias payload→实际 ArtifactOwner 发布→独立 selector→下一次获准 worker 的正向组合，并验证冷恢复；原始 Q24 score 为 0→2。合成资格输入的功能链路已打通，普通任务协调和下一代 Cell commit 继续开放。 | 将同一路径接入真实输入与独立 Outcome；新完整 Cell 定义、generation 和 commit 实际消费新 digest；等待期间撤销／CURRENT 替换／时钟边界拒绝；旧版对照与全成本下未见任务收益。 |
| **B4：异构 kernel 与 HIA 原 owner 资格** | 本轮 mixed 加入 Program／Phase；固定 main 已建立 Phase 生产 owner→HIA 的可选调用及后端身份绑定；固定 fa4 的 5 项 owner/journal native 测试已通过，含 179 个原 ABI 输入。新 Cargo.lock、其他内核和部署平台分别验收。 | 正确 typed 解包，错核不写状态，non-Sparse 信用拒绝；实际 HIA ABI／native 调用；原事件时间和 deadline 恢复；后端身份、当前编译器及独立数值对照全部绑定。 |
| **B5：分化后的合法状态与切换** | forecast horizon 分化已实现；任意动力／权重变化、父代退出和路由切换不能继承该资格。 | 明确区分历史重放、已证迁移、未来分段模型；真实父／子状态和在途消息 cut；epoch／fence／回退；新 horizon 或模型的校准，错映射拒绝。 |
| **B6：记忆保持与长期可塑性** | 召回、快记忆、回放候选机制存在，未形成统一长期收益证据。 | 来源撤回、冲突、精确事实、冷恢复均正确；顺序任务中旧能力非劣且新任务学习速度不衰退；相同 replay／重置／写入预算的消融。 |
| **B7：组织调度与实际规模成本** | 原 circuit、route、队列和成本端口可复用，单个 `CellPopulationRunV1` 的 cohort 上限为 1024；缺目标负载下多速率组合的整体资格。[S21] | 固定 arrival／top-k 下先按 64、256、1024 实例测实际吞吐、p95／p99、队列年龄、内存、WAL、恢复和通信。4096 实例须先定义合法的多 population／cohort 组合、跨组调度及总预算，再做系统测量；不能突破单 owner 上限。丢失／超龄／取消有明确定义，收益计入全部调用成本。 |
| **B8：多代学习器改进** | 参数编辑、局部理论和候选评价是基础，尚无通用 RSI 证明。 | 多代 \(U\to U'\) 的固定协议；全新任务族、独立评价和保持门；固定更新器、人工／随机搜索及强 agent 同预算对照；完整失败和搜索成本；收益必须来自后继学习效率。 |

本轮 canary 计数修复关闭了“已承认的累计退化可被后来报告抹掉”的具体缺陷，不能证明观察器没有漏报；mixed 修改关闭的是异构执行容器的一段能力缺口，不能替代 B4 的 HIA／部署资格。把小缺陷真实关掉、保留大义务，才能避免用一个通过数字宣称原目标全部完成。

## 八、开发顺序与研究运行方式

**第一阶段优先 B2 与 B3 的普通任务接入。** 在已经通过的原生发布／选择／后继 worker 路径上，由协调器连接真实独立反馈、原 Cell 历史和共享 writer，补齐下一代完整定义及实际 commit。并行推进 B1 的输入诊断，以及 B4 的纯数值和 typed 生命周期资格；这些可以在明确契约下独立工作。不要先把所有七族同时换算法，否则失败时难以定位是输入、信用、数值还是采用造成。

**第二阶段再扩大分化和记忆。** 在可用闭环中比较向量教学、多时间尺度资格迹、分时回放和受控 renewal，每次只改变一个关键机制，先关掉机制验证它是否真的贡献收益。B5 的跨代切换必须早于高频 split／merge；B7 的资源计量必须早于“更多 cell 更智能”的结论。只有稳定地完成这些任务，才将学习器／课程生成本身作为 B8 的受评对象。

每个实验先冻结任务族、训练／开发／未来划分、随机化、最小有意义收益、保持容忍度、预算和失败计分。统计单位用独立 episode 或任务族，不把同一轨迹的数千 step、多个数值对照或重复执行当作独立样本。探索可快速迭代，确认使用未参与候选选择的数据；多个指标同时要求改善时，采用预先声明的联合标准，不能事后只挑获胜项。

具体接受规则可按四个维度组织：新任务收益的置信下界超过预先规定的最小改进，受保护任务损失不越过容忍度，总成本不超预算，恢复与来源约束全部满足。阈值需依据任务价值和观测方差预注册，不能在这里随意指定一个通用百分比。对更新器尤其要报告学习曲线或达到固定质量所需的交互量，而非只比较最后一次分数；所有被拒候选耗费的算力、数据和人工介入都计入。一次不显著或负结果应促使检查信用、表示和统计功效，而不是无限延长同一个实验直到偶然通过。

计算资源按用户要求优先经 HeptaRuntime 使用 Colab／Kaggle。整数界、反例、状态机和 ABI 检查用 CPU；真实 encoder／adapter／RL 训练才分配相应加速器。保存实际 job、runner、依赖、输入、stderr、执行终态、成本和结果原件；未知成本写 unknown，失败后用新冻结身份修复，不能覆盖失败或用运行时长代替研究进展。持续工作应由“假设—推导—反例—实现—实验—采用”的产出推进，而非固定时长空转或定时重复搜索。

当前最有价值的系统方向，是让已有原 owner 和多种具体 kernel 形成可检验的学习组织：每次分化有真实计算差别，每次更新有独立反馈，每次采用能在后继计算中看见，每次收益都承担完整成本。这条路径能够检验 Hepta 是否优于现有范式，也允许证据在不成立时及时改变架构选择。

## 九、本轮继续推进的接口、数值执行与证明

**代码候选。** 新增 17 个产品源码／测试路径，连同 mixed／canary 的 10 个固定路径及 14 个基线格式修复，构成 41 文件固定测试组合。第一部分定义 V3 head 原 digest 前像的显式 canonical 编码和有界文件读取，保持旧 JSON 路径的原身份；第二部分只改变一个精确可表示的 bias，完整复制其余 binding 与四组投影，并从真实 head 计算 norm；第三部分在原 product／agentd owner 上增加独立 anchor 的 exact proposal 读取，拒绝未确认的完整 registry 后缀。仓库的默认依赖方向保持 worker-host→agentd→intelligence，不引入反向常规依赖。

**提案到字节的新适配器。** 在前述 17 路径基础上，新增三份实现／integration 文件和两处最小模块导出，合计 22 个独立产品路径。适配器先对原完整提案和集合限界，再精确绑定原 candidate ID、完整 V2／V1 manifest、generation 与实际 baseline bytes；只接受固定 cell 的唯一 bias 坐标，并从完整 head 重算 norm。NoChange 原样保留身份。新增 11 项 integration tests 已在固定 v7 源上全部通过，包含原 V3 generator 到字节的组合；它们不属于 v5／v6。v7 另加入五路径固定 Prompt 准备修复，共 27 个候选路径，四包 1,633 项中 1,632 通过，一项原冷恢复组合在原 60 秒上限超时，另 8 项未执行；该历史门禁失败保持不变，后继完整通过结果见 v11 回执。真实 owner admission 留存、CURRENT 读取和独立采用继续分别接通。[数值与生成器合同](B3_GENERATOR_LATTICE_CONTRACT_ZH.md)

**执行状态。** 固定 buildifier 8.5.1、Ruff 0.15.13 和锁定 Cargo 依赖已补齐并核验；离线 metadata 成功，原 Cargo.lock 未改变。补回固定源中的 `docs/modules/MODULES.json` 后，41 文件组合的 desktop gate v5 完成格式检查、实际编译及四 crate 测试：运行 1,618 项，1,597 通过、21 失败，另 8 跳过。失败分为两类：9 项缺实际同源 `codex` CLI；12 项 canonical generation 夹具缺真实资格输入及 SHA，其中须绑定生产程序、runtime root、tokenizer 资产和观察身份。随后使用 `079a` 原 Git 对象加 `888694f` 的完整非研究增量和 17 个产品候选，共 131 个覆盖路径，另补原始根 Cargo 配置及 MODULES 文件，固定 133 路径的新 CLI 已真实构建成功。生成夹具由原 factory 生成并经过真实生产程序检查。gate v6 实际运行同一四 crate 组合：1,618 项中 1,606 通过、12 失败；9 项 CLI 前置失败已消除，剩余失败集中于 canonical generation 及其恢复流程，原错误为 9 项 agentd control 读取超时、3 项空响应帧；后续单用例及原重试的阶段诊断将耗时定位到资格测试 factory：它在当前两秒窗口里注册真实 tokenizer 并建设固定 Prompt 因子；prepare 约 0.55 秒、Prompt helper 约 1.45／1.76 秒，当前控制层准时截止，provider 仍在独立 blocking 线程运行。后继 v7 已拆出固定资产准备，保留当前 Objective 编译、真实计数、完整物理检查与原两秒约束；新增十五项均通过，十二项旧失败已有十一项通过。该历史阶段没有为消除失败而删去用例，且当时尚未进入需要成功测试后执行的 fix／最终 fmt。它的失败原件、真实 CLI 身份、逐项结果与 source 快照分别保留；后继 v11 的通过与 fix／最终 fmt 属于新的固定源码资格。

**正向 provider 已取得的结果。** 独立解析 gate v5 的原始 JUnit，确认新增 canonical 5 项、bias 7 项、provider 1 项、agentd anchor 4 项和 intelligence reader 2 项，共 19 项全部通过，均无重试。provider 用例实际从原 Q24 head 经精确 Q32 bias 编辑、canonical 文件和原 provider／FinalUse／两个持久日志，使 score 从 10,485,760 变成 10,551,296，并验证冷恢复后的完整 receipt 一致。该用例的真实完整基线 norm 为 `4*2^64`，候选相对 norm 为 `1/512`，低于当前 global 2500 ppm。这个有意可观察的数值变化只验参数消费，不能自动解释为任务收益，更不等于已完成 proposal admission／publication／selection／新 Cell run 的全部采用链。

**精确舍入证明。** [完整推导及原件](evidence/sequence_bias_math/README.md) 给出最终最近偶数舍入与逐行裁剪下的 bias 变化规律。存在合法反例：相同加 1 的参数步，输出变化分别为 2 与 0。无裁剪且总和 `T=nq+r` 时，平局 `2r=n` 产生奇偶修正；非平局时才直接平移。Q32→Q24 恰好可表示当且仅当 raw delta 被 256 整除；实际完整 Q24 raw 参数平方和 N（Q48 单位，原 Q64 norm 为 `256²N`）对应 `160000*delta_q24^2<=N` 的单层全局界。10 个 score 与 8 个 norm／表示边界的精确有理数结果已实际取得；可移植重放与原结果逐项相同，不增加独立样本。

**生成格点推导。** 原 V3 的多次 toward-zero Q32 乘法不保证 delta 能被 256 整除；已构造半 scale 产生 raw 128 的合法原候选反例。对整数 Q24 资格迹、三值 modulator、单位 rate／scale 和格点 clamp，原 generator 精确产生可物化候选；完整 norm 的原 Q64 单位与 Q48 参数平方和明确区分。独立整数执行已通过 24,612 个比较及 30 组边界，不据此宣称原 Rust generator 已执行或效用增加。

**当前门禁与 native admission 接口。** [gate v7](evidence/sequence_codec_gate_v7/README_ZH.md) 保留原两秒请求、四线程和所有原场景，十二项旧失败已有十一项通过；新增十五项全部通过，原组合的最后一项已在后继 v8 拆为四个独立案例，默认 Phase A 路径四项通过；该聚焦 v8 命令另有 785 项未执行，原日志未给出逐项名称和原因，不能记为完整四包通过。旧四场景共同 60 秒总预算未保留，原 nextest 每个测试 60 秒配置与两秒请求窗保留。[v8 实际范围](evidence/sequence_codec_gate_v8/README_ZH.md)。源码核对另发现 canonical output-history producer 在 888／ff52 的固定 rollback build 默认关闭，所以这组默认恢复测试实际只资格化 Phase A 的 capture 拒绝、MissingIntent 和 Ledger 不追加 Outcome；历史故障分支尚未执行。固定 ff52 的后续独立候选保留原完整验证、原 append 和独立 anchor，仅成功提交后在有界缓存中保存原签名 context；读取重新检查 CURRENT、ledger/witness、当前 verifier、owner receipts 和实际时间。四条新增 native owner 资格代码覆盖有效 NoChange 提案读回、到期、撤销和 CURRENT successor；新增真实 UpdateCandidates 组合由原签名 Decision／Outcome、dataset freeze、原 NDU resolver、原 V3 generator、冻结 holdout 与独立 Evaluator，走原 append／anchor，再读回 context 并物化精确已评价字节。该组合使用 128 条固定合成行，只检验边界与参数消费，不把声明的 cluster 当成生产统计独立性。后继四 crate gate v9 R4 已执行 1,766 项并全部通过，另 36 项未执行，没有重试；包含新增实际发布／选择／后继 worker 的 v11 五 crate gate 已执行 2,091 项并最终全部通过，另 37 项未执行，四项原 deadline 场景经 Nextest 原配置第二次尝试通过。该 API 提供只读准备，publication、selection 和推理继续使用原边界。

**更新器比较证明。** [RSI_UPDATER_EVALUATION_PROTOCOL.md](RSI_UPDATER_EVALUATION_PROTOCOL.md) 把 U→U' 的比较落实为完整学习过程、真实费用和新评价批次。给定明确有界分数、条件独立的新批次和预定样本数，分配 `delta_g=delta/[g(g+1)]` 可同时控制无限轮自适应候选的误接受概率。这个经典浓缩界的条件化应用不证明现存 Hepta 已有 RSI 收益；它定义接下来必须真正运行的实验合同，并指出同一有界目标不可能无限获得固定正幅度改进。

**后验迁移证明。** [PHASE_POSTERIOR_MIGRATION_ZH.md](PHASE_POSTERIOR_MIGRATION_ZH.md) 明确新旧生成元、观测 likelihood、初态与矩形概率映射的相容条件，给出逐步 L1 误差界、事件到达／存活信息的扩展，并证明旧数值后验与时钟通常不足以恢复改变观测律后的新后验。标准库精确有理数程序实际检查 1,554 个精确过滤前缀（深度四的完整历史 1,296 条）、258 个扰动前缀，以及像空间不等于强聚合、归一化系数二不可删除、稀有证据放大误差的反例；全部通过。扰动例最大实际误差为 `641738/16930425`，递推界可达到 2，不能据此主张长期收缩。源码 SHA 为 `9c7fdd35e9447bdf4558a6812060a9f69916c05c8e9f0ec8a959dcdb68737a2e`；这是代数与有限递推验证，新增独立任务 episode、owner 调用及 native 调用均为零。[实际结果](evidence/phase_migration/RESULT.json)

**bias 的实际 HIA 执行。** [完整公开记录](evidence/sequence_bias_native/README_ZH.md) 保存 421 个唯一输入对，包含 16 个合法编辑、405 个正常拒绝 sentinel，并覆盖模 256 的全部 255 个非零余数。同一候选与 baseline 各执行 421 次 native，VM、native 与独立整数 reference 一致；根任务独立复核全部十进制返回列。严格证明 profile 对 `int.shr.checked` 的 lowering 仍为 unsupported，严格 evaluate 因缺失必需主张拒绝。另建的数值资格上下文显式只要求 core／encoding，同一 Core 和 ELF 获得数值结果。两上下文分别保存，candidate 仍为 unchanged、adopted=false；本轮没有从这些调用推断优化收益或完整参数采用。

**严格 HIA bias 新接口。** [V4b 完整记录](evidence/sequence_bias_strict_v4b/README_ZH.md) 以三个 u64 参数 `bias_q(bias, delta, quotient)` 保留不可信 host 商。HIA 同时检查 `q<=2L` 与 `(q*256) mod 2^64=abs(D)`；前者保证乘积不溢出，从而后者是普通整数精确等式，并拒绝 `q+2^56` 的模乘法别名。实际 34 ops 位于原 64 ops／16 blocks profile 内，原 core admission、encoding 和 lowering refinement 三项均 proved。485 个唯一三元组实际产生 970 次 native 与 970 次 VM 返回，其中 16 个接受更新、469 个拒绝 sentinel；根任务从完整原件以独立无界整数公式复核全部 1,940 值、861 archive 成员及公开转换映射，全部一致。baseline 和 candidate 是同一 ELF，unchanged、未采用，不能解释为性能收益。该新受检 ABI 解决严格标量数值资格；旧双输入 shift／division ABI 与生产 materializer 集成继续保持未闭合。此前 V1／V2 unsupported、V3 216 ops 超限、长名 workload intake 拒绝均保留。

**依赖与消费者验证。** 固定主线已经升级 zbus；本轮接纳其原始 Cargo／Bazel 锁，并在独立 Linux 源组合上实际通过 `cargo deny`、原 Bazel 锁检查、15 项 secrets 和 156 项 login 测试。根任务重新核对主线两锁摘要及 98 个直接消费者／vendor 文件的 Git 身份，完整旧、新运行原件的 113 个负载均校验通过。该结果关闭这一依赖升级的选定验证项，最终整合源仍由自己的 CI 和 gate 验收。[实际结果](evidence/main_zbus_validation/README_ZH.md)

**CI 状态。** 两条历史路径绑定已修复；随后对实际扫描新增的 680 条诊断／13 个编码警告逐项核对原上下文、固定字节和 payload，扩展固定基线清单。提交 `3c68733` 包含三个检查器／清单文件及 14 个纯格式文件，17 个远端 blob 已逐字回读。GitHub blocking-ci `53146108128` 的 Codespell job `164574737839` 实际成功：30 项检查器测试、历史 224 条诊断，以及当前 201 个路径上的 812 条诊断／16 个警告全部匹配，没有放行额外诊断。实际 checkout 是 PR merge `259c52d79440a317d9aefe594c55f91cd0dbf121`，与单独 head 的源身份分别记录。原配置、字典、版本、扫描范围及精确行规则保持原约束；其中两份截断 payload 只核到保存片段，未声明完整容器恢复。此单项成功不代表全部 required checks 成功，也未合入 main。详见 [CI 证据](evidence/codespell_path_repair/README.md) 与 [发布记录](PUBLICATION.json)。

R6 的 516 项与本轮旧源 Linux 的 518 项不能相加：前者全部包含在后者中，差异为两个 Linux 文件锁案例。Prediction trace R2 的 450 项为编解码／容量检查，零科学模型调用；25,496,920 bytes 的容量结论不修复 R0 科学失败。保留这些边界，才能把真实功能推进和未闭合的端到端收益分清。

### v11 完整执行与读取时序

原 `just test --locked` 覆盖 hepta-infer-worker-host、hepta-agentd、hepta-intelligence、hepta-neuron、hepta-learning-artifacts 五个 crate，保留四线程和原成功输出／重试设置。实际构建配套 CLI 31.359 秒、测试 794.885 秒；JUnit SHA-256 为 `ff909968a743b8d29053ea96f2f43a43b33fe98ec978fcb346accf60201f5255`。四次首次失败原件和第二次通过记录均保留，当前证据没有单独识别其根因，不能只凭同时有归档任务就归咎于压缩。

原 scoped fix 用时 384.177 秒，最终 fmt 用时 18.217 秒，均退出 0。final 与 tested 的 1,499-byte 差异仅为三处冗余 clone，SHA-256 `d6e9d5f914c8a84e598efbe3f403617b6b9d014ef160343e3832ad7ed7d05790`；两处无关文件的自动 lint 修改已恢复并保留修改原件。最终源不能冒充逐字相同的 tested 源。

Artifact reader 的实际修复在每次 CURRENT 磁盘读取后重新采样时钟，再按原 signer、withdrawal 和时序合同判断；最后一次 I/O 后到期和时钟回退均纳入原回归。包容到期边界保持原 `now > expires_at`。进一步的 [共同快照条件引理与反例](evidence/current_read_semantics/CURRENT_READ_AND_ADOPTION_SEMANTICS_ZH.md) 给出 17,926 个完整有限调度，说明等值双轮读取可在不复用、原子绑定版本的前提下保证共同中间快照，却不能保证后来 use 时仍有效。独立组合计数复核不增加独立样本数；这些调度也不是学习 episode 或生产失败率。生产协调器继续复用原 acquire／issuer await／FinalUse／before-compute／WAL，而非用新布尔变量代替原 authority。

HIA 构建修复已分两笔发布为 `8470ef8931a6b1ddcb008c66e817e274aee8b8fb` 与 `5f08d93eba89db69bad8633d6b4dce906f03db34`，15 个源码文件的远端内容与 Git blob 全部回读一致。默认工具链保留完整 190 模块及原顺序，Gaussian 独立于显式 local numeric 锁；两组继续分别验证原 compiler／target、profile、源码和 artifact 身份。原 validation matrix 57 项、local role 18 项、实际 CLI 选择 19 项、target provenance 25 项，共 **119 项通过**；真实 rustc 编译中默认与 Gaussian feature 的 build-script 各有完整 18 项依赖，旧源仍复现原 16／18 的闭包错误。原失败和缺 fixture 的中间尝试均保留。[修复审查与原始资格](evidence/hia_toolchain_group_fix/README_ZH.md)

这项资格覆盖选择规则、拒绝路径和真实 build-script 依赖，尚未覆盖完整 190 模块 native 重建、全部 Cargo owner 或混合 feature 消费。CLI 选择测试在第一次 compiler Git 读取处注入停止，不是 native 编译成功。现有 `CODEX_HIA_NATIVE_LIB_DIR` 单根不能同时满足两份锁，混合启用仍须拒绝；后续若需要同时消费，应显式绑定分别资格化的 artifact 根。绑定新提交的原 HIA 工作流／原编译命令仍需独立终态，不能沿用旧提交的 CI 或把这 119 项等同于整个发布门通过。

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
[S37]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa4b030e0c4b46272140bdfe12559604f1ac183c/codex-rs/hepta-neuron/src/phase_belief_cell.rs
[S38]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa4b030e0c4b46272140bdfe12559604f1ac183c/codex-rs/hepta-neuron/src/phase_belief_native.rs
