# F44-01：初始化期间的持久化所有权

## 结论与范围

这是普通异步生命周期正确性问题的静态修复提案。固定基准为 `9b849ab60cb26677831b3fcac409317093e9585e`。本包只产生两个独立 postimage，没有修改生产工作树、运行 Rust、调用 H 或移动 Git ref。源码编译、正常回归实现与实际运行仍待 ROOT。

原文件：

- `codex-rs/thread-store/src/live_thread.rs`：Git `2f043800f252f1d32e1b22c4496fe42cec78f2be`，14,647 B。B44 已全文阅读 417 行。
- `codex-rs/core/src/session/session.rs`：Git `c96cadf1d2300b2bffe807e5f4f89acece375e4e`，80,374 B。该完整文件已在继承覆盖中；本次额外完整阅读改动所在的 persistence future、join 与提交/清理区域，不新增路径信用。
- 详细本次可见范围在 `CONTEXT_READ_LEDGER.json`；原有 full-file 信用与本次局部重新核对分开保存。

## 已确认的调用链

`LocalThreadStore` 的 `live_recorders` 是由 store 克隆共享的 Arc/Mutex/HashMap。每个 entry 保有 RolloutRecorder 与 WriterLockGuard，而不是仅由返回的 LiveThread 独占。其 `insert_live_recorder` 把 entry 放入 map；`ensure_live_recorder_absent` 会拒绝同一 thread 的后续 live writer。正常 `discard_thread` 移除该 entry，并按照现有合同保留已经持久化的数据。

证据为 `local/mod.rs` Git `15ab5471416e214c496fe265173befd30b448b9d`：124–144、290–337、420–452、492–504；`local/live_writer.rs` Git `3c48136272acd090451d200dbeb4020d5cf147d2`：25–122、201–216。B44 对后者已经全文读过。这里没有声称取消一定在某一历史执行中发生，也没有执行故障复现。

原 `LiveThreadInitGuard` 已在 44–91 行定义，正常提交时解除清理责任，Drop 在仍有 Tokio runtime 时发起现有 discard。原路径有三个空档：

1. `create_with_inherited_model_context` 在 132 行取得已建立 writer 的 LiveThread，随后 133–135 行等待 append/persist；这一段尚未持有 InitGuard。只有已返回 Err 的路径显式清理，取消 future 不经过 Err 分支。
2. `resume` 在 169 行成功注册 writer，170–187 行还可能等待 history；最终 Self 直到 189 行才构造。公开 API 的 `history=None` 路径存在这一段。当前 Core 在本文看到的 resume 调用传入 Some(history)，不能把该具体 caller 说成必经缺历史路径。
3. Core 923–1003 行的 persistence 子 future 返回 Option<LiveThread>；1064–1065 行 join 还要等 state/auth/MCP 子任务；InitGuard 在 1067 行以后才创建。即使 persistence 子任务正常先完成，仍应在等待其余初始化任务期间保留现有清理责任。

这三点是由静态控制流和资源持有者共同确认的范围，不是根据进程超时猜出的原因。

## 最小改动

`MINIMAL_FUNCTIONAL.patch` 包含两个文件、五个精确文本 hunk。所有原输入校验、线程 ID、metadata、owner、锁协议、历史数据和返回错误保持。

- inherited helper 成功创建 LiveThread 后立即持有 InitGuard；append 正常完成后 commit。
- resume 成功打开 backend 后先构造同一个 LiveThread，再持有 InitGuard；history 仍由同一个 store 读取，读回内容通过既有 metadata_sync 记录。
- Core persistence 子 future 直接返回已有 InitGuard（ephemeral 返回空 guard），从而 join 保存的已完成结果自身就持有清理责任；join 后只转移这个 guard，不新建第二个。
- 原显式 Err 清理前先解除新增 guard，继续原 discard 与原 warning/返回 Err。这样不把一个可能已经开始的显式清理转换成新的自动重试。

resume 的 metadata_sync 现在更早放进原 Arc<Mutex>，其第一次记录经原 mutex 访问。此时 LiveThread 尚未返回，另一个 clone 只在 InitGuard 内，未发布给并发 consumer。静态上未发现新的外部竞争，但仍需 Rust 与正常生命周期回归验证。

## 明确保留的边界

本提案不修改 InitGuard::discard 与 Drop 的既有实现，不添加后台等待器、超时、重试、owner bypass 或新公共 API。它解决上述普通初始化工作期间的清理责任空档；不声称解决：

- backend 自身尚未返回的 create/resume 内部取消；
- 已经进入原显式 error-cleanup future 后再次取消；
- Tokio runtime 或进程退出之后的异步清理完成保证。

尤其，Drop 发起清理不等于 OS writer 已经停止，也不等于远端操作终态已经确认。显式错误路径不新增重试，避免把未确认的清理结果解释为新的租约资格。

## 证据与后续

精确 preimage/postimage、SHA256、Git blob、行数和五处替换在 `MINIMAL_POSTIMAGE_REPLACEMENTS.json` 与 `MINIMAL_POSTIMAGE_SCOPE.json`。普通回归设计和原门见 `GATE_AND_REGRESSION_ZH.md`。可选 peer 当前明确为未审；不能把 ROOT 将来的编译结果或 peer 结论预填在本包。

本修复与模型训练的关系是可靠保存和恢复会话持久化上下文。它不新增 encoder、NDU solver、数值权重训练、权重冷加载或云端训练消费者。
