# cli.rs：完整 1–318 行复核

固定来源为 85f378d4738b655294ff3b31647a2817ba87232c 的 codex-rs/exec/src/cli.rs，Git blob 7e2f35e2af406bbe1debd8253ebeb1e41b320d9c，9810 B。

1. Cli 定义 exec 参数，Command 定义 Resume/Fork/Review；ExecSharedCliOptions 的 Args 实现调用 mark_exec_global_args，只把 model、dangerously_bypass_approvals_and_sandbox、bypass_hook_trust 标为 global。Deref/FromArgMatches 实现转接 SharedCliOptions。ResumeArgsRaw→ResumeArgs 在 last 且无显式 prompt 时把 session_id positional 改作 prompt。[1–158、181–270]
2. --output-last-message/-o 是 PathBuf 输出目标，--json 选择 JSONL 呈现，--output-schema 是响应形状文件路径。[47–79] ForkArgs 和 ResumeArgsRaw 接受图片路径；ReviewArgs 的 clap conflicts_with_all/requires 定义互斥和依赖。[160–211、272–305] 本文件没有 parse_conflicting_args_error 函数，也没有完成脚本分支。
3. -o 字段由 lib.rs 的 run_main 解构、经 ExecRunArgs 传入 run_exec_session，随后选择两种 processor。[lib.rs 246–281、562–582、660–688] CLI 没有在这里验证目标可写；两种 processor 最终调用 event_processor.rs 的 std::fs::write 路径，而旧 helper 只打印该错误。[human 376–381；JSONL 619–625；event_processor 31–48] 这是 P1-EXEC-OUTPUT-IO 的源码调用依据，不是已执行的失败结果。
4. 本文件只定义输入和解析转接，不能证明 LocalImage 已进入 NDU/HCSN encoder；真实输入转交必须另看 run_exec_session 的 UserInput 构造与 TurnStart。[lib.rs 716–799、970–1000] 本轮完整复读 1–318，外置 cli_tests.rs 的声明在 316–318；未运行其测试，不把它计入这一个文件的全文信用。

更正：撤回旧笔记中的 parse_conflicting_args_error 名称，采用上述真实符号。当前版本适用性仍以原 CURRENT_IDENTITY.json 的四消费文件闭合为限；本轮不因重读增加 canonical 数。
