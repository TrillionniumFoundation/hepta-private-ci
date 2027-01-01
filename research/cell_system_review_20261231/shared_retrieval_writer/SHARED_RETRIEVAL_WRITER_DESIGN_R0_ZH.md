# 共享 retrieval writer：最小组合补丁设计 R0

固定基线：`d9510860b5238cfa7aab6b9f272104bfba8c4d4d`。状态：**设计与原文件证据已准备，生产候选尚未写入，测试尚未编写/运行**。此片只解决检索 assignment 与原 shared terminal/intuition 使用同一活 LedgerWriter；不把默认 memory retrieval、Decision lineage、decoder、IID 或任务收益计入闭合。

## 1. 真实可复用的 owner 交接

原 process loader 只打开一次受 pin 约束的 learning owner，返回一个 Arc<IntuitionPolicyLearningSink>，将它同时交给 new_product policy host 和 SharedTerminalProcessBootstrapV1.learning。compose 消耗该 bootstrap，核 exact AgentdIdentity 与 runtime 已打开的本地 CognitiveStore owner，然后把相同 Arc 交 SharedTerminalRuntimeBootstrapV1；原 require_policy_host 最终调用 require_learning_sink，以 Arc::ptr_eq 核同一学习 owner。[bootstrap](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/shared_terminal_process_bootstrap.rs)、[实际指针校验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/intuition_policy.rs)

run_until_shutdown 在消费 config 之前已取出 process bootstrap、retrieval context/sink；把 context/sink 安到原 State OnceLock，之后打开/取得原 Memory，再 compose process owner。这一顺序允许配置阶段创建一个仅借用 learning Arc 的 retrieval adapter；**无需改 runtime 顺序，无需在 compose 后补一个新 owner 或打开文件**。[原 runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/runtime.rs)

## 2. 推荐最小设计：复用已有 sink，不新增 backend writer

### 2.1 cognitive_retrieval_learning.rs

将私有字段从 Mutex<LedgerWriter> 改为 Arc<IntuitionPolicyLearningSink>。保留原 public new(writer: LedgerWriter) 签名：把已经拥有的 writer 移进一个原 IntuitionPolicyLearningSink，再 Arc 包装；这仍只有原来的一把 writer 锁。新增仅 pub(crate) 的 from_shared(Arc<IntuitionPolicyLearningSink>)，只保存既有 Arc，不能由 wire/model 提供。

append_with_delivery_policy 继续生成完全相同的 episode/record identity、RetrievalAssignmentFact 和 append_retrieval_assignment_current 调用；唯一变化是通过原 with_writer 同步借用。不改事件域、digest、propensity、candidate/delivery 校验或 append predecessor 行为。不要在外面再加 Mutex，也不要把 guard 带进 async。

旧 String 错误兼容可保留既有 lock-poison 文案。注意这不等于已解决上层 ACK carrier，见第 5 节。

### 2.2 shared_terminal_process_bootstrap.rs

新增仅 pub(crate) 的构造交接方法，例如：

```rust
fn retrieval_learning_for(
    &self,
    identity: &AgentdIdentity,
) -> Result<Arc<CognitiveRetrievalLearningSink>, AgentdError>
```

实现依次调用原 require_identity(identity)、self.host.require_learning_sink(&self.learning)，然后以 Arc::clone(&self.learning) 调内部 from_shared。返回的是 adapter，不能返回裸 writer/guard，不能接收 caller 指定另一个 Arc、路径或 trust。

此方法不做 I/O、不读取新 ledger、不增加权限；compose 原逻辑保持。只能使用原 loader 已建立的、policy host 与 runtime 共享的实际 learning Arc。

### 2.3 config.rs

保留原 with_cognitive_retrieval_learning 和 with_shared_terminal_process_bootstrap 的互斥判断，全部原路径仍拒绝 standalone writer 与 process profile 混用。

新增明确 opt-in 的无 owner 参数方法，例如：

```rust
pub fn with_shared_terminal_retrieval_learning(self)
    -> Result<Self, AgentdError>
```

必要前置条件：

- 已配置原 CurrentMemoryRetrievalContext；不自动造 provider/engram/currentness；
- 已有原 shared_terminal_process_bootstrap；
- cognitive_retrieval_learning 当前为 None；
- 从该 bootstrap 的内部交接方法派生 adapter，并核当前 config identity；
- 重复启用失败；缺任何输入失败，不退回 standalone/new writer。

调用顺序明确为“附加原 current retrieval provider → 安装原 process bootstrap → 显式启用 shared retrieval”。这新增一个由原 owner 派生的安全组合分支；不删除旧互斥。原 runtime 已能消费这个配置，所以不需新 State 字段、wire 字段或 public carrier。

**不得顺便加入 objective_digest 等新等式并声称解决 causal mapping。** 当前 retrieval event 没有完整 Decision/run 映射；同一 ledger 只能证明同一 writer，不能证明同一 task/utility。该关系应作为另一个明确版本化 lineage 切片。

## 3. 精确拟改路径与原 blob

| 路径 | 固定原 blob | 计划变化 |
|---|---|---|
| codex-rs/hepta-agentd/src/cognitive_retrieval_learning.rs | 4f1b1376da8c068e643ca00d329d4e599771c7e9 | 私有存储改为共享原 sink；保留 new 与原事件字节；内部 from_shared |
| codex-rs/hepta-agentd/src/shared_terminal_process_bootstrap.rs | 2add4143971f286240a27e91f7cc6789435e311e | 只从自身原 Arc 派生 adapter，先原 identity/pointer 验证 |
| codex-rs/hepta-agentd/src/config.rs | 99170ecab726e935755579eb874d26a9481a8742 | 新显式 opt-in 方法；原互斥原样保留；必要新 test hook |
| codex-rs/hepta-agentd/src/cognitive_retrieval_learning_tests.rs | dade398e970aeb9d60077cd391b0077f22ac2ac5 | 原测试直接 .writer.lock()，须改为同步 with_writer 检查；保留五个既有断言语义 |
| codex-rs/hepta-agentd/src/shared_terminal_process_bootstrap_tests.rs | 479f89ebae722a62b42c1b591d3eef426bb10f13 | 原真实 reopen fixture 与 config 排斥/activation 用例复用；必要最小 test-only 访问 |
| codex-rs/hepta-agentd/src/shared_terminal_retrieval_learning_tests.rs | 新文件 | 原 same-owner/原 SQLite read/真实 journal/cold replay 的组合回归 |

预计核心生产变化可控制在约 100 行内；测试应按必要故障范围决定，不能为“少于500行”省掉真实 fixture。此估计不是已产生的 diff。runtime.rs、intuition_policy.rs、native CLI、ledger crate、schema/lock/Cargo 不属于本最小片的拟改生产范围。

独立目录的 base/ 保存上述五个既有文件的固定原字节；SOURCE_INDEX.json 另列只读依赖。DIFF_PLAN.json 给出方法与禁止变化，未包含可被误装成已测试候选的 source/ 目录。

## 4. 精确测试义务

所有结果现在都是 planned_not_authored。用原 real LedgerWriter/独立 witness/CognitiveStore/原 bootstrap fixture；允许原 test credentials，不把 synthetic credentials 当生产部署。

| 用例 | 原 fixture/动作 | 必须断言 |
|---|---|---|
| shared writer 实际一条链 | 原 Fixture::new(Writable)，同 Arc 派生 retrieval adapter；先原签名 Decision，再 assignment，再原签名 Outcome/合法后续 Decision | 所有记录在同一 ledger identity、正确前驱链和 witness；原 runtime Snapshot 可见 assignment；不存在第二 journal |
| 真实检索正例 | 使用 Fixture.source 的现存 CognitiveStore 写入原 SourceDraft/MemoryDraft；原 current-context test provider；实际 context read_with_retrieval_context_and_learning | exact owner/revision/content hash、原 delivered subset 与 serialized context digest；原 shared owner 能读此 assignment；零 model/Observer/physical dispatch |
| 原互斥保留 | 原 standalone sink 与 process bootstrap 双向配置；再测新 opt-in | 旧两种冲突仍拒；缺 context、缺 bootstrap、重复 opt-in 拒；配置失败不写 ledger/witness |
| 错 owner/pointer | 原 bootstrap identity 改 generation/agent，或内部 fixture 中 host 与 learning 来自不同真实 owners | 原 require_identity / Arc::ptr_eq 拒；两边文件/frontier 原样，activation 不冒 readiness |
| exact retry A-after-B | 原 retrieval request A → 后续不同 assignment B → A exact retry | 原 A sequence/event/chain 返回，disposition IdempotentReplay；当前 frontier、ledger/witness bytes 不新增；changed A 拒 |
| 当前 source 漂移 | 原 HNMF MutatingOwnerContext 或切换 generation；真实 SQLite source 在 awaited provider 中改变 | 原 context 仍按原边界拒；不把先前 assignment 当物理投放；不 fallback 旧 context |
| 真实 cold reopen | cancel 并 join 原 runtime，drop config/state/host/adapter/所有旧 Arc；通过原 loader + 原独立 witness floor 重开同文件 | 旧 Weak 升级失败；所有链和 exact A 可见；同文件并发第二 writer 仍拒；不重置 floor，不新 trust，不把同进程对象重开称 OS restart |
| witness 失败 | 原 WitnessMode::ReadOnly，引发真实 after-ledger commit witness 失败 | owner 保留真实 durable record；不得宣称无提交/重派；当前上层 String 错误不算 receipt carrier 闭合，按第5节记录 |

原五个 retrieval tests 直接访问 sink.writer；结构变更若不迁移这些读取，会真实编译失败，不能仅增加新 tests。原 process tests 已证明重复加载同 durable owner 被锁挡、真正 local Memory compose、NotReady 与 Closed；应扩展这些既有事实而非换成 mock owner。[原 retrieval tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_retrieval_learning_tests.rs)、[原 process tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/shared_terminal_process_bootstrap_tests.rs)

原 Fixture::starting/for_objective 和 WitnessMode::{Writable,ReadOnly} 已存在。复用原 HNMF fixture 时应把所需种子数据 helper 参数化为已有 store/owner，不能再打开另一 Memory 作为被测 owner。[原 shared fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/shared_terminal_runtime_test_support.rs)、[witness helper](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/native_terminal_owners_test_support.rs)、[HNMF fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_context_hnmf_tests.rs)

## 5. 已证实的额外边界：ACK 在旧上层被扁平化

原 retrieval sink 将 ProductionLedgerError 转为 String；context core 随后把该 String 折成 RetrievalLearningUnavailable，成功的 AppendReceipt 也不进入返回的 context。原 writer 的 IndeterminateAfterLedgerCommit 本有 receipt，但当前调用链不会把完整 receipt/intent 交给 consumer。[sink](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_retrieval_learning.rs)、[core 423–475](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_context_core.rs)、[原错误类型/commit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-learning-ledger/src/production.rs)

所以共享 writer 小片只能关闭“同 owner 存储组合”，不能顺便宣布“所有 append 后失败事实已保留到调用者”。不能用旁路 Map 缓存 ACK 作为新事实 owner，也不能重复 retrieval 重新构造已变输入来补原 receipt。

若目标扩大为 consumer receipt 闭环，必须追加明确内部 typed error/ack carrier、完整原 assignment intent 保留与实际 admission error consumer；旧 wire 只有 Error code/message 时，需审查如何以新版本或既有真正等价 recovery 通道交付，不能悄改 V1 wire。这个扩展涉及 cognitive_context_core.rs、cognitive_context.rs、state_control.rs/协议实际 error 映射，超出本三生产文件组合片。本设计把它留为显式待审依赖，不伪造完成。

## 6. 此片完成后仍保留的义务

原 colocated native CLI 仍是 context_query: None；要启用真实读取，后续必须取得显式 bounded 原 query、current retrieval provider 和原 request 绑定。retrieval assignment episode 与 native request/run/Decision 仍要显式 join；既有 published_context_digest ↔ owner_context_digest 只是连接原事实的入口。不得从 digest 重建 query，也不能新造 source/observer。

capture 仍每 request 一个不可变 response；后续 delayed correction producer 走原独立签名 Outcome/线性 predecessor 和持久意图，不能覆写原 response 或重派模型。decoder/IID、cost/unknown reservation、原绝对 deadline、普通默认 registry 与 RSI 不属于此片资格。

## 7. 实施前后记录

实施时先对上述五个 before blob 与当前被测父字节做 guard；所有候选保存在独立目录，真实 gate 由 hia/root 统一串行执行。遵守根 AGENTS 的 just fmt / just test -p codex-hepta-agentd 与既有 Bazel glob；不直接 cargo test、不改 Cargo/lock/CI、不新增 include_bytes。只有真实测试完成后才标 passed。本 R0 没有执行上述命令。
