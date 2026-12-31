# 固定源码审计：预算、轨迹与动态工具

固定提交：85f378d4738b655294ff3b31647a2817ba87232c。本批全文读取12个文件、65975字节、1925行。新增语义覆盖后为 **1355/3898**，剩余2543；全仓/最新main审计仍未完成。读取依赖文件不增加本固定清单的覆盖。

| 文件 | 审查结论 |
|---|---|
| codex-rs/core/src/compact_token_budget.rs | 全文读取token-budget compaction生命周期。该路径跳过模型/服务端summary并安装fresh context，仍执行pre/post hooks和ContextCompaction started/completed；pre或post stopped会TurnAborted。它不提供持久化神经状态/条件律的恢复证明。 |
| codex-rs/core/src/context/rollout_budget.rs | 全文读取共享rollout预算的developer fragment；仅格式化remaining_tokens文本和标记，不执行额度扣减或CPU/GPU计量。 |
| codex-rs/core/src/context/token_budget_context.rs | 全文读取context-window身份、guidance、remaining/reminder/fallback文本。身份含agent path和窗口UUID；diff snapshot只比较agent path，初始注入由外层控制。unknown remaining保持unknown。没有资源计量或条件充分统计量证明。 |
| codex-rs/core/src/memory_usage.rs | 全文读取memory usage遥测，仅对默认namespace的exec_command解析shell并识别memory读取类别；成功标记由调用者传入。它不统计进程RSS/显存，不是内存字节或成本oracle。 |
| codex-rs/core/src/rollout_budget.rs | 全文读取共享根session树的rollout token记账。OnceLock配置，优先采用有限非负服务端units，否则按采样/非缓存输入权重扣减；按thread/window追踪提醒，history插入后mark交付。本文件只有进程内Mutex状态，没有模型MAC、云费用或重启恢复实现；配置合法性和调用去重不在本文件证明。 |
| codex-rs/core/src/tools/handlers/get_context_remaining_spec.rs | 全文读取get_context_remaining工具schema；无输入附加字段，输出tokens_left允许integer/null。该字段描述当前context窗口余量，不是共享rollout余额或剩余真实算力。 |
| codex-rs/core/src/tools/handlers/get_context_remaining.rs | 全文读取handler，查询context_window_token_status.base_window_tokens_remaining；普通tool结果为fragment，code-mode结果为JSON且unknown为null。success不意味着额度充足或计量完整；未执行测试。 |
| codex-rs/core/src/tools/control_tool_analytics.rs | 全文读取control-tool RAII遥测，初态Interrupted，finish记录状态/结束时间，Drop提交事实，CodeMode关联cell id。时间来自Unix milliseconds；事实不是远端完成/释放、物理成本或严格单调计时证明。 |
| codex-rs/core/src/tools/tool_namespaces_info.rs | 全文读取模型可见tool namespace元数据，过滤Hidden并区分direct/deferred/code-mode和Harness/MCP来源；deferred要求可搜索及不可变spec/search_info。可见工具清单不是授权准入或执行收据。 |
| codex-rs/core/src/turn_metadata.rs | 全文读取turn metadata。外部MCP剔除harness工具清单及agent/parent/root字段，过滤extra；归属歧义隐藏root id，恢复部分turn关联。Git enrichment异步取HEAD/remote/dirty，取消时解除等待；不是固定工作树原子快照或神经代际身份。外置tests未读未跑。 |
| codex-rs/core/src/thread_rollout_truncation.rs | 全文读取rollout user/fork边界与回滚。区分真实user和trigger_turn通信；rollback按instruction边界删失；canonical turn拒绝synthetic id或已回滚/未终结目标；last-N fork suffix移除startup前缀。截断轨迹不能充当原条件信息全集或完整成本账本。外置tests未读未跑。 |
| codex-rs/core/src/tools/handlers/dynamic.rs | 全文读取dynamic tool入口/pending响应。锁下检查active turn和终结状态；oneshot取消失败，重复call_id覆盖仅warn，duration为本地Instant经过时间。success是动态响应内容，不提供远端exactly-once、费用或语义质量证明。 |

本批没有修改生产代码、运行Rust测试或重放科学任务。SOURCE_PACKET.original.json保存本批完整原文和逐文件身份，覆盖联接保留旧父摘要及缺失历史声明。完整NDU状态、随机物理成本、exactly-once执行和远端释放状态须从对应权威源取得；UI、上下文或遥测字段不能代替它们。
