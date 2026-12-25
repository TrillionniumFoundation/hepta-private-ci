# 解析失败例与未来资格见证

本文件均为手工解析构造，没有执行模型、求值脚本、数值求解器或新数据实验。它们用于规定实现必须区分的合同，不是新Hepta实证。

## A. g=0仍付gate，无法得到旧baseline锚

令query与baseline净奖励分布完全相同，额外每请求gate费h>0。即使取g=0，M_paid=e^{ηh}M_B，CE_paid=CE_B−h。原stop20相对B19就是h=PRICE。把g初始化为0或只在软件里将其字段标“static”都不能免掉已发生费用；真正bypass须跳过该调用。

未来资格应比较实际operator计数及完整输出，而不只比较最后CE显示值。baseline自己的19必须继续支付。

## B. 远处有可行优解，一阶联合训练仍无query信用

取η=ζ=1、M_B=1、V_B=0，参数θ∈[0,2]，M_Q(θ)=exp(1−θ)，V_Q(θ)=θ−1。外部可行约束为
g(exp(1−θ)−1)≤0，根彩票值为−log(1−g+g exp(1−θ))。这是目标层的确定branch净价值特例，不声称这些函数来自旧HCSN的固定参数；一般implicit NDU的零信用已由正文证明。

在(g,θ)=(0,0)，所有θ梯度均0；增大g先违反约束。对任意θ>1、g>0却严格可行且NDU高于0。可以沿g=0移动θ，但部署目标的一阶梯度不给移动方向。一个约束乘子也不产生θ信用。

独立counterfactual损失logM_Q=1−θ的导数为−1，因此能提供方向；这只证明该例的信用恢复，不证明真实decoder在有限预算内改善。若把参数域限制到[0,1/2]，任何正g均不可行；包含B的全集仍非空。

## C. 退化边界的一阶可行性不足

M_B=1、M_Q(θ)=exp(−θ)，C(g,θ)=g(exp(−θ)−1)≤0。原点∇C=0。沿g=t、θ=t，t>0时可行；沿g=t、θ=−t则不可行。二者第一阶线性化相同，真实约束差在二阶分开。不得从零约束梯度或KKT残差推全域可行/最优。

δ>0的门槛T=e^{−δ}<1更严格：B自身违反，若所有query矩也≥1，则扩大动作类仍为空。baseline inclusion只在原“至少不差于B”的相对门提供锚。

## D. pooled query改善不授权任意visible gate

两个context等权，m_B=(4,4)，m_Q=(1,5)。pooled M_Q=3<M_B=4，因此任何共同标量g可行。但g=(0,1)时M=4.5>4，风险反而违反。各矩可由固定确定净奖励−logm/η实现。

故Phase I的全query平均改善不能自动批准依赖context的学习gate。必须重新算完整E[g(m_Q−m_B)]，包括gate与context风险的相关性。

## E. moving baseline可把坏结果变成相对合格

原参考M_B^0=1。修改共享参数后令m_B(θ)=expθ、m_Q(θ)=expθ−1/2，θ∈[log2,log3]。每个θ都有m_Q<m_B，移动baseline门通过；但m_Q≥1.5>1，纯query仍严格差于原参考。取g=0部署的moving baseline也更差。

这是比较对象改变，不是query获得原约束可行性。冻结B字节、同输入执行及全部费用必须一起验证，不能只冻结一个CE常数或将baseline分支detach。

## F. mean conditional CE与pooled root CE可以给相反结论

两个context等权，m_B=(4,4)、m_Q=(1,9)，η=1。
pooled query CE=−log5<−log4=CE_B；
mean conditional query CE=−log3>−log4。
替换聚合会接受本应被原root风险门拒绝的候选。对应梯度权重也应按m_Q倾斜，而非均分。

## G. 在CE外扣平均费用会漏掉收费风险

质量相同，随机费用为0或2c，各半，c>0。
CE=−log((1+exp(2ηc))/2)/η<−c。
在CE外减平均费用只得到−c，严格过于乐观。原19/37或20/37路径也必须先将每条费用放入reward再积分；平均work只作额外成本摘要。

## H. 丢掉categorical score会错误得到零导数

固定输出O∈{0,1}，Pθ(O=1)=θ，0<θ<1，奖励R=O。每个固定输出的reward对θ导数为0，但
M_Q=1−θ+θexp(−η)，∂θM_Q=exp(−η)−1≠0。
只反传连续reward、忽略输出概率score，会完全漏掉这条可学习路径。该例不涉及新增目标信息。

## I. 无观测用处也不允许给stop加dummy cubic

原隐式核在z=0、两个child同为v时满足
(1+ρ)y+κy³=v。
取ρ>0、κ≥0、v>0，则0<y<v。吸收停止应直接取v；把它放入无信息H(v,v)会改变效用，即使两个分支输出、信息和概率都一样。不可用该做法人为制造query或bypass优势。

## J. 数学零权重不能替代独立的执行bypass

完整反事实图先计算所有query，再把g设0，仍已发生query工作；若该提案产生NaN，0×NaN也不是一个合法停止值。BareBaseline应只接收原anchor并直接执行原static入口，未使用的query提案另行拒绝，不应阻断原B。这里不允许执行非法query，只是要求tagged接口不把未选提案伪装成已运行且免费。

## 如何使用这些见证

未来实现的首次资格须预先冻结独立案例、数值范围、容差、全部调用数和资源计划；不能先跑旧模型再选择更好看的反例。本理论没有执行任何资格。必要证据至少包括：费用前后真实计数、query独占梯度在g=0为0而counterfactual梯度非0、所有固定baseline字节不变、重新计分后的完整law、输入/target边界及拒绝后的原件。
