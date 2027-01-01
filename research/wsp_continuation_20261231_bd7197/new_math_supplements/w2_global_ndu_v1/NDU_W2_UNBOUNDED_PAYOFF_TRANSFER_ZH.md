# 全局 NDU 的 W2 误差界：无界但平方可积的收益

本文是新的数学推导，模型、样本、head、native、训练调用均为0。研究根部完整终值 law 的
F(P)=m_P-beta*Delta*(sqrt(1+v_P/Delta)-1)，beta>=0、Delta>0。
P 有有限二阶矩，m/v 为均值/方差，不把局部递归值与这个全局目标等同。

## 1. 耦合证明

写 sigma_P=sqrt(v_P)，r(s)=beta*Delta*(sqrt(1+s^2/Delta)-1)。
r'(s)=beta*s/sqrt(1+s^2/Delta)<=beta*sqrt(Delta)。

对任何 X~P、Y~Q 的平方可积耦合，中心化分量均值为0，所以
E[(X-Y)^2]=(E[X]-E[Y])^2+E[((X-E[X])-(Y-E[Y]))^2。
由 L2 反三角不等式，
E[(X-Y)^2]>=(m_P-m_Q)^2+(sigma_P-sigma_Q)^2。

结合 Cauchy-Schwarz，再对所有耦合取下确界：

**|F(P)-F(Q)|<=sqrt(1+beta^2*Delta)*W2(P,Q)。**

W2(P,Q)=inf_couplings sqrt(E|X-Y|^2)。对逼近下确界的耦合序列使用同一界即可，不要求先证明最优耦合取得。收益支持不必有界。如果另有两个标准差都不超过S，可把 beta*sqrt(Delta) 换成 c_S=beta*S/sqrt(1+S^2/Delta)，常数相应为 sqrt(1+c_S^2)。

## 2. 常数尖锐

令 Z 以相同概率取±1，X=m+sigma*Z，
Y_t=m+a*t+(sigma+b*t)*Z，
t>0 足够小且 a^2+b^2=1。共同Z耦合的平方距离为t^2，均值/标准差下界也是t^2，所以 W2=t。

F(Y_t)-F(X) 的右导数为 a-r'(sigma)*b。
取 a=1/sqrt(1+r'(sigma)^2)，b=-r'(sigma)/sqrt(1+r'(sigma)^2)，导数为 sqrt(1+r'(sigma)^2)。
令 sigma 趋于无穷，得到 sqrt(1+beta^2*Delta)。因此全类统一常数不能改小。beta=0 时平移点质量已使常数1取得。这是解析构造，没有生成随机样本。

## 3. 无界收益下，TV 小不够

当 beta>0，P=delta_0，
Q_e=(1-e)*delta_0+e*delta_{-1/sqrt(e)}，0<e<1。
TV=e趋于0；m_Q=-sqrt(e)、v_Q=1-e，
F(P)-F(Q_e) 却趋向正数 beta*Delta*(sqrt(1+1/Delta)-1)。

这里 W2(P,Q_e)=1，正确保留了尾部风险。每个law都有有限二阶矩，且二阶矩都等于1；仅统一二阶矩上界也不等于平方收益的一致可积。不能将有限支持的TV常数机械用于无界市场收益。
beta=0 时，用 e 概率取 -1/e 的相应例子，TV趋于0而均值差恒为1；该族的二阶矩不再统一有界。

## 4. 实际候选接受与全局优化

令 L=sqrt(1+beta^2*Delta)。新旧实际编译后策略 pi_i 的真实law为P_i、解析law为Q_i。保持相同信息、动作和计费语义。如果 W2(P_i,Q_i)<=e_i，且 |Fhat_i-F(Q_i)|<=a_i，则

F(P_1)-F(P_0)>=Fhat_1-Fhat_0-a_1-a_0-L*(e_1+e_0)。

右侧严格为正才给出真实F改善。理想策略与编译后动作不同所致的误差不能省略，同一误差不重复扣除。若 U=h^{-1}(F)，严格递增h只保证改进符号；U的改进下界还需h'上界，绝对误差上界需h'正下界。

对同一可行策略类Pi，若统一 W2(P_pi,Q_pi)<=e，且实际可行 pi_hat 的解析优化差不超过a_opt，则
sup_pi F(P_pi)-F(P_pi_hat)<=a_opt+2*L*e。
不要求supremum取得。

## 5. First-Passage 截断与模型接口

合法T截断策略必须保留全部已发生费用、停止支付和重置后风险。若同一真实过程耦合下
sup_pi E|Y_pi-Y_pi,T|^2<=e_T^2，
就得到统一W2误差e_T和相应规划差界。逐个策略L2收敛不是统一收敛；a.s.最终停止也不够。内部神经元reset不能清空财务累计收益或剩余期限。

六矩(p,s,t)中的s/t描述累计收益与隐藏状态的联合矩。现有48维分类输入的regime/sign后验不会自动给出这些收益矩，参数范数或缓存logit误差也不是W2上界。有限HMM完整law可穷尽，真实HeptaTrader还需可信的环境law误差；两个经验分布间的W2不能冒充总体上界。

本定理不改变原12项逐族门、预算4、354条旧约束或实际恢复要求。既有Q16 kernel仍受其冻结的有限收益范围/profile限制，不能用本定理放宽其整数输入域。
