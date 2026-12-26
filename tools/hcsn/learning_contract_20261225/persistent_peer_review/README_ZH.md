# Persistent HCSN 训练账本独立复核与 V2 修复

本目录保留原始 40 次实验，单独修正计数解释，并提供可直接调用的 V2 训练和验证入口。
原实验的模型源文件、协议、数值结果和计时没有改写，也没有为改计数重新训练 40 次。

## 已确认的问题与影响

1. 原 `experiment.py` 的 `conditional_q_calls` 只累计条件优化器内的 Q 调用，漏掉每步的 `q_before`、`q_proposed` 和各次 `q_trial`。
2. 原训练包装器在科学调用成功后才增加计数；普通训练异常会使已经发生的调用成本留不下来。
   最终验证又位于 `row.update(audit)` 之前，验证失败时同样会丢失已经完成的训练审计。

原 `RESULTS_LOCAL.json` 的 40 条记录全部完整返回，没有执行失败。
因此第二项没有改变这 40 条已经记录的数值结果；第一项需要修正计数说明。
原 wall/CPU time 直接测量了全部运算，已经包含被漏计的 Q 调用，不能再人为增加一份推算时间。

### Q 调用修正

设某步条件优化器调用数为 \(c\)，回溯次数为 \(t\)。
该步实际 Q 调用数为 \(c+2+t\)，完整过滤调用数（含步后的解析梯度）为 \(3+t\)。
8 个 EM run 均执行 25 步，每步恰好一次回溯，所以每个 run 漏记 75 次 Q 调用。

| Seed | 训练样本数 | 原 Q 计数 | 修正后 Q 计数 |
|---|---:|---:|---:|
| 7361 | 128 | 215 | 290 |
| 7361 | 512 | 235 | 310 |
| 7362 | 128 | 226 | 301 |
| 7362 | 512 | 195 | 270 |
| 7363 | 128 | 233 | 308 |
| 7363 | 512 | 216 | 291 |
| 7364 | 128 | 232 | 307 |
| 7364 | 512 | 217 | 292 |
| **合计** | | **1,769** | **2,369** |

[HISTORICAL_Q_CORRECTION.json](HISTORICAL_Q_CORRECTION.json) 给出逐条推导字段及原始结果 SHA256。
“一次完整过滤”是账本单位，E-step、前向值和敏感度计算并不具有相同 FLOPs。

## V2 行为

`audit.py` 在调用开始前记录 attempt，在科学函数返回后标记 computed，在结果成功交回调用者后标记 completed。
普通 Python 异常、预算返回、优化器返回和最终验证均保留已产生的时间、参数和历史。
未发生实际计算的预算阻止事件单独记录，不冒充一次失败计算。

`em_v2.py` 保持原 E-step、条件目标、SciPy 优化器和 Q/观察损失双重下降判据，只对实际函数调用增加账本。
失败时能够返回已经完成且可行的最佳观察目标参数；没有任何完成的目标评估时明确返回 `weights: null`。
正常返回仍采用原优化器或已接受 GEM 步的输出，同时独立保留 `best_completed_weights`。

`runner_v2.py` 在最终验证开始前已经保留训练结果。
验证失败会得到 `validation_failure`，其 `training_status`、训练耗时、训练历史和候选参数仍然存在。
训练与验证分别计数；验证费用不被悄悄扣入训练预算。

全过滤预算在每次尝试前检查。Wall time 在运算边界检查，单次科学计算可越过时间阈值，
实际超时通过 `training_wall_cap_overrun` 报告。这里处理普通 Python 异常与预算退出；
操作系统终止进程时的持久化需要调用方按案例保存返回记录。
入口接收已经构造的模型，所以模型构造成本由调用方报告；Torch 包装对象的构造在账本内。

### 调用示例

```python
from runner_v2 import run_case

outcome = run_case(training_model, held_out_model, "marked_em",
                   max_full_passes=100, max_outer=40, max_seconds=30.)
```

`method` 支持 `analytic`、`torch_ad` 和 `marked_em`。
`source_guard.py` 每次加载科学核心前核对原始源文件 SHA256；不会无声使用已变化的模型实现。

## 实际验证

[CHECKS_V2.json](CHECKS_V2.json) 记录：

- 连续 3 个 EM 步的参数与原实现逐位相同；原审计全部字段相同，新增 Q 计数与公式一致。
- 真实解析梯度、真实 Torch AD 和 marked EM 三条路径都执行了训练及最终验证。
- 6 个声明过的故障注入，均在对应科学函数实际完成并返回之后抛异常：直接梯度、Q 优化器、GEM 后梯度、最终训练复核、留出评分和首次 E-step。
- 六种失败都保留实际运算耗时；已经存在的最佳可行参数和训练历史没有丢失。
- 1 次完整过滤预算只执行首次真实调用；下一次调用在尝试前被阻止，首结果仍可验证。

这些是运行器正确性核查，不是新的训练速度实验。此次核查使用真实 Torch 2.10.0+cpu，耗时约 0.596 秒。

运行：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python check_v2.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python review_fisher.py
```

Python 需要 NumPy、SciPy、Torch。核查实际固定于 CPU 5、单线程。

## Fisher 更新的独立复核

[FISHER_REVIEW_ZH.md](FISHER_REVIEW_ZH.md) 给出条件截断似然、Fisher 度量及盒约束下降方向的推导。
[FISHER_DEFINITION_CHECKS.json](FISHER_DEFINITION_CHECKS.json) 从正负两类 score 的定义重新构造 Fisher，
并交换观测标签验证对称性。6 个独立参数点的最大度量误差为 \(7.11\times10^{-15}\)，
6 个盒约束方向均满足理论下降界。

本目录没有修改 Fisher 的 32 次预注册拟合，也没有把局部五参数更新解释成全模型的无 BP 训练。

## 冻结文件

`original_snapshot.tar.gz` 是确定性的原始文件快照，内含 4 个原源文件、协议、40-fit 结果与原摘要。
`ORIGINAL_SNAPSHOT.json` 逐文件给出长度和 SHA256。
`MANIFEST.json` 固定本目录的交付文件和验证记录；它不包含自身。
