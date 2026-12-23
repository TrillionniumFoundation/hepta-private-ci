# Source-set update 独立只读复核（2026-12-04）

## 审查对象与结论

审查工作树：`/tmp/hepta-work-53623e2a`，基础 HEAD `a1352cde8d589eb43401fc7e1f815d409b46e24d`，含尚未提交的 source-set update diff。未修改该工作树；未重复运行正在由开发 agent 执行的 Rust suite。此结论来自源码路径逐项审查及一个毫秒级精确有理数反例；不把源码审查当作测试通过证明。

**在当前限定的内存内 proposal/retention/replay 范围内，未发现阻断该 diff 的新正确性缺陷。** 全来源集合绑定、profile 分域、原有单源/原始行分支兼容、预算口径均一致。真实来源授权、逐来源保留、持久化尝试准入、运行时采纳和 FinalUse 均仍不由本改动证明；代码文档已明确排除这些承诺。

## 逐项核验

| 关注项 | 实际实现与核验结果 |
| --- | --- |
| 是否伪造 supervision 借单源 builder | 否。`cell_head_update_source_set.rs::new_for_action_only_source_set` 直接验证整个 source set，再调用共同私有 `build_bound`；未构造假的 `CellActionHeadTrainingSpecV1`，未调用单源 constructor。 |
| 是否只保留第一来源 | 否。`CellHeadActionOnlySourceSetV1::from_contributions` 保留规范化后完整 `sources`，每个对象仍有原 supervision、消费端 scope、parent、row identities 和 moments。用第一来源比对公共 parent/binding/head_scope，是因为私有 constructor 已强制所有来源这些字段完全相同。 |
| 是否把来源 scope 改写成 consumer scope | 否。source_scope 留在每个原 supervision 中；consumer head_scope 单独绑定。允许不同来源 run/principal，要求公共 route/action semantics/target recipe 相同。 |
| 是否丢失 row-to-source assignment | 否。source-set context 包含每个原 source context digest 和其完整 source digest。即使重新分配来源后总 moments 相同，context、dataset digest 和 proposal base 都不同。新测试覆盖这一情形。 |
| row commitment 是否完整 | `RowIdentity::from_sample` 承诺 profile、row ID、source digest、input digest、feature digest、target 长度和 target 内容。encoder、generation、cell 接收者资格由私有已构造 source 的 parent/context 与再次调用 `validate_samples_for_targets` 绑定。feature digest 本身由 `SharedEncoderOwnerV1::validate_output` 校验为真实 vector 的规范 digest。 |
| 是否允许漏掉一个非首来源的训练行 | 否。constructor 为传入全部 training 生成并排序 RowIdentity，必须与 source set 全部 `self.rows` 完全相等。少行、多行、换 target/source/features 均不能仅靠保持总 moments 相同通过。 |
| 是否全 union 排除训练/保留重叠 | 是。共同 `build_bound` 对每条 retention 检查 `data.training` 的所有 row IDs 与 input digests；全 union 已先与 source set 精确绑定。新测试特意用非首来源验证。 |
| 原 statistics 与 raw fit 语义是否变化 | 未发现变化。原 `Some(statistics)` 等价迁移为 `Some(UpdateStatistics::Single(statistics))`；`None` 保持 action/value 与 action-only 路径。新增 `SourceSet` 单独分派。 |
| 是否绕过冷解码/保留/replay | 否。新增分支仅产生 encoded artifact，然后回到同一冷解码、paired retention、changed parameter mask、DENY_ALL candidate 和 exact-request replay 路径。 |
| 单来源 source set 是否冒充单源资格 | 否。即使只含一个来源，也使用独立 source-set statistics/update/domain/profile；新测试覆盖 digest 不相等。 |
| 撤回是否保留其他来源身份 | 是。精确 source context + 完整 row commitment 扣除，再规范重建剩余来源；新 constructor 要求原 raw dataset 同时去掉撤回行。它是数值撤回，不移除 prior/encoder 中已存在的影响。 |

## 预算核算：口径一致，但不是全流程节省

令非 bias 维度为 \(d\)，\(p=d+1\)，action 行数为 \(k\)，训练行数为 \(n\)。当前 moments proposal 的 solver MAC 模型为

\[
S=kp+\frac{p^3-p}{6}+(p+k)p(2p-1).
\]

- \(kp\)：把共同 parent ridge prior 加到 RHS。
- \((p^3-p)/6\)：Cholesky 内积项总数。
- \((p+k)p(2p-1)\)：\(p\) 个 inverse-column 与 \(k\) 个 RHS 的双三角求解，加各自完整 residual 乘积。

`cell_head_update_data.rs` 与 `cell_head_ridge_statistics_core.rs::MomentView::fit` 使用相同表达式。raw fit 额外计 \(np(p+k)\) 累积项；moments 路径的确不再次累积，因此去掉这项正确。所有源构造、累积、合并、hashing、原始 rows 和 source set 的驻留内存均在 proposal 计费范围之外，必须由宿主另外计量。该数字不是物理 CPU/GPU/墙钟 meter，也不能用于声称从原始轨迹开始训练总成本减少 \(np(p+k)\)。

solver payload bound 同为

\[
8(2p^2+2kp+4p),
\]

retention 再计两个完整 head inference 的 \(2r(a+2)d\) MAC，包含冻结的 value/uncertainty 行。不同来源共享固定表示、parent、objective 时，integer moments 给出同一个数学 SUM-ridge 问题；与逐行 FP64 累积的位级结果不保证在任意病态/舍入边界完全相同，独立 profile 已保留这个区别。

## 精确反例：全局 retention 放行时一个来源仍可退化

这不是本 diff 的回归；它证实代码明确声明的“没有逐来源 retention 保证”确实是实质边界。以下 candidate 直接由当前 fixed-feature ridge 目标可达，并非任意捏造的输出。

取一维 feature、两个 action，父 action0 为

\[
f_0(x)=-\tfrac34 x+\tfrac34,
\qquad f_1(x)=1-f_0(x).
\]

ridge \(\lambda=2\)。六条训练行：三个 \(x=-1/2\)、label=action1；三个 \(x=+1/2\)、label=action0。每行使用不同非零 row ID；现有 API 允许同 feature 的不同观测行。训练 input 与下述保留 input 不重叠。

action0 的正规方程恰为

\[
w' =\frac{3/2+2(-3/4)}{3/2+2}=0,
\qquad
b'=\frac{3+2(3/4)}{6+2}=\frac9{16}.
\]

因此 candidate 恒定输出 \((9/16,7/16)\)，所有参数和输出都是 Q24 精确可表示的二进有理数。固定 value、uncertainty、abstain threshold 不变。

| 来源保留行 | 正确 target | 父 logits | 候选 logits | 父两 action squared loss | 候选 loss | 变化 |
| --- | --- | --- | --- | --- | --- | --- |
| A: \(x=0\) | action0 | \((3/4,1/4)\) | \((9/16,7/16)\) | \(1/8\) | \(49/128\) | **增加 \(33/128\)** |
| B: \(x=1\) | action0 | \((0,1)\) | \((9/16,7/16)\) | \(2\) | \(49/128\) | 减少 \(207/128\) |

总 loss 从 \(17/8\) 降到 \(49/64\)，所以 aggregate retention increase 上限设为 0 仍通过。A 的原正确 argmax 仍为 action0，因此“原正确选择不能变错”的逐行规则也通过。最大输出改变量为 \(9/16\)，把 output bound 设为该值或更大即可通过。最大参数 delta 为 \(3/4\)。这证明当前 gate 允许某来源的置信度/平方误差退化，即使它阻止已见正确动作被翻错。

验证方式：Python 标准库 `fractions.Fraction` 精确计算正规方程、损失、总和和训练/保留 input 不重叠，断言全部通过；无 GPU、无网络模型调用、无长实验。此处未运行对应 Rust 新测试，因此不将它描述为 Rust 实现复现。

若后续目标要求“每个来源均不退化”，需要额外有来源归属的 holdout/指标/阈值，不应简单把当前全局 threshold 的文档升级成逐来源保证。还需决定源的样本覆盖、置信区间与跨源冲突政策，避免把几个观察点的保留误说成未知任务保留。

## 仍未由本 diff 关闭的系统目标

1. `SharedFeatureBatchV1` 的私有构造与内容验证证明 API 内数据一致性；通用 `SharedEncoderOwnerV1::new` 文档本就说明它不认证真实 driver/model/运行上下文。没有获得跨不可信节点的计算证明。
2. source_scope/principal_digest 是声明，不是认证身份/用户授权。重标 row ID 的同一事件仍可被重复记为多条数据。现有 DENY_ALL 不授予付款、信用、采纳或 FinalUse 权限。
3. 数据/来源承诺保持了内存中的来源完整性；无 durable owner/wire format/撤回已公布 lineage 的工作仍在宿主边界。
4. source set 上限 16 个来源、256 行、64 个非 bias feature，proposal 另有 1024 个标量参数限制。这是有界固定表示局部更新，不是可无限扩张的 foundation model 或自动学出 circuit topology 的证明。
5. 一致 feature ABI 及相同 teacher action semantics 是显式前提，无法据此混合任意黑盒模型的未对齐隐藏状态。

## 关键本地源码定位

- `codex-rs/hepta-neuron/src/cell_head_update_source_set.rs`：source-set constructor 与限定文档。
- `codex-rs/hepta-neuron/src/cell_head_action_only_source_set.rs`：规范化所有来源、来源/row assignment digest、完整 union 校验。
- `codex-rs/hepta-neuron/src/cell_head_ridge_statistics_core.rs`：RowIdentity、integer moments、共同 prior 只加一次、MAC bound。
- `codex-rs/hepta-neuron/src/cell_head_update_data.rs`：训练/保留重叠拒绝、共同 proposal 绑定、预算口径。
- `codex-rs/hepta-neuron/src/cell_head_update.rs`：三种 fit 分派、原正确 action 保留、aggregate loss、replay。
- `codex-rs/hepta-neuron/src/shared_encoder.rs`：私有 batch、input/feature digest 验证与 driver authentication 边界。
- `codex-rs/hepta-neuron/src/cell_head_update_source_set_tests.rs`：本次七组新回归（源码已审，执行结果由开发 agent 独立提供）。
