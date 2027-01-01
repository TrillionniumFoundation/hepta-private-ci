# Retrieval 提交事实与 ACK 状态：只读恢复路径审计

## 1. 结论与范围

**可以复用原 LedgerWriter 的历史查询机制，恢复完整的已持久化 RetrievalAssignmentFact、原 predecessor 和原提交回执；当前产品路径还没有 RetrievalAssignment 专属查询入口，也没有把已知提交事实穿过所有异步失败边界。** 所需改动是有界的只读入口与版本化结果传递，不需要第二个 ledger、writer、模型或旁路登记表。

“完整”必须限定为原 Ledger 中实际保存的学习事件。现有桥把候选身份压成摘要，未保存原 query/limit、原 RetrievalAssignmentObservationV1 全量、上下文正文或进程内 plan lease，不能仅凭该事件恢复这些内容，更不能恢复上下文的当前使用资格。

主审计固定在 4a5867e73cb34d5ce532768e6c295c4739046b57；关键底层文件与既有 d9510860b5238cfa7aab6b9f272104bfba8c4d4d 源索引一致。全部文件身份及定位见 [RETRIEVAL_ACK_RECOVERY_SOURCE_INDEX.json](RETRIEVAL_ACK_RECOVERY_SOURCE_INDEX.json)。本文没有修改生产代码、没有执行 Rust 或模型，也没有把正在独立实现的共享 writer 候选算成已发布能力。

## 2. 已核实的真实调用链

| 层 | 固定源码中的行为 | 恢复含义 |
|---|---|---|
| 适配器 | cognitive_retrieval_learning.rs 以 owner、body_generation、request_id 派生 episode/record ID；调用 append_retrieval_assignment_current，最后把 ProductionLedgerError 转为 String | IndeterminateAfterLedgerCommit 中的结构化 receipt 丢失 |
| 核心读取 | cognitive_context_core.rs 423–475 在完成当时的 owner/currentness 检查后，把 assignment 与最终 delivered 子集提交到 blocking worker；两个错误分支都折成 RetrievalLearningUnavailable；成功 receipt 也被丢弃 | 完成写入后的成功或失败知识均未返回上层 |
| 最终上下文包装 | cognitive_context.rs 在 core 返回之后，仍重新读取 retrieval/ranker 状态，生成 authenticated plan，复核原 owner cut 并登记进程内 lease | Ledger 成功后仍可能无法发布上下文；不能用通用错误覆盖已知提交 |
| State 控制入口 | state_control.rs 在 await 后先 refresh_generation、再检查 readiness，然后才匹配读取结果 | 代次或 readiness 失败可以先于结果处理返回，从而再次丢失提交知识 |
| 控制 socket | control.rs 将 AgentdError 统一变成 request_rejected 字符串；序列化、64 KiB 检查、write_all/shutdown 都在业务调用之后 | 即使所有业务检查成功，客户端也可能收不到回执；字符串不是恢复协议 |

依据：[适配器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-agentd/src/cognitive_retrieval_learning.rs)、[core](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-agentd/src/cognitive_context_core.rs)、[包装层](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-agentd/src/cognitive_context.rs)、[State](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-agentd/src/state_control.rs)、[socket](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-agentd/src/control.rs)。

另外两个边界不能忽略：

- spawn_blocking 任务在接收其结果的 future 被丢弃后仍可能完成。某次只读查询暂未找到记录，不等于原任务已取消或永远不会提交。
- context_exposed 与 published_context_digest 是原 Ledger 的事件字段。查询应原样返回这些字段，不能据此宣称 wrapper、socket 或真实模型消费已完成。模型定义本身也要求另由 inference journal 证明真实 attachment。

## 3. 原 owner 已有的基础

[historical_append.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-learning-ledger/src/historical_append.rs)已经实现 Decision、Outcome、Credit 的历史查询，内部顺序可直接复用。RetrievalAssignment 是 owner-native 事实，不是 AuthenticatedDecisionV2；不能把它塞进 Decision 查询或补造外部 Generator 凭据。可复用顺序如下：

1. 从现有 backend 借用已验证 core，经原 record_by_id 索引找到记录。
2. 读取原 backend frontier 与独立 witness，并调用既有 validate_witness_state。
3. 对完整 expected event 调用纯 prepare，只接受 IdempotentReplay 且匹配原 record；没有 apply、append 或 witness advance。
4. 返回既有 HistoricalAppendReceiptV1，保留 ledger_binding_digest、原 sequence/event/chain 身份和读取时 witness。

它明确区分 WitnessAcknowledged 与 LedgerCommittedUnacknowledged。合法落后一条仅允许报告最后一条已写 Ledger、尚未获 witness 确认的事实，不能将其升级成 ACK 或新学习资格。poisoned witness 当前不可读；查询不能修复它。只有原 owner 既有关闭/恢复生命周期重新建立可读视图后，才可继续查历史。

历史查询返回的 AppendReceipt.disposition 按既有合同为 IdempotentReplay；这是历史身份描述，不表示执行了一次 append。原 sequence、event_digest、chain_digest 仍是原记录的值。较晚记录推进 head 后查询 A，应返回 A 的 predecessor 和身份，而非当前 head。

以下接口不能代替该路径：

- append_retrieval_assignment_current 即使针对相同事件也属于提交路径，落后一条时可以 advance witness，因此不能用于本次只读恢复。
- writer.records/snapshot 会复制整段历史，且不能仅凭这些公开数据代替 witness 核验。
- ack_only_recovery.rs 是独立授权、会写 witness 的 qualification-only 接口，不是本次 RetrievalAssignment 历史查询，也不应借用其名义补 ACK。
- ContextPlanningHostV1 的既有 BTreeMap 是短期上下文 lease；它不跨重启，也不是学习提交事实的持久来源。

依据：[production.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-learning-ledger/src/production.rs)、[原索引与纯 prepare](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-learning-ledger/src/ledger.rs)、[ACK-only 的明确限定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-learning-ledger/src/ack_only_recovery.rs)。

## 4. 最小内部接口建议

以下均是拟议接口，不是固定主线已实现的 API。

### 4.1 Ledger：只增加一种历史事件入口

建议在尚小于 500 行的 historical_append.rs 中扩展，直接使用其现有私有 helper，避免在已超过 800 行的 production.rs 中增加另一套历史逻辑：

~~~rust
pub struct HistoricalRetrievalAssignmentV1 {
    pub assignment: RetrievalAssignmentFact,
    pub predecessor: Digest32,
    pub receipt: HistoricalAppendReceiptV1,
}

pub fn historical_retrieval_assignment(
    &self,
    expected_ledger_binding: Digest32,
    record_id: &StableId,
    expected_episode_id: &StableId,
) -> Result<Option<HistoricalRetrievalAssignmentV1>, ProductionLedgerError>;
~~~

实现先核原 backend.binding，再经 historical_record 查唯一原记录，要求事件种类和 episode 相符。完整 assignment 只从该原记录克隆；调用现有 historical_receipt 对原事件作纯 canonical replay 核对，并返回原 predecessor。没有调用者 snapshot、没有重新构造 writer，也不查询 current active 集合来抹去历史。

返回值是历史数据，类型或公开字段本身不是签发证明、当前学习凭据或 adoption token。若调用者已保留原完整 intent，必须按原 canonical 语义比较；不能只比较 record ID。没有保留原 intent 时，这个入口恢复的是“该原 owner 在此身份下实际保存了什么”，不能凭空声称已与丢失的完整外部请求逐字段相等。

### 4.2 Agentd：借用原共享 writer，保留提交知识

在共享 writer 候选冻结后，恢复入口从同一个 IntuitionPolicyLearningSink 的 Arc 调用 with_writer。该闭包同步完成只读查询，返回 owned 历史值；Mutex guard 不跨 await，不重新开文件或新建 ledger。

新 typed append/helper 应在进入 blocking worker 前保留原 key 和由既有 bridge 产生的完整 canonical assignment。对这种仍持有原 private intent 的恢复分支，在同一 writer 借用中取得历史值后，必须将完整 assignment 与该原 canonical intent 比较，拒绝冲突；只有 key 的查询则仅返回 owner 实际保存的事实，不命名为 ExactMatched。结果至少区分：

| 情况 | 应保留的知识 |
|---|---|
| 尚未调用提交入口的输入/锁失败 | 本次尚未提交的原因；不对同身份既有历史作全局断言 |
| 返回 Ok(AppendReceipt) | 已知原提交与完整 intent |
| IndeterminateAfterLedgerCommit | 已知 Ledger commit 的完整 intent/receipt，witness ACK 未获确认 |
| join 失败、future 丢弃或其他未能定位提交边界的错误 | 原查询 key 与“提交状态未解决”；不能写成未提交 |

只给已明确携带 receipt 的分支标注“已知提交”。ProductionLedgerError 还有其他错误；不能因为它不是 IndeterminateAfterLedgerCommit 就概括为必然未写入。

core、外层 context wrapper、State 的新版本路径都应携带这一 typed knowledge。后续 plan、owner cut、代次或 readiness 失败继续关闭上下文发布，同时保留原提交事实。旧 String 接口可以作为明确的兼容适配继续存在，不能把改名后的 String 当作已修复的恢复协议。

## 5. 最小版本化外部接线

### 5.1 先区分真实 wire 版本

实际控制类型是 AgentdRequest / AgentdResponse，当前外层 AGENTD_CONTROL_SCHEMA_VERSION 为 **2**，请求、payload 和 CognitiveContextSnapshot 都严格拒绝未知字段。现有 CognitiveContext 只接受 query、limit；其成功 snapshot 没有 learning receipt 字段，通用 Error 也只有 code/message。

因此不能给旧 snapshot 偷加字段，不能把 JSON 塞进 message 让客户端猜，也不能仅改变一个错误字符串就宣称 wire 支持恢复。建议新增可协商的方法族，例如 CognitiveContextWithLearningV1 与 CognitiveRetrievalCommitStatusV1，分别承载新 typed read outcome 和只读历史查询；这些后缀是**新增方法合同版本**，不改变原外层 schema=2 或既有方法/字段。新 capability 只在对应原 owner 接线可用时声明。

依据：[真实协议定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-agent-protocol/src/lib.rs)。

### 5.2 Status 请求与结果

查询请求区分本次 envelope.request_id 与 original_request_id，区分当前服务进程的 envelope.spawn_generation 与原 original_body_generation。服务端 owner 必须来自当前已认证的 Agentd 身份，不接受调用者指定另一个 owner 后去查其记录。旧 record/episode ID 沿原派生规则计算，不能换成新的域而查询不到旧记录。

强恢复还需固定 expected_ledger_binding，防止把另一个 ledger 的同名事件当原写入。外部 caller 应在原提交前从受信任 host composition 取得并保留该 pin；如果现有外部 client 尚无这个能力，这是新方法接线的显式前置缺口。不能在失败后任选一个 ledger 再把其返回绑定补成“原绑定”。

建议只读结果为：

| 结果 | 精确含义 |
|---|---|
| NotObserved | 此次原 owner 查询未找到记录；不是永久未提交，更不是允许 retry |
| Historical | 完整原 assignment、原 predecessor、原 append 身份、读取时 witness 和 WitnessAcknowledged / LedgerCommittedUnacknowledged |
| Unavailable / Conflict | witness 不可读、身份/绑定不符等；不能转成 NotObserved |

历史 query 不执行 retrieval/ranking、context revalidation、append、witness advance、模型 dispatch 或 context lease 登记。可设计为原 live owner 在 Running/Draining 下的 reconciliation 入口，不要求新工作 admission_open；但仍保留实际 owner、spawn/current-generation 和 fenced 检查，不能借“历史”绕过 serving 身份。较晚正常 head 推进不应使原 A 历史身份失效。

响应必须显式说明它没有可用上下文和使用许可。原 snapshot 的 8 KiB context 限制不变，恢复 metadata 不进入模型上下文注入路径。协议整体仍受 65,536 字节的 newline JSON frame 限制；原事实最多 512 个候选摘要、512 个 legal 索引、各 16 个 selected/delivered 索引，需用真实最大 profile 做新 wire 的有界序列化测试，不能截断候选后仍称完整。

### 5.3 无法从 V1 追溯补齐的请求关系

原 cue_digest 不是直接 query digest。[owner adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-memory/src/cognitive_retrieval_adapter.rs)先把 query digest、snapshot vector、objective、approved context、profile 等用于 cue，再保存 cue 的摘要。[Ledger bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-learning-ledger/src/retrieval_assignment.rs)只保留摘要、候选摘要及索引等事实。

完整 query/limit/request_id/snapshot/read/ranker/retrieval 绑定确实存在于 cognitive_context.rs 的 request_binding_digest，但它在 core 的 Ledger append 之后才计算，留在进程内 lease 中。它不是原 RetrievalAssignmentFact 的一个耐久字段。

所以最小恢复可以准确说明“此原学习事件已提交、其 ACK 状态如何”，却不能保证恢复原外部 ControlRequest 的全量逐字段身份或原上下文正文。若以后要求更强的请求关联，需在新的显式版本中、原提交之前，把完整请求绑定写进正式持久合同；不能把旧 support_digest 改作新用途，也不能事后在旧事件上宣称存在该绑定。这不是本次只读恢复的必要扩大范围。

## 6. 状态与时序不变量

1. **写入事实与可用上下文分离。** 后续授权失效可以禁止使用 context，但不能把已知 Ledger commit 改写成未提交。只读恢复返回事实，不重建短期 lease。
2. **历史 ACK 与新 ACK 分离。** witness 落后一条时，仅报告 LedgerCommittedUnacknowledged；没有 witness 写入、没有重新 admission。
3. **原身份与当前 head 分离。** 取原 record 的 predecessor、sequence、event/chain digest；查询时 head 前进属于正常情况。
4. **原 body generation 与 lifecycle epoch 分离。** 当前代码用启动 body_generation 派生检索身份，不能用后来的 current_generation 代替。
5. **未知与未提交分离。** future 丢弃、join 失败或暂未发现记录均不足以授权重放。原 blocking worker 可能随后完成。
6. **历史时间与当前权限分离。** 查询不重用旧 acquired_at/lease expiry 来冒充当前时钟，不调用原 query 的逻辑重新生成 assignment。真正使用记忆、训练或 effect 继续走各自的当前 owner 校验。

## 7. 必要测试与关闭条件

仅建议以下六组新的行为测试，不重复既有整套回归；当前尚未编写或执行。

| 测试组 | 真实 fixture 与故障 | 必须满足的关闭条件 |
|---|---|---|
| 1. 已写 Ledger、witness 失败 | 复用真实文件 fixture，将原 witness 以只读句柄重开，触发 IndeterminateAfterLedgerCommit；原 poison 状态查询先拒绝，经正常 owner 生命周期重开后查询 | 完整原 intent/receipt 保留；状态为 LedgerCommittedUnacknowledged；查询前后 ledger/witness 原字节完全相同 |
| 2. A 后有 B、身份冲突 | 原 A 后追加 B，再查询 A；另查错误 ledger binding、episode、owner/body/request 派生身份；已有完整 intent 时替换候选或 delivery 字段 | 返回 A 的原 predecessor/sequence/digests；冲突不借用 B 或当前 head；精确 intent 不以仅 ID 相等通过；无追加或 witness 更新 |
| 3. 提交后上下文失败 | 在真实 SQLite + sink 流程中，使 wrapper 的 currentness/plan 或 State 的代次检查在 append 后失败 | context 关闭，typed 提交知识仍保留；历史 query 不调用 retrieval、ranker、Memory read 或模型 |
| 4. 异步取消与晚完成 | 暂停原 blocking worker 在 writer 调用之前，丢弃原接收 future，查询一次 NotObserved，再放行原任务并查询 | 后一次发现同一原事件；前一次缺失不触发重试；仅原任务产生一条记录；不建立旁路 Map |
| 5. 冷恢复与历史非活跃性 | 原唯一 owner 真正关闭后，从同一原 ledger 和独立 witness 正常恢复；复用已有撤回/失效历史 fixture 语义 | 可恢复原历史事实而不恢复 context lease；不能从查询结果取得训练或 adoption 权；坏 witness 不回退初始化 |
| 6. 严格版本化 wire | 原 V2 legacy round-trip 保持；新 capability/method/result round-trip、未知字段拒绝、512 候选最大 profile、socket 回执丢失后独立 status | 旧方法形状不变；新 frame 有界且完整；原查询键与本次 request_id 不混用；status 不重复 append/retrieve/dispatch |

已有可复用基线不是空白：[cognitive_retrieval_learning_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-agentd/src/cognitive_retrieval_learning_tests.rs)已有针对历史 exact retry 在后续追加后保持原身份及拒绝改内容的测试；[historical_append_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/codex-rs/hepta-learning-ledger/src/historical_append_tests.rs)已有真实 poisoned witness、正常重开后 unacknowledged 历史，以及当前撤回不抹去历史的测试。这些是固定源码中的现有测试，本轮没有重跑或据此报告新的通过数。新增测试应针对 RetrievalAssignment 和 Agentd 异步/协议交接缺口，不能仅复写这些旧断言。

## 8. 建议实施顺序

第一切片仅新增 Ledger 的只读 retrieval 历史入口及实际文件反例测试。第二切片在已冻结的共享 writer 结果上增加 typed 内部 carrier，贯穿 core、wrapper、State 的提交后失败。第三切片再新增协商后的 wire 方法和明确的历史 DTO，完成丢 socket 回执后的真实客户端查询。

每一切片都能独立审阅；无须让临时 Map、另一个 writer 或伪造当前上下文承担恢复职责。只有新增原生测试与外部 wire 集成实际通过后，才能宣称对应闭合。本报告仅证明现有源码中可复用的路径与缺口，执行数和生产改动数均为 0。
