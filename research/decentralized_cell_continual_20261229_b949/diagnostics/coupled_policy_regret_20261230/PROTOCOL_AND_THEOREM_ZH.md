# 同一行动与同一环境下的子树遗憾递推：前瞻冻结

## 目标与基线

实际通过的direct-value源为9577aed9ef916eb8651dd1f348337694da48c491；Actions52851541509已完成1560/1560检查。T04完整策略没有任何行动选择分歧，实际遗憾为0，但root价值区间仍宽，旧direct regret为0.9660876118924484868。这个差来自同一不确定环境的上下界被分别取极端。本后继保留原policy、critic、q、E正负和所有valuebounds，只改遗憾上界的组合方式。

## 精确条件和证明

沿用M4共同域、原固定参数、完整固定策略pi、每个行动同一个实际转移律和同一个实际fee、终端同一个真实payoff。所有law满足绑定的原critic矩与真实有限child支持条件。最优值和pi值在同一环境比较。原算子B_a(x)=h逆(Phi_p_a(x)-fee_a)坐标单调，sup Lipschitz常数C=1152921504606846976/1170215327175949681。

设子树R_j已界住V*_j-Vpi_j。固定一个node：
V*-Vpi=max_a[B_a(V*children)-B_pi(Vpi children)]。
对选定行动本身，同一p和fee在两边一致，故该项至多C max_selected_children R_j。不能在这一项人为加qhi_pi-qlo_pi，也不能直接置0而遗漏下游策略差。

对于未选行动a，插入同一frozen critic并使用原单侧误差：
B_a(V*)-B_pi(Vpi)
<=qhi_a-qlo_pi+C max_children_a Eplus+C max_selected_children Eminus。
令K为所选行动子树遗憾项与全部未选行动项的最大值。所选项非负，所以K非负。输出R_i=min(原direct遗憾界,K)，终端R=0。两项都是合法上界，故取min安全。对所有节点归纳可得合法的root上界。完全没有行动选择分歧的整棵树递推得到严格0，与价值或law的不确定性并不矛盾。

## 固定算术和资源

所选项用ceil(C_hi*Rmax/2^256)；Rmax=0时必须精确0，不附加通用epsilon。未选项复用原未截断upper_errors[a]+lower_residual+v.lo-v.hi，恰好是原向上q差与两项已向上取整误差。排除selected行动，不能重用其独立区间宽度。

不新增inverse、risk或sqrt。每节点新增regret_nodes一次，上限127；每个selected child新增selected_regret_edges一次，保守上限512。成功的连通非共享树实际上总边数为n-1<=126，512是工作分类的保守上限。分类上限和6004→6643，总限额仍8192。额外一次加权遗憾乘法及比较归入节点工作，不称零运算成本。

K及新增计数在原value_intersections之前计算，保留原R04受控晚到的原类别前缀；原deadline和最终完整输出门保留。记录direct_interval_regret_upper_units、coupled_action_regret_upper_units，原root_or_subtree_regret_upper_units改为较紧R；E正负字段和所有原value字段不变。coupled_action记录K裁到[0,4]后的值，最终再与原direct界取min。新schema为hepta.complete-critic-finite-support-coupled-regret.v1。

## 输入与验收

T01–T07保留前轮相同树、矩盒、费用、实际概率与policy，不换样本。新增T08四节点：root唯一行动到node1；node1有good到terminal0和forced_bad到terminal-1，完整policy=[0,1,null,null]，critics=[-1/2,-1/2,0,-1]；全部转移deterministic、fee0，矩盒按实际child critic精确绑定。其子树实际gap=-h逆(-1)>0，root实际gap=-h逆(h逆(-1))>0。C只提供合法上界，不要求它等于实际root gap。

direct baseline16次公开调用、coupled22次（各8bind+8residual，coupled另保留原6拒绝调用）。R05改为128次真实regret_nodes尝试越过127；其余未知矩、旧critic、未选不相容、逆算子后晚到、持久deadline均保留。晚到须保留1次实际inverse；persistent为0新增工作。

两个候选各自封存后再由独立110位Decimal/Fraction参考复核全部8树。两组原policy、backup、E正负、valuebounds完全一致；新R逐节点不增加且包含同一实际环境的真实gap；原计数与昂贵算术相同，新增节点/边计数等于实际输入树的节点/selected边数。所有valuebound仍保留区间，T07不得因R=0变成点值。

T01/T02/T04/T06/T07根R要求精确整数0；T05两个同值终端属于不同的行动，当前只耦合selected行动，未选行动保留P256逆包络的正格点宽度，故要求0≤R≤1e-45；T03保留正遗憾且仍以1e-45余量贴合真实gap；T08根和node1都须保留正遗憾，并验证root所选C乘子项。按既有1e-30阈值至少一项root严格改善，明确要求T04由旧正界到0；其余因P256舍入清除的极小差不冒充重大统计效果。容差1e-70、向外余量1e-45。

每进程保持120秒墙钟、1GiB地址空间、120/121秒软硬CPU、16MiB文件、128描述符和单线程。所有失败保留。原生/HIA、神经前向和训练均为0。

## 发布时状态

本文件与INPUTS先于实现、参考和新执行冻结。独立数学审阅已确认同一p/fee/payoff、下游遗憾与保守工作上限的条件。当前未执行新候选；完整source manifest与参考回读后才启动一次有界资格任务。此实验检验NDU组合界，不构成自然文本、表示学习或foundation model训练优势。

## 执行前的独立审阅修订

在新实现和任何新执行之前，独立审阅发现T05的exact-zero要求与已冻结递推不一致：其两个行动分别到两个同为−1的终端，选定行动项为0，但未选项仍是qhi_other−qlo_selected。只要逆包络有正格点宽度，K就未必为0。此处保留全部原数据、原递推及正格点，不将输出强行归零；T05使用前轮同样的1e-45向外余量。T04的精确零主目标以及T03/T08的正遗憾反例不变。跨行动语义等价需要另行建立共同算子证明，不假设已成立。
