# CD=0 循环状态分化：Colab 实际结果与能力边界

## 已经建立的事实

本轮冻结的 12 臂实验已通过 HeptaRuntime 在 Colab CPU 上实际执行并收回原件。它使用固定 `60f4d38498221be8083edd5e7ab19b8c7fcc8de8` 的原 GRU、diagonal SSM 和 CfC 实现，各执行零扰动、active D、null D、balanced-label 四臂。实际调用为 **12 次原 Adam、24 次原 BPTT、51 次原 forward**。独立只读核验 5,816 项，失败 0；它没有再导入或执行模型。独立科学确认样本仍是 **0**。

三个 active 臂的一次真实更新都使 fresh state 脱离原先的克隆子空间，且差距超过事前数值界。这个结果关闭了本构造的“状态永远保持克隆”疑问。它没有证明八维独立记忆、完整读出能力、任务增益、跨代净收益或 RSI。

更强的事后只读检查发现：三个实际 active 后态的 state-to-head 矩阵都仍为 **U′=[B B]，精确 dyadic 秩为 4**。一般 rank-1 加法给出的 ≤5 上界在这里是宽松界；具体重复列给出更紧的上界。完整归档 Float64 的 Fraction 消元和一个非零四阶子式共同确认秩恰为 4。这个检查不修改冻结协议，也不把本次机制成功扩大成读出能力成功。

## 公式对应什么

令窄状态、窄隐藏层各为四维，复制映射为 C=J=[I I]，A=Cᵀ/2。扩宽后的 state-to-head 采用

\[
U'=AUJ+D,\qquad CD=0.
\]

在原克隆状态 sC 上，额外项 sCD 为零，初始函数保持。反向传播的额外状态信用含 qJDᵀ/2；CD=0 不要求 DJᵀ=0，因此适当 D 可以保留初始输出，同时让真实 BPTT 产生离开克隆子空间的梯度。null 臂另满足 DJᵀ=0，检查的正是这个区别。

本轮 active D 使用 ρ[1;−1]1₈ᵀ，是特定 rank-1 扰动。它的每列相同；与 AUJ 的重复 head 列相加后，U′ 仍然有四对完全重复列。在本轮零输入、零 action 的冷更新中，Wh、Wy 梯度为零，相关矩阵保持原字节。真实改变的是循环 bias、head bias 和输出 bias，不能把“Wh/Wy 不变”误写成整个 head 不变。

因此，在数学实数参考函数、固定外生 action 下，当前读出仍经过四维线性统计量。即使反复选择预先固定的 action 查询，也不能据此恢复任意八维状态。这里不讨论一个能直接读取全状态、再用 action 偷带额外信息的外部控制器。

## 实际结果

| 原核 | active fresh-state 克隆差范围 | 冻结的最坏 control 数值界 | 实际 U′ 精确秩 |
|---|---:|---:|---:|
| GRU | 0.00161364343665 — 0.00161364344078 | 0.00000217738312 | 4 |
| diagonal SSM | 0.00011999938842 — 0.00299999074739 | 0.00000203004209 | 4 |
| CfC | 0.00599998146857 — 0.00599998147161 | 0.00000195363068 | 4 |

各 active 分量的事前下界也通过原件复算；上述最小实际差与最坏 control 界的比值分别约为 741、59、3,071。零扰动臂的 fresh gap 为零，null 臂在约 10⁻¹⁹ 尺度，balanced 臂最大为 8.326672673133097×10⁻¹²。后两类不能写成 bitwise zero。不同核的幅度不构成学习质量排名。

数值核验把归档参数视为确切 dyadic 常量，再使用 Fraction 和 80 位 Decimal 复算保存的原方程、梯度及 Adam 坐标。它是对本批实际 operands 的条件数值核验，不是任意平台 libm 或所有 GRU 轨迹的误差定理。先前对 Decimal 上下文的疑问已通过阅读实际 verifier 澄清：参与核验的常量在 80 位上下文内重新计算，冻结包没有被修补。原审阅记录保留在 `DECIMAL_CONTEXT_REVIEW.json`。

## 执行与成本

| 项目 | 实际记录 |
|---|---|
| request | `hepta-recurrent-release-ef27-20261209-colab-v1` |
| provider | Colab CPU，官方 plan 选择 qiqian，未强制切换账户 |
| 状态 | COLLECTED；本作业拥有的 runtime/kernel 已释放 |
| source SHA-256 | `e148c2c55312c9c71013717333c71d715502d36321855d054d810b70fa048cdd` |
| protocol SHA-256 | `ed539106b2fcf2359f790659e4a4e24ceebb2fae0e026be58a23dca42b53de73` |
| 外部事前 registration SHA-256 | `eb30a1ad3ce319d96b922a86bcf5be5d672d5d940e8a22617fa39a3834d6daeb` |
| 原件归档 | 272,099 B；`5dd20f9f16f69b18c71e3f279561e506cff1d470739eed109a7333af8e7e54c5` |
| worker 环境 | Python 3.13.18，NumPy 2.4.6；不满足仓库 NumPy 2.3.5 pin |
| worker CPU / wall | 8.811925311 s / 8.919810083 s |
| launcher + 已回收 child，含外层 tar | CPU 9.167461159 s；wall 9.290987462 s |

最后一项已经包含 worker，不能再次相加。云端分配、队列、传输和 collection 不在该 CPU/wall 项内：官方计划发生于 14:38:45 UTC，运行绑定与提交发生于 14:41–14:43 UTC，收集并释放于 14:46:12 UTC。实际数值 worker 只用了约九秒，未为满足持续工作时长而延长。

原始 worker/result 和 launcher 中的 `mechanism_qualified=false`、`independent_verifier_executed=false` 是运行结束时的原字段；之后独立 verifier 的结果在另一文件中，不能回改这些历史字段。`frozen/REGISTRATION.json` 的 `frozen_unexecuted` 和零提交也是其事前快照，后续执行由 lifecycle 原记录说明。

## 可复算资料

- [原始完整归档](recurrent-symmetry-release-results.tar.gz)：32 个 tar 成员、26 个 regular files，含源代码、参数、缓存、逐调用事件和成本。解包时只接受相对 regular-file/目录路径。
- [冻结协议](frozen/protocol.json)、[事前 registration](frozen/REGISTRATION.json)、[原 verifier](frozen/verify_artifacts.py)、[数值界](frozen/NUMERICAL_GATES.zh-CN.md)。
- [worker 原结果](original-records/output/RESULT.json)、[原训练账单](original-records/output/training_ledger.json)、[原 launcher](original-records/LAUNCH.json)。
- [5,816 项完整只读核验](readonly_verification_v1.json.gz)：gzip 解压后 653,179 B，SHA-256 `fad0c18e12abbf196b9faf031bfd732dabdd1c50206e9703fd0ebb955e0bebc3`。
- [独立作用域复核](independent_scope_review_20261209/INDEPENDENT_RESULT_REVIEW.zh-CN.md)、[精确子式与重复列](independent_scope_review_20261209/REVIEW.json)、[复算脚本](independent_scope_review_20261209/review_archived_result.py)。
- `lifecycle/` 保存官方 plan、execute、collect 的原 stdout 恢复、provider stdout/stderr 和读取时间范围。恢复读取没有重新提交实验。

## 下一步为什么要改实验

下一问题是 history→state→observable 的整条信息路径。当前输入维度是三，本轮 fresh probe 是短历史；仅比较两半数值没有给出八个独立方向。条件数学分析表明，四维输入、两步历史、满秩 Wx 及分离 bias 可以形成局部八维映射，但小 bias 差可能导致极差条件数。

后续草稿将使用 D=ρKKᵀ 与 E=γKF 的四臂相互作用，保留原构造器 Wx/U、固定 seed、固定历史探针、固定外生 action 查询，并分别检查历史 Jacobian、源中心差分、读出 Jacobian 及实际读出差分。若秩或数值稳定性门未通过，就保留失败并修正方法论。它是新协议，尚不能列为本轮已运行结果。真实任务与同总成本强普通 agent 比较在其后另行进行。
