# 单因素消融：移除额外 reference 范数 cap

本事件在既有失败和下界已曝光之后，独立检验额外reference头范数cap对同一有限构造的影响。不是盲试、失败续跑、调参重启或目标搜索。

## 唯一科学变量

保留同一目标文件 `a1216e0fa98b2c652fa43a3357cc5084e769db2a8ae864c16d89f973ed76e06c`、同一R3 Q初值、R3 Belief49、目标/路径16比较、原19,943比较、原trust及parent头半径4。Dykstra从零校正开始，仍200sweeps/90秒；guard、inward ball、停止容忍、完整投影函数、数值profile和原Actor验证器不变。没有复用前一末迭代或校正量。

唯一改变是Q球：从 `R_ref,Q² = ‖theta_ref−theta_parent‖² − ‖Belief_R3−Belief_parent‖²`，改回原任务允许的 `R_original,Q² = 16 − ‖Belief_R3−Belief_parent‖²`。

两者以同一parent为中心，扣除同一固定Belief范数。对应地，原精确checker仍计算reference范数指示量，但该指示量不再是拒绝门；原比较、trust和半径4仍全部必须通过。这是同一cap因素在提案与验收两处的一致移除。

## 不变项与预算

137输入14,403,511字节和数值profile与对照逐字节相同。两次构造均affinity `[0]`；相对更早R3的 `[0..8]` 差异仍公开。`project_once`、原Actor/精确checker/区间函数/DAG代码逐字节相同。完整差异见 `CAP_ABLATION_SOURCE_DIFF.patch`，机械核对见 `SOURCE_DIFFERENCE_REVIEW.json`；其余改动仅为事件身份、成本和说明标签。

保持同一360秒设计预算，扣除共享筛查5.885241745秒，进程科学数值预算仍354.114758255秒。筛查不重跑，累计账本只计一次。前一构造56.727321334秒和下界2.123200285秒完整保留。

## 价值和数值门不放宽

固定Belief后的原精确半空间、terminal区间和clip-free trust不变。只取首个数值可行点，失败末迭代不成为候选。保存重读F64后，只做一次原精确检查：19,959比较、16,404trust、1半径，共36,364项。

通过精确门才允许一次原Actor13,452状态及66双law DAG。所有实际动作reference-safe；目标动作和祖先/正概率路径兑现；固定Belief、上游和terminal输出字与R3一致；全部26,904个state-law非降；预选root/law严格增加。同步报告parent/v1差异，不用均值代替逐状态门。

有限DAG中，共同安全动作的非负优势通过逆拓扑归纳保证价值非降；保留的正概率路径将严格优势传播到根。仍以全DAG实际值验收。该论证不需要头范数不超过reference，因此移除额外cap不改变价值安全条件。

## 结论范围

若新事件通过而对照失败，只能报告在同目标、起点和有限预算下移除cap改变了这次执行结果，并报告实际头范数是否超过旧cap。不能因此证明旧cap下数学不可行。若再次失败，也不能证明cap毫无影响或整个权重目标不可行。任何门失败完整保存，不重启、不换目标。

仍是原33个暴露Joint196世界，无fresh OOS、current Trader、frozen2288或新NDU均值结论。没有训练、反传或live修改。候选若存在，泛化仍需另行冻结的数据评估。
