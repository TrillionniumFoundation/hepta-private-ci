# F47-01：只读 evidence 打开失败后的同实例恢复

## 结论

本静态候选只修复 HeptaEvidenceRequestProcessor 的失败缓存：首次只读打开失败仍返回原错误，但不再把该错误永久存进 OnceCell；后续显式请求可再次尝试原只读打开。成功连接仍由同一个 OnceCell 只初始化并缓存一次。

生产逻辑只有三行修改，另加一个独立测试模块声明。新增 96 行、一个正常生命周期回归；原 10 个 inline 测试全文不变。两目标共 103 行新增、3 行删除。没有运行 Rust、SQLite、项目测试、H 或 Git ref 操作；329 项检查均为文本、元数据和完整补丁正反重建。此包不是已测试通过的生产变更。

固定前像是 main 9b849ab60cb26677831b3fcac409317093e9585e 的 codex-rs/app-server/src/hepta_evidence_processor.rs，Git ae67d73220708f454a0ecb7d4a7a0071ce73bfe3，18,298 B。已从该固定路径再次正常完整取回，并与 B47 原 blob 全字相等。ROOT 应在隔离工作树核实际目标前像后应用；本包没有触碰它正在使用的工作树。

## 原问题及三处修复

原字段为 OnceCell<Result<Arc<HeptaEvidenceStore>, Arc<str>>>，并调用 get_or_init。这里 Result 本身就是要写入 cell 的值；所以正常返回 Err 也属于“初始化完成”。这与初始化 future 被取消或 panic 的情况不同。第一次请求发生在 owner 尚未创建 evidence 库时，旧代码把缺库错误存入 cell。之后即使 owner 正常创建库，同一 processor 仍只取得先前的 Err，不会再次进入原只读打开函数。

本候选将字段改为 OnceCell<Arc<HeptaEvidenceStore>>，将 get_or_init 改为 get_or_try_init，再对成功的引用使用 map(Arc::clone)。闭包的具体类型是 Result<Arc<HeptaEvidenceStore>, Arc<str>>，而新 cell 只存其成功值。原 Arc<str> 错误转换、日志消息和对外 INTERNAL_ERROR 保持原字。

这里没有增加轮询、自动循环或 background task。每次新的合法外部请求最多触发一次尚未完成的初始化尝试；若其他请求已成功初始化，则复用该成功连接。并发失败请求可以在前一尝试返回后各自重新尝试，这会增加失败状态下相对于“永久缓存 Err”的只读打开成本，是正常可恢复语义的直接代价，没有隐含的无界内部 retry。

## 锁定依赖的 API 核对

固定 Cargo.lock 中 tokio 为 1.53.3（registry checksum ce3335fa71841cda333a58d7615b03901380ecf09d59b3296d21f8bbac0dde4e）；固定 workspace Cargo.toml 的 tokio 声明为版本 1，已读 patch 区没有 tokio 实现覆盖。

已正常读取官方对应 tag 的 OnceCell 实现，而非根据当前 latest 文档猜测方法存在：

https://raw.githubusercontent.com/tokio-rs/tokio/tokio-1.53.3/tokio/src/sync/once_cell.rs

该源完整 17,859 B，SHA256 cbf11ab03d2d5752cc4fcd96c1bfe279b377d06b329654a8d384cc0fb38fe41a，计算 Git 内容身份 70ba2b3160bdba17271441333111ca3231abc2e7。明确阅读 get_or_init/get_or_try_init 及相邻方法的 339–490 行：get_or_try_init 返回 Result<&T,E>；只有 Ok 分支调用 set_value；Err 返回时释放初始化许可，未写 cell。已完成的 cell 直接返回成功引用。初始化 future 取消或 panic 的许可释放由该已有实现负责。

这是匹配锁定版本的上游源码核对，不是已下载本机 crates 包 checksum 或已编译二进制的证明。本包不引入新依赖，不改 Cargo.lock，也不把上游读取冒称运行环境已验收。

## 只读与 owner 边界保持

HeptaEvidenceStore::open_existing_read_only 的原实现仍被完整保留。其固定 store.rs Git 04faa323b52369e257d58f131be25eb9945f31d7 的 99–123 行通过 open_read_only_pool 打开已有库，不运行 migrator；quick check 与完整既有 store 验证仍失败关闭，错误时关闭已建 pool。schema/ledger/owner/evidence 校验没有删除或替代。

只有测试中的明确 owner 调用现有 HeptaEvidenceStore::open，允许创建并迁移库。processor 的生产部分没有出现创建型 open 调用。缺 state runtime 的 None 分支仍返回原错误；disabled 产品仍在接触 store 前返回 METHOD_NOT_FOUND；historical selector 的合法性和 family 检查仍在打开库之前。恢复不是把缺库、未完成迁移或无效记录当成有效结果。

本修复不清除已经成功缓存的连接，也不承诺成功打开后文件被替换、删除或内部 pool 失效时自动重开。它只使“尚未成功的初始化”可由后续显式请求重试。SQLx 内部异步连接初始化的取消终态不属于本三行修改新建立的保证；本包没有新增这类 cancellation 测试或后台资源清理声明。

## 正常回归的行为链

新增 sibling 文件 hepta_evidence_processor_recovery_tests.rs，通过显式 cfg(test)/path 模块接入，保留旧 inline 测试位置。测试沿既有真实 StateRuntime/HeptaEvidenceStore fixture：

1. 建立 StateRuntime 和同一个 enabled processor，确认 evidence lineage 文件不存在。
2. summary_read 返回原 INTERNAL_ERROR，文件仍不存在。
3. 在 owner 尚未就绪时调用合法 historical_read，仍返回原 INTERNAL_ERROR，文件仍不存在。
4. 明确 owner 使用现有创建型 open 正常建立 evidence store。
5. 不重建 processor，summary_read 恢复并与完整空汇总响应比较。
6. 同一 processor 的合法 historical_read 返回完整 record=None 响应；再一次 summary_read 仍得到相同完整汇总。
7. drop processor，关闭 owner store，再关闭 StateRuntime。

这覆盖两个请求入口共享失败缓存的真实顺序，同时保留“诊断读取不能创建缺失库”的关键行为。测试没有注入网络故障、恶意数据、特权修改或权限绕过，也没有用内部 cache 布尔值代替用户可观察的请求结果。它属于组件生命周期回归；没有把直接方法调用冒称通过完整 JSON-RPC 传输的集成测试。现有 app-server 原集成门仍需 ROOT 执行。

新测试使用已有 tempfile、pretty_assertions、tokio 和实际协议类型，无新 Cargo 依赖。公开常量 EVIDENCE_DATABASE_LINEAGE 的导出、两个响应结构的 PartialEq/Eq、StateRuntime 与 owner open/close 的既有调用方式均已对照原源。新增路径在固定 commit 正常返回 404，确为新增文件。

## 构建接线与实际验证

仓根 AGENTS.md 已全文读取；三个更近 AGENTS 路径在固定 ref 均正常返回不存在。新测试使用独立 sibling module、pretty_assertions 的完整对象比较，并给不透明 enabled 参数加名称注释。原实现不含新增公共 API，也没有更改 app-server wire schema，因此不需要生成协议 fixture。

app-server 的 BUILD.bazel 使用 codex_rust_crate，未传 crate_srcs 覆盖。固定 defs.bzl 331–398 行用 src/**/*.rs 收集 library/unit-test 源，因此新增 sibling Rust 文件会被既有规则纳入；不需要额外 compile_data。既有 extra_binaries 和非 Windows CLI 配置没有改动。这只是新文件接线检查，不代表已经核完 app-server 所有集成测试的运行依赖闭包。

ROOT 的必要后续：核隔离目标前像；应用本两文件 patch；按仓库原 just fmt、just fix -p codex-app-server、just test -p codex-app-server 路径处理。不得直接换成 cargo test、缩短原菜单、删掉失败回归或放宽 deadline。具体原生载体、依赖准备、执行顺序和预算由 ROOT 保持其现有合同；本包没有预填 gate 数量、时长或成功结果。格式化若产生字节变化，应保存其独立后像，不覆盖本静态原件。

## 保留记录与回滚范围

补丁已完整正向重建生产后像及新增测试，也已反向重建全部原源并移除新增文件；原 10 项 inline 测试全文相同。最初 patch 的测试模块插入采用更大上下文替换，Git 096e2131d2a2849ee642372055c658143b63875d 保留；最终 patch facb529f1d98ce43402a7ea0fa3f7176df171fec 只改善该 hunk 的表示，两份生产/测试后像完全未变。

一次只读元数据脚本初次把 fetch 的 error_code 当成顶层字段，因而拒绝宣布新增路径不存在；随后完整读取原响应并按 structuredContent.error_code=NOT_FOUND 确认正常 404。该脚本错误不是项目或测试失败，没有通过再次运行代码来“修复”程序行为。原响应和该静态历史在包内保留。

本修改没有数据库 migration、记录改写或协议变化；源级回滚只恢复旧生产前像并移除新测试文件，但也会恢复旧永久失败缓存行为。不能把 source rollback 解释为关闭或回滚任何远端资源。本包全部产物仅正常不可变 Git 保存，未移动 ref，未改当前工作树，未部署。
