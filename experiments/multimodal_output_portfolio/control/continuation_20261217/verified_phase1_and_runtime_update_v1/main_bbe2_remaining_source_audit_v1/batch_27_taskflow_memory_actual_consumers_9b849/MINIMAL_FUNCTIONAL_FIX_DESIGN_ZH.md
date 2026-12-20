# Batch27 最小普通功能修复设计（未应用、未运行）

基准：9b849ab60cb26677831b3fcac409317093e9585e。三处原件的完整身份见 FINDINGS.json 和 SOURCE_IDENTITIES.json。只设计正常恢复和兼容性修复，不构造故障复现、不调用 provider、不放宽资格或租约边界。

## F27-01：让 generation 比较使用同一表示

位置：codex-rs/hepta-automation/src/automation_taskflow.rs 131–142 行。

唯一语义变化：原条件 lease.lease_generation > stored_generation 改为 current_fence.generation > stored_generation。current_fence 已在 81 行按 850–875 行的既有 checked 编码生成；不用添加另一套转换、不改变 stride 或 attempt 范围。保留 expired Running 条件和随后 claim_taskflow_run 的全部权威检查。

正常回归应通过已有 store/scheduler APIs 建立普通 occurrence。分别覆盖下一 owner generation 和同一 owner generation 内新的 lease token/attempt，在正常关闭与重新打开后检查新编码 fence 的合法接管。固定 occurrence/client message 身份，检查旧 fence、仍有效 foreign lease、Indeterminate 以及尚未结清 provider evidence 仍拒绝。测试不需要真正 provider 联系或异常网络。

边界：只有源码能确认表示不一致；这里没有证明哪个现场任务走到该分支，也不把 metadata generation 变化等同于模型权重更新。

## F27-02：统一使用有效 effect observation

位置：codex-rs/hepta-automation/src/taskflow.rs 1037–1046 行。

在原 a LEFT JOIN o 后增加与 getter 相同的 r 连接，键固定为 owner_agent_id、run_id、step_id、attempt 四项。保持原选择含义：有效 observation 为空，或有效 observation 不是 proven_absent，就计入 unresolved。有效 observation 采用 COALESCE(r.observation, o.observation)。不覆盖旧 o，不把查询结果作为新的 authority，不修改原 schema、状态、阈值或未知状态定义。

必须保留：完整历史验证；Indeterminate run 本身不可直接 claim；有 effect attempts 时必须先 durable requeue 为 Queued；严格新 generation 与不倒退 epoch；原 owner/fence、cancel 和当前 lease 检查。修复是让已有合法恢复事实被后续消费者一致读取。

正常回归需求：原始 Indeterminate 和后来的注册 owner ProvenAbsent 两条事实并存；旧 step 被结清为 Cancelled、run 经现有恢复函数成为 Queued；冷重开后有效 getter 与 claim blocker 使用相同事实。没有后续 reconciliation 时仍不允许接管。其他终态事实不能被视为 absence。可重复读取/幂等恢复必须保留原事实且不产生 provider 新调用。

## F27-03：qualification replay 与 base writer 的状态语言一致

位置：codex-rs/hepta-automation/src/taskflow_kernel.rs 412–442 行。

只在 RequeueProvenAbsent 和 CancelProvenAbsent 的允许前置状态中加入 Indeterminate，并将错误文本同步为三种状态。基础 taskflow.rs 1490–1526 已有这两种正常证明约束转换；不修改基础 writer，也不为 qualification reader 添加写权限或 callback。

正常回归需求：由现有合法 writer 产生两种完整历史，关闭重开后可选 replay 得到同一最终 projection；未结清 Indeterminate 继续 blocked，保持无 frontier 执行权限；所有其它终态/历史/fence/payload 检查保持。

## 整合与验证要求

三处应分别列清原字节与候选字节，不改本批冻结源，不复用已有失败为“通过”。ROOT 应在隔离工作副本按适用 AGENTS 进行 just fmt、适用 Clippy 和 just test；本设计不提供直接 cargo test 替代门，也不跳过用例、延长期限或放宽重试。没有 Cargo 依赖变化预期；若实际实现引入依赖变化，需遵守仓库 just bazel-lock-update/MODULE.bazel.lock 规则。

可选 replay 的 feature 选择要从当前 Cargo/AGENTS 正常核定，本批不猜测原命令。默认 build 与 qualification build 分开报告；仅资格构建通过不意味着新增生产执行能力。

## 未纳入本补丁的事项

Q27-01 TaskId serde/parse 一致性保留独立调查；完整 schema/caller 未核完前不扩展三处变更。FastMemory、HNMF、encoder、NDU 数学或实验结果均不由这些控制面修复改变。本批没有源代码应用或测试执行。
