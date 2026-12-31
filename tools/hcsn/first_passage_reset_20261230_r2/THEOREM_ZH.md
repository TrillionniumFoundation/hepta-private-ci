# 固定系数真实首达重置的可微群体计数与电流

## 1. 对象、路径重置和非爆炸

设 x>0、sigma>0、mu∈R。一次周期从正距离x出发，
X_t=x+mu t+sigma W_t，首次达到0时发出一个spike并瞬间跳回x。
此后沿同一Brownian运动的强Markov增量继续；所有周期具有同一漂移、扩散和重置距离。
若某次永不命中，之后的spike数不再增加。

令Y_t=mu t+sigma W_t，M_t=sup_{0<=s<=t}(-Y_s)，S_n=inf{t:Y_t=-nx}。
可以在同一概率空间逐路径构造
\[
N(t)=\lfloor M_t/x\rfloor,\qquad X^{reset}_t=x+Y_t+xN(t).
\]
在每个S_n，左侧状态为0，右侧状态为x。强Markov性使相邻等待时间独立且同分布，
允许等待时间取无穷。严格地说，可预先独立抽取这些潜在周期等待时间，
累计和一旦包含无穷便永久为无穷，不定义无穷减无穷。连续Brownian路径在紧时间区间上有有限极值，
所以N(t)在每个有限t都有限，过程非爆炸。
这一构造仍有整数计数、跳跃重置和逐路径spike点过程。
本文平滑的是群体/重复试验的期望，不是把单条轨道的离散reset消除。

## 2. 首达式、级数和真正更新方程

对任意距离a>0、t>0，定义
\[
d_+=(a+\mu t)/(\sigma\sqrt t),\quad
d_-=(a-\mu t)/(\sigma\sqrt t),\quad K=e^{-2\mu a/\sigma^2},
\]
\[
F(a,t)=\Phi(-d_+)+K\Phi(-d_-),\qquad
f(a,t)=\frac{a}{\sigma\sqrt{2\pi t^3}}e^{-(a+\mu t)^2/(2\sigma^2t)}.
\]
这是向下首达0的CDF与密度；对应公开来源中的向上版本需把漂移取反。
在s>0处，其缺陷Laplace变换为
\[
E[e^{-s\tau_a};\tau_a<\infty]
=\exp\{-a(\mu+\sqrt{\mu^2+2\sigma^2s})/\sigma^2\}.
\]
n个独立周期的Laplace变换等于距离nx的变换；同一Brownian水平首达构造也直接给出
S_n与tau_(nx)同分布。由非负级数的Tonelli定理，
\[
m(t)=E[N(t)]=\sum_{n\ge1}F(nx,t),\qquad
j(t)=m'(t)=\sum_{n\ge1}f(nx,t).
\]
下节的统一界使第二式及导数操作正当。给定S_1后的独立再生还给出
\[
m(t)=F(x,t)+\int_0^t f(x,s)m(t-s)\,ds,\quad
j(t)=f(x,t)+\int_0^t f(x,s)j(t-s)\,ds.
\]
这是重复命中和重置的完整更新式。仅使用F(x,t)、f(x,t)会漏掉第二次及之后的spike。
群体所有神经元在t=0均从同一重置状态出发；任意年龄分布初始化需要相应首周期/年龄方程。

## 3. 全有限时间的一阶可微性

固定任意紧参数集
x∈[x_-,x_+]、sigma∈[sigma_-,sigma_+]、|mu|<=M，
其中x_->0、sigma_->0，并固定有限T_*>0。
当n x_->=2MT_*时，对所有0<t<=T_*，
\[
(nx+\mu t)^2/(2\sigma^2t)\ge c n^2/t,\qquad c=x_-^2/(8\sigma_+^2)>0.
\]
f(nx,t)及其对x、mu、sigma、t的一阶导数，
都由有限个常数乘n^k t^{-r} exp(-c n^2/t)的项控制，r>0。
对每个这种项，
\[
\sup_{0<t\le T_*}t^{-r}e^{-cn^2/t}
\le (2r/(ec))^r n^{-2r}e^{-cn^2/(2T_*)}.
\]
证明是把指数均分，一半取t<=T_*的界，另一半与t^{-r}一起在t>0上求最大值。
因此所有上述级数有与参数和t无关的可求和Gaussian主函数。
有限个较小n的项在t趋零时也被其自身正距离的指数控制。

Weierstrass M判据及积分/微分交换给出：j与m在每个有限正时间窗口内对
(x,mu,sigma,t)联合C1，可以逐项求导；在t=0作全零延拓后，
相应一阶右导数也为0。F及其参数导数也可由f及其参数导数从0积分获得，
所以没有把t=0附近的奇异幂因子忽略。
mu=0不破坏任何有限时间可微性。下述长期三种行为的区别是t趋无穷的非一致极限，
不能倒过来声称有限时间在mu=0发生不可微跳变。
x趋0或sigma趋0不在此紧集定理内。

## 4. 可执行的一阶公式

令B=K Phi(-d_-)、H=phi(d_+)。恒等式K phi(d_-)=phi(d_+)给出
\[
F_a=-2H/(\sigma\sqrt t)-2\mu B/\sigma^2,\quad
F_\mu=-2aB/\sigma^2,
\]
\[
F_\sigma=2aH/(\sigma^2\sqrt t)+4\mu aB/\sigma^3,\qquad F_t=f.
\]
对第n项必须使用partial_x F(nx,t)=n F_a(nx,t)。
密度的导数为
\[
\partial_x f(nx,t)=f[1/x-n(nx+\mu t)/(\sigma^2t)],
\]
\[
\partial_\mu f=-f(nx+\mu t)/\sigma^2,\quad
\partial_\sigma f=f[-1/\sigma+(nx+\mu t)^2/(\sigma^3t)],
\]
\[
\partial_t f=f[-3/(2t)+(nx)^2/(2\sigma^2t^2)-\mu^2/(2\sigma^2)].
\]
求和得到m/j对全部三个模型参数和时间的一阶导数。
若一个外部固定金融参数图给x(theta)=log(V/b(theta))，V是固定物理资产，
则dx/dtheta=-(db/dtheta)/b；完整链式法则还包括mu、sigma和观察时间的变化。
这里要求在一个周期及所有重置周期中图给出的参数保持相同；
状态反馈或时变阈值不能直接代入此独立周期闭式。

## 5. 统一、显式且可外向计算的尾界

固定一个正时间窗0<tau<=t<=T_*以及上述紧参数盒。令
\[
\alpha=x_-^2/(2\sigma_+^2T_*),\quad
\beta=MT_*/x_-,\quad g_n=e^{-\alpha(n-\beta)^2}.
\]
对n>beta，事件比较加Brownian反射原理给出F(nx,t)<=2g_n，
同时H<=h g_n，h=1/sqrt(2pi)。B非负且不大于F，故B<=2g_n。
令L=N+1>beta，d=L-beta、r=exp[-alpha(2d+1)]<1。
因为k^2>=k，
\[
g_{L+k}/g_L=e^{-\alpha(2dk+k^2)}\le r^k.
\]
定义Q_p=g_L sum_(k>=0)(L+k)^p r^k，p=0,1,2,3。
将(L+k)^p展开，并用
\[
S_0=(1-r)^{-1},\ S_1=r(1-r)^{-2},\
S_2=r(1+r)(1-r)^{-3},\
S_3=r(1+4r+r^2)(1-r)^{-4}
\]
得到有限代数式。因此sum_(n>N)n^p g_n<=Q_p。
所有常量用区间四则、sqrt、exp外向计算，
并验证L-beta的下界为正、r的上界严格小于1。

令C=x_+/(sigma_- sqrt(2pi) tau^(3/2))，D=MT_*。
以下分别是十个尾部绝对值的上界：
\[
B_m=2Q_0,\qquad B_j=CQ_1,\qquad B_{m_t}=B_j,
\]
\[
B_{m_x}=[2h/(\sigma_-\sqrt\tau)+4M/\sigma_-^2]Q_1,
\]
\[
B_{m_\mu}=4x_+Q_1/\sigma_-^2,\quad
B_{m_\sigma}=[2x_+h/(\sigma_-^2\sqrt\tau)+8Mx_+/\sigma_-^3]Q_1,
\]
\[
B_{j_x}=C[Q_1/x_-+D Q_2/(\sigma_-^2\tau)+x_+Q_3/(\sigma_-^2\tau)],
\]
\[
B_{j_\mu}=C[D Q_1/\sigma_-^2+x_+Q_2/\sigma_-^2],
\]
\[
B_{j_\sigma}=C[(1/\sigma_-+D^2/(\sigma_-^3\tau))Q_1
+2x_+D Q_2/(\sigma_-^3\tau)+x_+^2Q_3/(\sigma_-^3\tau)],
\]
\[
B_{j_t}=C[(3/(2\tau)+M^2/(2\sigma_-^2))Q_1
+x_+^2Q_3/(2\sigma_-^2\tau^2)].
\]
这些是整个声明盒的界，不是点样本最大误差。m、j、m_t的尾部已知非负，
可用[0,B]；其他导数保守使用[-B,B]。

## 6. 正态CDF与实际有限精度门

中心|z|<4使用
\[
\Phi(z)=\frac12+h\sum_{k=0}^{K-1}
\frac{(-1)^k z^{2k+1}}{2^k k!(2k+1)}+R_K,\quad
|R_K|\le \frac{h|z|^{2K+1}}{2^K K!(2K+1)}.
\]
该界来自exp(-u^2/2)的Lagrange余项，积分至|z|；
不依赖把负z误当成交错正项序列。K=160。

对z>=4，写Phi(-z)=phi(z)R(z)，
R(z)=integral_0^infty exp(-zu-u^2/2)du。
令I_k为带u^k的同一积分，r_k=I_k/I_(k-1)>0。
分部积分给I_1=1-zI_0和r_k=k/(z+r_(k+1))，
故R=1/(z+1/(z+2/(...)))。
截至分子K，未知正尾为r_(K+1)；尾取0和无穷分别给
第K和第K-1个收敛分数，逐层反单调性使它们包住真实值。
C_0=1/z为上端，C_1=z/(z^2+1)为下端，可检查索引。
实现K=64并对每一步作区间运算，不以实数交错性替代浮点包含。
负z使用Phi(z)=1-Phi(-z)，完整输入区间用单调端点包络。

有限和区间加第5节的尾区间包含真无限和。
实际返回值是二进制64位数v，最终误差门检查
sup_{u in enclosure}|v-u|<=指定正容差。
因此截断尾小而CDF求值包络过宽时仍拒绝，
不会把任一来源的误差忽略。所有表中近似数字不代替完整区间端点。

## 7. 三种长期行为

单周期命中概率为p=1(mu<=0)，p=exp(-2mu*x/sigma^2)(mu>0)。

### mu<0

令v=-mu>0，单周期均值为x/v。还可直接把j的Gaussian格点和写成
步长h_t=x/(sigma sqrt(t))、中心b_t=v sqrt(t)/sigma的Riemann和。
中心趋正无穷、步长趋零，Gaussian及u乘Gaussian具有有限总变差，
平移格点的积分误差趋零，得到j(t)趋v/x。
由Cesaro积分，m(t)/t也趋v/x。这对应持续重复放电的稳态平均率。

### mu=0

使用同一步长h_t的两条可积Riemann和，分别得到
\[
m(t)\sim(\sigma/x)\sqrt{2t/\pi},\qquad
j(t)\sim\sigma/(x\sqrt{2\pi t}).
\]
第二式是直接对密度级数取极限，并非对第一条渐近式非法求导。
单周期几乎必然命中，但等待时间均值为无穷；计数无界增长而平均率趋零。

### mu>0

N(infty)为允许0次的几何总次数，P(N(infty)>=n)=p^n。
由单调收敛，
\[
E[N(\infty)]=p/(1-p),\qquad m(t)\uparrow p/(1-p).
\]
令q=exp(-mu*x/sigma^2)=sqrt(p)，对密度级数作可和主导极限还给
\[
j(t)\sim\frac{x}{\sigma\sqrt{2\pi}}\frac{q}{(1-q)^2}
t^{-3/2}e^{-\mu^2t/(2\sigma^2)}.
\]
把缺陷密度f(x,t)除以p，是条件于命中的另一模型；
它恰等于漂移取反后的密度，并不保留原模型中“永不再发放”的概率。
三个长期结论不能在mu=0附近无条件交换参数与无限时间极限。

## 8. 吸收边界与重置通量

群体密度满足半直线上的吸收与再注入方程（弱意义）：
\[
\partial_t p=-\mu\partial_y p+\frac{\sigma^2}{2}\partial_{yy}p
+j(t)\delta(y-x),\quad p(0,t)=0,\quad p(y,0)=\delta(y-x),
\qquad j(t)=\frac{\sigma^2}{2}\partial_y p(0+,t).
\]
用单周期吸收核作Duhamel展开可得
p=p_abs+integral_0^t j(s)p_abs(t-s)ds，
对边界取出流即第2节更新方程。每次出流在x重新注入，有限时间总概率守恒。
因此这里的j确实来自真正命中与reset，不是继续区内的一条无边界周期轨道。
输入相关时变漂移/阈值的核一般依赖两个时间；同一卷积和距离nx闭式不再自动成立。

## 9. 唯一声明的时钟接口

设A(t;theta)是确定性的全局C1时钟，A(0)=0，A'>0，
在所研究紧时间和参数集上导数受控，并使A(t)落入已验证的操作时间窗口。
对同一个固定系数重置过程作全局时间变换，得到
\[
m_{phys}(t)=m(A(t)),\qquad j_{phys}(t)=A'(t)j(A(t)).
\]
其连续段物理生成元为A'(t)L，漂移是mu A'、扩散系数是sigma sqrt(A')。
参数导数包括时钟速度的导数。
验证例A=t+k t^2对k的导数为
partial_k m=t^2 j(A)，
partial_k j_phys=2t j(A)+A't^2 j_t(A)。

随机依赖时钟、与spike相互作用的状态时钟，以及每次reset后重新启动的年龄时钟
均不包含在此结论中。后者即使有单周期F(x,A(age))，其第n次等待时间之和
也通常不等于F(nx,A(t))。
这里没有使用私有theta材料，也未声称任何额外机械极限定理成立。

## 10. 与可训练神经算子的关系

输出(m,j)及其解析参数切线提供一个可以链式训练的群体神经算子，
其spike事件定义来自真正首达和重置。它保留了期望中的阈值效应，
但单神经元轨道的整数事件仍不可被称作处处可微。

固定系数、固定重置距离、独立周期、确定性可用时钟是当前闭式边界。
异质群体可对这些算子作显式混合；反馈输入、运动自由边界、年龄适应、
一般随机时钟与全模态任务能力仍需各自方程和验证。
本单位的数值交叉检查只验证本定理对象，不升级这些未完成范围。
