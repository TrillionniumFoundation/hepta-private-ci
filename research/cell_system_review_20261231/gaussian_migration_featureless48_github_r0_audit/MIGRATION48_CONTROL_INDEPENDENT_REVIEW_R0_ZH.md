# Gaussian migration48 首次结构门：独立限定静审 R0

## 结论与范围

在本次审阅的控制范围内，未发现执行前必须修改的新增问题。结论只覆盖固定 48 源胶囊的身份、37 个允许格式化／fix 的增量与 11 个不可变上下文、原 13 命令接线、52 个精确用例的选择与验收、源和产品保管、原监督代码的复用。审阅者没有导入或执行候选控制，没有运行 Rust、HIA、native、worker 或参考数值程序。本报告不是 Rust 可编译性、52 用例通过、真实先验迁移或可写 target 的资格结果。

审阅绑定的生产基线为 `dcf5832b31b24b0d8463a5d5b29901f5515d0f44`，Codex 树为 `ba2c908a3895ad835326007b50756eba099f0f2f`。完整输入胶囊 `SOURCE_CAPSULE.json` 为 674,618 B，SHA-256 为 `d04d64bb340b2411b9faf3a8e300024f3d69c1f367a7eebd8f68ece2e06ec22b`，Git blob 为 `d644fe2a9c15e8330faba9d7834491743a8976fa`。主协议 42,927 B，SHA-256 为 `240547b528026a9df0b5bfe5e7713d7d93ebd2ecbfeffdc3c8f2c6e431e8d74d`。

## 完整源码和父像边界

独立重算了 48 个候选及 26 个完整父像的长度、SHA-256、Git blob 和 mode。候选原文共 379,297 B，父像原文共 249,496 B；均为 Neuron 的普通 Rust 源文件。集合关系恰为 15 个已有文件修改、22 个新增文件、11 个逐字不变上下文。37 个增量和 11 个上下文互斥，并完整覆盖 48 路径；11 件都存在完整父像，且与父像逐字相同。

`source_guard.prepare` 在真实执行时还必须核固定 HEAD、Codex 树、完整原 checkout、26 个父文件和 22 个原本不存在的新路径。此次审阅复核了这段代码与胶囊身份，未重建或运行该完整 checkout。静态树容量记录与运行时逐字守卫是两层证据，不互相替代。

胶囊不修改 Cargo manifest、feature、Cargo.lock、Bazel lock 或 HIA 注册。实际 fmt/fix 仅对 37 路径放宽内容身份，mode 仍固定；11 个上下文和其余原树继续逐字核对。原工程 fmt 命令没有被换成自写局部格式器。

## 实际格式化后的封存

`fmt_initial`、`scoped_fix`、`fmt_final` 后均从工作树重新读取全部 48 件内容，保留该阶段完整源码胶囊、逐文件前后身份、完整补丁与全树清单，同时保留原 26 父像。构建和测试发生在这些实际后像冻结之后；后续 source guard 使用更新后的完整实际清单。由此保管的最终源码不是执行前胶囊的拷贝。

格式化／fix 的语义仍须在实际结果出来后逐字审阅，成功门不会自动允许生产晋升。失败保管的范围是实际已产生的原流、CALLS、成功生成的源码快照、可用产品和原错误：前置准入或越界守卫失败时尚未生成的最终快照、ELF、JUnit 不得补造。本轮没有执行这些失败路径。

## 13 命令与 52 身份

完整协议保留原四版本核验及九阶段顺序：rustc、cargo、just、nextest 版本；初次 fmt；完整 locked/offline metadata；scoped fix；最终 fmt；fmt check；scoped Clippy；普通 Neuron library build；nextest listing；selected tests。

与已通过的 combined19 原协议相比，13 个命令的参数及限额逐项相同，只有 list/test 的精确 `-E` 集合由 25 扩为 52。两处 filter 完全相同。52 个身份唯一，由原 25 兼容用例和新增 27 结构用例组成；新 27 项在七份声明的 Rust 测试文件中各有唯一测试函数。原 25 的二元身份集合完整保留。

真实 nextest listing 必须发现同一 Neuron lib 的全部 52 项，禁止 selected ignored、重复或缺项；全 inventory、filtered、ignored 数量取实际 listing，不将 52 当成库总测试数。JUnit、PASS 行、summary、零重试和命令退出共同验收同一集合。模块实际可编译及真实发现仍由后续门证明。

## 唯一 symlink 与未变锁

固定完整树的元数据记录为 58,632 个文件：58,527 个 mode 100644、104 个 mode 100755、一个 mode 120000，无 gitlink。唯一链接是 `codex-rs/vendor/bubblewrap/LICENSE`，链接原文字节为七字节 `COPYING`，Git blob `d24842f3cdcf2e447f9a7a26fa387ad63f5c4b91`。

实际 `file_row` 使用 `lstat` 和 `readlink`，对链接原文计算身份；不读取被链接文件替代它。完整固定树逐项 mode/blob 核对限定了允许的链接，新增或改变链接不能通过。该实现、`fixed_tree` 和 `inventory` 都与 combined19 原函数逐字相同。本报告没有以静态容量记录代替未来实际文件读取，也没有声称新执行中已经确认全树。

## ELF、原监督与原始失败

独立逐函数比较确认 qualifier 原 31 个顶层函数中 28 个源码与 AST 逐字不变；仅 `capture_source_mutation`、`selected_listing`、`main` 为本范围、计数和报告修订。source guard 的 12 个函数中 11 个完全相同，仅 `prepare` 更新胶囊范围。launch 的唯一命名函数 `bind_command_path` 完全相同；其余启动差分为新身份、环境变量名和目录。原工具版本与全部资源限额保持相等。

原 `run`、`cleanup_original`、`exited_without_reap`、`signal_original_group`、`reap_only_after_observed_empty`、`group_snapshot` 均逐字不变。它们保留原 leader 身份和 WNOWAIT 观察，先确认原组清理再 wait，不在 reap 后以旧 PGID 发信号。外层仍要求 systemd 原退出、closed/empty、RESULT、无 FAILURE／CUSTODY_FAILURE 和完整 artifact 上传；并不把原框架复用当作本次实际进程清理已发生。

普通 library 构建记录与随后真正消费的测试 ELF 分开。真实 listing 给出的唯一 ELF 需在独立 target 下，完整长度、SHA 和文件身份在测试前绑定，预先完整 ZIP 归档、回读 CRC，然后在测试后再次核对同一产品与归档。不会用库 metadata 的后续合法变化替代实际测试 ELF 的不变性。

workflow 与协议的 qualification key 一致，固定基线一致；保留新 marker、首次 attempt、精确控制 commit 及完整 always-upload。没有额外 native/HIA/worker 命令，没有改变原 Linux cgroup、墙钟、磁盘、流或产品限额。未观察的 CPU/RSS 不应在后续结果中写成零或全后代成本。

## 独立机械核对原件

本次另写的 `review_control_sources_r0.py` 只解析文本、JSON、Python AST 和计算内容摘要，未加载候选模块。最终源码实际运行退出 0，完成 1,951 项源码／数据断言；这些包含 JSON 唯一键和身份比较，不是业务测试或数值断言。结果文件 `STATIC_REVIEW_RESULT_R0.json` 为 6,275 B，SHA-256 为 `b0f3f251658fdcde53e2cbcfb813e7088c4175db11b5f1ecf9e2f847671b0fc5`，Git blob 为 `686f791922d25bf895e502e6e7c83bef72920b97`。

审阅没有扩大到 48 源全部业务语义重证，也不赋予迁移安装、时钟发行、选择许可或可写 target 权限。首次真实结构门仍须保管原始成功或失败，按实际末态分别报告。
