# Agentd 双候选合并和资格检查

本分支基于 #8823 的修复线和 #8835 的实际终端路径。合并点 b19c463，源代码修正 c1bb1da，随后并入 #8823 到 4f1bcfc 和主线到 6f9c1d5，合并结果为 0956068。后两步只涉及研究资料、相关工具和主线文件尺寸清单。2026-12-29 UTC 复查，两条候选的上述提交均可从本分支到达，主线落后数为零。本分支在该点未返回 GitHub 检查记录。上游 PR 与本分支不同，不能从本页推出上游 CI 已通过。

## 行为和兼容性

- 持久恢复保留已有确认记录。来源被撤回后，不能借恢复入口再次学习、发布新的操作或继续使用旧模型。配套测试覆盖冷启动、重复提交、状态恢复、来源失效、超时与不同所有者之间的提交。
- 同进程可在装配前取得 PlasticitySubmissionV1。它只绑定一次，使用 AgentdState 的弱引用，参数和拓扑提案仍经现有受限队列及所有者检查。装配前、原代结束后必须拒绝，重启不能把旧句柄迁移给新代。没有增加远程提交接口或授予安装、晋升和结算权限。
- 策略选择保留已验证的版本信息，减少可选状态和运行中断言。上下文读取、终端控制和提交参数按共同生命周期分组。共享测试辅助代码在测试入口明确引入，避免不同编译目标重复声明或遗漏。没有通过修改警告级别、计时上限或重试策略达成通过。
- **Rust 源代码兼容性有变化。** 提案入口将 verifier、writer、anchor_store 合并到 ParameterCommitV1。Ready、Indeterminate 以及两个直觉服务错误中的收据改为 Box。外部构造或模式匹配可能需要调整。没有为这组改动新增网络字段。没有对所有下游包和平台完成兼容测试。

## 观察到的结果

[测试报告和日志摘要](runs.json)记录了编译时文件树、格式化后的树、各组输出和两次显式启用的本地历史测试。未上传原始用户路径或日志。Linux x86-64，Rust 1.96.0，四个构建任务，测试串行，零重试。六包对所有本地目标执行 Clippy，默认及 direct-pair-memory-host 两次均以警告为错误通过。no-deps 仅约束指定包，外部依赖仍有警告。

|范围|通过|跳过|
|---|---:|---:|
|终端捕获、恢复、期限、策略及 Cell 所有者|12|1|
|Agentd 库|333|0|
|直接配对的评估库|179|1|
|Neuron、推断核心、控制平面及推断宿主库|922|3|
|以上合计|1446|5|

主要测试用内存文件系统存放临时文件和套接字。上一次实盘压力较高时出现终端测试超时，不能把内存结果解释成实盘尾延迟达标。额外的旧学习写入配置最初报告一个未使用的条件导入。移除该导入后，此配置的严格检查及 335 项库测试通过。这批与主测试大量重叠，不相加。按仓库流程执行限定包的 just fix、just fmt 及格式检查。最终格式化改动涉及 11 个文件，已检查差异。没有把格式化后的树记为又一次实测。

## 实盘补充

五个跳过项中的两项在 ext4 临时目录单独启用并通过。另三项分别要求原始 E64 专用样本、固定的 96 次比较协议及父进程控制的子程序，本次没有当作独立测试通过。

- 单个推断写入者从 32、256、1024 条记录完整恢复，恢复时间分别为 537、1577、15151 微秒。1024 档占用 241641 字节。该接口没有实现压缩或同一日志并发写入。
- 单个本地终端所有者生成 1024 条记录用时 22168 毫秒。四个线程在不同本地目录各建 256 条，用时 10070 毫秒。四路的决策和结果配对写入 p95 为 209711 至 217126 微秒。所有线程都完成冻结、拟合、注册、重新载入和历史恢复。结果只有一次观察，机器同时有其他工作。日志划分和单表记录数不同，不能据此宣称线性扩展，也不能视为独立经营者或真实付费用户。

## 复算要点

在 codex-rs 目录中运行。使用本机已准备的构建依赖和与 runs.json 一致的认知测试可执行文件。主要测试选择内存临时目录，最后两个命令切换到 ext4。更换主机时摘要、时间和资源开销可能变化。

~~~bash
export NEXTEST_TEST_THREADS=1 CARGO_BUILD_JOBS=4 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_INCREMENTAL=0
export HEPTA_COGNITIVE_TEST_CODEX_EXE="$COGNITIVE_TEST_EXE"
export TMPDIR="$(mktemp -d /dev/shm/h.XXXXXX)" HEPTA_TEST_SOCKET_TMPDIR=/dev/shm
export TEMP="$TMPDIR" TMP="$TMPDIR"
core=(-p codex-hepta-neuron -p codex-hepta-control-plane -p codex-hepta-infer-core -p codex-hepta-infer-worker-host)
six=("${core[@]}" -p codex-hepta-agentd -p codex-hepta-intelligence-eval)
pair=codex-hepta-intelligence-eval/direct-pair-memory-host
legacy=codex-hepta-agentd/qualification-legacy-learning-write
cargo clippy --locked --offline "${six[@]}" --all-targets --no-deps --keep-going -- -D warnings
cargo clippy --locked --offline "${six[@]}" --all-targets --no-deps --keep-going --features "$pair" -- -D warnings
cargo clippy --locked --offline -p codex-hepta-agentd --all-targets --no-deps --features "$legacy" -- -D warnings
just test --locked --offline -p codex-hepta-agentd --test native_terminal_capture_durable_driver --test native_terminal_capture_durable_history --test native_terminal_capture_driver --test native_terminal_capture_canonical --test native_terminal_policy_adoption --test canonical_provider_deadline --test terminal_cell_owner --retries 0
just test --locked --offline -p codex-hepta-agentd --lib --retries 0
just test --locked --offline -p codex-hepta-intelligence-eval --features "$pair" --lib --retries 0
just test --locked --offline "${core[@]}" --lib --retries 0
just test --locked --offline -p codex-hepta-agentd --features "$legacy" --lib --retries 0
export TMPDIR="$(mktemp -d /var/tmp/h.XXXXXX)"
export TEMP="$TMPDIR" TMP="$TMPDIR"
just test --locked --offline -p codex-hepta-infer-core --lib -E 'test(bounded_single_writer_history_emits_append_update_recovery_memory_and_disk_curve)' --run-ignored only --success-output immediate --retries 0
just test --locked --offline -p codex-hepta-agentd --test terminal_cell_owner -E 'test(durable_owner_history_and_concurrent_training_profile)' --run-ignored only --success-output immediate --retries 0
~~~
