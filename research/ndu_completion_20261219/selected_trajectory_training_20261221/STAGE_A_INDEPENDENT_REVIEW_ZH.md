# Selected-path A组：独立静态审阅

固定候选STAGE_A清单SHA：168bc6d97761ae3e686e772244bfe1ae3db8a7e86163b8fafb3497e9f203937a。三个Python共347行，加PATH_API 25行，总372行。源码、DESIGN/PROTOCOL及原冻结JointLowCost模型参照均已全文阅读；3个候选AST和1个旧参照AST通过。未发现确定错误。此结论不代表实际Torch、梯度、采样、资格或训练通过；没有import候选、读数据/参数、构造Torch对象或枚举forced历史。

## 所选路径与计算图

draft只执行一次encoder及两个head，随后只将实际选择T/I的active rows送入对应refiner。h、图像、文本概率和actor置信度均保留连续图。tl/il/image/text_p/token及累积log-prob使用非下划线index_copy/index_add产生新张量；共享draft浮点张量没有原地更新。used/spent/done等离散账本的原地操作不直接写入已保存的浮点特征图。索引及布尔动作不求导；选中log-prob从live log_softmax gather。

同一selected模型的两条路径共享确定性draft图，既不复用draw，也不共享可变Generator。两Generator对象及当前状态都须不同；固定不同seed仍没有被称为概率论独立性的证明。完整树参照需另一参数实例和独立图，A组文档明确该边界，后继资格harness尚未实现于本组。

## 完整梯度与两个LOO目标

pi_logp包括初始token、所有实际actor选择（含显式STOP）和实际T的新token；token_logp与actor_logp另外分开。actor特征中的h、当前image、selected probability、max和margin都没有detach。因此path_surrogate中的live F保留路径梯度，sg(F−baseline)·logp保留token与actor-state score；完整路径费用也进入这个score系数。

path_zero系数是本路径F，path_loo系数是F_i−F_j，另一副本只作为停止梯度的同输入控制变量。event_bound_loo系数为F_i−F_j+D(I_i−I_j)，direct项仍为F；报告值另用mean(F+D I)−D，D=1.04208。两副本先均值、输入再均值，符号给Adam为负ascent，符合候选协议。这里的无偏论证仍以条件独立抽样和相应可微条件为前提，不将有限PRNG实现或F64权重归一化说成无误差解析等式。

I_A在每次真实actor决策处以同一实际概率向量首argmax比较，一旦不符保持false；包括显式STOP，两个refiner用完后的强制终止没有多收actor或事件因子。overlap_surrogate返回W+sg(W)·token_logp并屏蔽非匹配历史，是资格用被积项；外层应按API用detached greedy-token质量加权。该资格汇总外层不在A组，因此本次未声称其实际核对完成。

## 强制列与预算账本

forced_menu声明STOP/T/TI/I/IT列宽10/100/100/10/100；i外层、j内层，与旧树顺序一致。输入须按320重复，元数据input_row和leaf与此一致。未用的第二action及T token必须为−1；非法选择会在selected概率为零或索引范围门拒绝。

推理账本从5792开始，真实actor每次288，T为3200、I为4928；五路线6080/9568/14496/11296/14496一致，显式第二STOP计费，强制终止无第三actor。合法菜单计算包含执行refiner后下一次actor的预留，并检查固定18000预算下菜单仍等于未使用动作。Work按实际返回的Linear行数计费，attempts和calls分开；两个路径各自逻辑账本计draft，实际训练只执行一次，所以共享训练forward等于两路径账本和减N×5792。没有将这项forward代理称为完整训练算力。

## 数值与待执行边界

新canonical分布使用exp(log_softmax)，sampler/置信度/greedy共用该p；合法概率下溢或非有限直接失败，无floor，无非法log(0)乘零。旧树用softmax，因此源码只约定既定容差比较，并承认multinomial把F64 p作为权重时的再归一化舍入。greedy模式仅固定actor，token仍随机；其中pi_logp仍记录对应随机π历史的分数，g的token score用独立token_logp字段。

访问到的confidence/greedy间距被保存，不能证明未访问状态排序严格。局部固定greedy支持下的event梯度公式、完整支持检查和旧树全部18参数梯度对照仍须后继资格完成；不能从本组静态检查得到训练改进、梯度方差降低或greedy收益提升结论。源首末SHA相同，被审四源没有修改。
