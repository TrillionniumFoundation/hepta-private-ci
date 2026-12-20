# F16-01：由实际迁移结果绑定最终 schema 身份

## 当前交付

本包在固定源码 `9b849ab60cb26677831b3fcac409317093e9585e` 上给出完整五文件补丁。前四文件沿用已冻结的终止修订修复和构建说明追加包；第五文件只替换 `cognitive_store.rs` 的 `REQUIRED_SCHEMA_ORACLE_SHA256` 一个字符串。原冻结包、原 SQLite 实际输出和 ROOT 接收原件均保留。本包不改变任何已应用迁移。

旧值：`8dd19df2a61d0598fc052edb5b80f2726f31b334ec869a05a82f7234de2f36e8`。

实际新值：`1b54e19892c2b2a85322e83dd9c1f58381cf70b0a0d218a28cafef4eaa7b0d14`。

`ORACLE_ONLY.patch` 是新增的一行差异；`COMPLETE_SOURCE.patch` 是 ROOT 可审阅、整合到修复分支的完整候选。新测试必须使用本包 postimage `888f549021b72b7d8c1694a8f25f9585cfc807fd`，此前父包的 `696cb377dff578acf027a26f51187f0d5c703179` 已由构建说明追加包替代。前像与后像精确身份见 `SOURCE_DELTA.json`；适用到其他头部时必须逐文件核对前像或正常解决差异。

## 证据与已闭合范围

ROOT 对已审 source/input 发起一次受限 SQLite 核验，正常退出。原始 `ACTUAL_RESULT.json` 的 1,797 个检查包括：原 16 迁移先重现旧 oracle，新增 0017 后只改变 federation events / heads 两个 required table，保留正常 1,024 行历史，禁止 grant 在 1,025，允许终止事件到 1,025，关闭重开后仍能读取；原逻辑 schema / 记录的事务回滚，以及有额外同表 index / trigger 时的拒绝与回滚均通过。该运行使用 SQLite 3.55.0。

ROOT 随后独立读取九件原始输出，进行 1,970 个接收检查，重新按既有 framing / required-object 算法计算两个 131-object 身份，并逐字段核对 1,024→1,025 的事件。本 child 全文读取并核对 `ROOT_NORMAL.json`（Git `dec099472c73b03a293c18ff5f00da5c669bce4f`）和 RESULT；没有重新执行迁移，也没有自行打开数据库。输出原件的全部身份保留在 `EVIDENCE_BINDING.json`。

因此本包填入的是已实际观察并经独立接收的新 schema 身份。旧 RESULT 中 `PENDING_ORACLE_INTEGRATION_AND_RUST_SQLX_CI` 是原运行时的历史状态，不改写它；本追加包完成源码绑定，当前剩余生产门槛仍为 `PENDING_RUST_SQLX_CI`。

## 保持的正常生命周期约束

授权 grant 的原上限仍是 1,024；仅 revoke 可以占用 1,025。完整 grant 函数保持原字节。owner、scope、consumer、稳定 capability binding、generation、有效窗口、当前 head 和 CAS 判定沿用原实现。读取端接受终止保留槽，同时拒绝在此槽出现 grant。重复 revoke 仍保留 federation 原本的 Conflict 行为。不能把另一个 shared-experience 接口的幂等行为移植到这里。

0017 是 forward migration，0002 以及其余原 16 件保持字节不变。新建两表、完整列复制、先删除旧 child heads、再删除旧 parent events、恢复表名与既有 index / trigger；事务和 foreign-key 检查保持启用。额外同表非内部 index / trigger 会在主库 DDL 前使临时 guard 失败，由 migrator 回滚。这里承诺逻辑 schema、记录和 ledger 的原样保持，不承诺数据库文件 / WAL 的物理字节不变，也不声称支持自动迁移任意扩展 view / FK。

迁移成功后不支持旧二进制直接降级使用该库；不能通过修改 0002、删除末尾历史或重写 ledger 来“回滚”。需要回退产品版本时应走项目已有经过核验的备份与恢复流程，保留终止历史，另行审查迁移兼容性。

## SQLx 接口事实更正

固定 lockfile 的 `sqlx-core` 是 registry 0.9.0 依赖；仓内 vendored 的是 `sqlx-sqlite-0.9.0`。本次通过正常 Git 取得上游 `transact-rs/sqlx` 的 `v0.9.0` 实际 Migrator 源码，已读 `run_to` 以及 `run_direct` 的目标版本选择和调用段。实参顺序是 target 后接连接提供者，目标以上版本停止，已执行版本比较 checksum，未执行版本调用 backend apply。新测试的 `run_to(last_legacy_migration, &pool)` 与此接口匹配；仓内原 helper 已有同序的 `run_to(2, &pool)`。

精确源身份、读取范围、锁文件来源和现有调用位置在 `SQLX_RUN_TO_INTERFACE.json`。上游版本来源解决了接口存在性问题；它不代替 CI 实际构建锁定 registry crate。

## 仍需 ROOT / 原 CI 完成

SQLite 核验的历史是正常 SQL fixture；完整 Rust 测试另以 1,024 次授权 API 构造历史，并验证正常 store open、授权边界、终止可达、重开和 ledger。那些 Rust / SQLx 测试尚未执行，不能把 SQLite 结果改写成 API 回归已经通过。

ROOT 应按仓库原入口完成 `just fmt`、`just test -p codex-hepta-memory` 以及原 CI 所要求的构建与 lint。格式或编译造成的后像变化须正常保留。已有 Bazel migrations/** compile_data 与 src/**/*.rs glob 静态覆盖新增文件，无需为了重复接线增加 BUILD 改动；实际 Bazel 构建仍待 CI。当前不声称 production-ready、merged 或 F16-02 容量保留问题已关闭。

本 child 仅进行了静态源码整理、字节核验和不可变 Git 对象操作；没有 SQLite / Rust / 项目代码 / H / 科学执行或 Git ref 变更。
