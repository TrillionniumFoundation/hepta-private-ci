# Phase 4：Cell-Sparse 历史资格迹接入 Agentd 的真实依赖

固定源码基线：babf43ee70f29270bc89db8b8c0dc7796c5d0bf3。已读取实际 production loader、resolver、runtime、Cell run owner、学习 ledger、普通 Outcome 和时钟接口。结论：现在不能用约 500 行的单一 adapter 完成真实端到端闭合；缺少可持久核验的 Cell 动作关系和共享 owner 消费视图。本轮不发布新生产接口，不把增加 delegation 计作闭合。

## 1. 已存在的构造链与断点

全部路径、固定 Git blob 和源码链接见 [PHASE4_SOURCE_INDEX.json](PHASE4_SOURCE_INDEX.json)。下表的行号属于上述固定基线。

| 已有构造或调用 | 实际语义 | 连接缺口 |
|---|---|---|
| main.rs:166–175 -> load_plasticity_process_bootstrap_v1 | 显式 descriptor + digest 激活已有 opt-in 塑性路径 | 并非全仓没有 producer 或 bootstrap |
| plasticity_process_bootstrap.rs:202–213,332–384 | NeuronDescriptorV1 只描述 Sparse journal/segment chain、SparseConfig、scope/objective、数值 checkpoint anchor；恢复后直接创建 Arc<Mutex<SparseJournal>> | 没有 Cell journal header、完整 Cell scope、operation/request、原 commit frame、action relation 或原 Cell owner handle |
| plasticity_owner_evidence.rs:188–203,352–375 | dynamic resolver 持有 SparseJournal，current_eligibility 读取当前 checkpoint；acknowledged anchor 只是既有 Sparse 链的前缀约束 | 不是延迟 feedback 对应的历史动作资格迹 |
| plasticity_host.rs:205–249,611–638 | V1 query/receipt 包含目标、artifact/ledger head、window、dataset、generation、层/参数、数值信号 | 没有 action 或 Cell source 身份，不能从 eligibility_digest 倒推出原动作 |
| cell_population.rs:45–49,200–211 | CellPopulationRunV1 按值私有持有 CellOwnerJournal；只暴露当前 witnessed_checkpoint | phase 3 的 witnessed_sparse_eligibility_history 目前只能通过原 journal 的 &mut 借用调用；没有生产 resolver 的原 owner 接线 |
| plasticity_runtime.rs:122–132,183–193,299–309 | 塑性 runtime 独占 DurableLedger，ArtifactRegistry 按值保存 | 不能直接借普通 outcome 的 LedgerWriter；snapshot clone 不会自动看到后续 CURRENT/frontier |
| intuition_policy.rs:82–118；config.rs:474–492 | 普通决策/terminal 路径共享同一 Arc<IntuitionPolicyLearningSink>，内含唯一 Mutex<LedgerWriter> | 不能为塑性另 open 同一个 ledger，也不能用另目录替代刚写入的 outcome |
| cell_split_owner.rs:1–10；CELL_SPLIT_OWNER.md | 编排和失败关闭 ledger 已有，startup 不安装真实 split ports | Sparse 学习接线不会自动闭合 migration/CAS/fence/route/FinalUse |

## 2. 一个必须避免的具体错误

CellWitnessedCheckpointV1.shared_frame_anchor 是整个共享 journal 的当前 frame head，包括其他 partition（cell_journal_export.rs:25–27,85–88）。它不是该动作的 commit_frame_anchor。即使目标 partition 的 numerical checkpoint 未变，另一 partition 的新提交也会推进 shared head。

因此，动作 A 之后提交 B，再读取 A 的 current witnessed checkpoint，不能将返回的 shared head 当成 A 的历史查询锚点。正确来源必须是同一原 owner 在 A 的 fresh commit 边界保留的精确帧，或由该 owner 在有界重放中派生出的 A 原提交帧。exact retry/recovery 必须复用 A 的原映射，不能补入后来 head。Cell 数值 checkpoint digest、Cell frame chain digest、旧 Sparse journal checkpoint anchor 必须继续保持不同含义。

Phase 3 的 private-field CellHistoricalEligibilityV1 已正确约束数值提取；它的 clone 仍是历史观察，不是保持当前性或签发学习许可的凭据。不能新增 from_snapshot/from_public_checkpoint 来绕过原 owner。

## 3. 最短新合同：先把原动作和 Cell 提交真正联系起来

下面名称是设计建议，不是已实现或已注册 API。新合同应是显式版本，保留旧 Sparse-current V1 的原语义。

| 必要字段组 | 谁产生 | 谁核验/如何消费 |
|---|---|---|
| journal_header_digest、完整 CellScopeV1(agent/cell/run/principal)、operation_id、semantic_request_digest、exact commit_frame_anchor | 原 Cell owner 从实际 fresh commit 或有界历史重放派生 | 同一 owner 在学习消费时重放并检查完整当前独立 witness；不接收调用者自证的历史 struct |
| checkpoint_digest、definition/bundle、source_frontier、writer_epoch、model/generation、selected Cell candidate | 原 commit receipt、typed checkpoint、冻结 definition table | Cell resolver 对照原 source 与本次选中 artifact/参数映射；拒绝错 kernel、错 generation、源撤回或换表 |
| decision_record_id、episode_id、decision_event_digest、run_snapshot_digest、原 decision support、实际 action/候选身份，以及 Cell candidate -> action 的映射政策摘要 | 原 Agentd 决策/动作 owner 与既有 LedgerWriter 的真实记录；映射关系由已有独立签名角色证明 | 对照当前 active Decision、原 Cell receipt 和映射政策；不能把 run_id、Cell operation_id、外部 action_id 因字面相等而视为同一身份 |
| 原 action receipt、action_us、clock owner scope、clock_domain_digest、boot_digest | 真正执行该 action 的 owner；这里的 action 可以是声明的纯数值决策边界，但必须明确其因果目标 | 对照实际 action/feedback/可用时点和 cutoff；Cell tick 时间不得替代 effect dispatch 或 commit 时间 |
| outcome/credit record/event、对应 episode/action relation、冻结 dataset 与 correction/revocation cut | 现有 Observer/Allocator/Evaluator 和唯一 LedgerWriter | 通过该 writer 的当前 active projection、read_dataset_records、revalidate_dataset_snapshot 与独立 witness 读取；纠正/撤回后失效 |
| 当前 Cell witness head、ledger witnessed head、artifact registry head/当前所选版本、NDU projection head | 各既有 owner 在消费边界读取 | 形成有明确版本域的 owner evidence set；历史 source identity 与本次 currentness observation 分开，签名/coverage 必须覆盖这次实际集合 |

建议先完成单 Cell、单原动作、单已认证 Outcome 的闭环，再增加批量。CellHistoricalCheckpointQueryV1 的四项查询键已存在；不要发明另一套弱化 identity 的查询对象。新 PlasticityOwnerEvidenceQueryV2 需要显式 source kind（LegacySparseCurrent 或 CellSparseHistory）以及 action/source relation 身份，不能自动 fallback。其 receipt/canonical evidence-set 域也需同步版本化，使 Generator coverage、Observer 和 Evaluator 签名不能沿用旧 V1 的不含动作绑定语义。

现有 q24_to_q32、weighted_modulator、broadcast mapping 和参数边界算术可复用；需要改变的是来源关系与当前性验证，不是重新写塑性数值核。

## 4. 现有真实 owner 的借用路线

### Cell owner

CellPopulationRunV1 已持有正确 journal；历史查询应在该同一 owner 的短同步 &mut 借用内完成。查询不推理、不写 journal、不恢复 witness。不要 cold reopen 一个第二 owner，也不要把读回快照装入新的 SparseJournal。

SequenceReaderHostV2::dispatch_prepared_cell（cell_sequence_bridge_v1.rs:66–151）与 recover_cell_step（158–181）是已有真实 acquisition/control/readback/commit 桥，当前接收 &mut CellPopulationRunV1<W>。它跨 await 借用 run，因此不能简单把一个 std::sync::MutexGuard<Run> 藏进 long-lived sync resolver 并跨 await 持有。后续接线应在这个现有 run 的串行所有权边界安排查询，或使用同一宿主的请求队列；不得再创造一位 journal writer。

### 学习 ledger

IntuitionPolicyLearningSink::with_writer 已提供短同步闭包，且不允许 guard 逃到异步 I/O。LedgerWriter 已有 snapshot、witness_frontier、verify_active_decision_binding、read_dataset_records、revalidate_dataset_snapshot、freeze_dataset。其 backend 私有并可能是 Durable 或 Segmented，不能为了满足塑性旧签名暴露或重新 open DurableLedger。

下一个真正入口是塑性 admission 的 owner-native V2 读取形态：在 with_writer 闭包里从该 writer 读取有界数据和 witnessed frontier，完成本次 admission 所需校验；不接受调用方构造 LedgerSnapshot 作为权威。现有 resolve_agentd_plasticity_admission_v1/propose_agentd_plasticity_v1 硬要求 &DurableLedger（plasticity_host.rs:646–653,725–734），这是需要实际改的接口点。

### Artifact / CURRENT

ArtifactRegistry 是 Vec/BTreeMap 的 Clone（registry.rs:30–36），只负责 lineage/eligible 分类，没有 selection/activation 操作。loader 把它 clone 给多个 resolver，不能据此声称观察到另一个 owner 的后续 CURRENT。

应借现有 LearningArtifactOwnerService / 原选择 owner 的当前观察，不创建新的 registry owner。签名和候选材料的异步准备完成后，消费边界再次核对真正的所选版本、registry head、源权限及 ledger correction/revocation。现有 shared_terminal_runtime.rs:247–257,369–419 已演示“异步 Memory I/O 不持 ledger mutex；每次重新取 clock 并借原 writer revalidate”的可复用顺序。

## 5. 时钟不能合并

| 时钟 | 真实来源 | 用途 |
|---|---|---|
| checkpoint_monotonic_micros | Cell 输入 tick / 原 run 保留的 Cell clock epoch | 重建该 checkpoint 的数值时间，不证明 effect 执行 |
| action_us / outcome_us / available_us | 实际 action/feedback owner，并带 owner_scope + clock_domain + boot | 延迟 credit、cutoff 和资格迹衰减；跨 boot/domain 需拒绝或有明确转换证据 |
| Agentd native Unix milliseconds | SharedTerminalClockV1::NativeMilliseconds -> authbus_ingress::now_ms | ledger/artifact 签名有效期；在 async 后和获得原 owner guard 后重新采样 |
| Memory grant seconds | 原 Memory owner | 原 source grant 有效期，不把秒/毫秒/微秒机械换算成同一因果时钟 |

RealTimeActionV1/RealTimeFeedbackV1 数值类型已存在（real_time_credit.rs:142–156），但其文档明确 owner attestation 仍需外部提供。NativeTerminalObservationV1/NativeTerminalCaptureBindingV1 已绑定真实 terminal、Decision 和 source（native_terminal_capture_protocol.rs:42–62,121–136）；这些现有类型没有 Cell commit 来源，也没有上述 monotonic action clock。不能把它们直接改名当成 Cell action relation。

## 6. 下一次实际改动的最短顺序

1. 在原 Cell run 的真实 commit 与原 Agentd Decision/action 边界建立有界、可重开的关系；原 receipt 和精确 frame 必须由原 owner 派生。先补 lost ACK/exact retry/跨 partition 推进后的原 identity 恢复，动作映射缺失时拒绝学习。
2. 让塑性 admission 从同一个 IntuitionPolicyLearningSink/LedgerWriter 读取当前活跃记录、dataset 与 witness；同时使用实际 artifact/current-selection owner。保留 raw DurableLedger V1 的现有兼容入口，生产新路径显式使用 V2。
3. 加入绑定原 run 的 CellSparseHistory resolver 后端，复用 phase 3 owner query 和既有参数信号算术；以一个实际原动作的延迟 Outcome 走到 proposal owner 的持久提交。只有此真实路径与故障测试完成才算 phase 4 闭合。参数 adoption、split 切流和下一普通调用消费属于随后独立 gate，不由 proposal receipt代替。

这三个步骤不是新增三个服务。它们应使用已有 Cell、Decision、Ledger、Artifact、NDU 和 proposal owner 的身份与借用边界。

## 7. 必需验收反例

- A 原动作后发生 B/其他 partition 提交，A 的延迟反馈仍只读取 A 的 trace；当前 shared head 不能替代 A frame。
- 相同数值 checkpoint 来自另一 cell/run/principal/definition 时拒绝。
- action/Decision/episode/Cell operation 或映射政策被替换时拒绝。
- 缓存历史结果后 witness 变化/回滚/源 epoch 变化时按合同重新核验并拒绝失效来源。
- Cell tick 与 action_us 不同或 boot/domain 不同，不能自动代换；未来 available_us 超出 cutoff 不能泄漏。
- ledger correction/revocation/unlearning、artifact selection 或 source grant变化使准备好的 proposal失效；startup clone不能维持旧许可。
- 原 outcome/credit commit ACK丢失仅做历史reconcile，不再dispatch动作。
- Temporal/ProgramCell checkpoint仍不能进入Sparse eligibility适配。
- 冷重开必须恢复原journal/witness/关系，不创建新owner来制造“成功恢复”。
- split child换definition/owner/route时不能继承parent action relation或将shadow/genesis等同生产接通。

状态：production code changed = 0；new owners/unchecked evidence constructors = 0；scientific/provider launches = 0。此为下一实际改动的边界和依赖审计，不是已实现 phase 4。
