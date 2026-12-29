# 支配与精确复用：建议先实现的独立版本

本文件是实施计划，不是 callable 求解器；0科学执行。原向量 reference、旧首轮结果及 original driver 均不修改。所有优化须在新目录/新profile中明确源、环境、失败和ledger合同，再由root发布后第一次资格。

## A. 第一片保留完整逻辑枚举

建议版本先只加入 numerical backup 缓存与完成后的选择索引，保持原 model准入、全部Fraction运算、每个逻辑候选、原virtual ordinal、cap和完整对象注册表。不要以这两项优化宣称frontier指数复杂度消失。

### NumericalCacheKey

同一 owner 的key绑定：

- 整个model/profile/driver源身份、执行环境和舍入合同；history/action身份。
- 原精确p的分子/分母以及两个支持位；不使用仅有float(p)的key。
- 八个特征的F64原字、实际系数及其raw字段/盒/当前fee的F64原字。
- 正位child utility的F64原字；名义零位固定None。风险可能但名义零的完整child对象仍属于实际witness。

缓存值是已经完整通过原数值资格的不可变Step/diagnostic及扣费后值。hit只复用纯数值结果，不复用Selection/风险向量/父子对象。所有原逻辑准入照旧，首次失败立即终止整次编译并保留已付前缀，不缓存失败然后跳过。

新ledger必须区分logical_backup_requests、actual_kernel_attempts、actual_kernel_completed、cache_hits以及每个hit指向哪次成功miss。旧Record ordinal和逻辑配额继续由原 reserve次序产生。没有真正发生的kernel不得填成实际调用。

### SelectionIndex

编译完整成功后，为各history创建只含原Record引用的索引。允许删除r，当同history存在s满足每个Fraction矩不大、整数work不大，并且F64 utility更大，或数值utility相等且原ordinal更小。

这条规则仅优化 `_best` 查询，不把utility排序传播到祖先。所有原Record对象留在 owner._records，全部父组合留在原frontier，显式baseline、follow_visible和replace_child仍使用真实原对象。对每一个查询向量/余额/minimum_utility，返回的胜者对象应与原完整索引相同。

## B. 构建期删枝是后续另一片

保守的同历史关系为utility原字完全相同、逐law矩不大、work不大。若要求原root胜者身份，代表还必须具有更小的原完整类ordinal。代表链必须严格降序，不得把被删ordinal转移给另一策略。

必须额外解决：

1. 原虚拟ordinal的无剪枝组合计数与rank，含会被遍历但无完整父组合的child记录。
2. 任一候选失败即全次失败的原合同。风险值较小不等于Fraction位长不增；未调用kernel不能被登记为已通过数值门。
3. baseline/已签发selection/实际parent-child witness的生命周期。不能靠删除注册表、重新签假token或任意callback解决。
4. 如果按保留记录而非原全部逻辑记录计20000配额，这是新的资源合同，不能与旧参考的准入/失败身份混为一谈。
5. 若重组父witness不再已有，必须采用明确的新owner组合接口，保存实际调用、复验完整风险/work/NDU及parent/event来源后签发。

## C. 限定的资格目标

新完整源发布前不运行。后续资格只核新机制：相同key的字节返回及真实hit计数；p与1-p的稀有尾不能因float键碰撞；+0/-0不隐式合并；风险名义零child仍保留；按原ordinal的root选择身份；同值较晚代表不能冒称保持原早策略；原失败前缀及Fraction资源门；跨owner和假parent/event继续拒绝。

如果后续实现真正构建期剪枝，需新增与之匹配的完整小策略oracle及虚拟ordinal证明/检查，而不是重新把旧14模型首轮称作新资格。当前没有指定新的样本集、运行次数、数值容限或效果阈值，也没有做任何调参。

## D. 可交付与不作的结论

第一片可以交付精确数值复用、查询返回同一实际策略、单列实际成本与logical成本；需要实际benchmark才可声称节省时间。它不承诺减少全部风险向量/原件数。

数学 Pareto 条件在同历史固定 posterior与原2*A*R<1实数域成立。当前128步F64求根没有全域机器单调证明；近似相等、Decimal单例或局部导数正不能代替它。最坏2^N风险反链仍在，不能把这份证明称作全部可扩展性已经闭合。
