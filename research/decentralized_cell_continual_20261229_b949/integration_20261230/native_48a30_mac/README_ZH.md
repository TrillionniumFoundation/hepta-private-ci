# 48a30 固定源码的原生验证

源码 `48a30b21984ffb0c208b89749f92adc2edae8bb6`，tree `703ff2d9615acd92d466c1577ea2c8779289a274`。完整原始 Cargo workspace manifest、Cargo.lock 和 justfile。Mac 共享 Cargo target、Rust 1.96.0、CARGO_BUILD_JOBS=2；恢复保留 canonical MODULES.json，source 原始对象与字节核对记录见 SOURCE.json。前一 e992 的失败日志保留在独立目录。

| 阶段 | 实际结果 | 证据 |
| --- | --- | --- |
| Neuron 全 crate | 418/418，7 binaries，0 skipped，exit 0 | 01-neuron.json / log |
| CellHead 四集成 + terminal_cell_owner | 14 执行，13 pass，1 fail，另1 ignored，exit 100 | 02-owner-publication.json / log |
| Agentd 当前消费 lib 组 | 编译 exit 101，未进入测试 | 03-current-use.json / log |

## 已实测的有限路径

Neuron 的两项完整回执新增回归均通过：相同payload而不同request替换不能借用旧receipt；proposal、bundle、dataset、credit、mask、generation、payload、changed parameters及三类cost字段的单独变异不能匹配原保留候选。全套还包含固定锚点campaign、撤回、版本化codec与轨迹统计。

四个 CellHead target 共12项全部通过：cell_head_publication 5项、cell_head_update_publication 1项、cell_head_trajectory_publication 2项、cell_head_campaign_publication 4项。它们运行真实owner发布、持久收据、CURRENT重开、文件冷载、实际数值预测与来源撤回；不表示真实用户授权或独立任务收益已经接入普通CLI/MCP。

## 保留失败与待完成项

旧terminal owner的real_owner_decision_outcome_freeze_fit_registry_reload_and_withdrawal通过。clean_agent_recall_replay_training_load_and_source_withdrawal在macOS临时目录经过符号链接时失败，两个nextest尝试均被真实CognitiveStore规范路径检查拒绝。既有durable_owner_history_and_concurrent_training_profile标记ignored，未运行，不能计为通过。仅fixture的canonicalize修复已另推802f148，不改变production guard，尚待新source测试。

单独运行第三阶段，是为了继续检查尚未触及的lib编译。真实诊断为shared_terminal_source_expiry_test_support.rs对私有append_decision调用，以及TrainBound.dataset缺Box；日志完整保留。native_capture、source_expiry、pen_tests、publication_admission_tests和既有Native current-use回归均不能在此source记为通过。此组待fixture编译修复后重新运行。

既有bound_training_binds_full_relation_and_retains_ack_after_relation_expiry注册在decision_replay_binding集成target，不在terminal_cell_owner。本轮尚未运行，后继队列须用实际target补齐。

原队列作业1a2c82f15ab-49c7-25ef4；单独lib作业1a2c831eba7-49c7-25fa3。所有完整命令、UTC时间、elapsed、nextest汇总、退出码均在对应JSON。下载、构建和测试时长不构成训练收益。此目录不声称替代BP、通用foundation model、用户增长下自发组织或生产奖励闭环已经实现。
