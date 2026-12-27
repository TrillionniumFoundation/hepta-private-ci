# 同一份 RunStart 绑定本次决策和选后评估

本轮修复普通任务接入的一段。保留宿主、七个输入所有者与原有评价边界。核实过的源码在 [Agentd](../../codex-rs/hepta-agentd/src) 和[清单](committed_run.json)中。新增一项宿主安装入口和一种运行级资源类型，原有 provider 入口继续可用。没有更改远端协议、生产默认设置、授权或签署策略。

## 已接通的路径

1. 使用 AgentdConfig 的 with_committed_intelligence_v1 同时提供运行器和宿主工厂。参数是本机函数、类型和句柄，外来 ObjectiveStart 数据不能设置它们。重复安装或与原提供方混装将返回错误。启动时不打开具体运行。
2. 既有入口取得持久化 RunStart 对应的主体及记录，调用工厂一次，返回 AgentdCommittedRunV1。包含请求、七所有者输入、Cell 阶段以及选后评价端。若工厂失败，本次调用直接失败。原有 provider 的构造、延迟取得各阶段与兼容模式均保留。
3. [运行资源](../../codex-rs/hepta-agentd/src/intelligence_run_binding.rs)随这次调用按值移动。移除输入中的预制评价，不接受同时提供另一决策来源。校验请求与持久记录的运行、目标、代次、权限和栅栏。执行前对每个成员检查所属 Agent、运行和主体范围。选后评价端取得实际选中候选及编译上下文的绑定。上层仍需验证时效、来源、证明和准入。
4. 两个交错运行在同一工厂上各自取得资源，在都已完成构造而尚未准备时再次请求。测试工厂已交出两份独占资源，重复请求都失败。随后分别走原选择和另一项选择。两次调用各自只产生与实际选择匹配的一次评价，预先提供的签名不能替换被选动作的评价。外部作用范围不相符的用例在执行和评分前退出。

**保证的边界。** 对本次构造返回的两个资源，不存在按“上一次 build”回查的共享槽。Rust 所有权保证这两个值传递给本次准备。宿主仍可能在内部共享状态或错误地派发资源。工厂每次准备尝试调用一次，跨重试、崩溃和再次打开的唯一性仍由持久化所有者负责。这个接口不证明评价者在组织上独立。生产组合仍需可信所有者提供数据及签署、计费、取消、恢复与时限约束。

## 工程证据

[日志测试](../../codex-rs/hepta-agentd/src/intelligence_run_journal_tests.rs)使用实际目标编译及发布函数，写入新日志，关闭句柄，按确认锚点重新打开，比较快照、语义字节和目标函数身份。[运行测试](../../codex-rs/hepta-agentd/src/intelligence_host_path_tests.rs)走相同的准备函数。当前时刻来自测试中的 SQLite UTC。两个持久记录、Cell、签署和评价使用受控夹具。这里的重开发生在同一测试进程。未声称已验证生产 AuthBus、已写外部效果、实际训练或独立任务 B。

|源码及范围|实测|边界|
|---|---|---|
|c04c5526 重建 G|Bellman 67 通过，Agentd 427 通过，13 跳过|旧版 CLI。两包各自的套件名与用例名集合均和 D 相等|
|新宿主定向开发|15、16 项通过|两个不同开发状态，每次另有 339 项被过滤或跳过|
|a3fa6021 整包 B|Agentd 432 通过，13 跳过|本树重新构建 CLI。JUnit 有 432 项，失败与错误均为零|

旧版复核接续[此前重建](ARTIFACT_CREDIT.md)。E 因缺少 just-shell.py 未执行，补齐脚本后 F 的 Bellman 通过，Agentd 缺少 docs/modules/MODULES.json。由原 Git 索引恢复依赖后 G 的运行前后均再次核对，并未更改信用算法。此次没有将两次运行合并计数。

整包 B 与 G 按套件及用例名比较，原 427 项全部在场，新增 5 项，分别覆盖不在启动时构造、拒绝混装、工厂失败、两个重开运行交错、作用范围错误。此次还核对了全部 10601 个 Rust 子树路径与 10472 个不同文件对象。构建 CLI 用时 1014.92 秒，整包命令用时 1312.36 秒，编译后执行 32.331 秒。整包日志含 103 条 warning 标记。初次格式检查的独立副本缺少 HEAD，改用有明确父树的检查副本执行 just fix 和 just fmt。只取十个目标文件，另一个无关的格式差异没有带入。未运行整个工作空间。

## 复核和下一道门

使用[核对脚本](committed_run_check.py)和同目录清单。REV 必须为加入该清单的提交。可选的 --logs 和 --cli 用来检查原机留存文件。使用与[上次](ARTIFACT_CREDIT.md)相同的 signedcheck 配置，离线依赖需预先可用。把 HEPTA_COGNITIVE_TEST_CODEX_EXE 设置为本次构建出的 codex 绝对路径。

~~~bash
REV=$(git log -1 --diff-filter=A --format=%H -- committed_run.json)
python3 -B -S committed_run_check.py "$REV"
cd ../../codex-rs
cargo build --profile signedcheck --locked --offline -p codex-cli --bin codex
just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
~~~

下一道门是让普通宿主把实际终态与[对象级信用](ARTIFACT_CREDIT.md)送入[有独立阶段的学习路径](PANEL_HOST.md)，保留正确保持与连续采用，验证任务 C 和独立进程恢复的版本。另需验证[32 文件准入合成](ADMISSION_MERGE.md)与本分支的差异。仅有本次测试不能证明整条链路或递归改进。
