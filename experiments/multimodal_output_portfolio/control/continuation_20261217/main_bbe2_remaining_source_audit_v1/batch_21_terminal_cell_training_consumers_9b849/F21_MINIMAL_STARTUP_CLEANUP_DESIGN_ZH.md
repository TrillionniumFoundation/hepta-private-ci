# F21-01：qualification host 启动期间的任务所有权修复设计

状态：源路径已确认；任务存活后果是基于 async task 所有权语义的静态推断，未运行或复现。本文件只给最小普通功能设计，不应用补丁，也不修改正式运行资源或权限。

## 1. 精确原路径

固定源 codex-rs/hepta-agentd/src/test_support.rs，Git ac7ba596d49ed5fad98f7a33a9066e71a6ffddef，351 行。本批全文阅读 b21r011–012；另在冻结前复核 135–200、285–320，不增加覆盖信用。

- 141–158：创建 CancellationToken，bind 后分别 tokio::spawn control.run 和 run_app_server；两个 JoinHandle 暂为局部变量。
- 160–185：App Server 先退出、等待 socket 超时、mark_app_server_ready 失败、构造 client 失败、等待 control health 超时，均可在 Self 建成前退出。
- 187–195：成功后才将 token、两个 handle、临时 root 与 store 交给 CognitiveTestHost。
- 291–301：已有 shutdown 会 cancel、abort 并 await 两个 handle。
- 304–314：已有 Self::drop 会 cancel 并 abort；但尚未构造 Self 的错误路径不会调用它。

因此，当前源码没有为“首个任务已 spawn、host 尚未成功返回”的区间建立显式 cleanup owner。默认 JoinHandle 丢弃不是显式 abort；仅丢本地 token 也没有调用 cancel。至少 control 已启动后，任何后续失败都可能留下仍在 runtime 中运行的 task，直到别的停止条件或 runtime teardown。这里没有断言每个错误必然产生存活 task，更不推断历史远端任务的卡住、OOM 或遗留进程原因。

## 2. 最小所有权改动

优先使用已有字段和已有 shutdown 机制，避免引入依赖：

1. 在第一次 spawn 之前形成一个持有 root/store/token 的临时 owner，两个 task 字段初值 None。可以提前构造 CognitiveTestHost，或使用一个私有 StartupTasks guard；关键是所有权必须早于任务启动。
2. 每次 spawn 后立即将 handle 放进 owner，在两者之间不插入可中断 await。保持原 state/prerequisites/socket/health/timeout/admission 检查。
3. socket 轮询需要观察 app_server_task 时，借用检查 is_finished；如果要 await，则先 take 唯一 handle，避免双 join 或把仍在运行的 handle 无主地丢弃。
4. 普通启动错误先保留原错误，再走有界 cancel/abort/join 清理，最后返回原错误；root 与 store 至少保留到这段显式清理结束。不用“已经发出 abort”冒充“已 join 观察终态”。
5. 如果调用者直接取消整个启动 future，Drop fallback 至少 cancel/abort 全部已登记 handle。Drop 不能 await，故不能由此声称终态已观测；需要明确与正常错误路径的 async 清理结果区分。
6. 成功路径只转移同一个 owner，既有显式 shutdown 与 Drop 继续有效，不再有第二套 token 或重复任务。

这是 test/qualification harness 的局部资源修复。不能借此改变 production RuntimeTasks 的 required/optional 语义、用户 HOME、generation、lease、selection、FinalUse 或当前健康判断。

## 3. 窄回归要求

应通过私有 task factory/readiness fixture 注入正常启动失败，不依赖外部服务：

- control task 已启动，App Server 在 readiness 前正常返回错误：构造返回原错误，control 被取消/结束，两个 handle 均被消费，临时资源清理顺序可见。
- App Server 不生成 socket 或 health 始终未 ready：在原 timeout 内失败，两个任务都收到停止请求，正常错误路径 join 完毕；不能扩长原 timeout 让失败消失。
- 调用者在第一个/第二个任务启动后取消 start future：Drop fallback 不遗失 task owner，断言取消/abort 已请求；若测试进一步等待终态，明确这是单独 observation。
- 成功 start → 正常 shutdown → 重复 Drop 不重复调用后端；已有 owner/state/ledger 语义不变。
- cleanup 本身产生 join error 时保留 startup cause 与 cleanup outcome，不能报初始化成功。

验证由 ROOT 在当前 preimage 的隔离完整 checkout 中实施，按 just test/just fmt。当前未创建补丁、未编译、未运行任何回归，不能把本设计计为 blocker 已闭合。

## 4. 与旧发现的关系

F19-02 是 supervisor 已 spawn 进程在 lease 发布失败时的 cleanup owner 缺口；本发现是另一文件、另一运行对象的 startup-task 缺口，不复用其生产缺陷信用。F20-01 是已运行关键 cognitive store handle 失效后的 readiness 缓存，仍是独立问题。Batch21 的 runtime_shutdown_outcomes.rs 只覆盖已经登记进 RuntimeTasks 的任务关闭，不能自动覆盖本文件 Self 尚未建成的区间。
