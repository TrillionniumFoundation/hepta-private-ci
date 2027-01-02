# 共享 retrieval learning writer：最小实现 R0

基线固定为 `d9510860b5238cfa7aab6b9f272104bfba8c4d4d`。本片只落实已经审读的三生产文件方案：**检索 assignment、原 intuition host 和 shared terminal runtime 可显式借用同一个原 LedgerWriter**。候选共 7 个 Rust 文件，新增 576 行、删除 37 行；其中生产改动为 51 行新增、14 行删除。没有向 main 写入生产源码。

**状态：authored_not_compiled_pending_root_review。** 七个候选均已创建 Git blob 并逐字回读相同。隔离目录中原五文件的 Git blob 身份核对通过，`git diff --no-index` 实际运行。启动真实 `git apply --check/apply` 前执行器断线，CreateProcess 返回 transport disconnected / recovery timed out；该命令没有启动，不能算通过。本地 rustc/cargo/rustfmt/just 均不存在，Rust 编译、Rust 测试、fmt、模型、provider/science 调用均为 0。

## 实际改变

| 文件 | 实现与约束 |
|---|---|
| cognitive_retrieval_learning.rs | 私有 Mutex<LedgerWriter> 改为 Arc<IntuitionPolicyLearningSink>；原 public new(LedgerWriter) 签名保留，只把同一个 writer 移进原 sink；新增 crate-private from_shared；append 仍构造原事件，并同步调用原 append_retrieval_assignment_current |
| shared_terminal_process_bootstrap.rs | crate-private retrieval_learning_for(&AgentdIdentity) 先做原完整 identity 比较，再调用原 host.require_learning_sink 的 Arc::ptr_eq 检查，只克隆自身的原 learning Arc；不接 caller 的 writer/path/trust |
| config.rs | 新增显式 with_shared_terminal_retrieval_learning()：必须已有 current retrieval provider、已有 process bootstrap、尚未配置 retrieval sink；不接受新 owner 参数 |
| cognitive_retrieval_learning_tests.rs | 原 5 个 standalone/idempotency 用例改用原 with_writer；另补共享 Arc exact replay 与真实只读 witness 回归 |
| shared_terminal_process_bootstrap_tests.rs | 原 fixture 保留真实 Signing 对象供后续原签名 Decision；原用例保留，挂接新 sibling 测试模块 |
| shared_terminal_retrieval_learning_tests.rs | 4 个真实 owner/config/SQLite/cold/漂移回归，其中配置拒绝用例含 5 个独立场景 |
| shared_terminal_retrieval_learning_test_support.rs | 对 caller 传入的实际 CognitiveStore 写入一条来源与一条 memory，构造原 Lane C snapshot/engram fixture；没有替代数据库、ledger 或 owner |

原 `with_cognitive_retrieval_learning` 与 `with_shared_terminal_process_bootstrap` 方法逐字未改，因此旧 standalone/process 双向互斥保留。原 compose 及 loader 后续源码逐字未改。原 episode/record identity、assignment 字段、propensity、append_current 的 exact retry 和 witness 规则均保留。[原 sink](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_retrieval_learning.rs)、[原 bootstrap](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/shared_terminal_process_bootstrap.rs)、[原 config](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/config.rs)

配置顺序是：真实 current retrieval provider → 原 process bootstrap → 新显式 shared retrieval opt-in。原 runtime 本来就在消费 config 前取出 context/sink，再把它们交给 State，之后把实际已打开的本地 Memory 交给 bootstrap.compose，所以没有增加 runtime 状态、异步锁或第二 writer。原 with_writer 的闭包同步结束，guard 不进入 await。[原 runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/runtime.rs)、[原 sink/指针校验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/intuition_policy.rs)

## 新测试义务已经落成源码，尚未执行

1. **signed_chain_and_sqlite_assignment_survive_all_old_owner_drops**：原 fixture 先在真实 LedgerWriter 写签名 Decision；由原 process loader 恢复它；同一个已配置 sink 记录实际 SQLite HNMF 检索结果；检查完整返回 item 的 id/revision/text/hash、published_context_digest、原前驱；再由真实 native runtime 写后续签名 Decision。cancel 并 join 原 runtime 后 drop config/state/host/adapter/context/Memory；检查旧 Weak 全部失效，用已观察到的真实末次 ACK 更新独立 retained floor，保持原 signed trust 与文件路径，再用原 ledger loader 重开原文件。原 assignment 在 signed B 之后仍返回原 A receipt；改写 A 拒绝；原 Ledger/witness 字节不变；Memory 重开后读出原文本。
2. **shared_adapter_replays_exact_assignment_after_signed_owner_progress**：原 Fixture、真实同 Arc writer，typed assignment A→原签名 Decision B→相同 A；验证整个 AppendReceipt（只将 disposition 变为 IdempotentReplay）、snapshot/frontier、ledger/witness 字节，拒绝同身份改变内容。
3. **shared_adapter_error_does_not_erase_record_after_real_witness_failure**：使用原 WitnessMode::ReadOnly 实际文件，append 返回原 String 错误；从原 writer 和真实 runtime Snapshot 看见已经 durable 的唯一记录；witness 不升级、不授 ACK，重复尝试不增加记录。这是对既有事实保留的回归，**不是 structured consumer receipt 已闭合**。
4. **shared_opt_in_preserves_required_inputs_and_both_legacy_exclusions**：缺 context、缺 bootstrap、重复 shared opt-in、standalone 在 process 前、standalone 在 process 后共 5 场景全部要求拒绝，learning 文件不变。旧入口即使拿到同一个原 adapter，也不能绕过旧互斥。
5. **adapter_derivation_rejects_changed_identity_and_a_different_original_writer**：错 agent、错 generation、另一个合法真实 Fixture 的 host 与当前 learning Arc 不同均拒绝，两边 learning 文件均不变。
6. **source_drift_before_shared_assignment_keeps_learning_bytes_unchanged**：原 current provider 在原最终验证中向实际 SQLite source 追加一条来源，导致原 owner cut 不再当前；要求原 Conflict 返回，assignment 尚未写入 learning 文件。

旧 5 个 standalone 用例保留，原 bootstrap 的 3 个用例也未删除。SQLite 来源及 policy fixture 使用合成测试材料，signer 使用原 fixture 的测试密钥；这不证明生产 evaluator、真实用户任务或收益。[原 HNMF fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_context_hnmf_tests.rs)、[原真实 owner fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/shared_terminal_runtime_test_support.rs)、[原恢复 loader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/shared_terminal_process_ledger.rs)

冷恢复用例是**同进程对象关闭并重开原 Ledger/Memory 文件**，没有宣称 OS 进程重启，也没有把本片扩大为 artifact service 的完整冷恢复。恢复中的独立 frontier 使用原 native runtime 已返回的真实 ACK；不从新的账本 head 猜一个 floor，不创建新 trust，不抹去未确认调用。

## 静态集成检查与待执行门

- 七个候选 Git blob 全部逐字回读一致；完整 transport 含每个 before、after、unified patch、SHA256/Git blob。
- 原五基线在隔离目录实际按 Git blob 计算核对相同；补丁只影响列明七路径。
- 原 config 两个互斥入口及 bootstrap compose/loader 的受保护代码段逐字相同。
- 原 Agentd Cargo.toml 没有 direct pretty_assertions dependency。本片使用显式 std::assert_eq，沿用该 crate 原断言语义，不为测试引入 Cargo/lock 改动。
- 原 BUILD.bazel 使用 codex_rust_crate；原 defs.bzl 的默认 lib_srcs 为 src/**/*.rs。两个新 sibling 文件由现有 glob 纳入，没有新 include_bytes/include_str/额外 compile_data。[BUILD](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/BUILD.bazel)、[宏](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/defs.bzl)、[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/Cargo.toml)
- `VERIFY_SHARED_RETRIEVAL_WRITER_PATCH.py` 随包提供。它只在新临时目录恢复固定 before，核 Git blob，实际 git apply --check/apply，然后逐字核七个 candidate；不执行 Rust、模型或 provider。由于执行器断线，这个脚本目前也未执行。
- 后续门为原工作区的 `just fmt`、`just fix -p codex-hepta-agentd`、`just test -p codex-hepta-agentd`，遵循原仓库执行顺序及最终候选字节绑定。不能用本静态报告替代门结果。

## 明确保留的缺口

1. 原 retrieval sink 将 ProductionLedgerError 转为 String；context core 再转为 RetrievalLearningUnavailable。成功的 AppendReceipt 也不进入 context 回复。此次共享 writer 没有改变这条 V1 合同，**已提交的完整 receipt/intent 向 consumer 传播仍未闭合**；失败不能被解释为没有写入。[原消费路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_context_core.rs)
2. 原 native CLI 的 context_query 仍为 None；本片不凭空构造 query/current provider，也没有把 opt-in 自动安装到默认 CLI。
3. retrieval assignment 的 episode 与 Task/Run/Decision 的 episode 仍需明确映射；同 writer、正确链前驱和 published_context_digest 不自动证明任务因果关系。
4. delayed correction producer、观察 decoder、IID/校准律、h/attempt/paid/unknown/deadline 的 live owner 消费仍按已发表审计分开推进。
5. 本片不声称七细胞全域资格、HIA 资格、RSI 闭合或任务收益。下一步应先完成该独立候选的真实 Rust 门，再处理上述有明确原事实入口的后续合同。
