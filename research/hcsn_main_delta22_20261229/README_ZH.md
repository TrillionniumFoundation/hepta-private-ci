# 主仓增量 22 · 条件控制的权重重放和外部求解

固定 8062c188d558b116635b6491d886f3ea558ce719。五个新增文件逐一命中上一增量中待补的 Git 对象，19 项科学源码全部命中冻结值。原入口实跑 60 个上下文和 84 个标量样例。另将 INPUTS.json 绑定的 27 件映射到独立 CPU 环境执行原始权重重放，使用 Python 3.12、torch 2.9.1+cpu、NumPy 2.3.5、SciPy 1.17.0。PROCESS.json 保留进程与输出摘要，REPLAY.json 保留实际结果。重放原始和修正后策略各 148 个，最高输出误差 2.11e−15，未改参数，未训练。原始策略四个种子仍全部未过门。

独立重算 244 个分解、1,184 个网格评分。36 个开发样例之外只有一个已知回归样例。下表为开发集相对旧整数最优值的平均差，越小越好。

| 网格 | 原始策略 | 旧修正策略 | 冷启动、热启动、SLSQP 各自 |
|---|---:|---:|---:|
| 12 | 0.0192992 | 0.00055128 | 0.00060345 |
| 24 | 0.0177303 | 0.00021171 | 0.00018330 |

三个求解结果在这两个开发网格上同分。外部求解相对旧修正策略一负一胜。固定计算程序只证明已知集合上的求解与重放一致性，没有新增独立保留集，也没有可归因于策略权重的进化。

在固定主仓源码 SRC、空目录 OUT、本研究分支 WORK 三个绝对路径下复核。首次运行须具备原始依赖。若只重做评分可直接传入这里的 REPLAY.json。

```sh
cd "$SRC"
export OPENBLAS_NUM_THREADS=1
P=experiments.multimodal_output_portfolio
A=experiments/multimodal_output_portfolio/residual_controller_20261229/results_rog_v1
python -B -m $P.conditional_ndu_control_20261229.qualify --output-dir "$OUT/original"
python -B -m $P.residual_hcsn_replay_20261229.replay --upstream-dir tools/hcsn/direct_stem_20261227/upstream --training-dir "$A/results/train" --assessment-dir "$A/results/assess" --output-dir "$OUT/replay"
R="$OUT/replay/REPLAY_QUALIFICATION.json"
python -B -m $P.conditional_ndu_control_20261229.compare --artifact-root "$A" --replay-report "$R" --qualification-report "$OUT/original/QUALIFICATION.json" --output-dir "$OUT/compare"
cd "$WORK"
python -B -m tools.hcsn.main_delta22_20261229.check "$SRC" "$OUT/original/QUALIFICATION.json" "$OUT/compare" "$R"
```
