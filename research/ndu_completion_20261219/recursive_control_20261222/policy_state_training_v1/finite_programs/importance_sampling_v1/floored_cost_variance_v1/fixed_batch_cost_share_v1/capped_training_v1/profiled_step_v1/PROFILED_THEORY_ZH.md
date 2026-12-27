# 解析消去步长的联合训练组合优化

本文接续[联合凹准则](../JOINT_CONVEX_THEORY_ZH.md)与 canonical_v11 的实际结果。固定7案例返回并通过1601项独立核验，但普通初点8次更新后的全局区间仍宽约0.00806408，未达到1e-6；其q约(0.759803,0.240197)，eta约0.151435。以下给出保持同一全局问题的解析降维；后继算法尚未运行。

## 1. 原目标

令a=m_-/n、b=L/(2n²)>0、d_i=1/c_i、B_i=A_i c_i、D=(n-1)m_+，并定义

\[
H(t)=\sum_i d_i t_i,\quad F(t)=\sum_i B_i/t_i+D/H(t),
\]
\[
T=\{t:\sum_i t_i=1,\ t_i\ge l_i c_i H(t)\},
\quad \Psi(t,z)=az-bF(t)z^2,\quad 0\le z\le\eta_{\max}H(t).
\]

正成本及正探索下限保证紧域T上所有t_i与H严格正。其N个显式顶点v_j仍由q^(j)=l+(1-sum l)e_j经t_i=c_iq_i/(c·q)变换得到。原逆映射q_i=d_i t_i/H、eta=z/H不变。

## 2. 固定t的最优步长

只要至少一个B_i>0或D>0，F在全域严格正。关于z的二次函数有唯一受限最大点

\[
z_*(t)=\min\{\eta_{\max}H(t),a/[2bF(t)]\},
\]
\[
\eta_*(q)=\min\{\eta_{\max},n m_-/[L(S(q)+D)]\}.
\]

m_-=0时取z_*=0。故原问题完全等价于max_{t∈T}Phi(t)，其中Phi(t)=Psi(t,z_*(t))。每个原可行(t,z)都有Phi(t)>=Psi(t,z)，且Phi(t)>=0。这是精确变量消去，没有替换目标或添加近似解。

若所有B_i=D=0，F恒0，单独处理：a>0时z_*=eta_max H且Phi=a eta_max H为线性函数，可枚举原N顶点；a=0时取z=0、Phi=0。不执行除以F。真实统计一致性通常排除“二阶矩全零但m_->0”，代数接口仍需明确此分支。

## 3. 降维目标的凹性

取任意t1,t2及最优z1,z2，令(t_lambda,z_lambda)=lambda(t1,z1)+(1-lambda)(t2,z2)。因z的上限关于t线性，这仍为原联合可行点。联合凹性给

\[
\Phi(t_\lambda)\ge\Psi(t_\lambda,z_\lambda)
\ge\lambda\Phi(t_1)+(1-\lambda)\Phi(t_2).
\]

因此Phi保持凹性。不能仅把“1/F”套进一般凸函数倒数规则；这里用的是原联合凹结构和线性可行截面。

## 4. 梯度必须包含步长上限的移动

在x=(t,z_*(t))，记g_t=grad_t Psi、g_z=partial_z Psi，则

\[
(g_t)_i=bz_*^2[B_i/t_i^2+Dd_i/H^2],\quad
g_z=a-2bFz_*\ge0,
\]
\[
g_z[\eta_{\max}H-z_*]=0.
\]

降维梯度为

\[
w_i=(\nabla\Phi)_i=(g_t)_i+\eta_{\max}d_i g_z.
\]

内点分支g_z=0，z_*导数项消失；上限分支z_*=eta_max H，链式法则产生第二项。接合点g_z=0，两侧梯度一致，因此Phi连续可微。eta_max=0时Phi恒0，公式也给w=0。

把旧g_t直接送入降维oracle会漏掉上限随t移动的贡献；在上限激活且g_z>0时不可这样做。

## 5. 保留原全局误差界

定义G_Phi(t)=max_j w·(v_j-t)。凹性给Phi*<=Phi(t)+G_Phi(t)，且该间隙与原2N顶点joint gap精确相等。

原联合顶点为(v_j,0)、(v_j,eta_max H(v_j))。因为g_z>=0，上层支持不小于对应下层：

\[
\max_{\rm joint\ vertices}\nabla\Psi(x)\cdot v
=\max_j w\cdot v_j.
\]

互补性又给

\[
g_t\cdot t+g_z z_*
=g_t\cdot t+g_z\eta_{\max}H(t)=w\cdot t.
\]

相减即G_joint=G_Phi。可继续积累已完成可行值的最大下界、已完成线性上界的最小上界；只有U-LB<=tolerance才报告全局精度。F=0的线性/零分支也满足同一身份。

## 6. 只沿t做有界线搜索

在当前t与选出的v之间定义

\[
t_\gamma=t+\gamma(v-t),\quad
\phi(\gamma)=\Phi(t_\gamma),\quad
\phi'(\gamma)=w(t_\gamma)\cdot(v-t).
\]

phi凹且连续可微。每个试点都解析重算z_*与w，包括内点/上限分支切换。固定有理gamma时，值、导数、逆映射和分支比较都仅需有理算术，无平方根或模型调用。

若phi'(1)>=0，右端点是线段最大点；否则以精确导数符号维持左右包围并执行固定次数二分。最后在当前点、包围端点、标准gamma=2/(k+2)中取最大实际值，保持原逐轮保护。

此时联合(t,z)中的试点通常不在旧的联合直线上。新记录与独立checker必须核验“t直线+解析z_*”，不可悄悄复用旧直线检查。解析步长评价必须计入算术/value计数；初始eta、初始profile及更新次数语义需由新接口明确规定。

## 7. 与实际例子的衔接

原例A=(1,7)、c=(1,4)、l=(1/10,1/10)、n=2、m_-=m_+=4、L=1、eta_max=108/659。

在q=(1/2,1/2)，t=(1/5,4/5)、H=2/5、F=50，解析z_*=216/3295、eta_*=108/659，值为226368/2171405。
原已证联合最优仍为q=(3/4,1/4)、eta=108/659、Psi*=53568/434281；profile梯度在该点给零全局间隙。

解析消元能消除步长对当前q的滞后；在同样8次更新和12次线二分内能否达到1e-6，必须由后继冻结实现的实际返回判断。本稿没有提前宣称收敛成功。
