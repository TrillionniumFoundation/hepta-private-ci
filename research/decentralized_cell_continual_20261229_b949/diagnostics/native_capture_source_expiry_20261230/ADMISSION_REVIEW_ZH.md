# Campaign 轨迹入账与现有 owner 接口审查

审查源码基线：`4ac2d09906ff2420afc82dfc72af1489fba6ba70`。本文件记录接口边界，不是运行过的新模型质量实验，也不授予来源、模型采用或奖励权限。

## 三类数值合并

| 情形 | 最小序列 | 定性 |
|---|---|---|
| 同 campaign 的历史合法观察 | C0 构造 S_old；C1 = revise(C0, +另一 occurrence)；C2 = revise(C1, +partition(S_old)) | 固定 encoder、schema、normalization、targets、原 prior/λ 相同时允许。保留 S_old 原观察代际和 provenance。 |
| 不同 campaign、同契约且许可迁移 | 用相同 anchor/contract 建 A、B；在 A 观察；将原 batch 的统计加入 B | 数值兼容不等于权限相同；宿主确认目标 consumer/scope 许可后可迁移，原 A 来源不能改名。 |
| 没有来源授权的任意统计 | from_rows(合法 contract, 范围合法 rows) → partition(任意非零 source_binding_digest) → revise | 低层 API 只验证数值结构、契约与预算。非零 digest 不是授权票据，真实采用入口必须拒绝未获授权的来源。 |

`anchor_declaration.source_head_digest` 和 contract.generation 始终对应原 anchor；当前 head/generation 另行绑定。禁止为通过旧单步接口而重新标记原契约。

## 已有 owner 能力

- `hepta-memory/src/shared_experience.rs`：`CognitiveStore::{read_shared_experience,revalidate_shared_experience}` 在原 Memory owner 中检查当前 policy/source revision、Active/Verified、Replay purpose、parameter scope、artifact consumer、consumer workspace、撤回与时效。`SharedExperienceUseV1` 字段私有；clone 不延长许可。`revalidate_time_window` 仅重查已知时间窗，不能发现新的撤回。
- `hepta-learning-ledger/src/production.rs`：`LedgerWriter::freeze_dataset` 经原 Evaluator 证据产生冻结回执；`read_dataset_records/revalidate_dataset_snapshot` 从唯一 ledger 解析仍 active、未纠正/撤回的原记录。
- `hepta-agentd/src/shared_terminal_source_binding.rs`：`verify_decision_replay_bindings_v1` 检查每条 authenticated Decision 与 Replay source 的完整原 Generator 关系。需保留原签名供后续重验，不能只保存汇总 digest。
- `AgentdSharedReplayHostV1::train_bound` 已组合以上检查，当前输出窄 tabular candidate。
- `PreparedCrossOwnerTerminalReuseV1::with_current_admission` 保留 A 的训练证据、独立 B grant、评价/选择与当前 owner 检查；当前作用域是已发布 tabular 制品的 reuse，不是任意原始轨迹迁移票据。
- `NativeTerminalCaptureAcknowledgementV1` 是可审计捕获 ACK，其既有文档明确不是 training permission 或 FinalUse。

## 最小 campaign 宿主桥

在既有 Agentd/worker host 组合层，从当前 Replay source、owner-read dataset、原签名关系和绑定的实际 capture/projection 构造不透明 prepared partition。内部生成实际 TrajectoryHeadBatch，再生成统计分区；保留完整来源回执、签名和 batch。

采用时重验当前来源许可、固定契约和目标 scope，再对实际 CURRENT campaign 做 CAS。不要求历史合法样本的 feature generation 等于本轮 head。Native ACK 尚不绑定本次完整 trajectory source_record_digest/feature projection；MCP wire 解析也不构成源许可。这个精确关系需要实际宿主绑定，不能从任意统计反推。

去重覆盖当前保留的 occurrence 集合；撤回后再加入需要新许可。奖励唯一性属于 lifetime ledger，不能靠 campaign/batch digest 替代。

## 本次修复：等 writer 锁期间到期

原 `commit_native_terminal` 在 Memory read 后等待 writer；取得锁后的真实毫秒时钟用于 Observer 验证和 append，但未检查 Replay source 已知时间窗。短时许可可在等待期间到期。

修复在原 writer 边界内，使用同一次重新采样的 `now`：
1. 转换为 Unix 秒；
2. 调用 `SharedExperienceUseV1::revalidate_time_window`；
3. 使用该 `now` 验证 Observer 证据并 append。

生产入口固定调用真实时钟，没有新 wire 时间参数。改动不声称跨 Memory/ledger 的全局锁。真正 append 后发生撤回，仍保留原 `LedgerAcknowledged`，不重试或创建第二条 Outcome。

新增回归使用真实 Memory、生命周期与 durable ledger 夹具，以及受控 writer 锁/时钟推进，不等待实际许可自然到期：
- 等锁后恰到 expiry：来源拒绝，原 ledger 全量记录不变；
- expiry 前一毫秒：合法 append 一次；
- 实际 append 后撤回：后置检查拒绝当前使用，但保留精确 ACK，ledger 不追加。

现有 actor、wire、原签名、准备后撤回与丢回复历史恢复回归保留。Rust 原生执行由统一 Mac 队列负责；本源码提交时尚未执行，不能视为通过记录。
