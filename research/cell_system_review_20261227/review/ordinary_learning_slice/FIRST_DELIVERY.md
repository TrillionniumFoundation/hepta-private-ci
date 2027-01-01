# First delivery：精确 historical-credit 对账的小补丁范围

## 状态与目的

这是补丁计划和验收入口，**本次未修改生产源码、未运行 Rust 或任何实验**。设计全文见 ORDINARY_LEARNING_SLICE_DESIGN.md。最小第一份源码交付建议先做 learning-ledger 的 exact historical-credit 查询，供随后 SharedTerminalRuntime 的真实 Credit 命令处理丢回复。它完成必要恢复边界，不声称 ordinary trigger、credit 质量、plasticity 或 adoption 已闭合。

既有 LedgerWriter::append_credit_batch 会真实 commit；SharedTerminalRuntime 的语义是 producer future 取消后 owner 操作仍可能继续。若先增加 Credit 写命令而无历史查询，掉线后无法可靠区分已写/未写。现有 historical Decision/Outcome 可复用；查询不创建 authority。

固定基线为 9f+精确3bb；readiness/v4/v5 不在此设计源码输入中。未来补丁另建独立目录、身份和 diff/apply 检查，不修改冻结 readiness patch。

## A. 第一补丁：learning-ledger only

拟新增 API：

```rust
impl LedgerWriter {
    pub fn historical_credit_receipt(
        &self,
        original_predecessor: Digest32,
        original_batch: &CreditAllocationBatchV1,
        original_evidence: &SignedLearningEvidenceV1,
    ) -> Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError>;
}
```

与现有 historical 查询一样，只接原完整意图，没有 now 参数、新签名、writer/anchor 提升。

### 准确文件范围

| 文件 | 最小改动 |
| --- | --- |
| hepta-learning-ledger/src/causal_v2.rs | finalize_credit_batch 仍先 batch.allocator.validate(now)；后续纯 canonicalize/结构校验/守恒/摘要提取私有 helper；原排序与 digest 字节一致 |
| 拟新增 hepta-learning-ledger/src/credit_canonical.rs | 原273–330纯逻辑，原上限；只给 crate 内历史路径使用，非 public authority API |
| hepta-learning-ledger/src/historical_append.rs | 增方法；复用 historical_record/historical_receipt，不改原两类查询 |
| hepta-learning-ledger/src/production_tests.rs | 仅 sibling test module 声明，复用既有 durable fixture/签名 helpers |
| 拟新增 hepta-learning-ledger/src/historical_credit_tests.rs | exact identity、witness、过期后历史事实、只读与负向 |

不加依赖，不改 Agentd/runtime/protocol，不建新 ledger 格式/signer。causal_v2.rs 已超过推荐长度，应提取不扩大；historical_append.rs 当前210行，新增方法仍可保持小文件。新 helper/测试各小于500行。

### 查询算法

1. 由 original_batch.batch_id 查当前 owner 已恢复 ledger 的 record 与独立 witness；无记录 None；poison/error 保留错误。
2. 必须 CreditBatchV2，原 predecessor 完全相等，不能用 Decision/Outcome ID 替代。
3. 对原 batch 做与写入一致的排序、结构/重复target/界限/finalized/精确i128守恒与 canonical digest；不做新鲜度验证。
4. 以既有 credit_batch_signing_payload_v2 重建原 payload；evidence role/principal/payload digest 匹配原存储内容，原证据 signing bytes/signature 认证摘要相同。
5. 用原 batch 精确字段与已认证记录的 controller 等字段重建完整 CreditAllocationBatchRecordV2；principal身份/credential/key/scope/epoch、value/targets/residual/support 全比对。
6. 原 historical_receipt 只接受 core.prepare 的 exact IdempotentReplay 和原record完全相同；返回原 AppendReceipt/witness 与 WitnessAcknowledged 或 LedgerCommittedUnacknowledged。
7. 不 commit、不advance witness、不补ACK、不改变registry/anchor，不把历史存在当新训练/使用许可。

**不能用 finalize_credit_batch(original, current_now) 做第3步。** 原函数272行校验 allocator 当前期限，会错误拒绝“已提交但如今过期”的事实；也不能填过去 now 绕过。应复用不含 freshness 的结构/摘要核心，写路径保留 validate(now) 原顺序；历史可信性来自原 ledger+witness/认证摘要。

canonical payload 包含 principal 签名字段；改原有效期/证据不会成为同一历史请求。本计划只使用既有签名/摘要实现做功能正确性核对，不开展签名算法或密码学研究。

### 拟新增标准测试入口

这些名称为计划，尚不存在、尚未运行：

- production::tests::historical_credit_tests::acknowledged_credit_reconciles_exact_original_without_writes
- production::tests::historical_credit_tests::expired_or_revoked_allocator_does_not_erase_exact_history
- production::tests::historical_credit_tests::credit_history_rejects_changed_original_identity_and_fields
- production::tests::historical_credit_tests::credit_history_reports_committed_unacknowledged_without_advancing_witness
- production::tests::historical_credit_tests::credit_history_rejects_witness_rollback_and_poison
- production::tests::historical_credit_tests::credit_history_handles_absence_wrong_event_and_canonical_order

正向必须原 Generator Decision、独立 Observer terminal Outcome、独立 CreditAllocator append_credit_batch 与持久 witness；真实关闭/重开 owner 后查询。不能构造 raw LedgerRecord 当已提交正向。可复用 production_tests.rs::credit_batch（315）与377–390的实际测试 owner；测试凭证仅用于测试。

变体至少有 predecessor/batch ID/episode/outcome/allocator identity/controller绑定/evidence角色或签名/value/单target或credit/residual/support/finalized变化、重复target、超上限、非守恒、排序置换、错误event类型。查询前后比 ledger/witness 文件与 record count/frontier 全对象，拒绝也无变化。

保留 causal_v2 credit 与 production append 原回归，证实提取不改变写入 freshness、独立角色、守恒、排序、digest。标准 Rust gate 必须实际跑；不能以 fmt/diff/static因果分析代替。本次不报告通过。

## B. 后续独立小补丁：SharedTerminalRuntime Credit/HistoricalCredit

A 通过后再做 Agentd typed 命令，不与大宿主一次合并。

| 范围 | 改动 |
| --- | --- |
| shared_terminal_runtime_protocol.rs | Credit/HistoricalCredit 变体；native typed值，无新wire |
| 拟新增 shared_terminal_runtime_credit.rs | 真实ready→同sink writer锁→锁后native clock→append/query；回原Append/HistoricalAppend |
| shared_terminal_runtime.rs | 只增dispatch/module，保留外层post-admission receipt recovery |
| 拟新增 shared_terminal_runtime_credit_tests.rs | 真bootstrap/同Arc/原独立角色fixture，正负向、关停/丢回复/冷恢复 |

拟测试名：

- shared_terminal_runtime::credit_tests::credit_uses_existing_terminal_outcome_and_same_learning_owner
- shared_terminal_runtime::credit_tests::rejected_credit_preserves_ledger_and_witness_bytes
- shared_terminal_runtime::credit_tests::lost_credit_reply_reconciles_original_after_owner_restart
- shared_terminal_runtime::credit_tests::post_commit_admission_change_retains_actual_credit_receipt
- shared_terminal_runtime::credit_tests::closed_runtime_prerequisite_rejects_credit_before_writer

绝不为让Credit跑通而改outcome值/target/角色独立门，或拿NoChange fixture替代credit事实。命令只有潜在调用能力，没有普通请求非测试调用方前仍标trigger open。

## C. 再后续：原 Decision 与显式真实宿主

这一步才是普通请求实际运行入口，单独设计journal容量/恢复/权限和真实endpoint，不在本只读任务写大系统。

1. authenticate_canonical_intuition 原prepare/commit边界保存真实原ProductionDecision/evidence/predecessor及ack/unknown。
2. Agentd配bounded supervised coordinator，State私有、owner唯一，无裸writer出口。
3. worker-host上层组合根创建一次Agentd与driver，普通请求调用durable wrapper；禁止生产反向依赖环。
4. 真capture accepted、独立credit、owner freeze回执齐才记第一数据切片完成；缺endpoint/权限/评价时记录阻塞，不补feedback。
5. supervisor启动选择/标准集成测试证明新入口承接ordinary请求；未被使用的helper不算闭合。

拟入口（待模块名正式冻结）：

- ordinary_learning_host_tests::ordinary_request_preserves_original_decision_and_native_capture
- ordinary_learning_host_tests::cold_reconcile_does_not_redispatch_model
- ordinary_learning_runtime_tests::missing_real_evidence_keeps_cycle_pending_without_proposal
- ordinary_learning_runtime_tests::owner_generation_fence_stops_cycle_and_preserves_receipts

## 本轮结论

先做A的小补丁/测试，再B，再C真实入口。完整ordinary learning到参数、独立选择、真实冷采用，仍须live frontier、任务signal映射、typed payload codec、时钟域和真实评价输入。只读恢复API通过不能消除这些条件。

