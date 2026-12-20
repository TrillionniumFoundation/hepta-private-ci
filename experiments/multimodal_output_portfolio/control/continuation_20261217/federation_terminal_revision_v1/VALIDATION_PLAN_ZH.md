# F16-01 验证计划与真实状态

所有下列项目在本包交付时都不是运行成功声明。

| 项目 | 入口 | 有意义的验证对象 | 本包状态 |
|---|---|---|---|
| 旧16 schema复现 | SCHEMA_PROBE_PROCESS.json | 实际SQLite131对象必须精确产生旧8dd19… | ROOT待执行 |
| 17迁移和表层终止 | 同一固定派生器 | 1024旧行逐字段保持、revoke-only1025、SQLite重开 | ROOT待执行 |
| 显式DDL rollback | 同一派生器及Rust回归 | 两表、schema、旧history保持；Rust还比较完整ledger | 待执行 |
| 同表扩展guard | 同一派生器及Rust回归 | 合法额外index/trigger不被静默删掉，失败回滚 | 待执行 |
| 原compiled schema oracle | 已有cognitive_schema_tests测试 | 新17+新常量在实际SQLx/bundled SQLite一致 | 待oracle整合/CI |
| 最后active1024 | 新federation_last_active_revision_survives_migration_and_can_terminate | 真实grant连续1024、旧→新正常open、owner/scope/stale receipt、终止、reader失效、重开和新anchor | NOT_RUN |
| 原低修订regrant合同 | 新rollback测试 | 授权1→revoke2→grant3/generation2 | NOT_RUN |
| 原迁移/恢复/共享经验测试 | 原hepta-memory CI | 原ledger、source/owner/KG、recovery current-cut、其它终止槽 | 未执行，必须保留 |

ROOT命令固定在SCHEMA_PROBE_PROCESS.json。代码不下载依赖、不访问网络，固定新目录；并非对现有owner库的操作。原始输出必须保留正常终态来源。

新Rust回归在cognitive_store::schema_tests::federation_terminal中；可在ROOT具备原toolchain/项目环境后按原规范执行cargo test -p codex-hepta-memory cognitive_store::schema_tests::federation_terminal，再运行已有schema/federation/recovery及既定CI门。此处仅给测试筛选对象；不杜撰root当前可用toolchain或声称命令已发起。package名codex-hepta-memory已用固定ref的Cargo.toml全文核对（DEPENDENCY_METADATA.json）；目前本包没有新增Cargo依赖。

对于整体生产发布，至少还要有新常量的完整postimage、实际Rust编译/格式/测试、原CI终态。PythonSQLite输出不覆盖SQLx migration ledger、pool/recovery APIs或宿主耐久性。
