# F49-01：初次提交阶段的线程清理责任

这是冻结的静态生产候选与三项普通回归源码，未运行 Rust、测试、H、科学任务或 ref 操作。公开 API、提示内容、trace、分叉与原错误分类保持。ROOT 须在隔离工作树执行原仓门禁，并生成实际 MODULE.bazel.lock，才能报告生产修复结果。

## 来源与实际消费者

原 lib.rs（Git bcd8fbb69ec5126ead8e663e95b9f2ce66e97da8，65–100 行）先取得 spawn_subagent 返回的 NewThread，再 await start_turn_if_idle；Err/NotSubmitted 没有把 child 交给调用者。ThreadManager（4991575aa14fce78eebb5eb5623e555ceac994da）2722–2750 已在 registry 持有强 Arc，2385–2428 的独立 startup owner 则通过 delivery acknowledgement 结束交付前未领取责任。丢弃局部 Arc 不等于停止线程。

实际消费者是 app-server/src/request_processors/turn_processor.rs 的 start_detached_review（9fd203f3d16b03e5c7edafbdb45b63dc741badc5，1387–1424）。它 await AgentRunner::start 并保留原 RPC 错误映射。其后 summary/listener 等等待属于另一窗口，不在此修复范围内；原 paginated history 限制与全部 owner/fence、权限、sandbox 不变。

来源固定 9b849ab60cb26677831b3fcac409317093e9585e。本轮 normal Git 对指定 main 快照 7e6060e2290d126527565933ba74a50836990ed0 的三件修改前像及根 AGENTS 全字核相等，两个新路径的完整目录结果证明缺席。normal compare 仅八个其他路径变化，没有本包文件；这不是全仓覆盖迁移。

## 生产变化与责任

私有 submit_initial_prompt 接收已经交付的 NewThread。在首个提交 await 前建立 InitialSubmissionOwner，持有 manager、thread_id、精确 child Arc 和原 Tokio Handle。public start 在同一 poll 中进入该阶段，中间无新增等待或公共测试 API。

| 分支 | 责任 |
| --- | --- |
| NewThread 尚未交付 | 原 ThreadManager startup owner，未修改。 |
| 已交付、首次提交未成功 | 私有 owner armed；Err、NotSubmitted、caller 取消都丢弃同一 owner。 |
| 首次提交 Started | 同步 disarm 后原样返回 AgentRun，无后续 await。 |
| armed owner Drop | 原 live runtime 上一个独立、有界清理任务；不被原 caller 取消。 |
| shutdown_and_wait 真正成功 | 再按原 remove_thread_if_matches 的 Arc 身份移除，不能删替代实例。 |
| 清理 Err/timeout | 不主动移除 registry，warn 含 thread_id 与错误/超时，保留 manager 中任何仍登记的 child。 |

新五秒预算覆盖 shutdown 加身份移除。它是 Tokio 合作式 deadline，需要 runtime 继续被调度，不是 OS 强制终止或硬实时证明。runtime 退出、同步阻塞、失败与超时不能标线程已停。没有后台自动重试、历史删除、全 manager 或 parent 清理。

session/mod.rs（5bdd0b54c0ac7c1ca98edbfaf901630df7528545）928–936 的 shutdown_and_wait 正常发送 Shutdown 并等待 session loop termination，已停止时接受原 InternalAgentDied。ThreadManager 1479–1498 在 write guard 下 Arc::ptr_eq 后移除。补丁严格保持这个先后次序。

## 三条回归的精确范围

1. **private production Err**：真实 manager fork 后正常关闭 child，将同一 NewThread 交给生产私有阶段；初次提交应实际返回原 InternalAgentDied。随后仅观察精确 child 从 registry 消失、parent Arc 保留。观察阶段没有 shutdown/remove 帮实现收尾。它不是 public start 从 fork 到 Err 的完整集成。
2. **public start 交付后取消**：原 ExtensionRegistryBuilder/TurnLifecycleContributor 的 on_turn_start/Notify 暂停首个 reply；确认进入 callback 后取消 caller，等待其取消完成，再释放 callback；仅观察 child.wait_until_terminated 和 registry 移除。parent 保持。这是一个明确取消点，不覆盖所有退出。
3. **public 成功交接**：同一 child 完成两个真实受控 SSE 回合，分别核提示与 manager 的同一 Arc。收到 TurnComplete 后等待已有 pending_normal_turn_finish_completion，再正常提交下一轮，避免把已发事件等同于收尾已结束。

原 agent_service.rs 70 行成功集成不改。静态预期完整 crate 共原一项加新三项；尚无实际 discovery 或通过计数。新测试沿用原 skip_if_no_network 宏，不修改环境、旧 skip、nextest retry/deadline。

## 构建接线

Cargo lib test false→true，doctest 保持 false；私有测试在 sibling initial_submission_tests.rs，通过显式 #[path] 接入。新独立 tests/agent_lifecycle_tests.rs 被 Cargo/Bazel 原自动发现纳入。

production Tokio rt/time；dev 明确 macros/rt-multi-thread/sync/time；production tracing 记录失败；dev codex-extension-api 使用既有合法 adapter。Cargo.lock 仅在 codex-agent-extension 增加两个已有依赖名 codex-extension-api、tracing，未变版本、checksum 或 registry。现有 Tokio 1.53.3、tracing 0.1.44。

原 BUILD.bazel 的 codex_rust_crate 自动 glob src/**/*.rs 与 tests/*.rs。defs.bzl（2192bc6d945bf42bf02393d4d196ab0817760226）331、348–404、557–566、648–667 支持 unit 与 integration；无需新 BUILD API。ROOT 仍必须从 repo root 运行原 just bazel-lock-update，包含实际 MODULE.bazel.lock；本静态包没有伪造该生成结果。

## 界限

成功 AgentRun 被调用者再次丢弃、app-server 交接后的其他等待、runtime teardown、失败清理重试不在保证中。Err/timeout 保留 registry 与日志是责任边界，不是关闭成功。没有数值模型、encoder/NDU/Hepta cell 集成或全仓正式覆盖增量。

T 的 F49-02 是独立包；本 agent 尚未完成其独立全文 peer，不预填通过。B50 旧 fixture 文档的子树查询建议由独立勘误补充，原件不改。完整源针、普通差分、回归与门禁分别在 TARGETS、PATCH、REGRESSION_CONTRACT、GATE。
