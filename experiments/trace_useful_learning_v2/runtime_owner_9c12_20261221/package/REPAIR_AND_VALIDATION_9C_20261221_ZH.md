# §9C.1／§9C.2：实际门槛发现与修订

日期：2026-12-21（用户时区 America/New_York）。本记录只涉及固定原始 g1 anchor、实际 published g2、明确后代目标授权，以及实际 g2 readout 服务。没有加入 g3 fit、publication、adoption 或完整 Cell/CNS 切换。

## 原始失败必须保留

第一次实际正常门槛：main job `1a29c21bd22-d253-7e38`，目录 `gate-attempt2/`，命令 `just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline --test-threads 2`。仓库原 local Nextest profile、retries=1 未改。权威终态 exit 100，无取消或超时：61 项执行，58 PASS、3 FAIL，另 2 项原有辅助入口 skipped。失败的两次 Nextest 尝试、原日志、JUnit 与源码均保留。

该轮包含冷编译及测试：wall 420.71950578689575 秒，child user CPU 595.503037 秒，system CPU 80.271853 秒，Darwin child maxrss 3,764,158,464 字节。maxrss 是工具报告的子进程高水位，不能当作同时进程树总峰值。日志 108,043 B，SHA256 `76870d17791f981643fc449f9365181678d65ef27b2c4723e5000d7c17d64353`；RESULT SHA256 `425bd459905c7d3a32f8991cd1f799db647568898d3cbc359f673d59e2264568`。

attempt1 是先前源码冻结名称；启动工具在 dispatch 前中止，没有实际 Rust 作业，不是另一轮测试。

## 取消观察：真实原因与精确阶段

原 C1 测试订阅 SQLx 完成事件，实际计数为零；原 C2 测试未在期望阶段取消，真实调用完整成功。这不证明没有 I/O，也不能算取消通过。

实际打开链 CognitiveStore::open → SqliteConfig::open_durable_evidence_pool 明确 `.log_statements(LevelFilter::Off)`。全局 subscriber 也不能恢复被禁用的语句日志。本修订不改变 Memory 连接、SQL 日志、owner 或时钟。

新增两处常规、无敏感数据字段的诊断 span：

| span | 真实阶段 |
|---|---|
| hepta.ridge.descendant.authorized_source | collect_descendant 中第一次旧来源完整重建返回并恢复 loaded 后，真实新 scope read_source |
| hepta.ridge.readout.post_forward_sources | complete 中真实 loaded.with_head / head.evaluate 返回后，真实 post-forward owner 复验 |

现有 vendored SQLx 将每个 Command 的 Span::current 传入工作线程并在执行前 span.enter。测试私有 WorkerPhaseObserver 通过 Registry/Layer 识别指定 span 在真实 worker 上的进入，忽略调用方线程，不凭固定 poll 次数、睡眠或 SQL 计数猜测阶段。

等待仅在测试 Subscriber：通知测试后最多等待 5 秒，WorkerPhaseRelease 的 Drop 在正常取消和 panic 展开时都释放。测试 drop 已进入此阶段的真实公共 Future，检查 parent/prepared 或 slot 关闭。C2 还检查原 Begin 保留、没有 Complete、真实重开产生 Aborted 与 EpochAdvance。生产没有暂停分支、测试开关或替代 owner。

agentd 仅增加到已锁定 tracing-subscriber 的 dev dependency edge。Cargo.lock 逐项解析比较确认唯一语义变化是该依赖名称；包版本、来源及锁定包集合均不变，门槛仍 --locked --offline。

完整依赖原字已保存在 gate-repair-v1/dependencies：

- state/src/sqlite.rs：16,455 B，SHA256 `4ff52d83222048daac4ec9257f579a3f8fa9571a365c010611c045a5b001740e`。
- third_party/sqlx-sqlite-0.9.0/src/connection/worker.rs：22,669 B，SHA256 `f121f11f767f44af2a942851ead9025c3747d02b382ff64158bfd1ed32c4bb34`。

## 期限断言错误与持续复验缺口分别处理

原新用例将 expires_at=60、now=60 当作过期。真实 validator 只在 now > expires_at 拒绝，因此原断言错误；不能由此宣称动态证明越期接受缺陷。

另一个独立静态事实：check_ridge_parent_current 原来没有显式重新验证保留的 g1/g2 manifest 时间窗。loaded.with_head 的当前 registry/use 条件不能让历史祖先时效自动刷新。

修订在真实 parent 路径内对保留的 g1/genesis 和 g2 manifest 调用原 validator，要求结果与原 ValidatedArtifactManifestV2 完整相等；实际 Memory、Ledger、source 与 loaded.with_head 继续复验。未放宽 V1 首跳或加入新的撤回 authority。

C2 用例先在 60 真正 complete 成功，再建立 pending，于 70 拒绝并保留历史。新增 C1 用例在 60 重验成功，在 70 同时关闭 prepared 和 parent。g2 child 期限仍 500。Memory 使用内部墙钟，Ledger/artifact 接收每次调用的 now；这不是跨存储原子时刻。

## 修后实际 normal gate

第二次实际门槛：main job `1a29c370495-d253-7f6c`，目录 gate-attempt3，相同 normal 命令与 profile。权威 succeeded、exit 0，无超时、取消或源码 pin 差异：62 项执行全部 PASS，2 项原有辅助入口 skipped。新增 C1 8 项、C2 10 项，其余为原有同二进制回归。

| 身份 | 值 |
|---|---|
| 整树 | `3de7cedf61f1988001d000e78bec445c3bb45427` |
| codex 树 | `23d4d28a90d8e2a42df03806e33b820880fbe118` |
| 全源路径 | 13,603 |
| manifest SHA256 | `f4b94a6a96837d1497724cbc395a87f86c0ec50498dd16b4d22bcf7dcb19c6c4` |
| 相对 9B 的 17 路径 patch SHA256 | `dfccd2d4be7bc0b294fc4dfbb93480ea295cf82a1a74b849d242766a11a923b9` |
| log SHA256 | `938a4f3b8f81b84db465f76420fe23bf1b573d22d3be8e37812036b2545742d0` |
| JUnit SHA256 | `ec6bc2c593c22c9eed08119757885ea3058e1883121bf46333446598a2b897c0` |
| RESULT SHA256 | `b5d8e509871764cde994b527efce84601ed78dd5c9ce2caaf79cca38025c0c40` |

该轮总 wall 46.43325185775757 秒、user CPU 30.492939 秒、system CPU 8.330643 秒、Darwin child maxrss 3,866,984,448 字节。Nextest 测试部分 29.020 秒，不能与包含编译/校验的总 wall 混用。

修复独立 patch 为 gate-repair-v1/gate-repair-v1.patch：15,898 B，SHA256 `0d8e6f4710672d5f846db2cb611e18fa82dbef5be7c85067d6e7774b54fb9dcb`；before/after 保存七个文件。冻结脚本曾误用基线 files 字段（实际是 entries），job `1a29c352e51-d253-7f54` 在读取 schema 时 exit 1，未改源/运行 Rust；空目录保留。修正 freeze job `1a29c369ca0-d253-7f66` exit 0，逐路径核 Git blob 与原字。

## 范围

本轮实际为 main macOS/Rust 1.96.0。新 slot 的冷重开是在同进程关闭/重开真实 owners；Ledger fixture 会重建测试信任签名。原二进制中既有 separate_process_restore 通过不等于新 slot 已获得跨进程资格。没有新的 Linux/Windows slot 运行结果。

跨文件对 ticket、多个完整未 ACK 尾帧已静审，但没有各自单列新运行测试。当前仅持有并服务真实 g2 head readout，没有完整 CellDefinition/CNS 采用。Version、summary、历史 receipt 仍不能单独授予 fit/publication/adoption。

本记录写于 normal gate 完成、scoped just fix/fmt 收尾期间。格式后身份与收尾结果由最终封包另列；门槛绑定上表的格式前精确源码。
