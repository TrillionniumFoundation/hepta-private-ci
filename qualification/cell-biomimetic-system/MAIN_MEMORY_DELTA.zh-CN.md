# 固定 main 的记忆、历史与恢复增量审计

## 结论和审计边界

本次增量使已有记忆检索更容易在明确资源上限内执行，也改善了历史读回、文件替换和恢复时的故障处理。它没有把七类分化细胞的学习、共同采用、状态迁移和外部行动自动接成一个完整的自主改进系统。当前最值得继续使用的是既有 SQLite 记忆所有者、agentd 的代际校验入口、TaskFlow 事件所有者以及 provider 的持久化意图边界；下一阶段应补齐它们之间的真实调用和版本绑定，而不应再建立平行的数据所有者。

审计固定比较：

- 基线：`7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6`。
- main：`7f467abbd6d64bf4c939010d2f0863499f3fd09c`。
- 根审计提供的总差异为 58 个文件；本报告负责其中 22 个记忆、持久化及关联测试文件，并补读其真实调用方。
- 采用固定对象的 `git show`、限定路径的 `git diff`、固定树的 `git grep`。没有切换工作分支、修改生产实现、运行 Rust 测试或性能实验。
- 文中“有测试”表示已阅读测试源码；不表示本轮执行成功。文中“没有发现消费者”限于列明的固定源码搜索范围，不推断仓库外部署状态。

源文件事实全部绑定上面的 main SHA。涉及原有能力时明确标为“既有”，避免把原来已经存在的 owner、恢复算法或调用链重复计入本次新增进展。

| 子系统 | 本次实际增量 | 调用和所有权证据 | 对分化细胞的意义 |
|---|---|---|---|
| Engram | 借用期索引、稀疏传播、流式摘要，保持既有定点计算及收据语义 | 既有 `CognitiveStore` 观察经 adapter 进入 agentd 的可选检索上下文 | MEM 的有界检索实现更完整；不是新增学习器 |
| Memory cell / inventory | 有界类型、固定程序解释器、v1 / v14 读出合同 | 在所查 Rust、Cargo 与 Python 脚本路径中，引用集中于类型 crate 的定义、导出和测试 | 为 MEM 的语义与程序输出提供合同，尚不能算 owner 端到端安装 |
| Compaction host | 最近 512 次已完成发布 / 恢复操作的进程内计时 | 复用既有生产 writer 和 checkpoint coordinator；仓内构造调用见集成测试 | 改善恢复可观测性；不增加 compaction 权限或持久化证据 |
| TaskFlow history | 单次事务内验证后分页读回，旧快照游标遇变更拒绝 | 原 `AutomationStore` 及其 owner；新分页调用见新增测试 | 可作为 ACT / VERIFY 的历史观察输入，仍需接消费者 |
| Planner store | 在 writer lock 内关闭旧 active 文件再原子替换并重开 | `PlannerStoreV1` 原文件 owner；runtime 另用 `DurablePlannerJournalV1` | 修复恢复实现的跨平台可用性，不代表 runtime 已迁移到该 store |
| Frontier v2 | 结构验证、ledger root、待签名编码和完整摘要 | 新导出合同，未找到普通 Rust 生产消费调用 | VERIFY 的恢复证据格式准备，尚非完整的恢复接纳者 |
| Provider record | 错误 SQLite 列类型转为明确 `Corrupt` | 既有 claim / readback 路径进入 governance Enforce | ACT / VERIFY 已有发送控制链上的可靠性改进 |

## 1. Engram：存在真实有界检索路径，增量保持其语义

### 1.1 所有者与实际调用链

`engram.rs` 明确是纯确定性核心：不拥有 store、encoder、时钟、模型调用或外部效果权限。图、cue 和候选均由调用者提供。既有 `hepta-memory::execute_owner_observation` 将 canonical SQLite owner 的观察和 `DurableCognitiveSnapshot` 绑定到 Lane C generation，再调用 `recall_generated_with_engram`。它通过精确记录及 revision 绑定支持证据，不新建另一份记忆数据库。[Engram 核心](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-memory-retrieval/src/engram.rs)；[owner adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-memory/src/cognitive_retrieval_adapter.rs#L120)。

调用还继续进入 agentd：`AgentdMethod::CognitiveContext` → `cognitive_context::read_with_retrieval_context_and_learning` → core → `execute_owner_observation`。core 从原 store 获取 snapshot 与 retrieval observation，只保留 recall 选择的精确记录身份，并按选择顺序重排。因此不是一个只有单元测试才能调用的独立图演示。[控制入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-agentd/src/state_control.rs#L253)；[core](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-agentd/src/cognitive_context_core.rs#L107)。

这条路径是**有条件接入**。`cognitive_retrieval_context` 初始为 `None`；宿主必须提供 `CurrentMemoryRetrievalContext`，认证并冻结 SQLite 之外的 generation。`with_cognitive_retrieval_context` 文档明确普通 CLI 不伪造该来源；`HnmfRequired` 模式要求来源存在，不能静默降级。固定树中的具体 trait 实现搜索只发现测试实现，未发现普通启动代码调用该配置方法。准确结论是“生产代码有可接入端口和调用链，外部 currentness owner 的实际部署证据仍缺”，不是“默认所有请求已经使用 engram”。[配置边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-agentd/src/config.rs#L384)；[宿主来源合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-agentd/src/cognitive_retrieval_context.rs)。

### 1.2 本次实现改了什么

增量将反复 map 查找和复制替换为 `IndexedSnapshot<'_>`、紧凑端点索引、出边偏移及密集 activation 数组。索引只借用本次已验证 snapshot，不以对象地址或调用方声称的摘要构造长期缓存。对公开可变 snapshot 再次调用时仍需验证。节点和收据摘要以分块方式写入 hash，保持原 framing，而不是重新定义历史身份。[索引与验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-memory-retrieval/src/engram.rs)。

传播仍是同步迭代：先读取上一轮 activation 形成本轮 raw，再执行抑制、裁剪和选取；按规范源节点次序累加，保留 checked Q32 算术次序。仅末轮保留 activation paths。跳过不活跃源节点是实现层优化；收据中的逻辑工作仍按符合条件的边数乘 settling steps 计入，不把跳过执行的边当成新的预算定义。候选须先通过检索分数和风险接纳；最终 packet 为 `DENY_ALL`，支持集合限定于已接纳候选的记录与 revision。[settling 入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-memory-retrieval/src/engram.rs#L747)；[recall 组合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-memory-retrieval/src/engram.rs#L1013)。

硬上限仍为 4,096 节点、32,768 突触、4 次 settling、每群 64 个活跃节点、总活跃上限 448、64 条 activation paths、2 hops。政策还可以更紧；入口先拒绝超出被接纳政策的 snapshot。不能把这些明确界限描述成任意规模、任意时长的生物式神经动力学。[常量和政策定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-memory-retrieval/src/engram.rs#L26)。

`EngramPopulationV1` 的七群为 SensoryTrace、EpisodicBinding、SemanticConcept、ProceduralSkill、PredictiveWorld、UtilitySalience、MetaMemory。它们是同一检索图内的竞争分组，**不能与 PERC / MEM / PRED / CTRL / VERIFY / ACT / LEARN 七个独立职责直接等同**。此增量没有新增这些群的训练、模型采用或持久化 writer。

### 1.3 测试能支持什么

新增 reference 对照覆盖候选数量 0 / 1 / 13 / 77、0–2 hops、1–4 steps，并改变群内上限、总体上限、路径上限、抑制与阈值，比较完整 settling 和 recall 结果。另有索引后 snapshot 变化、错误优先级、流式 / 平坦摘要一致性及尾部支持项变化测试。它们针对“优化保持结果身份”这一真实风险，而非只验证静态常数。[reference 对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-memory-retrieval/src/engram_tests.rs#L1244)；[流式摘要测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-memory-retrieval/src/engram_tests.rs#L2134)。

性能 probe 有多处 `#[ignore]`，其中包含结构上限及交替比较。其存在不构成本轮速度、延迟或内存改善的实测证据。本报告不引用未经执行的加速倍数，也不从索引优化推出记忆学习效果提升。

## 2. Memory cell 与 inventory：合同及固定解释器已具备，owner 闭环待接

`memory_cell_values.rs` 将 Event / Semantic / Procedure 值限制在小型可验证域：整数范围 ±1,000,000，Semantic 的 factor 与非空短 label，Procedure 固定为 identity / add_bias / multiply / affine / clamp。执行的是已注册的五种语义，不是从读出中执行任意代码。`memory_inventory_values.rs` 再提供 Event / Semantic / Procedure / Hold 类型、三个 0–15 政策字段、恰好四槽且每槽 0–6 的程序，以及 1–4 步执行预算。[cell 值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-cognitive-types/src/memory_cell_values.rs)；[inventory 值与解释器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-cognitive-types/src/memory_inventory_values.rs)。

inventory 的七个操作为 Keep、ReserveGap、Pack、Cap、AddReserve、Halve、Stop。Halve 使用 `div_euclid(2)` 保持负数向下取整。缺 Stop、耗尽预算或算术溢出返回明确未完成状态和轨迹，成功值为空；Stop 本身占一步。这是离散、受限的程序语义，七种 opcode 不意味着七种新的细胞。[解释器状态机](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-cognitive-types/src/memory_inventory_values.rs#L93)；[预算与 floor division 测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-cognitive-types/src/memory_inventory_values_tests.rs)。

请求和读出 wire 上限 131,072 bytes，公共请求字段复用既有 `MemoryRequestV1` 校验。新增 workflow key 使用 `ContractIdV1`，其构造及反序列化都经过 `StableId` 校验；不能因请求的复用校验没有再次列出该字段，就推断其任意字符串未验证。[inventory 请求](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-cognitive-types/src/memory_inventory.rs#L21)；[ContractId](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-cognitive-types/src/hnmf.rs#L32)。

v1 和 additive v14 读出合同复用公共依赖与失败空值约束。Current / History / Change 成功值为整数并标 SourceEvidence；Semantic / Procedure 原来要求 ModelPrediction，v14 允许 current source fallback。Apply 要求成功、轨迹非空且不超过四步、末步 Stop、值相符、前后链连续，且验证 Keep / Stop / Halve 的局部算术。[读出校验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-cognitive-types/src/memory_inventory.rs#L80)；[v14 测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-cognitive-types/src/memory_inventory_v14_tests.rs)。

边界是：读出本身没有执行时完整政策，因此不会重新计算 ReserveGap / Pack / Cap / AddReserve 的全部结果。`SourceEvidence` 是语义分类，不是签名、所有权或新鲜性凭证。要把该读出交给 VERIFY，仍需由原 owner 绑定真实 source snapshot、模型 / 程序身份、政策、输入和解释器收据；只有类型验证不足以证明结果来自所声称的执行。

固定树搜索 `MemoryInventory*`、相关解释器名及 `memory[._-]inventory`，范围覆盖 `codex-rs/**/*.rs`、Cargo 文件和 `scripts/**/*.py`，结果集中于 cognitive-types 定义、导出、测试。未找到普通 Rust runtime 调用这些新合同的 owner。这是明确的**接线与所有权完成度缺口**，不能算“记忆细胞已经自动巩固、学习程序并用于行动”。

## 3. Compaction host：增加有界观测，不改变恢复权威

既有 `AgentdCompactionCheckpointHostV1` 组合 `AgentdProductionWriterHost` 与 `MemoryCheckpointCoordinatorV2`，不接受原始 candidate、proof 或外部 trust key 来创造新写入权。一个 semaphore 将完整宿主操作串行化；等待完成后重新验证当前 writer authority，再短暂锁定并取得 coordinator。恢复结束还要再核对当前 writer authority，历史 checkpoint 的有效性不能替代当前权限。[宿主实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs)。

本次新增的是最近 512 次已完成 `publish_verified_checkpoint` / `recover_current_checkpoint` 操作的环形计时，记录 queue wait、end-to-end 与成功 / 失败，并给出 nearest-rank p50 / p95 / p99 / max 微秒。读取 metrics 时先短暂克隆窗口，再在锁外计算。续 lease、安装 manifest、撤销、retention、outbox、reconciliation 等方法没有因此变成同一计时集合。[metrics 与 publish](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs#L135)。

从代码位置可推导：只有 await 返回后才记录，操作 future 被取消或进程中断不会产生已完成样本；重启会丢失窗口。因此它不是持久化恢复收据、总体错误率分母或完整生命周期延迟 SLO。测试新增了 513 次插入后的 512 保留和分位数检查；集成测试只对空恢复及其一条成功样本做新增断言，不应将这些增量断言说成大规模 checkpoint 发布恢复验证。[窗口测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs#L330)；[集成测试增量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-agentd/tests/cognitive_store_product_writer.rs#L300)。

固定树中该 host 的构造调用发现于产品 writer 集成测试，普通 Rust 启动路径未见 `open` 调用。关联的 native capture test helper 仅新增显式短临时目录根，保留已有 Observer ancestry 检查；这是测试环境适配，不是增加运行时捕获或恢复权限。[测试支持增量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-agentd/tests/support/native_capture_driver_host.rs)。

## 4. TaskFlow：分页读回遵守同一 owner 和同一已验证历史

新 `AutomationStore::taskflow_event_page` 使用原 `taskflow_owner_agent_id` 和 run id，先在一次 SQLite 读事务内调用 `load_taskflow_run_tx`，再读取同一快照的事件尾。原 verifier 从头按有界页遍历事件链，验证连续序号、前驱摘要、规范 payload 摘要、revision、最后 state，以及 lease claim 与后续事件的 fence 关系。[分页入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-automation/src/taskflow_history.rs#L153)；[既有完整 verifier](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-automation/src/taskflow.rs#L1970)。

每次查询 256 + 1 条，最多返回 256 条。游标保存完整 verified run、最初 tail 序号 / 摘要、下一序号和前驱摘要；后续页要与当前 run 和 tail 完全相同。期间有正常追加就返回 Conflict，调用者从新快照开始。它不持有跨页长事务，也不允许将两个不同时点的状态拼成一条“完整历史”。

事件 payload 可由显式 API 调用者读取，但不默认序列化，也不出现在 Debug；writer fencing token 不进入事件投影。run 投影保存用于比较的私有完整快照，仅暴露匹配判断，不授予租约。cursor 本身不 Serialize，page 也跳过 cursor 序列化，因此它不是现成的跨进程 durable consumer checkpoint。消费者重启可以从首段重读；若需要 exactly-once 的下游处理进度，应由自己的 owner 持久化已验证 tail 与消费序号，并保留冲突后的重新取证流程。[投影及游标定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-automation/src/taskflow_history.rs#L31)。

新增测试使用正常公开命令构造 263 条事件，检查 256 / 7 分页、连续前驱、重复页相等、metadata 输出不包含 wait token 或 fence、追加后旧游标拒绝以及新页的 wait-token 判断。固定树对新分页方法的消费者搜索仅找到本测试，没有查到 runtime 自动消费入口。[分页测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-automation/src/taskflow_history_tests.rs)。

性能上的直接推论是：每一页都会重验完整当前历史，所以“返回页及中间查询内存有界”不等于“每页执行工作只与 256 条成比例”。若接入长寿命 ACT，应先测完整工作量和持续追加下的重新开始频率，再选择有 owner 证明的增量验证缓存；不能简单跳过已有全链校验。

## 5. Planner：文件替换修复真实存在，runtime owner 尚不可混同

本次将 `StoreFiles.active` 改为私有 `Option<File>`。`replace_active` 先验证 header，在持有原 `_lock` 的整个期间 drop 旧句柄，再原子发布新文件并重开；失败时保持没有可用 active handle，后续访问返回 Poisoned 或由外层将 store 标为 poisoned。目的与注释一致：Windows 的替换接口不能在目的文件仍打开时完成该路径。[文件替换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-control-plane/src/planner_store_fs.rs#L238)。

既有恢复逻辑仍然是：在相同 writer lock 下采样外部签名 checkpoint anchor，校验 sequence / head；仅重放被 anchor 接纳的完整前缀；将未被接纳或不完整尾部保留为内容寻址 orphan 后截断。append 先 write + sync，再 CAS 发布 checkpoint；丢 ACK 由 exact identity / complete semantics 重放处理。backup 不复制 anchor key，恢复只接受与当前 anchor 完全相符的完整备份。Unix 采用已同步临时文件、rename、父目录 sync；Windows 交给 `replace_synced_file`。[打开及前缀恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-control-plane/src/planner_store.rs#L202)；[append 与 anchor](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-control-plane/src/planner_store.rs#L370)；[restore](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-control-plane/src/planner_store.rs#L533)。

`planner_store_tests.rs` 有 reopen、单 writer、部分尾部、fsync 后 / anchor 后中断、撤销保留、旧备份拒绝、完整备份恢复、quota 和迁移完整 body 的测试源码。本次差异未更改该测试文件，本轮也未运行这些测试，尤其没有 Windows 实测证据。[既有测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-control-plane/src/planner_store_tests.rs)。

必须区分两个真实类型：这次修改的是 `PlannerStoreV1`；`control_runtime_owner.rs` 持有的是泛型 `DurablePlannerJournalV1<S, A>`。固定树对 `PlannerStoreV1` 的引用限于定义、导出和自身测试，未发现 runtime 使用或转换桥。因此不能将文件替换修复描述为控制 runtime 已完成 planner store 迁移，也不能把归档 selection 当成当前执行许可。[runtime 所持 owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-control-plane/src/control_runtime_owner.rs#L370)；[另一 journal 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-control-plane/src/planner_journal_store.rs#L296)。

## 6. Evidence：v2 格式准备与已有 provider 路径是两个成熟度

### 6.1 Frontier v2

新 frontier 包含 store id、单调 generation 字段、recovery snapshot、ledger root、issuer trust registry、signer registry、backend identity、build artifact、qualification receipt、backup publication、源码 commit / tree、创建时间、signer policy generation 和签名集合。结构校验要求规范 digest / Git identity、正数 generation / time、1–8 个规范排序且唯一的 signer / key epoch；重算 ledger root 绑定 snapshot、lineage、migrations、qualification 与 authbus replay frontier。[frontier v2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-evidence/src/frontier_v2.rs)。

`evidence_recovery_frontier_v2_signing_bytes` 为不含 signatures 的规范 unsigned 对象加域隔离和长度；完整 SHA 函数则绑定包含签名的 typed frontier。源码允许 snapshot version 1 或 2 通过结构校验以供历史审计，并注明生产接纳须另行要求 version 2、重算证据。签名字符串满足 128 hex 的格式检查，不能据此称已验证签名。[签名字节与摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-evidence/src/frontier_v2.rs#L167)。

该模块没有公钥验签、当前 trust / signer threshold 判断、外部单调 anchor 接纳或 backup 发布动作。固定树对该类型和两个公开函数的普通 Rust 引用仅有定义与导出；测试检查字段绑定、root、signer 规范性及 deterministic mutation corpus。结论是 **v2 恢复证据格式已实现，v2 生产接纳 / 发布 / 恢复闭环尚未由此证据证明**。[测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-evidence/src/frontier_v2_tests.rs)；[导出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-evidence/src/lib.rs)。

### 6.2 Provider record

`provider_record.rs` 将 intent / receipt payload 及其索引绑定列的 `.get` 改为统一 `.try_get`，错误映射为 `EvidenceError::Corrupt`。原有 canonical JSON、payload SHA、字段验证和索引列与 payload 一致性比较继续保留。新增本地 SQLite 测试直接检查普通文本成功和错误列类型返回 Corrupt。[解码改动](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-evidence/src/provider_record.rs#L130)。

此处存在真实使用链：`provider_claim` 在 `BEGIN IMMEDIATE` 下用这些 decoder 检查相同 host logical binding 的历史 intent 和 terminal；Pending、Completed、Indeterminate 阻止新物理尝试，Rejected / NotDispatched 才允许按既有合同继续。`ext/hepta-governance::provider_policy` 的 Enforce 分支调用 claim 和 attempt readback，读取或持久化失败会 block。Shadow 是独立模式，不能将 Enforce 行为泛化到 Shadow。[claim 所有者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-evidence/src/provider_claim.rs#L31)；[Enforce 消费方](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/ext/hepta-governance/src/provider_policy.rs#L69)。

该增量提高恢复数据异常时的可控失败行为。它没有新增 provider 发送语义、外部服务幂等保证或全局 exactly-once 承诺，也不代表所有数据库读列均已在本次改动中统一；准确范围是修改的 intent / receipt decoder。

## 7. 对下一阶段 MEM / ACT / VERIFY 的具体影响

| 尚需闭合的工作 | 复用的现有边界 | 最小可审查完成证据 |
|---|---|---|
| MEM 的 engram currentness 实际安装 | `CurrentMemoryRetrievalContext` + 原 SQLite owner | 一个明确宿主 registry 的当前版本来源；普通请求真实经过该路径；版本变化、撤销和重启后精确重新绑定；失效不能回落旧图 |
| MEM inventory 端到端读出 | 新 typed contract + 既有认知 store | 原 owner 的 source / model / policy / program 身份；真实解释器执行；失败空值；重启后相同绑定的 readback；读出 trace 对完整政策重新验证 |
| MEM 巩固 / compaction 可靠交接 | 原 writer + checkpoint coordinator | 非空 checkpoint 的真实发布和重开恢复；当前 writer 撤销后的拒绝；持久化结果与进程内 metrics 分别保留 |
| ACT 历史消费者 | `AutomationStore::taskflow_event_page` | 从真实事件历史得出有界观察；记录消费 tail 和身份；追加冲突 / 重启不会混合两个快照；证明不会把 payload 直接变成执行命令 |
| CTRL 持久 planner 选择 | 已有 runtime journal 或正式选定的 `PlannerStoreV1` | 先确定唯一 owner；若迁移，冻结完整语义和旧来源、一次性接纳、当前 anchor / 撤销保留，以及 runtime 实际读回 |
| VERIFY v2 恢复接纳 | frontier v2 格式 + 现有 evidence owner | 当前 trust registry 验签、threshold、撤销与 monotone generation；真实 backend snapshot 重算；备份发布身份核对；历史 v1 只用于审计不能冒充当前准入 |
| 跨细胞版本和学习规则采用 | 本研究分支已资格化的 joint / policy / trial owner 契约 | 与生产 Rust owner 的显式桥接；accepted bundle、规则 epoch、trace 语义、producer 输入和预算共同绑定；未知执行保留，不能通过重启 / 换 epoch 返还预算 |

这些工作是后续实现计划，不是本次审计已经执行的结果。应先完成原有 owner 上的一条最小可恢复路径，再增加规模和任务复杂度。固定 main 的改动有利于这一方向，但仍不能把“可持久化、有类型、有测试”合并成“已经有算法级自我改进”，更不能推出开放世界 RSI 或超越所有现存 agent 范式。

## 8. 本轮覆盖清单与可复查方式

以下 22 个差异文件均使用固定 main 对象读取；还补读了上文引用的 adapter、core、config、state control、HNMF ID、provider claim / store / governance、planner journal owner 和 planner 测试。

| 路径前缀 | 差异文件 |
|---|---|
| `codex-rs/hepta-memory-retrieval/src/` | `engram.rs`；`engram_tests.rs` |
| `codex-rs/hepta-cognitive-types/src/` | `lib.rs`；`memory_cell_values.rs`；`memory_cell_values_tests.rs`；`memory_inventory.rs`；`memory_inventory_v14_tests.rs`；`memory_inventory_values.rs`；`memory_inventory_values_tests.rs` |
| `codex-rs/hepta-agentd/` | `src/compaction_checkpoint_host.rs`；`tests/cognitive_store_product_writer.rs`；`tests/support/native_capture_driver_host.rs` |
| `codex-rs/hepta-automation/src/` | `lib.rs`；`taskflow.rs`；`taskflow_history.rs`；`taskflow_history_tests.rs` |
| `codex-rs/hepta-control-plane/src/` | `planner_store.rs`；`planner_store_fs.rs` |
| `codex-rs/hepta-evidence/src/` | `lib.rs`；`frontier_v2.rs`；`frontier_v2_tests.rs`；`provider_record.rs` |

复查不依赖工作树当前分支：对上表路径执行 `git show 7f467abbd6d64bf4c939010d2f0863499f3fd09c:<path>`，再与基线对象作限定路径 diff。消费者结论来自对固定树公开类型和方法名的搜索，并逐一阅读实际非测试调用；仅有类型名搜索不能证明未知的仓外部署不存在。

本轮验证记录：只读源码与测试审阅；无 Rust 测试、无 benchmark、无外部 provider 调用、无生产写入或恢复实验。报告变更的 `just fmt` 单独执行并记录结果。本文是其他全量审计和资格化实验的增量补充，不重写它们已冻结的协议与结果。
