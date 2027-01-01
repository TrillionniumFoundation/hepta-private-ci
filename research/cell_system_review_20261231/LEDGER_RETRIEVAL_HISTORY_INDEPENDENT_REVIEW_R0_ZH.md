# Retrieval 历史入口 R0 独立审查

## 结论

固定 `dd6f5aa5b0e713782b1e035d385cf5bcc5f2167a` 与 transport `45dfb0f7be5773c91fe70e8f7b111a92f2e2688a`。独立审读新增生产方法、导出、四项真实文件 fixture 及原 historical helpers 后，**未识别到必须修改的具体静态阻断**。本结论只支持进入实际 Rust 门，不是编译、测试或 Agentd ACK 闭环资格。

transport 共 244,955 UTF-8 字节，SHA256 为 `21b1307fc30f5d26138e982ab528e5d06ebc3ff2b82c9c8307f1d0c6475ff7f8`。本审查独立从固定 commit 取回四个 before，均与包内全文及 Git blob 相同；五个 candidate blob 也全部回读相同，SHA256 与声明一致。四个父补丁按原上下文在 V8 中精确重建为候选，净增 56 行；另有 262 行新测试，总计 +318/−0。这不是 git apply。本次没有修改候选或分支，Rust、git apply、fmt、Clippy、Bazel 与科学执行均为 0。

## 1. 新方法的来源与只读边界

`historical_retrieval_assignment(&self, expected_ledger_binding, record_id, expected_episode_id)`：

1. 在查缺失前先比较原 backend 的 ledger binding；错误 ledger 不能被隐藏成 None。
2. 原 `historical_record` 先读取原 core/frontier 和独立 witness，并校验 witness 状态，之后才查 record index。因此 poison 会阻断缺失查询；合法的末条 lag-one 与严格当前 learning admission 仍然分开。
3. 要求原事件为 RetrievalAssignment 且 episode 相等。完整 fact 来自原 record，没有 caller snapshot、caller 重建的 assignment 或 current head 替代。
4. 原 `historical_receipt` 对同一完整事件执行纯 core.prepare，仅接受 IdempotentReplay，并比较整个原 LedgerRecord。这里没有 apply、append、witness advance、文件恢复或 writer 构造。
5. 输出的 predecessor 是原 record.predecessor_chain_digest；返回 receipt 的 witness 是此次读到的观测。较晚 B 推进 head 不会把 A 的 predecessor/receipt 换成 B。

这些步骤复用已审读的原 helper，没有另造一套历史校验。不可变借用的 record 与对同一 self 的第二次不可变借用相容，返回值拥有完整 fact 克隆，没有返回 writer guard。

固定参考：[historical_append.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd6f5aa5b0e713782b1e035d385cf5bcc5f2167a/codex-rs/hepta-learning-ledger/src/historical_append.rs)、[production.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd6f5aa5b0e713782b1e035d385cf5bcc5f2167a/codex-rs/hepta-learning-ledger/src/production.rs)。

## 2. 返回对象的解释

`HistoricalRetrievalAssignmentV1` 的三个字段都取自原 owner 路径：完整持久化 assignment、原 predecessor 和既有历史 receipt。其字段公开且可 Clone，故消费者不能仅凭任意调用者提交的同型对象给予权限；后续必须在原 owner 的只读查询中取得结果，再按所需当前合同使用。候选文档已经正确将它标为历史数据。

- None 只说明本次查询未观察到原记录，不证明原异步任务已经取消，也不允许重派 retrieve/append。
- WitnessAcknowledged 表示观察时独立 witness 覆盖原 sequence；查询没有签发新 ACK。
- LedgerCommittedUnacknowledged 保留原落盘但未确认的尾记录；不能转换成新学习许可。
- Binding/Durable 错误不应被外层折成 None。
- 完整 fact 中的 context_exposed/published_context_digest 只保留原字段语义，不证明后续 model/provider attachment，不恢复缺失的 query、limit、正文或外部 intent。

上述限制与 [先前 ACK 审计](RETRIEVAL_ACK_RECOVERY_REVIEW_ZH.md) 一致。当前 patch 没有 typed carrier、ControlRequest/Reply、V1 codec 或 Agentd 接线，不能称消费端 ACK 恢复已闭合。

## 3. 四项 fixture 的静态核对

| 用例 | 核对结果 |
|---|---|
| A 后 B、cold reopen | 真实 fixture 先写原签名 Decision/Outcome，再写两个 assignment。expected 使用 A 的 receipt 及原 outcome 前驱，明确不同于 B head。drop 唯一 writer 后调用既有同文件 reopen；四类持久状态在查询前后完全比较。 |
| None 与身份冲突 | None 后的 append 是原 fixture 随后提交，不是以 None 为许可重放。错误 binding 在缺失和存在时均拒绝；错误 episode、已存在 Decision 类型也拒绝。 |
| canonical fact / 未曝光 | 通过真实 writer 的原 canonicalization 保存逆序候选及对应索引，查询比较完整 canonical fact；非空 selected 不被误推为 context_exposed，delivered 和 published digest 保持空。 |
| 只读 witness 失败 | Unix fixture 真实以只读 handle 恢复原 witness，追加后取得 IndeterminateAfterLedgerCommit。live poison 对旧记录、新记录和缺失记录均拒绝；drop/reopen 后旧 A 有 ACK、尾 B 未 ACK，两文件字节无变化。 |

原 reopen 从独立 witness 文件取得 floor，重新打开同一 ledger；它在测试显式生命周期内发生，不在新查询方法中。它不是独立外部“双文件同时回滚”检测。persistent_state 检查原 ledger bytes、witness bytes、snapshot 与 witness frontier；不是只比较 resolver 回传值。全部四项仍为 authored_not_compiled；前三项声明为 portable，第四项 cfg(unix)，本审查没有把跨平台行为当成已执行事实。

## 4. 类型、可见性与构建

原 RetrievalAssignmentFact 和 HistoricalAppendReceiptV1 均支持 Clone/Debug/Eq/PartialEq，因此新增返回类型的 derive 与实际字段合同相符。production.rs、lib.rs 各新增一行导出；测试从原 historical_append_tests 子模块访问其私有 fixture helper，符合后代模块可见性。新测试未引入生产 test-only API。

Ledger Cargo 已有 pretty_assertions dev-dependency。BUILD.bazel 的原 codex_rust_crate/default source glob 及 qualification-lib 的 src/**/*.rs 包含新 sibling 测试文件，没有新增 include 文件、依赖或 lock。父 production.rs 虽大，此片只加导出；新增实际逻辑留在 326 行的 historical_append 模块内。

## 5. 后续执行义务

按原包协议在真实完整 workspace 运行 scoped 历史回归，记录实际 test counts、Unix 条件、失败/skip、原日志和最终格式化字节。既有字段和 helper 的字节身份应继续受保护。缺少运行工具或运行失败均不能由本静态审查转成通过；允许进入验证不等于允许跳过验证。

**独审结论：源码与 fixture 合同相符，未识别具体静态阻断，实际 Rust 资格仍未取得。**
