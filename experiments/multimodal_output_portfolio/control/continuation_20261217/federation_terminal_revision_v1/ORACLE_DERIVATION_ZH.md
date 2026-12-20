# 原 131 对象 oracle：算法、调用链和固定派生请求

## 原算法逐步展开

固定 cognitive_store.rs 的 REQUIRED_SCHEMA_OBJECTS 含 131 个 (name,type)，原定义在 SCHEMA_ORACLE_SPEC.json 按原验证顺序完整列出。read_required_schema_objects 使用 required_names CTE；每个名字选 sqlite_schema 中无附加排序的第一个 rowid，按原 ordinal 返回。verify_store 验证存在、type 符合、sql 为非空 String，再按 name 排序。不能将查询改成 type+name 唯一选择来“修正”同名 trigger 语义；本包没有改读取函数。

令 frame(b)=u64_be(len(b)) || b。完整输入为：

1. frame(UTF8("hepta:cognitive:required-schema-oracle:v1"))；
2. frame(u64_be(131))，其中内部 count 是 8 字节，外部长度框仍不可省；
3. 对按 name 排序的每个三元组，依次 frame(name 的 UTF-8)、frame(type 的 UTF-8)、frame(sql 的 UTF-8)。

对这些字节作一次 SHA-256，按小写十六进制与旧常量比较。不得 trim、折叠空白、重排 SQL、删除引号或重新序列化 CREATE 定义。SQL来自 SQLite 实际 sqlite_schema，不能仅哈希 migration 源文件，更不能从旧 hash 推算新 hash。[frame_part](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/framing.rs)、[verify_store/read_required_schema_objects](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/cognitive_store.rs)。这是既有完整性实现的功能复现，不修改 hash 函数或其安全性质。

## 原调用链

普通入口：CognitiveStore::open → canonical private root/shared store fence → resolve_active_database_path → prepare_private_bootstrap_database → SqliteConfig::open_durable_evidence_pool → MIGRATOR.run → 插入或保留 cognitive_meta → verify_store。

verify_store 先 quick_check、foreign_key_check、verify_migration_ledger。ledger 要求条数、版本/成功集合、description 和 checksum 与全部编译 migration 完全一致；没有跳过第 17 项或保留两个可互换 oracle 的例外。之后派生 required schema oracle，验证 owner/row/KG 等完整不变量。MIGRATOR 来自 sqlx::migrate!("./migrations")，添加0017自动进入编译集；已应用0002的checksum不能变化。

仓库 vendored SQLx SQLite apply 在 no_tx=false 时 begin → execute_migration(脚本＋成功 ledger INSERT) → commit；执行时间更新在该事务之后。新 Rust 回归显式要求编译 migration17 的 no_tx=false。该确认不是声称已构建过 SQLx macro。

writer recovery：validate_requirement → 外部 authority/owner/fence → 私有复制 → verify_store → capture 与独立 current cut 精确相等 → integrity_check → checkpoint/reopen → verify_store/capture 再相等 → publish_active_database。
read-only recovery：validate_requirement → 身份保留的冷副本 → capture → 独立 cut 相等时 integrity_check → 返回仅历史只读封装。两条恢复路径均无 migration 或旧 schema 自动升级。

capture 对同一131 inventory按名字排序派生相同 framed schema hash；同时有1MiB schema文字界限。其状态 digest 包括注册逻辑表、migration ledger 和完整 sqlite_schema（不包含物理 rootpage）。多余逻辑 table 会拒绝；额外 index/trigger 可以进入完整状态 cut。schema变化也使current cut变化。

## 可执行的 ROOT 派生器

入口 derive_schema_oracle.py 与 SCHEMA_PROBE_INPUT.json 完整固定，SCHEMA_PROBE_PROCESS.json 给一次实际 exec_command 参数；无需临场编造外层。程序只使用 Python 标准库，在新 actual_schema_one 中建立四个隔离数据库，不访问 owner 生产数据库、不迁移仓库现有数据库、不修改源码和 ref。

第一门：逐件验证自身、spec和原16迁移的完整 bytes/SHA256/Git blob。执行全部原迁移，提取实际131项定义并输出 ORIGINAL_SCHEMA.json。旧身份必须恰为 8dd19df2a61d0598fc052edb5b80f2726f31b334ec869a05a82f7234de2f36e8；不一致时立即停止，新值无资格参与整合。

第二门：在旧 schema 上构建正常结构的1024条非重叠 grant历史与head；在隔离副本执行0017，所有旧12字段及head必须相等。新身份的差分只许来自 events/heads 两个表定义。然后验证 grant1025被CHECK拒绝、revoke1025可记录且generation保持1024、close/reopen后终态和oracle一致。

第三门：另一副本在同一事务内完成重建后主动rollback，全部逻辑schema和事件/head恢复；再用另一副本的合法同表index/trigger检查guard拒绝且所有逻辑内容保留。最后重读全部输入postimage。输入文件只读，不允许改预算重跑同一输出目录。

输出：INPUT_OBSERVATION.json、ORIGINAL_SCHEMA.json、CANDIDATE_SCHEMA.json、NORMAL_HISTORY.json、RESULT.json与四个隔离数据库。程序不创建假的_sqlx_migrations、不产生“Rust passed”标签。RESULT.production_gate 固定为 PENDING_ORACLE_INTEGRATION_AND_RUST_SQLX_CI。

## 接收与后续整合

ROOT需保存正常工具终态、原stdout/stderr、完整结果及其身份。只有旧 oracle 通过、新差分恰为两表、row保存/rollback/guard全部正常后，才能把实际候选值作为新代码常量的来源。这个包没有预填候选值，也没有覆盖 cognitive_store.rs。

随后单独制作可审的oracle一行变更，绑定本包的0017实际源pin与ROOT正常结果。重新派生源码/patch postimage，才形成完整生产候选。必须由原 Rust/SQLx 编译后测试验证：运行时 bundled SQLite 的 SQL规范化可能与当前 Python sqlite3不同；原 open还检查 ledger、owner和其它状态；当前Python程序不能替代这些门。

SQLite实际版本由输出记录。旧16匹配是一道必要校准，不能单独证明新17在另一个SQLite版本也相同。没有toolchain时，保留CI gate为待完成，不把本地受限SQLite验证写作全产品通过。
