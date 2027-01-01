# 常数时钟下完整活动—不应期状态的有限 Gaussian 闭式核

状态：新解析推导，等待独立审阅和实际数值资格。此文把既有R2 STATE_FLOW的renewal测度解进一步写成有限个显式Gaussian核。它是R19的独立常数时钟参考入口，不改R17非恒定时钟模型，也不替代一般金融反馈的Green求解。

## 1. 模型与首达卷积

固定D,s,a,h>0、β∈R，活动过程为
\[
dX_t=-m\,dt+\sqrt{2\nu}\,dW_t,\qquad m=\beta/s,\quad\nu=D/s.
\]
每次首次到0发放事件，等待物理h后重置至a。初始为活动x>0。β允许正、零、负；有限时间公式不需要首达以概率1发生。定义
\[
\phi_\nu(T,z)=\frac{e^{-z^2/(4\nu T)}}{\sqrt{4\pi\nu T}},\qquad
f_d(T)=\frac dT\phi_\nu(T,d-mT),\quad T>0,\ d>0.
\tag{1}
\]
对T≤0定义f_d=F_d=0，F_d为首达CDF：
\[
F_d(T)=
\Phi\!\left(\frac{mT-d}{\sqrt{2\nu T}}\right)
+e^{md/\nu}\Phi\!\left(\frac{-mT-d}{\sqrt{2\nu T}}\right).
\tag{2}
\]
m<0时总首达质量exp(md/ν)<1；没有把未首达路径丢失为数值误差。

对q>0，首达Laplace变换为
\[
L_q(d)=\exp\!\left(\frac{m-\sqrt{m^2+4\nu q}}{2\nu}d\right).
\]
因此独立首达时间的有限测度卷积满足
\[
f_{d_1}*f_{d_2}=f_{d_1+d_2}.
\tag{3}
\]
该恒等式包含可能的缺陷质量，由正有限测度Laplace变换唯一性得到。令
\[
d_n=x+(n-1)a,\quad n\ge1.
\]
第n个事件时刻的密度是f_dn(t−(n−1)h)，第n次reset返回活动a的时刻密度是f_dn(t−nh)。

## 2. 无事件项与n次reset后的活动密度

无事件、尚未被杀死的活动密度为
\[
p_0(t;x,y)=
\phi_\nu(t,y-x+mt)
\left(1-e^{-xy/(\nu t)}\right),\qquad y>0,t>0.
\tag{4}
\]
对n≥1且T=t−nh>0，设d=dn。经历n次事件及n次不应期退出、仍在活动段的密度为
\[
p_n(t;x,y)=
\frac{e^{m(d+a-y)/(2\nu)-m^2T/(4\nu)}}{\sqrt{4\pi\nu T}}
\left[
e^{-(d+|a-y|)^2/(4\nu T)}
-e^{-(d+a+y)^2/(4\nu T)}
\right].
\tag{5}
\]
T≤0时定义为0。两个平方距离满足d+|a−y|≤d+a+y，所以每项非负。完整活动密度是有限和
\[
p(t;x,y)=p_0(t;x,y)+\sum_{n\ge1:\ t>nh}p_n(t;x,y).
\tag{6}
\]
有限性来自每个完整不应期长度h>0，不来自人为截断事件次数。

**推导。** 强Markov性给
\[
p_n(t;x,y)=\int_0^{t-nh} f_{d_n}(u)\,
p_0(t-nh-u;a,y)\,du.
\]
被杀死核的Laplace变换为
\[
K_q(a,y)=\frac{e^{m(a-y)/(2\nu)}}{\sqrt{m^2+4\nu q}}
\left[
e^{-\sqrt{m^2+4\nu q}|a-y|/(2\nu)}
-e^{-\sqrt{m^2+4\nu q}(a+y)/(2\nu)}
\right].
\]
乘Lq(dn)，再使用
\[
\mathcal L_T\!\left[e^{-m^2T/(4\nu)}
\phi_\nu(T,\ell)\right](q)
=\frac{e^{-\ell\sqrt{m^2+4\nu q}/(2\nu)}}{\sqrt{m^2+4\nu q}}
\]
即得(5)。没有在运行时保留时间卷积或进行复频域反演。

## 3. 无增长指数的正数值表达

式(5)用于推导，实际实现不应先形成大指数再乘极小Gaussian。若0<y≤a，直接等价为
\[
p_n=\phi_\nu(T,y-d-a+mT)
\left(1-e^{-(d+a)y/(\nu T)}\right).
\tag{7}
\]
若y≥a，令
\[
B(T,d,y)=
\begin{cases}
e^{-m(y-a)/\nu}\phi_\nu(T,d+y-a-mT),&m\ge0,\\
e^{md/\nu}\phi_\nu(T,d+y-a+mT),&m<0.
\end{cases}
\]
则
\[
p_n=B(T,d,y)\left(1-e^{-a(d+y)/(\nu T)}\right).
\tag{8}
\]
除Gaussian的规范化因子外，所有指数的自变量非正；两分支在m=0与y=a处相等。1−exp(−z)须用经资格的expm1或严格包围，不能忽略近零相消或下溢。该重写不改变模型或把反射项删去。

## 4. 完整不应期年龄密度与已有年龄

对fresh活动x初态、0≤z<h，
\[
r(t;x,z)=\sum_{\substack{n\ge1\\t-z>(n-1)h}}
 f_{d_n}(t-z-(n-1)h).
\tag{9}
\]
每项表示第n个事件恰发生于t−z，此后仍在该次不应期。只要t固定，和项有限。它没有把多个年龄压成平均剩余时间。

若初态为已有年龄z0∈[0,h)，令e=h−z0：
- 0≤t<e：状态为不应期年龄z0+t的Dirac质量；
- t=e：按退出后约定，为活动a的Dirac质量；
- t>e：使用fresh活动a在时间t−e的(6)、(9)。

一般初始活动/年龄测度对上述两类核作线性积分。初始测度中的原子及确定年龄平移需要保留；普通密度公式不能覆盖这些Dirac项而不另说明。

## 5. 质量、通量与reset源的逐项恒等式

无事件活动质量为
\[
P_0^A(t)=1-F_x(t).
\]
对n≥1，
\[
P_n^A(t)=F_{d_n}(t-nh)-F_{d_{n+1}}(t-nh)\ge0,
\tag{10}
\]
\[
P_n^R(t)=F_{d_n}(t-(n-1)h)-F_{d_n}(t-nh)\ge0.
\tag{11}
\]
它们分别是(5)、(9)的空间/年龄积分。将(10)–(11)与P0A相加，有限和望远镜消去，精确得到总质量1。正漂移导致最终不触界的质量仍在活动状态中，不是消失于边界。

事件通量是
\[
J(t;x)=\sum_{n\ge1}f_{d_n}(t-(n-1)h)
=\nu\,\partial_y p(t;x,0^+).
\tag{12}
\]
R18中首达风险与事件流的区别因此可直接核对：F是累计首达，f是首次事件密度，J叠加各个renewal事件；不能直接把F当即时hazard或把p0的通量当含reset的全部通量。

对n≥1、T=t−nh>0，pn在y=a连续，导数具有正确的reset跳跃：
\[
\partial_y p_n(t;x,a^+)-\partial_y p_n(t;x,a^-)
=-f_{d_n}(T)/\nu.
\tag{13}
\]
因此完整核在分布意义满足
\[
\partial_t p=\nu\partial_{yy}p+m\partial_yp+r(t,h^-)\delta_a,
\quad p(t,0)=0,\quad
\partial_t r+\partial_zr=0,\quad r(t,0)=J(t).
\]
(13)正好补偿reset处的Dirac源，不能把有该源的密度强行当作处处C²。

累计事件矩同样是有限和：
\[
E_xN_t=\sum_{n\ge1}F_{d_n}(t-(n-1)h),\qquad
E_xN_t^2=\sum_{n\ge1}(2n-1)F_{d_n}(t-(n-1)h).
\tag{14}
\]
这些恢复既有renewal累计读出；新补的是与它们同一过程的完整活动和年龄密度闭式表达。

## 6. 独立参考、连续输入与实际成本

对固定fresh初点和固定t，核评价只涉及有限个Gaussian、正指数差以及首达CDF；事件数上界由t/h决定。活动区间概率可以先按y=a拆开，再积分Gaussian及指数乘Gaussian，得到Φ表达；年龄区间概率由(9)的F差得到。实现须验证带大系数的Gaussian尾积分，不能因有闭式就把宿主erf/CDF当作无误差真值。

这给R19的resolvent时间逼近提供一个独立原始时间参考。比较时仍应使用同一个终端读出f=(q0R_q0)²g与同一活动/已有年龄初态；把参考作用于g而把近似作用于f会变成不同问题。若f的分片解析表达已取得资格，Gaussian乘指数/多项式的有限积分可继续用于参考；其来源、格式和求值成本另计。

本公式没有时间离散误差，但不能据此声称整网无计算成本。一般初始分布仍需对x积分；向N个活动/年龄目标逐对组装可以有二次空间成本。解析化消去的是时间renewal卷积，不自动消去初始分布、参数变化或最终读出的积分。R19的半分离resolvent扫描与本固定时间Gaussian参考承担不同角色，可在同一质量要求下比较实际费用。

参数在一段内固定时，(6)、(9)给出该段的完整状态传播。下一段改变参数，必须携带上一段完整活动/年龄测度，再用新参数传播；不能每段重新使用fresh初点。h与a改变时，已有不应期的退出与reset政策仍按R18显式规定。边界移动同样需指定共移动或固定参考时钟及触界状态映射。

对于x>0、a>0的固定fresh模型，新增事件项在t=nh处的T↓0极限由exp(−d_n²/(4νT))压制；这不等于所有状态与参数下均匀可微。t=0初始Dirac、已有年龄的确定退出、移动reset位置处的密度导数跳跃以及x↓0的边界层都需要各自的弱读出处理。式(13)尤其表明不能把普通密度的逐点光滑性当成整个神经算子的全参数光滑性。

一般状态时钟ϑ≠0时，Lq(x)Lq(a)通常不等于Lq(x+a)，首达距离加法(3)不再成立；持续金融Call/Put漂移也会改变齐次核。因此本有限Gaussian求和不能移植为非恒定时钟或真实金融内域的精确解。那些模型继续使用R17完整变换与R18正Green核。

## 7. 当前结论

已在同一常数时钟过程内给出：完整活动密度的有限正闭式和、年龄密度及原子初态规则、逐项质量恒等式、reset源导数跳跃、通量与累计矩的一致性，以及避免增长指数的等价公式。这里没有新数值执行、没有重新解释R6反例，也没有改写旧实验的通过/失败。

Gaussian吸收核、首达Laplace变换与renewal分解为经典工具；本文件明确组合它们以服务HCSN完整状态参考，不对这些一般方法作首次发明声明。基础出处和最初状态测度构造见同仓R2的STATE_FLOW_ZH.md及R18 STATEFUL_RESOLVENT_ZH.md。
