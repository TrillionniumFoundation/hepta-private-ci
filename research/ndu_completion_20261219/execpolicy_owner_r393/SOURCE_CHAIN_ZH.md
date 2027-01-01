# 真实调用、取消与所有者范围

## 1. 固定来源

本次生产父 ef53c581eb283faba7ee9b26fa64fd0caadc08be。exec_policy.rs blob f24b062469d579929739c2cb4221661499ca9248，39414 B，1129 行；amend.rs blob e25fd1bd91440fb349e3979151aba62eb5c16ed8，11119 B，337 行。两件原文已全文语义读取。当前 Session/support 的具体读取区间单列 READ_SCOPE.json；保存全文不等于再次全文审计。

SessionServices（state/service.rs:46–100）保存 Arc<ExecPolicyManager>。manager::new（旧 exec_policy.rs:290–296）创建一个 ArcSwap 和一个容量 1 semaphore；current:307–309 直接 load_full。两个修改方法共享同一 semaphore。搜索结果仅用于发现调用，不作为穷尽性证明。

## 2. 命令批准

session/handlers.rs:196–224 的 exec_approval 处理 ApprovedExecpolicyAmendment，直接 await Session::persist_execpolicy_amendment；错误先生成 Warning，之后原 decision 仍走 notify_approval。Session:2530–2547 在 state lock 内读取 codex_home，随后直接 await append_amendment_and_update。本修复没有改变上述批准/通知顺序、错误展示或权限含义。

## 3. 网络批准和反证

tools/network_approval.rs:1010–1025 创建真实 decider：升级 Weak<Session> 后直接 await handle_inline_policy_request。854–950 的 Allow/Deny amendment 分支调用 Session::persist_network_policy_amendment。

Session:2582–2645 先持 managed_network_proxy_refresh_lock，验证 approved host，再读取 codex_home。如果 live proxy 存在，先 add_allowed_domain/add_denied_domain，并在下一次 fallible await 前调用 on_policy_applied；然后才 await manager 的 append_network_rule_and_update。没有 live proxy 时，原 callback 位于 manager 返回成功后。此完整行为不变。不能把 manager 的旧内存发布窗口概括成“proxy 必然回退”或“所有网络请求必然丢批准”。

PendingHostApprovalOwner:273–360 的 Drop 保留 decision_on_drop、同步 publish，并仅在 Arc::ptr_eq 时移除本代 pending。它与 manager 的 disk/policy 配对是两个责任域。本包不移动该 owner、不修改 session cache/refresh gate、也不声称取消时 callback 已必然执行。

真实运输接点已保存在 command/effect7 packet：network-proxy/request_disconnect.rs 45 行完整读取；http_proxy CONNECT 219–303 将 evaluate_host_policy future 包入 track_http_request；network_policy 302–386 await decider。本次不将未完整重读的 HTTP/网络文件计为全读。反例前提明确是这个异步 policy future 确实被丢弃，而非仅观察某个 TCP 状态就推断取消发生。

## 4. 原 writer 与取消交错

execpolicy/amend.rs:65–125 对前缀/网络字段保持原验证和字符串构造；127–145 创建规则父目录；147–192 OpenOptions(create/read/append)，取得真实 File::lock，读取原全文，完整行去重，再补 LF/追加。此锁串行文件 writer，但不覆盖 caller 后续的内存更新；函数也没有 fsync。

旧代码可达调度：
1. caller A 得到 manager permit，提交真实 blocking append。
2. worker 尚未返回时 caller A 被丢弃。JoinHandle drop 不停止已开始的 blocking 工作；borrowed permit 随 caller 释放。
3. worker 可继续成功写文件。原内存 load/add/store 在被丢弃的 caller continuation 中，因而不再执行。
4. 同 manager 的 B 已可进入。磁盘 writer 的文件锁不恢复 A 已消失的内存发布步骤。

这是一条源码可达交错，不是实际生产事故或已运行回归。

## 5. 最小所有者修复

manager 的两个私有字段改成 Arc<ArcSwap<Policy>> 与 Arc<Semaphore>。两个方法 acquire_owned，在同一次无 await 的提交前缀内 clone inputs/Arc，closure 持有 OwnedSemaphorePermit，然后执行原 append→原 Result 映射→load/add/store。permit 在返回/错误/panic 后释放，或未启动 closure 被 runtime 丢弃时随 closure 释放。仍在等待的 caller 从同一 JoinHandle 收到原 Result 或 JoinBlockingTask。

前缀 already_allowed 条件、check options、Forbidden fallback、add_prefix_rule 的 Allow 和网络 protocol/decision/justification 都逐项保留。已有错误枚举未改。append 错误仍先于 add-rule；失败不会伪报成功或重新派发 native/write。

## 6. 文档来源与限制

- Tokio 1.53.3 spawn_blocking：已开始的 blocking 工作不能通过普通 abort 停止，runtime 关闭可能等待它。https://docs.rs/tokio/1.53.3/tokio/task/fn.spawn_blocking.html （retrieval turn777907981view0）。
- Tokio 1.53.3 JoinHandle：drop 丢弃观察者并 detach。https://docs.rs/tokio/1.53.3/tokio/task/struct.JoinHandle.html （turn777907981view1）。
- Tokio 1.53.3 Semaphore：Arc::acquire_owned 返回可移入另一个任务的 owned permit；permit drop 归还容量。https://docs.rs/tokio/1.53.3/tokio/sync/struct.Semaphore.html （turn651669437view0）。
- Rust File 官方当前页面实际 served 1.101.0，列 lock/unlock since1.89、create_new since1.77。https://doc.rust-lang.org/std/fs/struct.File.html （turn375053929view0）。1.96.0 固定页面此次不可读，未冒称查到该版；本仓固定 writer 本身已使用 File::lock，编译是否成立仍由锁定1.96正常门判断。

未声称文件/内存跨崩溃原子提交、多个不同 manager 的统一政策事务、所有 callback 完成、panic 语义完全不变，或 cancelled caller 仍能收到错误。
