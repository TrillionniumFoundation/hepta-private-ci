# 固定联合原子律上的输出 gate 全类 CE 上界

## 目的与范围

Optional400 的原始 gate 实测落后于 static19，不能由这一个 gate 推出所有 gate 都无效。本片放大策略类到每个可见 context 独立选择 query 概率 g_i∈[0,1]，计算其最佳外部 CE。若连这个更大类都达不到静态基线，则固定生成器下仅训练共享 sigmoid gate 也不能恢复 CE 可行性。

本片研究保存的有限分布和冻结的生成输出，不研究改变 encoder、Hepta 状态转移、decoder、观测通道或奖励规则后的能力。CE 门槛是此项目的 NDU 优化的约束，不把 CE 与 NDU 混为同一目标。

## 首次求界前声明概率律

唯一输入为已独立核对的 SAVED_NUMERICAL_READBACK_V1.json，104476 bytes，SHA256 f041954a7c1c7e3e91805b76095808194ff618bddc8db6d48d72a42957227e1f，来自 commit 7bb3faf01d6a6adbf2cb36ccd4c66c90ad122811 的 Optional400 读回。

180行各含 context i、branch b、hidden target y、token k、saved mass w、work n、saved net reward r。i=0,1；b=0,1,2；y=0,1,2；k=0,...,9。branch0为stop20；branch1、2合在一起是query37的两个可见事件。完整保留隐藏target、token和事件的联合关系。

这是明确声明的、精确的有限概率律：保存的 binary64 数按原二进制值解释为有理数；每个context/action内以该组所有质量之和归一化。stop每context30原子，query每context60原子。两个context固定各1/2。保留原net reward，收费20/37不减小。归一化是本片概率律的定义，不修改旧结果，也不证明它等于未知总体真律或逐步原F64 evaluator。

静态bypass与stop20使用相同条件原子law，其净奖励定义为原stop20净奖励加PRICE。PRICE是binary64字面值0.0005的精确有理数。原报告static19 CE只作显示对照，不能作为精确矩约束。没有另包围原浮点评分误差时，结论不能扩写成原F64/libm evaluator全类严格排除。

## 完整gate类的约化与证明

固定η=4。对每context i定义
M_Si=Σ_stop (w/Σ_stop w) exp(-ηr)，
M_Qi=Σ_query (w/Σ_query w) exp(-ηr)。

gate只能使用context，选择query前不得使用隐藏target、未来观测或未来token。允许每context独立g_i∈[0,1]，含确定性端点，得到比共享参数sigmoid更大的类。此时
M(g)=(1/2)Σ_i[(1-g_i)M_Si+g_iM_Qi]；
CE(g)=-(1/η)log M(g)。

log严格递增，故最大CE等价于最小M。每个凸组合不小于两个端点的最小值；各context分别取较小端点同时达到下界。因此
M_*:=min_g M(g)=(1/2)Σ_i min(M_Si,M_Qi)。

静态bypass矩为
M_B=exp(-η PRICE)(M_S0+M_S1)/2。
若M_*>M_B，则对所有gate有CE(g)<CE_B。因而要求CE≥CE_B或更高门槛CE_B+δ（δ≥0）的NDU优化在此策略类内不可行。此结论不需要计算NDU最优解。

若每context M_Qi>M_Si，则query按外部CE严格劣于stop，最优gate不query。但stop20仍比static19多收费PRICE。把免费bypass加入动作集会改变被冻结的动作合同，须显式实现与单独评估。若未证明严格差，只能报告not_excluded，不能据此报告可行或训练成功。

## 指数矩的严格有理数外包络

取z∈Q、|z|≤8、y=|z|、N=64，
t_k=y^k/k!，S_N=Σ_(k=0)^N t_k。
从t_(N+1)起，相邻项比例至多q=y/(N+2)<1，故
0≤exp(y)-S_N≤t_(N+1)/(1-q)。
以Fraction精确计算正区间[L,U]。z<0则exp(z)∈[1/U,1/L]；z=0为[1,1]。

随后将下界向下、上界向上取整到2^-96网格：
lo=floor(2^96 L)/2^96，
hi=ceil(2^96 U)/2^96。
整数floor/ceil不经过float；区间只扩大。以正的精确归一化质量加权，保留各action矩的包含关系。

若action矩界为[l_Si,u_Si]与[l_Qi,u_Qi]，利用min的坐标单调性：
l_*=(1/2)Σ_i min(l_Si,l_Qi)≤M_*≤(1/2)Σ_i min(u_Si,u_Qi)=u_*。
正区间exp(-η PRICE)乘stop平均矩得到[l_B,u_B]。

唯一严格排除判据是有理数比较l_*-u_B>0。math.log和float仅生成标为display_only的近似；这些显示CE值不是经证明的外向舍入CE界，也不决定outcome。

## 固定执行与后续含义

首次执行前冻结输入SHA、180原子完整索引、收费、正质量、64位Fraction分子/分母位长门、|ηr|≤8、N64、dyadic96、η、PRICE、context权重、gate类、资源上限与唯一运行规则。超域、异常、超时保留原件，不自动重试或事后扩大域。

不导入模型、Torch、NumPy或HIA，不读确认集，不添数据，不重放旧Optional graph。输出每组原质量、action矩上下界、query-stop差界、最优gate矩界、baseline矩界、严格差、实际资源与计算计数。

本片用于判断下一步是否必须改变生成能力、显式加入正确收费的静态动作或改进观测价值。它不能代替真实四模态生成、总体law校准、全局NDU策略学习或正收益实证。
