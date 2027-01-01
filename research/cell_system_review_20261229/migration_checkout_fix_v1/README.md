# Cognitive migration checkout：历史指纹绑定修复

## 结论与范围

仅修复 `scripts/test_hepta_cognitive_migration_checkout.py` 的过期历史指纹断言。固定审计基线为 `19887a661693df01cf77f1c837b45d49f044e58d`；根任务已将格式化后的单文件源码发布为 [aa857ad8b1d6e908a1b58897bb03a54311026914](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/aa857ad8b1d6e908a1b58897bb03a54311026914)。最终 diff 为 **+13 / -4**。SQL 迁移、Rust oracle、依赖和 .gitattributes 均未修改。

## 根因与历史证据

[原回归测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ab5cc62673e19e4686ad59bafde219484c6d202b/scripts/test_hepta_cognitive_migration_checkout.py#L97-L105) 记录了历史 native CI 的 CRLF 指纹 `0d4c6e5e3e1c7f5cd356f779db66da8ab281525b4e7250455617d482d5ea6aa5`。但测试从工作树读取全部当前迁移与当前 REQUIRED_SCHEMA_OBJECTS，始终用这个历史常量比较。

[1ee3c849 的实际变更](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1ee3c849dffe7a7cf6e4f7f1e233d39db5e8c2d5) 新增 0016_atomic_semantic_commits.sql 及其 table/no_update/no_delete 三个必需对象，迁移数由 15→16、对象数由 128→131，并合法更新 LF oracle。原 15 份 SQL 的 Git blob 全部未变；原测试本身也未变。故历史常量不能绑定扩展后的对象集合。

| 输入快照 | 迁移 / 必需对象 | 实际 LF oracle | 实际未固定 CRLF oracle |
|---|---:|---|---|
| 87bb35d51e514cdc2fe96792259b089193f015ac | 15 / 128 | `046f23bab5d4c779735c762159c79e61cfe3a6a8a35e18ff8ec4f40e5c4e2be2` | `0d4c6e5e3e1c7f5cd356f779db66da8ab281525b4e7250455617d482d5ea6aa5` |
| 19887a661693df01cf77f1c837b45d49f044e58d | 16 / 131 | `8dd19df2a61d0598fc052edb5b80f2726f31b334ec869a05a82f7234de2f36e8` | `77e33210f96e36214ecfe42477face33002dfbce0b9a454d77b4be15b0358760` |

在同一 Python/SQLite 进程中，以当前 16 份迁移但只选择历史 128 个对象，LF/CRLF 又分别得到历史两指纹。这将变化定位到新增必需对象，排除了用不同引擎版本解释本轮差异的必要。

`SOURCE_INPUTS.zip` 完整保留两套最小执行输入，共 37 个文件条目，包括原测试、历史/当前 Rust 源、迁移和属性文件；`SOURCE_FREEZE.json` 列出来源提交、Git blob、SHA256 和大小。原始历史常量没有被改写成当前观察值。本任务未取得原 native Windows job 日志；历史 native 指纹的原始来源是上述已提交测试。本轮历史执行明确属于新的本地重现，不冒称原 CI 执行。

## 修复后的回归契约

负例继续使用真实 Git `core.autocrlf=true` checkout，并要求当前 schema oracle 失配。随后逐文件核对 checkout 字节恰为规范内容的 CRLF 版本，仅在临时 checkout 中将 CRLF 还原为 LF，最后必须恢复到当前生产 EXPECTED。当前的合法 LF oracle 未替换，正常固定 LF 的正例未改。这样既验证失败由行尾引起，又保留内容漂移的拒绝能力。

## 实际执行与负例

环境：Linux、Python 3.12.16、SQLite 3.55.0、Git 2.56.1。没有 Rust 测试或原生 Windows 执行。

| 执行 | 实际结果 | 原始回执/日志 |
|---|---|---|
| 原测试 × 当前输入 | 1 pass / 1 fail；准确重现 77e332… ≠ 0d4c6e… | BEFORE.json / BEFORE_current.stderr |
| 原测试 × 历史输入 | 2 pass | BEFORE.json / BEFORE_historical.stderr |
| 修复候选 × 当前输入 | 2 pass | AFTER.json / AFTER_current.stderr |
| 修复候选 × 历史输入 | 2 pass | AFTER.json / AFTER_historical.stderr |
| 临时移除 LF pin | 正例按预期失败，exit 1 | CONTROL_missing_lf_pin.stderr |
| 临时更改一个 trigger 消息字节串 | 还原 LF 后仍不匹配生产 oracle，负例按预期失败，exit 1 | CONTROL_sql_content_drift.stderr |

两个控制组只改变独立临时副本，原 SQL 和属性文件未变；它们的失败没有记为普通通过。所有 stdout/stderr 原字节保留。第一次输入传递因 stdin EOF 而在创建 fixture/运行测试前失败，另存 SETUP_ATTEMPT_01.json；该设置失败不计入测试结果。

## 测试身份与最终格式化身份

`AFTER.json` 和 `SOURCE.patch` 保持原字节，绑定实际测试的 119 行候选 SHA256 `ff64e253a73a894b4b4add3bceb1aefea2536a20c5d82b87d1db896a67ba5c05`。最终源码为 4420 bytes / 117 lines，SHA256 `5c3dd2f77d18e7b467df9d25b3fdf02cea2b19eba2c8cc5c70f67c0d0526b84e`，Git blob `5d97eb530acfb5a64838ea4da02f160f76ccd3fb`。

根任务格式化 job `1a2c18f8156-49c7-1518c` 执行 just fmt，exit 0，0.706251436 秒；原回执记录该文件 AST 相同、6663 个 Rust 源身份不变。回执路径为 `validation/GOVERNANCE_REGRESSION_FORMAT_OBSERVATION.json`，SHA256 `29ccd532a15e67180c348c8bd30135e9bb59719d07d7aa8521fe257f3034397f`。本审查读取了该准确回执并核对最终本地/Git blob 字节身份；没有重复 fmt 或测试。

`FORMAT_IDENTITY.json` 单独绑定格式化前后身份；`FINAL_SOURCE.patch` 是基线到最终格式化源码的 diff。发布索引必须使用最终 `5d97eb53…` 源码对象。历史输入、失败、候选实测与格式化观察均分别保留。
