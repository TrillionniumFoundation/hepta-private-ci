# 固定调用、字段上界与原件容量

作者纸面计划；0 fixture/候选/参考/AST执行。所有“恰”指该固定成功路径的验收条件，不是已发生事实。

## 1. 调用与参考的分离

候选20次=17 evaluate_at+3 optimize；10正常返回、10首拒。
原fixture factory一次；重复selected/point record不是额外调用。
点数1,1,1,1,1,1,1,1,3,0，共11；内部backup仅P05/P06各1和P09各点1，共5。
P10完成0；十拒绝均原始库数值delta0。
候选每次Work独立，但共享同一截止时间；总实际原始库计数在全部20次外累计核对，不仅累加局部completed。
每例默认80,000,000、P10为128；19个普通限额和P10合计预留帽1,520,000,128。
预留不是CPU指令、host费用或实际模型成本。

参考11点、5root、1400 h；13叶、29声明叶项、28正ηlog、52概率乘积；
均值项7、variance ordered pairs11、directional mean14、directional variance pairs22。
完整比较18节点值+35节点梯度坐标，共53项。
解析checker另一次、34项关系，4 log+4 exp+1 sqrt，不解新增root。
若按stdlib内部transcendental分解：1400 h各2exp/1log，另5斜率各2exp、28叶log、5 variance sqrt；
再加解析checker，纸面总为2814exp、1432log、6sqrt。实际只记录声明的分层计数，不伪称逐库底层CPU操作。
独立参考与candidate Work量纲不同，不能要求两者计数相等。

## 2. 候选固定上界

每次inverse先做1个h(-9)，至多2个endpoint inverse，每端至多128轮。
5backup给inverse_calls=5、inverse_point_calls<=10、inverse_iterations<=1280、h_evaluations<=1285。
每个非零h调用cosh80项、log128项，斜率每backup另2个cosh。
所以cosh_series_terms<=80*(1285+10)=103600，log_series_terms<=128*1285=164480。
每个h的4次sqrt_bounds各2个isqrt，另每backup的两phi/梯度方差/两端tanh共5次sqrt_bounds：
integer_square_root_calls<=8*1285+10*5=10330。
所有值是成功路径保守帽；没有更改原ROOT_BITS160、128迭代、80/128级数或固定预算。
Work种类仍原25种，q_candidate只允许此闭集；原始7库计数独立保留、绝不清零。

P10准入：Problem1、η Fraction2+sum2、modality2、8个预测Fraction+8归一化、
node1、leaf索引2、fee Fraction1，reserved=27。
下一point_bound_reserved128先计attempt后拒绝，故attempted155、metered28、evaluation_attempt0。
这是已声明的首拒工作账；不是将整个可能失败成本设0。

## 3. 这20案的数值与typed字段

输入最多2模型、4模态、每模态1context、3节点；P08唯一256标签大轴，1024个概率和1024标签名。
其他输入每模态2标签；最大3支持，6个fee。非法输入只有原10种已冻变异，包括一个原F64字。
所有输入Fraction分母属于小整数，最大8192；ID为fixture字面ASCII名。
候选保存区间端点值<=9*2^256、梯度<=4096*2^256，十进制字符最多82左右，按84保守计。
固定点w的分母至多3；保存cut/center/error的约分分子分母可用1024bit宽界，远小于capture的4096bit硬帽。
typed encoding保留tuple/list/dict/名义dataclass、Fraction和非法float原字，不借json浮点近似。
完整FIXTURES遍历、每一INPUT/RETURNED遍历均低于100000节点和64层的原capture门；纸面固定结构远小于此门。
参考Decimal字符串以256字符读门限制，固定precision110；没有无界数字字符串。
无非法对象调用Problem.record；返回record只来自原候选，所有原例仍由原fixtures.invoke唯一调度。

## 4. 正常路径容量账（KiB）

本包源码闭包需<=128个payload路径，每路径<=240；根path<=1024 ASCII字符。
来源输出每件64；来源module最多40个，每个绝对路径按6倍JSON转义、每entry8192B保守计，imports每件384。
以下并非测量值，而是对固定字段/重复表示/原error_record截断的上界：

| 类别 | 件数或分组 | 总KiB上界 |
|---|---:|---:|
| FIXTURES | 1 | 512 |
| INPUT | 19×16+P08×128 | 432 |
| ENTERED | 20×4 | 80 |
| 正常RETURNED | 9×64+P08×256 | 832 |
| 预期拒绝RETURNED | 10×160 | 1600 |
| CHECK | 20×8 | 160 |
| SOURCE before/after | 2×64 | 128 |
| IMPORTS candidate/final | 2×384 | 768 |
| RESOURCE before/after | 2×8 | 16 |
| CANDIDATE_SEAL | 1 | 64 |
| reference三联原件 | 33×32 | 1056 |
| ANALYTIC_RELATIONS | 1 | 64 |
| REFERENCE_TOTALS | 1 | 64 |
| QUALIFICATION | 1 | 64 |
| SECONDARY_ERRORS正常 | 1 | 64 |
| ARTIFACT_MANIFEST | 1 | 64 |
| 总计 | 正常126名 | 5968 |

一份小point至多12个重复interval，每个typed interval按640B，加完整身份、cut与work后小点<12KiB。
P09最多3个completed_points和1个重复selected，结合小输入/其他字段放在64KiB正返回帽内。
P08 typed return完整1024个概率pair及1024标签、point/work合计保守256KiB。
预期拒绝RETURNED含两份原primary记录；每份message<=1024、traceback<=8192字符，最多6倍转义，加typed work仍<160KiB。
SOURCE输出有每件pin，不内嵌正文；所有INPUT/RETURNED保留完整数据，不只摘要。
5968KiB<6MiB<8MiB。2MiB JSON writer/4MiB FSIZE的较大门没有代替这个固定形状推导。

异常及宿主故障的任意组合不声称都能写出完整最终报告：每个writer先核累计cap，部分原件仍计容；
后续容量或IO失败是失败，首错保留，已写原件不删除。512MiB AS不是运行时长保证。
典型科学异常对象/partial有界，但外部文件系统不可写时不可能保证新证据持久化；不得报告已完整收取。

## 5. 名单、时限及分组

80逐例+33参考+14顶层=127允许名；正常没有FAILURE，最多126。
最多31个子目录，正常文件加目录157，小于Store192+64条目帽。
84 seal成员、33参考文件、ANALYTIC/REFERENCE_TOTALS等按实际路径逐件核，不从glob扩展名猜名单。
127是白名单、192是文件数防护帽，不能混同；全部完整正常原件须实际收取。
240 science/30 cleanup且总270/300 outer共一套时钟；本包不直接发起outer/provider。
无任何重试或补病例。超时必须失败并保存已取得原件；不会把中断算expected R。

活动逻辑组：
admission+clock+failure+entry<330行；capture+candidate<300行；
points+bounds+numeric<300行；independent_reference+anchors<250行；
reference_orchestration+run<250行；store+IO<330行；fixture单独120行。
继承父9Py原分组和历史模板不计作新实现，但完整文本保持可审；不得用JSON封装隐藏其源码行数。
