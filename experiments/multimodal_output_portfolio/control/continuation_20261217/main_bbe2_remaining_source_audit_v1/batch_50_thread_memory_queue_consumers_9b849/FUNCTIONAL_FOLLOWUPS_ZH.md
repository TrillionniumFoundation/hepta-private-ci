# B50 普通功能最小修复设计

固定源只读；0项目/测试/H/科学执行。没有生产postimage，本批不宣称修复部署。ROOT已指定先实施F49-01，F50三项按下表后续排队。

## F50-01：合法并发首次笔记可能把共享目录AlreadyExists当Fatal

状态：static_confirmed_not_executed。

实际原件：codex-rs/ext/memories/src/local/ad_hoc_note.rs（3410f6e176b1d5315a7bfda64a885e31cbd9be7a，42–82）；codex-rs/ext/memories/src/local.rs（f4b6cbf1c4cbabf617fb9e5ac58b50a3b937af48，24–36 / 101–107）；codex-rs/ext/memories/src/tools/ad_hoc_note.rs（0ce9cade6767dec9efaa1e8dc02c91004fa800d3，68–89）；codex-rs/ext/memories/src/tools/mod.rs（768f2788666cf2d32bfef8e5636f11fa39947517，95–113）。

正常场景：两个合法线程为同一codex_home写两个不同有效filename的首次笔记；共享目录没有跨调用者序列化。

依据：ensure_directory metadata=None 后create_dir?在AlreadyExists立即退出，后续非symlink目录复核没有机会执行；wrapper把Io映射Fatal。

最小变更：仅对create_dir的AlreadyExists进入既有metadata重新验证分支；仍拒绝非目录/链接，仍create_new拒绝笔记同名覆盖，其他Io原样传播。

有意义的普通回归：正常不同filename共享目录初始化；既有目录成功；同名笔记仍AlreadyExists；非目录仍原typed拒绝。用私有helper边界或既有测试模块可控等待，不新增公共API；不运行旧故障复现。

## F50-02：InProcess shutdown 提交消息的等待不在既有期限内

状态：static_confirmed_not_executed。

实际原件：codex-rs/app-server/src/in_process.rs（4efbf17c895ca6411d720d97ad9e41cc12f0f01f，102–105 / 333–356 / 579–654 / 715–741 / 751–781 / 997–1024）。

正常场景：正常事件消费者停止drain后请求关停，必达事件正等待有界event队列，client命令队列也尚有待处理项。

依据：shutdown的send.await在35秒ACK与5秒join timeout之前；consuming self仍保留event_rx至结束；同runtime在关键通知send.await内部不能poll client_rx。

最小变更：使consuming shutdown先明确结束事件接收责任，并把控制消息提交纳入现有有限预算；超时后仍按既有runtime/子任务清理责任处理，不能只把abort请求当已完成。精确实现需与高层app-server-client owner合同复核。

有意义的普通回归：普通有界in-memory channel/受控consumer等待fixture验证shutdown总等待受既有deadline约束；保留现有34秒analytics正常完成测试、终态通知正常交付与request错误回传，不新增网络/攻击复现。

## F50-03：旧status guard异步释放可重新标记已关闭thread为loaded

状态：static_confirmed_not_executed。

实际原件：codex-rs/app-server/src/thread_status.rs（4f0a83e7056b987b52ae372a49ade989a5c527e6，25–57 / 164–190 / 209–220 / 262–281 / 336–367）；codex-rs/app-server/src/bespoke_event_handling.rs（e15d859cce6288c5c27986d65e37bf20364b299c，589–616 / 1251–1255 / 1370–1379 / 1956–1975）。

正常场景：正常异步approval response任务拥有guard；关闭/移除watch或下一turn重置计数后，旧guard的Drop生成的独立release任务才获得state锁。

依据：生产调用把guard移入tokio::spawn response任务。Drop本身另spawn release；无generation/instance token。release调用同一update_runtime，entry().or_default且无条件is_loaded=true；因此关闭/删除后的旧release可重建Idle状态，也可减到后来turn的计数。

最小变更：release只查找已有相同watch/turn代身份，不创建entry、不把loaded设true；每次清除/关闭/重建pending责任推进epoch，guard保存捕获epoch，旧epoch释放无操作。保留正常当前guard计数递减和现有通知语义。

有意义的普通回归：普通manager单元生命周期：获得guard→shutdown/remove→drop旧guard→状态保持NotLoaded且无幽灵entry；重开新turn并获得新guard后旧guard不减新计数；当前guard仍正常清除自己的pending。采用现有Tokio受控任务/Notify，不做网络或攻击流程。

## 原门与边界

依赖/锁定变化需按根AGENTS（faa57cc0db48123e1011f1eb47692cd3bbbcfc3a）执行just bazel-lock-update并包括MODULE.bazel.lock；格式just fmt；scoped fix/Clippy及just test原crate门由ROOT执行，原deadline/retry/测试集合不放宽。未预填任何新测试通过，也没有权限、owner、租约、fence或UNKNOWN放宽。F50-02还须先全文核上层app-server-client消费合同。F50-03仅展示/计数问题，不是授权结论。
