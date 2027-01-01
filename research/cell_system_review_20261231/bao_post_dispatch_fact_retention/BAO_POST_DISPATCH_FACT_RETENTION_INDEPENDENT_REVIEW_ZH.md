# Bao 派发后事实保留 R0：独立源码审查

## 结论与执行范围

对 transport 554e0e7b2971ee812931857afeba4fd36ef5c7f6（127,915 B，SHA256 55dd904e608b3cc5e8231d3530121a56a10b8515d08395e532a7e865f1ef5e0c）完成独立只读审查。基点 d9510860b5238cfa7aab6b9f272104bfba8c4d4d。未发现需要阻断送编译的生产逻辑、Rust 类型/模块或依赖问题。

这不是编译或测试通过：本审查 Rust、rustfmt、TLS provider、HIA/native 执行均为 0。三项新增测试保持 authored_not_compiled。仍需原 workspace 的 just fmt 与 just test -p codex-hepta-bao-adapter；不能以本报告代替真实 Linux/Unix 回归。

审查者全文读取两份原父文件、三份候选、全部 patch、原 TLS/签名 fixture，并追读 AuthBus host、quota、settlement、recovery、trusted-time 的实际实现。两个原父均从固定基点重新取得，blob 与 transport 相同；三候选分别核 SHA256 和 Git blob 回读。独立 V8 hunk 解释器把全部 3 个 patch 从原 before 重建为候选，3/3 逐字相等；没有运行 git apply 或 Rust。

## 1. 三处错误改写保留了派发后事实

生产变更为 34 增、10 删，位于原 https_consumer.rs 的四个 patch hunk，语义上三处。

第一处在 ambiguous_after_dispatch 分支：原 provider 已返回 ConsumerIndeterminate、timeout/transport 等不确定结果之后，辅助 trusted_time 生产失败不再通过问号覆盖原结果。能获得并认证时间时仍尝试原 mark_indeterminate；时间缺失或被拒绝时保留已持久的 DispatchAttempted 行，并返回原 reservation_id 与原 provider_error。没有退款、再取凭据、再发请求或虚构完成。mark_indeterminate 自身错误原来就被保守忽略，这一点未被扩张为成功证明。

第二、三处在 settle_observed：trusted_time 生产失败、settlement_evidence 生产失败现在进入已有 SettlementPending，移动保存原 Option<BaoSecretReceipt>、原 reservation_id 与控制错误字符串。原来这些位置直接问号返回，已知成功交付的 receipt 会离开错误载荷。新的 return 分支立即结束函数，receipt 的所有权不会继续落入后续成功路径；没有复制 secret bytes，也没有产生新的授权值。

时间认证失败、issuer 查询失败和 settle 失败本来就走同一 SettlementPending 结构，本补丁使两个更早的生产失败使用一致的已存在载荷。成功后仍返回原 receipt；所有 status、amount、terminal evidence digest 和实际 settle 调用参数不变。

## 2. 权限、费用和当前性保持原合同

原顺序保持 authenticated time → policy → reserve → durable dispatch → claim_final_use → HTTPS/校验 → deliver_final_use → signed settlement。新代码没有修改以下边界：

- policy revision、quota revision、operation_id、effect digest、amount、expiry 的校验与原 reserve；
- 请求目的地、CA、namespace/version/secret digest 的绑定；
- FinalUse 的原 claim、revocation fence、单次 consumer 交付；
- AuthBus issuer enrollment/当前 key epoch、可信时间认证、settlement 签名核验；
- Completed/Rejected 及 observed_cost 的规则。

已读原 settlement_store：只有 DispatchAttempted 或 Indeterminate 可接受首次 terminal settlement；signed claims 仍绑定原 reservation/operation，且 cost 不得超过 amount。重复完全相同的 settlement 走原 idempotency 分支，不再次消耗 quota。Settlement 返回 AuthorityPosture::DENY_ALL，因此费用结算不是新的动作权限或成功科学观察。

本补丁只保留已有错误载荷中的 receipt。BaoSecretReceipt 是请求/响应/secret 的 digest、version 和长度，不含 secret 明文；receipt 的存在不绕过独立 settlement signer。不能将任意调用者保留的 JSON 当成独立签名、真实外部观察或 owner 当前性。

## 3. 故障注入确实排在原 HTTP/consumer 之后

新 FailingEvidence 包装原 AuthBusEvidence。夹具初始化原来的两个时间调用先完成，再把 wrapper.time_calls 从 0 开始计数。因此 consume_kv_v2_with_authbus 中：

1. wrapper 第一次 time 用于准入和 reservation；
2. 第二次 time 用于 durable dispatch；
3. 第三次才是 provider 返回后 settlement 或 indeterminate 路径的辅助时间。

TerminalTime 恰在第三次返回错误；TerminalSettlement 让第三次真实签名时间成功，随后在 settlement evidence 生产处注入错误。没有改 policy/FinalUse fixture 来跳过网络，也没有用 mock Bao provider。

两个成功场景要求真实 BaoClient 完成 TLS body/版本/digest 校验，consumer 收到原 SECRET 并计数为 1，然后才可能得到 SettlementPending。测试还等待原 server task 返回，并检查实际 GET 路径与版本，故源码安排不会在仅绑定端口或未调用 provider 时误满足成功预期。ambiguous 场景则令同一个真实 consumer 收到 bytes 后返回 Err(())，要求 provider_error 保持 ConsumerIndeterminate、callback=1、time_calls=3、settlement_calls=0。

上述是测试源的实际控制依赖分析，不表示这三条测试已经运行。server/helper 是原 HTTPS 测试中的本地 TLS fixture，新增文件没有替换其传输函数。

## 4. 原数据库与外部 checkpoint 的重开语义

每条新测试保留原 database TempDir 和独立 checkpoint TempDir，先读取 DispatchAttempted 行和 held quota，再显式 drop(authbus)，以同一数据库路径、同一外部 checkpoint 与同一 owner_id 调用 AuthBusAuthorityHost::open。

原 host.open 先进行 checkpoint 对账，再逐批执行 reconcile_after_restart。原 recovery.rs 对 DispatchAttempted 只把 state 改为 Indeterminate 并增加 reservation revision，不更新原其他字段或 quota。这与测试对完整 QuotaReservation 的预期一致；并非重新开一份空数据库或新增 operation/grant。

成功场景从调用者仍持有的原 receipt 计算同一 terminal digest，使用原 fixture 的下一条真实签名时间，签发并提交原 reservation 的 Completed settlement。原 issuer、原 operation、原 amount 均保留。两次 settle 使用相同 signed evidence/time：authority_store::advance_time 接受逐字段相同的时间样本，settlement_store 的第二次调用返回既有 settlement。因此测试的“reserved 减 amount、consumed 加 amount、quota revision 只加一次”与真实实现相符。

ambiguous 场景仅核重开后 Indeterminate 与 held quota，不提交 terminal、不退款，也不再触发 provider。所有测试恢复段均未调用 Bao consume、FinalUse claim 或 consumer callback。

准确范围仍是“同进程中关闭原 AuthBus host 并重开原存储”；已交付 receipt 保留在调用者内存。它没有模拟 OS 崩溃、跨进程 receipt 序列化或业务工作流的持久保存。该未闭合范围已在作者 manifest 与注释明确写出，不应在发布说明扩张为 durable cross-owner 观察恢复。

## 5. Rust 接线、借用与构建范围

新增子模块通过原 Unix-gated https_consumer_tests.rs 的显式 path hook 引入，祖先为 cfg(all(test, unix))。super::* 可访问原父 fixture 和类型；pretty_assertions 在真实固定 Cargo.toml 的 dev-dependencies 中已经声明，不需要新增依赖。测试使用的 ReservationState、QuotaSnapshot、QuotaReservation、Settlement 均有所需 Eq/PartialEq/Debug；Digest32/可选终态字段的使用未引入跨分支 move。

settle_observed 的 receipt 只在终止错误分支移动。trusted_time 的 observed 值在 await 期间拥有独立局部绑定；对 evidence 的可变借用不跨入其他并行调用。现有 authbus 引用、SettlementStatus 与 receipt 签名未变，没有新公开类型或返回类型变更。静态阅读未发现未声明宏、错误 path 或明显 borrow/type blocker；仍须 compiler 确认。

Bazel crate 原 BUILD 使用 codex_rust_crate，固定根 defs.bzl 的默认 lib srcs 为 src/**/*.rs，测试 dev-dependencies 也参与原宏。新 sibling test 文件会被原 glob 纳入；没有新增 include_bytes/include_str 数据，所以不需另加 compile_data。Cargo/lock/BUILD 均未修改。

## 6. 覆盖边界与发布口径

三项 authored 回归分别覆盖：

| 测试 | 预期保留 |
|---|---|
| terminal_time_failure_retains_delivered_receipt_for_original_owner_settlement | 已成功交付 receipt、原 reservation、held quota；原存储重开后只结算一次 |
| terminal_signing_failure_retains_delivered_receipt_for_original_owner_settlement | 已成功交付 receipt；辅助签发失败不覆盖它；原存储重开后同证据幂等 |
| ambiguous_consumer_and_time_failure_keep_original_reservation_indeterminate | 原 ConsumerIndeterminate、原 reservation；无 terminal/退款/重发 |

新测试不宣称穷尽所有 AuthBus storage/issuer/time 验证错误，也不新增普通业务 caller 自动持久化 receipt 的工作流。该窄补丁可送原编译和回归门；最终通过数量、跳过和平台范围必须由实际 CI 产生。

## 固定源码索引

| 源 | 固定 Git blob |
|---|---|
| 原 https_consumer.rs | 2fc9ce3431897ee1a9bce4485fc5d8a230a05066 |
| 候选 https_consumer.rs | 1da7acb08a2b4439a394ba8f2934cd572255c741 |
| 原 https_consumer_tests.rs | 82d4eb7cf7df7dc8181ecfbb6c06473f8b156d8a |
| 候选 https_consumer_tests.rs | e4ec9fe11812ef2027cd4b4a51ef7df63e75aba4 |
| 新 settlement_failure_tests | fd78ba269d81d3988edebf03c9a87fff237df1f4 |
| hepta-bao-adapter/Cargo.toml | dd509b3676bc50d1172128051de59f489acb73d4 |
| AuthBus host.rs | fe6c50a8f0922bd39340fe83d5c7ba36ea81ca46 |
| AuthBus quota.rs | 8640126ce4a6e4e53fb661c6cd7e744491c482c8 |
| AuthBus settlement.rs | cbaa2baacffc63e9be95c1cfa5f7cdd480d3a3ac |
| AuthBus settlement_store.rs | 7c5287550181ecd961442a0bde8dcedbd5c4c5af |
| AuthBus recovery.rs | 4e632ce769cb2577fb109cfb49427e0f88175fdb |
| AuthBus authority_store.rs | 1ba2599b4fd1b4b8a2c784330e2d7caeabe03f79 |
| Bao BUILD.bazel | 992e8c83f351df0e5af276209cbfa02bfa2b0fd5 |
| 根 defs.bzl | 2192bc6d945bf42bf02393d4d196ab0817760226 |

原件可按上述固定基点在 [hepta-bao-adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-bao-adapter) 与 [hepta-authbus](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-authbus/src) 回读。候选使用明确 blob 身份，未由本审查更新任何 branch、PR 或主线。
