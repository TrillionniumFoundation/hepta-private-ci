# NetworkProxyHandle 取消所有权：独立窄审

## 结论和执行范围

对固定候选 `cb9efd9a586d5ebce27b30c1bcf214c8e6324f05` 的生产差分、完整 `proxy.rs` 后像、五个新回归定义、共同依赖合同及已定位真实 caller 接合，未发现需要阻止正常 Rust 门的确定源码错误。此结论是 **SOURCE_ONLY**：本次没有执行 Rust、AST、编译、测试、H、模型，也没有修改候选或任何普通 Git ref。五个新测试仍为 UNRUN；静态类型/API 审阅不能代替编译和正常门。

原候选 240806 B / SHA256 `b0b5dc22bdac543a2a065031823469278220defa8d20942318306038d0d85603`；共同来源包 `d1ef1c5cf05a5221c743f1c03c6fcf88a5d74f30`，1495053 B / `eb6a3f203b79c267007d2810486c4c8e3b43bbb4df79a492a0b8edfd95b906ce`。本次已核两包整件与各成员身份。研究基线为 `8fa45dd4e2383a6a1aafb4d6cb9cf07c77af0521`，不是对其它 head 的无条件适用声明。

## H1：wait 中所有权与消费完成边界

旧 `wait` 在等待 HTTP 前，把 HTTP 和 SOCKS 的 JoinHandle 都从 `self` 移出。此时丢弃 wait future，会丢弃两个局部 JoinHandle；原 `Drop` 只能看到已经清空的字段。Tokio JoinHandle 的普通 drop 会分离任务，因此不能从 owner 的 Drop 推出两监听任务已经收尾。

后像对 `self.http_task.as_mut()` 和 `self.socks_task.as_mut()` 顺序 await，等待期间所有权仍在 self。每个 await 返回后，立即 take 并 drop 已消费的 handle，且中间没有新的 await。因此：等待 Pending 时取消会把未消费 handle 交回原 Drop 路径；已经 Ready 的 handle 则在下一悬挂点之前移除，不会让后续取消清理重新 poll 一个已经交付结果的 JoinHandle。

非词法借用可在 await 结果交付后结束；`http_result` 持有的是结果值，不是字段借用。随后 take 不改变 HTTP-first 错误优先级：原 `http_result??` 和 SOCKS 双层 Result 的展开顺序仍在全部正常收尾之后。HTTP 的原 anyhow/io 错误没有转换成字符串或丢失类型。`completed` 也仍在 environment 清理完成后才设 true。

这只补全已存在 Drop 路径中的所有权，不新增 runtime，不改变 Windows route 先撤销的语义，也不保证无 runtime 或 runtime shutdown 时 Drop 中的 `tokio::spawn` 能执行。

## H2：shutdown 和 drained environment 的取消窗口

`abort_tasks` 在第一次 join 的 await 之前，同步遍历两个现存 handle 并调用 abort。以后即使在第一个 join 上取消，第二个任务也已经收到取消请求。后续 `abort_task` 再次 abort 是相同任务上的重复请求；原忽略任务错误的 shutdown 语义未变。

`abort_environment_proxies` 仍先在标准 Mutex 内 drain 成局部 Vec，并在释放锁后清理。新同步第一遍针对整个 drained 集合的所有 `ListenerTasks` 发出 abort，然后第二遍才依原顺序 join。因此取消第二遍不会再产生“map 已空、尚未处理的局部 handle 被 drop 而任务继续执行”的原窗口。不存在持该 Mutex 跨 await 的新路径。

Windows `SharedIngress` 不被误当监听任务调用 abort；它保留原 route 所有权/drop 机制。该证明只覆盖这次 drain 已取出的集合；其他 NetworkProxy clone 在 drain 后新建的 environment entry 不在此集合内。它也不自动控制监听任务再派生的 descendants。

## H3：真实 caller 的适用范围

完整 `process_sandbox.rs` 表明 `prepare_managed_network` 调用真实 `proxy.run()`，将返回的 `NetworkProxyHandle` 放入 `PreparedExecRequest`；公开 crate 仍导出同一 handle 类型，没有 public signature 或错误类型更改。

`local_process.rs` 的已审接合段为 100–122、410–460、1000–1097：句柄随成功启动进入 `RunningProcess.network_proxy_handle`。`maybe_emit_closed` 在进程退出且两输出流均关闭后，将 handle 从 map 中 take 出，释放进程 map 锁，再调用 `shutdown().await`。本修复能覆盖这个 shutdown future 自身在 await 上取消的所有权窗口。

不能把“RPC 调用被取消”直接等同为上述独立 output/watch task 被取消。原 caller 会在 Closed 事件发布后等待 shutdown，再通知并安排保留清理；该事件时序、retention 与 RPC 取消传播本次均未改。完整 caller 原文随包保留，但本次对 `local_process.rs` 只主张上述精确段的接合审阅，不冒充整份文件的新审计。

## H4：五个回归定义的辨别力

| 新测试 | 实际经过的 API 与握手 | 能区分的缺陷 | 明确边界 |
| --- | --- | --- | --- |
| `cancelling_wait_keeps_both_listener_tasks_owned_until_cleanup` | 两任务先通过 oneshot 声明进入自身 pending body；手动 poll 真实 wait 为 Pending，再 drop | 旧 wait 先移出两个 handle 导致清理不再拥有它们 | 控制任务体，不是外部 TCP 集成 |
| `cancelling_shutdown_aborts_both_listeners_before_waiting_for_either` | current-thread runtime；真实 shutdown 第一次 poll 停于尚未调度完成的 abort/join | 旧实现尚未给 SOCKS 发出 abort | 依赖协作任务和活 runtime，不是硬实时上界 |
| `cancelling_shutdown_aborts_every_drained_environment_listener` | 已完成 main listener，加两个 environment / 四个已启动任务；观察真实 map 已空后 drop | 旧 drain 后逐个 abort/join 会遗失未处理任务的取消请求 | 只覆盖已 drain 集合 |
| `cancelling_wait_after_http_completion_still_cleans_environment_listeners` | HTTP 已完成，wait 在 SOCKS Pending；取消并观察 SOCKS 与 environment endpoint 关闭 | 检查已消费 HTTP handle 在下一等待前确实被移除，以及环境清理仍可继续 | 不声称整条 production caller 被实际调度过 |
| `wait_preserves_the_original_http_error_after_joining_both_tasks` | 两个真正返回不同 io::Error 的 spawned tasks，经真实 wait | 保留 HTTP-first 原 typed error | 不覆盖所有 JoinError / panic 组合 |

前四例的 readiness send 与随后的 pending 之间没有 await。current-thread fixture 在手动 poll 返回前不会调度其它任务，因此第一次 abort 后 join 的 Pending 位置有源码依据，不是一次 yield 的时序猜测。`completed_listener` 在 readiness send 后同步返回，current-thread 的接收者重新运行时可观察 is_finished。第五例继续检查可 downcast 的原 `std::io::ErrorKind::PermissionDenied`。

五秒 timeout 只用于 fixture 等待已拥有 endpoint 的关闭，没有改 production 超时。公共 API、HashMap/Mutex 字段、JoinHandle 的 Result 类型以及 sibling test module 接线在本次源码范围内一致。没有发现确定编译/API 错配；这不是已编译结论。

## H5：依赖、规则与正常门

共同包保留锁定 Tokio 1.53.3 的 JoinHandle 原文，其 `&mut JoinHandle` 取消安全、普通 drop 分离任务以及 abort 是取消请求的定义支持上述分析。共同包的 tokio-util 0.7.18 文档只是先前方案对照，0.7.20 文档读取失败也被保留；最终候选没有使用该 wrapper、没有新增 tokio-util 依赖，不能把那份对照文档当成已验证依赖实现。

候选只改原 proxy 私有实现并添加 sibling `proxy_handle_lifecycle_tests.rs`。原 inline tests 未作迁移或重写；Cargo/BUILD/锁文件、权限、环境策略、计费、队列上限均不变。`COMPLETE.patch` 的总 242 行变更仍在既有窄变更范围内。

下一步仍应由正常 owner 在适用树上核 exact before / 新路径不存在，再按共同包执行 `just test --locked -p codex-network-proxy` → `just fix --locked -p codex-network-proxy` → `just fmt`。本审阅不派发命令，不用五个单独 filtered tests 代替整 crate 正常门，也不要求 fix/fmt 后新增重跑。

## 保留的限制

1. abort 已发出不等于同步 join 完成；被取消的清理 future 仍可能无法收取所有结果。
2. 不合作任务、runtime 退出、没有 runtime 的 Drop、监听器派生的任务，以及 drain 之后的新环境任务，仍在本候选保证之外。
3. 没有改变原 HTTP-first wait 可能长期等 SOCKS 的策略；该等待不是这次修复引入。
4. 不声称生产网络连接、Windows ingress 或所有 RPC caller 的实际行为已经通过测试。
5. 未发现确定阻断不等于正常门 PASS。候选与五条新回归定义均保持 SOURCE_ONLY / UNRUN。
