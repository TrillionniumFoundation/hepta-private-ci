# 初始安全裕量、重置距离与固定不应期

基础单次首达公式及区间 CDF 复用冻结的 [b634da05655277cb6166a93105dbd8bb132edf4c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b634da05655277cb6166a93105dbd8bb132edf4c/tools/hcsn/first_passage_reset_20261230_r2)；不修改或重跑其13点面板。公开来源为该目录 PUBLIC_SOURCES.md 中的 Yibi Huang Brownian 首达讲义及 Pietras–Gallice–Schwalger (2020) renewal 神经元论文。本扩展没有使用私有 theta 内容。

## 1. 模型、有限和与单位

初始时刻处于 active 状态，距阈值 x0>0。active 时 dX=mu dt+sigma dW，sigma>0，达到0记录 spike。随后重置到 a>0，冻结 drift 和 diffusion 等待固定物理时长 h>0，再以相同系数和独立后续 Brownian 增量开始。初始时刻不等待 h。mu 可正、零或负。

设 tau_d 是初始距离 d 的单次首达时间，允许为无穷。强 Markov 性给各次独立 active 等待；利用
\[
 E[e^{-s\tau_d};\tau_d<\infty]
 =\exp[-d(\mu+\sqrt{\mu^2+2\sigma^2s})/\sigma^2],
\]
乘法使距离相加，变换唯一性给
\[
 S_n\overset d=(n-1)h+\tau_{x0+(n-1)a}.                 \tag{1}
\]
这包括 defective 分布；从不使用无穷减无穷。它是各 S_n 的边际分布恒等式，不是把延迟轨道替换为无延迟 Brownian 最大值路径。

令 k=n-1，d_k=x0+k a，u_k=T-k h。对 d>0 约定 F(d,u)=f(d,u)=0 当 u<=0。正 u 时
\[
 z_\pm=(d\pm\mu u)/(\sigma\sqrt u),\quad
 B=e^{-2\mu d/\sigma^2}\Phi(-z_-),\quad H=\phi(z_+),
\]
\[
 F(d,u)=\Phi(-z_+)+B,\quad f(d,u)=dH/(\sigma u^{3/2}).
\]
于是
\[
 m(T)=E N(T)=\sum_{k:u_k>0}F(d_k,u_k),\qquad
 j(T)=\sum_{k:u_k>0}f(d_k,u_k).                         \tag{2}
\]
对 T>0，N(T)<=ceil(T/h) 几乎处处，因此这里只需有限和，无无穷尾项。
m 无量纲，j 是期望计数测度密度、单位为物理时间的倒数。个体计数仍离散跳跃。

## 2. 完整一阶导数

利用 e^(-2mu d/sigma^2)phi(z_-)=phi(z_+)，直接微分得
\[
\begin{split}
 F_d&=-2H/(\sigma\sqrt u)-2\mu B/\sigma^2,\\
 F_\mu&=-2dB/\sigma^2,\\
 F_\sigma&=2dH/(\sigma^2\sqrt u)+4\mu dB/\sigma^3,\quad F_u=f,\\
 f_d&=f[1/d-(d+\mu u)/(\sigma^2u)],\\
 f_\mu&=-f(d+\mu u)/\sigma^2,\\
 f_\sigma&=f[-1/\sigma+(d+\mu u)^2/(\sigma^3u)],\\
 f_u&=f[-3/(2u)+d^2/(2\sigma^2u^2)-\mu^2/(2\sigma^2)].
\end{split}                                                   \tag{3}
\]
按固定物理坐标 (x0,a,mu,sigma,h,T)，每项贡献
\[
 Dm=(F_d,kF_d,F_\mu,F_\sigma,-kf,f),\quad
 Dj=(f_d,kf_d,f_\mu,f_\sigma,-kf_u,f_u).                  \tag{4}
\]
h 的导数不是对整数项数求差分；a 与 x0 的导数不能合并。
0<T<h 时只有 k=0 项，所以 m_a=m_h=j_a=j_h=0。

## 3. 切换表面上的 C1 定理

**定理。** 在 x0,a,sigma,h>0 的开域上，对任意有限 T 窗，按零延拓定义的 m,j 关于六变量为 C1（T=0 取右侧），包括全部 T=k h 切换表面。

**证明。** 在任意正域紧邻域中 x0,a>=epsilon，sigma 有正下界和有限上界，h>=h_min>0，|mu|、T 有界。潜在项数统一不超过 1+floor(T_max/h_min)。对任一 u_k↓0，d_k>=epsilon，充分小的 u 有 d_k+mu u>=epsilon/2，因此
\[
 H\le C\exp[-\epsilon^2/(8\sigma_{\max}^2u)].
\]
(3)中的所有负幂乘此指数均趋0。B 由 Gaussian 尾界及有界 e^(-2mu d/sigma^2) 同样控制。故 F,f 及全部一阶导数一致趋0，与 u<=0 的零函数拼接为 C1。有限求和及链式法则给(4)。T=0 的值和全部一阶导数皆为0。证毕。

x0=0 不属于此结论：自然规则产生 t=0 的瞬时事件原子，不能宣称跨 x0=0 全域 smooth。h=0 的无限级数极限也不属于有限项接口；本证明不给 h↓0 的统一误差界。实现拒绝这些边界。

## 4. 实现域、精度门与浮点范围

实现域为 x0∈[.25,1.25]、a∈[.5,1.25]、mu∈[-.6,.6]、
sigma∈[.6,1]、h∈[.1,.5]、T∈[0,3]；数学定理的正域更大。
str/Decimal 按精确十进制解释，整数精确；其他支持的 Real 先转 binary64，再按其精确值解释。bool、复数（含零虚部数组）、非有限数、错形状拒绝。

d_k,u_k 及 u_k>0 用 Fraction 精确决定，不使用 float floor(T/h)。最多检查31个 k，正时间有效项最多30个。每项只调用原 model.py 的 n=1 primitive；不挪用其旧参数盒或无限尾界。

mpmath.iv 80位外向算术、原160项中心积分 Taylor/相邻 Mills 连分数（默认分子1到64）给有限和区间 I_i。返回 binary64 中点 yhat，并计算
\[
 e_i=\sup_{v\in I_i}|\widehat y_i-v|.
\]
全部 e_i<=tolerance 才 accepted，否则 precision_not_met。公布误差上界向正无穷 nextafter，包含输出舍入。T=0 精确零。外向包含界依赖记录的区间后端语义，不是整条软件栈形式化验证；独立高精度微分/卷积是有限验证，不代替证明。

## 5. 空间尺度方向和参数场接线

固定物理 h,T，(x0,a,mu,sigma) 同乘 c>0 把 active 路径乘 c，命中时刻不变。因此
\[
 x0\,m_{x0}+a\,m_a+\mu m_\mu+\sigma m_\sigma=0
\]
对 j 同样成立。可固定空间单位 a_ref，用 (x0/a,mu/a,sigma/a,h) 四坐标：
(x0,a,mu,sigma)=(a_ref*r0,a_ref,a_ref*v,a_ref*s)，
pullback=(a_ref*y_x0,a_ref*y_mu,a_ref*y_sigma,y_h)。
这只去除一个已知尺度方向，不证明其余坐标可辨识，也不允许任意改变具有物理含义的实际 reset 距离。

若 x0=log(V/b(theta)) 且物理 V 固定，则 Dtheta x0=−Dtheta b/b；V 也变化时还需 Dtheta V/V。a,h 是独立正参数，不能把 Dtheta a 暗中并入 Dtheta x0。若周期内改变边界/系数或接入时变层反馈，(1)的常系数公式不再直接成立。

## 6. 初始 age 分布与时钟限制

(2)假设初始 active、确定距离 x0。若只知道自 reset 后已经 active 运行 u 且尚未命中，则残余首达 CDF 为
\[
 G_0(t)=[F(a,u+t)-F(a,u)]/[1-F(a,u)],
\]
而非 F(a,t)。若还观察当前位置，应使用该当前距离的强 Markov 条件分布。初始尚处 refractory、剩余 r 时，应取 G0(t)=1_(t>r)F(a,t-r)。一般群体需要 initial active/refractory 质量及 age/位置、剩余不应期分布；一个新鲜 x0 不能代替。

后续间隔核 k_h(t)=1_(t>h)f(a,t-h)，一般首达密度 g0 给
j=g0+k_h*j、m=G0+k_h*m。仅 g0=f(x0,.) 时化为(2)。

本模型 h 是物理等待时间。全局操作时钟变换只有明确 h 也在操作时间计量时才可整体用 A^(-1)；固定物理 h 一般不能仅把 T 换成 A(T)。对 j_phys=A_t j(A) 求参数导数，须 A 和 A_t 均对参数 C1、相关导数连续有界；A 单独联合 C1 不足。不包含随机/状态依赖时钟、每次 reset 重开任意时钟或公共噪声耦合群体。
