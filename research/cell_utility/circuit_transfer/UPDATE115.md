# 2026-12-27 00:30 UTC 两仓进度

接 [零点复查](UPDATE110.md)。[分支差分](snap115.json) · [复原与交叉检查](scan115.json) · [22 份固定输入](source115.json) · [复算](review115.py) · [结果](review115.json)

| 仓库 | 分支 / 不同头 | 移动 | 提交 | 变更路径 | 更新或新增 Markdown |
|---|---:|---:|---:|---:|---:|
| Hepta | 5,910 / 5,906 | 8 | 151 | 862 | 82 |
| Chain | 434 / 432 | 3 | 11 | 268 | 16 |

覆盖两仓所有分支头，与上次记录逐名比对。主干没有移动，分支没有增删。分页名单取得时刻相差约 13 秒。两仓 98 份变动文档共 566,800 字节。提交、路径和文档按分支计数。跨分支允许重复。以下数字由公开分支的固定表复核，原始模型和执行环境未重新生成。上次研究分支也在扫描内。

## 新增 Cell 是否值得付费

[16 个原生 Cell 的四视图实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e3ef7b2234e8fab854f81c5b65767f8212425e9/research/cell_routing_20261226/NATIVE_FOUR.md)在 78 个请求上全开命中 22，事后最佳命中 26，投票命中 17。核对 16 种组合的覆盖和 32 种单步增量，**12 种增加视图后反而净退步**。测试主面板和两来源脚本合并均为 22。撤回后者中的第一来源后，保留一位的 SDK 结果为 21。重复运行仅核对已有两次记录。

[新请求测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e3ef7b2234e8fab854f81c5b65767f8212425e9/research/cell_routing_20261226/CIRCUIT_CHOICE.md)使用选择期冻结的连接。复算 512 条请求按八类表达和 15 种目标等权的分子，总权 2,880。每传一份分数扣一个百分点。下表的净分为 100 × 分子 / 2,880 − 每题分数数。

| 来源与连接 | 命中 | 等权分子 | 每题分数数 | 净分 |
|---|---:|---:|---:|---:|
| 联合，全开 | 118 | 1,088 | 16 | 21.78 |
| 联合，分别选边 | 74 | 920 | 5 | 26.94 |
| 联合，固定共用 | 76 | 944 | 4 | 28.78 |
| 单一，分别选边 | 71 | 840 | 4 | 25.17 |
| 单一，固定共用 | 79 | 948 | 4 | 28.92 |

以组别和请求长度分别汇总，核对 SDK 记录的主策略及全开。共享对照只核了表。联合时，共用在任何非负传输价下都优于分别选边，但全开仍有更多命中。若把传一份分数的成本改成每题成功值的 c 倍，共用胜过全开的条件为 c > (1088−944)/(2880 × 12) = 1/240。该阈值只比较这两个固定候选。撤回示范还需撤回受影响的选边历史。

[七 Cell 归因](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95185b709e88d45c730ef991c85c8f5756ae473d/research/seven_cell_robust_credit/GROUP_CREDIT_COMPLETE.md)的两批缓存复用分别把 82,658 和 81,992 次评分请求降为 59,940 个实际不同分数，已含补全。按三个时期加总，相同公式从受限选择改为补齐信息，分别多损失 416,399、502,838，少 4、6 次命中。两批仍属开发数据。[桥接时延模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/905746a6aeb73e95eb42f331d1100c37ae61cdbf/research/cell_utility/neuro_joint/relay/direct_poll_joint/README.md)中的第九条只在特定时延共同成分超过 569/604 时有正值。[重置模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/905746a6aeb73e95eb42f331d1100c37ae61cdbf/research/cell_utility/neuro_joint/student_teacher_crossshift/README.md)另讨论旧信号有效期。这两项只作条件分析引用。

## 直接编辑的范围

[固定输入与残差编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/905746a6aeb73e95eb42f331d1100c37ae61cdbf/research/cell_utility/recheck/RESIDUAL_EDIT.md)六份模型各八个独立指定的分数变化。逐项核对，单独改 A、B 或最速下降均为 0/48，改 W 的直接解和 CGLS 均为 48/48。丢弃每组首轮后取其余八轮的中位数，六组中位数相加。直接法冷求解 10.864 ms，CGLS 10.244 ms，特定伪逆已经可复用时乘右端 0.174 ms。计时不含写回和验收。前端固定，不能据此断言可替代全模型反传。

[增加一个残差通道](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/905746a6aeb73e95eb42f331d1100c37ae61cdbf/research/cell_utility/recheck/RESIDUAL_RANK.md)后不改 W 就能通过全部请求。只保护原八行时，**31/48 次编辑改变另一任务至少一行结构值，共 62 处**。改为保护十六行后这两项都降到零。原始校验输入有重复，这不是未见样本上的保持率。[有界秩四的舍入检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/905746a6aeb73e95eb42f331d1100c37ae61cdbf/research/cell_utility/recheck/RESIDUAL_CERT.md)按种子、任务、保护集合对齐，逐组取有理数最大界，十二组最坏为 0.955934，小于 1。仅核对公开汇总及其对应关系，未从原始参数再构造子式。[Chain 的浮点检查](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/50ccaa73fdd6a16f2ded3f76e5da00f6b338ebf7/qualification/trajectory-useful-learning/residual_rounding.md)限制了运算顺序、维数、参数上界和误差目标。

[恢复七维首达核心](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d3c1c46746eebac0baccee8ab4948c73784fa72d/research/wsp-3331bda-20261226/fp_identification/MATCHED.md)新种子 12 个远起点合成目标，双起点精确雅可比恢复 11，Broyden 和 Powell 混合均为零。前向调用中位数依次为 45、73、226。混合方法没有得到可行解，Broyden 得到 12 个可行解但没有恢复目标。核对接纳、恢复、误接纳和误拒绝的关系，原始逐轮数值求解没有重放。已知参数化下的识别不能推及其他网络。

## 运行时和链侧

[开发机 tmpfs 独立进程计量](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/90916af489b8ca48dee2fe69bfbb30ddd25a28bc/tests/experiments/v10b_live_leases_tmpfs/README.md)两边都确认 51,200 次。租用方案总时长由 80.312 秒缩短至 78.769 秒，按应到时刻计的六秒内入账由 27,136 降至 25,600。320 个步骤中超时数从 137 增至 144。对照进程用量、记录时钟和全部 16 个拆分组合，以四因素的 24 种顺序重算边际总和。两组较早被拒的试次没有转为通过。[周期成本回放](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/90916af489b8ca48dee2fe69bfbb30ddd25a28bc/tests/experiments/v10b_periodic_admission/README.md)十二组在 6 秒和 8 秒预算下各四组实测无错过，各六组存在假定成本周期重放的可行周期。后者允许改周期，不能解释为达标次数。

[整合分支](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/83679ad7ca3ecd20d599a3c07d9c3b135bd67fd0)四次提交、184 条路径，涉及原生所有权、日志、CI 和授权状态重查。本次只核对变更范围。[递归评估器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2a6ac077f900043dd4f936f07b01007108573cde/research/ndu_completion_20261219/english384_reference_training_20261222/nonzero_recursive_saved_fit_v1/NONZERO_ADAPTER_PROOF_ZH.md)和[编码器接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/201f25288362cef2a6ec49e26c77b6c68ea84289/experiments/multimodal_output_portfolio/natural400_encoder_prefix_recovery_20261226/source_v2r4b/vendor_encoder_v3/STAGE_ISOLATION_ZH.md)文档保留了未执行和未接纳的边界。以上没有产生生产授权、外部收益或共识资格。

按 [审计输入](UPDATE110.md) 取得先前快照，在同一目录追加本次名单、差分文档和固定输入，运行以下检查。测试故意修改一个耗时、一个编辑通过标志和一个 SDK 命中数，均会拒绝。

```sh
python3 -B scan_steps.py "$AUDIT_STEPS" 88 94 99 105 110 115 | cmp - scan115.json
python3 -B review115.py "$AUDIT_STEPS" | cmp - review115.json
python3 -B -m unittest test_scan115
```
