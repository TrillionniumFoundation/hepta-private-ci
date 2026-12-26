# 第一批 1,110 户上的六套重训记录

[事前约定](HOUSEHOLD_TRANSFER_PLAN.md) · [已冻结的各批模型和报告摘要](hh_transfer_fits.json) · [训练](hh_transfer_train.py) · [从原始值独立拟合](hh_transfer_freeze.py)

在已披露的第一批伦敦家庭上回测。只对本次执行分隔 A+B 与 C 的先后。已有研究读过这批家庭，不能解释成首次盲测。

| 时期 | 每个搜索臂实际 B 调用 | H 与 J 改变视图的家庭 | 该期家庭 |
|---|---:|---:|---:|
| 0 | 8,547 | 174 | 370 |
| 1 | 8,473 | 134 | 370 |
| 2 | 8,473 | 193 | 370 |
| 合计 | 25,493 | 501 | 1,110 |

G、H、Q、J 各自从原始 A 重跑六个 48 树模型，使用受限提案器与原 GEPA 0.1.4 优化循环，逐组核对 B 记录与旧搜索轨迹。主比较 J 在与 G 相同的 25,493 次评分上选出不同家庭的视图，用 HIA 按户计算 6,660 个风险，按周计算 7,770 个权重。G、H、Q、J 各拟合 10,080 棵树。F、L 各拟合 1,440 棵树，未执行搜索。各程序只部署每组最后 48 棵树。

两机各自训练和复算六种程序全部 180 个最终模型。另核对最初的 180 个不同 A 拟合位置及各个程序中保存的对应参数。用另一套特征实现核对全部 35 列、训练标签、权重、种子、B 评价轨迹与选择。G、F、L 逐组对应更早的模型。最后一项校验逐字节读取已保存的实际模型。完整摘要锁定[部署脚本](hh_transfer_service.py)读取的训练报告，服务进程只接收一周可见值。下游[核验](hh_transfer_check.py)和[时间记录](hh_transfer_cost.py)随同冻结，C 执行后另交成绩。

在[原实验环境](RETENTION.md)准备此前的 retention 分段，周排序、按户风险、交换权重三套原生目录，及原版 GEPA 目录。取新目录 ROOT，HOST 为 rog 或 pocket，CPU 取一个可用逻辑核编号。

~~~bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
job=(taskset --cpu-list "$CPU" python3 -B hh_transfer_meter.py "$ROOT" "$PARTS" "$WEEK" "$HOUSE" "$WEIGHTS" "$GEPA" "$HOST")
"${job[@]}" train
python3 -B hh_transfer_freeze.py "$ROOT" "$PARTS" | cmp - hh_transfer_fits.json
~~~
