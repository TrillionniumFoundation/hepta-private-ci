# 两步状态、费用与调用账推导

记固定输入e、原四owner为θ。当前parent P_t=(S_t,R_t,O_t,C_t)，S_t有400个原F64状态词，C_t是该状态真实readout/composed cache。P_0只由本次原input→initial→common4建立。第二步的P_1不是旧root，也不是从payload重新编码的近似。

每个t∈{0,1}的critic读取 (C_t.features16,missing4,remaining_work2)。action采用原F64 log-policy词对应的严格Q192权重界和128位整数CDF。若Stop，终点就是当前P_t；否则先用C_t与固定e调用原actor，clock=(t/2,(45−18t)/52)，再调用所选mode原LAW_TEMPLATE的kernel，得到实际q/p字。event CDF只选择一个sign，未选sign不计算。

物理续步为连续16次原q.step，初态完整等于S_t，held drive为原 e+OFFSET*tanh(drive_raw[m]+sign*DELTA)。得到S'_t及其真实C'_t。carrier保留R_t/O_t全部原对象，并只换physical/cache。原ActiveStep计算所选模态真实candidate Z、α=−expm1(−gain_m·duration)，逐坐标r'=r+α(Z−r)。文本不新增tanh；数字所选坐标用一次原tanh；所有非选中坐标、非active数组依原alias合同carry。其返回S'_t、R_{t+1}、O_{t+1}、C'_t构成P_{t+1}。下一轮确实消费这个完整返回，不能只传一个hash替代数组。

归纳：P_0来源由原完整input/F/checkpoint/common保全；若P_t全字/alias/cache关系及固定owners有效，原physics验证覆盖初态、16trace、held drive、depth features、末state/cache；原ActiveStep验证覆盖完整raw/output、选中support和inactive alias。新adopt只引用这些实际对象，snapshot加入前驱identity/ACK及完成预算。故P_{t+1}在本次原算法有限有效域内具有该因果来源。每个t只可进入一次。这里没有对任意新输入或数值稳定性给全域证明，原bounds失败照常停止。

## 费用组件不重复

令G=static_total[15]−emit，E=原9×PRICE的F64词对应精确Fraction，R=原18×PRICE词对应精确Fraction，P=1/2000。成功路径有N∈{0,1,2}个paid，D分别为1、2、2个实际critic。总规范费：

`G + D·P + 1[N>0]·P + N·R + N·P + E`。

G中的6P、setup/copy/extra及common4只出现一次；首次paid才加原static6→dynamic7差额P；所有选中flow各P；emit只一次。N=0,D=1还原原Stop费；N=1,D=1若在单步profile结尾会还原原paid费，而本profile的paid→Stop真实多做一个critic，因此D=2明确多P，不能说两个profile收费相同。

设W_prefix、W_critic、W_physics和W_flow(m)是原完整资源向量。实际成功工作为`W_prefix + D W_critic + N W_physics + Σ W_flow(m_t) + W_finish`。上限取`W_prefix + 2W_critic + 2 max_m(W_physics+W_flow(m)) + W_finish`的逐坐标max。每个前缀另外检查finish和emit可行，已执行flow加入第二步实际余额特征。exp/expm1不在原Recorder维度中，各自的实际ActiveStep事件和≤2次数另记。

## 固定计数

| 终止形状 | N | D | core Recorder | 全Recorder含packet5/checkpoint63/codec13 | 原ActiveStep调用 | fixed/OS sampler records |
|---|---:|---:|---:|---:|---:|---:|
| Stop | 0 | 1 | 18 | 99 | 0 | 210 / 214 |
| paid→Stop | 1 | 2 | 42 | 123 | 3 | 230 / 238 |
| paid→paid→horizon | 2 | 2 | 64 | 145 | 6 | 234 / 244 |

core=16共同调用+2D critic/policy+22N actor/kernel/drive/q16/Rollout/cache。每paid只有1candidate+1exp+1expm1。common4、readout/head的实际算术、全部验证/hash、元数据helper不因不属于Recorder而被声称零调用。这张表不是硬件指令数、也不是基准测试。

一个5-action log-law含14prepare records+2draw；94-text含192prepare+2draw；event含2prepare+2draw。OS每实际draw另2records。对应完整log-laws为D+1，exp intervals为5D+94，exp endpoints为2(5D+94)，normalizer和ln2-series各D+1。每law保留原100000操作上限。最坏2action+2event+1text读取80字节随机词，不发生rejection或重抽。

## 概率与梯度范围

每实际law仍保留原严格exp区间、精确CDF和本地TV界；allocation部分对support n的普适界为(3n−2)/(2·2^128)。本profile不枚举未走state，因而不能从本次已走路径的局部数值界声称整棵未知state树的统一TV或质量保证；跨步总界需要各条件分布的统一上界。固定caller词仅检验确定分支，不是均匀随机样本。OS接口记录只提供真实字，不证明均匀/独立。

原critic是近似价值预测；F64 log-policy词的理想实数exp law与前一个libm softmax存在不同语义，原sampler不包住上游模型误差。机器选branch/codec对参数的分段常量行为不等于理想law的梯度。本包是inference状态续步，不提出新的训练反传或foundation学习结论。
