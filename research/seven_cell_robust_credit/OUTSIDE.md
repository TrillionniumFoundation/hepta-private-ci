# 外部观测能否支持一笔真实的预测更新

[预先规则](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/174f79777ab781b70f75c9ea486a74fdce8dae04) · [训练与选择锁](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/03e25b65454e4bdd32c948ee8c91dc5273a90208) · [开分前程序](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/782b17110c14038e2e44382e9961106e10360450) · [完整汇总](outside_score.json) · [另写程序复核](outside_verify.json) · [宿主接入](outside_live.json)

**在公开历史的滚动单步任务上，13 条序列采用，8 胜 5 负。对强单路的等权平均误差降低 0.0712%，未达到 1% 的预设目标。** 采用率 1.68%，也低于 5%。全体 773 条包含 760 条不动。与持平相比降低 22.52%，其中绝大多数收益来自选择现有基线。不能把这部分记到细胞学习上。

## 保留结果

数据为 [M4](https://github.com/Mcompetitions/M4-methods/tree/6c1067e5a57161249b17289a565178dc7a3fb3ca/Dataset) 的全部小时和周序列。由过去数据选择模型。此后每个位置先输出所有方法的预测再揭示观测，计算下一次状态，不改参数。使用的测试协议有别于 M4 竞赛固定起点的多步预测，不与竞赛成绩排名。误差为每条序列的 C 均方误差除以该条训练末 80 项一阶差的均方，再按序列等权，越小越好。

| 组别 | 序列数 | C 位置 | 采用 | 胜、平、负 | 新方法 | B 选单路 | 相对变化 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 小时 | 414 | 19,872 | 5 | 4、409、1 | 0.682307 | 0.682719 | −0.0604% |
| 周 | 359 | 4,667 | 8 | 4、351、4 | 1.118999 | 1.119881 | −0.0788% |
| 合计 | 773 | 24,539 | 13 | 8、760、5 | 0.885117 | 0.885748 | −0.0712% |

A 段 31 次延迟结算产生两组更新。B 段 32 个位置上按误差选持平、平滑、岭回归、季节回看，分别选中 139、75、339、220 条。仅当提案再至少降低 5% 且严格获胜才改变选择。主程序相对该选择实际改变 344 个预测。仅看 13 条采用，平均误差相对降 4.856%，这一条件性结果不能代表总体。最好的 W211 降 0.235021，最差的 W266 升 0.122976。C 中 270 条序列的 2,714 个位置超出输入量程，记忆和资格使用夹紧值，保留未夹紧的实际值作持平、季节回看和评分。

[缺历史处的预先修正](OUTSIDE_NOTE.md)用于周数据。若所有周方法一律只比较有完整历史的后 28 步，51 条的基线改变，7 条的采用状态改变，合计 14 条采用。总体反向增加 0.0803%。主结果的改善对 B 窗口敏感。若无条件使用提案，均值 1.096962，若固定全步则为 2.343049。保留强对照和拒绝更新都很重要。

## 哪些收益无法只靠调步长拿到

[定点区间](OUTSIDE_RADIUS.md)修正了 74 个离散极小值，但没有一个属于被采用的 13 条。75 条在 B 上严格胜出，其中 62 条没达到减少 5% 的条件。在 C 结束后回看，另有 202 条保持的序列原本能降低误差，事前无法据此行动。

对每条 B，令 \(y\) 为未夹紧的下一值减当前值，\(X\) 每行为同样的两项已量化资格。令 \(L_0\) 为 B 选单路的总平方误差。分别以两种方式放宽可行集。

1. 固定 A 的方向，允许用 B 的全部答案选一个连续步长。以 \(g=Xd\)，实数输出 \(kg/2^{32}\)，在 \([0,4096]\) 对未夹紧的 y 投影。方向为零时取零。
2. 取消方向和幅度限制，允许 B 的回答直接拟合 \(X\beta\)。满秩解用二阶正规方程。秩一时投影到任一非零列，秩零时取零。

设连续最小平方损失为 L，n 为 B 样本数，门槛为 \(T=19L_0/20\)。实际读出只在末步向零取整，每项改变量绝对值小于 1。由三角不等式，若 \(L>T+n\) 且 \((L-T-n)^2>4nT\)，任何这类向零取整的读出都无法通过门槛。若 \(L_0=0\)，严格胜出本身不可能。全部判断用有理数完成，并检查更宽松的最小损失不会变大。

| 可选择范围 | 小时至少排除 | 周至少排除 | 总计至少排除 |
|---|---:|---:|---:|
| 固定方向任意连续步长 | 395 | 312 | 707 |
| 任意两项系数 | 243 | 194 | 437 |

这给出特定读出的局限。它不限制改变输入、引入额外延迟、时变系数、非线性或更换基准预测的方案。下一项开发的优先级应是确定每次预测究竟缺少哪个时间尺度，预先确定读取成本与是否值得维护第二状态。

## 实际运行的范围

- 全体 773 条在 A 和 B 共同使用原生 HIA 时间核、投影信用核和新读出。23,963 次逐项累加、773 次投影、48,699 次时间状态计算、49,472 次 B 读出。C 的每个位置再调一次时间核，含对照共 49,422 次读出。两次构建的训练文件、C 逐项成绩和汇总逐字节相同。[独立实现](outside_verify.py)只从原始 CSV、已冻结的精确步长和对照输出重算，未调用 HIA 或导入训练、评分程序。11 个计算分支的逐项预测摘要、损失、选择与切分均核对。代码重算来自同一团队，没有第三方外部裁决。
- [真实 Rust 数据路径](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ca29af08891e9dce5c7212374cf8ed0df4da0a4a)使用预定两类各前 12 条，只有 A 的 768 个观测进入宿主。每次请求下一个数值，提交 MEM，取真实读回值，将持平模型对最新输入的预测与时间迹写入 CJ06。每个序列关闭并重开日志后核对同一摘要，再用 HIA 校验所有反馈包与整份训练的该条记录逐字节一致。实际执行 3,096 次 HIA 寄存器调用、1,536 次时间迹核对、744 次信用累加和 24 次投影。旧有受控任务的 71 次信用核调用另计。
- 三个 Rust 包各次均为 440、340、190 项通过，8 项跳过。第一次联测返回的明细在进程输出处只保留了尾段，第二次重跑同一源码才取得完整摘要。两次不相加。其后执行局部修正及格式化，前者未改变四个文件，后者改变了三个测试源文件。测试服务中持平头、时间和预算为受控输入。B 和 C 运行在数值程序，未在这批数据上发布 Agentd 策略或验证外部工具效果。
- 评分没有扣除多路比较、运行时、日志和人工开发成本。不同时间序列可高度相关。即使总体提升稳定，最多也支持这项有监督的残差预测。尚未证明改进器能递归增强。

## 复现

先按 [CJ06 信用核复现](FORECAST_HIA.md)生成 `image21`、`credit` 和原有受控任务输入。以 `artifact_set.build_pinned` 构建 `outside_readout`，源名与函数相同，五参数，ELF 摘要取自 [outside_kernel.json](outside_kernel.json)。把 `Dataset/Train`、`Dataset/Test` 对应文件分别存到 `train`、`test`，目录内均以 `Hourly.csv` 和 `Weekly.csv` 命名。程序按 Git 对象核对原始字节。在本目录执行，使用空的工作路径。

```sh
set -eu
credit="$work/credit/candidate/neuron_temporal_credit.so"
set -- "$work/image21" "$credit" "$work/readout"
python3 -B outside_hia.py "$@" > "$work/native.json"
cmp "$work/native.json" outside_native.json
python3 -B outside_fit.py "$@" "$work/train" "$work/fits" > "$work/lock.json"
cmp "$work/lock.json" outside_lock.json
python3 -B outside_generate.py "$work/fits" "$work/compute.py" > "$work/grid.json"
cmp "$work/grid.json" outside_grid.json
python3 -B outside_radius.py "$@" "$work/fits" "$work/grid.json" "$work/exact.json" > "$work/radius.json"
cmp "$work/radius.json" outside_radius.json
python3 -B outside_inputs.py "$work/fits" "$work/series.json"
python3 -B outside_peer.py "$repo/codex-rs" "$work/image21" "$work/orders/visible.json" \
  "$work/orders/store.json" "$credit" "$work/series.json"
python3 -B outside_score.py "$@" "$work/fits" "$work/test" "$work/exact.json" "$work/detail.json" > "$work/score.json"
cmp "$work/score.json" outside_score.json
python3 -B outside_verify.py "$work/train" "$work/test" "$work/detail.json" "$work/exact.json" > "$work/replay.json"
cmp "$work/replay.json" outside_verify.json
```

仓库只交付代码、数值摘要和必要的派生指标。输入、生成的算力脚本、含观测的模型文件与逐项得分留在复现目录。
