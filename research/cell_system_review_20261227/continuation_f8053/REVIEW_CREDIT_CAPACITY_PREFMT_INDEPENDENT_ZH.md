# Credit 保留容量：独立格式化前静态复核

## 结论与范围

对 `credit_capacity_candidate/` 的两份文件完成独立只读静态复核，未发现阻断问题。本复核没有修改作者源码、没有运行 Rust 测试，也没有审阅门后格式化版本。门执行与最终源码结论应引用各自独立记录，不由本文件代替。

## 冻结身份

- 已审 Credit protocol 前像 SHA-256：`0e499baf89e6a7e33744595a39f0e31792e72cc654a692215696d679d9d1c0eb`。
- 本次格式化前 protocol SHA-256：`40f10ae608adbc15ae2ee3db93117a1a84ff219eec66d566cd66dbcbc9408a02`。
- 本次格式化前 queue test SHA-256：`90f2611e41cb41a473f4fad3a201f7e8e8e0e3d0e92b4d8206b6d3e91bc572f6`。

对应文件均在 `audit_cell_runtime/credit_capacity_candidate/codex-rs/hepta-agentd/src/`，名称为 `shared_terminal_runtime_protocol.rs` 与 `shared_terminal_credit_queue_tests.rs`。另外实读 batch、allocator、allocation、evidence 的完整字段，以及 StableId 和 BoundedText 定义。

## 独立核对结果

可变容量字段为 allocations 向量及 N+6 个 StableId；后者经派生 Clone 逐层到 BoundedText 内的 String。最大 N=256，ID 有效 UTF-8 字节上限 128，故这部分有效 ID 字节最多 33,536。当前实现先保持原长度/ledger 约束，再深 clone batch 与 evidence；allocations 通过 into_boxed_slice().into_vec() 固定 capacity=len，之后才 try_send。

独立重新读取 Rust 1.96.0 官方 String、Vec、slice 源码：String.clone 委托 Vec.clone，后者用有效 slice 的 to_vec_in；普通 Clone 和 TrivialClone 分支均按有效长度分配。当前候选没有改成可能复用旧容量的 clone_from。三个 Git blob 分别为：

- String：`30e52f3e1be465f8b90f36eaf2704775d2efde87`。
- Vec：`5a0f6d3dc571caba1ef4dfb0aa8876fea2d027bc`。
- slice：`39e72e383eacb2743961a20f65d7b22993c7bbb5`。

来源为 https://github.com/rust-lang/rust/tree/1.96.0/library/alloc/src ，与作者 `P2_STDLIB_SOURCE_IDENTITY.json` 一致。

外层 variant、ledger binding、predecessor、所有 ID 内容、allocation 顺序、credit、时间字段、digest 与签名数组均保持原值。新增测试通过真实 call/mpsc 边界循环 Credit 与 HistoricalCredit，检查原分配脱离、完整 batch/evidence 相等及原签名输入字节相等；合成签名只用于字节保持，接收端返回 NotReady，没有提供新授权。

## 结论边界

这是已入队 Credit/HistoricalCredit 的保留容量修复，不是精确 RSS 上界；未覆盖调用方副本、未 poll 的 future、allocator 缓存或其他消息种类。String 新容量的推论绑定冻结标准库实现，单独的指针变化断言不充分。格式化后仍应确认保持 clone 的深复制语义；本次静态结论不包含门执行结果或最终格式化源码身份。
