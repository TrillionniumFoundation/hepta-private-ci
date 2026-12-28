# 条件联合分布与学习入口的补充审计

固定基线：a09f6a410113eea200c5d4651d1c61d8dc7e0fea。以下为完整源文件审查与一个尚待正常 Rust 资格检查的小修复候选。

## 已有世界模型的含义

[joint_world_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-bellman-operator/src/joint_world_model.rs) 保留每一条样本的 next_state 与 outcome 配对。只合并二者都相同的原子，不把边际分布重新独立拼接。相同 state/action 下保留精确 count/sample_count 和最大余数 Q32 概率，未知 state/action 返回 UnsupportedStateAction。输入上限为 16,384 行、每对 1,024 个联合原子，outcome 范围 [-1,1]；拟合拒绝重复样本或 evidence。

这是一种有明确支持集的经验联合分布。源行没有 duration、innovation 或 reset 字段；它不会产生这些缺失的生成动力学，也不会对未见高维 latent 自动外推。Riccati 的完整终端值 [-4,0] 与这里的单条 outcome [-1,1] 含义也不同，不能为通过输入检查而改变原评估定义。

[learned.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-bellman-operator/src/learned.rs) 的 tabular learner 在固定 sensor×action 网格内计算目标均值。基础兼容入口最多 100,000 行，带 WorkControl 的入口最多 1,000,000 行；最多 4,096 sensor、128 action、262,144 cell。固定 Q32 均值采用 signed ties-to-even。拟合保留样本与单元身份，并拒绝缺失网格和重复 evidence。

这些组件适合已观察、已定义语义的有限状态子问题。将其用于全模态生成，需要明确 latent 状态的离散化或外推模型、完整结果语义、真实费用与时长，并验证新模型在对应输入域的预测误差。

## 发现：strict 包装器在准入前重复分配与排序

[learned_strict.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-bellman-operator/src/learned_strict.rs) 当前先 collect 整个 evidence 向量并 sort，再调用底层 learner。这一步发生在底层 sample cap 和 WorkControl 入口检查之前。结果是：本应立即拒绝的超限输入或已经取消的请求，仍先执行一段额外的 O(n) 分配和 O(n log n) 排序。

底层 learner 已经在样本处理阶段拒绝重复 evidence。因此前置扫描没有提供新的去重能力，却将工作放到了预算准入之前。[WorkControl 入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-bellman-operator/src/work_control.rs) 本身保留取消、deadline 和 operation budget 检查。

## 已准备的小修复

候选只修改 learned_strict.rs：

- 删除重复的 collect/sort 前置扫描，直接进入已有受限 learner。
- 在错误转换处将底层 DuplicateEvidence 映射回原有 StrictLearnedOperatorError::DuplicateEvidence，保留合法域的公开错误语义。
- 新增“已取消且有重复 evidence”和“超过兼容样本上限且有重复 evidence”两个回归。它们要求在原控制/容量边界拒绝，不能被重复检测抢先。
- 原有去重、目标算术、上限、预测接口和参数采用权限保持原实现。

原不可变候选包为 Git blob d3f81717b6ec65323480d15439e8bf56f4d68c4e，15,355 字节，SHA256 16942dbbd79e6600830c9cfe888f0d06afcd98feab9478ca19286ac00dbcc120；包含 before/after 全部字节。candidate/learned_strict.rs 是该 after 的直接副本。

本记录的执行状态为 actual=null。它不声称修复已编译、测试或并入 main。该独立候选将按正常 Bazel→限定 crate 测试→fix→fmt 流程验证，原 Riccati 候选和已通过的 F32 workspace 保持隔离。

## 后续落实：生产研究分支已含修复

本节更新历史候选的源码状态，保留前文原 `actual=null` 作为当时记录。
Root 已全文核对固定提交 [4f9fd71ab0332fe3efbc3e65098719ec19a8b9c6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4f9fd71ab0332fe3efbc3e65098719ec19a8b9c6)
中的 `codex-rs/hepta-bellman-operator/src/learned_strict.rs`：
Git blob `c47fac7254716803f5da2f74bae8b3e10199fb83`，7,362 B /
SHA256 `14b2e8a07f09e52839ca3fa76f374c830aae98af7a1bc9f51e53aae8dc0868d8`，
与已保留的完整源码捕获逐字一致。

源码已删除准入前重复 collect/sort，保留底层去重及原 DuplicateEvidence 错误映射，
并含“取消且重复”与“超限且重复”两项回归。这里没有为这些 Bellman 单元测试补写一个不存在的执行结果：
后续 343 项普通门禁指定的是 `codex-hepta-ndu`，其依赖构建不能替代 Bellman crate 单元测试执行。
本更新没有新增 H、Rust、模型或采样调用；此前实际结果继续以各自原门禁记录为准。

经验联合模型仍只提供固定支持的配对计数。其 prediction 的 `synthetic=true` 与 `DENY_ALL` 表示当前接口的输出边界；
样本带有 ID 和 evidence digest 不能单独证明真实自然模态来源、联合 law 校准或已完成自然 decoder 接线。
