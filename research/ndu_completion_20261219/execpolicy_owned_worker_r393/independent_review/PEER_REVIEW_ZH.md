# Execpolicy append 取消后的工作归属：独立静态窄审

## 结论与状态

在固定研究父提交 `ef53c581eb283faba7ee9b26fa64fd0caadc08be`、原始候选包 `3e505f6576953afde34d59667d91b746ddfdd58f` 的范围内，未发现阻止正常 Rust 门验证的确定源码缺陷。生产变化使同一 manager 的 owned semaphore permit、原文件追加和内存 policy 发布属于同一个 blocking worker；等待者被取消后，不再因为它被丢弃而释放序列化权限或跳过已经启动工作的内存发布。

这是源码和真实 fixture 调用链的窄接受。没有运行 Rust、编译、AST 解析、候选测试、H、provider 或任何模型；没有修改候选或普通 Git refs。正式正常 core/full/fix/fmt 门仍须单独报告，本文不把静态审阅写成实际 PASS。

## 固定输入与可复核来源

完整原候选包为 1,150,462 字节，SHA256 `45b4be86988e742f25850f224decefba6b76d279c12e90ade7413fff7c90fa29`，36 个成员。本窄审包保留其完整身份目录及此次实际使用的全部三个后像、原 exec_policy.rs、原 writer、完整 patch、作者调用链与测试设计，并保留 Session/network caller 的精确源码块及所在完整文件 pin。

| 文件 | 字节 | SHA256 |
|---|---:|---|
| after/codex-rs/core/src/exec_policy.rs | 35762 | 4496cf9d31150064116fb485f292c860306f82420d4998a88cf82e7f82b448a9 |
| after/codex-rs/core/src/exec_policy/update.rs | 4297 | a8e81928ad8cc93532d78df3e8e8394e98e9cfb8ecf6eb0a564c8128394fd782 |
| after/codex-rs/core/src/exec_policy/update_tests.rs | 6571 | 053ed26f9bc0bdbd37fe8330f2bee2a74d2217428d5ccc8deae8692183ca3d2b |
| COMPLETE.patch | 16621 | 010b369ced6c32b9a2c3a8b2e5a83513e896cafaf081c931930a27463fa72a67 |

三个后像共 1030、115、182 行；完整差分为 302 增、104 删。审阅时对原 1030 行主文件的工具截断区间作了单独补读，没有将截断摘要当全文。旧 exec_policy_tests.rs 仅按导入兼容性核读开头和相关引用，不声称重新审完其全部旧测试。完整 transitive crate/API 接合仍以真实 Rust 门为准。

## 生产工作归属与锁序

旧入口在 async caller 内持 borrowed permit，仅把文件追加交给 spawn_blocking，之后再由 caller 更新内存 policy。因此 caller 被取消时，已经开始的磁盘工作可以继续，而 permit 已释放；原 await 后的内存发布也不再发生。

新入口先 acquire_owned，取得 permit 后到 spawn_blocking 之间没有新增 await。worker 持有带名称的 `_update_guard`，按原顺序执行 append、load/check、add 和 store；permit 随整个 closure 的作用域结束才释放。`Arc<ArcSwap<Policy>>` 使 worker 可在外层 manager/caller 被丢弃后完成原内存发布，current() 的 load_full 语义保留。

核到的锁序仍为同 manager permit → 原 writer 的真实 File::lock。worker 不跨 await 持该文件锁，也不在其内部重复 acquire manager permit。源码没有为本修复引入额外更新动作或额外 append 尝试。此结论只覆盖共享同一 manager/permit 的调用；独立 manager、其他进程或绕过这些入口的直接写入不在该序列化保证内。

原 already_allowed 判定、MatchOptions 的 host executable 解析、Forbidden fallback、Allow/prefix 行格式、network 协议与 decision/justification 的处理均保留。Session 两个真实入口仍调用这些更新接口，未改变审批顺序或借此绕过许可判断。

## 错误与取消边界

普通可等待路径保留 AppendRule(原 AmendError，包括原 IO 与文件路径)、AddRuleFrom 及 JoinBlockingTask 的 typed 接合。原 writer 的 OpenPolicyFile 等错误没有变成空成功值。writer 本身仍完整读文件、按原行去重、追加必要换行并 write_all。

有一项应明确的行为边界：现在内存 load/add/store 也在 blocking worker 内；若该段 panic，等待者通过原 JoinBlockingTask 路径观察 join failure，而不是原 caller 栈内的 panic。候选说明已经声明这一点，本文不将其描述为所有异常传播逐位不变。

caller 已经被取消后，不再有等待者接收 worker 的错误。此修复没有提供新的持久错误邮箱，不能据此声称每个 detached worker 的错误都有外部可恢复 receipt。运行时关闭、尚未开始的 blocking work 被运行时放弃、进程崩溃也不由 owned permit 自动闭合。

原 writer 没有新增 fsync，因此不能宣称断电后的磁盘/内存原子事务。worker 完成原调用图不等于强制持久化证明。网络审批的 proxy allow/deny 与 on_policy_applied 在原 caller 中有既有位置；本候选没有把整条 proxy/cache 回调转换成回滚事务，也不应将 manager 内发布的取消修复扩写为整个网络许可生命周期已经原子化。

## 四个真实 fixture 的辨别力

测试文件含两个函数分别对 Prefix 与 NetworkDeny 参数化，共四个实例。成功序列化 fixture 真实创建并锁住策略文件，手动 poll 第一个真实更新 future，观察 Pending 与 permit 计数，再 drop caller。即使 blocking worker 此时还在运行时队列中而未进入 File::lock，这个测试仍然有效：worker 已经被提交，独立持有的文件锁阻止其完成 append，而 permit 的所有权必须仍属于 worker。旧 borrowed-permit 实现会在 caller drop 后立即把可用数恢复为 1，因而会被此断言区分。

随后第二个真实更新 future 单次 poll Pending。这里不把 Pending 夸大成已进入 semaphore FIFO 的观测。释放并丢弃真实文件锁后再 await 第二个更新；其成功与两条实际磁盘规则、重新 PolicyParser 解析、manager.current 的共同检查，覆盖同一 permit 序列下第一个工作的内存发布未被取消跳过。没有使用一次 yield_now 猜测某个系统调用已经开始。

失败 fixture 以真实目录占住默认策略文件路径，核原 AppendRule/OpenPolicyFile 和精确路径、Arc policy 指针未变、permit 已归还。移除的只是该测试自己创建的阻断目录；随后一次新的授权更新可成功。这是错误后可继续服务的测试，不是忽略实际追加失败。

锁定工具链为 Rust 1.96.0；所需 arc-swap 和 test-case 是原有依赖。旧测试涉及 NetworkRuleProtocol 的相关位置使用完整 `codex_execpolicy::...` 路径，因此这里移除 parent 的无用导入未发现该项确定编译冲突。没有据纸面 API 核查宣称实际编译通过。

## 本次审阅范围和下一门

本报告保留三个目标完整后像、原 writer 与原主文件、Session/network 调用块的完整来源 pin。没有把所有支持文件都重新做全 crate 语义审阅，也没有声称测试精确观测了 worker 开始进入 OS 文件锁等待这一时刻。

建议保持候选原字，进入已经规定的正常 Rust 门。若该门失败，应保留原错误和原完整输出，再依真实失败修复；不删测试、不缩小正常门，也不把本静态结论作为执行成功的替代。
