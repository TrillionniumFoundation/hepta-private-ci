# F57-01：导入资源的暂存、发布与回滚修复

## 结论与作者范围

本包是作者静态候选，尚未应用、格式化、编译或执行测试。它修复旧项目在完整新资源就绪前被删除，以及后置 I/O 错误使已发生变化和其他项目成功记录丢失的问题。ROOT 是实际应用、验收和发布的唯一调度者。P 的独立审阅另行保存，本报告不把作者自查称为 independent peer。

固定前像来自提交 `9b849ab60cb26677831b3fcac409317093e9585e`。ROOT 后续须核实际目标前像；不自动转移到当前 main。仅四目标：原 memory_import.rs、私有事务模块、私有测试模块，以及已有 tempfile 从 dev-dependency 到 normal dependency 的 Cargo.toml 改动。

完整 PATCH 为 10 hunks、817+/46−。为遵循根 AGENTS 的规模建议，另分成可顺序审阅的 PRODUCTION（354+/46−，400 修改行）和 REGRESSIONS（463+/0−）；前者生产修复、后者测试及 cfg(test) 接线，两者组合与完整 PATCH 全文相同。ROOT 应应用组合或单一完整 PATCH，不重复应用，并在同一验收中包含全部回归。生产模块分别 424 和 268 行，均低于 500 行。

## 原问题及消费链

原 replace_project_resources 预读源文件与 scope 后先删除目标，再直接创建目录和写 scope/resources；后置 mkdir/write 错误可造成旧内容消失、新内容不完整。原 copy_resources 只在 Ok(true) 分支标 workspace_changed，一般 Err 只记失败，故原 consolidation 条件可能看不到这种变化。

原多项目成功之后 instructions.md 的写入使用 ?；该共享写失败会使整个 copy_resources 返回 Err，已收集的项目成功和 changed 无法返回。未可靠 cwd 分支中的目标检查也可提前退出整个循环。新代码将这些普通 I/O 结果保留到 outcome，来源/cwd/项目选择/资格条件不变。

async import 全文原字保持：仍要求非空选择与 state DB，按原 prepare/discover/copy 顺序，仍仅在 copy_outcome.workspace_changed 为 true 时调用原 enqueue_global_consolidation。service.rs 385–437 的既有消费路径分别枚举 synchronized_projects 和 failures，允许同时报告已提交项目和清理错误；本包不改 service/API，不添加另一条 queue 路径。

依据：memory_import 原 `08f48b792f2f7137e04edd572906dd718c752dee` 全文，service `129ee8f01d90711110d40ab68caf8c104a7e5fd6` 上述片段。SOURCE_RELATION 保存逐字未变关系。

## 发布责任

全部源文件读成功、scope 序列化成功后，创建目标同父的唯一 TempDir，固定隐藏前缀 .memory-import-。prepared 存完整新目录，previous 预留旧副本。源 relative_path/project_key/cwd 的产生和约束仍来自原代码。prepared 的 scope 与全部资源写完前不动旧目标；准备失败只清理 owned container。

如果旧目标存在，先 target→previous，再 prepared→target。两次 rename 不构成跨平台原子事务。出版失败显式检查目标：空缺则尝试 previous→target；占用或无法检查则不覆盖、不删除旧副本。回滚正常后清理 owned container 并保留原出版错误；回滚失败则 keep container，保留原错误、回滚错误及两个恢复路径，changed=true。

old→previous 报错后先探测 previous 的实际存在。即使移动实际完成后才报错，也不会盲目清掉唯一旧副本；存在 previous 时走同一回滚路径。无法确认旧目标恢复的分支保留路径，不能假定 rename 的跨平台全事务语义。

第一次可能移动旧目标前 disable_cleanup(true)，避免此后展开栈时 TempDir Drop 删除备份。每个正常处理路径用 keep() 取得路径，显式清理恰一次；清理失败不会依赖析构自动重试。已核锁文件真实 tempfile 3.27.0 及该 tag 原 src/dir/mod.rs 的 keep/disable_cleanup/close/Drop，不借用较新 stable API 推断。

首次导入没有旧目标时，出版 Err 后若不能确认目标缺席，保守标 changed；不为恢复而删除来源不明的占用目标。合法删除项目同样先 target→owned previous，再 cleanup。删除已生效但 cleanup 失败时，同步删除记录、changed=true 与清理错误同时保留。

## outcome 语义

| 操作结束状态 | 项目同步记录 | changed | 错误/恢复数据 |
|---|---|---|---|
| 源读取/序列化失败，尚无 staging | 无本项目 | false，除先前已有变化 | 原错误 |
| 准备失败且 staging 清理成功 | 无本项目 | false，除先前变化 | 旧目标原字 |
| 出版失败，旧目标还原且 cleanup 成功 | 无本项目 | false，除先前变化 | 原出版错误 |
| 回滚/检查不能确认恢复 | 无本项目 | true | 保留 container 与恢复路径 |
| 准备失败，staging cleanup 失败 | 无本项目 | true | 目标原字、owned residue 报告 |
| 出版/删除及 cleanup 成功 | 加入 | true | 正常完成 |
| 出版/删除完成，cleanup 失败 | 加入 | true | 成功与清理错误并存 |
| 已完成项目后的 instructions 写入失败 | 所有已完成项目保留 | true | 第一成功项目承载共享写错误 |

changed 表示结束后已发布资源变化或未解决 owned residue。完整回滚和清理成功不因隐藏临时内容的短暂存在而触发 queue；不把空父目录创建、目录时间戳或所有 FS metadata 变化混作资源内容变化。无法确认恢复时保守置 true。此字段不是 crash durability、事务提交或并发排他性的证明。

instructions 仍是原语义的直接写，本次没有引入它的原子 API。部分写后报错时，已经发生的项目同步及 changed=true 返回，不再被外层 Err 丢弃；回归明确覆盖这个边界。不能宣称本补丁把所有 workspace 文件合成一个事务。

## 隐藏 container 的实际消费边界

container 根无 scope.json，因此原 owned_project_keys 不把它当导入项目。但仅此不足以排除 public list/search。另读固定 local/list.rs `f5b1acabcbc13e47dc725b8b84f26aa560570be1`，local/search.rs `2a539aa7dc96950aa2ec18a9330302285c9efec6` 的 walker，及 local/path.rs `9766d2b64c350383371d6ec180bbc847388c7170` 的 hidden 判据：上述枚举跳过最终名字 starts_with('.') 的 container。固定 .memory-import- 因此满足这些具体 backend 的要求。

不扩成 shell、Git、其他模型输入或全部消费者不可见；不改 recursive resources 的原 instructions 文本。失败残留没有自动 scavenger，只保留精确路径供后续显式恢复。清理对象始终是本次拥有的 container，不是任意历史目录。

## Rust 接线及依赖

新模块私有 #[path]；helper 类型/函数仅 pub(super)，测试为 cfg(test) 私有 sibling。Operations 是静态分派的窄接口，正常实现只用 std::fs，文档说明 role/实现责任。SyncFailure 保留实际 io::Error，Display 添加恢复信息；TargetState 枚举代替含混状态 bool 参数。未导出 public crate API，未修改权限/owner/fence/来源/资格门。

新测试调用与生产相同的 copy_resources_with_operations，正常 TempDir 和真实写入/rename/remove，仅在明确操作边界返回测试 I/O 错误。没有外部进程、权限变化、并发抢占、用户文件、模型或攻击输入。11 个声明中一个两分支表分别覆盖 publication/deletion cleanup，共 12 个独立生命周期场景。

BUILD.bazel 已使用 codex_rust_crate；defs.bzl `2192bc6d945bf42bf02393d4d196ab0817760226` 第 331 行 glob src/**/*.rs，单元测试使用相应库/normal_dev deps。没有新增 include_str!/include_bytes! 或 compile-time data。Cargo 仅移动现有 tempfile 依赖类别；原 Cargo.lock 已给该 package 连接 tempfile 3.27.0，未手写锁。根 AGENTS 仍要求 ROOT 实际 just bazel-lock-update；如 MODULE 有 delta，保留完整实际前后像与差异，不静态预填不变/成功。

## 回归菜单与原门

原 memory_import_tests.rs 八例逐字保留。新增场景：

1. prepared 资源部分写入后错误，旧 scope/全部资源不变。
2. old move 在移动前报错，旧目标保留，owned staging 清理。
3. old move 实际完成后返回错误，previous 完整还原。
4. prepared publication 失败，完整旧项目回滚。
5. publication 与 rollback 都失败，唯一旧副本保留，不自动 cleanup。
6. 无旧项目的首次 publication 失败，没有半个新项目。
7. publication 成功、cleanup 失败，新项目/成功/changed/错误同时保留。
8. removal 成功、cleanup 失败，目标消失、旧备份保留且报告同步删除。
9. 第一项目失败，第二项目成功及 changed 保留。
10. 多项目成功后 instructions 部分写入失败，不丢成功记录。
11. 旧普通文件先移走，再发布项目目录。
12. 准备失败且 staging cleanup 失败，旧目标不动但 residue 计入 changed。

其中 7/8 合并为一个固定两例循环 test，其余各一个入口。每例独有 TempDir、小型固定目录树，无 sleep/poll、无 process/network/DB。整体 package 的实际测试总数不由 8+11 推测；此和仅是 memory_import 两个测试模块的源码声明数量。

GATE 固定 just bazel-lock-update、just fmt、just fix -p codex-external-agent-migration、just clippy -p codex-external-agent-migration、just test -p codex-external-agent-migration。使用原 local nextest 整 crate，未新增 case filter/skip/重试/线程/timeout 放宽，不直接 cargo test。ROOT 记录每步原始 exit/stdout/stderr、真实测试清单和 postimages；fmt/fix 有修改则保存完整差异并核对归属。实际 carrier/资源由 ROOT 绑定，本包不是自动 H 请求。

## 边界与冻结状态

没有 interprocess lock；并发 importer 或其他进程修改 target/previous、崩溃/掉电、fsync 持久性及任意异常文件系统报告的强原子语义不在保证内。同步 FS 段没有新 await；之后原 queue await 的取消语义不改。instructions 仍非原子写。无法恢复时保留数据和路径，不自动重试或宣称清理已完成。

这个候选不改变其他成功项目、原 consolidation 条件、源/权限/资格门，也不改任何科学实验、NDU 参数或状态。ROOT 实际平台上的编译、lint、目录行为及完整测试仍待执行。后续结果应独立附录保存，不回写本静态声明。

冻结身份（均 normal create 后全文 fetch 相等）：

- memory_import.rs：afd68dfba04029cb401ffebfa4790b088782c257，16970 B。
- memory_import_sync.rs：8fffd515f04776de0afe035fbc870915b302e6a3，8650 B。
- memory_import_sync_tests.rs：1e5329fb4708ab4adb6569bf09f4a4a3c2992e4f，16410 B。
- Cargo.toml：681bf4352f8778b396b56d5f690c082dd7b08721，1329 B。
- PATCH：72aceadcb05e352926f61fe3644c6aa6afde264f。
- PRODUCTION：f98427b490d80f2abbd1567d2ce6ccaff817a7ee。
- REGRESSIONS：3bea458f0e3bf2fc87e02e357bf6023819715f96。

源码 hash、diff 正反重建和未变文本检查只证明身份与关系，不是 Rust 执行或独立 peer。实际命令、TempDir 回归、H、模型、编译、worktree/ref 修改均为 0。
