# 在同一棵 Agentd 树中接通已发布目标和持久 Cell

这次将[独立准入组合](ADMISSION_RUN.md)的必要改动接到已包含[持久工厂](COMMITTED_RUN.md)、[运行就绪](READINESS.md)、信用、终端队列和多状态路径的研究树。工作以已有研究树为基准逐文件合并，未将独立候选整体替换进去。32 个 Rust 路径，其中 15 个修改、17 个新增。文件名与逐个 SHA-256 见[运行清单](bridge_run.json)。

## 执行结果

在 ROG 用离线锁文件构建同一版本命令行程序，并用该程序运行完整 codex-hepta-agentd 包。编译前候选 e7520c07，实际构建及运行的 codex-rs 树为 30a0ec10d201634eb47106f21740aaf4423bddd8。10620 个跟踪路径逐一验证 Git blob 内容。命令行与测试运行前后的索引一致。

|比较对象|该版通过数|本次仍通过|丢失|
|---|---:|---:|---:|
|持久工厂|432|432|0|
|运行就绪|433|433|0|
|独立准入|347|347|0|
|以上名称去重|457|457|0|

**本次 458 个通过，13 个跳过，JUnit 零失败、零错误。** 新的一项检查过期的持久运行必须在占用所有者前失败。用例名称取二进制目标和用例全名两列一起比较。名称一致本身不能证明所有断言都相同。原始独立组合没有覆盖到的 110 个持久工厂测试目前均在通过集合中。

最初的 b5b4aa52 未通过 cargo check。合成后错误分类遗漏 MissingCellPolicy 与 CellRunBindingMismatch 两个分支，现已显式保留无可转交回执的结果。修复后包含测试的检查成功。命令行构建约 1118.77 秒，包检查含构建约 1375 秒，nextest 本身报告 35.836 秒。日志仍有警告。另在相同来源副本执行包级 just fix 和 just fmt，二者返回成功，只有范围外 compaction_checkpoint_host.rs 有改动，未带入。这里不声称整仓 CI 通过。

## 接线与仍需补齐的部分

- 由已认证的 ObjectiveStart 获取已发布目标和同一 Prompt 所有者，检查记录、当前注册和返回的目标输入。旧提供方继续可以从身份和运行记录生成输入，也可覆盖 build_published 接受目标材料。
- 将同步构建、打开执行与评价端口和后续准备放在同一受限工作预算下。原始有效期、请求预算和持久期限只能缩短可用时间。调用者退出后仍在执行的工作继续持有许可。最终准入在取得运行锁后再次检验期限。
- 保留原持久工厂、Sparse、MEM 与两状态路径。检查所有成员范围后，将已检查的范围和实际阶段一同转交。既有持久工厂不能混用外部策略，预先附带的评价不会替代选中动作的独立端口。
- 这一版持久工厂仍要通过身份和运行记录自行取得正确的已发布材料。已签名控制、Cell 运行、策略资格、决策持久化各自有测试。它们仍须在同一次普通任务连贯执行，并继续到训练或保持、独立评价、后续使用及冷恢复。

## 复核边界

下列 COMMIT 是本文件与对应 32 个 Rust 文件首次一起提交的完整 ID。校验程序从 Git 树、三份前序清单和本次清单检查路径、内容及通过集计数。若具备原始 LOGS 与 CLI，再提供 --logs 和 --cli 复核原始输出、JUnit 和全部用例名。日志含本地路径，仅保留在执行主机。不得用清单复算代替重跑。

~~~bash
python3 -B bridge_run_check.py "$COMMIT"
cd ../../codex-rs
cargo check -p codex-hepta-agentd --locked --offline --tests
cargo build --profile signedcheck --locked --offline -p codex-cli --bin codex
HEPTA_COGNITIVE_TEST_CODEX_EXE="${CARGO_TARGET_DIR:-$PWD/target}/signedcheck/codex" just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
~~~
