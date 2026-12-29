# Credit 队列保留容量独立静态审查

本片以已过 Credit 门并独立核对的 protocol SHA-256 `0e499baf89e6a7e33744595a39f0e31792e72cc654a692215696d679d9d1c0eb` 为 preimage。这里记录静态结论；实际门结果由 `CREDIT_CAPACITY_MANIFEST.json` 和后续 final review 提供。首次门因测试的 Result::expect 要求公共 reply 实现 Debug 而编译失败，已仅改断言，不新增公共 trait，也不算作测试通过。

## 真实资源边界

原 allocations 长度检查不能拒绝 len=1、capacity=8192 的 Vec。StableId::new(String) 同样保留原分配；BoundedText 验证的是有效字节长度。StableId 实际字节上限为 **128**。

补丁在原长度与非零 ledger identity 检查之后、真实 mpsc::try_send 之前，深复制 batch/evidence 的有效内容，并通过 into_boxed_slice().into_vec() 将 allocations 的 capacity 固定为有效长度。替换后队列不再持有调用方的大容量分配；不排序、截断、重分配 credit 或重签名。

N 个 allocation 对应 N+6 个 ID：batch 三个、allocator 一个、各 target 一个、evidence 两个。最多 262 个、33,536 个有效 ID 字节。唯一可变容器是 allocations，其余字段定长。该界只覆盖这两个消息种类的新有效内容分配，不承诺精确进程 RSS，不约束调用方副本、未 poll future、allocator 缓存或其他消息。

## 所有字段与字节保持

| 字段组 | 核对结果 |
| --- | --- |
| 外层 variant、ledger_binding_digest、predecessor | 保持原值；仍区分写入与只读历史 |
| batch_id、episode_id、outcome_id、allocator.principal_id | 深复制原 UTF-8 内容 |
| allocator credential_chain_digest、signing_key_digest、scope_digest、authority_epoch、authenticated_at、expires_at | 原值复制；不刷新身份或时间 |
| allocations target_id、credit 及顺序 | 深复制 target_id，credit 和顺序完全不变 |
| terminal_outcome、conservation_residual、support_digest、finalized | 原值复制 |
| evidence_id、principal_id | 深复制原字符串 |
| evidence role、trust_digest、scope_digest、objective_digest、authority_epoch、issued_at、expires_at、payload_digest、signature | 原值复制；原签名数组和签名输入不变 |

## 实现依据与回归边界

已读取实际门所用 Rust 1.96 的官方 1.96.0 tag：String::clone 调用 Vec::clone，后者对有效 slice 调用 to_vec_in；Clone 和 TrivialClone 两分支均按 s.len() 分配，不沿用旧 capacity。这里不能改成可能复用旧容量的 clone_from。固定 Git blob 见 `P2_STDLIB_SOURCE_IDENTITY.json`。标准库依据：[String](https://github.com/rust-lang/rust/blob/1.96.0/library/alloc/src/string.rs)、[Vec](https://github.com/rust-lang/rust/blob/1.96.0/library/alloc/src/vec/mod.rs)、[slice](https://github.com/rust-lang/rust/blob/1.96.0/library/alloc/src/slice.rs)。

项目固定源：[StableId](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-types/src/identity.rs)、[BoundedText](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-types/src/bounded.rs)、[batch/allocator](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-learning-ledger/src/causal_v2.rs)、[evidence 完整字段与签名输入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-learning-ledger/src/signed_evidence.rs)。

新增测试通过真实 SharedTerminalRuntimeHandleV1::call 和 mpsc 队列覆盖 Credit 与 HistoricalCredit。输入 Vec 长度为 1、capacity 为 8192；七个短 ID 各由 capacity 1 MiB 的 String 构造，先验证原构造器保留其指针。收件侧检查 Vec capacity=1、七个 ID 脱离原分配、batch/evidence 完整相等，以及原 signing payload 和 signing bytes 相等。指针变化单独不能证明新容量大小，故另核对冻结标准库的有效长度分配路径。

合成 signature 仅用于字节保持检查；接收端返回 NotReady，不运行 ledger 准入，不把它当作授权。没有新增 signer、writer、issuer 或自动采用入口。final source review 必须检查 scoped fix 没有将 clone 改写成 clone_from；测试执行在格式化前，不能只靠旧测试成功忽略门后语义变化。
