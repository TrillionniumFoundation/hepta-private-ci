# 唯一新宿主配置的准备

`prepare_host.py` 本阶段只经 AST 语法检查和公开包逐成员 SHA 校验，尚未执行。公开包只含原 10 个 Python 文件；其 mapping canonical SHA 为 95d4776f7e0a4f32a6f48cd457d927dc5cebeabe8133f778f4d7d7a76347a9a5。72921944…028f2b 是旧完整 identity SHA，包含旧宿主 runtime，不能作为 mapping SHA。首个准备断言的这个名称混淆保留在 SOURCE-PACKAGE-FIRST-FAILURE.json，未创建包、未启动 worker。

根端先冻结 Rust 源并完成所需编译，再在原宿主使用已知 Python，以 `-I -B -S prepare_host.py --archive public-ten-files.tar.gz --output <一个不存在的绝对目录>` 准备唯一配置。程序只提取严格成员集、读取当前 CPython 与17个标准库身份、写完整 CONFIG/IDENTITY，不运行任何 learner 或工具。该 runtime 是新明确 epoch，不回填旧成果。

将输出中的 rust_config_environment 设为 HEPTA_TOOL_STATE_NATIVE_CONFIG，rust_realm_environment 设为 HEPTA_TOOL_STATE_NATIVE_REALM。根代理调用 `just test -p codex-hepta-agentd`，仅选择 actual_tool_state_updates_publishes_cold_restores_and_refuses_withdrawal 并显式启用 ignored 机制门。正常测试默认不执行它。

运行目录 create-only；准备失败、实际执行失败或UNKNOWN均保留完整原目录，不把同目录重新当genesis。根端保存原 just test 返回、原核验源码 manifest 与完整运行目录；外部包/配置本身不能证明编译了哪个 Rust 快照。最终 just fmt 由根统一执行，不改另一条正在运行的1439软件流程树。
