# 三个真实权重的固定单路径／完整树对照 v1：事前范围

## 固定对象与新增工作

使用 seed1103 已保存的 initial_baseline、mean600、full_root600，原18参数/3buffer/float64定义逐字不变。仅取冻结P1078原顺序row0与row1，ID分别1059、205；这是已知训练域的固定首两行，不是独立holdout，不按标签、target、成功率或后续输出选样。原数据及六权重NPZ共8件627983 B；当前capture来源是正常ref8650229d1ee808670baa22b1daf7bfd6ded67d1c，H1a2ae0123f7-d253-27d8d。

每policy/context一次B=1的原model.tree＋action_probabilities，共6次完整树；五条单路径从这同一份参考取值，共30次冻结v2 generate。每组另调用一次原terminal_mass，仅550个乘法与320个拼接元素，不重新前向。固定五叶沿非零v2：STOP0、T100(i9,j0)、TI119(i0,j9)、I219、IT229(i0,j9)。

每次用对应策略的退化uint32计数向量（该列2^32，其余0）与外部ticket0进行整策略选择。内部票由已支付参考的预定正Q52子单元中点给出，四票固定长度、未用位置补0。它只是在诊断外部为固定路径构造票，不声称该票是随机/均匀，更不意味着部署时先算完整树。正单元为空就记录该预定路径不可达，不选择另一个叶、不重抽、不调用额外网络。

## 逐字验收与失败范围

每条路径保存实际token/leaf/route、64个image字、每次actor完整96个raw feature字、实际节点概率字和Q52整计数。五路合计每组9个actor、17个节点、107个节点概率字。独立Fraction reference_node从原full-tree的概率计算reserve-one计数，核每个所用内部票的选择与整条Q52概率乘积。

同时核原terminal_mass对应5叶的binary64字，和按实际单路径节点概率、原乘法顺序形成的标量概率字；保留它与严格Q52整数路径概率的区别。比较严格binary64字（含signed zero）；没有allclose阈值。差异保留完整双方字、位置、不同字个数和最大有序ULP距离；这些是该有限观察的描述，不是未来输入/BLAS/libm的误差界。

预先分列结构正确、image字、actor feature字、节点概率字、Q52计数、soft path概率字、Q52 path概率的验收。任一严格门失败都保留failed状态；不得把counts偶然相同改称概率或图像同字。数值不等继续完成余下已预定组以保存不利证据；I/O、来源、运行库、模型域或预算错误保存partial并停止，剩余not_run。没有增加context/叶或按观察结果改阈值。

最终strict-equivalent只有30条预定路径全完成且所有上述门为真才成立。技术运行完整与科学严格等价分别记录；任何strict失败均不能给本阶段passed=true或H0验收。即使有限点全过，也不扩成全部320叶、1078个context或任意实际输入的等价定理。

## 为什么不能先承诺字级等价

原B=1完整树内部仍把refiner的context展开成10或100行，actor也按10/100/10行求值；single-path每次只算1行。两图具有相同实数公式和所选依赖，但底层GEMM/GEMV或向量kernel可采用不同归约和批形策略。仅三项浮点和的(2^53+1)−2^53=0与2^53+(1−2^53)=1就说明交换归约不能一般保持binary64字。该例说明逻辑边界，不声称固定权重已触发此差异。

差异可先发生在refiner矩阵乘法或actor矩阵乘法，继而经过tanh/sigmoid/softmax及feature置信度传播；本阶段不假定Torch/libm正确舍入。先比较节点、feature和image可限定首次已观察差异所在，但不会从两个端点把它唯一归因为某个kernel。若实际不等，原严格门保持失败；后继若需同物理law，应显式重新按single-path数值过程认证或提供真正的区间误差证据，不能临时放宽当前门。

旧capture在64-context批次下保存node/leaf payoff等量，没有64像素叶图像；它没有支付本次六个B=1参考的成本。本次也不声称新B=1 full-tree与旧B64 snapshot逐字同。实际快照原pin只作来源，未读的快照payload不冒充已认证图像。

## 固定成本及物理接口

正常完整树MAC为6×646432=3878592；五路每组MAC为6080+9568+14496+11296+14496=55936，六组335616；总4214208。为保存票受数值差异影响后可能走不同分支的真实失败，每条仍受原14496帽，最坏总4313472；不得把正常预期当异常免费额度。全部full-tree调用在进入前预约，早期失败保留已预约上界，不能将未返回记为零成本。single-path继续原逐算子Ledger，不调用tree/draft/objective。

额外terminal_mass累计3300乘法/1920拼接元素；按单路径节点恢复soft概率累计正常72次标量乘法。正常Q52实际编译102节点/642宽度，独立参考也102/642；single-path导出5826字，其中54×96为actor features。对照层另外222次导出/9696值（含实际图像、参考图像/features/probability/5个原mass），独立记账。无新root-moment exp、log、reverse、更新或LP；softmax内部实现的工作仍按输出元素和所用原函数记录，不能写成硬件exp次数0。

完整物理成本不是原MAC标量。encoder/head/refiner/actor的线性MAC确切计入；root选择与Q52整数工作分别记次数/宽度/票消耗；外部均匀ticket生成、真实decoder和部署调度硬件费用仍为null。不能沿用旧成本列就宣布18000硬预算已经物理闭合。

## 接入口与资格先决

后续薄入口复用冻结的checked/put/Reader/Epoch和当前Torch CPU环境，保持300/240/280、2GiB/CPU200及普通32MiB读帽；输入只用原8件、完整capture RESULT/MF、v2真实16资格RESULT/MF及冻结源/授权。所有imports与prepare在before snapshot前，完整模型计算在before/after之间，JSON序列化随后按既有明确范围计账。各策略18参数/3buffer与公开输入首末完整哈希不变。

新16资格必须真实成功且源码、16名称、738848 MAC、1625 core导出、参考36次1611值等全部相接；实际资格槽目前null，不重跑16、旧18、旧12或capture。本文件是事前方案，不是已经执行的真实权重对照。
