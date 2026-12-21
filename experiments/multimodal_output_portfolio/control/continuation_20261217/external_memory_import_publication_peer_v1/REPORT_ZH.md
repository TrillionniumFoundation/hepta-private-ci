# F57-01 独立静态复核：导入资源发布、回滚与状态汇总

## 结论和身份

本次独立阅读全文与精确文本核验未发现阻止 ROOT 进入原门禁的新功能缺陷。四候选保持作者原字，不要求修改作者冻结包。这个结论仅为静态复核；Rust 编译、TempDir 文件系统场景、完整 crate 测试、H、工作树及 ref 操作均为 0，未增加全仓覆盖。

作者 DEL 为 `5f50f0e849e15c824222d4d1c175d3fb04dbd13e`。固定基准为 `9b849ab60cb26677831b3fcac409317093e9585e`，固定 tree 为 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。本复核由 promise_finalize_v3 完成，区别于作者 torch_finalize_v3 的自查。所有本包文件仅以正常 immutable Git blob 保存，未声称本地落盘或已提交到分支。

| 候选 | Git blob | 全文字节 / 行 |
|---|---|---:|
| memory_import.rs | afd68dfba04029cb401ffebfa4790b088782c257 | 16,970 / 424 |
| memory_import_sync.rs | 8fffd515f04776de0afe035fbc870915b302e6a3 | 8,650 / 268 |
| memory_import_sync_tests.rs | 1e5329fb4708ab4adb6569bf09f4a4a3c2992e4f | 16,410 / 459 |
| Cargo.toml | 681bf4352f8778b396b56d5f690c082dd7b08721 | 1,329 / 43 |

以上四件、原 memory_import.rs 全 380 行、旧测试全 335 行、完整 PATCH 全 945 行、根 AGENTS、原 crate Cargo/BUILD/lib、作者 REVIEW/GATE 均已完整显示并阅读。另核 service.rs 388–445、锁文件的本 crate/tempfile 段、workspace tempfile 声明、defs.bzl 接线片段与 tempfile 原 API。READSET 保存 53 个实际完整显示段；全为独立 peer，新增仓库覆盖信用为 0。

## 1. 旧内容的责任转移没有先删后写

候选 memory_import.rs 318–353 先完整读取源文件并序列化 scope，再交给 resource_sync::replace；prepared 的 scope 与所有资源写完以前不移动 target。resource_sync.rs 82–93 的容器与 target 同父，使用唯一 TempDir 和固定隐藏前缀 `.memory-import-`。

普通准备错误经 finish 清理本次容器，旧目标未被替换。已有目标时，232–240 先移动到 previous，再发布 prepared。发布错误并不直接清除 previous：rollback 在 153–160 先确认 target 缺席，才尝试恢复；占用或检查错误进入 retain_failed，保留原错误、恢复错误与路径。没有为强行恢复而覆盖占用目标。

175–204 的 failed_previous_move 还覆盖“操作已移动、返回却为 Err”的正常适配器边界：先检查 previous，而不是只相信 Err 推断旧目标还在。previous 存在走同一恢复逻辑；两个路径都缺席或状态无法检查则保留 owned 容器，不伪称恢复完成。以上是单次普通文件系统维护语义，不是故障利用或并发所有权协议的证明。

## 2. 唯一旧副本不会被 TempDir 析构悄悄删除

第一次可能移动旧目标以前调用 disable_cleanup(true)，所以该点之后的展开不会触发 TempDir 自动递归删除保存目录。正常处理路径显式 keep，再由一次 remove_owned 报告结果；rollback 失败只 keep，不调用 cleanup。

作者 READSET 指向 Stebalien/tempfile 的 `93a8d7ccb8df70ad910791375ed682425add6d52`（标注 v3.27.0）；本侧正常完整取得该 blob 并独立读 374–510：keep 在 418–420 设置 disable_cleanup，429–430 的方法参数和 Drop 498–502 的分支与调用相符。仓库 Cargo.lock 15979–15990 实际锁 tempfile 3.27.0，workspace 的 `3.23.0` 是兼容版本要求，不能误报成锁定 3.23.0。本侧没有重新解析远端 tag 指向；版本来源和 API 本文都保留准确证据边界，真实锁定构建仍由 ROOT 门禁验证。

## 3. changed、成功项和错误项能同时保留

SyncFailure 分别携带原 io::Error、workspace_changed、target_synchronized，Display 追加恢复/清理细节；并未把次级错误变成一个独立可下转型的 typed error 链，报告只声称信息保留。

finish 对“已完成发布或删除、清理失败”保留 target_synchronized=true 和 changed=true。调用者 copy_resources_with_operations 170–188 相应同时加入 synchronized_projects 和 failures。完整回滚并清理成功可返回 changed=false；残留容器或恢复状态未确认则 true。该字段描述资源最终状态及未解决 residue，不等于每个 FS metadata 变更或事务持久化。

instructions 191–203 仍是普通写。写入失败时不再使用外层 ? 丢失之前成功的项目；错误归于第一成功项目，所有成功项和已有 changed 均留在 outcome。其“部分写后失败”仍真实存在，新增测试明确保存这条边界，不能声称 instructions 与各项目成为一个原子事务。

service.rs 原 394–432 分别消费成功项与失败项，因此同一项目成功和后置清理错误并存有实际消费者。async import 的非空选择、state DB、prepare/discover/copy 顺序和原 enqueue_global_consolidation 条件逐字不变；既有 queue await 的取消语义不在本次修复内。

## 4. 资格与实际枚举边界

本侧逐字核对五大未变段：常量/原 instructions、整个 async import、projects_needing_import、group/project cwd/owned 与比较辅助函数、collect/path/scope 辅助函数。旧八测试完整保留，包括缺可靠 cwd、不把已有 scoped 项目当删除、只按 scope.json 认 ownership 的行为。没有更改 owner、权限、来源、fence 或项目选择规则。

容器根不含 scope.json，原 owned_project_keys 不把它认作已导入项目。此前本侧已全文读并封存具体 backend 的 list/search/path（B59 附录 `fd7cd36b90fafa3a895742de040564a47f0c52f6`；原 blob 分别 `f5b1acabcbc13e47dc725b8b84f26aa560570be1`、`2a539aa7dc96950aa2ec18a9330302285c9efec6`、`9766d2b64c350383371d6ec180bbc847388c7170`）。该前缀满足这些枚举的 hidden 判据，但不是 shell 或其他所有消费者不可见的承诺。没有自动 residue scavenger；保留路径需要之后显式处理。

## 5. 回归源码覆盖的是哪些状态

11 个新增 #[test] 声明包含一个固定两例 cleanup 循环，共 12 个私有文件系统场景；原八个测试声明不变。源码覆盖准备部分写、移动前失败、移动完成后 Err、发布失败恢复、恢复失败保留唯一副本、首次发布失败、发布/删除后的 cleanup 失败、一个项目失败另一个成功、instructions 部分写失败、旧普通文件替换及 staging cleanup 失败。

断言检查完整 outcome 和完整目录内容，并检查剩余 staging 与操作队列；不是只匹配调用次数。测试用真实 TempDir/小型本地树、私有同步 Operations，不引入公共测试 API、进程、网络、DB、权限变化、sleep 或未界定轮询。只读源码说明它们的意义，不等于这些场景已经运行。19 是两个 memory_import 测试模块的声明数，不是整个 crate 的实际测试总数。

## 6. 构建、规模与补丁精度

新 helper 和测试为私有 #[path] 模块，lib.rs 原 memory_import 接线存在；两个生产模块分别 424 和 268 行。BUILD 使用 codex_rust_crate，defs.bzl 331 的 src/**/*.rs glob 以及 394–437 的 unit test 依赖覆盖新 sibling 源。没有新增编译期文件读取，因而不凭空增加 compile_data。

Cargo 只将现有 tempfile 从 dev-dependencies 移至 dependencies。锁文件现有本 package 已列 tempfile；仍必须依根 AGENTS 实际执行 just bazel-lock-update，并保存实际 MODULE.bazel.lock 结果，不静态宣称锁不变。原 justfile 的 fmt、fix、clippy、test(local nextest) 和根 bazel-lock-update 都有实际定义。执行顺序、测试原配置与完整 crate 范围沿作者 GATE，由 ROOT 绑定真实载体和资源。

**一处非阻断措辞澄清：** 作者 REVIEW 第 9 行的“两者组合与完整 PATCH 全文相同”应理解为顺序应用后四个完整后像相同。两个分拆 patch 的文本直接拼接为 35,204 B，完整 patch 是 34,957 B，二者 patch 字节本身不同。本侧已独立验证两种应用顺序所得四个后像相同，并分别可反向还原原件；不需要改动冻结源或旧报告。

## 7. 证据与未覆盖项

本侧唯一纯文本 metadata 运行正常：5,923 检查；13 个作者 payload/153,174 B 全部 normal fetch 并核完整身份；四目标 fixed-tree 前像或新路径缺席均核实；完整 10-hunk 817+/46− 与两阶段 8/2-hunk 精确正反重建；五段未变关系、8/11 声明数和 53 完整 peer 范围一致。该数字不是 Rust 测试或科学指标。

本结论不包括 interprocess lock、崩溃/断电、fsync 持久性、所有平台异常 rename 行为、并发 importer 或外部目录变更的完全保证。两次 rename 之间仍有目标缺席窗口；没有跨平台原子目录替换承诺。恢复失败仅保留数据和可观察路径，不承诺自动修好或 cleanup 终态。实际原门与测试结果必须独立附录，由 ROOT 接收并发布。
