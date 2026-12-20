# 固定公开事件的递归NDU：执行前合同与证明

本版仅消费固定677d、原95899底线与已实际核验的dyadic64保存law；不调用生成器、训练、优化器、exp/log或随机源，不改变既有CE接受门。计算三个事前固定目标下的给定策略值，不声称该目标最优，也不覆盖新583913核。

## 算子

对完整条件概率p、子值x∈[0,1]，令m=Σp_i x_i、v=Σp_i x_i²−m²。取唯一y∈[0,1]满足：

(1+dt beta)y+dt cubic y³ = m−alpha v。

三个profile依次是：
- mean：alpha=beta=cubic=0，dt=1/8；
- recursive_mean_variance：alpha=1/4，beta=cubic=0，dt=1/8；
- implicit_cubic_q8over9：alpha=1/4，beta=1，cubic=1/8，dt=1/8。

因为0≤v≤m(1−m)，当0≤alpha≤1/2时右端在[0,1]。左端h严格递增，h(0)=0、h(1)≥1，因此唯一解仍在[0,1]。右端偏导p_i[1−2alpha(x_i−m)]非负且总和为1，所以单调、sup范数1-Lipschitz。h'≥1+dt beta，故R的Lipschitz常数≤1/(1+dt beta)；第三profile的h=9y/8+y³/64，q≤8/9。

子值区间[l,u]经单调性满足R(l)≤R(x)≤R(u)。两个端点各做80步精确有理二分，实际核h(lo)≤rhs≤h(hi)；最终两层宽≤2^-77。前两profile用精确Fraction。有限跳跃树上的条件方差是本次明示的模型选择；未证明该式等于连续BSDE的特定离散化或拥有某收敛阶。

## 信息与费用

根已经有四初始输出。根R只聚合根STOP净payoff与首次真实观察后的continuation值；每个continuation R聚合其终端净payoff。同步phase不增加utility层。所有终端值用原Q32净reward，原费用已扣，不重复扣除。dt为事前效用参数，不代表已测wall-time。

hidden_J按完整合法first-public-key合并全部J与chance的联合概率，然后按真实reach条件化；绝不以先验代后验。J_visible_at_first_continuation只在第一continuation额外揭示J，根前没有新R_draw。这是明确的信息变体，不宣称原评价者已知J。

叶序号仅用于离线绑定已存公开key，不送runtime动作选择。新T把初始四payload纳入root framing；固定根初始输出不依J时不拆分根内事件，但真实新T/framing等价另验。终端评价target不输入策略。本数据全部complete；遇未知结算的真实UNKNOWN不补造数值或删样本。

## 约束和比较

每根四维quality使用physical完整law，保持原κ；不改成每seed约束，也不使用风险倾斜概率。全局目标是八个输入条件递归值的1/8算术平均，没有额外数据混合R层，因此只能在同profile、同信息模型下比较新策略与原677d策略，不能把此值冒作原terminal CE。

分别计算incumbent、成功均匀word的p64、全部预动作错误选A三个固定law。既有线性physical quality证明仍覆盖任意错误率；新非线性递归价值只计算成功和全A两端，不凭端点推断任意错误率NDU界。

mean必须逐根等于直接完整terminal均值，交叉验证权重、reach、公开归并和费用。信息例另外核R0=E、R1=E−Var/4：同Bernoulli(1/2)终端law早揭示值1/2、晚揭示7/16。此例不是新增运行时优化。

## 一次执行

固定11件输入：actual CONTROLLER/AUDIT、完整public mapping、8个旧677d树。树是old59已保存归档成员，计算出的Git内容身份不声称独立blob已经上传。执行前后全size/SHA/Git核同。没有dev输入或按结果调profile。

ROOT唯一执行，Python3.12.16 -I -S -B -u，AS256MiB、CPU60/61s、work100s、alarm110s、单CPU/nice≥15、总输出4MiB。五件create-only输出SOURCE、INPUT、RESULT、RECEIPT、manifest。硬终止或出版失败可只有prefix，不自动重跑。准备只AST解析，不执行候选。

真实T/episode wrapper单独实施；本版是其公开事件/条件law评价的先行保存数据实现，不预填真实模型调用、随机源和生产采用。
