# 319 状态必要动作外域：唯一实际结果

本次唯一执行已完成，全部原始状态页、坏动作、来源和成本已保全。原319状态、两条固定law、1,173个合法动作中，必要外域保留406个状态—动作成员，排除767个；原R3的319个动作和此前充分安全集的403个成员全部保留。外域比原充分集只多3个成员：状态24、33、37的动作1。

这给出当前同一原始问题的更紧规划边界，不是新的模型收益。多law外域非空仍不能证明存在一个共同满足所有floor的策略，更不能证明一个共享Q147权重向量可以实现它。当前没有生成候选、执行head／Actor、重新训练、计算新NDU或更新生产模型。

## 固定问题与实际执行

任务身份为 `wsp601614-old33-319-necessary-outer-20261221-v1`。原case为 old33_08_train_07，根0，完整319状态，固定 independent／learned 两law，floor分别为原R3保存的全部319个精确值。A0来自原mask的全部合法动作，未把此前较窄的充分安全集当成初始域。

原worker状态为 `NECESSARY_OUTER_COMPLETE_WITH_BASELINE_AND_INNER_RETAINED`；独立父进程确认唯一Popen、child exit0、无timeout、无launch error、整体通过。ENTRY确认源码、输入、解释器及资源前后门通过，audit拒绝数0。worker原RESULT中的“ending guards pending”标签保持原字；完成资格来自后续真实ENTRY和PROCESS，没有回写worker历史。

计算复用原始 `prepare_law` 和 `_row` 源语义：同一raw mass正规化、完整terminal reward和fee，严格逆拓扑递推。新工作计入两次law准备、704条边正规化、2,346次动作backup与2,346次floor比较；没有重复原R3的638次baseline Bellman替代。原equality记录只做来源／字符串核对。

## 完整保留结果

| 项目 | 实际结果 |
|---|---:|
| 完整状态记录 | 319 |
| 原合法状态—动作成员 | 1,173 |
| 新两law动作backup | 2,346 |
| 保留成员 | 406 |
| 删除成员 | 767 |
| 原R3动作保留 | 319／319 |
| 原充分安全集成员包含 | 403／403 |
| 上界对floor检查 | 638，通过 |
| 逐law argmax值相等检查 | 638，通过 |
| 全保留backup不超过U检查 | 812，通过 |
| 首次空集 | 无 |
| 新不变量失败 | 0 |

所有767个删除动作在本次实际记录里都同时不满足两条law的必要backup floor；完整精确backup、floor、失败law列表和首个失败law均保留。这里的排除条件针对“每个状态同时保持原R3两law floor”，不能改写成只保护根时的同样结论。

各状态保留集合大小分布为：269个单动作、21个双动作、25个三动作、4个五动作，共319状态。两law分别保存其argmax见证；见证不被拼装成一个新共同策略。

状态页共10页，前9页每页32条，最后一页31条。逐条实际JSON字节门包括字符串引号、转义和换行；每条完整记录同步保存。收尾核对了所有页的完整SHA、行数、顺序、byte offset、原R3 floor文本、全部删除原因标志、原始集合包含关系和计数。独立收尾不重算backup、不重做Fraction不等式或DP；原数值判定来自唯一执行的已审源码。

## 成本与资源

| 成本口径 | 原始记录 |
|---|---:|
| worker合作账本CPU | 0.103885538秒 |
| worker合作账本wall | 0.104127930秒 |
| ENTRY进程CPU快照 | 0.227568432秒 |
| waited-child用户CPU | 0.199882秒 |
| waited-child系统CPU | 0.044278秒 |
| Popen等待阶段wall | 0.276212671秒 |
| parent完成归档后的wall | 0.342280765秒 |

waited-child CPU为 `Popen.wait` 后的 `RUSAGE_CHILDREN` 差值，不称显式wait4。worker、entry快照、父子进程和外部工具时间具有不同范围，不相加冒充统一实验时长。

child保持CPU软7／硬8秒、wall45秒、AS512MiB；parent保持CPU软8／硬10秒、wall75秒、AS1GiB。原继承硬限额检查在claim／Popen之前通过。实际保存的最大有理分子278位、分母280位，低于冻结8192位上限；这是本次观察，不据此收缩一般理论的位复杂度。

## 后继如何使用

后继参数接口可在一个新的明确合同中同时绑定原充分动作集A_in与本次必要外域A*。对一个已证明单切换的固定Q坐标，A_in的精确原像给充分内区间，A*的原像给必要外区间。当前已冻结的28-query内域任务保持原样，本结果不增加其查询预算或悄悄替换它的集合。

实际模型仍须绑定原家庭父563a、完整gzip承诺、原H／mask／竞争分数、所用顺序头数值profile以及原46,686、R4与box合同。对B49三段、state／Reset变更、candidate-owned law或非线性NDU，本结果不提供自动泛化资格。iid17既有unknown／fenced历史不改变。

## 可复核的原件身份

原科学RESULT为4602字节，SHA256 `e9ee25c958f53930707cfdb3ef9f7402827e4e5e5ce86573b358a39612f647e0`。ENTRY为2909字节，SHA256 `acd73151adbe2a2835364234e4cae91fa14417574d8bbb6b80fbf8055bb15d8a`；PROCESS为2345字节，SHA256 `eb095b4e89e27d0efc667ef9edea3b1bcd84843bfd11b9242c6696ea52fa9295`。

原OUTPUTS.zip为1,131,937字节，SHA256 `52acf8265b1db09406464026aa1cb4cb2fce235c9a9754aa8b87003b2239394d`。完整实际保全包含77成员，338,052字节，SHA256 `b96caa028097ad626ec0cc89d1935d0f9e9ab1366c32b8b53e5280373962b432`，包含原ZIP、全部raw、claim、源／协议／请求和根节点真实准入及工具原件。后续报告或发布不替换这些原始字节。
