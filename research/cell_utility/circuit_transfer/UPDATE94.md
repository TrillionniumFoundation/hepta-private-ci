# 12 月 26 日 22:30 UTC 两仓复核

[22:00 起点](UPDATE88.md) · [12 条变动分支](snap94.json) · [分支复算](scan94.json) · [十个补充对象](source94.json) · [数值复算](review94.json)

GitHub 分页在 Hepta 22:30:14、Chain 22:30:04 UTC 读完。两个可见分支名集合均未变。主线还是 [26eb2d6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/26eb2d635916be55600fdd1c47cc4d07d24e2805) 和 [660e56d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。独立分页与逐段替换的全表一致。以下含本研究分支，按分支区间计数。前后两仓读取无事务保证。

| 仓库 | 可见头 | 不同提交 | 前移 | 区间提交 | 变化路径 | Markdown | 字节 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hepta | 5,910 | 5,906 | 8 | 141 | 665 | 80 | 518,665 |
| Chain | 434 | 432 | 4 | 21 | 270 | 22 | 121,544 |

本轮核对所有上表正文对象，并从十份结果重算以下五项。不把计数复算当成重新运行上游训练、外部验收或全仓构建。

## 回放、校正和付款

* [TicketTalk 连续学习](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d17f7ec1ac7d8fa378fa90f3da520c6322467e3f/research/cell_utility/ticket/STREAM.md)用 9,411 段去重模拟到达的对话，94,188 个位置，33,859 个调用。重加逐文件计数和重算前后的对照，同时对上初始和更新后的逐次记录。只做一次离线读出转换就分别多对 46、22、26 段。再做八轮增量更新各少对 2、3、2 段，调用少对 21、19、35 次。八次更新头的墙钟和为 0.154、0.244、0.155 秒，不含初训及第一次扫描。三组继续训练新端的 BP 都胜过增量头。给旧模型换读出和采购新端材料的价值要分开。
* [脚本工单的主动求助](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07e74b8e94fbb29cc1d6f8b7679a0adda7343f4e/research/cell_routing_20261226/TICKET_ONLINE.md)与[独立退出归因](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5ffdca2d48d989f57a1f8ad65f85c47484817903/qualification/cell-routing-20261226/ONLINE_VALUE.md)。把每个并发的八条流按三份种子重建查询数，结果为 48、60、153、519，相应 1,536 次在线会话成功 1,488、1,476、1,383、1,017。三种种子共享来源安排。长组合四种能力集合的增量是 0、0、149、256，交互项为 107。各有一个来源时退出损失相加为 363，远大于真实增加的 256。两类都有替代者时，单个退出的损失为零。复算四个面板乘 19 种来源数量的退出、分组均分交互、随机次序三种记账。A 类有 m 份、B 类有 n 份等价来源时，随机到达下 A 获得交互的 n/(m+n)，因为第一个到达者为 B 的概率恰为该值。重复提交改变获得份额，不能由此确立独立身份。
* [本线的既有本地模型](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1549f5fea02947dd9209783675f1d10e2dd0c37c/qualification/trajectory-useful-learning/circuit_transfer/REUSE_INCUMBENT.md)同样强调替代方案。假设接收端已拥有 32 回合训练的 B 头，A 采购即使训练免费，彩信 o4 到 GPT 仍落后 0.618 点。须按接收方真实基线记账。

## 算术、迁移及服务

* [Chain 同一 HIA 合约的列宽](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/001921d58a44ec9e336dc50bbebee3637dea12a8/qualification/trajectory-useful-learning/hgm_block.md)逐轮加总计时并重选中位数，八列胜出。[Hepta 在 16 份数据上的接入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d17f7ec1ac7d8fa378fa90f3da520c6322467e3f/research/cell_utility/ticket/BLOCKED.md)从 10.931 原生秒到 5.080 秒，16/16 份减少。含结果解析从 12.535 秒到 7.293 秒，15/16 份减少。NumPy 加求解约 0.415 秒。保留数值库对照。本分支另做了[四端实测训练调度](DISPATCH.md)，两个不同门槛也可能对现有请求给出相同行为。
* [E6 更新的坐标变换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cf7b122c9843ac7d9fc867999818d5c95b1616bf/research/wsp-3331bda-20261226/transfer_e6/README.md)在正常和压力组按原下标直接相加的局部错配率为 11.499% 和 9.994%。复查两组各六套归档编辑对应的带符号重排，计划改变为零。条件是同一函数的带符号重排关系。没有由此得到独立训练模型的对齐方法。
* [延长 Chain 服务窗口](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5bb5de8be1d071592a4e4a31f48d33b9f52401d1/tests/experiments/v10b_reserved_horizon/README.md)，按原定到达截止和六秒预算，160 毫秒间隔前 160 项两次均无超期，240 项时已超 70、63，320 项时超 150、143。核对五次运行的分段单调性与最终计划、就绪、执行数。不能用较短样本给较长运行担保。[WAN 范围](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5bb5de8be1d071592a4e4a31f48d33b9f52401d1/tests/experiments/cell_v10b_writer_reopen/WAN.md)仍明确没有多运营方验收。

另据[三种 Cell 的跨服务迁移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d17f7ec1ac7d8fa378fa90f3da520c6322467e3f/research/cell_utility/neuro_joint/student_teacher_crosscell/README.md)，十项单侧下界均未过线。[列举来源混搭](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d17f7ec1ac7d8fa378fa90f3da520c6322467e3f/research/cell_utility/neuro_joint/student_teacher_crossmix/README.md)有两组双教师胜固定留户路由，换强单教师比较又落后。[常驻评分进程](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1567ab71dc619396e573c0f6b1d2de610552baa0/research/seven_cell_robust_credit/SETTLE_RESIDENT.md)报告两机缩短执行时间。以上三项本轮仅读取报告。

## 复核

按前轮准备 AUDIT_STEPS 目录下的 recheck82 和 recheck88。本轮仓内路径按 snap94 中的 to 和 docs 放入 recheck94/delta/提交/路径，补充十份对象按 source94 的提交、路径、Git 对象排列。当时各自独立的分支列表可以用 list0 和 list1 放进所在轮目录逐名检查。当前带原列表三项测试通过。

```sh
python3 -B scan_steps.py "$AUDIT_STEPS" 88 94
python3 -B review94.py "$AUDIT_STEPS"
python3 -B -m unittest test_scan94
```
