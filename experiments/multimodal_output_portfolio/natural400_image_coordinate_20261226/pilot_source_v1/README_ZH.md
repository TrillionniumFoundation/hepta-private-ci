# 自然8行、四个图像坐标、两轮静态编辑

本目录为新的待发表执行profile。原常数码115成功、原C资格、pure18及既有joint所有成功/失败保留。当前仅源码；发表不等于模型已执行。

## 三层对象与三个基准

1. 理想问题是在同一当前生成器、完整8行已知训练law上，选当前不改项或一个固定坐标/整数码。每行其他三个模态质量固定，图像质量由精确SSE差更新，joint为四质量平均的一半加最小质量的一半；因此跨最小模态切换使用完整min。
2. 实际表用原函数对每项作8次math.exp、1次math.fsum。这是F64提案而非理想实数argmin证明。两轮每轮1025项，平局保留更早项，当前项排首。
3. 新owner必须走原完整head和实际codec后评分，再独立通过已资格的定向整数区间门。F64选错、舍入不命中码或区间重叠均可正常拒绝。没有自适应加精度、重选或重跑。

历史C owner/law不变；B_word是历史C保存的原F64外部CE，不是历史实数CE。运行起点是原常数115已采用owner，先独立重生与原selected证据比较。两者不得合并。

## 精确变化和归纳

设图像旧质量q、其余最小m、选中坐标旧码d、目标y、新码c，D=3072*255²。
dq= -((c-y)²-(d-y)²)/D；若非missing则dq=0。本profile要求四坐标均为8个输入的missing。
净收益变化为dq/8+(min(q+dq,m)-min(q,m))/2；费用静态15、setup和可见复制费用保持真实原值。

每项硬门使用实际返回F64字的精确有理差，大于delta=10^-12并不低于B_word。区间门另外要求真实CE_new至少CE_current+delta、历史真实C、B_word。它使用实际硬评分Fraction，而非先round的F64指数自变量。

起点26门得到true时标记real_feasible；overlap只标记unproven，仍做两轮。任一后继候选自身的三道门独立成立即可建立真实可行性，不要求起点事先证明可行。每次拒绝保持当前与已有标志；没有把旧F64授权追认为实数证明。

## 原字完整与数据次序

恢复器读取原C五train snapshot与selected owner/两份语义snapshot；原旧science文件完整hash可能读取不透明eval字节，但不扩展eval数组、目标或objective。新银行目标必须在初始完整8生成/32payload保存后才读，后两候选复用这一次已合法读取的targets，自己的完整生成先于自己的评分。

只17词可变，16个权重置正零，bias在±4。每个候选由原合法head/core工厂构造；不伪造tree seal。所有未选参数、state、readout、未选hard输出逐字核对。每轮均全8评分，不要求每行改善，并保留回退与退化行。

## 失败和保全

所有实际返回先进入原聚合Store，Fraction保持分子/正分母。实际exp/fsum/atanh有逐返回prefix；区间函数在finally保全完整/部分除法轨迹。已完成原函数但未收到保全ACK不得记为未发生或0费用。

普通拒绝保持当前；身份、算术、限额、I/O、封口、归档、外层或normal终态失败使本次所有新owner均不能采用，回到独立旧授权的运行前selected115。不是部分成功即部署。

原格式32768capture界不动，源码全调用点给最大24398。新算法采用独立1GiB raw、2GiB science ZIP、4GiB outer ZIP、8GiB新空盘合同；原时间180/240/300/330秒、1CPU、4GiB memory不变。raw工程预算不是数学全域字节证明，详见CAPACITY.json；真实超限保留失败，不减表或重试。

## 实际调用

由root发表完整source/executor并产生真实publication后：
`/usr/bin/python3.14 -I -S -B execution/supervise.py --commit ACTUAL_COMMIT --executor-manifest ACTUAL_EXECUTOR_SHA --publication ACTUAL_RECEIPT --output FIXED_FIRST_OUTPUT --bank-root ORIGINAL_BANK`。

outer使用原child `-I -B`，无`-S`，四线程变量1。完整固定目录/key/参数见execution/PLAN_FIXED.json与OPERATOR_REQUEST_TEMPLATE.json。资格pure18不再运行；nci_prior复用原只读门重验真实原件。模型执行尚未授权于本源码准备步骤。

## 范围

这是曾暴露训练8行的静态拟合与严格经验CE验证。没有eval选择、确认集、动态控制、泛化、硬件性能或纯HIA声明。Python大整数上界生产者可另立ABI接入证明；本包不改变HIA能力。
