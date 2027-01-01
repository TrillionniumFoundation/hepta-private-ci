# Retrieval 原提交事实的只读历史入口：R0 候选

## 结论与交付状态

本候选在原 LedgerWriter 上增加 retrieval 专属历史查询，不创建第二个 owner，不重开文件，不执行追加或 witness advance。结果包含完整原 RetrievalAssignmentFact、原 predecessor 与既有 HistoricalAppendReceiptV1；它是历史数据，不签发当前学习、上下文使用或模型 attachment 权限。

固定源码为 dd6f5aa5b0e713782b1e035d385cf5bcc5f2167a。实际读取并比对的八个底层文件，与 ACK 审计固定的 4a5867e73cb34d5ce532768e6c295c4739046b57 完全同 blob，且 UTF-8 字节数和 SHA256 均一致。ACK 审计原文 blob 为 895847e8d0299a98ffbe690bdf591afb19dedcdf，源索引为 274ab8becdba57ebfed423444b3ca6283ed6d097。

**本次只冻结待审候选：5 个 Rust 文件，净增 318 行、删除 0 行。4 个新测试已编写，Rust 编译、rustfmt、Clippy 和测试执行均为 0。** 四个父文件补丁已在纯 JavaScript 内存中逐行应用并与完整候选一致；这不是 git apply 或 Rust 验证。环境入口明确 CreateProcess 502，不能据此声称候选通过原生门。

## 1. 最小新增接口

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

生产逻辑位于 historical_append.rs，仅增加 51 行，包括类型、文档、import 和方法。production.rs 与 lib.rs 各增加一行显式导出；旧方法、事件模型、codec、Cargo 依赖和锁均不变。测试由原 historical_append_tests.rs 的三行子模块 hook 接入，复用真实文件 fixture。

## 2. 原 owner 上的读取顺序

1. 比较调用者预先保留的 expected_ledger_binding 与原 backend.binding。错误绑定在缺失记录情形也拒绝，不返回 None。
2. 调用既有 historical_record(record_id)。它借用原已验证 core，经原索引查唯一记录，同时读取 ledger frontier 和独立 witness，并调用既有 validate_witness_state。poison 继续作为错误返回。
3. 要求原事件确为 LedgerEvent::RetrievalAssignment，且其 episode_id 与 expected_episode_id 一致。Decision、Outcome 等不能被改称 retrieval。
4. 把该原事件的完整克隆交给既有纯 historical_receipt。其 core.prepare 只接受 IdempotentReplay，并比较原完整 LedgerRecord；没有 apply。
5. 返回原 assignment、record.predecessor_chain_digest 与原历史 receipt。返回 predecessor 不读取当前 head，也不重新构造 assignment。

接口只接收身份键，完整内容只从原 owner 已保存的记录取得。它不声称与已丢失的完整外部 query/limit/request 逐字段等同。以后持有原 canonical intent 的 typed carrier 可以比较完整事实；这个切片不实现该 carrier。

相关固定源码：

- [historical_append.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd6f5aa5b0e713782b1e035d385cf5bcc5f2167a/codex-rs/hepta-learning-ledger/src/historical_append.rs)：原索引、witness 验证、纯 receipt。
- [ledger.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd6f5aa5b0e713782b1e035d385cf5bcc5f2167a/codex-rs/hepta-learning-ledger/src/ledger.rs)：record_by_id、canonical prepare 与 retrieval 候选索引归一化。
- [production.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd6f5aa5b0e713782b1e035d385cf5bcc5f2167a/codex-rs/hepta-learning-ledger/src/production.rs)：原 writer 生命周期、commit 与 lag-one 语义。
- [model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd6f5aa5b0e713782b1e035d385cf5bcc5f2167a/codex-rs/hepta-learning-ledger/src/model.rs)：实际持久化的 RetrievalAssignmentFact。

## 3. 结果必须保留的边界

| 结果 | 含义 |
|---|---|
| None | 这次原 owner 读取未发现该 record；不是永久未提交、任务已取消或允许重放。 |
| WitnessAcknowledged | 原记录的 sequence 已被读取时的独立 witness 覆盖；没有新 ACK 写入。 |
| LedgerCommittedUnacknowledged | 原记录已持久化，读取时 witness 合法落后一条；查询不补 ACK。 |
| Binding / Durable 等错误 | 原绑定、类型、episode 或底层读取条件不满足；不能转换成 None。 |

HistoricalAppendReceiptV1 中的 disposition 沿用 IdempotentReplay，表示原历史身份，不代表执行了一次追加。较晚的 B 可以推进 head；查询 A 仍返回 A 的 predecessor、sequence、event_digest 与 chain_digest，witness 则明确是本次读取时的观测。

完整事实包括候选摘要、legal/selected/delivered 索引、context_exposed、published_context_digest、propensity、downstream policy 和其他原字段。没有恢复原候选正文、原 query/limit、上下文正文或进程内 lease。context_exposed 也不单独证明后续 provider/model attachment。

## 4. 四项必要真实文件回归（尚未执行）

| 测试 | 原路径与判据 |
|---|---|
| A 后 B 与冷重开 | 原签名 fixture 先写 Decision/Outcome，再写 retrieval A、B；读取 A 的完整对象，核非当前 head 的 predecessor；唯一 writer 真正 drop 后从同一 ledger/witness 正常 reopen，再读同一事实，原持久字节和 snapshot 均不变。 |
| 缺失与身份冲突 | 原 A 尚未写入时 None，错误 ledger binding 仍拒绝；随后 fixture 的原任务追加 A，历史可见。错误 binding、episode、事件类型继续拒绝；查询不改变持久状态。 |
| canonical 原事实与未曝光 | 通过真实 writer 追加候选顺序不同、索引对应归一化且未曝光的 assignment；查询返回 Ledger 实际保存的完整 canonical fact，不能凭非空 selected 集合推断已曝光。 |
| 真实 witness 失败与合法 lag-one | Unix 下将原 witness 以只读文件句柄重开；追加 B 在 ledger commit 后真实失败。live poisoned owner 对 A、B、缺失记录均拒绝查询。关闭原 owner 后正常恢复同一文件，A 保持 ACK，B 保持未 ACK，查询前后原 ledger/witness 字节不变。 |

前三项未限定平台，第四项带 cfg(unix)；全部尚未编译。这些测试复用原 append_episode、reopen、persistent_state 与 expected_history，不增加生产 test-only API，不用内存 fake writer 代替实际文件。

## 5. 接线与验证计划

新 API 不依赖尚未发布的共享 writer 候选，也不修改 Agentd、control wire、typed carrier、检索或模型派发路径。它是后续原共享 owner reconciliation 的可独立审阅基础；单独发布不能闭合异步 ACK 丢失问题。

BUILD.bazel 使用既有 Rust source glob；本候选没有新增 include_str!/include_bytes! 或编译时数据读取，因此没有新增 compile_data。Cargo manifest 与 lock 不变。

后续应先逐项核原父身份并应用最小补丁，保留并发源码；然后在真实完整 workspace 使用原 just fmt 与 scoped just test。建议一次过滤 historical_append_tests，覆盖原 Decision/Outcome/Credit 历史 helper 与新增 retrieval 子模块；记录实际 selected/passed/skipped 和 Unix 条件，不把源码中四项计作四项通过。按根 AGENTS 再完成 scoped fix/fmt，保留最终实际源码身份。当前没有启动这些命令，也没有创建新的执行作业。

原 finite native 请求的 manifest、输入、执行准入和预算完全独立；此 Rust 候选不改变或消耗它的唯一 6+1 调用预算。
