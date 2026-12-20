# F16-01：最后一个 federation grant 的可终止性

## 交付结论与当前门槛

本包给出实际源码候选、前向迁移、普通生命周期回归和可由 ROOT 单次执行的受限 schema 派生器。固定源为 main 9b849ab60cb26677831b3fcac409317093e9585e。生产补丁还没有闭合：当前包明确保持旧 oracle 常量，必须先真实复现旧 16 个迁移的 8dd19df2a61d0598fc052edb5b80f2726f31b334ec869a05a82f7234de2f36e8，取得新候选身份，再由 ROOT 单独整合 oracle；Rust/SQLx 原 CI 仍是最终功能门槛。子代理没有执行 SQLite、Rust、项目代码、科学作业、H，也没有移动 ref。

这里处理正常授权的生命周期上限。公开 grant 上限仍为 1024。原 revoke 在写入下一条终态前也使用 1024 上限，原 loader 和两张表同样拒绝 1025，导致第 1024 条仍为 grant 的有效对象没有后继终止空间。[固定 federation 源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/cognitive_federation.rs)、[原 migration 0002](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/migrations/0002_memory_federation.sql)。

## 实际变更

| 路径 | 变化 | 保持的合同 |
|---|---|---|
| cognitive_federation.rs | 私有终止上限为 1025；仅 revoke 使用；decode 先解析 action 并仅允许 revoke 占用 1025 | grant 函数逐字不变；owner、scope、绑定 identity、窗口、generation、当前 head 比较、CAS 和错误型别保留 |
| 0017_federation_terminal_revision.sql | 新 migration 重建 events/heads，逐列原样复制；额外槽为 revoke-only | 0002 和 0003–0016 原字节不变；所有旧事件、head、原 PK/FK/STRICT/其它 CHECK 保留 |
| cognitive_schema_tests.rs | 引入单独回归文件，校正 inventory 提示文字 | 原 required-only oracle 及原同名/额外对象测试不变，inventory 仍 131 |
| cognitive_federation_migration_tests.rs | 三组真实 API/迁移回归 | 不新增生产测试旁路，不修改普通 open 或恢复准入 |

新常量不公开导出。原 grant 对前驱做 checked_add 后仍拒绝 revision>1024。1025 的 revoke 保持 generation，不获得新的 grant 资格；再次 revoke 原来的 receipt 仍返回 Conflict，未改为另一 shared-experience 接口的幂等语义。低修订 revoke 后在原条件满足时仍可 regrant，回归使用 1→2(revoke)→3(grant)、generation 1→1→2。[shared-experience 仅作终止槽先例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/migrations/0015_shared_experience_use.sql)，其控制 API 不是本修复的行为模板。

## 0017 对既有记录的作用

events 的 12 列和 heads 的 2 列使用显式 INSERT…SELECT。原字段值、时间、grant/revoke 历史、scope 和消费者全部保留。临时 successor 两表先建立有效 FK，再删除旧 child heads 和旧 events，依次把新表重命名为原名字，最后重新创建原名两条不可变 trigger 和 consumer index。整个 migration 由 SQLx 的事务包住，不含 no-transaction 指令，也不关闭 foreign_keys 或 recursive_triggers。[仓库 vendored SQLite migrator](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/third_party/sqlx-sqlite-0.9.0/src/migrate.rs) 的 apply 在 no_tx=false 时将脚本和 ledger INSERT 放在同一事务；execution_time 的后续更新不是该原子提交的一部分。

SQLx evidence pool 显式设置 WAL、FULL、foreign_keys=true、recursive_triggers=ON，候选派生器使用这些相同 pragma。Python 的 SQLite 版本仍可能不同，因此其结果只作 schema/表层验证。[连接入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/state/src/sqlite.rs)。SQLite 的表重建规则见[官方 ALTER TABLE 文档](https://www.sqlite.org/lang_altertable.html)；保持 FK 开启、先删该隔离表对的旧 child 是对本仓库完整迁移链的具体设计，需要实际执行验证。

## 额外对象和迁移失败的边界

原 required-only oracle 明确允许额外 index/trigger。两表重建不能静默删除附着于 federation 两表的本地扩展。因此 0017 首先用事务内 TEMP guard 检查：同表的非内部 index/trigger 必须仅为原编译链的三件对象。发现扩展就使 CHECK 失败；migration 没有到达 owner 数据写入，更不添加第 17 条 ledger。SQLx 回滚后，主库逻辑 schema、全部记录、ledger 应与迁移前相同；测试会逐项比较。

这是一项明确的兼容范围限制：标准 migration-16 库可升级；无关表的正常扩展不被删除；同表扩展需独立审阅、保留并协调迁移，当前包不自动解析或执行扩展 SQL。来自其它表的扩展 view/trigger/FK 若影响 SQLite 重命名，也可能使事务回滚，不声称对任意自定义 schema 自动兼容。“原库不变”指持久逻辑内容与 ledger，不声称文件时间、WAL/SHM 或物理页字节完全不变。

## schema oracle 与恢复

普通 open 先 MIGRATOR.run，再完整 verify_store。required inventory 仍为 131；实际 sqlite_schema.sql 会因两表的新 CHECK 和 rename 改变，旧 hash 不可能未经实测直接复用。SOURCE_DELTA.json 明确标注 oracle 待绑定，当前候选不得作为可部署完整补丁。

恢复调用链另有更严格合同：validate_requirement 先要求当前 oracle；capture 在一致事务中校验 required schema，绑定全部已注册逻辑表、_sqlx_migrations 和完整 sqlite_schema。writer recovery 还要求独立外部权威、排他 fence、复制后验证、checkpoint/reopen 和原 witness 相等；read-only recovery 无迁移、无 writer 转换。0017 不改这些入口。升级是新的状态 cut，必须由可信 host 在合法升级后重新保存当前 witness；不得把旧 witness 改个 schema 字段就当新授权，更不得在 recovery 失败后退到普通 open。[恢复源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/cognitive_store_recovery.rs)、[read-only 源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/cognitive_store_recovery_read_only.rs)。

## 验证与未关闭项

静态审阅覆盖 16 个旧 migration、federation 与共享经验入口、主 store/oracle、两个 recovery 入口、相关完整既有测试，以及 vendored SQLx apply 和 evidence pool。共 32 个固定源文件，旧 B15/B16覆盖不重复计入全仓审计完成数。只做静态文本与字节身份检查；所有新测试处于 NOT_RUN。

ROOT 的下一步可直接使用 SCHEMA_PROBE_PROCESS.json：固定 20/21 秒 CPU、40 秒 SQLite progress 截止、45 秒 alarm、512 MiB 地址空间；只写此包的新 actual_schema_one 目录。先旧 oracle 精确通过，再运行新迁移、既有 1024 条正常结构历史保存、终止槽/重开、显式回滚与同表扩展 guard。派生器不伪造 SQLx ledger，也不声称运行了 Rust owner API。实际输出是候选 oracle，尚需 Rust 同版本库、完整迁移 ledger、原函数及恢复测试、格式与 CI。详见其余合同文件。

后继 F16-02 projected capacity/terminal reserve 不在 0017 范围内。
