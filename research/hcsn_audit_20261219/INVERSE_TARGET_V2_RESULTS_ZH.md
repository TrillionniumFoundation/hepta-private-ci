# 标签逆目标编辑 V2：完整执行及停滞诊断

日期：2026-12-19。源、协议和最小序列化修复在提交
`ff7e1d11a7bf8e9d0ab29d4f1115f286ee74fecb` 发布后，正式执行一次冻结 V2。
原 V1 失败现场仍保留。V2 的十五 case 均完整执行且来源前后不变，
**科学总门为 false：14/15 通过，一个正例在第六次更新后停滞。**

## 执行和核验

三种子各有 full_rank、protected_rank8、normalized_overcomplete 三个正例，
以及 duplicate_conflict、protected_collision 两个结构性负例。
八个正例完成八次更新；一个正例完成六次后失败；六个负例都拒绝不相容目标，
保持零更新。负例的通过表示正确拒绝，不能将 14/15 解释为十四项训练成功。

本轮共有 753 个候选，70 个接受、683 个拒绝；21,584 次物理逆调用。
独立数组检查器的 26,940 项检查全部通过。这说明原始数值和拒绝记录一致，
并不改变 V2 的科学失败结论。所有接受更新都通过实际前向、目标残差和保护门。
最小逐样本 CE 改善约为 2.06e-7；逐候选相对保护残差最大约为 6.96e-16。

总成本来自完整计时回执，而非只选择线性求解部分：

| 项目 | 秒 |
|---|---:|
| 外部进程墙钟 | 48.481135 |
| 入口至最后科学产物保存 | 48.358729 |
| 逐候选产物 I/O | 45.203823 |
| 所有物理逆调用 | 1.622902 |
| 线性权重求解 | 0.003282 |

当前实现重复压缩累计数组，造成很高的 I/O 成本。只报最后一行会严重低估
实际开销。本轮没有等质量 BP 基线，因此以上不是相对 BP 的训练加速结论。

## 第三个正例族为何停滞

seed 20261219 的 normalized_overcomplete 例接受步长依次为
`1/2, 1/16, 1/32, 2^-10, 2^-12, 2^-22`。接下来较大步长越出严格物理盒；
更小步长即使可反解，也因相对 raw/logit 残差超过原 1e-7 门而被拒绝。
没有放宽容差，也没有复制同一状态来凑八次更新。

第十个训练样本的第四组 kappa 距上界 1.5 仅约 7.05e-8。
该样本物理 Jacobian 条件数约 188，映射到 sigmoid latent 坐标后约 1.71e8；
输入矩阵仍满列秩、条件数约 3.80。故这次问题主要在目标射线和参数盒的几何，
不能诊断成输入秩不足或物理四通道整体不可逆。

只读旧训练状态的解析 Jacobian / 线性规划诊断显示，12 个样本仍有其他
局部可行方向，最小线性化 margin 增量为 1.043 至 5.722。约束违反最大
2.22e-15，Jacobian 与独立中心差分最大绝对差约 1.25e-9。
该诊断未更新权重、未构造新逆目标、未使用 heldout，也不证明有限步绕行已成功。
它支持单独版本化的物理目标编辑方案；后续方案须在执行前另行冻结与发布。

## 泛化结果完整保留

停滞例训练 CE 从 3.404560 降到 2.844051，但其 heldout CE 仅从 3.488340
降到 3.469199，准确率从 6/128 变为 10/128。seed 20261218、20261219 的
protected_rank8 例 heldout CE 反而变差，即使训练 CE 明显下降。
保护 span(Q) 与保护整个旧任务分布是不同命题。完整十五例指标见
[INVERSE_TARGET_V2_AGGREGATE.json](INVERSE_TARGET_V2_AGGREGATE.json)。

## 原始证据与重查

- [inverse_target_execution_v2.json](inverse_target_execution_v2.json)：外部进程记录。
- [INVERSE_TARGET_RAW_AUDIT_V2.json](INVERSE_TARGET_RAW_AUDIT_V2.json)：逐项独立检查。
- [verify_inverse_target.py](verify_inverse_target.py)：读取保存数组的检查器。
- [INVERSE_TARGET_STALL_GEOMETRY.json](INVERSE_TARGET_STALL_GEOMETRY.json) 与
  [diagnose_inverse_target.py](diagnose_inverse_target.py)：仅使用旧训练状态的诊断。
- [inverse_target_run_v2.tar.gz](inverse_target_run_v2.tar.gz)：全部 32 个原文件，
  原成员总长 26,339,284 bytes，归档 8,381,506 bytes；SHA256
  `5790d37243b2f2db68904f83d70c95c714dd24e082552d4beeb1cfa0165bcc7a`。
- [INVERSE_TARGET_V2_ARCHIVE_MANIFEST.json](INVERSE_TARGET_V2_ARCHIVE_MANIFEST.json)：
  归档及每个成员的 bytes / SHA256。

在新 checkout 中先将归档解到
`research/hcsn_continuation_20261218/inverse_target_learning/results/`，生成原
`run_v2/` 子目录，再运行 `python research/hcsn_audit_20261219/verify_inverse_target.py`。
这是对现有结果重查，不重新运行标签学习。V1 另有不同归档、来源与失败记录。
