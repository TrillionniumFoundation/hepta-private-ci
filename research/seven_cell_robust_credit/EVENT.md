# 写入省了，执行量为什么没有下降

[实验预案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9559e8518cfee9aee75cf38987d3c2f09cc44b48/research/seven_cell_robust_credit/EVENT_PLAN.md) · [开封前选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b3968a0dee3d5acc32d02b4eacb12d4f7510d67/research/seven_cell_robust_credit/event_lock.json) · [最终段计分](event_score.json) · [独立复核](event_recheck.json) · [下一项实验](FUSED_PLAN.md)

**选择写入没有通过三项检验。** 总计 1,307 个位置，每次都预报一步及四步以后。使用来源 A 上沿用当前值的半平方损失作为该来源的计量单位，来源等权平均，越低越好。免费一列也沿用计费时在 B 已选定的版本。C 有一项输入超出 ±8，出现在 GoldSilver 从 0 开始计数的第 536 项，目标未截断。

| 选项 | 免费损失 | 计费损失 | C 计分位置写入 | C 计分位置原生调用 | 事件方案计费后严格胜出来源 |
|---|---:|---:|---:|---:|---:|
| 直接预测 | 6.204703 | 6.207203 | 0 | 763 | 3/12 |
| 每步写入 | 6.296125 | 6.326125 | 1,307 | 7,842 | 4/12 |
| 定期写入 | 6.366370 | 6.389906 | 443 | 6,114 | 6/12 |
| 事件触发 | 6.289459 | 6.319351 | 682 | 7,899 | — |
| B 在四类中再选一类 | 5.929061 | 5.943785 | 按所选方法 | 按所选方法 | — |

每次都执行真实 HIA 写入或保持、读回和时间更新。直接预测只有低通对照需要原生更新，未给普通算术、硬盘或通信定价。整组 A、B 核算执行 238,336 次时间步、50,176 次写入判别、325,904 次寄存器操作。C 核算为重建前缀和核对边界还执行了其他调用，与表中实际部署一种方法的预测成本分开记录。这是独立的数值实验，不对每个位置启动 Agentd 或写 Rust 日志。

[另一种算法](event_recheck.py)只读取公开原始行、已提交的权重和选择，用有理数重算每个未来位置的预测、成本和损失。48 组完全一致。B 上 6 组选择定期，5 组选择直接，只有 GoldSilver 选择事件。该组合在 C 对直接预测 4 胜、5 平、3 负。来源平均差 −0.263418，去掉贡献最大的 qauselec 后为 −0.106609，再去掉 auscafe 为 −0.009215。不能据此认定稳定改进。

## 一个下界直接说明了当前实现的代价

初值和时间均固定，时点 t 的可见输入是整数 $x_t$，记忆值 $m_t$ 在 $|x_t-m_{t-1}|>r$ 时更新，否则保持。令 $W$ 是首次值之后的更新次数，$V$ 是这些输入的总变差。每次更新与上次写入至少相差 $r+1$，这些区间不重叠，因此 $(r+1)W\le V$。保持时 $|x_t-m_t|\le r$，写入时为零。对时间迹做一次凸组合并向零取整。若两个实数的差的绝对值不超过整数 r，向零取整后的差也不超过 r。同号时由平移 r 后的单调性得到，异号时由分别向原点收缩得到。因此从相同初值出发，两维迹相对每步写入的误差都不超过 r，按时间归纳即可。此结论要求同一个时间常数，不能用于给重新拟合后的损失排序。

阈值变大时写入次数却不一定下降。整数输入依次为 0、3、5、1。阈值 2 只在 3 写一次，阈值 3 却在 5 和 1 写两次。后面反复交替 5、1 可放大差异。[4,097 个阈值、4 个时间常数的 CPU 核对](event_grid_cpu.json)覆盖 29,285,356 个 A 段更新，九个来源出现写入次数上升，共 115 个相邻阈值对。数值由[批量程序](event_grid.py)重算。

在 C 计分窗口的首个决策之前固定真实最新值，要求保持同一个半径。允许预知未来并提前写入。令 $D_t(m)$ 为以 m 结束时的最少写入数。从上一步每个有效值 m，可以在 $|x_t-m|\le r$ 时免费保留它，同时也可以从任意状态付一次写入转移到 $x_t$。相同 m 的后续选择集合完全一致，所以只留最小费用是精确的。对十二个窗口分别按此法求解再相加，最少仍需 **659 次写入**。它只控制记忆跟踪误差，没有保证时间状态、读出或预测损失相同。

在当前分离执行方式下每步写入成本为 $6N$，事件触发为 $5N+2W$。即使采用上述知道未来的最优写入计划，若仍逐项调用相同的门和时间核，$5\times1307+2\times659=7853$，仍比每步写入多 11 次。原策略则多 57 次。只改阈值搜索无法在同一误差条件和同一调用约定下打开这个差距。改变调用方式或允许更大跟踪误差会改变下界。

## 复现

按[寄存器实验](PAIR.md)准备原生库。在相同的[公开数据提交](https://github.com/vincentarelbundock/Rdatasets/tree/1dcc2bf5f955cc1224a3e1307256e1fe86b68dae/csv)下，按 [event_inputs.json](event_inputs.json) 中的包名和表名取得 csv 目录。所有输出用新路径。

```sh
set -eu
python3 -B "$lab/event_kernel.py" "$work/Hepta" "$work/event"
cmp "$work/event/manifest.json" "$lab/event_kernel.json"
set -- "$work/Rdatasets/csv" "$work/register/register.so" "$work/orders/native/temporal.so" "$work/event"
python3 -B "$lab/event_fit.py" "$@" "$work/event-fit.json"
cmp "$work/event-fit.json" "$lab/event_lock.json"
python3 -B "$lab/event_test.py" "$@" "$work/event-test.json"
cmp "$work/event-test.json" "$lab/event_score.json"
python3 -B "$lab/event_recheck.py" "$work/Rdatasets/csv" > "$work/cross.json"
cmp "$work/cross.json" "$lab/event_recheck.json"
```
