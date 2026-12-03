# 实际累计学习调用链与本次补齐范围

## 固定来源

本次读取 `e82bf2fd860385d5ec6f52e61a7fc568a2372c8f` 的完整 Git 路径，不以 sparse 工作树的检索空结果代替全树检索。另对照已发布 `490a882379046996601a99d3c3b807f75becd921`：本文涉及的 ridge statistics、action-only statistics 与 dense-head learner 的算法来自同一版本；e82 还包含后续 Circuit/shared-batch 接线。

## 真实符号和调用者

| 现有符号 | 固定源码中的真实职责 | 累计在线训练仍缺什么 |
|---|---|---|
| `CellOwnerJournalV1` | 持久化 inference admission、queue-age、decision/checkpoint 和 source reset；独立 witness 约束恢复 | 没有 moments、训练样本消费、withdrawal 或 update-attempt 日志记录 |
| `CellHeadRidgeStatisticsV1` / `CellHeadActionOnlyStatisticsV1` | 最多 256 行、64 个非 bias 特征，固定完整 parent；精确 Q48 数据矩阵合并，fit 时加一次 prior | 无序列化或持久 owner，无法跨新 parent 直接继续 fit；本次以前没有严格子集减法 |
| `CellHeadUpdateLearnerV1::new_for_action_only` | 校验 action 解释和真实 `SharedFeatureBatchV1`，保留一个进程内 proposal attempt | `fit` 直接重扫 `data.training` 调用 `fit_cell_head_action_only_ridge`，没有消费上述 moments |
| `propose_cell_update` | 校验旧 `CellDefinitionV1` bundle、source frontier、预算和候选 | action-only 的 proposal base 是完整 training context digest，不能伪装成旧 definition bundle；没有 action-only 的同等持久 owner 入口 |
| `CellParameterBundleOwnerV1` | 内存 CAS、operation replay、cloned/reinitialized 继承和 rollback | 不是磁盘 owner；没有连接 moments 或上述 learner，也没有训练完成的自动安装入口 |
| `LearningArtifactOwnerService` | 真实持久 payload/registry/signed-head publication，撤回 frontier 和 acknowledged readback | 现有数值 CellHead pipeline 没有专用 publisher/loader 与这里相接 |
| `SharedTerminalCell` | 已有 ledger → terminal tabular fit → artifact owner → revalidating read-only prediction 路径 | 这是已有 tabular operator 路径，不能据此宣称 dense action-head 或跨用户累计模型已经上线 |

对 `CellHeadUpdateLearnerV1`、两类 statistics、`CellParameterBundleOwnerV1`、`propose_cell_update` 的固定全树检索中，除定义、实现、re-export 和测试外，未发现新的生产构造／调用者。这一结论只覆盖该固定仓库树；外部项目是否调用这些公开 API 不在本次检索范围。

```mermaid
flowchart TB
    journal["CellOwnerJournalV1\n持久 inference 证据"] --> circuit["FrozenCellActionHead / Circuit\n数值推理与路由"]
    journal -. "尚缺训练授权与消费日志" .-> owner["累计训练 owner\n尚未接通"]
    owner -. "持久贡献与撤回" .-> stats["Native moments\n新增严格子集减法"]
    stats -. "现 learner 仍按整批拟合" .-> learner["ActionOnly learner\n进程内 attempt"]
    learner -. "尚缺带版本的发布适配" .-> publication["LearningArtifactOwnerService\n持久 publication"]
```

图中的虚线是缺失的调用关系，不是已实现能力。当前 inference owner 的 source reset 会清除 checkpoint 并 fence 新提交；历史 receipt 仍可审计读取，但 `export_current` 拒绝把 reset 前的旧 receipt 作为当前 witness。这一行为已有针对性测试，不能把保留审计历史误报成仍授权使用旧输入。

## 本次实现的新能力

新增两个公开 `subtract(&self, contribution: &Self) -> Result<Option<Self>, CellHeadRidgeError>`，共用私有的有界数据代数。它们不修改任一输入对象，先检查完整 parent/objective/context，再检查贡献中的每个 canonical row ID 以及对应的 input/content commitment。重复、未知或内容变化的贡献都拒绝。仅有相同 row ID 不足以从总量减去另一组标签、feature 或 source assertion。

通过验证后，对数据 Gram/RHS 做 checked i128 减法，并保留恰好未移除的行承诺。完整移除返回 `None`，不引入空样本构造器或空统计拟合。ActionOnly 的 action 顺序、source/head scope、recipe 继续完全相等；没有放宽代际绑定、Frozen value/uncertainty/threshold 规则或任何 authority。

这项是先前撤回推导对应的新增原生实现，不是把旧推导重新计作新增代码。它仍是一个数值 primitive：对象可被 clone，旧副本不会被擦除；它不写入 source ledger，不认证 consent，不建立 durable frontier，也不撤回已经发布的模型。

## 精确性质

设总集为 `D`，同一固定 feature/target 解释下的贡献为 `C ⊆ D`。私有构造器／合并维持行唯一且矩阵由这些行累加的约束，完整 row commitment 校验保证本次贡献与原纳入内容一致。在哈希承诺通常的抗碰撞假设下，

\[
S_{D\setminus C}=S_D-S_C,\qquad T_{D\setminus C}=T_D-T_C.
\]

固定 prior `W₀` 与 ridge `λ` 不存在于两份数据矩阵中，因此拟合非空剩余集仍是一次加入 `λI` 与 `λW₀`；不会减去 prior 或重复累加 prior。剩余行数、行承诺、digest 和用于拟合／证书的矩阵同时改变。合法数据依旧满足各 Q48 元素绝对值至多 `2^62`；所有防御性减法仍使用 `checked_sub`。私有故障注入只验证拒绝路径，不能据此声称公开 API 接受任意矩阵或外部反序列化。

原生控制复用既有真实 `SharedEncoderOwnerV1` 产生的 batch。两种 objective 各枚举四行 fixture 的 14 个非空真子集，对比 subtraction 与原始剩余 rows 重建的完整统计对象、digest、fit artifact 和整数 gap certificate。该有限案例覆盖用来验证实现语义；它不是新任务泛化数据、用户轨迹或性能 benchmark。完整执行状态、失败与源码身份见同目录独立资格收据。

## 下一条尚缺的真实 consumer

下一层应当由一个持久训练 owner 原子管理：固定 feature ABI/prior/objective、已授权 source frontier、逐贡献行账本、汇总 moments、训练 attempt、当前发布版本。重复投递先按已持久化 operation identity 做 readback；撤回先核对 source authority，再在同一版本转换中更新账本与 moments，并使受影响的已发布用途失效。

候选计算还需绑定完整依赖读集合。发布前对 read-set/frontier/version 的检查必须与 publish 对冲突 writer 原子化；仅在计算前后各读一次并不能替代这一边界。当前本 primitive 没有这些持久字段；添加一个 caller 提供的 digest 也不能补出缺失的真实 owner。它解决严格数值扣除，保留其余调用链缺口为未完成。
