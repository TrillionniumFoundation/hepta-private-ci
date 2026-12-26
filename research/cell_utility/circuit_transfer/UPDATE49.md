# 两仓并行进度与交叉复算，2026-12-26 17:25 UTC

[前次主线清单](UPDATE46.md) · [计价与跨域核对](peer_menu.py) · [复算记录](peer_menu.json)

本轮读取的 Hepta 主线仍是 [26eb2d63](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/26eb2d635916be55600fdd1c47cc4d07d24e2805)，Chain 主线仍是 [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。从 16:46 到 17:25 两次所观测的 e814 参考分支各前进 50 和 2 次提交，比较清单分别有 223 和 9 个变化文件。Hepta 的 19 份非计划、非独立证明的 Markdown 记录与比较清单中的 Git 对象逐一相符。下文的运行复核限于列明部分。

## 为什么同一到期问题有两个数

并行[一次服务](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4b9c6ecf193de42bbf35fb0f309874f7911b45bb/research/cell_utility/budget159/service/README.md)沿用了本分支[预案](DEADLINE_PLAN.md)。它的主要问题是一次到期读取、给定方向正确率上界时的最优尾部阈值。本分支的[最坏情形证明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bb65f749593bf68a920cacefb374c98d14d05865/qualification/trajectory-useful-learning/circuit_transfer/DEADLINE_BOUND.md)允许多步策略，并用更宽环境类中的独立公平符号作上界。两项结论都依赖各自的假设，且共用任务设计，不能当成两份独立消费证据。

在同一个有理数计算器中重新实现四张表，读率、提交率、费用、负回报质量、入选配置数、增量和两种门槛均与并行结果相等。把 0.00379444 到 0.00389002 的差分开如下。

| 设置 | 自立即停止增加的 J 下界或精确值 | 新增部分 |
|---|---:|---:|
| 3636/4096 选择和定价，带保护量 | 0.00379444275353 | 基准 |
| 去掉保护量 | 0.00379444275557 | 2.04×10⁻¹² |
| 保持 115 组选择，只按 293/330 定价 | 0.00388961357576 | 0.000095171 |
| 用 293/330 重新选择，覆盖 116 组 | 0.00389002140158 | 0.000000408 |

两种正确率分别来自向下取整的行下界与理想对称解码器。条件正确率不高于公开可靠度 r 需要额外前提。反例是两个解码行均以 99% 概率输出零，同时真实零号比例为 99%，即使 r=0.9，平均正确率仍为 98.02%。两行中较小的正确率只有 1%。这个反例不影响并行固定的对称解码器，也不影响本分支的逐符号下界，但不能把任意不对称解码器的总体正确率一概限制在 r 以下。

[并行资格样本量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4b9c6ecf193de42bbf35fb0f309874f7911b45bb/research/cell_utility/budget159/service/SAMPLES.md)给出在方向未知、单次检验误开至多 0.001、目标检出 95% 和正确率 293/330 时的结果。最宽表的总体门槛需 41,450 个独立成功送达样本，逐配置门槛需 139,368,562 个。最窄表分别为 10,960 和 13,876。这里重跑并行的 7 个试验，roof、check、power、dual 四个输出逐字节一致。这是固定次数的另一项任务。[本分支序贯校准](CALIBRATE.md)对六个预定来源集合、两符号和所有前缀控制 5% 风险，未解决上述更严格的固定样本资格。

## 接入、迁移和系统风险

* [持久原生 Cell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4b9c6ecf193de42bbf35fb0f309874f7911b45bb/research/cell_utility/host/native_cell/journal/README.md)演示 SDK 教学改变下一次顺序，重启恢复及撤回重建。528 个已见查询上与手写多数逐项相同，比固定顺序多 7 次读取。本次重跑发布汇总测试通过，未重建该 Rust 服务。另见[本机延时](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4b9c6ecf193de42bbf35fb0f309874f7911b45bb/research/cell_utility/generation/lexical/repair/handoff/cell/sdk/corrections/bounded/live/agreement/restart/rolling/flex/latency/README.md)，128 项少 10 次查询，配对中位数仍慢 24.75 ms。
* [4,096 户迁移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4b9c6ecf193de42bbf35fb0f309874f7911b45bb/research/cell_utility/neuro_joint/student_teacher_liftfresh/README.md)的 49 个策略、三档预算共 147 个净分，本分支从命中、清单和详情计数重新计算并核对三个主配对。三笔预算四户航空与加零售先验同为 2,032 次正确，4,096 次持平。两笔预算下加先验多错 495 次，零次多对。复算以已公开的模拟表为限。
* [反馈选择编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4b9c6ecf193de42bbf35fb0f309874f7911b45bb/research/cell_utility/budget159/terminal/feedback/regime/README.md)的旧环境误开 1/128，新环境只开 51/128，未达到 0 与至少 96 的门槛。[八进程交易](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4b9c6ecf193de42bbf35fb0f309874f7911b45bb/research/cell_utility/neuro_joint/relay/direct_flight_mesh/README.md)虽核对 204 轮，跨端成交都要多等三个位置。[单端停供](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4b9c6ecf193de42bbf35fb0f309874f7911b45bb/research/cell_utility/neuro_joint/relay/direct_flight_withdraw/README.md)在 16 次原组排列里有 10 次存在令成交归零的单一来源。
* Chain [434d 清单](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e8cb6b5c8bbf857a66ae4a62854c2afe8c9021d2/qualification/trajectory-useful-learning/public_fit_next.md)新增 97 个路径与对象对，既有 60 项的互异匹配仍最多 31，排除旧快照后新增合格项为零。[四端备用图](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e8cb6b5c8bbf857a66ae4a62854c2afe8c9021d2/qualification/trajectory-useful-learning/circuit_failover.md)把停供处理为固定预测器之间的保留选择，给出随机与确定保证。该工作未计重新训练，也没有证明备用节点属于不同操作者。

并行[第十六次回归](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4b9c6ecf193de42bbf35fb0f309874f7911b45bb/research/cell_utility/recheck/COVERAGE16.md)的 3,864 个测试针对所选子树及其多个环境。其[跨分支统计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4b9c6ecf193de42bbf35fb0f309874f7911b45bb/research/cell_utility/recheck/DEC26_1653.md)为 5,907 和 434 个分支。此处列为他方的清单与重跑范围，未把它们纳入本分支的直接测试数。

将 PEER49 设为上述固定 Hepta 提交的 research/cell_utility 路径。

~~~bash
python3 -B peer_menu.py "$PEER49" | cmp - peer_menu.json
python3 -B -m unittest test_peer_menu
~~~
