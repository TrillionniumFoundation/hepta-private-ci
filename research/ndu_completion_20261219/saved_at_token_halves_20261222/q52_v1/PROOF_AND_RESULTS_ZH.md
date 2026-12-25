# Q52 at 分支配置：向上量化与同 μ 严格验收

父混合包 c140407ce22d80f9593f05d009ad24834ad41b37 保持原字。本包只对已固定最优 t 作一次 ceil(Q*t)/Q，Q=2^52；不再求LP、不计算新exp/log，不执行模型或宿主。

## 1. 固定配置与精确取整

低桶 j<5 的 counts=[4500126212962605,0,3473414407891]，高桶 j>=5 为[4503599627370496,0,0]。顺序为 Emit/非法已用T/继续I。仅使用实际已观察 refined token j，不接收 label/ID/target。

程序精确核 (k−1)*den(t)<Q*num(t)<=k*den(t)，所以
    tQ−t ≈ 1.6573261359146622237341287482969965e−16
且严格小于1/Q。不是从浮点展示值取整。

对应四变量点为 (1−tQ,tQ,1,0)。完整LP的16条上端行全部重新用整数核非负slack。只点验算，不重跑两界LP。候选所有640个terminal质量又从原9表重建，原640叶的reward与exp160再次fold，严核与四方向系数外包相容。

## 2. 量化后相对原 mean 的所有门

两个 context、ε=1/512的同 μ support：
- moment 上端约 −0.0000341277210478925120070818606268437153；
- −Q 约 −0.0000017364848484949780409845381721176520；
- pixel 约 −0.0000000000000000003740959635211839098421；
- raw MAC 约 −0.15318796610329964117573902034629843242；
- normalized MAC 约 −0.0000085104425612944245097632789081276907。

全部严格负；pixel裕量仅约3.741e−19，不可拿它容纳未经核定的字值或费用误差。每个顶点的完整精确分数见 Q52_COMPLETE_LAW.json。

uniform root M 的外包：
    [0.0181201597222188405027233607349654451590772194483419114…,
     0.0181201597222188405027233607349654451590772200852797447…]。
相对原 mean，worst same-μ ratio 约0.9981210306118835424052，
零新log CE gain位于
    [0.0003757938776232915189603878742933786965…,
     0.0003765013120632440360613634040209044664…]。

## 3. 对全有限目标的量化损失

沿该边 x(t)=(1−t,t,1,0)，uniform目标斜率为 d_I_low−d_E_low。上下外包严格为正。由 δ=tQ−t>=0，损失正确外包是 δ*[slope_lo,slope_hi]，约
    5.29118348307407080202420240673622375e−20。
也独立给出“量化点目标上端−原全有限最优目标下端”的严格上界，约
    5.29118348307407080202420240866791365e−20。
所以这是全已证明有限目录最优值的误差界，而不只是把两个展示小数相减。没有声称一般递归NDU或任意状态策略的最优误差。

## 4. 不增加 root coin 的 terminal law 等价

原root整表混合只有列0/列6非零，权重1−tQ/tQ。两表在at之前相同；高桶都Emit；低桶分别Emit/I。因此可以在每个真实低桶at节点用同一固定Bernoulli tQ，高桶Emit。每个已实现prefix的动作条件概率相同，terminal输出/路径及原固定线性成本分布相同。

verify_q52_node_law.js 不是只看期望。它把两份原mean law的100个at节点分别替换为上述整数counts，重新乘全部320叶质量，与root混合的640个质量逐字整数相等。root混合表达的临时分母Q^5可逐项约去Q，最终仍为Q^4=2^208，最多4个internal tickets。新增root控制抽签不是terminal law所必需。

此等价不覆盖root表标签、未访问模式或内部信息揭示的联合分布，不覆盖可能依赖整表的selector/coin费用，也不自动适用于一般递归聚合。复用原at ticket要求该ticket在真实prefix条件下仍均匀、独立于所需既往信息；本包不认证外部RNG。

## 5. 原源码接点与不能冒用的旧接口

已全文读取固定 single_path_generate.py a5ef311c7052799e3eab4f40e8d53ebe7cb82589、single_path_support.py 0183c495b13dfe7f70befbcfb17aeb629ebb6c78、positive_midpoint.py 7817e79e8239b2efc169a26463853c06221b6636。

原T路径先完成 pt 并取 j，再构造ctx_t、调用at actor，最后 node_choice 消费第4张internal ticket；TI image_refiner在选择后。新helper counts_for_refined_token / select_existing_at_ticket 只提供固定profile的明确边界与选择，不读取模型或产生随机数。

原 select_cell 的文档明确“consume this compiler's unmodified table”。所以不能仅修改compiled.counts/boundaries后假称它仍是原概率编译产物。未来真实接线须保存原at计算及其原compiler表，并明确区分实际固定控制counts和原计算诊断，或给独立明确的新节点profile；默认旧模式不变。原canonical parser不可未经版本检查就把新记录当原law。

本次版本仍保留at实际计算费：T=9568、TI=14496，共同6080 MAC。原root确定选mean，无新增模型或refiner切换。Root另要求的“删除已成死代码的at forward”只作下一独立特化分析，不在这个版本偷减费用。

## 6. 执行范围与原件

本次saved-data实际：16行点验算、640原叶重新加权、282节点/200 at替换/640叶的条件law等价检查，以及JS40个token/ticket边界。Python helper和四个unittest方法只提供源码，未执行；不把JS整数检查称为Python或模型资格。

Q52_POINT、Q52_COMPLETE_LAW、Q52_NODE_LAW与所有源均固定。Python负例覆盖bool/越界/非整数token与ticket；没有伪decoder或新Owner。selector/coin实际开销、装载/驻留、非线性操作及总物理成本仍null。线性MAC0.153的余量和pixel3.741e−19的余量都不能替代这些未决证据。

