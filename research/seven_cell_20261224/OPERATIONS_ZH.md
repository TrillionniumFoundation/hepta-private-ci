# ACT 遇到迟到回执时，不提前判定操作失败

## 重现与修复

[队列适配器](../../codex-rs/hepta-agentd/src/operations_host.rs)原文件没有注册到 Agentd 装配图。单独接入测试后，旧的意图类型与持久操作接口产生 12 个编译错误。改用实际的 `DurableOperationIntentV1` 后，三个场景中两个通过，另一个得到 `NotApplied`，正确期望为 `Indeterminate`。重现路径为第一代已派发、第二代重开查询时目的端尚未提交、随后第一代原事务完成。第一次查询为空只证明观察时刻没看到提交。若将其写成终态，迟到的正回执就无法正常改变结论。

[补丁](../../codex-rs/hepta-operations/src/durable_recovery_scan.rs)在同一目的端、同一所有者作用域内按不可变操作 ID 严格向后翻页。每页上限沿用现行 `MAX_DURABLE_CLAIM_BATCH`。接管可修改时间，故恢复不能按更新时间反复取第一页。对于有限静态集合，第 $k$ 页末键严格大于前一页，未决行不会无限挡住后续记录。并发新写入若落在已越过的区间，将留待下次扫描。每页有界并不保证任意新增负载下整次扫描都能在固定期限内结束。

只有目的端真实回执能在重开时触发正向结算。旧代稍后到达的事务在下一次恢复时可被观察，不自动重派。若目的端永远不提供终态证据，会保留待定。没有超时清空、数据迁移或改动现有调度配置。

## 执行范围

[四个 Agentd 场景](../../codex-rs/hepta-agentd/src/operations_host_tests.rs)涵盖本地授权写入、精确重放和同 ID 改负载冲突、拒绝授权、目的端先写后恢复、以及恢复后原事务才提交。每个场景用隔离临时目录及真正的本地 SQLite 目的端。没有创建用户的定时任务，也不联系外部服务。[扫描测试](../../codex-rs/hepta-operations/src/durable_recovery_scan_tests.rs)同时放入四个同作用域未决项、一个其他目的端项和一个其他作用域项，第一页接管后仍应取到第二页并最终结束。还验证非法页大小被拒绝。

在独立 Linux 目标目录构建 CLI 后应用七个文件，逐文件核对 `codex-rs` 的 10,560 个输入。默认 Operations 套件 52 通过、1 跳过，Agentd 379 通过、8 跳过，包含上述场景。没有把另一个快照的重复结果相加。原生 Rust 测试遵守仓库顺序，测试后再执行限定包的 `just fix` 和 `just fmt`，不重跑。只带回七个相关文件。除导入排序与排版外，Clippy 将回执查询成功后的两层 `if let` 合成按相同次序短路的一条条件链。

| 口径 | 输入目录 SHA-256 |
|---|---|
| 上述测试时 | `d96a84971d91fe63478da832f952fe741b1b2a650c0e35542879169335a6dff2` |
| 本补丁限定范围格式化后 | `b34b03e1742ca165c8d4e317037a2e34ad4223b9faa46ada2c0a77f4b05570f6` |

## 编译输入与产品边界

[编译输入报告](compiler_inputs.json)用[逐目标依赖文件](compiler_inputs.py)核对 49 个 `hepta-*` crate 下的 1,676 个 Rust 文件。773 个被本次至少一个库列为直接输入，131 个只在可执行目标出现，772 个未观察到。最后一组包含其他 crate、特性、平台、测试和二进制入口，不能据此删除。被编译也不代表执行过。

新增分页函数进入普通库，Agentd 队列适配器与其测试仅进入 Unix 测试目标。`codex-hepta-operations` 对该 Agentd 仍是开发依赖。这里没有把测试签发端接进生产环境，也没有证明从 CTRL 原始读集到实际用户操作和学习信用的端到端归因。真实默认 daemon、正式独立授权、生产后果与未知项长期结算仍需分别验收。

```sh
# 使用独立、干净的 CARGO_TARGET_DIR，进入 codex-rs 后
cargo build --locked -p codex-cli --bin codex
just test --locked -p codex-hepta-operations --retries 0 --test-threads 2
just test --locked -p codex-hepta-agentd --retries 0 --test-threads 2
python3 -B ../research/seven_cell_20261224/compiler_inputs.py . "$CARGO_TARGET_DIR/debug"
```

报告的目录摘要按相对路径映射到各文件 SHA-256，再取紧凑排序 JSON 的 SHA-256。符号链接按目标文字计。重新构建应记录自己的源码与工具链，不能沿用先前的执行身份。

## 第二次变更，运行中核对迟到的回执

在[第一份修复](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f1ba2102f90e3c6dee38d3f60300b42d71008ae4)之后，将对账的每页事务移入 [AutomationStore](../../codex-rs/hepta-automation/src/operation_destination.rs) 的普通库。`reconcile_task_operation_page` 接收源账本、观察者、当前代、排他游标与页上限。服务可以在进程存活时对账，不必为了观察迟到的返回重新启动。结果区分已证实、尚不确定、扫描后在其他路径已经终结的数量。满页游标只说明尚可继续查询。每次新一轮检查从空游标开始。部分页面报错时已提交的逐笔结果仍有效。处于写入权交接、暂时无法写入等状态的适配器，也不再仅凭一次空查询就把正在处理的请求写成 `NotApplied`。已有的永久参数错误等隔离分支保留。

新建[普通库目标测试](../../codex-rs/hepta-automation/tests/kernel_operations_destination.rs)检查空页、页大小与目的端不变。Agentd 新增两个案例。旧的计时器写入方在交接后被拒绝，不产生任务，不伪造终态。另一案例在原接收方稍后完成之后，先验证旧代尝试被拒且整行不变，再用当前代在运行中核对回执、推进游标、从第一页重扫。最终有且只有一个本地任务，源终态证据等于目标提交摘要。恢复方法本身没有派发入口。

本次先核对源码目录。一开始比上一版多出测试工具生成的 `target/nextest/local/junit.xml`。按原编译输入报告的规则排除构建目录后，10,560 个文件与预期逐一相符。[新报告](live_inputs.json)保存此轮目标范围。测试时目录摘要为 `3bdf03881e19b746691eeb4b00f986d94bfa0f9f6bcf12c05a68c7b60557fa2f`，限定五份文件格式化后为 `5dba4547862e574bf6260825415e2961067a87964b1bd16aea719390e3578a9b`。Automation 143 项通过、无跳过，Agentd 381 项通过、8 项跳过。执行顺序为两套 `just test --locked -p codex-hepta-… --retries 0 --test-threads 2`，两包 `just fix`，最后 `just fmt`。本次不改变 Operations 包，未重复该包原套件。报告中的二进制目标集合也包含该构建目录早先生成的目标。

普通库现在拥有对账接口。何时调用它仍由宿主决定，未创建定时轮询。Agentd 的完整队列与测试签发器仍限 Unix 测试装配。外部服务的真实写入、永久失联后的业务决定和 CTRL 到操作的因果绑定没有由这批测试验证。
