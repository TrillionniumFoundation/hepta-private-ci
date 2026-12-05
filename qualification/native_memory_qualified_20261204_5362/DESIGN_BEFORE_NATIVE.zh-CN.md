# Native → Memory / Replay：新的 recovery-v2 实现

## 身份与当前状态

这是原临时目录丢失之后的**新实现**，不是旧 8 源正文的恢复。旧版本未运行的测试、旧源码清单及旧审阅资格不继承。

- 固定基线：`61361a05ab7e5f57e301d2472ac258a83ff66c62`，tree `56200b8084bbf7c3db77c147102a39553fc69ccb`。
- 独立源码目录：`/tmp/hepta-native-memory-recovery-5362-v2`。
- 所有完成文件即时 create-only 备份到 desktop `/home/qian-qi/hepta-native-memory-recovery-5362-v2`；后续修订只新增编号，不覆盖旧文本。
- 本次 8 源及 4 项新增测试均尚未编译、运行或格式化；原实际 Agentd/App Server 集成测试的新调用也尚未运行。没有发起额外模型请求或采集真实用户数据。
- **依赖锁 gate 与独立源码审阅已完成；整体资格仍需有界 native gate。** 单次 `just bazel-lock-update` 成功，Bazel 锁前后完全相同，没有人为补造锁差异。独审未发现 P0/P1，完整边界见 `INDEPENDENT_REVIEW.zh-CN.md`。命令、源树、资源上限与结果见 `BAZEL_LOCK_UPDATE.zh-CN.md`；Cargo.lock 的两条引用没有被当作实际 gate 的替代品。
- 当前完整源码和备份映射以同目录 `source-review-recovery-v2-ready-for-native.json` 为准；8 源仍与原 `source-review-recovery-v2-before-format.json` 完全相同。独审报告晚于 Bazel 和 after-bazel 包，不倒称为它们的输入。

## 实际入口与数据流

模块在已有的 `hepta-infer-worker-host` 中，避免逆向依赖或伪造一个 observation trait。原 worker 已依赖 Agentd，Agentd 已依赖 Memory；新增 worker→Memory 只是让一个既有可达依赖成为直接依赖。Paths 也早已为传递依赖，本次仅供测试直接引用。

| 阶段 | 实际代码与约束 |
|---|---|
| 现场观测 | 原 `NativeTurnObservationOwnerV1::publish` 只在实际 native run 成功且 durable settlement 完成后产生私有 `NativeObservedTurnV1` |
| 显式保存 | 新 `NativeObservedTurnV1::save_for_replay` 要求相同 source owner、AgentPrivate access、正保存时间；默认驱动不调用它 |
| 完整限界 | 原完整 request、terminal、output 三份 bytes，加所有 intent / AppServer binding 元数据，整体 canonical JSON 不超过 64 KiB |
| 实际持久化 | 使用原 `CognitiveStore::append_source` 和 `remember_memory`，绑定唯一 source citation 与实际 Memory ID/revision |
| Owner 冷读 | `NativeStoredTurnV1::read_owner` 从原 SQLite API 读取当前 Memory 与完整 citation，要求精确 revision、owner、scope、生命周期、时间窗、body/hash 一致 |
| 显式分享 | 宿主另外通过原 owner `grant_shared_experience` 签发精确 Replay permission；本模块生产代码不会发 grant |
| 当前读取 | `admit_replay` 和每次 `read_stored_turn` 都走原 `read_shared_experience/revalidate_shared_experience`，核 current policy revision、consumer/workspace、purpose、source Memory revision 与撤销 |

保存使用两次已有 durable store 操作，不宣称一个新的跨 source/Memory 原子事务。如果 source append 后 Memory 失败，可能留下未分享的 source；该失败不会产生 Replay grant。整体编码的上限检查在**两次**持久化之前，所以编码超限不会留下 source 或 Memory。

同一 stable key 的 Memory 保存为 create-only，不会静默覆盖旧内容。错误/丢失 ack 后应由宿主使用精确原 identity 与原时间恢复核对；本模块不自动改时间或 key 掩盖冲突。

## 完整文档及冷读边界

Document 使用私有、拒绝未知字段的 schema，包含：

- owner、generation、observation digest、完整 request digest、无授权的 authority mask。
- CodexOperationIntent 的 operation/thread/method、payload 与 lease payload digest、deadline。
- AppServerRequestBinding 的 source admission、agent generation、session、client user message、user input digest、protocol、版本、codex home digest、connection。
- 三份完整 bytes：实际冻结的 TurnStartParams、实际终态 TurnCompletedNotification、已 settled 的 NativeRunOutput（包含累计输出文本）。

绑定类型使用穷尽解构；未来增加字段必须更新此映射。没有使用旧 wire profile 忽略 product binding。先检查原 bytes 总量，再用 bounded writer 对**整个编码结果**限界；JSON 字节数组的展开成本也计算在内，超限不截断。

冷读重新计算 intent 与 observation 内容摘要，并核对请求输入、thread/message、generation、终态成功、输出 thread/turn 和完整原 citation。读取引用的是实际当前 Memory，不接受调用者递交一个 public record 替代 owner readback。

`Document` 和其 decoder 都是内部实现。任何 JSON 冷读只产生 `NativeStoredTurnV1`；consumer 经 current Replay 检查后仍只得到 Stored。**没有从 JSON 构造 NativeObservedTurnV1、RemoteAppServerObservedEvent 或新的物理执行。** 对 public hash 的自洽重算不是物理观察证明；source owner 自行写入一致 JSON 也至多得到一个 owner 存储的历史声明。

原 `adapt_request(0, …)` 在这里仅复用历史静态 metadata 校验，结果不作为新 admission、当前 lease 或已观察事件；历史 deadline 不被改写为当前时刻有效。实际执行权、签名、first-Decision 因果关系均不由本模块创建。

## 权限和现实限制

当前 Replay 只授予输入读取的既有 scope。它不自动授予：

- 对任何 Cell/model 参数的 ModelUpdate、训练、采用或发布权。
- first-Decision relation、teacher trace provenance、完整 token/tool 增量或正确性。
- 对请求中 additional context 的所有上游 source 的再分享权。
- 链上 PoUW、费用、奖励或用户 A→B 的独立有用性。

原 captured request 可能包含其他来源的 context；宿主必须在调用保存和分享之前分别获得相应权限。新 grant 不会补发这些上游授权。数据已经合法导出后，撤销不能删除接收者已持有的 bytes；撤销会拒绝以后通过此对象进行的新 current read。

测试显式使用原 legacy `CognitiveStore::open`；其源码已明确没有独立 current-cut witness，无法发现一个内部一致旧数据库备份的整体回滚。桥接生产函数接收宿主提供的 store，不替宿主选择 recovery 模式。需要 rollback 检测的宿主应继续使用原受保护的 recovery/writer 流程，不能把此 SQLite 冷读叫作生产 FinalUse 闭环。

## 四项针对性测试与一个既有实际入口

新测试模块 `native_app_server::tests::memory_tests` 含四项：

1. **完整输入、终态、输出、冷读及 Replay。** 逐 bytes 比较三份 payload、owner、generation 和摘要；核 Memory 与 source citation 原文，关闭并重新打开 SQLite 后读取精确 revision。未发 grant 时拒绝，显式 Replay 后 current read 成功，返回类型固定为 Stored。
2. **精确 owner/consumer/workspace/scope/revision 与 grant 撤销。** 错 owner、workspace-private save、零保存时间、错 store、错 revision、Recall、错 consumer/workspace/parameter scope、等内容不同 Memory identity 均拒绝；旧 exported bytes 保持可读，撤销后的新读失败。
3. **可区分的 cold 负例与 Memory 撤回。** 保留 canonical JSON 字段顺序，把 owner 换为另一个合法 ID 并重算 public observation hash，要求命中真正的 source-owner 检查；不同 citation 原文、替换输入 bytes 分别命中对应绑定拒绝。Memory correction 使旧 revision/grant 失效；显式新 revision/new grant 可读，随后 tombstone 拒绝新读。
4. **完整编码上限先于两次 append。** 原三份 bytes 总量小于 64 KiB，但 JSON 字节数组展开后超过上限，必须 MemoryBound。随后同 key 写入不同 probe source 与 Memory 均应成功，能够区分“之前偷偷 append 后才报超限”的错误。

这些单元测试使用原 capture 测试模块的 authored transport fixture，经原 private publish/take 机制生成类型，不能当成真实跨用户效益证据。

另在原 `real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone` 中，把**原调用已经获得的同一个 captured 对象**送入同一 round-trip helper。它仍需要原真正的 Agentd、App Server 和 source-built Codex CLI；Responses 服务是原 mock。helper 只增加自己的测试 Memory/Replay 操作，原 provider request 数断言仍在其后，不额外请求模型。不把这条新接线在源码中的存在写成已运行结果。

## 依赖、Bazel 与下一步验证

本次新增常规直接依赖 `codex-hepta-memory`，测试直接依赖 `codex-hepta-paths`；Cargo.lock 只在现有 worker package 的 dependency 列表增这两项，没有新增第三方版本。源码用标准 assert_eq，不补 cosmetic assertion dependency。

仓库 `justfile` 的实际 `bazel-lock-update` 是 `bazel mod deps --lockfile_mode=update`。本次已在完整相同基线树与精确 8 源覆盖后执行成功，锁文件 SHA256 前后都是 `366b2121f31377b8262528a3afb8d0168b56b4f5d23b61d8eb2af2242a7f60a1`；没有依赖漂移。实际完整锁文件保存在执行目录，后续包也包含该文件。Bazel source glob 已覆盖新 .rs 文件，没有 compile_data 增加。

有界验证应包含四项 Memory tests、上述既有真实 physical test 的新分支和 scoped Clippy/format；不得拿旧未测 8 源、旧已成功的其他 Agentd/Neuron package 或纯 JSON fixture 为此版本封口。当前未运行任何这些 native 检查。
