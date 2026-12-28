# 受控试验的证据库连接上限

[两次失败和首次实测](SAMPLE_RESULTS.md) · [SQLite 配置](../../codex-rs/state/src/sqlite.rs) · [受控入口](../../codex-rs/hepta-agentd/src/objective_published_commit_tests.rs) · [执行材料](serial_evidence_run.json) · [复核](serial_evidence_run_check.py)

**解决了合成 16 路试验的任务数上限问题，时间目标仍失败。** 原版两个任务处于等候 B 阶段时，sqlx 线程已有 50 个。在 16 路上复现 pids.peak=256 和六次上限事件，未交付 B。新版本相同时点两个任务有 10 个 sqlx 线程，16 个有 80 个，整批峰值 193 个任务。合成批完成用时 15.503 秒。

SqliteConfig::with_serial_evidence_pools 只在指定 future 受到轮询期间限制新建文件证据池的连接数。池离开作用域后保留其上限。使用者必须按序借用和释放连接，持有一个连接再等待同池的下一个连接可能导致超时。不得把它用作所有宿主的默认值。此次只有带外部结果入口的测试使用它。普通文件证据池与另行派发的任务保留上限 5，已有连接池、URL 池和其余状态存储入口未改动。

新增测试在持有连接时核对第二次非阻塞借用失败，确认 WAL、同步级别 FULL、外键和递归触发器。另开 Tokio 任务与离开作用域后的文件证据池均验证原来的上限。状态库整包 219 项全过。Agentd 定向 26 项全过，完整重建 CLI 后 Agentd 整包执行 37.684 秒，475 项通过、13 项跳过。JUnit 无失败、无错误，逐名覆盖前十一份 Agentd 集合的并集。签名任务的批次测量所用的定向可执行文件和之前提供的 CLI 分别记在 [sample_resources.json](sample_resources.json)，不能和整包的 CLI 摘要混用。

单独工作副本的 State 检查成功。第一次 Agentd 修复因旧 CMake 缓存指向原始目录失败，日志保留在 serial33Fix。采用独立构建目录重新执行 just fix 和 just fmt，serial33FixB 与 serial33FmtB 均为成功。仍有告警。两项自动建议与前次相同，没有改动本次测试过的两个文件。下面第一条核对 Git 树与历史记录，第二条还重算原始日志与整包 CLI。使用本页首次加入时的提交号。

~~~bash
python3 -B serial_evidence_run_check.py "$COMMIT"
python3 -B serial_evidence_run_check.py "$COMMIT" --logs "$LOGDIR" --cli "$CLI"
~~~
