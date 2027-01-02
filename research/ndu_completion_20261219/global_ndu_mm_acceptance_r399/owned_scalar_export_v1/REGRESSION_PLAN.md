# 回归定义与辨别力（全部 RUST_UNRUN）

固定 base 为 main554；真实 crate 为 codex-hepta-agentd。新测试路径 codex-rs/hepta-agentd/src/shared_terminal_scalar_export_tests.rs，由原 intuition_policy::shared_terminal_runtime_tests 的 path module 纳入。

| 函数 | 实际设施与预期辨别点 |
| --- | --- |
| export_keeps_all_four_states_and_complete_original_records_without_appending | 原 Fixture 建原 Fleet/agent/runtime、真实 durable Ledger 与独立 witness；每个 Decision/Outcome 都走原 native queue 和签名校验；取出四类状态且完整原记录与 snapshot 深比较，不能只返回 terminal 列表或把 missing 填零 |
| export_rejects_missing_and_duplicate_episode_ids_without_writes | 同一个合法 full freeze，只改变预期 cohort；遗漏在实际 full source 比较处拒绝，重复在入队 bounds 拒绝，避免将两者笼统归成无效签名 |
| export_rejects_two_actually_signed_different_units_without_conversion | 两个 Outcome 由 fixture Observer 真正签入同 ledger，但单位不同；导出必须失败，不用构造导出 DTO 或只检查一条假记录 |
| signed_withdrawal_invalidates_old_freeze_and_fresh_export_keeps_unknown | 真 root-signed opt-in trust + 原 append_unlearning，旧 signed freeze 的 payload 不再对应当前来源；旧 receipt 原 reader 拒绝；重新签名请求返回完整两 episode，其中被撤回者 Unknown |

## 原物理边界

Fixture 是已有产品测试设施，并非 mock exporter。签名 key、输入值、principal 和目标记录仍是合成数据，测试不产生 provider 实测、paid fee 或 learned quality。导出本身不调用任何 model、fit、solver、artifact writer 或 CURRENT 更新。

只读断言在两次原 same-descriptor durable_bytes_for_qualification 之间比对整个 Ledger/witness 字节。它能辨别持久字节变化，不证明 CPU 时间为零、文件读取没有元数据 atime 变化、全部进程 RAM 完全不动，或任意外部并发写者不存在。

第四个回归保留两类失败：
- 旧 full-freeze 签名：精确 ProductionLedgerError::Evidence(SignedEvidenceError::PayloadMismatch)；
- 已返回历史 dataset 的直接重读：精确 Binding("dataset source revoked, corrected or unavailable")。

该撤回针对原 Outcome。artifact_id 仅供 Ledger lineage 关系；不会拿它当已经存在的 LearningArtifact owner 收据，也不测试全量 descendant quarantine/参数回滚。

## 不承诺的覆盖

本次四个函数未包含全部原 runtime ready、取消、queue-full、witness lag、signature expiry、segmented ledger 或 V3 reserved-decision 变体。它们继续由已有验证代码和原测试负责；新增导出调用这些代码，没有删 gate。当前未运行任何旧测试，也没有根据源审把原测试标 PASS。

全部 before/after、helper 改动和新 module import 均在本包。Unit II 在 Unit I 后应用；不得只挑一个测试函数或先运行抽样来替代完整正常 crate gate。
