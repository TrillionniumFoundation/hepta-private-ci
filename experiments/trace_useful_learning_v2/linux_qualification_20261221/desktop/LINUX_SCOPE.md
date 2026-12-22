# Linux 组合门槛的固定范围

源树：ee850c3f8d29da5bac7260d9399b173acfb3f6f8。codex：0040786aab89b22d17cdd5331437fe5abdd838ad。全源 manifest：c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3。

本任务只运行 root 指定的 Linux 平台缺口和相关恢复/Circuit回归，不新增训练、评价样本或生产语义。源归档、13,585 项路径/Git type/mode/blob/SHA256均已独立核对，并从实际字节重建整个Git tree与codex子树。source是独立Git tree导出，不宣称具备原repository ancestry。

## 为什么必须是Linux真实路径

SequenceReaderRuntimeV1读取 /proc/self/exe 和 /proc/self/status。非Linux bootstrap 的 UnsupportedPlatform 拒绝与Linux成功路径是不同测试。当前源通过 sequence_reader_provider_v1_tests.rs 的 cfg(target_os = "linux") 包含 host_tests；后者包含 integration，再包含 async_host 与 cell_bridge::behavior。原函数名对应：

| 必须实际通过的函数 | 成功路径检查 |
| --- | --- |
| actual_executable_selection_is_stable_and_source_fingerprint_is_not_an_executable_claim | 错误executable选择拒绝不污染缓存；实际可执行镜像可重复bootstrap；source fingerprint不冒充executable identity |
| actual_loaded_artifact_and_executable_run_numerical_reader_and_recover_both_wals | 从真实文件冷加载选定head；两个实际数值输入产生Q24值10485760与5592405；执行后两WAL冷读回；重试不重复执行和写WAL |
| actual_host_executes_once_and_cold_readback_has_no_issuer_or_wal_write | 实际Unix issuer与host执行一次；重开后Recovered；不再次接触issuer、不写control/metrics/acquire |
| real_cell_inputs_change_numeric_output_and_commit_original_bound_receipts | 真实Cell准备/版本/输入参与绑定；两个输入产生不同原生输出；提交原receipt，重开完整返回且不重复dispatch/采clock |

完整Rust前缀以实际Nextest日志为准。测试源码自身明确authority/source/reservation是fixture，不是部署授权。bridge里的logical clock取样是测试输入；它验证边界传递，不能冒称真实生产资源或效用评估。

## 正常入口与依赖

使用原AGENTS、justfile、scripts/run-nextest.py、Nextest local配置和 Rust1.96.0。所有测试由 just test 调用。请求test-threads=2，但nocapture按Nextest契约实际可能串行；日志记录真实行为，不把参数当成已生效并发。

CLI阶段用 cargo build -p codex-cli --bin codex --locked --offline 构建真实Codex CLI，绑定其完整SHA和同源身份。physical Agentd/App Server测试使用该CLI，不能把Rust test harness改名当CLI。target与短TMPDIR独立，生产源码和旧26文件资格包不修改。

初始离线缓存查到1305个lock registry package中的1220份crate归档，其完整SHA都与lock checksum一致，6个Git package的指定revision对象存在。缺少的85个归档中包括平台专用依赖；不据此谎称所有依赖已可用，Linux实际build的结果决定目标是否满足。缺依赖时只允许核对同一locked内容、记录补充与新attempt，不能修改Cargo.lock。

## 历史与本次运行的失败保持

四个旧R2 job重新读取的权威状态均为cancelled/-15、timed_out=false；取消原因仍未知。原封存归档也已原字复制并核SHA。不得算成Linux通过，也不无限重复服务取消。

本次最初/var/tmp文本创建失败，随后该不存在目录的scp明确exit255；改用账户home独立目录后传输exit0。首次source verifier额外假设文件POSIX权限必须0644/0755，实际Git archive输出0664/0775，因此在.bazelignore停止。第二版按manifest的真实Git tracked mode检查，同时报告实际POSIX位；不改源字节、不改权限、不删失败，13,585项及重建tree全部相符。一次H process_start响应超时后只用原idempotency key重查；没有更换key重复未知工作。随后的已确认verification job exit0。

这些是传输/准备记录，不是Rust成功或失败的替代。每一阶段的真实command、PID、退出码、完整log和SHA分别保存在logs；只有全部声明目标实际通过才形成该范围的Linux资格。
