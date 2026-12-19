# 冻结 reset 计数 law 的参数 VJP：导数与可计算尾界

## 目标与边界

在已定义的一维常系数 reset 过程内，参数为 x=(v,mu,sigma,b,t)，
b>0、v<b、sigma>0、t>0。命中 b 后即时归零，整个时段的系数不变。
计数 N_t 的条件 law 是目标；收益 r*N_t 的 r 与风险偏好 eta>=0 在本算子中固定。
本页不改变原 Hepta Core，不对离散采样出的 N 作 pathwise AD，
不将此标量条件算子视为适应性多神经元网络的完整梯度。

在一条固定 Brownian 路径上，参数微扰通常不改变整数 N，
其逐路径局部导数可能为零；跨越命中边界的概率通量仍会改变 E[N] 和 CE。
因此“对一个计数张量直接反传得到零”不等于 law 对参数不敏感。
下面直接微分平滑的命中 CDF，并证明可交换无限求和与微分。

## 1. 一个命中 CDF 的解析导数

设距离 d>0、a=sigma*sqrt(t)，
z=(mu*t-d)/a，w=(-mu*t-d)/a，
I=exp(2*mu*d/sigma²)*Phi(w)，H=Phi(z)+I。
标准正态密度记为 phi。指数恒等式给出
\[
e^{2\mu d/\sigma^2}\phi(w)=\phi(z).
\]
故对任意参数微分
\[
dH=\phi(z)(dz+dw)+I\,d(2\mu d/\sigma^2).
\]
直接得到
\[
H_d=-\frac{2\phi(z)}{\sigma\sqrt t}+\frac{2\mu I}{\sigma^2},
\qquad H_\mu=\frac{2dI}{\sigma^2},
\]
\[
H_\sigma=\frac{2d\phi(z)}{\sigma^2\sqrt t}-\frac{4\mu dI}{\sigma^3},
\qquad H_t=\frac{d\phi(z)}{\sigma t^{3/2}}.
\]
最后一项正是 first-passage 时间密度，提供独立数学检查。
第 n 次 reset 对应距离 d_n=n*b-v，于是
\[
\nabla_x H_n=(-H_d,\ H_\mu,\ H_\sigma,\ nH_d,\ H_t).
\]
这里 n 的系数必须出现在 barrier 导数中；不能把各次触发当作同一初始距离。

I 可以使用已冻结的 image / erfcx 形式稳定计算；公式中的消去仍需要在预定数值域验证。
解析公式不自动构成所有浮点输入的数值证书。

## 2. 带符号计数收益的 CE 梯度

令 ell=-eta*r，p_0=1-H_1，p_n=H_n-H_(n+1)。
\[
M=E e^{\ell N}
  =1+(e^\ell-1)\sum_{n\ge1}e^{\ell(n-1)}H_n.
\]
这个尾和恒等式在 M 有限时也适用于 ell>0；v1 非负收益 API 的输入限制
不应被误读成恒等式只对 ell<=0 成立。
有限 t 的 Gaussian 最大值尾部保证所有有限 ell 的 M 存在。

当 eta>0 时，
\[
\boxed{\nabla_x C_\eta(rN)
 =\frac{-\operatorname{expm1}(\ell)}{\eta M}
      \sum_{n\ge1}e^{\ell(n-1)}\nabla_x H_n .}
\]
这是 law 的参数导数。它等价于
\(-E_{\rm tilt}[\nabla_x\log p_N]/\eta\)，
但 CDF 尾和形式无需除以很小的 p_n。
不能只保留固定 p 的效用导数而遗漏这一项。

eta=0 单独使用
\[
\nabla_x C_0(rN)=r\sum_{n\ge1}\nabla_x H_n.
\]
当 eta 很小时，expm1 避免将 e^ell-1 舍入为零。
r 固定为零时这五个物理参数导数为零；这不表示对 reward 本身的导数为零。
若 r、eta 或上游状态分布也随网络参数变化，必须再加入相应链式项，
不能把本页的固定 r/eta VJP 当成全部训练梯度。

在任意远离 sigma=0、t=0、b=0、v=b 的有界闭参数域中，
存在正的 c 和有限 C，使尾部
\(|\nabla H_n|\le C(1+n)e^{-cn^2}\)。
乘上有界 ell 的指数权重仍可求和，所以支配收敛允许交换微分与求和。
M 连续且严格为正，使 CE 微分成立。
这些条件不覆盖初值已在阈值上、零扩散、零时间或改变重置规则的边界。

## 3. 导数尾部的显式可计算界

保留 n=1,...,K，记 n0=K+1，
d0=n0*b-v，m=abs(mu)*t，D0=d0-m>0，A=sigma*sqrt(t)，V=sigma²*t。
对 n=n0+j，令 d_n=d0+j*b、D_n=D0+j*b。
Mills 界给出
\[
\phi(z_n)\le F_n=\frac1{\sqrt{2\pi}}e^{-D_n^2/(2V)},\qquad
I_n\le F_n\,\frac A{D_n}.
\]
因此定义
\[
a_d=\frac2A+\frac{2|\mu|A}{\sigma^2D_0},
\quad a_\mu=\frac{2A}{\sigma^2}(1+m/D_0),
\]
\[
b_\sigma=\frac2{\sigma A},\quad
c_\sigma=\frac{4|\mu|A}{\sigma^3}(1+m/D_0),
\quad b_t=\frac1{\sigma t^{3/2}}.
\]
逐项有
\[
|H_d|\le a_d F_n,\quad |H_\mu|\le a_\mu F_n,\quad
|H_\sigma|\le(b_\sigma d_n+c_\sigma)F_n,\quad
|H_t|\le b_t d_n F_n.
\]

令
\[
W_0=e^{\ell(n_0-1)}F_{n_0},\quad
\rho=\exp[\ell-(bD_0+b^2/2)/V]<1.
\]
后续加权 F 的相邻比率不大于 rho，故
\[
S_0=\frac{W_0}{1-\rho},\quad
S_1=\frac{W_0\rho}{(1-\rho)^2},\quad
S_n=n_0S_0+S_1,\quad S_d=d_0S_0+bS_1.
\]
加权导数尾和各分量的绝对界，按 (v,mu,sigma,b,t) 顺序为
\[
B=(a_d S_0,\ a_\mu S_0,\ b_\sigma S_d+c_\sigma S_0,\
   a_d S_n,\ b_t S_d).
\]
K 仅按输入及这个解析尾界增加，不能根据之后的差分结果挑选截断。

还须处理 M 的近似误差。设已冻结 count CE 返回实数截断区间
[L,U]，宽度 g，估计 Cbar 位于区间，Mbar=exp(-eta*Cbar)。
记 f=-expm1(ell)/eta、加权导数部分和 A_K，估计 G=f*A_K/Mbar。
由 M>=exp(-eta*U) 及 |Mbar/M-1|<=expm1(eta*g)，有
\[
|\nabla C-G|\le
 |f|e^{\eta U}B+|G|\operatorname{expm1}(\eta g)
\]
（逐分量）。eta=0 时分母为1，界退化为 |r|B。

上述界仅控制实数级数截断和 CE 分母截断。
普通 F64 的特殊函数、求和和舍入误差不包含在内；数值验证必须另报。
不应把 computed tail 下溢为0等同于证明无数学余项；
实现应保存 log-tail 信息或明确报出无法表示的区间。

## 4. 不依赖中心差分的结构检查

count law 只依赖 v/b、mu*t/b、sigma*sqrt(t)/b。
所以固定 r/eta 时必须满足
\[
vC_v+\mu C_\mu+\sigma C_\sigma+bC_b=0,\qquad
tC_t-\mu C_\mu-\tfrac12\sigma C_\sigma=0.
\]
这是空间与时间缩放守恒，不是把实现公式再抄作测试。

由于 H 对起点、漂移和时域单调，对 barrier 反向单调，
C_v、C_mu、C_t 的符号应与 r 一致，C_b 的符号与 r 相反。
sigma 不享有同一普遍单调性，不应强加正导数门。

本算子为冻结一维命中 law 提供可训练参数导数参考。
将它接到真实生成器，仍需定义状态分布传播、联合多模态 payoff、
控制成本和所有共享参数的链式依赖。
原 Hepta 的区间末均值 reset 与本页即时 reset 的分布不是同一模型，
本页不会把两者的训练证据互相替代。
