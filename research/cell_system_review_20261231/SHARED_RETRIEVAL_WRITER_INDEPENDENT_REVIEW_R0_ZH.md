# 共享 retrieval writer R0：独立源码审查

## 结论与资格边界

对固定 R0 的三个生产文件、四个测试/fixture 文件，以及原 owner、runtime、检索、恢复和构建路径的独立审查，**没有识别到必须修改候选才能继续验证的具体类型、借用、可见性或 owner 归属错误**。该结论支持把原样候选送入真实构建与测试门；不等于已编译、已通过测试或已具备生产资格。

本次实际完成的是 GitHub 原文回读、UTF-8 字节/SHA256 比较、逐段源码审阅，以及 V8 中的 unified patch 上下文精确重建。执行器离线，`git apply`、Rust 编译、Rust 测试、rustfmt、Clippy、Bazel 执行均为 **0**。没有启动模型、provider、科学实验或新 writer，没有更改候选、工作树或分支。

## 1. 固定输入与实际字节核验

基线固定为 `d9510860b5238cfa7aab6b9f272104bfba8c4d4d`。审查对象为 transport Git blob `f5f66abbd80c45d66b051566dedde2c86acbea61`：

- UTF-8 长度：309,163 字节。
- SHA256：`3f8408250c9638e594e09657d238b5e1239df04bc20b4249495c288eccd8fbe3`。
- 独立从固定 commit 取回五个既有文件：原 Git blob 与 transport 声明一致，全文与 before 逐字相同。
- 独立从 Git blob 取回七个候选：全文与 transport candidate 逐字相同，长度与 SHA256 一致。
- 七个补丁逐项核原上下文、hunk 行数及重建输出，均精确得到 candidate。此项是字符串上的差异一致性核验，**不是 git apply**。
- 实际差异合计新增 576 行、删除 37 行；前三生产文件新增 51 行、删除 14 行。

每文件身份、已核参考源码和具体核验方法保存在 [SHARED_RETRIEVAL_WRITER_INDEPENDENT_FINDINGS_R0.json](SHARED_RETRIEVAL_WRITER_INDEPENDENT_FINDINGS_R0.json)。原作者的候选及执行前状态见 [SHARED_RETRIEVAL_WRITER_IMPLEMENTATION_R0_ZH.md](SHARED_RETRIEVAL_WRITER_IMPLEMENTATION_R0_ZH.md)。

## 2. 同一 writer 的生产接线

`CognitiveRetrievalLearningSink` 的私有状态从 `Mutex<LedgerWriter>` 改成 `Arc<IntuitionPolicyLearningSink>`。原 public `new(LedgerWriter)` 保留签名，只把传入的唯一 writer 移进原 intuition sink。新增 `from_shared` 是 crate-private，不接受路径、快照、trust 或另一个构造 writer 的接口。

append 仍构造同一 retrieval event、同一 episode/record identity 和完整 delivery 字段，再调用原 `with_writer(|writer| writer.append_retrieval_assignment_current(assignment))`。闭包内部没有 await、第二次锁借用或异步任务；它返回拥有值的 Result，writer guard 在闭包退出时释放。调用者此前的 `spawn_blocking` 边界保留。[固定原 sink](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_retrieval_learning.rs)、[固定 with_writer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/intuition_policy.rs)

原 `with_writer` 持有的是 intuition sink 自己的 Mutex。该实现没有把 caller 提供的 snapshot 当原 owner，没有重开 learning 文件，也没有增加旁路 Map。共享 Arc 只增加同一对象的引用，不生成一个能够并行提交的 LedgerWriter。

bootstrap 新的 `retrieval_learning_for` 依次检查原完整 `AgentdIdentity` 与 `host.require_learning_sink(&self.learning)`。后者原实现使用 product learning Arc 的 `Arc::ptr_eq`，因此“相同 agent/generation、相同 trust 文本、另一个实际 writer”不满足归属要求。返回 adapter 只克隆 bootstrap 内的原 learning Arc。[固定 bootstrap](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/shared_terminal_process_bootstrap.rs)、[固定指针校验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/intuition_policy.rs)

这些检查证明此接线选中了原 owner；它们没有额外证明 caller 的检索内容、任务 lineage 或物理动作时钟。原 `append_retrieval_assignment_current` 的幂等与 witness 合同没有被替换。

## 3. 配置顺序及原 runtime

新的 public `with_shared_terminal_retrieval_learning()` 只允许已有 current retrieval provider、已有 process bootstrap、尚无 retrieval sink 的配置。它没有 owner 参数，不能通过该入口传入独立 sink。

独立逐段比较确认下列原方法字节未变：`with_cognitive_retrieval_learning`、`with_shared_terminal_process_bootstrap`、`with_intuition_policy_host`、`with_shared_terminal_runtime`、`with_plasticity_runtime_bootstrap`。bootstrap 从 `compose` 开始直至 loader 结束的原文也完全未变。因此：

- standalone retrieval 先配置时，process bootstrap 继续拒绝；
- process bootstrap 先配置时，旧 standalone retrieval 入口继续拒绝；
- 已配置的 intuition host 不能被之后的 public builder 静默替换；
- 新 opt-in 不制造 current provider，也不使缺少真实 provider 的 CLI 自动可用。

这里的“双向互斥”指原 **standalone retrieval / process bootstrap** 两种配置；不能据此扩大为所有历史 runtime builder 的全局新不变量。[固定 config](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/config.rs)

原 runtime 在消耗 config 前取出 context、retrieval sink、intuition host，把它们交给 State；随后把实际已经打开的本地 Memory Arc 交给 process bootstrap.compose。该顺序已具备新 adapter 的落点，无须新增 State 字段或 runtime owner。compose 仍检查真实 Memory 的 owner agent，复用原 native runtime 的 readiness/admission 路径。[固定 runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/runtime.rs)

opt-in 自身不重新调用 provider；它配置时不提交 assignment。实际检索仍由原 core 在 awaited provider 返回后核 binding、重验 Memory owner cut，再进入 learning append。这是配置资格与每次实际消费资格的分工，不能把配置时 provider 曾有效当作永久有效。

## 4. 六个新增用例的实际覆盖范围

下表描述源码中已经写出的真实操作与断言。**六项都尚未运行。** 原 standalone 五个测试只迁移锁访问方式，断言语义保留；原 bootstrap 三个测试没有删除。

| 新用例 | 源码实际操作与断言 | 不能外推的结论 |
|---|---|---|
| shared_adapter_replays_exact_assignment_after_signed_owner_progress | 原 fixture 的真实 writer：assignment A → 原 Generator 签名 Decision B → 完整相同 A；核整个原 receipt、snapshot/frontier、两文件字节；同身份改内容拒绝 | 尚未证明真实运行通过；没有新增任务 lineage |
| shared_adapter_error_does_not_erase_record_after_real_witness_failure | 原只读 witness 文件令 advance 失败；原 writer 和 native Snapshot 仍见唯一已落盘记录；witness 不变，重复调用不增加记录 | String 错误仍未携带完整 ACK；Snapshot 不是独立 witness 当前性证明 |
| signed_chain_and_sqlite_assignment_survive_all_old_owner_drops | 原签名 Decision → 真实 SQLite HNMF 检索 assignment → native runtime 的后续原签名 Decision；关闭全部旧 owner，再按原 ACK 恢复同一 Ledger/Memory 文件 | 同进程对象恢复；没有 OS 进程重启，也没有完整 artifact 冷恢复 |
| shared_opt_in_preserves_required_inputs_and_both_legacy_exclusions | 缺 context、缺 bootstrap、重复 shared、standalone 在 process 前/后共五场景拒绝，learning 字节不变 | 合成 provider 不是生产 currentness 实现 |
| adapter_derivation_rejects_changed_identity_and_a_different_original_writer | 错 agent、错 generation、同 agent/generation 的另一真实 fixture host 均拒绝，两边文件不变 | 不代表所有所有权攻击面均已验证 |
| source_drift_before_shared_assignment_keeps_learning_bytes_unchanged | provider 在原尾端 current 检查中真实追加 SQLite source；原 cut 重验返回 Conflict，learning 文件不变 | 不覆盖 append 后漂移、task cancellation 或 ACK 丢失后的 wire 恢复 |

### 4.1 关闭重开的 owner 检查

原 Fixture 没有自定义 Drop。helper 把 root/config/registry/source/Signing 移出后，未保留的 state、learning、runtime owner 等字段按 Rust 所有权规则销毁；接着移除 config 中原 fixture 的 host 引用。保留的 Signing 只含原 verifier/principal/key fixture，不含 writer。

主要用例在实际 owner task cancel 并 join 后，显式 drop handle、state、config、sink、context、Memory，并断言旧 host/sink/Memory 的 Weak 已无法升级。原 loader 随后成功重开同一 writer 文件本身也是待执行的排他性断言；运行时与恢复后的第二次打开都要求拒绝。这些源码操作足以表达“释放旧 owner 后重开”的测试义务，没有用新路径另造成功 ledger。[原 fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/shared_terminal_runtime_test_support.rs)

恢复 floor 使用 native runtime 实际返回的末次 `AppendReceipt`；descriptor 保留原 signed trust 和原文件路径。它不是从新读的 ledger head 猜测 ACK。该 fixture 会重新写 host descriptor 来传入已观察的 ACK，但不改原 ledger/witness 文件。

恢复后，对原 assignment 的 replay 和改写拒绝直接通过 restored 原 writer 执行。Memory 重开后的最后一次 `cognitive_context::read` 是无 learning sink 的兼容读取，用于核对原内容持久性；不能把它描述为冷启动后整个 HNMF/current-provider/learning 再次完成的端到端测试。[原恢复 loader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/shared_terminal_process_ledger.rs)

### 4.2 witness 失败的边界

原 `WitnessMode::ReadOnly` 先创建实际 witness，关闭 writable handle，再通过 `File::open` 恢复只读 handle。因此故障来自原文件写入路径，非模拟 resolver 返回错误。新测试明确允许记录已提交而 witness 未追平，不把 Err 解释成没有写入。

原 native `Request::Snapshot` 在原 writer 借用内调用 `writer.snapshot()`；它不要求 witness 已追平，因此在此测试中观察记录与前面的 witness 错误并不矛盾。该 snapshot 也不能变成新学习 admission 许可。[原 witness fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/native_terminal_owners_test_support.rs)、[原 Snapshot 分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)

### 4.3 漂移注入的调用时点

config 附着 provider 时先调用一次 current。测试随后把变更时点设为当前计数加一：检索开始的 current 不变，原 core 尾端 current 才追加真实 SQLite source。原 `load_retrieval_context` 把 provider 调用放在 `spawn_blocking`，所以 fixture 中的 `Handle::block_on` 不在 Tokio async 工作线程内直接嵌套。之后原 `revalidate_owner_cut` 应检测 source frontier 变化，并在 append 前退出。

这表达了一个明确的原文件故障反例，没有改生产接口，也没有把“返回另一个 snapshot”当作独立 owner 漂移。[原 core 的尾端检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_context_core.rs)

## 5. Rust 可见性、借用与 Bazel 静态检查

- 新 adapter 的字段私有、共享构造 crate-private。子测试通过父模块访问字段，未扩大生产裸构造能力。
- `intuition_policy::shared_terminal_runtime_tests`、其 support、Fixture、Signing 均在原源码具有所需 crate 可见性；新增导入不是跨私有模块越界。
- 新测试模块挂在已有 cfg(test) 的 config 测试子树下；support 的 `pub(super)` 与父级导入关系相符。
- `retrieval_learning_for(&self)` 只做 immutable 借用和 Arc clone；config 右值计算结束后写入另一个字段。没有需跨 await 保留的 guard。
- Fixture 的部分字段 move、保留原 Signing、长期借用独立 snapshot 中的 assignment，未发现对已经 move/drop 的 owner 字段继续使用的情况。
- 当前 Agentd Cargo 已有新测试所需 cognitive-types、Memory、ledger、tokio、tempfile 等依赖；std::assert_eq 沿用 crate 的实际依赖条件，不新增 Cargo/lock。
- BUILD.bazel 调用原 codex_rust_crate，defs.bzl 默认 lib_srcs 使用 src/**/*.rs；两个新 sibling 源文件纳入原 glob。没有新 include_str/include_bytes 或需要声明的外部 fixture 资源。

上述是类型和构建配置的源码核对，不能替代 rustc、trait resolution、平台文件语义或真实 Bazel 运行。[固定 Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/Cargo.toml)、[固定 BUILD](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/BUILD.bazel)、[固定 defs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/defs.bzl)

## 6. 必须保留的独立缺口

本候选没有闭合以下事项，且不应为本次共享 owner 接线扩大范围：

1. 原 inner `ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt }` 仍转 String；core 再折成 RetrievalLearningUnavailable。真实 durable 记录存在与 consumer 获得可恢复完整 receipt 是两件不同事项。应由独立版本化 ACK 恢复切片处理，不能悄改 V1 wire。
2. native CLI 的 context_query=None、真实 current retrieval provider、观察 decoder、任务/Run/Decision 与 retrieval episode 的 lineage 尚未由本片提供。
3. 真实 end-to-end delayed correction、生产效果和收益、七家族/RSI 资格不在这个补丁的证据范围。
4. source drift 测试只覆盖 **append 前** 的原 owner cut 失效；没有授权把 append 后异常认定成无提交。

ACK 的最小原 owner 恢复设计已另列于 [RETRIEVAL_ACK_RECOVERY_REVIEW_ZH.md](RETRIEVAL_ACK_RECOVERY_REVIEW_ZH.md)。它不应被回填成这六个尚未执行的共享 writer 测试已经覆盖的能力。

## 7. 下一道验证门

保留这份 R0 的精确来源和 authored 状态，待实际环境可用后，在原仓库依次取得补丁可应用性、编译/测试及要求的格式与 lint 结果，并绑定最终输入字节。已有真实作业若存在，应观察原身份，不能以本报告替代或重新派发未知任务。实际测试至少应覆盖六个新增用例、原五个 standalone 用例及原 bootstrap 回归；完整具体命令仍遵从仓库 AGENTS 与当前集成负责人的既有门。

本审查没有修改候选。结论为：**未识别到具体静态阻断，实际执行资格仍待验证。**
