# 同库快照、连接池与取消合同

SQLite 官方 isolation 页面：https://www.sqlite.org/isolation.html 。WAL 模式下读事务沿事务开始读时的数据库快照继续观察；并发连接可提交写入，既有读者不会因此看到后来的行版本。官方 transaction 页面：https://www.sqlite.org/lang_transaction.html 。DEFERRED BEGIN 在第一次实际读建立读事务；BEGIN 本身不提前取得 writer reservation。本包只按该合同使用单 memory DB，不借此声称两个 DB 的原子性。

锁定依赖为 Cargo.lock 中 SQLx0.9.0；workspace 的 sqlx-sqlite patch 指向 codex-rs/third_party/sqlx-sqlite-0.9.0。完整 manifest/transaction/worker 原件随包。sqlx-core 来自官方 transact-rs/sqlx v0.9.0，完整下载原件与实际语义范围列于 SUPPORT_READ_SCOPE.json。

Pool::begin 是取得池连接后 Transaction::begin(None)。本仓 sqlite worker 按 depth0 的默认 BEGIN 处理；candidate 没有 BEGIN IMMEDIATE。Transaction::drop 对尚 open 的事务调用 start_rollback，后者将命令放到同一 worker 队列。PoolConnection return 先执行 ping 再归还连接，处理已排队的 rollback。若连接因取消/错误被关闭，池可建立后继；资格不要求底层连接指针相同。

测试 state pool after_connect 在 PoolInner::connect 中被直接 await；min0 禁止后台minimum连接创建，首次 gate 因而来自 selector 自己的 eligibility acquire。callback 自持 owned oneshot，std MutexGuard 已在 take 的语句结束处析构。实际 selector future 被 abort/await 后该 receiver 已drop；后续begin测试也处于正常live Tokio runtime，不能外推runtime shutdown或OS强制终止。

本仓 SqliteConfig 常规 pool 使用 WAL/Normal；测试沿现有 durable-evidence lazy shim 使用 WAL/Full，同时保留 callback、foreign keys 和 recursive triggers，未绕过 disallowed constructor 规则。两者的 snapshot/并发读写合同相同；测试不测掉电持久性。

持续 read snapshot 会延后 WAL checkpoint；这里保持既有分页容量但不新增总历史界，也不改 state eligibility 的活读性质。所有SQLX/SQLite说明是固定源码与官方合同接合，0实际SQL执行。
