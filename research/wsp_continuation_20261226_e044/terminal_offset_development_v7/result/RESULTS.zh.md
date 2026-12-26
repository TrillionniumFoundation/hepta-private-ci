# 原 E6 终端共同偏移：旧48-world机制诊断结果

## 结论与证据范围

一次预注册执行完成了48个已暴露有限world的重建和24,760次原Actor预测。48份原动作字节SHA与原exact payoff PMF/inclusive calls全部匹配。三个预先固定的offset程序全部保留，0训练、0梯度调用、0权重修改、0新public/seed、0生产采用。

原TRAIN eta程序在旧32-world混合上的J增加0.003759680123，但在旧16-world selection上的完整分布和J不变。这个结果证实：**原Belief不变时，终端共同offset能够触达正占用上的实际决策，并在一个已暴露cohort上改善固定NDU目标**。它没有证明新数据泛化、市场收益或算力节省，也没有把该程序选为赢家。其余两个程序的负结果完整保留。

本次不是原147/4324参数编辑，也不是新WSP训练比较。程序直接修改decoder的数学规则，checkpoint和全部原网络预测词保持。旧159/4287研究已使用rho/A终端结构；本次新增证据是隔离原神经Belief、原continuation和共同offset三者的机制关系。

## 原目标的全部结果

目标为 J = E[R] − 0.25 CVaR_0.95(−R) − 0.01 E[N]，N包括终止调用。各cohort先混合完整PMF，再优化共同CVaR阈值；没有平均per-world CVaR。以下数值仅作显示舍入，原件保存精确Fraction。

| cohort | 程序 | mean | CVaR loss | calls | J | ΔJ vs E6 |
|---|---|---:|---:|---:|---:|---:|
| train | 原 E6 | 0.121044582140 | 1.247299400484 | 3.479137369794 | -0.225571641679 | 0.000000000000 |
| train | offset η=0 | 0.005305171649 | 0.871730858254 | 4.687322860433 | -0.259500771519 | -0.033929129839 |
| train | offset η=1 | 0.107988043531 | 1.191186922184 | 3.805638371180 | -0.227865070727 | -0.002293429048 |
| train | offset η=原 TRAIN | 0.120419516315 | 1.228346367321 | 3.514488604096 | -0.221811961556 | 0.003759680123 |
| selection | 原 E6 | 0.205002168023 | 1.026661071201 | 1.250000000000 | -0.064163099777 | 0.000000000000 |
| selection | offset η=0 | -0.019528648639 | 0.473051201085 | 3.317161633656 | -0.170963065247 | -0.106799965470 |
| selection | offset η=1 | 0.205002168023 | 1.026661071201 | 1.250000000000 | -0.064163099777 | 0.000000000000 |
| selection | offset η=原 TRAIN | 0.205002168023 | 1.026661071201 | 1.250000000000 | -0.064163099777 | 0.000000000000 |

原TRAIN程序的分量变化为：mean −0.000625065824，CVaR loss −0.018953033162，calls +0.035351234303。风险下降带来的J贡献超过了均值损失与额外调用成本。它不通过逐分量mean/calls不退化门，但确实改善这个有限混合的固定J；二者不能混称。TRAIN最优报告阈值从约1.195变为1.165，未据此改程序。

η=0把TRAIN/旧selection调用分别增加约1.2082/2.0672，mean分别下降约0.11574/0.22453；降低CVaR不足以弥补损失。η=1的TRAIN小幅负结果也保留。旧selection的η=1和原TRAIN-η程序虽改变许多未访问状态，根分布完全相同，因此ΔJ为精确0；这不证明总体策略等价。

## STOP结构限制与实际触达

原decoder为q_STOP=0、q_PUT=1−2p、q_CALL=2p−1。只要两SUBMIT合法且p≠1/2，至少一个终端分数严格大于0，STOP不可能成为first-argmax。实际24,760个physical状态及48个root全部满足该排除条件；没有p恰为1/2。TRAIN有14,220/15,371、旧selection有8,857/9,389状态的|p−1/2|>1/64，因此保持该Belief误差容限的原decoder权重编辑也不能使这些状态STOP获胜。

offset取原p与physical F64 charges，以固定η的uη(r)=r−5 max(−r−η,0)构造A和共同偏移m，再一次RN写出m±(2p−1)。A∈[1,6]、m∈[−5/7,0]；STOP及三个continuation词不变。评价图仍使用exact fee，程序没有偷偷读取评价增广状态的信息。

| cohort | 程序 | physical动作变化 | 原正占用变化节点 | 新正占用变化节点 | root变化 | 原每world期望变化访问量 | 新每world期望变化访问量 |
|---|---|---:|---:|---:|---:|---:|---:|
| train | offset η=0 | 10810 | 92 | 213 | 15 | 0.932235888176 | 1.872671604832 |
| train | offset η=1 | 8789 | 63 | 109 | 0 | 0.316560013776 | 0.515835755829 |
| train | offset η=原 TRAIN | 2434 | 19 | 23 | 0 | 0.049353605245 | 0.054247137247 |
| selection | offset η=0 | 7928 | 17 | 96 | 15 | 1.000000000000 | 2.880439711838 |
| selection | offset η=1 | 5653 | 0 | 0 | 0 | 0.000000000000 | 0.000000000000 |
| selection | offset η=原 TRAIN | 1524 | 0 | 0 | 0 | 0.000000000000 | 0.000000000000 |

节点数统计来自增强状态，访问量是按cohort等权混合后的期望次数，不是概率或节点百分比。原TRAIN-η程序的19个原正占用变化节点和23个新正占用变化节点、非零访问量证明它不只是改变离线闲置分数。旧selection对应两者均为0。

在原TRAIN-η下，learned law的terminal-only参照有28个原正占用增强节点以STOP为最优终端，期望访问量约0.0480791；旧selection为0。这只是终端三选一参照，不能据此判定continuation不值得。law posterior是本研究模型内的条件概率，不是未来市场真实胜率。

### 为什么offset-only不会减少调用

这是该已冻结程序族的解析结论。m≤0且一次RN单调，两个SUBMIT分数均不增加；STOP和全部continuation分数逐字不变。原来选中某continuation时，降低竞争终端不可能使原first-argmax变为其他动作。耦合同一转移随机性，新旧策略在旧策略终止前采取相同continuation动作；旧策略终止时新策略可能终止或继续。因此inclusive调用逐路径满足N_new≥N_E6。

保存的三continuation动作转移行全为对角，全部六个程序/cohort的Δcalls也非负。这个结论只属于此offset-only规则，不是WSP或联合Continuation校准无法降低成本的结论。下一机制对照应检查同utility/STOP基准下的Continuation Q，不能把终端offset独自当成省计算方法。

## 全局占用证明与局部安全门的差别

逐world、逐程序、逐固定certificate η均以精确Fraction核验候选自身占用的性能差恒等式。最终整组PMF又核验

ΔJ = support_gain − baseline_eta_gap + candidate_eta_gap。

原TRAIN-η程序在TRAIN上，baseline gap为0，support_gain=0.002744502540，candidate eta gap=0.001015177583，两者之和等于实际ΔJ=0.003759680123。即使其有7个candidate-reachable局部负优势节点，全局加权优势仍为正。故“每一个可达动作都非负”是保守充分条件，不是固定有限混合J改进的必要条件。

不同η不能忽略baseline slack。η=0程序在旧selection的support_gain约1.437692，但baseline eta gap约1.728120，合法J下界仍为负；真正ΔJ也为负。只报告大幅正support_gain会得到错误结论。三程序×三个certificate η的18组全局gap条目、全部all-state/reachable unsafe计数与原子PMF保存在完整RESULT和归档。

## 运行、失败和存储事实

原r1在创建runroot/派发worker前触发workspace余量门，exit1，0科学子进程；该失败永久保留。随后发表的storage-r2附录只改变key、runroot和存储附录引用，17份源码、输入与全部科学/资源条件均不变。新的/tmp是tmpfs，不称durable。workspace先O_EXCL+fsync intent，再唯一执行；小型控制镜像共10,023 B。

| 阶段 | 已退出子进程CPU秒 | wall秒 | exit |
|---|---:|---:|---:|
| train_0 | 5.422911000000 | 5.517246818999 | 0 |
| train_1 | 3.240297000000 | 3.301877657002 | 0 |
| train_2 | 4.656278000000 | 4.830146151005 | 0 |
| train_3 | 7.567442000000 | 20.079959713003 | 0 |
| selection_0 | 4.574845000000 | 7.589836286999 | 0 |
| selection_1 | 7.458757000000 | 8.280626184001 | 0 |
| summary | 0.732000000000 | 0.780731446001 | 0 |

全部子阶段CPU合计33.65253秒，协调器CPU1.094297624秒，总wall50.66207187秒；最大已回收子进程RSS为68,376 KiB（累计子进程峰值，非各阶段独立峰值）。各阶段受45/46CPU秒、60wall、1GiB、单核、nice15与4MiB/文件硬限；完成输出约2.474 MB，未接近16MiB完成门。打包核验另用0.141095097 CPU秒，0新Actor/graph/fit。

完整原件结束后立即打包，80成员逐字解包核验通过，并获Library成功收据：`Hepta_WSP_Terminal48_Development_20261226.private.zip`，2,690,152 B，SHA `da5aa742571d70d92423f673e350c3a30f877bf25bbd7c711191035046d99222`。包内含全部raw/log、17冻源、8原输入、原r1失败、r2控制、预注册及静审；fit-only模型容器足以绑定本次原执行参数，没有再复制完整大基模。Library ID为`libfile_fde3_f-542c258941ec819193b877983720f549_8da960a3c0b48191a74898256d846263`，返回xattrs已设置并核验。

## 已关闭和仍未关闭的边界

已关闭的是：实际原Actor的STOP排除证据；共同offset在正占用上可触达的机制；该程序族只会保留或增加调用的限制；旧有限混合中全局J改进与局部安全门的严格区别；全部原动作/PMF桥接、运行成本和原始证据持久保存。

仍未关闭的是：与terminal同utility和STOP基准的Continuation Q校准、fee alias、以适当信息边界区分网络策略与law oracle、alwaysSTOP与任务能力的区分、严格新数据泛化、同目标直接编辑和训练的下一轮质量对照。full4324拟合仍暂停。当前旧selection已经暴露，不能重新称为新测试；不能用此结果选择阈值后再沿用相同数据声称验证。

跨环境桥的准确范围是原动作字节和exact分布相同。旧ROG没有保存逐状态p/q，因此本次保存的p/q是Python3.12.16/NumPy2.3.5/OpenBLAS0.3.30环境实际值，不宣称原ROG所有内部数值逐位复现。

## 原件索引

- `RESULT.json`：全部八组质量、18组eta-gap、结构与占用汇总；SHA由publication map给出。
- 六个`OUTPUTS.private.zip`：完整逐world PMF、动作hex/图hash、原physical p/q词和成本收据；均位于Library包的`run/`。
- `PIPELINE_RESULT.json`：7阶段真实exit、CPU/wall/RSS、原始产物摘要。
- `LIBRARY_DELIVERY_VERIFIED_STORAGE_R2.json`及`ARCHIVE_VERIFIED_STORAGE_R2.json`：完整file ID、成员核验和保存事实。

本报告只读取已保存数据并作表格/分量差值展示，没有重跑Actor、图、优化或质量评价。独立结果审计将单列原始审计产物，不伪装成执行前证据。
