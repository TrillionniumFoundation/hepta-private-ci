# 第二类私有时间状态 kernel：现有执行链与最小接线审查

## 结论与审查范围

本次只读、定向审查固定 main `dd25ea192c1be82044066706d38d894f74865ee6` 与固定研究提交 `413a482c43f976547cfae73f88b1509dc3eb0ffe`。没有修改公共接口、owner、training/store、A2/A3/A4 源码，没有运行新 native、训练或科学实验。下面的验证范围是下一切片的建议，不能记作已通过。

**当前异构 cell 的具体限制是：运行链把配置、encoder 状态视图、状态迁移、校准、proposal、owner snapshot 和 journal 重放共同固定为 Sparse V1。** 现有 owner 的原请求接纳、版本绑定、独占提交、独立 witness 和恢复语义值得复用；只添加一个 kernel 标签或新 schema 不会得到第二类可恢复 cell。

若下一目标严格限定为“同一真实执行入口能管理第二种私有时间状态”，最小可落地对象是已经存在的 `PopulationSparseConfigV2 / population_sparse_tick_v2`，先限定时间状态与激活同宽。若目标要求“实际连续时间 HIA cell”，则应直接选本轮已资格的二维 backward-Euler kernel，但必须另接真实 native 执行回执与状态/时钟原子保存；前一切片不能替后一目标销项。

## 1. 分支事实必须分开

| 对象 | main dd25 | 研究 413a482 | 对下一实现的含义 |
|---|---|---|---|
| `cell_types.rs / cell.rs / cell_inference.rs / cell_owner.rs / cell_binding.rs / cell_journal_codec.rs` | 已有 | 六文件与 main 逐 blob 相同 | Sparse 专用边界在两者共同存在 |
| `hepta-types/src/cell_role.rs` 中 `CellDefinitionV2 / CellCapabilityProfileV1` | 已有描述合同 | 该文件不存在，types lib 无该模块 | 不能称当前研究执行器已消费 V2 |
| `cell_population.rs / cell_population_staged.rs` | 真实串接现有 prepare/infer/decide/commit 与恢复 | 文件与模块均不存在 | 应显式选择整合线；不能把 main 的 runner 算成研究分支已有能力 |
| `population_v2.rs` | 有独立纯机制模块 | 已有独立纯机制模块 | 有可复用数值实现，尚不等于 durable cell |
| `continuous_time.rs` | 有时间合同模块 | 有时间合同模块 | 时钟 checkpoint 不保存 backend 张量 |

来源：[main 导出及模块](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-neuron/src/lib.rs#L18)、[研究导出及模块](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/lib.rs#L18)、[main 类型合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-types/src/cell_role.rs#L1)、[研究 types lib](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-types/src/lib.rs)。研究目录与固定路径读回确认文件不存在；没有把默认分支的代码搜索结果当作研究分支事实。

main 的 `cell_population.rs` 为 193 行、`cell_population_staged.rs` 为 216 行，可作为选择性整合的现成消费者，另带相关导出与测试。这个 409 行数字只是两文件规模，不是完整改造工作量。它们明确不负责 ordinary Agentd 自动启用，也不构造带执行权限的 control port。[真实入口与责任范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-neuron/src/cell_population.rs#L1)。main 与研究 `sparse.rs` 的额外差异包括状态拆分辅助函数，不应为接 runner 顺手全量覆盖研究分支。

## 2. 从定义到恢复的实际链路

| 环节与真实消费者 | 当前具体依赖 | 第二 kernel 必须接通的位置 |
|---|---|---|
| [`CellDefinitionV1`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell_types.rs#L50)、[`semantic_digest`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell_binding.rs#L24) | `native: SparseConfig`；运行时 `validate_native(&SparseConfig)` 绑定 generation、head、normalization、config digest 与单一 state_width | 具体 kernel/config/shape 的执行绑定与验证；旧 Sparse 定义的身份语义保持兼容 |
| [`prepare_from_snapshot`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell.rs#L51) | 从 Sparse checkpoint 取序号，先 `validate_sparse_frontier`，再调用 encoder | 新状态必须在编码和 dispatch 前校验同 scope、参数/definition、source frontier、writer epoch、revision 与时间前沿 |
| [`CellEncodingRequestV1`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell_types.rs#L75) | encoder 直接收到 `Option<&SparseCheckpoint>` | 给新核一个实际可读取、只读且有类型的私有状态视图，不能放 owner 外的旁路缓存 |
| [`infer_cell_with_clock / recover_cell_inference`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell_inference.rs#L91) | 先持久接纳原 model request；原 host queue 测量；恢复只读取原回执 | 保留完整原请求、未知测量 HOLD、禁止因恢复而再次 dispatch；新的 state 输入必须属于同一请求身份 |
| [`decide_cell`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell.rs#L171) | 196 行构造 SparseTick；207 行硬调 sparse_tick；209 行 Sparse 校准；237 行按 activation 选候选 | 同时分派真实数值核与其输出/readout/校准语义，不能只替换类型名称 |
| [`CellStateProposalV1 / CellStateOwnerV1`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell_types.rs#L226)、[`CellPartitionOwnerV1::commit`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell_owner.rs#L353) | proposal 与 snapshot 含具体 SparseCheckpoint，proposal 还持有 SparseTick；全 snapshot CAS 后原子保存 state、receipt、revision 并清 pending | 第二状态必须进入这条唯一 owner 提交边界，而非额外写一个未被 owner 恢复的 state 文件 |
| [`CellOwnerJournalV1::commit`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell_journal.rs#L393)、[`apply_record`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell_journal_codec.rs#L267) | V1 提交记录编码 SparseTick 与 receipt；309 行在恢复时重新计算 sparse_tick，校验后继 digest 与实际 checkpoint 成本 | 新版本记录必须能区分并重放新 kernel；不能改变原 V1 记录的解释 |
| [`witnessed_checkpoint / activation_q24`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell_journal_export.rs#L32) | 导出真实已提交 snapshot，但投影视图仍硬调 SparseCheckpoint::activation_q24 | 接通新状态的真实只读消费者，校验原 receipt、当前 witness 与后继状态；摘要本身不是完整状态 |

必须区分三种恢复：已完成 operation 的重复请求直接返回原 receipt，不重新编码/推理/迁移状态；未决 inference 只 readback 原调用，然后走原 decide/commit；journal 重开则用已记录的纯数值 tick 重建状态，不发新模型调用。这三者都应保留。[入口重复处理](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell.rs#L155)、[未决恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell_inference.rs#L162)、[journal 还原](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/cell_journal.rs#L118)。

模型 backend 也不能代替私有状态 owner：现有 `NeuronInferenceControlPort` 的 feature 回执最终只适配为 drive/prediction 两组 Q24 数组及成本，不是任意 kernel 状态回执；`MemoryCellModelPort` 是每次请求从不可变参数计算的 readout，不能据其存在宣称 recurrent private state 已接通。[control adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/inference_control.rs#L18)、[memory backend](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/memory_model.rs#L278)。

## 3. 可复用的边界与不能省略的语义

可复用的是既有 scope/definition/source/writer epoch/revision 绑定、稳定 operation 语义、完整 pending request、独立 witness、原请求 readback、晚到保持成本并 abstain，以及一次提交同时推进状态与 receipt。它们属于通用 ownership 语义。当前公共 `CellStateOwnerV1` 的签名仍是 Sparse 专用类型，不能把“复用语义”写成“不改任何类型就能复用同一接口”。

下一实现可从共用 owner 内核抽出有实际消费者的封闭 kernel 分派和有类型的 checkpoint；保持旧 V1 facade、摘要与旧日志解释不变，并新增被 runner 真正调用的版本化入口。接口名称和线格式应在该实现合同中定案，本次没有新增一套空 schema。最少要绑定以下内容：

1. kernel 种类与固定实现/算术 profile、参数 bundle、state schema、输入和输出形状、只读 encoder/readout。
2. 完整私有状态及其 predecessor、sequence、时间前沿；这些状态必须参与 owner 的 CAS、成本和恢复。
3. 新 kernel 的校准/候选输出语义。现有 `calibrate` 使用 prediction error、active fraction 和 projection count，不能直接套给没有这些含义的二维带符号状态。[校准实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/runtime_types.rs#L544)。
4. 新记录的 type/version、确定性还原规则和坏输入拒绝；V1 `HPTACJ03` 及 tag 0 原解释继续存在。
5. 明确初始化与 reset：显式新 source/writer epoch 才能清除/重建状态；原模型或时钟身份变化不能静默继续旧状态。

`CellDefinitionV2 / CellCapabilityProfileV1` 已提供 role、state/observation/output schema、port、owner_module、persistence/update mode、预算和评价 profile 等描述。但其 `validate` 主要检查非空、一致性与 deny-all；它没有解析实际参数 bundle、选择执行器或构造 journal 的消费者。可在 run admission 时把它绑定到上述真实执行 profile，并核对实际 shape、参数、owner、objective 与生命周期；不能把 `owner_module` 字符串或 `Durable` 枚举当成持久化实现。[能力描述](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-types/src/cell_role.rs#L146)、[定义验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-types/src/cell_role.rs#L255)。

## 4. 最小实际切片建议：先接现成 PopulationSparseV2

在“证明 owner 可管理第二种私有时间状态”的有限目标下，建议复用已有纯数值核，而非重写它。其 config、tick、checkpoint、signal 都是独立的实际类型；checkpoint 已含自己的 temporal、activation、activity、threshold、eligibility，存在真实 transition 与状态只读访问。[类型与实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/population_v2.rs#L40)、[checkpoint 与 transition](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/population_v2.rs#L310)。

首个范围固定两种 cell：一个现有 Sparse V1，一个 PopulationSparse V2；V2 先取 temporal_width=activation_width=10，固定两个合法本地 population、非平凡投影、固定参数和输入序列。这样先复用现有等宽 drive/prediction inference ABI。该取值是下一合同建议，不是已经执行过的 fixture。

必须让真实 runner 对第二种 definition 进入第二数值分支，并将其完整私有 checkpoint 提交到真实 owner/journal、重开恢复后继续下一步。需要补的是执行 binding、encoder 状态视图、typed proposal/snapshot、版本化 tick/record reducer、真实 checkpoint 成本以及只读导出；现有 V2 checkpoint 尚无 V1 的 `bounded_encoded_bytes` 等同方法，不能借用 Sparse V1 的成本数字。

这个范围关闭的是“第二类型状态是否真正被执行、拥有和恢复”，**不关闭 T≠A 的独立形状、更一般算法、独立任务校准、物理连续时间、HIA 产品派发或在线学习**。当前 model request/output 的单一 state_width 要求 drive 与 prediction 等宽；不能用 padding 声称独立形状已实现。[运行时原生验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/runtime_types.rs#L162)、[输出验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/runtime_types.rs#L507)。

现有 `EXECUTION.md` 已明确要求 Population V2 另有 durable encoding、owner migration/recovery、真实产品 composition 和目标主机资格，不能把 pure mechanism 的完成扩大为这些项通过。[原合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/EXECUTION.md#L100)。如果 root 选择在研究分支推进，应先选择性引入 main 的真实 runner/必需声明及相关测试，再在这一入口完成第二 kernel；不全量覆盖研究分支的 training/store/A4 工作。

## 5. 若直接选择连续时间 HIA 二维 kernel，需要另闭合的具体依赖

本轮 native drive 合同确认：已有 forward 的状态是 int32 Q24 二元组，drive 是 int16 Q12；固定例使用 lambda=1、omega=1/2，时间 ticks=[64,128,64,256]，每 tick 为 1/256 秒。该资格是研究执行证据，不能自动视作产品 Cell owner 的消费者。[固定 ABI 与边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/research/seven_cell_audit_20261220_continuation/hia_temporal_drive_learning_native/CONTRACT_ZH.md#L8)。

最小产品首切可先冻结 lambda/omega/drive 参数，复用已封存证据中一条非零 drive 的四步序列，执行 forward 并跨真实提交保存状态；梯度更新暂不进入 owner。其完整私有状态必须至少包含二元 Q24 值、kernel/参数身份、时间锚及序号。已有 `HcsnClockCheckpointV1` 可保存时间合同及 state digest，但明确不保存或验证 backend 张量；两者必须在同一次 owner 提交中成功或都不推进。[clock 真实职责](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/continuous_time.rs#L95)。

时间接口有一个可直接计算的兼容条件：若 host 时间单位保持整数微秒且复用原 ticks/256 ABI，精确转换要求 `elapsed_micros * 256` 可被 1,000,000 整除，等价于 elapsed_micros 是 15,625 的倍数，对应 ticks 是 4 的倍数。上述四步分别是 250,000、500,000、250,000、1,000,000 微秒。首切应拒绝不在合同网格的间隔，不静默取整；同时保留 gap/substep 限额与单调 epoch。[既有 planner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/continuous_time.rs#L295)。这只是精确单位换算，不是新数值实验。

另有四个实际接口问题不能省略：

- 输入语义：现有 cell input 只有一步 monotonic 时间；必须明确该输入在区间左端已可用、时间锚来自 owner，并绑定区间终点。不能把到达右端才观测的驱动当作已经作用完整区间。
- 数值语义：模型 drive 为 Q24，forward ABI 要 Q12；首切可只接能精确表示的固定 Q12 drive，否则必须预先规定最近舍入和误差/域外 HOLD，不能悄悄 clip。
- 执行语义：`hepta-neuron` 禁止 unsafe；当前 `NeuronInferenceControlPort` 只接受 feature 请求并返回 drive/prediction。需要实际 host/native port 或明确定义的版本化执行适配，把原前态、时间、参数和输出状态绑定在可 readback 的原调用中，不能在决定阶段额外偷发一个不受 pending 约束的 native 调用。[crate 边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/lib.rs#L7)、[control ABI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/inference_control.rs#L21)。
- 恢复语义：选择由完整已确认状态回执恢复，或由受限定的确定性整数还原器恢复，并在新记录合同中说明；journal reopen 不能重新 dispatch native 来猜原输出。初始化零向量也应有完整 canonical state identity；clock `initial` 要求非零 state digest，`restore` 要求独立已确认的 expected digest，不能从待恢复数据自身取得该信任锚。[initial](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/continuous_time.rs#L145)、[restore](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/src/continuous_time.rs#L225)。

因此，二维 HIA 是更直接的后续算法对象，却不是只添一个 enum variant 就完成的状态适配。若 root 将本轮下一门槛定义为“HIA 连续时间 cell 已持久执行”，应选择这一完整范围；Population 切片的通过不能代替它。

## 6. 一个可执行的有限验收范围（尚未运行）

测试宿主应使用 `codex-hepta-neuron` 的真实 runner、真实 `CellOwnerJournal` 和独立 witness，control/clock 使用可计数、严格返回固定回执的 fixture；不是只测新 enum 构造。建议只覆盖下列剩余风险，并运行现有受影响包的要求检查。原 crate 指定的测试入口是 `just test --locked -p codex-hepta-neuron`。[现有验证要求](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/413a482c43f976547cfae73f88b1509dc3eb0ffe/codex-rs/hepta-neuron/EXECUTION.md#L90)。

| 验收 | 必须观察到的行为 |
|---|---|
| 旧 V1 兼容 | 已有 Sparse 定义、旧日志与旧数值结果不被新格式重新解释；完成重开后 receipt/checkpoint 一致 |
| 两种 cell 同一 run 交错推进 | 第二 cell 实际进入第二 kernel；各自序号/私有状态独立，后一步真实消费自身已提交前态 |
| 提交与重开 | 两次有效提交后重开，typed state、receipt、版本和成本一致；恢复之后第三步与不中断执行一致 |
| 已完成重复 operation | 返还原 receipt；encoder、model dispatch 和 transition 计数都不增加 |
| 未决与不确定恢复 | 原请求 readback 能完成；没有原 receipt 或没有原 queue 测量则 HOLD；不重新 dispatch，保留真实成本和晚到 abstain |
| 前沿与身份不匹配 | 错 kernel/schema/参数、过期 snapshot 或 reset 前的 proposal 拒绝；源前沿改变不能沿用旧私有状态 |
| 明确有限支持 | 独立 shape、时间网格或 profile 超出首切范围时显式拒绝；不通过 padding/clip 假装支持 |
| 成本与导出 | checkpoint 成本来自真实第二状态；witnessed 导出是该状态对应的原 receipt/current owner，下一消费者能读到正确 typed state |

这是一个 functional ownership/recovery 资格，不是新 benchmark、学习收益或 RSI 证明。若选 HIA 方案，需在其实际 native port 接通后额外证明 native 输出至 commit/reopen 的字节接线，并单列实际调用与恢复调用计数；本次没有先行运行。

## 7. 关键源码 blob 身份

下列身份来自固定文件读回；六个共用文件在两个 ref 逐 blob 相同。

| 文件 | Git blob |
|---|---|
| `hepta-neuron/src/cell_types.rs` | `712fe850d16abeea3dc859827e0082bf3343c780` |
| `hepta-neuron/src/cell.rs` | `2ed26e46ec0628a227982d1a57d6879074138361` |
| `hepta-neuron/src/cell_inference.rs` | `6a3eca4f35dfe570c514836b5faf94dbc6fb665a` |
| `hepta-neuron/src/cell_owner.rs` | `71b69648a67b768e62dd9321e9ec14a43c4651a2` |
| `hepta-neuron/src/cell_binding.rs` | `669e52b01affd89b954d8ed099f8b097cf8ea488` |
| `hepta-neuron/src/cell_journal_codec.rs` | `ea797a9a92e0f24b3321c9f3789e3173c1b51c0a` |
| 研究 `hepta-neuron/src/runtime_types.rs` | `79eb64c6dbbcb8cf09f6178352fc73c626eae2f4` |
| 研究 `hepta-neuron/src/population_v2.rs` | `641633af99c0ea5e9a9df390c3330d788487ee95` |
| 研究 `hepta-neuron/src/continuous_time.rs` | `03b25e51dc4025824b7ad95ad2c66148bda1eb44` |
| main `hepta-types/src/cell_role.rs` | `b199071fc551314263d1904c537c83bae3e5084b` |
| main `hepta-neuron/src/cell_population.rs` | `a1a10837c47ce5a7dcd9bbeffdcd35d5faeb8de6` |
| main `hepta-neuron/src/cell_population_staged.rs` | `3a53ca07c61e3218626b5b0460f9d0cc8def4d85` |

所有路径在 repository 的 `codex-rs/` 下，除明确标注的研究合同。审查没有把 main-only 能力计入研究分支，也没有把数值研究完成计作产品接线完成。
