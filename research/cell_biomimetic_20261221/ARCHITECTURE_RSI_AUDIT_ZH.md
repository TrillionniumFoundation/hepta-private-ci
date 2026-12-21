# Hepta 架构、干细胞选择与递归改进审计

审计日期：2026-12-21。主线固定为 `7e6060e2290d126527565933ba74a50836990ed0`；最新七族研究固定为 `feee57e21565ac71db95f61cb86b10a2c55580fc`（`research/seven-cell-numerics-20261213-3f9c`）。本文核对源码、实际调用位置、版本化合同和已归档实验的原始 JSON。本文引用的历史测试和实验没有在本次架构审计中重新运行；后续新增实现及其新测试应另行记录。本文不是仓库所有行逐行验证的证明。

## 1. 判断与决策

**现有架构可以继续发展成以 cell 为基本执行和学习单元的系统；现有证据不能支持“已经实现真正 RSI”或“完全超越所有 agent”。** Cell、Circuit、Organ、共享基础表征、私有状态和多时间尺度学习已在 V8 设计中出现。它们也有部分真实数值实现和持久化执行实现。缺口主要是跨层接口、真实运行接入、学习结果采用和独立跨代评价，不能通过增加生物学命名关闭。[M1][M2][M3][R1][R2]

**建议保留主干，分阶段重构 cell 的状态与学习边界。** 保留 AppServer 单一会话主干、薄 Agentd、版本化工件、明确 owner、运行期固定定义表、现有 journal/witness/recovery、真实成本与 NDU 反馈。扩展异构 kernel 的状态描述、候选来源接口和真实消费者。重新写一套总调度器或 journal 会增加迁移和故障面，当前证据没有证明其必要性。[M1][M3][R3]

**干细胞应先定义为共同合同和可分化能力，再选择数值模板。** 推荐一个统一 ABI，加两个初始模板：无状态或短状态的表征/读出模板，以及有明确连续或离散时间语义的状态模板。共享 encoder 是可实验的资源共享方式；它不是细胞自身全部能力，也不能替代局部记忆、适应性或后续信用分配。选 encoder 的依据应包括学习成本、冷加载、常驻内存、跨任务保持和实际执行回执，而非只看参数规模或模型名称。[M2][M4]

**七类可作为初始职责划分，数量不是生物学常数。** 首轮保留 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 七个职责；每一职责可以有多个实例和多个 kernel。是否合并或继续分化由相同信息与预算下的消融决定。七类中每一类都拥有新名字、独立文件或一个数学方程，均不足以证明七个可学习生产单元已经闭环。[M5][R1]

## 2. 必须先统一“细胞数”的含义

| 层次 | 本项目中的含义 | 不能混作的数量 |
| --- | --- | --- |
| 责任谱系 | PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN | 不等于 kernel 数或进程数 |
| 语义角色 | 主线 `CellRoleV1` 的 11 种角色 | 不等于研究分支的七族 |
| 数值 kernel | Sparse、对角动态系统、仿射 head 等 | 不等于一个已启用 agent |
| 细胞实例 | 特定 scope 下拥有状态和定义的实例 | 多实例可以共享参数 |
| 可训练参数组 | encoder、adapter、head、路由、更新规则等 | 一组参数可被多个实例使用 |
| 部署单元 | worker、进程、设备、服务 | 不应每个生物学标签都变成进程 |

主线 `cell_role.rs:26–38` 实际列出 Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication 共 11 种角色；文件开头明确这些是无权限的描述合同，不是运行时命令。建议七族映射如下，保持现有 wire tag 不变：[M5]

| 初始谱系 | 对应现有角色 | 需要澄清的边界 |
| --- | --- | --- |
| PERC | Representation | 输出有版本和尺度的表征，不自动产生动作权限 |
| MEM | MemoryRead | 私有状态、记忆写入、检索和回放是不同机制 |
| PRED | Predictor | 预测质量与控制收益分开测量 |
| CTRL | Value、Decision、Planner、Router | 初期可共享模板；是否进一步拆分由信用分配和成本实验决定 |
| VERIFY | Evaluator | 学习型误差估计与确定性约束检查共存；不能都交给同一个可训练分数 |
| ACT | ActionProposal | 模型提出动作，已有实际执行合同负责效应 |
| LEARN | Plasticity | 生成参数、结构或更新规则候选；不同层级分别验收 |
| 跨谱系 | Communication | 消息类型、路由、带宽和延迟应显式计费 |

这个映射是本次建议，不是宣称主线已经完成七族运行注册。主线对 role V2 的描述型能力与真实执行定义之间仍需桥接；HNMF 中七个 engram population 也不能直接当作七个 agent 职责。

## 3. 主线到底实现到了哪里

### 3.1 已有可保留的执行骨架

`CellPopulationRunV1` 已实现运行期固定定义表、同 Agent/run/principal 校验和细胞去重。其 `step()` 真实调用 `enter_cell_step → infer_cell_with_clock → decide_cell → commit_cell_step`；`recover_step()` 读取原请求并完成决定，不重新 dispatch。定义表最多 1024 项，这是实现容量上限，不是最佳细胞数的实验结论。[M3]

这个模块也明确说明：它不构造 inference/control port，不启动普通 Agentd，不做参数采用、selection、promotion 或外部效应。由宿主手动替换一个新 run 的表，并不能证明学习候选经过实际采用链后被正确消费。旧 run 必须保持原表、原 journal、原 witness 和时钟语义。[M3]

### 3.2 数值多样性受 Sparse 具体类型约束

主线的共用执行层尚未成为任意 kernel 的状态所有者：

- `cell_types.rs:50–60` 的 `CellDefinitionV1.native` 是 `SparseConfig`。
- `cell_types.rs:75–81` 的 encoder 输入 checkpoint 是 `Option<&SparseCheckpoint>`。
- `cell_types.rs:100–108` 的 owner snapshot 也是 `Option<SparseCheckpoint>`。
- `cell.rs:171–237` 的决定路径直接调用 `sparse_tick`；journal 重建也复用 Sparse 状态转换。[M6][M7]

因此只新增 `kernel_kind` 标签不能完成多内核重构。需一起处理配置、完整状态、时钟、状态 schema、输入输出尺度、执行、摘要和冷恢复。MEM 推断端口能够返回 drive/prediction，不意味着其内部时序状态已经由 cell owner 保存。第二个 owned kernel 的验收必须经过真实 step、commit、崩溃恢复和旧版本读回，而不是只通过独立 `.so` 的函数测试。[R3]

### 3.3 有入口不等于普通运行路径已调用

本次对固定主线 `codex-rs/**/*.rs` 搜索全部符号引用，得到：

| 入口 | 本次看到的调用范围 | 可得结论 |
| --- | --- | --- |
| `CellCircuitRoutePolicyV1` | 实现、导出、`hepta-intelligence/tests/cell_circuit_route.rs` | 有真实实现与测试，未在该树找到普通 Agentd 构造/调用 |
| `AgentdNeuronOwner` | 实现、导出、`neuron_runtime_tests.rs` | 有 façade，未在该树找到普通 daemon 构造 |
| `submit_parameter_plasticity_v1`、`submit_topology_plasticity_v1` | `state.rs:245–274` 定义，`plasticity_runtime_lifetime_tests.rs` 调用 | 生命周期与提交 API 已存在，未在该树找到自主生产调用 |

这是固定源码树内的搜索结论，不是对所有外部部署或动态插件的不存在证明。应通过普通入口的一条真实运行回执关闭接入问题，不能只看测试数量。[M8][M9]

同时，不能说主线“完全没有真实学习”。`AgentdSharedReplayHostV1::train_bound` 从实际 owner source 和 Ledger dataset 构造冻结材料，验证 replay binding，然后实际拟合 terminal cell；相应 publication 代码实际调用 `LearningArtifactOwnerService::publish` 并进行加载及当前性核对。这个 tabular terminal 学习链与研究分支中的 dense action head、temporal credit 链是不同路径，应保留并清楚映射。[M10][M11]

## 4. 最新研究分支改变了哪些判断

12 月 20 日 continuation 已完成的内容不能重新列为“待发明”：HIA temporal forward/backward、共享 drive 的有限学习闭环、标量 temporal credit 到 head 的候选、材料/完成记录的严格验证、既有 durable store 上的 temporal profile，以及 runner 的局部整合已有代码或归档证据。最新源到采用审计同时明确指出：A4b temporal completion 尚未接入既有 Agentd 工件消费者，也未接入 `CellPopulationRunV1`。[R1][R2][R4]

| 原始证据 | 读到的结果 | 精确支持范围 |
| --- | --- | --- |
| combined Rust gate JSON | 首条命令 774 passed、6 skipped；独立冷读 gate 1 passed、13 skipped；473 source files 无变化 | 指定包与指定 gate 的历史测试通过。JUnit 中 774 个 testcase 的 skipped=0 不应抹去命令摘要里的 6 个过滤/跳过项 |
| HIA shared-drive learning JSON | 359 次 native call，其中 scientific 325、control 34；32 个 completed update、18 次 drive 变化/严格下降、15 次下降有给定界支持；adoptions=0 | 一个有限训练 fixture 的真实 native 更新与误差界；文件明确 generalization=false、RSI=false |
| native tissue 独立回读 JSON | 检查原 128 calls、896 cell updates、1792 output coordinates；新 native calls=0，新 scientific samples=0 | 原始轨迹精确重建、保留字节不变；没有新增实验样本。原 guard bytes 缺失，仅保留 guard-check flag；终点差为零不等于全轨迹严格收缩 |
| parameter owner evaluation JSON | 有 adopt、hold-shift、no-information 三类有限测试；评价增加 384 个 state targets，未增加训练 targets | 已有有限已知族的参数识别和 Python owner 整合；文件自己排除 autonomous RSI、Rust Agentd、七个 learning cells 或 live state migration |

这些分别是工程功能证据、有限数值学习证据和恢复证据。不能累加成独立任务样本，也不能把多次冷回读说成多次新的科学实验。[R5][R6][R7][R8]

## 5. 需要的渐进重构及顺序

### A. 先闭合真实候选的只读交接

从 `TemporalCreditJournalV1` 的实际 Completed/Candidate 读取材料、attempt 和原 HEPTACH1 payload；严格解码为 `CellHeadV1`，再生成 native `CellHeadArtifactV1`。保留原 payload digest、新 native payload digest，以及两者共同的 semantic head digest。两种编码的字节不同；不能改写历史 journal 的旧 digest。[R2][R4]

候选不是 ridge 拟合结果，不能伪造 ridge fit 以调用旧 holdout helper。独立评价应直接使用真实 source baseline 和真实 candidate 的 `evaluate()`，由匹配 encoder owner 产生 feature batch，分别验证各自 generation。评价 pin 应涵盖真实 features、targets、顺序、指标和来源声明；仅有不同 row ID 或 source ID 不能证明统计独立或不存在数据泄漏。只读交接成功关闭的是“来源明确、语义一致、可评价”的切片，采用仍未关闭。[R2]

### B. 接现有工件 owner 与真实消费者

研究分支已有 `CompletedCellHeadPublicationV1`、independent selection、cold-start policy 和 score 消费者，不能宣称必须从零建设。其 strict source interface 绑定另一种 journal/replay 类型，下一步应增加有版本的 temporal source adapter，保留原 strict 分支；明确训练完成、评价、发布、选择、activation 和实际消费是不同事件。[R2]

至少一条端到端记录必须证明：选定的精确 native payload 由新任务实际执行；旧任务继续使用旧版本；拒绝的 candidate 没有混入执行；重启后同一材料和版本关系可恢复。不能把一次借用、同进程对象引用或共同 digest 宣称成跨 owner 原子事务。[M3][R2]

### C. 将第二个状态 kernel 接入共用 owner

采用有版本的状态和配置枚举/合同，沿用原 journal、CAS、witness、receipt，不静默改变旧记录。第一例可以是同维 PopulationSparse V2，以缩小兼容性风险；若目标是直接消费已有 HIA temporal 2D，则应独立标注其状态、时钟与尺度迁移工作。两条路线完成的科学目标不同，不能相互替代。[R3]

对连续时间 HIA 的时间离散化必须给出精确表示域或显式误差预算。不能为了适配现有整数微秒时钟静默四舍五入。重新开始一个空状态 run 不是旧状态迁移，纯数值输出一致也不是 durable 恢复一致。[R3]

### D. 将职责描述接入运行绑定

把 lineage、semantic role、kernel、state schema、encoder、head、更新规则和真实运行实例关联起来。合同可以让多个职责共享一个 kernel，也可让一个职责有多个实现。继续保留确定性账本、恢复、资源计费和已验证效应机制，不应为了“全部仿生”将它们全部替换成不确定模型输出。[M1][M2][M5]

### E. 最后开放结构学习和改进器学习

先验证参数层，再验证路由/结构层，再验证更新规则或生成方法的改进。分裂/合并需要同时检查函数保持、状态映射、学习率和 optimizer state，而不只是复制权重。给两个低秩因子同时全零初始化等看似中性的操作，可能阻断一阶学习；已有分化与 optimizer 文档应作为实现前置输入。每一层都要保留 no-update、固定结构和普通学习器对照。[R9]

## 6. 七族下一轮研究应怎样分工

以下是具体研究接口建议，当前完成度应以各族源码和证据台账为准，不能将此表视为已完成声明。

| 谱系 | 下一轮研究对象 | 可采用的 HIA 切片 | 必须保留的对照/指标 |
| --- | --- | --- | --- |
| PERC | 冻结共享表示与小 adapter 的收益；跨任务表征稳定性 | 现有 encoder/投影/定点算子实际执行与误差界 | 相同 encoder 的共享/不共享、相同信息 dense head；表征漂移和全成本 |
| MEM | 多时间尺度状态、检索和 replay 的分工；长期保持 | temporal kernel 的真实 owned state、读出和冷恢复 | 无记忆、普通 replay、相同容量有限状态；干扰/遗忘/检索成本 |
| PRED | 跨时间步预测和可校准不确定性 | 已有 forward/VJP 与 held-out rollout | 普通线性/状态模型；多步误差、校准、漂移；不以训练下降代替泛化 |
| CTRL | 固定/可学习路由，预测如何改善决策 | 已有 head 及 circuit 路由的真实消费者 | 相同动作与信息的单策略、固定路由、训练路由；效用和调用成本 |
| VERIFY | 何时拒绝、何时复核、错误能否在效应前发现 | 有界 evaluator head 与确定性检查的组合 | 漏检、误拒、代价与校准；独立确认数据不可由 LEARN 改标签 |
| ACT | 候选动作排序、参数化与真实结果反馈 | native action head 消费、generation 对齐 | 相同动作空间普通 head；完成率、错误恢复和结果延迟 |
| LEARN | 局部 credit、巩固、更新规则、分化建议 | 真实 temporal completion→native head→采用链 | ordinary replay/梯度基线、固定更新器、no-update；整次未来学习任务效果 |

## 7. 不偏袒七族的消融协议

### 7.1 细胞数量和职责覆盖分开

比较 `K_trainable ∈ {1,2,4,7,14}` 时，所有组仍拥有相同七类系统职责、相同输入、动作、记忆信息、工具和评价合同。`K=1` 可由一个带职责条件的模型承担多个职责；不可删除其 memory/verifier/action 功能来制造七族优势。也不能给多细胞更多独立尝试后只比较最好结果。

细胞实例数、独立参数组数、同时激活数、状态总量、通信量和进程数分别记录。七个共享参数的实例与七个独立大模型属于不同实验条件。分三类匹配实验：总可训练参数匹配、活跃推断成本匹配、整个训练/搜索/评价预算匹配。它们不一定能同时完全相等；需要报告各自匹配误差及质量—成本曲线。

### 7.2 逐层回答收益来源

预先固定候选矩阵：单个条件 dense head；多个共享 stem 的无状态 heads；增加私有状态；增加固定路由；改成学习路由；增加局部 credit；最后允许结构分化。每次仅改变可解释的一层，或明确采用预注册因子实验。另保留 no-update、ordinary replay learner 和未分化共享基线。

测量至少涵盖任务效用、整次学习成本、部署成本、遗忘、分布变化下保持、冷恢复，以及不同任务间的干扰。报告失败/超时/预算耗尽；不可只汇总成功尝试。开发集用于选择候选，确认集只用于封存后的比较。先做小型流程 pilot，随后根据预定最小实际效应设计独立 task 数，不能因为 pilot 很好就宣布全面优势。

## 8. 如何真实评价“改进器更会改进”

### 8.1 避免把起点变好误当改进规则变好

令 `M` 为旧改进器，`M'` 为候选改进器，`S0` 为共同初始模型，`St` 为此前已改进模型，`B` 为相同完整学习预算。每个新的独立任务做如下交叉：

| 起点 | 旧改进器 M | 候选改进器 M' |
| --- | --- | --- |
| 共同 S0 | `M(S0; B)` | `M'(S0; B)` |
| 已有 St | `M(St; B)` | `M'(St; B)` |

主问题是共同起点下 `U(M'(S0;B)) − U(M(S0;B))`，并以 `St` 配对检验对当前系统是否仍适用。如果只比较 `M'(St)` 与 `M(S0)`，起点和规则同时变化，无法把收益归因于改进器。M' 必须实际影响后续学习过程；只换权重或增加一个已固定 alpha 不自动构成改进器进步。[R10]

评价单位是一整次未来学习任务或一条独立任务序列，不是同一轨迹的 token、时间步、cell updates 或多个相关指标。候选 M' 在看到确认任务前封存；确认任务之间按共同协议重置私有状态，或把状态串联的整条序列作为一个样本。一次由外部工程 agent 修复 Hepta 代码，是项目升级；若 Hepta 本身没有生成、验证并消费改进器更新，就不能归为 Hepta 自身 RSI。

### 8.2 成本和代际记录

每代记录父代、改进器源码/参数、编译器/依赖、训练信息、候选列表、失败尝试、评价数据、实际采用与消费回执。完整成本包括发现、搜索、训练、评价、编译、迁移、推断和回退。报告一次性发现成本，以及明确部署规模假设下的摊销成本；不能把无限摊销当作默认免费。

三代 pilot 可用来覆盖递归数据流、选择和冷恢复，但“三代”本身不构成科学充分条件。若三代只是外部预写的三个学习率，最多验证固定日程的使用。真正有意义的下一步是让上一代改进器产出下一代改进器，并在新的任务与同一预算规则下优于冻结对照。

### 8.3 统计合同和计算代价

沿用现有 RSI 合同：对封存改进器的独立 task 级配对差 `X_i∈[-1,1]`，固定当轮样本数 `n`，可用保守单侧下界：

\[
L=\bar X-\sqrt{2\log(1/\alpha)/n}.
\]

仅当 `L>η` 且成本/保持等预定条件满足时确认超过最小效应 `η`。样本量须在本轮结果出现前固定，或仅由先前轮次决定；若实时看结果决定停机，须另用有效的序贯协议。跨轮可采用 `α_t=α/[t(t+1)]`，并明确多项结论的错误预算。这个统计界是给定条件下的准入工具，不保证能找到改进器，也不保证任意未来分布都进步。[R10]

该界的实际代价不可忽略。取单次 `α=0.05`，要让置信半宽不超过 0.10，至少需要 600 个独立任务；半宽不超过 0.05 至少需要 2397 个。计算使用 `ceil(2 log(1/α)/h²)`。这些是半宽条件，不是检验功效保证；重复几百个相关时间步不等价于这些独立任务。先执行流程 pilot，再以事先固定的效应、任务方差和合法分析方法设计确认实验，避免把资源耗在无法支持目标结论的重复演示上。

## 9. 真正尚未关闭的事项

1. **Completed 候选的真实消费**：交接、评价、发布、选择、activation 与后续实际任务贯通；A5a 仅关闭其中只读交接和评价输入绑定。
2. **异构 owned state**：第二种 kernel 经共用 owner、真实时钟和 journal 冷恢复；标签或独立 native 函数不足以验收。
3. **角色—实例—参数的运行绑定**：七族职责、11 角色与实际运行细胞建立可追溯映射，普通入口有真实消费者。
4. **预算公平的分化收益**：以同职责、同信息和完整预算比较 `1/2/4/7/14`，隔离状态、路由与学习规则贡献。
5. **独立泛化和保持**：已有有限 fixture 的下降、零误差或回读成功不能替代未来任务效用与跨任务保持。
6. **改进器的跨代收益**：真实 M/M' 共同起点实验、独立任务、完整成本和实际递归消费。当前现有合同明确尚未执行这一实验。

## 10. 本轮 A5a 实现的独立静态审阅

本节审阅对象是本轮研究工作树新增的 `rust_temporal_credit_durable/temporal/handoff.rs`、`handoff_tests.rs` 和 `lib.rs` 导出，尚不属于前述历史固定 SHA。审阅者未编写该实现，也未在本节独立重跑 Rust 测试；编译与执行证据由本轮验证台账另行记录。

已逐行核对新代码及其依赖的 material/completion、training profile/wire、HEPTACH1/native codec、`SharedEncoderOwnerV1` 和 `CellHeadV1::evaluate()`。静态审阅未发现阻塞性功能问题：入口自行读取原 journal，只接受实际 Completed/Candidate；真实材料决定 baseline、代际和原来源，宿主 pin 不会覆盖这些值；HEPTACH1 严格解码后生成 native bytes，并经 native strict decoder 验证完整 head 相等。两种 payload digest 与共同 semantic head digest 独立保存，material/completion 摘要明确命名为 canonical 重编码摘要，没有冒称整个 journal 的 frame/file 摘要。

评价调用原 baseline 与 native candidate 的真实 `evaluate()`。两个批次分别由 encoder owner 生成并保持各自 head generation，具有相同输入、encoder 和 features。顺序、目标、两批特征与代际进入评价摘要；重复 row ID、空集、目标越界、已知训练 source 重叠、错代际和错绑定都被显式处理。输出仅是 action logits 与 value 的描述性 SSE/max-error；uncertainty 不作为拟合目标。声明的 evaluator/source 身份仍是数据，不能认证 holdout 独立性。

独立代数复核了测试的整数 oracle。按既有 source fixture，第一行基线输出为 `(1, −1/2, 21/32)`，第二行为 `(3/4, 1/4, 1/2)`；同一 `Q/4` 参数更新后的两行首输出为 `9/8` 和 `11/16`，其它目标输出保持不变。对零目标，基线总平方误差为 `2617/1024`，候选为 `2797/1024`，对应 Q48 整数 `2617·2^38` 与 `2797·2^38`；最大绝对误差分别为 `Q` 与 `9Q/8`。候选在这个受控评价上更差，代码仍如实返回该事实，不自动判优。

本切片没有拟造 ridge fit，没有调用 live credit/学习器/权限 owner，没有发布、选择或采用新模型。代码与测试通过后可关闭只读交接和评价绑定的有限功能目标；生产采用、统计泛化与 RSI 继续保持未关闭。

## 11. 本轮 A5b 的具体架构推进及边界

本节描述本审计作者负责实现、由另一位 agent 独立静态审阅的 `temporal_publication/` 切片。源文件和合同已写入本轮研究目录；实际编译、测试和冷读结果必须绑定本轮验证台账中的冻结输入，不能用旧输入的通过结果代替新增检查的验证。

具体阻断不是“缺少一个 publish 调用”。现有 Agentd `CompletedCellHeadPublicationV1` 的私有 construction 强制要求 `CellHeadSourceSetTrainingJournalV1` 与 `CellHeadMemoryReplayEntryV1`，其来源是 Memory replay/ridge fit；temporal candidate 是另一种真实完成来源。现有 `PublishedCellHeadArtifactV1`、shadow 与 cold-start 又保留该私有来源类型。直接把 temporal payload 填进 ridge receipt 会丢失来源含义；应当保留原严格路径，增加版本化来源适配，再渐进抽取真正有消费者的 completed-source 接口。[R11][R12]

另一个实质阻断是输入 ABI。原 A5a fixture 是 2 维 opaque encoder，实际 cold action-head identity consumer 要求至少 5 维、非负 Q24 输入及预先绑定的有序 action IDs。A5b 没有给旧 fixture 补零或重新贴标签，而是先通过真实 Artifact owner 发布新的 5 维父 head、绑定原 action/encoder 合同，再构造实际 bundle、冻结材料并执行真实 temporal 更新。父 payload 仍是 HEPTACH1，父 manifest 提前绑定该 head 的 native action 解释；候选沿用解释，只更新真实 payload/generation。[R13]

实现的最小链条为：真实 Completed/Candidate → A5a 原材料读回和严格双 codec → 训练前已绑定的 action 合同 → 完整当前祖先与原来源授权 → 宿主签发的精确请求 → 真实 `LearningArtifactOwnerService::publish` → 分别保存 writer/历史 ACK/来源后检/工件后检。签名、writer lease 和 withdrawal 准入继续由现有库负责，适配器不签发权限，不重入 model-update consumer。所有输出保持 `DENY_ALL`。

独立审阅指出并推动修复了一项来源连续性缺口：新加载的 `RevalidatingCandidate` 只知道它自己的初始 registry receipt，不能自动代替训练材料中的原 receipt。现在来源预检和后检还必须验证原 storage binding、record 数量下界、非空历史以及实际 CURRENT 在原 record 位置的 chain digest；只有这些通过后，才允许 registry 合法追加并比较其余来源不变量。原材料和原 receipt 始终不修改。新增回归测试使用真实 Completed/CURRENT 检查换存储、不同历史、未来长度和空历史；成功发布测试同时要求同链追加后检查通过。

预检、writer 和后检依次执行，**不构成跨 owner 原子事务**。后检拒绝不会抹掉已发布事实，重试时即使不再进入 writer 也可以返回原 ACK。成功测试和来源后检失败测试都在 owner 停止后保存实际文件树；后者另存实际拒绝原因与 ACK 的 `POSTCHECK_RESULT.json`。这关闭的是来源到工件持久存储的具体接口距离，不能把工件存储成功当作质量准入或在线采用。

下一段仍需真实独立评价者、冻结任务与成本/保持证据，才能进入生命周期、独立 selector 和 activation。既有 `SignedEvaluationEvidenceV1`、`ArtifactSelectionVerifierV1`、`load_selected_candidate` 可复用，但 source/evaluator 字符串不能自行构成独立性证明，selection 也不等价于 activation。当前 A5a 受控零目标上候选误差更高，应保留这个反例；不能为了走完生命周期而伪造通过。Agentd cold-start/score 的严格来源类型仍待增加 temporal 实现，真实后续任务与跨代 RSI 没有因此完成。[R14][R15]

## 固定源码和原始证据

[M1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/docs/DEVELOPMENT.md
[M2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/docs/learning/NEURAL_BIOMIMICRY_SPEC.md
[M3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-neuron/src/cell_population.rs#L1-L150
[M4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/docs/learning/SHARED_ENCODER_STEM_CELL_EXPERIMENT.md
[M5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-types/src/cell_role.rs#L1-L100
[M6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-neuron/src/cell_types.rs#L47-L108
[M7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-neuron/src/cell.rs#L171-L237
[M8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-agentd/src/neuron_runtime.rs
[M9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-agentd/src/state.rs#L245-L274
[M10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs#L92-L137
[M11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-agentd/src/shared_terminal_publication.rs
[R1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/SYSTEM_AUDIT_AND_NEXT_PLAN_ZH.md
[R2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/SOURCE_TO_ADOPTION_GAPS_ZH.md
[R3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/KERNEL_STATE_WIRING_AUDIT_ZH.md
[R4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/completion.rs
[R5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/combined_rust_qualification/tested/COMBINED_GATE_SUMMARY.json
[R6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/hia_temporal_drive_learning_native/evidence_v1/RESULT.json
[R7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/native_tissue/review/offline-v1/INDEPENDENT_REVIEW.json
[R8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/native_parameter_owner/loop_v1_result/EVALUATION.json
[R9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/CELL_DIFFERENTIATION_AND_OPTIMIZER_ZH.md
[R10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/RSI_ACCEPTANCE_CONTRACT_ZH.md
[R11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-agentd/src/cell_head_artifact_publication.rs
[R12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-agentd/src/cell_learning_cold_start.rs
[R13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-neuron/src/cell_activation_identity.rs
[R14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-intelligence-eval/src/signed_evaluation.rs
[R15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-learning-artifacts/src/selection.rs
