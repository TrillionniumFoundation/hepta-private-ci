# Phase2 memory selection：同库读快照最小修复

状态：**SOURCE_ONLY；Rust 编译、三个新回归、全部旧测试、TEST/FIX/FMT 均 UNRUN。** 本轮 H、SQL 实跑、模型、provider 和普通 Git ref 写入均为 0。25 项保存源码核验不是 Rust 测试。

## 固定来源与适用性

设计父本为 `7db5844140eb7433add4b0f50677f6d1f0b4d8a8`；本次实读研究头为 `a757ad8bcf1236d1bef28037188baa7a8bb83828`。该头的完整 `codex-rs/state/src/runtime/memories.rs` 与父本逐字相同：203148 B，Git blob `c23494b97494141879154d6c2341ad552a3eee7e`，SHA256 `1479be4b0dcb2814322bb44be26ba0bdae785b9040e37a51223302dea8ffa1d6`。新 sibling 测试路径的实际 fetch 返回 404，原回执保留。

本次另实读并接合根 AGENTS、state manifest、workspace manifest、Cargo.lock、根 justfile、实际 Phase2 caller 与实际 usage writer，均与已审父件同字。固定 85f 是 coverage 基准，不是这次拟发布分支的版本替代。旧审计曾读取 main 80306dd，只有时间参数注释差别；本包不将它冒称现在 main。

两份 changed files：原实现只增加一次 read transaction、把两种 memory SELECT 都绑定该 transaction、成功时 commit，以及一个私有测试模块声明；新文件包含三项真实 SQLite pool 回归。统一 diff 为 329 additions / 2 deletions = **331 changed lines**，按 Python difflib 统计。原 40 项 Tokio 测试尾部完整字节保持。

## 确定的源码交错

真正消费入口是 `memories/write/src/phase2.rs::run`；它拿到 Phase2 job lease 后调用本 selector。真正并发写入口是 `core/src/stream_events_utils.rs` 的 citation 使用记录，最终调用 `record_stage1_output_usage`。job lease 不锁该 usage writer；真实 stage1 claim/success 也可替换同 thread 的输出。

令 n=2，候选按 usage 排为 X=4、A=3、B=2，X 不具备 memory eligibility。原方法取第一页 X,A 后，B 的真实 usage 增量将顺序改为 B=5、X=4、A=3；第二页 OFFSET 2 会再次拿到 A，出现 [A,A] 并漏掉 B。另一交错在候选选定后替换 A 的 source watermark，原独立 payload SELECT 找不到旧版本而把 A 丢掉。这是源码可达反例，**未声称发生过生产数据损坏或已运行复现**。

新方法在第一页 SELECT 建立 SQLite WAL snapshot，所有后续 candidate pages 与完整 payload 查询沿同一 memory connection / read transaction。它不把 state DB 合入该快照；每次 enabled 查询及最终 hydration 的 eligibility 查询保持原语义。

## 三个有辨别力的回归定义

测试在独占临时目录初始化真实 StateRuntime，以真实 stage1 claim/success、usage writer、pollution API 与 Phase2 lease 建造数据。通过既有 SqliteConfig shim 构造 min=0、max=1 的 lazy state pool；其首次 after_connect 的 oneshot 发生在实际 selector 第一页完整取回之后、第一次 eligibility SELECT 之前。没有 yield/sleep 调度猜测，也没有生产 test-only hook。

1. 排序更新：握手期间真实写 B 三次；修复后应完整等于静止的 [A,B] 原对象，原源码按上述顺序会返回 [A,A]。
2. 内容替换：握手期间以更高 source watermark 完成真实 stage1 success；本次读取应返回旧完整快照，后续新调用应看到新 A。它也能区分只把分页放入事务而把 payload 留在池上的不完整修法。
3. 取消释放：在同一真实暂停点 abort selector 并 await 其 JoinError，检查回调接收端已被丢弃；同一 max=1 memory pool 的有界 BEGIN IMMEDIATE/rollback 随后应成功，新 selection 应看到已提交的 B 排序。该项保护新增事务的取消生命周期，不声称原源码会失败，也不声称必须复用同一个 SQLite connection。

全部源码已完整附入，正常门仍须实际验证 API、编译、时序和平台兼容性。

## 事务、取消和范围

固定 SQLx 0.9.0 的 pool.begin 使用默认 BEGIN；本仓 patched sqlite worker 在 depth=0 使用该语句，而非 BEGIN IMMEDIATE。SQLite 官方文档说明 WAL 读事务的快照在第一次读时成立，其他连接可提交写入。固定 SQLx Transaction::drop 排队 rollback，pool return 的 ping 在复用前处理队列；测试在运行中的 Tokio runtime 下观察释放。这里没有硬实时、进程崩溃恢复或运行时已关闭的保证。

代价是 memory WAL read snapshot 跨越原 state eligibility awaits，可能延后 checkpoint。原 512 page size、n、cutoff、错误传播、lease 和所有权限规则未改；本包不新增全历史扫描界限，也不声称消除所有后续状态变化。

## 执行交接

根代理在完整隔离 checkout、exact before/absent/lock/AGENTS 核验后，使用原正常路径：

```text
just test --locked -p codex-state
just fix --locked -p codex-state
just fmt
```

TEST 成功才到 FIX，随后 FMT；FIX/FMT 后不重测。不改 sandbox、feature、retry、超时或锁。变更只在 state crate，不触发 AGENTS 中 common/core/protocol 修改才要求的 full-suite 条件。实际资源与唯一 job identity 由根代理另行准入，本包没有启动请求。

## 元数据勘误与覆盖

第一次保存源码 verifier 将 Git blob header 的 NUL 误写为反斜线加 0；原脚本、原 failed result 均保留。V2 仅改 verifier 的 header 构造为 bytes([0])，随后 25/25；Rust 两源及 COMPLETE.patch 从未因此改变。一次把 justfile 错查为 codex-rs/justfile 的 404 也保留；实际根 justfile 已另取全字核同。

本修复与全部依赖支持读取不增加 canonical 信用。正式台账仍为 1955/3898、remaining 1943，父余集为 `c4374a6344bdb3f5cd2ad7a42a37b7736fd72398`。先前 audit2 原包 `e7ffd6aa93f23c22248e40735f95f1bee7d8a67f` 保持原字。
