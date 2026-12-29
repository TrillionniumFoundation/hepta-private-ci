# Credit 原生接线及 plasticity 准入补丁：独立只读审查

## 结论与证据范围

本次针对固定主线 `52232ed6968dfb1ab94af122ea11f635ae7b2725` 与实际候选文件做静态、独立、只读审查。没有发现候选 Credit 接线新增的 P0/P1 权限错误、历史查询追加 ACK、过期授权因查询而重新生效，或绕开共享 writer 的路径。候选保留了“写入需要当前授权；历史查询只能返回原记录事实”的区分。

发现一项需要保留的 P2 资源保证缺口：消息数量与 allocations 的逻辑长度有界，但被移动进队列的 `Vec` 和 `String` 的保留容量没有对应字节预算，因此不能从当前检查推出严格的常驻内存上界。此接口是进程内受类型约束的 owner 接口；该问题不是本次发现的外部权限绕过。

旧 readiness 补丁的唯一生产行为变化，是使 plasticity 使用当前完整的 automation 准入谓词；对已读取的固定主线而言，这属于收紧。旧补丁的 `state.rs` preimage 与固定主线 blob 不同，必须按实际目标执行严格的 patch apply-check 与项目原有门，不能直接覆盖旧文件，也不能用本报告代替合并验证。

本审查没有修改候选 Rust 源码，没有重复执行正在由主任务负责的 ROG 构建或测试，没有将测试源码的存在表述为执行通过。源码快照与 SHA-256 记录见同目录 `CREDIT_REVIEW_SOURCE_MANIFEST.json`。本报告的结论限于该清单记录的字节。

## 1. 实际审查范围

候选目录是 `audit_cell_runtime/candidate`，对照目录是 `audit_cell_runtime/main`。候选共 12 个 Rust 文件，实际组成如下，而非把“继承”与“新增”的口头数量当作审查范围。

| 模块 | 已读文件 | 关键目的 |
|---|---|---|
| `codex-rs/hepta-learning-ledger/src/` | `causal_v2.rs`、新增 `credit_canonical.rs` | 分离当前授权验证与纯规范化收据构造 |
| 同上 | `historical_append.rs`、新增 `historical_credit_tests.rs` | 精确历史匹配及 witness 状态恢复事实 |
| 同上 | `production.rs`、`production_tests.rs` | 生产写入、backend binding、测试注册 |
| `codex-rs/hepta-agentd/src/` | 新增 `shared_terminal_credit.rs`、`shared_terminal_runtime.rs` | 共享 writer、锁后准入、生命周期与恢复 |
| 同上 | `shared_terminal_runtime_protocol.rs` | 进程内消息、排队边界、回复与错误类型 |
| 同上 | 新增 `shared_terminal_credit_runtime_tests.rs`、`shared_terminal_runtime_tests.rs`、`native_terminal_owners_test_support.rs` | 新增 Credit 用例与既有 owner 测试夹具 |

另外读取了固定主线的状态谓词、共享学习 sink、ledger 纯 prepare/历史索引逻辑、身份及 bounded 容器、signed evidence 的规范化字段。清单保留了单独取得的依赖 Git blob 身份。签名算法本身不属于本次研究范围；这里仅审查正常验证调用、证据绑定与功能正确性。

## 2. 写入路径：same writer 与当前准入

### 2.1 Writer 身份不只依赖一个摘要

`SharedTerminalRuntimeOwnerV1::run` 仍校验 owner 的 agent 身份及 spawn generation，并调用已有 host 的 `require_learning_sink`，要求实际共用同一个学习 sink。新增 `append_credit` 与 `historical_credit` 都通过该 sink 的 `with_writer` 访问持久 writer，没有创建第二个 ledger writer。

两条路径在取得 writer 的互斥访问之后调用 `require_admission`，然后拒绝零 binding，并要求请求 binding 等于 `writer.binding_digest()`。`binding_digest()` 只返回 backend 的既有绑定元数据，不授予新能力。因而“拥有一个摘要”并不能替代 owner/sink 的组合关系。依据：`shared_terminal_runtime.rs::{run,require_admission}`、`shared_terminal_credit.rs::{append_credit,historical_credit}`、`production.rs::binding_digest`。

### 2.2 当前授权在实际写入处重新验证

`append_credit` 在取得 writer 后读取 `NativeMilliseconds.now()`，再调用既有生产 `append_credit_batch`。后者仍执行 allocator 当前有效性、签名证据角色及 payload、当前信任验证结果与 batch principal 的一致性检查，最后才进入持久提交。把 receipt 的纯构造抽到 `canonical_credit_batch_receipt`，没有删除生产入口的 `allocator.validate(now)`。

这避免了把排队时的过期时间或旧准入结果当作执行时授权。锁后检查仍是一个时间点的检查，不是覆盖整个磁盘提交期间的生命周期租约；生命周期在提交中途变化时，已有 runtime 的提交后检查通过 `AdmissionChanged` 携带恢复事实处理结果。候选没有声称能够撤销已经持久提交的数据。依据：`causal_v2.rs::finalize_credit_batch`、`credit_canonical.rs`、`shared_terminal_credit.rs::append_credit`、`production.rs::append_credit_batch`、`shared_terminal_runtime.rs::run`。

## 3. 历史查询：匹配原事实，不产生新授权

### 3.1 规范化与精确原始身份匹配

`historical_credit_receipt` 先查找原 batch ID 对应的持久记录，要求事件种类确为 `CreditBatchV2`。它对请求 batch 的 allocations 做规范排序并执行纯规范化检查，但不把当前时间用于抹去历史。检查覆盖原 predecessor、CreditAllocator 角色、原 principal ID、规范 payload digest，并重建完整预期事件。

重建事件包含批次、episode、outcome、allocator、原 controller、key/epoch、credits、residual、support、finalized 及原 signed evidence 的承诺。最后由既有 `core.prepare` 接受且仅接受 `IdempotentReplay`，并要求完整记录相等。新的签名即使表达相同 payload，也不能替代原证据；身份、字段或原 evidence 改动不能仅靠 batch ID 命中通过。依据：`historical_append.rs::{historical_credit_receipt,historical_receipt}`，固定主线 `ledger.rs::prepare`，`production.rs::signed_evidence_digest`。

历史查询借用原记录的 controller 字段，而非让当前信任图重新背书旧授权。它可以在原 allocator 过期或被撤销之后返回原记录事实；这不应被调用者解释为现在仍可发起新的 Credit 写入。纯 receipt 构造继续使用 `AuthorityPosture::DENY_ALL`。

### 3.2 查询无提交、无 ACK 推进

`historical_record` 与 `historical_receipt` 读取 core、backend frontier 和 witness frontier，执行现有一致性检查。历史 Credit 路径不调用 `commit`、ledger apply、witness advance，也没有产生新当前时钟授权。

返回的 sequence、event digest、chain digest 均来自原记录。状态由真实 witness frontier 决定：覆盖原记录时返回 `WitnessAcknowledged`，尚未覆盖时返回 `LedgerCommittedUnacknowledged`，不把未确认记录升级成已确认。损坏或回退的 witness 导致拒绝；恢复现有 poisoned/file 状态属于既有文件生命周期过程，历史查询本身不承担修复或补 ACK。依据：`historical_append.rs::{historical_record,historical_receipt}`、`production.rs::validate_witness_state`。

查询仍受当前 daemon 的运行准入控制。因此关闭中的 owner 不承诺可继续查询；应由正常重启并重新具备运行准入的 owner 提供历史恢复。这个可用性边界不影响“旧证据不被当作新授权”的结论。

## 4. 丢回复与 AdmissionChanged

回复通道丢失不会将已准入、已执行的操作当作未发生。owner 完成处理后发送 reply 失败可以被忽略；调用方需要用原 batch、原 predecessor、原 evidence 和原 ledger binding 查询原事实，不能仅凭 timeout 无条件创建新的批次。

执行成功后若发现准入关闭或 generation 变化，runtime 不返回普通成功，而返回 `AdmissionChanged`，其中对已提交 append 保留 ledger recovery，对历史查询保留原 `HistoricalAppend` 恢复事实。底层 `IndeterminateAfterLedgerCommit` 仍通过既有错误恢复映射暴露为 committed-but-unacknowledged；没有凭空制造 witness ACK。依据：`shared_terminal_runtime.rs::run`、`shared_terminal_runtime_protocol.rs::{SharedTerminalRuntimeErrorV1,SharedTerminalRuntimeRecoveryV1,recovery}`。

这些机制解决的是“操作可能已发生而调用方没有拿到普通成功回复”的可恢复性，不保证任意取消都能阻止已经进入同步持久提交的操作。

## 5. 具体发现：资源界限应缩窄表述

### P2：逻辑数量上界尚非持有内存字节上界

**事实。** 队列配置限制在 `1..=64`，`try_send` 满队列返回 `Busy`，关闭队列返回 `Closed`。Credit 和 HistoricalCredit 在入队前拒绝零 binding，并限制 `allocations.len()` 为 `1..=256`。这些检查确实提供队列消息数量及每批逻辑分配项数量的边界。消费者取出一个正在执行的请求后，队列可以再装满，因此不能把 64 解释成包括在途执行请求在内的所有请求上界。

**缺口。** `CreditAllocationBatchV1` 携带的 allocations 是可保留多余容量的 `Vec`。进程内调用方可以先分配较大容量，再只保留一个合法 allocation，将整个 buffer 移入 request；`len()` 检查不会限制其 `capacity()`。固定主线 `StableId` 通过 `BoundedText<128>` 限制编码长度，但 `BoundedText::new(String)` 保留传入 `String`，并不据此消除其多余容量。因此即使逻辑字段很短，也不能从当前类型和队列检查推出所有持有缓冲区容量的严格上界。依据：`shared_terminal_runtime_protocol.rs::call`、`shared_terminal_runtime.rs::MAX_TERMINAL_RUNTIME_QUEUE`、固定主线 `hepta-types/src/{identity.rs,bounded.rs}`。

**影响范围。** 这是进程内资源契约缺口，当前证据没有表明它形成新的远程攻击入口，也没有表明普通运行已经出现内存耗尽。调用方必须先在本进程创建这些分配；队列主要可能延长其保留时间。不要据此撤销已证实的权限或持久性性质，也不要宣称 native owner 已实现严格的总内存预算。

**后续可验收动作。** 如果下一阶段需要严格资源预算，可在入队边界把整个请求深度规范化为容量受控的 owned 表示，或引入涵盖全部被持有 buffer 的明确预算；仅对最外层 Vec 做 `len()` 检查或只调用一次 `shrink_to_fit()` 不足以证明全部嵌套分配的字节界。验收应覆盖小长度、大保留容量输入，并分别记录排队与在途请求。此项是后续实现建议，本次未改代码，也未运行人为大内存压力实验。

### 非新增回归，但需保留的时间界限

`with_writer` 使用同步互斥访问，持久写入包含同步 I/O。队列数量有界不意味着等待 writer 或磁盘完成有确定的时间上界，也不意味着取消信号可打断已开始的同步提交。这延续既有 owner/writer 模式；本次没有发现 Credit 新增独有的死锁路径，但也没有执行足以证明无死锁或尾延迟上界的并发模型检查。

## 6. 已读测试覆盖与未被覆盖的证明范围

新增 ledger 测试源码覆盖：重开后的原历史、过期与撤销后历史仍可匹配但新写入拒绝、身份/字段/原证据变更拒绝、committed-unacknowledged 状态不推进 witness、witness 回退拒绝、缺失/错误事件种类/规范顺序。

新增 agentd 测试源码覆盖：共享 writer 与错误 binding、只读历史、丢回复加过期、入队数量边界与 Busy、队列等待期间 generation 变化后拒绝且无写入。既有 runtime 测试还覆盖一般生命周期恢复及不同 writer 拒绝。

本次看到的新增 Credit 用例没有单独故障注入证明“提交刚完成、普通 reply 发出前发生 AdmissionChanged”的全部 Credit 分支，也没有专门覆盖等待 writer 锁期间关闭准入的 Credit 场景；对应实现路径已做静态审查，应将二者列为覆盖边界，而不是声称发现了已复现的功能错误。项目整体测试执行结果应引用主任务保存的真实门证据，本报告不重复背书未亲自执行的门。

## 7. 旧 readiness 四文件补丁

补丁：`plasticity-runtime-admission-from-3bb.patch`，SHA-256：`876d4ccf19d7d18a42bb5dd7b457096c364c1d90ab91418e40e74216ad38eba2`。

生产变化集中在 `state.rs::plasticity_admission_ready`。固定 52232 的旧谓词是 Running、App Server ready、非 fenced；当前 `automation_admission_ready` 在同样的 generation refresh 和状态锁下，再要求 critical stores、revocation、required ports、全局 admission_open。委托后新谓词蕴含旧谓词，因此按已读当前源不会放宽准入，失败仍保持关闭。

其余变化为测试：lifetime fixture 改为真实打开并挂载 CognitiveStore、标记完整 prerequisites 后才断言 ready；新增 `state_plasticity_admission_test_support.rs` 经 `#[cfg(test)]` 模块声明引入；新增 admission 测试逐个关闭四项 prerequisites，对两个真实 proposal owner 断言拒绝，并比较 ledger、两个 registry 及对应 anchor 共五个文件字节不变。没有发现会进入 release 构建的测试绕过接口。

补丁的 `state.rs` 起始 blob 与固定 52232 不一致，而目标 `plasticity_admission_ready` 与完整 automation 谓词的实际语义仍匹配；lifetime 文件 preimage 与固定源一致。这只支持“目标改动方向正确”的静态判断。实际应用必须针对固定源逐 hunk 检查，并由既定 Rust 门确认模块、imports、fixtures 与当前仓库组合兼容。旧完整文件不得用于替换当前文件。

## 8. 合入与研究结论的边界

在本报告范围内，没有发现需要立即撤回候选的新增 P0/P1 错误。最终是否合入仍应依据主任务真实构建、测试、源身份与 patch 应用证据；P2 资源契约缺口应如实保留，不能写成“所有资源阻塞均已关闭”。

Credit 的授权接线与历史恢复改善了可审计学习基础设施；它不独立证明学习效果提高、不证明七谱系已形成完整仿生系统，也不构成 RSI 的实证。相关研究与七谱系计划另见 `RESEARCH_SYNTHESIS_ZH.md`，数值 HIA 路径及其已发现的对照结果另见 `CELL_V9_MATH_AND_PROTOCOL.md`。
