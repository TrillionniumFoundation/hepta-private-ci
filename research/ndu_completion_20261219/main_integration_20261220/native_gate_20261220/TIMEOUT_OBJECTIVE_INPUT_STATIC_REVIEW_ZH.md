# ObjectiveInput 60 秒 TIMEOUT：纯静态调用链审阅（清理后重建）

## 身份与结论

本文件是在执行器临时盘清理之后，依据保留的审阅摘要和重新读取的 `33136ec68171a7a074135ac307884652deda8ee6` 源码重建的版本。丢失的未发布草稿曾为 **11,126 bytes / SHA-256 `63d5412d9f59ec515b2be64f947738f553824e5eb197c71631b6ba1215dba3e5`**；该草稿的逐字节正文没有恢复。本文件有新的字节数和 SHA，不能冒充原件。

本次重新核对的 10 个主要文件及 3 个辅助文件，均与固定 `331` 中同路径内容逐字节相同，完整路径、长度和两个来源的 SHA 见 [SOURCE_IDENTITIES.json](objective_static_reconstruction_20261220/SOURCE_IDENTITIES.json)。这份重新建立的 13 项清单不声称恢复了丢失草稿清单的原始 JSON 字节。

**静态审阅能定位若干真实且可能累计的初始化、持久化、复制及清理成本，但不能确定 TIMEOUT 根因。没有该次运行的阶段计时、线程栈或锁等待证据。** 原门给出的终止时长、相邻测试耗时和资源快照，都不能单独证明是环境、数据库、死锁或某一新增功能导致了超时。

本次重建只执行了文件读取、`git show` 字节比较、静态条目计数和 SHA 计算。没有执行 Rust 测试、数据库迁移、模型、云任务或阶段诊断；没有修改生产源、既有 fixture、watchdog 或断言。原 `331` 执行终态仍由其原始 gate 证据记录，不受这份重建报告影响。

## 1. 目标与固定源码范围

主要目标是：

`authbus_dispatch::tests::objective_input_tests::objective_input_capture_bounds_before_clone_and_preserves_durable_replay`

测试代码在 `codex-rs/hepta-agentd/src/objective_input_tests.rs`。本次主要源码核对覆盖：

| 文件（均相对仓库根） | 本次核对的成本/生命周期位置 |
| --- | --- |
| `codex-rs/hepta-agentd/src/objective_input_tests.rs` | 目标 case、三轮 fault、attach、RPC、cancel/join |
| `codex-rs/hepta-agentd/src/authbus_dispatch_tests.rs` | `Fixture::with_profile`、目录/Fleet/evidence/cognitive/ingress 初始化 |
| `codex-rs/hepta-agentd/src/objective_input.rs` | 容量检查、mutex、记录深复制与 Arc 回读 |
| `codex-rs/hepta-agentd/src/objective_runtime.rs` | publish/readback/capture 顺序、journal mutex、编译及持久化 |
| `codex-rs/hepta-agentd/src/authbus_ingress.rs` | `TextIngress::open` 内第二次 evidence open |
| `codex-rs/hepta-evidence/src/store.rs` | evidence open、migrator、完整验证链 |
| `codex-rs/hepta-evidence/src/schema_validation.rs` | 顺序 schema-manifest 查询 |
| `codex-rs/hepta-memory/src/cognitive_store.rs` | canonical cognitive backend open、migration、owner/内容验证 |
| `codex-rs/hepta-learning-ledger/src/run_start.rs` | 文件锁、append/replay、encode、同步写入和 Drop |
| `codex-rs/hepta-agentd/src/control.rs` | accept 循环、连接 task、取消与 socket 清理 |

另读了 `hepta-agentd/src/client.rs` 的 RPC timeout、`state/src/sqlite.rs` 的 durable pool 配置，以及 `hepta-evidence/src/authbus_recovery_schema.rs` 的第二组 schema 条目。这三项也已包含在新的身份清单中。

## 2. 完整正常路径上可以静态数出的工作

这里的数量指**测试若执行到正常结束时，源代码会要求的工作**，不是原 TIMEOUT 前已经完成的数量。

目标 case 顺序构造四套独立 `Fixture::with_profile(Development)`：主段一套，以及 `Generation`、`Agent`、`Bytes` 三套。每套都创建自己的临时目录、Fleet/Agent 记录、workspace、信任/检查点文件和数据库。三轮 fault 不是只改变同一套已有内存对象。

完整路径包含：

- 4 次 fixture 构造；
- 4 次 attach 和 4 次 cancel 后等待 server task；
- 主段 3 次 ObjectiveStart 加三轮各 1 次，共 6 次 ObjectiveStart；
- 主段 1 次、Bytes fault 1 次，共 2 次 run_status。

每套 fixture 先打开 evidence owner 取真实空 frontier，随后普通 `drop(evidence)`；之后 `TextIngress::open` 再打开同一路径 evidence owner。因此完整路径是 **8 次 evidence open、4 次 cognitive open**。

evidence `verify_schema_manifest` 对两个 schema 数组串行循环；恢复后的源码计数为 **59 + 7 = 66** 个条目，每个条目各有一次 awaited SQLite schema 查询。因此仅这一验证循环，正常完整路径就有 **8 × 66 = 528 次顺序查询**。这不是整个测试的总 SQL 数；quick-check、migration ledger、行验证、frontier/checkpoint、cognitive 等还有其他查询。

静态文件计数为 evidence 14 个 migration 文件、cognitive 16 个。首次打开全新库会经过迁移；第二次 evidence open 仍调用 migrator 和验证，但不能把它说成又对已有库重新执行全部 migration SQL。迁移数也不能直接乘成 fsync 次数或推导墙钟耗时。

`SqliteConfig::open_durable_evidence_pool` 使用 WAL 和 Full 同步配置。evidence 和 canonical cognitive backend 都使用该入口。这里存在真实持久化成本来源，但仅凭配置无法知道哪一次迁移、同步、池调度或校验耗时最多。

## 3. “bounds before clone” 的实际范围

`maximum_objective_bytes = 1_048_576` 是容量上限，不是一次预分配、也不表示 fixture 生成了 1 MiB 的 objective 内容。不能把这个常量解释成实测克隆大小。

`AgentdObjectiveInputOwnerV1::observe` 先校验 owner/generation 与 publication，再锁住自己的 `ObservedInputs`。在锁内完成：

1. 已有 run 的精确一致性检查；
2. 记录数与两段 objective byte vector 长度的容量检查；
3. 只有容量允许时才执行 `Arc::new(record.clone())` 并插入。

容量拒绝路径没有这次 capture 所有权下的深复制。`get` 返回 observation 的 clone，其中 record 是 Arc；它不会再深复制整份 RunStart。该 mutex 临界区没有 `.await`。

这项保证并不覆盖上游所有复制和编译。实际 `ObjectiveRuntimeHost::submit` 已在捕获前完成 publication/readback，并从 journal 克隆一份记录；因此不能把“capture 容量检查在其深复制之前”扩张成“任何情况下都在整个调用链第一次复制之前”。

## 4. Journal、回读和锁的顺序

`ObjectiveRuntimeHost::submit` 在自己的同步 mutex 内完成 replay admission、compile/publish、journal 回读及 sequence 状态更新。compile、canonical encode、摘要计算、journal append 和同步磁盘写入可能位于这个临界区。取出 `(published, record)` 后 guard 离开作用域，然后重新校验当前 trust，再调用 optional capture owner。

这是可以累计 CPU、分配、文件 I/O 和锁持有时间的真实路径；静态代码中并没有由此证明的循环等待。不能仅凭“有 mutex”判断死锁，也不能把所有调用都归为异步等待。

`DurableRunStartJournal::append_outcome` 在判断已有 run 之前就编码并计算记录摘要。完全相同的 run 重试走 `IdempotentReplay`，复用既有 receipt；它不再次执行新 frame 的 write_all/sync_all。新 run 才写 frame，并同步持久化后更新内存索引。

完整主段有 2 个新 publication 和 1 个精确重试。三轮 fault 的 owner identity/容量检查位于 publication 之后，故它们各可先创建 1 个新 publication。正常完整路径因此有 **5 个新 RunStart append、1 个 idempotent retry**。此外 attach/open 可能创建 journal 头或同步目录；不能将“5 个 append”误写成全测试只有 5 次 fsync。

目标 case 名称中的 durable replay 实际包含同一已打开 journal 的 run 身份重试；这个目标本身没有关闭 owner 后重开 journal 做完整磁盘恢复。另一个 replay case 的生命周期不同，不能凭名称把两者混为同一个路径。

journal 文件锁用 `File::try_lock`；忙时立即返回 `Busy`，不是在这里无限等待。其 Drop 只尝试 unlock。这排除了“这个文件锁 API 自身以阻塞方式等待一小时”这种描述，但不排除其他位置的阻塞或调度延迟。

## 5. RPC、取消、清理和测试 runtime

`AgentdClient` 默认给 connect、write、read 分别设置 2 秒 timeout。这些是 Tokio 的协作式超时；不能中断正在执行的同步文件操作、同步编译/编码，且 fixture 初始化不在这些 RPC timeout 里面。整个测试仍受外层 watchdog 约束。

server 主循环在 cancellation 分支返回。每条连接通过 `tokio::spawn` 启动，其执行带既有 I/O timeout；server 主 task 没有在取消分支显式逐个 join 所有连接 task。`AgentdControlServer::drop` 会同步删除 socket 路径。目标 fixture 在每段末尾 cancel 并等待 server 主 task。

主 fixture 的外层作用域覆盖后面的三轮 fault。每轮 fault 的局部 fixture 在迭代末销毁；各 fixture 使用不同临时根路径。`Fixture` 的 `_temp` 字段在其他字段之前，正常字段析构顺序意味着目录清理和仍持有的数据库/Arc 生命周期值得在阶段观察中区分。普通 `drop(evidence)` 也不是显式的异步 `pool.close().await`。这些都是需要观察的成本窗口，不是已证实的同库争锁或数据损坏。

最后一条 Rust 测试体语句结束，和 Tokio runtime、后台 SQLite worker、测试进程完全结束不是同一个时点。若以后出现“测试体结束标记已经输出但仍被 watchdog 终止”，应保留这个区别，不能把尾部时间回填到某个已结束的 RPC。

## 6. 下一步的最小可验证定位点

尚未执行的定位方案应优先区分：

1. 各 fixture 的总初始化、第一次 evidence open、cognitive open、TextIngress open；
2. attach、各 ObjectiveStart、run_status；
3. cancel/server join、每轮局部释放和测试体结束。

若观察将耗时集中到某个 open，再针对那个已确定窗口分解 migration、schema 校验、池等待和同步成本。当前静态审阅不授权跳过这些校验，也不支持减少 fixture、提高 watchdog、放宽签名/有效期、降低 durability 或用重试掩盖原结果。

已发布的独立插桩提案位于 [objective_phase_diagnostic_20261220/PLAN_ZH.md](objective_phase_diagnostic_20261220/PLAN_ZH.md)。该提案的源身份、未应用状态和观察效应以其原件为准。本文件没有运行它。将来插桩版本即使 PASS，也只能说明那个独立版本在那次环境里完成，不能改写未插桩 `331` 的 TIMEOUT。

## 7. 审阅边界

本次确认的是源码中存在的工作和生命周期，不是性能归因。没有发现可以仅凭这条调用链静态证明的无限循环、互锁或错误结果；这不等于证明它们绝不存在。未测量各 SQL、fsync、clone、drop 或 runtime shutdown 的时间，也没有补造当次阶段日志。

保留结论仍为：**有若干可以精确定位的累计成本路径；原 TIMEOUT 的具体根因尚未闭合。**
