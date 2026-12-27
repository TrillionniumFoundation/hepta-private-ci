# 08:00 UTC 分支清点和随后主干更新

[此前全量清点](UPDATE207.md) · [逐分支起止位置与文档](snap217.json) · [本轮联合结论](EVIDENCE_SPARSE.md)

2026-12-27 08:00 UTC，重新分页读取两个仓库的全部可见分支，与 06:59 清单逐名核对。两次均是 GitHub 分页观测，跨页没有原子快照保证。两仓各自清点时间相差约七秒。没有观察到新增或消失的分支。十一条向前移动，其余记录位置相同。

| 仓库 | 分支数 / 不同提交 | 前移 | 分支内提交数之和 | 路径变化 | 当前可读 Markdown |
|---|---:|---:|---:|---:|---:|
| Hepta | 5914 / 5910 | 9 | 174 | 1974 | 192 |
| Chain | 434 / 432 | 2 | 9 | 26 | 6 |

固定提交取回 198 处 Markdown，按内容标识去重为 177 个对象。按分支计数可能重复文件和提交。有一条比较达到 300 项路径上限，随即沿内容不同的树展开，访问 124 个目录对象，得到 997 项变化。重命名可能按旧路径删除与新路径增加分别计入。复算清单和逐项研读所有历史代码的范围不同。本次没有全平台构建。

08:00 时 Hepta 主干是 [48370c5](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf)，Chain 是 [660e56d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。随后再次查主干，至 08:28 UTC Hepta 到 [c56c787](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c56c787266bb3f56fc28bab0330014bd4688e9c8)，增加两笔提交、32 项路径、六处 Markdown，已另行读取并列在清单的 followup。Chain 主干未变。本研究分支在以上清点之后的提交另计。

## 影响工程判断的六项更新

1. 主干的[终端保护研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf/research/wsp_continuation_20261226_29b5/TENTH_BATCH_FINDINGS.zh.md)在 32768 个新模拟世界检验四个冻结候选。只允许在初始父动作已经提交的指定范围内改侧别，三个候选通过，B17 失败。本分支[从四表独立核对](TERMINAL_PAIRS.md)，并给出只用公开边际量可保证的比较界。相同目标上的直接编辑与 Adam 优胜关系仍未确定。
2. 后续[共享前向](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56c787266bb3f56fc28bab0330014bd4688e9c8/research/wsp_continuation_20261226_29b5/shared_root_forward/SHARED_FORWARD_RESULTS.zh.md)报告原、新预测在 6313200 个双精度字上一致。按[计时表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56c787266bb3f56fc28bab0330014bd4688e9c8/research/wsp_continuation_20261226_29b5/shared_root_forward/MEASURED_COSTS.public.json)及[全批结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56c787266bb3f56fc28bab0330014bd4688e9c8/research/wsp_continuation_20261226_29b5/shared_root_forward/FULL_RESULT.public.json)复算，32768 次表示、56142 次编码器、126264 次完整头与 524288 项等式的数量一致。原图 CPU 时间除以共享图 CPU 时间，B17 为 0.844314，BallDirect 为 1.021962，BallAdam 为 1.389218，FullMLP 为 1.427453，同时四候选为 1.446381。每项两模式各 512 次查询，次数与完整核对分开。共享让 B17 变慢。复用同批观察，没有新增世界，也没有测训练加速。
3. [另一研究分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/526eedf7faabd14385de19c157efadeb0360357b/research/seven_cell_robust_credit/STRONG_RESULTS.md)让 E6 与 Q46 用相同 HIA 提交规则。复核[公开三次检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/526eedf7faabd14385de19c157efadeb0360357b/research/seven_cell_robust_credit/strong_receipt.json)的 18 个方向，最小整数对数下界除以一亿依次为 1.62281126、5.98936150、13.26483920。阈值为 11，至 131072 对才通过。按[效果界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/526eedf7faabd14385de19c157efadeb0360357b/research/seven_cell_robust_credit/strong_bound.json)规定的计算顺序，用独立有理数程序从末次下界重建六组结果，最小平均收益、尾险减少、调用减少、J 增量下界依次为 0.000264907929、0.000065997911、0.061343943973、0.000895797078。1048576 份条件分布、3837974 次 HIA 动作属于原分支的条件路径计算。它支持固定终止规则下策略仍有额外作用，不能据此把作用全部归给 HIA 或宣称实现自动进化。
4. [四个训练端迁移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eaf71c9c0137b1beeff72786551e254941290631/research/cell_utility/recheck/MASSIVE_TRANSFER.md)在第二批的 15 种可用状态上相对全选多答对 25 次，但实际切换的 17 条边中 15 条有语言退步。配合 Chain 的[有限表选取](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d4f18d84d50074dcee916afb3a66c7fbae2bed09/qualification/trajectory-useful-learning/ROLLOUT.md)和[配对判据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d4f18d84d50074dcee916afb3a66c7fbae2bed09/qualification/trajectory-useful-learning/PAIRED_ADMISSION.md)，本分支另外对三位教师运行上游模块，并分别检验[允许暂不采用](WAITING.md)及[随机采用](ARRIVAL_RISK.md)。训练端与教师分组含义不同，计数不能相加。
5. [在线记录复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eaf71c9c0137b1beeff72786551e254941290631/research/cell_utility/recheck/MASSIVE_LIVE_CONTROL.md)对 2136 项缓存动作完成独立重解，三个教师的新前向次数均为零。[另一分支的批量读取](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/526eedf7faabd14385de19c157efadeb0360357b/research/seven_cell_robust_credit/SETTLE_CHAIN.md)在两台机器上通过局部计时条件，限制是五次读取需事前整体决定。服务中断下的最终消费和付款仍需独立验证。
6. Chain 的[固定 AArch64 算术](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e4ac30788ab2a9f9e3d7d42ef3dae6e65a05d2f9/hia/qualification/binary64-standalone-aarch64-direct-v1-20261227/README.md)和[独立标量复核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e4ac30788ab2a9f9e3d7d42ef3dae6e65a05d2f9/hia/qualification/binary64-standalone-twelve-scalar-v1-20261227/README.md)补充了受限实现的证据。它们不自动赋予学生版本、数据来源或支付资格。

## 重算公开表

[共享前向核对](shared_recheck.py)与[同终止规则核对](matched_recheck.py)使用固定的公开数值投影。分别传入上述 shared_root_forward 和 seven_cell_robust_credit 目录可从原表再提取。这里检查数值、标识、公式及计数，未重新执行其他分支的原始模型、随机生成器或 HIA 工作负载。时间和质量仍受各项原协议的限制。

~~~sh
python3 -B shared_recheck.py "$SHARED" | cmp - shared_projection.json
python3 -B matched_recheck.py "$MATCHED" | cmp - matched_projection.json
python3 -B shared_recheck.py
python3 -B matched_recheck.py
~~~
