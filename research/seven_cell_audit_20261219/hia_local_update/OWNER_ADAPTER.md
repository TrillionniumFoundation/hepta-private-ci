# 原生对角 LMS 接入 SemanticComponent / CellOwner

本切片实际执行 HIA 候选参数更新、独立进程评价、现有 Python `CellOwner.adopt` 采纳及 `PopulationSessions` 冷请求使用。没有修改 `scripts/`、四份原生冻结源或 owner 的类型、训练范围、资格与预算检查。

## 严格 profile

- 仅 `d` 个独立回归坐标：`LocalHead.first = diag(W/2^24)`，bias 和 off-diagonal 严格为零，`second=None`。非对角头、非零 bias、非 Q24 权重会被拒绝，不能从一般模型静默裁剪得到该 profile。
- 共享无参数 identity encoder。输入和监督目标必须已经是 `[-1,1]` 内的 Q12 网格值；不提供一般实数输入量化器，也不把输入量化误差计入原合同的 Q24 误差界。
- 每次原生调用处理一个 x/y 行，只有 old W、x、y、k 进入 ABI。Python 不计算或提交训练梯度；原生输出成功后才成为后续权重和最终候选。
- 原生核支持 `1≤d≤1024`，宿主包装仍受原有 `SemanticBudget`、owner 容量和每次输入/工作内存限制。dense `LocalHead` 包装仍使用 `O(d²)` 存储及原有推理算术；原生维度范围不表示所有宿主预算下均可准入。
- 只有 MEM 名下一个受限回归实例可塑；其他六谱系是冻结占位。原生执行学习更新，后续推理仍在既有 float64 semantic pool 中。

## MSE 缩放与数值参考

原生目标为每坐标 `f_i = 1/2 (w_i x_i-y_i)^2`，步长 `η=2^-k`。现有 `LocalObjective("mse", d, ...)` 对**一行**计算：

\[
L=\frac1d\sum_i(w_ix_i-y_i)^2,\qquad
\partial_{w_i}L=\frac2d x_i(w_ix_i-y_i).
\]

因此只在对角权重可变、bias/off-diagonal 冻结的子空间，使用现有 MSE 的步长 `ηd/2`，再投影到 `[-1,1]` 并作 Q24 最近舍入、半值向正无穷，才与原生更新数学等价。本算法是 **sequential per-sample projected diagonal LMS**。N 行一次平均梯度和 N 次依次更新不同，不能称为原有 dense 全 batch `train_candidate` 的替代实现。

`semantic_owner_oracle.py` 从实际原生 buffer 轨迹重算独立 Fraction SGD，作为逐位参考。另以原 `LocalObjective` 的一行梯度构造 masked MSE 对照。float64 逐位一致仅验证本次 `d=8, k=2, x∈{±1,±1/2}` 的二进制分数夹具，不推广为任意 d 或半舍入边界的一般浮点保证。

## 证据与采纳

adapter 逐条核对原 owner 中未消费的 committed input、source identity、logical epoch 和 request。`yq` 是宿主事先声明、随后绑定到 dataset 的监督目标；原 owner input intent 只保留 x。训练器复制调用者 rows，避免外部随后修改原列表改变本次 dataset。population snapshot 检查的是版本，不能解释为锁定所有并发 live state。

候选仅改变 heads，使用原 `validate_local_update` 及 `CellSpec` 的 heads 范围。规则绑定原生库、维度、数值规则和 k schedule。不同 evaluator 进程通过外部传入的 plan/index digest 恢复 source/candidate，用原 semantic pool 与原 MSE 计算冻结 gate。没有 qualification callback 时原 owner 拒绝采纳；随后与实际评价记录绑定的 callback 才允许正常 `adopt`，消费 64 条原始观察。旧/新请求分别固定采纳前/后版本；另一个冷进程检查准确输出和精确重放。

这是同一可信宿主内的职责分开与一致性约束，不是独立权限域或原生 Agentd 产品部署。

## 实测与修正记录

实际库为 `hia_review/build-v2/liblocal_lms_q24_update.so`，SHA-256：

`67f63b9a69e5a044d8f529a3127de650078121fe602471256e8f9bf541181d1f`

`owner-adapter-v1` 首次功能执行退出码 0，但独立审阅发现源码 manifest 未列入新提取的 oracle 文件。原结果没有覆盖；原 91 个已绑定源码及审阅时 oracle 快照保存于 `source_snapshot_at_review/`，`FOLLOWUP_REVIEW.json` 明确后补快照不是追溯冻结。

补全 oracle 与 `hepta_pred1` 源码绑定后，在新的 `/workspace/scratch/1d6dbe589671/hia_review/owner-adapter-v2` 执行同一功能夹具，退出码 0，源码在执行前后完全匹配。这是来源修正重跑，不是新独立确认；没有重编译原核或重复原核资格集。

| v2 结果 | 实测值 |
|---|---:|
| 实际 native 调用 | 64 |
| Fraction 与一行 MSE 对照 | 512 坐标更新全部相等 |
| owner 消费原始观察 | 64 |
| 冷请求及精确重放 | 2 个请求，2 次重放 |
| 固定四行 gate 的 source MSE | 0.09735107421875 |
| 同一 gate 的 candidate MSE | 1.3731592252153035e-11 |
| native 调用区间时间合计 | 259656 ns |
| 包括两次子进程的整体墙钟 | 1601708877 ns |

gate 是同一预定义对角教师上的有限功能夹具，不支持独立任务、统计泛化或 RSI 结论。native 时间仅包含 FFI 调用区间；整体时间还包含 Python、owner IO、artifact 和子进程。没有性能优势、能耗或峰值内存的实测结论。

保留证据包括 `NATIVE_CALLS.jsonl`、`TRAINING.json`、`FROZEN_PLAN.json`、`SOURCE_MANIFEST.json`、`models/`、`EVALUATION.json`、`ADOPTION.json`、`COLD_REQUESTS.json`、两个子进程命令/输出/退出码和 `RESULT.json`。

`hia_review/OWNER_ADAPTER_INDEPENDENT_REVIEW.json` 的独立离线审阅为 PASS：不 import 本实现、不重复执行原生，核对 95 个源码 pin、512 个 Fraction 坐标更新、head 字节到 bundle/identity、原始 owner 观察和 SQLite 消费精确集合、两个冷请求的身份及数值。该离线审阅不能重新观测原运行的 guard bytes、进程创建或重放调用；这些行为的原执行记录仍单独保留。最终候选身份为 `a02efa9372b67d05a5bf83bd8f4d84b62e90edcc7572c0fef707f0993924966e`。

## 重现

从仓库根目录运行，输出目录必须不存在；`--build` 指向保留原 `BUILD_RESULT.json`、库及相应冻结源的合格构建：

```sh
PYTHONPATH=scripts python3 -B \
  research/seven_cell_audit_20261219/hia_local_update/check_semantic_owner.py run \
  --build /absolute/path/to/build-v2 \
  --output /absolute/path/to/new-owner-check
```

三个新模块可分阶段评审：严格 profile 与候选 producer；读取实际原始 buffer 的独立 oracle；使用既有 owner 和冷请求的闭环 checker。普通模型、原生 ABI 与 owner 合同均保留原实现。
