# 原 native capture 已存响应的历史恢复增量

## 固定范围与结论

固定研究源 1da0eef9897cd878d8544a84663e34995c82c820；本候选四个 Rust 文件的原件均按该源或其实际 infer-core 子树读取核同。
当前只做源码、类型、调用次序、原字/hash 和精确差分审查；没有 AST、import、编译、formatter、测试、H 或 ref 操作。
本增量是历史读取修复，不是新的 producer、当前授权、费用计量、模型执行或学习追加入口。

## 真实缺口

native_control.rs 原 settle_native/apply_observation 允许终态 usage 从 None 补为 Some，或按单调条件增加。该合法追加改变 revision 与完整 NativeRunRecord 摘要。
native_capture_journal.rs 的旧 native_capture_record 每次用最新 NativeRunRecord 重验当初 request.native_record_digest；因此已经持久保存完整 Observer 响应后，正常 usage refinement 也使旧查询返回 Conflict。
native_terminal_durable_learning.rs 的 cold reconcile 在读取完整响应前先走该 current gate，因而到不了原 HistoricalOutcome 查询。重新打开同一 journal 也不会改变两代摘要不等的事实。
这是原历史收据恢复可达性问题；原严格拒绝没有让错误状态落盘，也没有准许重复模型或学习追加。

## 最小行为

新增 historical_native_capture_response_v1，仅从同一个私有 capture journal 返回已保存完整 response 的原记录；poisoned owner 仍拒绝。
Begin 和 Response 写入时及按序重放时已经核对当时 native snapshot；新 getter 不要求后来的 current snapshot 继续等于旧 snapshot，也不改历史字节。
新 getter 的 None 仅表示没有完整响应，并不证明没有 pending attempt。返回的 JSON 仍为 untrusted bytes。
worker 新私有 capture_record_for_reconciliation 先查该完整历史响应；没有响应时回落旧 native_capture_record。旧 pending 的 currentness 拒绝仍可达。
仅替换 cold reconcile 的首读、错误后的状态重读，以及 resumed run 的 existing-attempt 分流三处。
有完整响应时，原 signed_response 的 request/endpoint/attempt/outcome/relation 字段绑定及原 ledger HistoricalOutcome 查验完整保留；不再请求 Observer。
HistoricalOutcomeReceipt 仍只表示原 Outcome 及 witness 的历史事实，不升级成 capture relation admission 或 KnownCommit。
begin_native_capture、record_native_capture_response、native_capture_record、native 执行/结算逻辑、journal 格式和 chronological replay 校验均不变。
旧 response 还没保存且 physical snapshot 已变化时，继续拒绝；不补签、不补零、不把旧 pending 当成新请求。
旧同步失败仍 poison；不修截尾、解锁重开或绕过原恢复要求。ledger/Observer 不可用时原有错误状态保留。

## 真实测试候选

新增 completed_history_survives_usage_refinement_but_pending_remains_current：使用原真实文件 journal/物理记录 fixture，完整 response 后追加 usage，再 drop/reopen；核历史记录原字、旧 current/写入口依旧 Conflict、pending 无响应不能走历史通道及 journal 字节未变。
原 uncertain_append_poison_fences_both_query_and_further_capture 增加新历史 getter 同样 WriterUnavailable 的断言，仍用原实际只读文件写失败 fixture。
扩展原 Unix cold_history_preserves_outcome_ack_without_claiming_relation_admission 集成用例：原真实签名 Outcome ACK、故意无效 relation、原 App Server 与 Observer 路径不动；在完整 response 已保存后补齐 usage、重开控制文件，再查同一历史 Outcome。
后者比较整个 HistoricalAppendReceiptV1，并保持 ledger records、journal bytes、Observer submit/query/sign 调用数及 physical request 数不增加。
这一集成用例仍是现有 App Server/CLI 测试依赖与平台范围；本候选没有运行它，也没有据此声称 native 或 CI 通过。
本候选新增一个 test leaf，扩展两个原 leaf；不虚增 whole crate 已通过计数。

## 兼容与代码规模

四 Rust 合 64,164 B，+149/-3；两个生产文件仅 +35/-3，两个测试文件 +114/-0。
新 getter 是 additive API；旧公开 current lookup 和所有数据结构、derive、wire schema、错误枚举、依赖及预算不变。
私有 worker helper 用显式 'a 将返回借用只关联 control；三处调用在 clone/分流后才继续 mutable reconciliation。
HistoricalAppendReceiptV1 实际 derive Clone/Debug/Eq/PartialEq；当前 Cargo 已有全部所需依赖。沿原标准 assert_eq，不引入未声明 pretty_assertions。
没有新 Rust 文件；core 423 行，原 worker 513→526 行（小型原调用点接线，非新模块），测试498/230行。
单独源码变更152行，加本合同仍低于 AGENTS 的800行非机械上限；此增量应独立于其他产品变更审阅。

## 尚未完成

原始终态费用的统计完备性、真实 producer、全局四模态接线和新的 history usage correction 不由本增量提供。
新历史 getter 只允许查已有完整 response；允许 pending 在 snapshot 变化后收回响应或重新作学习追加需要另行版本化设计，当前未做。
完整工程门必须绑定 ROOT 实际应用后的源；旧 CI 通过/失败均不覆盖本四源。Root 独占应用、ref 与实际执行。
