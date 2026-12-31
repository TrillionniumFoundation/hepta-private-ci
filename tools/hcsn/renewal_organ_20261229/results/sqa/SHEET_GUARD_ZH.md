# 两套约束都只通过同一次改写

先在 [5d5b729d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5d5b729d9fcc777bf01302eda955b5b3c24d9a1a)锁定[协议](SHEET_GUARD_PLAN_ZH.md)、第一版、人工单项修复及评分要求。GitHub 额度耗尽时未向分支写入搜索程序，先在本地记录了[程序的字节身份](guard_source.json)再执行。时间由工作区记录，外部可核对的事前约束限于上述 Git 提交。仅 TRAIN，程序不接受任何其他分区。两组均参与版本选择。

**两条规则都把 what.lone_direct 从 10 改成 6，之后没有合格候选。** 起点 800 段 / 5565 问，终点 802 段 / 5571 问。两张表各增加一段，两组各增加三问。训练内无损不能替代未见表保持。第一版相对 g6 已有 107 段旧正确损失，这里只保护第一版及后续接受代。两条规则接受相同的策略，不能把相同成绩计为独立重复证据。

|规则及轮次|总候选|只要求第 0 组通过时|两组都通过|结果|
|---|---:|---:|---:|---|
|[safe 1](safe/trials_1.json)|192|5|1|第 8 号，零起|
|[safe 2](safe/trials_2.json)|190|3|0|停止|
|[guard 1](guard/trials_1.json)|192|9|2|同上|
|[guard 2](guard/trials_2.json)|190|6|0|停止|

首轮另一个可通过 guard 的候选是 owner 的第七个系数增加 4。此前人工发现的 anchor 改写在第 0 组符合 guard，但在第 1 组仅增加 15 段、损失 12 段，逐问增加 69、损失 36，首问净减 7，因此拒绝。在完整训练集直接看净改进会掩盖这项差异。

[真实重放和候选实现](sheet_guard.cjs)只跳过可见状态等价且当前地址不影响判断的时步。每条路径候选共对应 4,689,432 次对话步，实际重算 767,091 次，跳过 3,922,341 次。另有预建索引与每个接受方案的完整验证，不把节省的单步数当作同比例的运行时间。先按完整可见输入摘要排序取 144 段，起点和人工修复版各 192 个改动，[逐一与强制全算比对](sheet_guard_checks.cjs)，全部 165,888 步的输出序列和正误都一致，见[汇总](guard_checks.json)。[safe](safe/receipt.json)和[guard](guard/receipt.json)给出所有结果的承诺与参数身份。

~~~sh
node sheet_guard_checks.cjs "$TRAIN" | cmp - guard_checks.json
for M in guard safe
do
 node sheet_guard.cjs "$TRAIN" "$WORK/$M" "$M"
 cmp "$WORK/$M/receipt.json" "$M/receipt.json"
 cmp "$WORK/$M/v1_weights.json" "$M/v1_weights.json"
done
~~~
