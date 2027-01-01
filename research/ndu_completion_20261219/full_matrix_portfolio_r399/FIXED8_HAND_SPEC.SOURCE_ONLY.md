# 完整矩扩展：八组手算规格与拒绝义务

SOURCE_ONLY。以下是独立数学接口的手算规格，不是已生成或已执行的资格器。不调用原 R395/R397/R398 菜单；没有新的 candidate entered/returned 计数。所有概率、暴露、费用和参数均为精确有理数。

## F01：原 one-hot 子类精确恢复

d=2，两原子各概率1/2：
(X,C)=((1/2,0),1/4)、((0,1),0)。
v=(-1,-1/2)。

预期：
m=(1/4,1/2)，A_upper=(1/8,0,1/2)，b=(1/16,0)，c=1/8，d0=1/32。
直接payoff为-3/4、-1/2；mean=-5/8，second=13/32，variance=1/64。
β=1/4、δ=1/192 时 sqrt(1+variance/δ)=2，F=-481/768。
专门 H=2u、s=0 给 Q=-481/1536。
这核对完整接口退回原对角模型；不需要调用原候选作参考。

## F02：同时暴露的正相关 law

两原子各半：X=(0,0)、(1/2,1/2)，C=0，v=(-1,-1)。
m=(1/4,1/4)，A_upper=(1/8,1/8,1/8)，b=(0,0)，c=d0=0。
mean=-1/2，second=1/2，variance=1/4。
β=1、δ=1/12、common payoff[-1,0]：F=-7/12，专门 H=2u 的Q=-7/24。

## F03：同边际和同对角矩的互斥 law

两原子各半：X=(1/2,0)、(0,1/2)，其余参数同 F02。
m=(1/4,1/4)，A_upper=(1/8,0,1/8)。
mean=-1/2，second=1/4，variance=0，F=-1/2，Q=-1/4。
完整一维边缘也与F02相同；F差1/12，Q差1/24。

## F04：交叉项系数与中心化误差界

比较 F02/F03，Bv=1，h=-1/2，D=1。
只有ΔA12=ΔA21=1/8，其余矩差0。
epsilon_mean=0，epsilon_second=1/4，variance_error_bound=1/4，
risk_error_bound=1/8，H=2u 的value_error_bound=1/16。
实际差分别 variance1/4、F1/12、Q1/24。
若上三角漏乘2，会错误得到F界1/16<1/12，应由此例辨别。

## F05：总暴露与单分量上界不能混用

确定X=(1,1)、C=0、β=0、H=2u。
v=(0,0)，w=(1/4,1/4)。
continuation L∞差1/4，payoff差1/2，Q差1/4。
Gamma_sum=2给正确系数1；只用单分量Gamma=1会误报Q差<=1/8。
请求“sumX<=1”的profile应拒绝该原子，不能默默以component bound准入。

## F06：allocation-dependent随机费用必须一起冻结

B为公平Bernoulli。gross output=uB，C(u)=uB，u∈[0,1]。
真实净payoff恒0；固定净系数R=B−B=0。
若在u=0冻结费用矩0，再拿来评价u=1，错误预测均值1/2。
此例应检查接口标签/费用系数映射；它不是“费用可忽略”的可接受近似。

## F07：law随allocation改变时，凹性不继承

Y∈{0,1}，P_u(Y=1)=u，β=1、δ=1/12。
F(0)=0，F(1)=1，F(1/2)=5/12<1/2。
共同payoff[0,1]且βD=1仍然不能证明allocation-law目标凹。
该例的固定三点只验证反例，连续结论来自主文。

## F08：固定同事件组合的真正凹性

在同一个公平Bernoulli B 上，Y_u=uB+(1−u)(1−B)，C=0。
u=0和1的mean=1/2、variance=1/4，u=1/2的mean=1/2、variance=0。
β=1、δ=1/12：F(0)=F(1)=5/12，F(1/2)=1/2。
这个方向与F07相反，区别在固定同事件payoff组合，而非改变概率law。
全区间凹性由norm proof证明，不由三个点代替。

## 实现后必须独立冻结的拒绝义务

- 缺失cross-coordinate或上三角长度/索引不符。
- 非法负权重、零总质量、维数/位数/资源上界。
- 任一原子违反component或total exposure支持，包括零count原子的原合同门。
- 费用与输出来自不同未证明耦合的样本集合。
- 自由矩仅通过PSD，却要求physical-law已准入。
- 方差严格为负，或将负方差裁0后要求接受。
- beta D>1却请求本稿的monotone Bellman/L∞传递。
- Gamma_sum未知却请求用component Gamma计算L。
- 新cross特征没有相应版本/预算，而要求沿用旧统计覆盖。
- 未声明的allocation-dependent cost/law或target标量化改变。
- UNKNOWN anchor0被写成真实费用已结算0。

具体异常类型、消息、实际调用数、caller-owned失败前缀和物理owner需要独立实现、源审与冻结，本规格没有替它们预报实际PASS。
