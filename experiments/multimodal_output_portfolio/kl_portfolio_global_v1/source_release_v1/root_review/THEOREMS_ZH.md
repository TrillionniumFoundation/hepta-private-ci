# KL 组合值算子与有限时 NDU 误差：独立数学复核

本文给出原状态/转移/费用和固定先验下的有限菜单结论，不将局部参数优化、critic 训练误差或模型泛化写成已证明的全局最优。

## 1. 全局一维降维

设 eta,tau>0，pi0_i>0，sum pi0_i=1，a_i=exp(-eta Q_i)。定义

F(pi,Q)=-(1/eta) log(sum pi_i a_i)-tau sum pi_i log(pi_i/pi0_i)。

对m>0，log t+1-tm在t=1/m达到最大值-log m。因而

sup_pi F(pi,Q)
= sup_{t>0} [(1+log t)/eta
  + tau log sum_i pi0_i exp(-t a_i/(eta tau))]。

这是两个supremum的交换；不要求F对pi凹。固定t的分布唯一，为pi_i(t)与pi0_i exp(-t a_i/(eta tau))成比例。pi域紧、目标连续；tau>0与正先验给出的最优分布位于内部。联合最优t满足1/(pi·a)，所以只需覆盖[1/max a,1/min a]。扩大t区间不会产生高于原supremum的值。

把Q平移min Q使a_i在(0,1]，只会给目标增加同一常数。若a的向外区间有共同正下界a_lower，则[1,1/a_lower]覆盖真实最优t。必须继续计算完整函数包围，不能把a的中点当作原问题的常数。

## 2. 可核验的区间上界

记g(t)为上面的一维目标，w_t为其Gibbs分布。直接求导得

g'(t)=(1/t-E_{w_t}a)/eta，
g''(t)=-1/(eta t^2)+Var_{w_t}(a)/(eta^2 tau)。

在cell [l,h]中，若a_i属于[a_lower,1]，则

g''(t) <= K = -1/(eta h^2)+(1-a_lower)^2/(4 eta^2 tau)。

在中心c得到区间函数值和导数包围。令d为导数绝对值上界、r=(h-l)/2，则整个cell有上界

g(c).upper + max_{0<=u<=r}(d u+K u^2/2)。

K>=0时取u=r；K<0时取u=min(r,d/(-K))。必须包括u=0，不能在d=0、K<0时误取负的端点修正。还可与max Q取小，因为KL>=0且CE<=max Q。

保留覆盖整个区间的所有leaf，对最大上界leaf二分，只在两个子返回完整保存后替换父cell，即可保持全域上界。任一点g(t)是全局最优值的下界，但最后交付的portfolio仍须被单独评价：以一个确切有理、非负、总和1的pi直接计算CE−tau KL下界，再与全覆盖上界比较。这个gap检验同时处理分布近似、非凹目标和局部驻点风险。

192-bit向外有理区间与有限Taylor/geometric尾界可验证声明域内的exp/log。它们证明的是精确表达式的包围，不是整段IEEE程序的舍入误差。源码的动作数、Q范围、eta/tau范围、先验下界及预算是实际接口限制。

## 3. 最优组合值算子的稳定性

定义M(Q)=sup_pi F(pi,Q)，比较时固定eta、tau和pi0。

对每个固定pi，Q<=R逐坐标蕴含CE(pi,Q)<=CE(pi,R)。CE(pi,Q+c1)=CE(pi,Q)+c。因此M也满足

Q<=R => M(Q)<=M(R)，
M(Q+c1)=M(Q)+c，
|M(Q)-M(R)|<=||Q-R||_infinity。

最后一式由R-e1<=Q<=R+e1和前两式直接得到。这个结论不需要组合目标关于pi凹，也不需要最优分布作为Q的函数处处可微。它不同于任意指定softmax critic控制器的导数界。

如果先验也变化，额外误差可界为

|M_{pi0}(Q)-M_{pi0_tilde}(Q)|
<= tau max_i |log pi0_i-log pi0_tilde_i|，

前提是两先验均严格正，且其他项相同。不能忽略Q依赖先验的额外链。

## 4. 有限时域传播

考虑固定条件动作律和转移下

Q_t^a=C_t^a[V_{t+1}]-c_t^a，
V_t=M_t(Q_t)。

假设各C_t^a在同一可行盒内单调且有sup范数常数lambda_t；费用和效用定义保持不变。若实际近似动作值满足

||Qhat_t-Q_t||_infinity <= epsilon_t+lambda_t e_{t+1}，

且组合求解器返回delta_t近最优的明确分布，近似值以该分布的实际目标定义，则

e_t <= epsilon_t+delta_t+lambda_t e_{t+1}。

若终端误差至多epsilon_T，展开得到

e_t <= sum_{k=t}^{T-1} [product_{j=t}^{k-1}lambda_j](epsilon_k+delta_k)
       + [product_{j=t}^{T-1}lambda_j]epsilon_T。

空乘积为1。共同费用在两个比较式中抵消，但若费用模型或实际调用预算不同，必须另外加入相应误差，不能免费忽略。

对单次部署选择，若pi_hat对Qhat为delta近最优，则

M(Q)-F(pi_hat,Q) <= 2||Q-Qhat||_infinity+delta。

这通过加入/减去M(Qhat)和F(pi_hat,Qhat)，分别使用两个1-Lipschitz界得到。均方critic损失并不自动提供这里需要的逐状态/逐动作统一误差。

## 5. 与真实 Hepta 控制接口的对应

上述内层优化把每个动作的完整条件值Q_a固定。若同时改变pi就会改变Q里的事件概率、物理动力学、偏好或费用，必须重新定义并求解该耦合问题；不能先固定Q求内层解，再称完整耦合控制已全局最优。

本仓可以把Stop及四个明确模态动作构成五动作菜单，把动作内部Hepta核、生成器和实际成本固定为每个条件分支。有限菜单近最优与整个连续资源分配问题之间仍有离散化差距；这不包含在内层solver gap里。

这一数学复核支持可执行的全覆盖portfolio solver与有限图误差接口。实际数值资格、云端执行、硬输出收益和原模型训练要各由自己的源码身份与结果验收。

