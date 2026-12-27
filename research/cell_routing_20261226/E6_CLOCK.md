# 五臂时钟门的边界与可节省的调用数

在[主线 0767cb07](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0767cb0774c4ef2829f6b432d2f503ae95d9851e/research/wsp_continuation_20261226_29b5)的第二批世界上，若路由器能预知样本属于 IID 还是 OOD，组内只按固定概率选择五个策略之一，而且两种评估分布的合并均值都不得降低，那么**每个世界最多能保证少约 0.006043 次任务调用**。把组别也去掉，则任何非零的新策略占比都会降低这批世界的平均收益。这个事后上限不涉及能根据具体状态选动作的控制器。

[公开数据复算](e6_clock.py) · [每项差值和界](e6_clock.json) · [测试](test_e6_clock.py) · [第一批世界](E6_PRICES.md)

## 主线提供的观测

跨 512 个 IID/OOD 对，五个策略各在 learned 与 independent 两种 law 下产生完整条件分布，合计 10,240 个。新增两臂在第 4 时刻调用对应候选，其余时刻由 E6 输出。没有再次更新权重。表中使用改善方向，均值和 J 为候选减 E6，风险与调用为 E6 减候选。J 是均值减四分之一尾部风险再减百分之一调用数。

| 分布 | 策略 | 均值 | 少用调用 | J |
|---|---|---:|---:|---:|
| learned | Direct | −0.002711 | 0.169994 | +0.000719 |
| learned | Adam | −0.001829 | 0.060351 | −0.000596 |
| learned | 门控 Direct | −0.001134 | 0.021291 | −0.000699 |
| learned | 门控 Adam | −0.000815 | 0.009568 | −0.000593 |
| independent | Direct | −0.002978 | 0.169966 | +0.000453 |
| independent | Adam | −0.001969 | 0.060346 | −0.000744 |
| independent | 门控 Direct | −0.001175 | 0.021274 | −0.000732 |
| independent | 门控 Adam | −0.000840 | 0.009565 | −0.000613 |

两种 law 都是 IID 的门控 Adam 相对 E6、OOD 的门控 Direct 相对门控 Adam 通过经验联合检查。30 项预定比较共 4 项经验通过，0 项通过有限样本联合门。上述表格中两项未门控策略分别相对 E6 的数是用各自五臂汇总另算的，不能多算成预注册比较。每个分布只有 512 个独立配对单位。这里只检验公开的区间算术、判据、预算和绑定，无法从公开资料还原未发布的逐世界概率和配对矩。

## 从组内固定选择的上限看所需的选择性

设 a、b 分别为 IID 和 OOD 上使用任一非 E6 策略的概率。每组内策略选择与具体世界独立。令 x 为 IID 上所有非 E6 策略相对 E6 的均值改善上界的最大值，y 对应 OOD。由于 x 为正而 y 为负，不降低合并均值要求 ax+by 至少为零。learned 要求 b 不超过 a 的 4.5512%，independent 要求 b 不超过 a 的 5.5824%。若还要求 OOD 单独不退步，就必须令 b 等于零。

更精确的调用数问题按两种 law 中较小的节省量计。两组五选一构成 25 个确定性方案，随机选择是它们的凸组合。把 learned 均值增量记为 m，把 independent 的调用节省记为 c。对任何非负系数 t，保证的节省量不超过 c，也不超过 c+t m。程序用每项的有理数上端点，让 IID 选择 Direct 或门控 Adam、OOD 只选 E6 的两项相交，得到 t 约为 64.567866。验证其余 23 项都不超过此交点。由线性性，对所有混合也成立。

反向用下端点，在 IID 选择约 2.876808% Direct 和其余门控 Adam，OOD 使用 E6。两种均值的下界均非负，较小的调用节省量与上述上界相差不到 4×10⁻²⁷。共同的向外取整区间为 [0.006042858535, 0.006042858536]。完整比例、两种均值和调用下界、对偶系数与 25 个松弛量都在 call_saving 中。十进制显示比例不可代替原分数。这里没有给混合后的风险或 J 发合格证明，混合分布的尾部风险不能直接按分组风险平均。增加这类准入门只会保留或缩小可行集合。

## 原生门检查与运行范围

公开收据中，13,342 次父模型与 2,048 次子模型检查合计 15,390 次。每个预测比较 53 个存储字，其中 50 个独立值。另有 66 次额外前向。HIA 按时刻选择角色，同一状态选择同一模型可比较整个预测。若第 4 步改变动作，后续访问状态也会改变。这里没有独立读取 255 个资格观测或私有的完整预测对象，公开文件只允许核对数量、绑定和已有结论。

外层条件分布循环 CPU 10.775555 秒，按臂计时的和为 10.759405 秒。嵌套计时之外另有 0.016150 秒 CPU 和 0.008130 秒墙钟，来自[执行器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0767cb0774c4ef2829f6b432d2f503ae95d9851e/research/wsp_continuation_20261226_29b5/clock_scope/fresh_five_clock_v4.py)两层计时的范围差异。Actor CPU 2.119987 秒，原生门 CPU 0.022298 秒，重复前向 CPU 0.002950 秒。这些都包含在外层评估，不是训练耗时。共享缓存也会影响不同模型的先后耗时。

## 重放

对该提交 29 个改动对象核对 Git 内容标识。重新运行三项研究的预算程序并逐字比对，另用有理数从最高项往下求和得到同样的指数级数下界。在固定研究、正确采样、无隐形重启及各组推断条件成立时，三项各分配 1/60，合计 1/20。此处只核对条件预算，不表示第三项已经完成或任何模型达标。

把 study 指向上述固定提交下的 research/wsp_continuation_20261226_29b5，CLOCK_DATA 指向空的临时目录。只需标准库。

~~~bash
set -eu
export CLOCK_DATA
cp "$study"/clock_scope/audit/{CLOCK_NATIVE_PUBLIC_RECEIPT,CLOCK_RUN_PUBLIC_RECEIPT,INDEPENDENT_CLOCK_AUDIT.public}.json "$CLOCK_DATA/"
cp "$study"/clock_scope/audit/observed/{EMPIRICAL_POOLED_ENCLOSURES,GATED_ADAM,GATED_DIRECT,PAIRED_STATISTICS}.json "$CLOCK_DATA/"
cp "$study"/model_fosd/{verify_three_study_error_budget.py,THREE_STUDY_ERROR_BUDGET.json} "$CLOCK_DATA/"
python3 -B "$CLOCK_DATA/verify_three_study_error_budget.py" --output "$CLOCK_DATA/rebuilt.json"
cmp "$CLOCK_DATA/rebuilt.json" "$CLOCK_DATA/THREE_STUDY_ERROR_BUDGET.json"
python3 -B e6_clock.py "$CLOCK_DATA" | cmp - e6_clock.json
python3 -B -m unittest test_e6_clock
~~~
