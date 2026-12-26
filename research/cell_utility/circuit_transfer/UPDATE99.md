# 23:00 UTC 两仓增量核验

2026-12-26，接[22:30 记录](UPDATE94.md)。[观察点](snap99.json)与[复算](scan99.json)均逐分支核对。两个主干保持原值。两次抓取按仓分页，活跃写入可落入下一轮。

| 仓库 | 分支 / 不同头 | 移动 | 向前提交 | 变更路径 | 新增或更新 Markdown |
|---|---:|---:|---:|---:|---:|
| Hepta | 5,910 / 5,906 | 7 | 172 | 640 | 95 |
| Chain | 434 / 432 | 4 | 16 | 203 | 14 |

没有增删分支。上表按移动分支相加，可能有重复路径或提交。复算了 109 份文档的 Git 对象身份，共 708,471 字节。另以[十四份公开对象](source99.json)作[数值核对](review99.py)，见[结果](review99.json)。只复核指定数字和关系，未重跑这些分支的原始训练作业。

## 继续改权重的收益有多少

[TicketTalk 冷启动](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d757f30ba052e986a71b975fce97fa124d526ee4/research/cell_utility/ticket/COLD.md)及[整段偏置](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d757f30ba052e986a71b975fce97fa124d526ee4/research/cell_utility/ticket/INTERVAL.md)的 17,681 段、176,861 个决策。核对三次初始化、16 批、五种模型的 240 个比较位置，合并前十五批到达时分数。另重算 33 种宽度与训练设定的四文件成绩，六个主比较均未通过非劣检验。

| 起点 | 不校准时增量解相对固定解，位置 / 整段 | 给增量解加偏置，整段 / 误调用 | 两者校准后增量解多对 | 增量解每批事后最优 / 单遍 BP |
|---|---:|---:|---:|---:|
| 41 | +193 / −51 | +723 / +5,958 | 28 | 2,929 / 3,124 |
| 83 | +553 / −18 | +786 / +7,087 | 43 | 2,796 / 2,843 |
| 127 | +311 / −35 | +852 / +7,361 | 63 | 2,832 / 3,016 |

事后上界只覆盖给“不调用”类加一个共享偏置这类解。它小于实际单遍反传，不足以主张同质提速。误调用代价相对于每次新增成功的盈亏平衡点分别为 241/1986、786/7087、852/7361。这里使用示范历史，误调用是预测分类，未执行任何购票交易。

[E6 参考修复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f526b662b61795e1a74948a322ebb6ade43135a/research/wsp-3331bda-20261226/circuit_e6/README.zh.md)和[逐层精度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f526b662b61795e1a74948a322ebb6ade43135a/research/wsp-3331bda-20261226/numeric_e6/README.zh.md)报告在明确的单错模型中，有连续输出时可恢复 64 项。在逐层低精度条件下，即使输出格式相同，原算法的恢复数也能降到 0。这两项只读报告，未计入数值复核。植入错误恢复与新任务训练是不同问题。

## 连接哪些 Cell

* [四端互教](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0603a79e87bbad2109203d5b5dfe9c7f80ef80e2/research/cell_routing_20261226/PEER_TEACHING.md)与 [Chain 传播复核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c17c178d25b1685382642c0a6ba0bb3148758f7c/qualification/cell-routing-20261226/RELAY_VALUE.md)。重加八组接收记录与十轮流量。相对本地教师，4,096 项中从 4,032 提至 4,070，教师查询从 64 降到 26，增加 4,064 逻辑字节，最终重测同为 8,192。计时点会改变收益。
* [三进程共享反馈](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d757f30ba052e986a71b975fce97fa124d526ee4/research/cell_utility/neuro_joint/student_teacher_crossonline/README.md)。逐端、阶段和分布累加结果一致，重新计算 128 场活动的精确单侧二项尾部。三种排序共享比本地多对 282、274、257，比冻结表少对 1,179、1,269、1,184。仍不能为反馈的附加成本提供依据。
* [五个来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d757f30ba052e986a71b975fce97fa124d526ee4/research/cell_utility/ticket/ATTRIBUTION.md)。四种指标各核对五方的 120 个顺序分布。合并的整段差值 −5，单移除之和 −10，顺序均值中两方为正。当前分支的[独立 SDK 实验](SDK_STUDENT.md)和[Chain 计价](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/2d2f8c2f765df2f8be830514fe0566a336fe9bda/qualification/trajectory-useful-learning/circuit_transfer/SDK_VALUE.md)进一步区分互补与重复信息。

## 交付和系统边界

[七 Cell 串行时限](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f83e679b5d5fd80d632327045bee056803a05961/research/seven_cell_robust_credit/DEFERRED_RELEASE.md)按外部计时的四批各 8 个进程，4 秒内分别完成 7、8、8、7 项，任一项超时就不能认定全部及时。最慢约 4.676 秒。

[Chain 扩大接收端页缓存](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/58fe0fa3ee06dce55c7d0444ca01b98e51f2936d/tests/experiments/v10b_receiver_pager/README.md)。复核八组的计数范围和六种相对比值。320 步的磁盘 268.87 毫秒间隔下，超过计划六秒的从 67 降到 0，及时正答达到 51,200。换回 160 毫秒，磁盘 159 降至 140，内存 143 降至 131。缓存改善没有消除增长中的历史复核成本。[提供程序集成报告](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/58fe0fa3ee06dce55c7d0444ca01b98e51f2936d/tests/experiments/v10b_provider_interop/README.md)另列出 190 项通过及 1 项忽略，仅阅读摘要，不据此推断真实多运营方准入。

沿用以往 AUDIT_STEPS，增加 recheck99。按 snap99 和 source99 将文档与数值文件放入 delta/提交/仓内路径，list0 与 list1 为当时各分支原清单。以下测试同时包含上轮和本轮，本次带全部对象 6 项通过。

```sh
python3 -B scan_steps.py "$AUDIT_STEPS" 88 94 99
python3 -B review99.py "$AUDIT_STEPS"
python3 -B -m unittest test_scan94 test_scan99
```
