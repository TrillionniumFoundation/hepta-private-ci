# Sparse / HMCELL3 权重候选到下一任务消费：固定源码生命周期核查

## 1. 结论与证据边界

已有可复用的真实机制包括：固定 Cell definition / run 版本向量、同 live LedgerWriter 的参数提案提交、原 Cell 历史 frame resolver、完整 artifact CURRENT 重验、Supervisor 的持久 writer-handoff 协议和独立选择后的模块晋升。它们尚未在本次所读调用链里组成 Sparse/HMCELL3 的模型版本交接。尤其不能将成功参数 proposal 或 ACK 等同于模型采用，也不能把 Temporal 专用 split genesis 当成 Sparse 模型升级。

本次只读固定 PR8914 基线 2448f2b538120938a0441955357dc4666dc6ae40，以及比较 cut 8774b736d7b4a78eee98dd594f6e3f24c14e17d9。SOURCE_PINS.json 记录 35 个源码/文档对象、Git blob、精确来源及实际阅读范围；这不是对移动 main 的再次全量盘点，也不把搜到路径当作逐行审计。搜索时出现 bbe8…、d951… 仅作路径索引，结论仍回到上述固定 ref。没有修改生产代码、冻结候选或测试；本次新编译、新测试和新模型执行均为 0。

最小的后继目标应先明确语义：**新任务采用新的完整版本向量**，可沿新 RunStart / 新 run journal 的既有契约实现；**同一未结束 run 热换权重并继承状态**，还缺 Sparse 专用的所有权交接与迁移适配，不能用新开文件替代。

## 2. 当前 Cell owner 为什么不能直接换权重

| 对象 / 原语 | 已有行为 | 对权重升级的实际限制 |
| --- | --- | --- |
| CellDefinitionV1 | 一次绑定 bundle、runtime 选中元组、kernel、候选、schema 与资源界 | weights/head/manifest/generation 的更新需要新的完整 definition 身份 |
| CellOwnerJournalV1::open | 以原 admission 表校验 journal header、完整回放、独立 witness 和独占文件锁 | 改表再 reopen 不是恢复；原头不能就地改写 |
| CellPopulationRunV1 | private specs / versions；一个 run 消费一个完整且有序的版本表 | 没有 per-step definition 输入或同 run 参数替换入口 |
| admit / reset_at_frontier | admit 拒绝重复 scope；reset 要无 pending、提高 writer epoch并清 checkpoint | reset 保留原 definition，不是模型升级 |
| SparseCheckpoint::split_state_v1 | 对真实旧 checkpoint 生成确定性子状态 payload | 纯数值迁移，不写 journal、不发 witness、不授权；新配置不能借旧 checkpoint 的 config 身份 |
| propose_cell_update | 生成无权限候选并检查原上下文 | 不选择、不安装、不修改 live owner |

依据：[codex-rs/hepta-neuron/src/cell_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2448f2b538120938a0441955357dc4666dc6ae40/codex-rs/hepta-neuron/src/cell_types.rs)、[codex-rs/hepta-neuron/src/cell_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2448f2b538120938a0441955357dc4666dc6ae40/codex-rs/hepta-neuron/src/cell_owner.rs)、[codex-rs/hepta-neuron/src/cell_journal.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-neuron/src/cell_journal.rs)、[codex-rs/hepta-neuron/src/cell_population.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-neuron/src/cell_population.rs)、[codex-rs/hepta-neuron/src/sparse.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2448f2b538120938a0441955357dc4666dc6ae40/codex-rs/hepta-neuron/src/sparse.rs)、[codex-rs/hepta-neuron/src/cell_update.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2448f2b538120938a0441955357dc4666dc6ae40/codex-rs/hepta-neuron/src/cell_update.rs)。Sparse 的 validate_sparse_frontier 明确拒绝 prior.config 与当前 config_digest 不同；不能为了换模型而修改旧私有 checkpoint 身份。

公开的 parent_fence_receipt 是原 witness 下的只读回执。可变 fence_split_genesis、prepare/open/reopen_with_split_genesis 都位于 TemporalTraceConfigV2 专用实现。generic owner 内部确有校验/安装 parent fence 的 crate-private 机制，但没有被证实的公开 Sparse 模型交接入口；将它直接当作可调用的完整协议会遗漏目标 readiness、路由和恢复义务。

依据：[codex-rs/hepta-neuron/src/cell_journal_fence.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2448f2b538120938a0441955357dc4666dc6ae40/codex-rs/hepta-neuron/src/cell_journal_fence.rs)、[codex-rs/hepta-neuron/src/cell_owner_fence.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2448f2b538120938a0441955357dc4666dc6ae40/codex-rs/hepta-neuron/src/cell_owner_fence.rs)、[codex-rs/hepta-neuron/src/cell_population_genesis.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-neuron/src/cell_population_genesis.rs)。chain_audit 在固定 8774 复核了 population、genesis、journal fence 和 owner，结论一致，0 执行。

## 3. 实际 startup / producer 接线：已经有什么，仍差什么

Cell history loader 是真实 owner 恢复。CellSparseHistoryDescriptorV1::recover 打开原非空 journal / 独立 witness，校验路径与文件身份、冻结的全部 partition definitions 和预期 anchor，再用原 query 做 witnessed_plasticity_action。返回的是 Arc<Mutex<CellOwnerJournalV1<FileAnchorWitnessStore>>>；open_cell_history 将这个实际 Arc 交给 new_with_cell_history。它不是用一个当前 checkpoint 冒充旧 frame，也没有创建 MemoryCellModelPort。

依据：[codex-rs/hepta-agentd/src/plasticity_cell_descriptor.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-agentd/src/plasticity_cell_descriptor.rs)、[codex-rs/hepta-agentd/src/plasticity_cell_bootstrap.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-agentd/src/plasticity_cell_bootstrap.rs)、[codex-rs/hepta-agentd/src/plasticity_owner_bootstrap.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2448f2b538120938a0441955357dc4666dc6ae40/codex-rs/hepta-agentd/src/plasticity_owner_bootstrap.rs)。未来 serving 与 evidence resolver 若共享同一原 journal，必须共享同一 owner Arc，或经过真实停写交接；再次打开同一物理文件会遇到原独占 owner 锁，不能靠复制句柄制造第二 writer。

shared-terminal CLI startup 已经存在。main 的 shared descriptor 进入 config，runtime 打开本 Agent 的 CognitiveStore，再调用 SharedTerminalProcessBootstrapV1::compose，组成同一 learning sink、artifact owner、replay host 和受监督的 shared-terminal-owner。这里的 Memory 指 CognitiveStore 的认知存储，不是 HMCELL3 参数，也不是 CellOwnerJournal。

依据：[codex-rs/hepta-agentd/src/main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-agentd/src/main.rs)、[codex-rs/hepta-agentd/src/config.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-agentd/src/config.rs)、[codex-rs/hepta-agentd/src/runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-agentd/src/runtime.rs)、[codex-rs/hepta-agentd/src/shared_terminal_process_bootstrap.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-agentd/src/shared_terminal_process_bootstrap.rs)。不能继续把当前 cut 写成没有 shared CLI bootstrap。

另一个精确的接线边界：programmatic SharedTerminalRuntimeBootstrapV1::with_parameter_plasticity 已能附加原 resolver / policy / AnchoredPlasticityWriter / independent anchor。into_owner 在有此资源时附上 producer，运行时 State→AgentdLearningPlasticityProducerV1→原 bounded queue→ProposeParameter→learning.with_writer；snapshot、当前 witness / artifact 检查和同步提交都在同一 writer guard 下，无 await。这个路径是真实的。

但固定 8774 的 SharedTerminalProcessBootstrapV1::compose 仅调用 SharedTerminalRuntimeBootstrapV1::new，再 require_policy_host、送 activation handle、into_owner，没有调用 with_parameter_plasticity；其 deny_unknown_fields descriptor 也没有这些参数 owner 资源。因此**这个 CLI descriptor 路径尚未组合 parameter producer**，不能把 programmatic 可用自动算成该 startup 已启用。legacy plasticity descriptor 则另开 DurableLedger / snapshot 并构造旧 runtime；现有互斥门是正确边界，不能为组合功能直接再开第二 ledger。

依据：[codex-rs/hepta-agentd/src/shared_terminal_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)、[codex-rs/hepta-agentd/src/shared_terminal_parameter_plasticity.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-agentd/src/shared_terminal_parameter_plasticity.rs)、[codex-rs/hepta-agentd/src/plasticity_learning_producer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-agentd/src/plasticity_learning_producer.rs)、[codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs)。这是一条所读 compose 的结论，不是声称所有其他嵌入式 host 都不可用。

## 4. 可以复用的合法 host 交接协议

无需再造一个调度器或账本。现有 DurableWriterHandoffJournalV1 已把交接记录为 fsync、独占文件、单调阶段的协议：Prepared → AdmissionStopped → Drained → OldWriterFenced → Snapshotted → Migrated → Validated → NewWriterFenced → RoutePublished → Retired；中途可进入 Quarantined。Drained 必须有 outbox watermark、unknown_effect_count=0；后续不得改变 watermark 或重新出现 unknown effect。精确当前阶段重放幂等，不确定 I/O 会 poison owner。

有已确认进度时必须用 recover_at_least(file, independently_retained_checkpoint)，不能用没有反回滚最低见证的 legacy recover。这个 journal 只记录宿主已经独立观察到的事实，不会自己停止旧 Cell、改变路由、验证证据来源或复制模型。Checkpoint / nonzero evidence digest 也不是外部权限。底层原注释要求实际 domain writer 自己执行持久 generation fence；不能只把交接阶段推进到 OldWriterFenced 就声称旧 writer 已无法写。

依据：[codex-rs/hepta-supervisor/src/writer_handoff.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-supervisor/src/writer_handoff.rs)，特别是文件契约、create/recover_at_least、advance 与阶段验证。

模块晋升也有现成 owner：RuntimeModuleSupervisorV1::register_selected_shadow 消费独立验证返回的 VerifiedSelfEvolutionSelectionV1；进入 Canary 后 promote_after_writer_handoffs 要求所有 authoritative_domains 完整且唯一、相同 source/target module、原 predecessor/new generation 和 rollback predecessor 一致，每个 handoff 已可开放新 writer 且 unknown=0。随后才更新 registry active map。域集合改变必须走另行拓扑/初始化合同；不能遗漏旧 writer 域。rollback_verified 使用新的 rollback generation 恢复旧内容，不能复活旧 fence 身份。

依据：[codex-rs/hepta-supervisor/src/module_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-supervisor/src/module_runtime.rs)、[codex-rs/hepta-control-plane/src/module_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-control-plane/src/module_runtime.rs)。这些是已有可复用协议实现；本次未发现其到 Sparse/HMCELL3 Cell owner 的实际 effects adapter。Agentd 的 RuntimeTasks 并不因此自动具备任意 live topology replacement，仓内说明也明确保留这条边界：[docs/modules/runtime.agentd/TECHNICAL.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/docs/modules/runtime.agentd/TECHNICAL.md)。

## 5. 模型 bytes 到实际 forward 的原类型连续性

MemoryCellModelPortV1::from_bytes 已对真实 HMCELL3 和 manifest 校验：schema、model_id、generation、weights/head、encoder、preprocessor、source_set、input/hidden/output 维度、manifest digest、Q12 quantization 和 runtime state width。execute 再核原 request 的完整选中元组并调用实际 predict_q12。调用者仍负责 source freshness、runtime/device 身份和选择权限。替换 bytes 但沿用旧 manifest / head / definition 会被这些检查拒绝。

依据：[codex-rs/hepta-neuron/src/memory_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-neuron/src/memory_model.rs)；该文件在 2448 与 8774 同为 Git blob c56f0e472acdc7568bbb7776a7c528cddbc29997。已冻结 MemoryControl 候选补的是这个真实 port 到原 Cell inference.control 的适配，并保留原 frame；它尚未原生执行，不是新 startup owner 或 live adoption。

缓存消费者已有 RevalidatingCandidate。每次使用要给 owner 验证后的 CURRENT view，旧 frontier 必须是新链的真实 prefix、选中 manifest 必须逐项相同且仍 eligible。获取 view 或重验失败会永久关闭该缓存，必须显式重新加载；不能退回旧缓存。其 bounded read-only closure 本身不提供全局锁或 dispatch effects，宿主须在实际消费边界串行化 CURRENT 发布/使用。

依据：[codex-rs/hepta-learning-artifacts/src/pinned.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-learning-artifacts/src/pinned.rs)、[codex-rs/hepta-learning-artifacts/src/selection.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-learning-artifacts/src/selection.rs)。CellParameterBundleOwnerV1 的 CAS / rollback 同样是现有不可变 metadata 机制，不是物理模型安装：[codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2448f2b538120938a0441955357dc4666dc6ae40/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs)。

现有 CellSequence bridge 值得直接复用其所有权顺序，而不是再造旁路服务：原完整 Cell 准备→原 Assigned owner 检查→witnessed pending→独立 acquisition fence→FinalUse/真实数值边界→原 queue sample→原 recover/decide/commit。丢失 queue sample 时不合成成本、不重跑；已完成重试读原 receipt。其当前 Q24 sequence 投影和 bundle/profile 与 HMCELL3 是不同数值合同，不能直接借用为 Memory 权重采用证明。

依据：[codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)、[codex-rs/hepta-infer-worker-host/src/sequence_reader_host_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-infer-worker-host/src/sequence_reader_host_v2.rs)、[codex-rs/hepta-infer-worker-host/CELL_SEQUENCE_BRIDGE_V1.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-infer-worker-host/CELL_SEQUENCE_BRIDGE_V1.md)。

## 6. 最小下一实现应如何切分

### A. 优先关闭“下一新任务真的消费新 bytes”

可保持旧 run 完全冻结，在新的、真实授权的 RunStart 下选定新的完整 definition 表、创建该新 run 的 journal / witness，然后通过原 MemoryCellModelPort 和 Cell prepare/infer/decide/commit 实际消费。旧 run 与新 run 的 scope/run_id、文件映射、版本向量及原 history 都必须明确；给旧 run_id 换新文件不是恢复。若新 run 初始化空状态，这是明确的新 run 语义，不能写成旧状态连续迁移。

最薄的生产适配应放在已有 Agentd / infer-worker host 的 Cell serving owner 与当前 queue 调用链中，复用已有 model port、artifact owner、RunStart 认证、当前 lease/FinalUse 和原 Cell journal，而不新建 ledger 或独立学习服务。需要的实际代码职责是：

1. 在当前 host 组合中提供原 Cell owner 与冻结 definitions 的唯一句柄；history resolver 与 serving 不重复打开同一 journal。CellPopulationRun 自己私有持有 journal，不能假装它已经能从既有 Arc<Mutex<Journal>> 构造；应选择一个明确所有者，或在现有同步 Cell 原语上做持有该 Arc 的薄适配。
2. 通过已有选择/发布流程取得新模型 bytes、manifest、完整 runtime 元组及匹配 definition；每次实际使用前重验 CURRENT 与授权，不让 materializer 的私有结果或历史 proposal ACK成为 capability。
3. 把新 run 的 scope、version vector、journal/witness 和原 clock epoch 绑定到该 host 的既有 RunStart / recovery 映射。不能悄悄重定义某个旧 request digest 字段的含义。
4. 在真实下一任务调用点执行数值 forward，再把实际 output、选择、成本和原 frame 交回既有 Cell commit。仅导出一个无人调用的 loader 不算闭环。

这一步仍需要实现并原生验证；当前材料没有完整独立 selection / host 切换 / 下个任务消费的成功记录。positive002 的 opaque b"weights" synthetic proposal 也不能补足这些条件。

### B. 同一 run 保留状态热换模型另设严格切片

沿同一个 DurableWriterHandoffJournal / RuntimeModuleSupervisor，不另造协议。新增的关键是一个 Cell-specific effects adapter，实际完成并观察：停 admission→解决全部 pending/未知效果→持久关闭旧 writer→保留原完整 frame/table/witness→按显式迁移合同生成新状态或获准 reset→新 definition / bytes / manifest 一致性与恢复验证→新 writer fence→原子发布新路由→退休旧 writer。Sparse 专用持久源 fence / 目标安装以及这套 adapter 目前仍缺；不能调用 Temporal genesis 代替。

这一切片必须把模型/Cell generation、Agentd spawn generation、writer_epoch、source frontier、operation/request 身份分开绑定。它们语义不同，不能只都加一就视为匹配。原 Sparse checkpoint 的 config digest 若改变，不能复制到新 kernel 冒充迁移；初始状态或迁移后的状态都要在新合同下验证。

## 7. 锁、故障、撤销与重放必须保留的验收点

| 边界 | 需要证明的行为 |
| --- | --- |
| 单 writer | 同 logical scope 的旧/新 writer 不出现同时可写窗口；文件锁仅锁同物理文件，不解决两个不同路径的逻辑重复 owner |
| 锁顺序 | 现 proposal 是 live ledger guard 内读 Cell evidence；实际 Cell forward 不应持 Cell mutex 再等待 ledger mutex，避免反向锁序。同步数值/commit 不跨 await；先释放再走原 ledger 复核路径 |
| 完整表与原帧 | 原 operation/request 的历史仍由原 definition、原 input、原 frame 解释；新表不能重算旧输入来凑同 digest |
| Unknown / lost ACK | 未知 effect、未确认 writer fence、未确认新 route 都不得重试数值或默认采用；读取原 owner durable receipt，并保持旧/新权限状态区分 |
| CURRENT / lease 撤销 | 新 bytes 仍要当前 eligible、fresh view、当前 generation / deadline / FinalUse；缓存失败关闭，历史成功不能授予当前使用 |
| 重启 | 恢复同文件、同 witness、同 clock epoch、同完整表；用 independently retained handoff minimum拒绝回滚前缀 |
| 失败与回退 | 失败不重写为 NoUpdate；已提交但权限后来变化的 ACK仍保留原恢复信息。回滚恢复旧内容使用新 generation，不复活旧授权 |
| 成本 | 当前完整历史扫描、journal fsync、双 owner 重验和新 model decode 的实际 CPU/RSS/IO都要计入；功能通过不自动等于在线高效 |

现有 Agentd 已提供 generation / drain / admission 和原 RunStart 再认证：[codex-rs/hepta-agentd/src/state.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-agentd/src/state.rs)。这些功能可复用，但单纯 cancel future、drop model 或 mark_draining 并不等于完成 Cell writer 交接。

## 8. 本次可发布状态

- **只读确认的现有能力**：固定 Cell owner / typed history；programmatic same-live parameter producer；shared CLI bootstrap；artifact CURRENT cache；Supervisor handoff / selected module promotion；CellSequence 原 owner 消费桥。
- **明确未闭合**：该 shared CLI descriptor 的 parameter 资源组合；选中新 HMCELL3 到同 host 下一真实 Cell task 的 serving 路径；Sparse 同 run definition / checkpoint 迁移与实际 route handoff；真实 changed-model adoption 和收益。
- **冻结新候选仍未执行**：MemoryControl、materializer002，以及 Q12 profile001。profile001 总共九个拟测试方法，实际运行零个。
- **原 native gate 保持原身份**：positive002 / gate003 仍需先恢复 H、对账 UNKNOWN preparation、核全 diff 和保存旧 qualified ELF，之后才可按 root 批准的完整两项目 default test→scoped fix→fmt 执行。此审计没有启动、重启或替换该 job。

Q12 的独立覆盖勘误另存 COVERAGE_CLARIFICATION.json：half-grid 分支拟完整覆盖原 V3→V2→materializer 拒绝；non-grid clamp 仅拟覆盖 preflight 拒绝。已冻结测试不改，所有 native 数仍为零。
