# Hepta heterogeneous Cell owner：最小生产接入切片

## 结论与审计边界

现有 `CellPopulationRunV1` 的完整 cohort、操作身份、持久意图、writer epoch、source frontier、独立 witness 与冷恢复机制可以保留。接入第二种实际 HIA persistent state，需要同时贯穿 typed command、原生终态回执、持久 state 与只读恢复。当前定义、编码输入、模型输出、推理控制账本和 commit journal 都绑定 Sparse 数值语义，单改一个 state enum 无法完成这条链。

本轮先完成了一个有现成消费者的前置修复：共享 Cell journal 的 live append / cold replay 转换验证。原代码 8 个故障输入全部获得错误 live acknowledgement；6 个导致冷恢复 `JournalCorrupt`，另有 checkpoint 和 receipt scope 的 live/cold 不一致。新代码 **330/330 crate 测试通过、0 skipped**，随后 `just fix`、`just fmt`、`git diff --check` 均 exit 0；五文件字节与测试时相同，独立 review 无阻断发现。它关闭的是持久一致性缺口，不代表 HIA 第二种 state 已接入主线。

源码基线为 `e55140041978c97454b0ba0d66f7b6b833e97850`。本地 root checkout 与 Pocket4 独立 worktree 的原 journal、codec、owner 字节身份完全一致。父代理后续 canary 发布单独处理；本报告不把未读取的远端变更当作已审计。HIA MEM 参考为 cbae 冻结源码及本轮已经实际重编译、验证的 `hepta.hia.persistent-register-q24.v1`；c7828 对该冻结源码的绑定另有保存。

以下文件路径相对于 `hepta-private-ci/`。本报告依据源码和本轮真实执行，没有新增性能收益或 RSI 达成主张。

## 1. 当前真实调用链

| 阶段 | 具体代码 | 已有保证 | 第二种 state 的具体障碍 |
| --- | --- | --- | --- |
| 冻结 cohort | `codex-rs/hepta-neuron/src/cell_population.rs`，`CellPopulationRunV1::open` | 完整 host 选定表；1–1,024 个 cell；同一 agent/run/principal；保留顺序与完整版本向量 | 所有 `CellDefinitionV1` 仍需 Sparse config 与同宽模型配置 |
| 准备 | `cell.rs`，`prepare_cell_step`、`enter_cell_step` | 固定 snapshot、操作语义、输入与模型请求；历史完成操作直接返回原回执 | encoder 接收 `Option<&SparseCheckpoint>`；next sequence 由 Sparse checkpoint 推导 |
| 身份绑定 | `cell_binding.rs` | scope、definition、frontier、epoch、revision、前状态与输入；语义请求不因当前 revision 改变而成为新执行 | `state_schema_digest` 是非零身份字段，未充当 state codec / kernel dispatcher |
| 持久准入与时钟 | `cell_inference.rs`、`cell_population_staged.rs` | dispatch 前保存 intent；`host_queue_age_micros=None` 保留未知；实际 backend 边界记录原样时钟样本 | intent 是 `NeuronModelRequestV1`，没有 MEM command、输入 state bytes 与 native status |
| 实际 worker bridge | `codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs`，`SequenceReaderHostV2::dispatch_prepared_cell` | 先确认 ordinary request 已 Assigned 且无旧 control/worker 事实，再 Cell pending、授权执行、记录原队列样本 | 当前消费者是 `CellSequenceReaderV1` sequence feature 模型，并非 persistent register |
| 推理账本 | `hepta-infer-core/src/neuron_feature.rs`、`neuron_feature_journal.rs`、`neuron_feature_journal_codec.rs` | 请求/运行身份、drive/prediction 与成本的持久回执 | request、observation、DTO 没有 typed raw state、完整 native return、native rejection |
| 数值决定 | `hepta-neuron/src/cell.rs`，`decide_cell` | 由实际模型结果构造 `SparseTick`，运行 `sparse_tick`，校准并产生 policy receipt | 必须产生 Sparse checkpoint；在这里直接调用 HIA 会使恢复路径也执行 native |
| 提交 | `cell_journal.rs`、`cell_owner.rs` | snapshot/pending 对账；settle deadline；journal + sync；witness CAS；最后发布内存 state | V1 commit 保存 Sparse tick 与 receipt，没有任意 checkpoint bytes |
| 冷恢复 | `cell_journal_codec.rs`、`cell_inference.rs`、bridge 的 `recover_cell_step` | journal 纯重建 Sparse；pending 只读原 control + worker；完成操作不再触碰 source/issuer/worker | MEM 必须读取已持久化的实际终态帧，不能靠重跑 native 补齐 |
| 导出与历史 | `cell_journal_export.rs`、`cell_journal_history.rs`、`cell_journal_readback.rs` | witness 固定下的 snapshot/history；pending 与跨 frontier 混用拒绝 | snapshot 类型与 activation accessor 仍是 Sparse；MEM 需要 present/epoch/value 的独立语义 |

### 实际消费者边界

全仓 `CellPopulationRunV1` 引用中，目前非测试执行消费者是 worker-host 的 sequence bridge。`dispatch_prepared_cell` / `recover_cell_step` 没有 Agentd 普通运行链的非测试调用点，不能把 bridge 已实现等同于 Agentd 已激活 heterogeneous population。

`hepta-agentd/src/intelligence_product.rs::collect_neural_signal` 当前接受 `SparseConfig`、`SparseTick` 与可选前 checkpoint，直接调用 `sparse_tick`，只把结果 digest 放进 canonical port receipt。它不打开 `CellPopulationRunV1`，也不把返回的新 checkpoint 保存为下一轮 owner state。同名 `hepta-cell-population` CLI 是另一套 JSON / stateless affine 参考 cohort 消费者，不能替代此持久调用链。

`hepta-infer-worker-host` 正常依赖 Agentd，而 Agentd 对 worker-host 的当前依赖位于 `[dev-dependencies]`。直接提升为正常依赖会形成环。产品激活应由上层 host 组合 owner port，或在无环的共同层定义确实被两端消费的窄接口。

## 2. 类型与数值语义

`CellDefinitionV1.native: SparseConfig` 与 `runtime: NeuronRuntimeConfigV1` 经 `validate_native` 对齐 config digest、generation、head、normalization 和 state width。`CellOwnerSnapshotV1.checkpoint`、encoder 输入、`CellStateProposalV1.checkpoint` 与 tick 都是 Sparse 类型。模型两条输出是 drive/prediction；`CellDecisionReceiptV1.representation` 也是这两条通道，并非一般 kernel state。

| 项目 | 主线 Sparse V1 | 已验证 HIA persistent register V1 |
| --- | --- | --- |
| width | 5–256 | 1–64 |
| 状态 | temporal、activation、activity、threshold、eligibility 与绑定上下文 | generation、memory epoch、revision、request sequence、present、memory values |
| 数值载体 | `i64` Q24 通道和 Sparse arrays | `<8Q` unsigned header；`i32` Q24 值；合法计数器上限 `2^63−1` |
| checkpoint | 私有结构，确定性由 tick 重建 | `64 + 4 × width` 字节 |
| 完成输出 | 模型 drive/prediction 与 runtime/cost，再执行 host Sparse step | `80 + 8 × width` 字节：read-valid、read-epoch、实际后状态、实际 readout |
| 操作 | 统一 Sparse tick | WRITE、HOLD、READ、RESET；成功操作都推进 native revision |
| 拒绝 | 输入、owner 或 model 错误 | 明确 native rejection code，例如 occupied write、stale state、counter exhausted |

不能把 unsigned counters 塞进 ±8 Q24 feature，或把 memory values 伪装成 activation；这会改变范围、含义和恢复身份。`present=false` 与全零记忆不同；READ 的 validity、epoch 必须保存。READ/HOLD 虽可能保留记忆值，也会更新 native counter，不能当作无状态查询。

可复用的是冻结 scope、前状态身份、epoch、去重与发布顺序。新部分应是明确版本的 kernel 定义、typed state、typed command 和完整 completion，不能悄悄重定义原 V1 definition/request 域分隔。

## 3. 持久兼容：必须同时考虑两个层面

### Cell journal

当前 magic `HPTACJ03`，header 40 字节，journal 上限 64 MiB，frame 上限 131,072 字节。header 绑定初始完整表的 scope、definition、frontier、writer epoch 与顺序。重开必须使用原表；不能用 latest bundle 替换一项，也不能直接向旧表追加 MEM 后继续使用原 witness。

commit tag 0 保存 Sparse tick、receipt、cost 和时间，重放通过 `sparse_tick` 重建 checkpoint。tag 1 是 reset。旧 admission tag 2 可读，但队列测量未知；新 tag 3 显式保存可选测量，tag 4 保存实际队列年龄。未知成本不能恢复成零。

建议新 heterogeneous writer 使用明确新版本，例如 `HPTACJ04`，为新的 definition、operation、frame 域指定版本；名称属于实施设计，而非当前已存在 API。双读者继续按原规则读取 CJ03，CJ04 接受完整新表，旧 writer 明确拒绝新格式。旧 journal 不原位重编码；跨版本迁移由 host 显式完成生命周期转移，保留原 witness、frontier、旧状态到新表的关系。

新 commit 必须绑定前 state、kernel/ABI/实现版本、原 command、实际 status、完整输出帧、后 state 和原成本/时钟。恢复只解码并纯验证转换关系，不加载 `.so`、不重新授权、不执行 native。函数确定性不能代替“是否执行、实际返回、实际成本”的持久证据。

### 控制与 worker 账本

`NeuronFeatureRequestV1` / `NeuronFeatureReceiptV1` 和 `neuron-feature-v1|` 的 DTO 都是现有 feature profile。DTO 拒绝未知字段且事件有界；把 raw completion 加进 V1 后不能继续声称 wire compatible。

`neuron_microbatch.rs::execution_digest` 当前 v1 绑定 plan、request、head、drive/prediction，没有绑定 MEM status、header、readout。HIA 需要新的 typed operation profile 与完整执行身份。实际 native completion 先原样持久化，再交给 Cell owner，才能沿用“读取原 control + worker 两份账本”的恢复保证。

ordinary inference 的 token/resource reservation 与 Cell journal 的记录/空间预留是不同资源。`run_authorized_feature_v2` 不替 ordinary token owner 完成最终结算。新增 native rejection 必须区分“真实执行后已知拒绝”和“没有可靠终态”；后者保留 pending 与未知成本，不能自动退预算、填零或换一个 operation 重发。

## 4. 已落地的最小切片

本轮实现没有增加无消费者 `StateKernel` trait，而是先关闭现有 owner 的 live/cold 缺口。三个生产文件：

- `cell_journal_transition.rs`：纯 `validate_commit`，从固定 definition、前 snapshot、tick 与 receipt 检验并产生确定性 checkpoint。
- `cell_journal.rs`：先保留原 exact replay 快路径；新提交在 settlement 后、append 前调用验证，并用完整 `SparseCheckpoint::Eq` 比较实际 proposal state。
- `cell_journal_codec.rs`：冷重放调用同一验证，使用返回 state；原错误映射仍为 `JournalCorrupt`。

两个独立测试文件变化是 test module 注册与 8 个回归。每项修复后都检查完整 journal bytes、witness、live snapshot 不变，冷开成功、原 admission 保留 pending、revision 不增加。故障通过 crate 内部测试触及 private proposal；结论是内部实现/未来 adapter 的持久正确性问题，不是任意外部调用者可构造 private proposal。

原 `encode_commit`、magic、header 和 frame 布局未变。新增 scope/ppm 条件原本就在 decoder 的构造/解析中成立，所以不会收窄既有合法历史的接受集合。合法晚到结果先转 abstention，再检查；相同时间的第二次 settlement 幂等。live 多一次有界 Sparse 计算和完整状态比较，没有模型/I/O；本轮未测其延迟，不声称额外成本为零。

完整证据在 `../journal-transition-validation/README.md`、`RESULT.json`、`raw/`、`INDEPENDENT_REVIEW.md`。原版实际执行拆为 5 + 3 个行为失败；第一轮仅有测试宏导入编译错误，单独保存。全 crate 330 项通过后执行 fix/fmt，没有在 fmt 后重跑 Rust。

## 5. 下一轮真正 heterogeneous 的最小纵向验收

### 固定目标

在同一新版本完整 cohort 内运行两个实例：一个 Sparse cell、一个固定 width（例如 5）的真实 HIA MEM cell。仅支持已有 WRITE/HOLD/READ/RESET，先不叠加七谱系路由、在线结构搜索与新学习规则。保持 host 独占 owner、ordinary 资源授权、冻结 cohort 和 source frontier。

必须贯通以下四组代码；缺少任何一组，只能登记为 codec / transport 实验，不能登记为生产 heterogeneous owner 完成。

1. **有消费者的新类型和 journal。** 新 profile 的 definition、snapshot、command、completion 有明确 kernel tag / schema；保留 Sparse V1 reader。新 admission/commit 真正消费这些类型；history/readback 返回 typed MEM readout，材料界限包含完整 native state/frame，并保留既有 64 查询、1 MiB 的边界或明确修订依据。
2. **真实 dispatch 和原始终态持久化。** 在 ordinary Assigned、FinalUse、worker intent 与资源边界内提供 native profile。真实 `.so` 完成后原样保存完整 frame；Cell commit 消费已绑定回执。记录实际成本，区分确定拒绝和 uncertain；恢复永不重执行。
3. **对称 prepare/commit/recover。** prepare 绑定前 MEM state 与 command；纯 validator 验证实际 native 返回；commit 原样保存；恢复只读原两份账本并复验。Sparse/MEM 的 revision、epoch 独立，一个 cell 的完成不能结算另一个 cell 的 pending。
4. **真实 host 组合。** worker-host 中增加实际控制路径使用的 native bridge；在无 Agentd 依赖环的上层组合消费者。产品默认激活有单独验收，不因 bridge 编译通过就登记为已切换。

`hepta-neuron` 和 `hepta-infer-worker-host` 都声明 `#![forbid(unsafe_code)]`。不应为了直接 `dlopen` 删除约束。native FFI 应留在已获准 runtime / 隔离 runner，使用有界 typed request/response。这个外部边界仍需执行身份、deadline、真实成本与原终态落盘保证；“调用一个脚本”的空壳不能替代上述协议。

### 集成验收矩阵

| 情景 | 必须观察到的事实 |
| --- | --- |
| 生命周期 | 空态 → WRITE → HOLD → READ → RESET → READ；每步真实 native 调用数、state、present、epoch、readout 与 owner receipt 一致 |
| 混合 cohort | Sparse/MEM 独立推进，完整版本向量不变；错误 kernel/schema/scope/width/generation 在执行前拒绝 |
| 精确重放 | 同进程和新进程返回原回执；新增 native 调用数 0 |
| 原终态已保存、Cell 尚未 commit | kill 后只读原 native frame 并 commit；新增 native 调用数 0 |
| 执行过但无可靠终态 | 保留 pending 和未知成本；阻断重复执行、伪造完成、填零计量 |
| 输出不符合转换 | 一次真实 native 完成后注入错误 frame；状态/witness 不发布，调用证据与 pending 保留 |
| witness ack 丢失 | 原 journal/witness 对账，不生成新操作、不换版本、不覆盖 anchor |
| frontier/cohort 转移 | pending 阻断 reset；完成后显式生命周期转移；新旧 reader 拒绝错误表/格式，旧 CJ03 原日志仍可读 |

应复用现有 `cell_population_tests`、`cell_population_staged_tests`、`cell_journal_tests`、representation/export/history/readback 测试的 owner fixture。worker 侧扩展 `cell_sequence_bridge_behavior_tests.rs` 中已有 cold pending、实际边界时钟、取消 issuer 等待、原 two-WAL readback 情景，不能用只验证纯内存对象的新 owner 替代。

## 6. 仍开放的具体 blocker

| Blocker | 当前事实 | 关闭条件 |
| --- | --- | --- |
| 第二种 typed state 尚未进入主线 owner | 主线 state 字段仍为 Sparse | 同一 owner/cohort 实际提交 Sparse + MEM，并冷开 |
| native completion 尚未进入生产 control/worker ledger | 当前 feature profile 只有 drive/prediction | 保存完整真实 native frame，恢复不执行 |
| heterogeneous journal 兼容尚未实现 | CJ03 只存 Sparse tick | 新格式、旧读者、未知 tag、迁移和边界测试通过 |
| 产品 consumer 尚未激活 population | Agentd neural port 仍直接 Sparse step | 无依赖环的 host 真正调用 owner，产品层集成验收通过 |
| 异质方案端到端成本未测 | 本轮证明持久一致性，没有异质性能结果 | 报告实际 native、host 验证、持久化、排队、迁移与失败成本 |

本轮 native MEM 语义资格和独立云运行可作为第二 kernel 的入口材料；它们不替代主线事务和消费者接入。下一轮应以这一两实例纵向切片为 closure 单位，再扩展其余谱系。

## 固定来源索引

- [Cell 类型与 V1 proposal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-neuron/src/cell_types.rs)
- [CellPopulationRunV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-neuron/src/cell_population.rs)
- [准备与决定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-neuron/src/cell.rs)
- [原 journal 编码与恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-neuron/src/cell_journal_codec.rs)
- [实际 sequence worker bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)
- [feature request / receipt](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-infer-core/src/neuron_feature.rs)
- [worker 执行身份](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-infer-worker-host/src/neuron_microbatch.rs)
- [Agentd 实际 neural port](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-agentd/src/intelligence_product.rs)
- [Agentd 依赖边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-agentd/Cargo.toml)
- [HIA persistent-register 原冻结实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells/native_persistent_runtime.py)；本轮完整语义验证 amendment 另见 `cell-latest/research/cell_system_audit_20261223/persistent_frame_validation/`。

本轮 journal 修复的五文件最终全文、哈希、旧/新日志以 `journal-transition-validation/` 为准；上面 e551 链接用于引用原生产基线。
