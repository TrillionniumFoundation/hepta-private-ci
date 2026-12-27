# 01:38 UTC 增量复核，区分不同的拟合、迁移与采用记录

相对 [01:25](UPDATE133.md)，12 月 27 日 01:38:26 至 01:38:35 UTC 分页清点 5,910 个 Hepta 引用和 434 个 Chain 引用，6+2 条变动，未见新增、删除或主线变动。比较计数为 58+4 个提交、203+27 个路径，核对更新文档 47+6 篇共 320,029 字节。包含本研究线，分支之间可能有重复提交。本轮从 [17 个已发布对象](source139.json) 复算下列数值与判据，没有运行上游 GPU 训练、节点或发布流程。

## 哪个编辑在新环境中失效

[E6 模拟研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a01a26b8656f3aff3298ebb5dba9bd4ea84aa6cf/research/wsp-3331bda-20261226/fp_robust/README.zh.md)包含多次求解。三次翻转的版本与直接迁移的首个版本必须分开。用 benchmark、holdout、construct、release 的同一基础 E6 摘要和不同种子对照，观测水平为 1。

| 试验 | 可核对结果 | 可作的推断 |
|---|---|---|
| 首轮 192 个环境直接拟合 | 两个终点，变动二范数 0.46423，两种规律下 ΔJ 分别为 +0.000201 和 +0.000402 | 这个首轮方案在两项已知规律上有效 |
| 同一首轮方案直接迁往 512 个环境 | 49 个环境行为发生变化，41 个决策时序不同。ΔJ 为 −0.000468 和 −0.000923 | 方案被拒，退回基准后两项变化均为零 |
| 在 192 个环境的追加构造 | 三个终点，单纯形解的变动二范数为 0.51442 | 与首轮不同，不能把上一行的 41 个时序变化归因于此解 |
| 在已经看到的 512 个环境上重新求解 | [准入记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a01a26b8656f3aff3298ebb5dba9bd4ea84aa6cf/research/wsp-3331bda-20261226/fp_robust/RELEASE.md)中直接法与梯度法选中的六个终点及行动摘要一致，两个方案均复原 49 个数。共同增益下界 0.000073138 | 证明给定证据下可重新构造，缺少对下一批未知环境的验证 |

同一留出面板不用重新拟合、只按每个终点重新计算的稳健规则在两种规律下 ΔJ 分别为 +0.000198 和 +0.000996。它使用了第二环境的约束。单个写入方案不能默认继承该保证。复算包括按原始 J 相减、原始整数分数的比值核对、证书行集合及恢复标志检查。未重新求解所有区间证书。

## 更换损失与路由条件

在同一 1,004 段公开会话中，[先判是否调用再判类别](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/681b97a2c9f9d1fb4f0040222be5eb0bddca26b7/research/cell_utility/action_transfer/CONDITIONAL.md)没有解决顺序错误。[只优化读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/681b97a2c9f9d1fb4f0040222be5eb0bddca26b7/research/cell_utility/action_transfer/MAJORIZE.md)把三个起点的整段完整命中提高了 49、49、46，仍低于原普通八遍反传。该方法的 64 步包含读出梯度，不能归类为一次直接编辑。[缩短至 16 步](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/681b97a2c9f9d1fb4f0040222be5eb0bddca26b7/research/cell_utility/action_transfer/ACCEL.md)在三个种子均降低了训练时间，同时再失去 4、6、3 段。

| 种子 | 原解析 | 条件分解 | 64 步 | 加速 16 步 | 普通八遍反传 |
|---|---:|---:|---:|---:|---:|
| 41 | 128 | 117 | 177 | 173 | 181 |
| 83 | 124 | 120 | 173 | 167 | 187 |
| 127 | 120 | 121 | 166 | 163 | 183 |

[文本对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5e224c9f11defdbd80b46e91d429c0eadc1f67e/research/cell_routing_20261226/LEXICAL_ROUTE.md)在两个 512 题面板逐项计分。决策分支保持不变时，添加背景仍令通过数从 186 降至 134，额外调用 319 次，给定价格下净分少 120,433。模型内部如何使用信息和选择哪个模型是两个独立问题。[冻结方案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/681b97a2c9f9d1fb4f0040222be5eb0bddca26b7/research/cell_utility/neuro_joint/relay/direct_compose_exit/README.md)与[按需取回终态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/681b97a2c9f9d1fb4f0040222be5eb0bddca26b7/research/cell_utility/neuro_joint/relay/direct_compose_needed/README.md)的分派、应答、写入数一致。固定次序下多数策略的航空字节从 315,421 下降到 147,088，零售从 611,918 下降到 446,528。[把等待前移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/681b97a2c9f9d1fb4f0040222be5eb0bddca26b7/research/cell_utility/host/variants/defer/README.md)节省 22 次本机读取，额外净省 0.19 分，和不查相比仍为 −1.56 分。

## 采用次数不等于模型提升

[Chain 本机模拟](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/2b03359605f0cc50801c28fc16fd1ca22f3141d5/tests/experiments/v10b_utility_controls/README.md)五次尝试的操作数、分数相减和输出键分别重算。四次采用事件只有两个不同的被采用输出。八个候选中，5 和 6 号的活动映射与相应基准相同，三个面板上的主比较增损均为零。八个都未通过最初的模型门槛。独立采用、普通 Hepta 入口和公开奖励权均为假。[传递记录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/2b03359605f0cc50801c28fc16fd1ca22f3141d5/tests/experiments/v10b_campaign_accounting/README.md)108 项等于缺席 63、已确认 9、未知 36，不能将未知记成已交付。

[端点](snap139.json) · [增量](scan139.json) · [结果](review139.json) · [复核程序](review139.py) · [变动拒绝测试](test_scan139.py)

```sh
python3 -B scan_steps.py "$AUDIT_STEPS" 88 94 99 105 110 115 124 130 133 139 | cmp - scan139.json
python3 -B review139.py "$AUDIT_STEPS" | cmp - review139.json
python3 -B -m unittest test_scan139
```
