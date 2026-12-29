# 第三批 42 条工作流

[事前协议](RESERVE.md)冻结在 [38a2594](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/38a25940deac41f5d67c412a1edbca2ecf4a6a9e)。重新从已有的 20 库历史文件中提取出 13 库的 42 条新流，运行编号与第二批无交集，逐字节复核[清单](reserve/panel.json)。8 条流结果恒定。共 3,015 条计分记录，三种规模处理同一批事件。用新的仓内工作流检验了方法，机构和运行环境仍有重叠。

**三档均未达到晋级条件。** 以预先指定的 0.1B 为主。按流内事件、仓内流、仓库逐级平均，Brier 越低越好。胜负为投影方案相对同一行对照，在 13 仓中的计数。

| 对照 | 所有流 | 只取非常数流（12 仓，34 流） | 投影胜负 |
|---|---:|---:|---:|
| 累计损失限制下的投影 | 0.06184760 | 0.07403635 | — |
| 原 PRED | 0.06313062 | 0.07540359 | 10/3 |
| 原三系数 | 0.06182703 | 0.07401720 | 6/7 |
| 紧凑逐步 | **0.06177637** | **0.07397891** | 6/7 |
| 外部六专家 | 0.06181337 | 0.07399155 | 7/6 |
| EMA | 0.06371537 | 0.07670499 | 8/5 |
| 只保护三条低成本路径 | 0.06179400 | 0.07400095 | 4/9 |

0.5B 和 1B 的投影分别为 0.06184815、0.06184806。以预测成功率低于 0.5 报警，三档都检出 318 次失败中的 161 次，漏报 157 次，误报 45 次。[逐流记录、去单仓结果与晋级判断](reserve/selection.jsonl)均保留。

[独立 60 位复核](reserve/audit3.jsonl)覆盖 9,045 次三维写入，核对 27,135 个坐标和两种结果的 18,090 个不等式。第三批逐流任意前缀相对事后最优固定专家的最大累计差小于 0.371，累计舍入超限小于 0.00000106。三批合计 23,865 次写入。损失上界约束的是给定历史上最坏的累计差，允许紧凑对照持续小幅领先。旧数据中的[偏好、保护区间和专家集合对照](FAIR_ZH.md)进一步说明了选择基线的影响。

## 复算

从仓库根目录运行。输入目录使用此前恢复的完整模型与内部写入、第二批的原始运行元数据。若直接使用留档的 reserve_replay，可跳过前两项。

```sh
set -eu
export OPENBLAS_NUM_THREADS=4
G=tools.hcsn.brier_guard_20261228
R=research/hcsn_brier_guard_20261228/reserve
python -B -m "$G.reserve" freq_inputs/runs.json research/hcsn_frequency_transfer_20261228/panel.json | cmp - "$R/panel.json"
python -B -m tools.hcsn.online_cell_20261228.replay restored restored_drives research/hcsn_internal_edit_20261228/build.jsonl "$R/panel.json" reserve_replay 0.1B 0.5B 1B
export OPENBLAS_NUM_THREADS=1
python -B -m "$G.measure" reserve_replay "$R/panel.json" bound/reserve 0.1B 0.5B 1B
python -B -m "$G.audit" bound/reserve reserve_replay "$R/panel.json" 0.1B 0.5B 1B
python -B -m "$G.selection" bound/reserve "$R/panel.json" 0.1B 0.5B 1B
```
