# 真实移动边界 population 的线性响应、失稳反例与慢控制器条件

本文件继续本目录 `README.md` 的同一个有噪声例子，但把控制器输入由瞬时稳态响应 `Phi(b)` 改成真实首达通量 `J(t)`。下面的公式是这个明确增加的神经反馈模型的推导，不是 He–Xiong 的金融定价解析解。静态三个根仍然成立；静态标量 ODE 的稳定性不能直接移植到 population。

## 1. 明确模型与局部适用域

取常数 `D>0`、固定反射端 `L`、固定绝对 reset 位置 `a<L`、确定不应期 `d>0`；本文件的显式瞬态公式限定 **零漂移**。吸收端 `b(t)<a`。活动密度和不应期年龄密度满足

\[
 \partial_t p=D\partial_{yy}p+J(t-d)\delta(y-a),\quad b(t)<y<L,
 \qquad p(t,b(t))=0,\quad p_y(t,L)=0,
\]
\[
 J(t)=D p_y(t,b(t)),\qquad
 \partial_t q+\partial_\xi q=0,\quad q(t,0)=J(t),\quad 0<\xi<d,
\]
\[
 \tau_b\dot b=b_0+wJ(t)-b,\qquad
 \int_{b(t)}^L p(t,y)\,dy+\int_0^d q(t,\xi)\,d\xi=1.
\]

使用 `J(t-d)` 时，必须同时指定与不应期年龄密度相容的历史；它并非凭空产生的旧脉冲。由于吸收边界上 `p=0`，Leibniz 公式中的 `-b_dot p(b)` 为零。不应期到期后释放到固定 `a`，因此移动边界不产生 reset 的 `delta-prime` 项。

本文研究一个严格处于 `b*<a` 的稳态附近、保持正 gap 的小扰动和归一化质量空间的**线性特征谱**。静态 `Phi<=1/d` 不约束瞬态 `J(t)` 的峰值；因此本目录静态标量控制器的不变区间不能作为这个完整 population 的全局 gap 保持证明。全局存在性、任意大扰动、边界碰撞、饱和控制器、不同初始质量或非零漂移均未在此获得统一定理。无右半平面特征根也不能在未验证生成算子与谱映射条件时直接改称完整非线性全局稳定。

## 2. 同一稳态的完整密度

记 `Z=L-b*`、`A=L-a`，因此 `Z>A>0`。稳态活动密度和事件率为

\[
 p_*(y)=\frac{J_*}{D}\min(y-b_*,a-b_*),\qquad
 q_*(\xi)=J_*,\qquad
 J_*=\left[d+\frac{Z^2-A^2}{2D}\right]^{-1}.
\]

这确实满足质量归一化、扩散方程、reset 处斜率跳跃及吸收/反射边界。因此 `b*=b0+w Phi(b*)` 的每个根都给出完整模型的一个精确稳态，而不只是标量代理模型的根。

## 3. Eulerian 形状导数与闭式传递函数

令 `b=b*+beta exp(st)`、`p=p*+u exp(st)`、`J=J*+j exp(st)`。边界条件微分得到

\[
 u(b_*)=-\frac{J_*}{D}\beta,\qquad u'(L)=0.
\]

一般通量导数为 `j=D[u'(b*)+beta p*''(b*)]`；此零漂移稳态在吸收端附近是线性的，故 `p*''(b*)=0`，这里恰好有 `j=D u'(b*)`。这项消去是模型性质，不是忽略移动边界。线性方程是

\[
 su=Du''+j e^{-sd}\delta_a,\qquad j=Du'(b_*).
\]

令 `k=sqrt(s/D)` 取主支。吸收首达的 Laplace 变换为

\[
 h_s(y)=\mathbb E_y e^{-s\tau_{b_*}}
       =\frac{\cosh(k(L-y))}{\cosh(kZ)},\qquad
 H(s)=h_s(a)=\frac{\cosh(kA)}{\cosh(kZ)}.
\]

反射–吸收 killed resolvent `G_s(a,y)` 满足 `D partial_y G_s(a,b*)=H(s)`。分解

\[
 u(y)=-\frac{J_*\beta}{D}h_s(y)+j e^{-sd}G_s(a,y)
\]

并取吸收通量，得到完整的边界到事件率响应

\[
 \boxed{\chi(s)=\frac{j}{\beta}
 =\frac{J_* k\tanh(kZ)}{1-e^{-sd}H(s)}.}
\tag{T1}
\]

这是相同实际扩散生成元、相同固定 reset、相同不应期的响应，已经包含循环再注入的几何 resolvent 分母。分子是移动吸收端的形状源；不能只用首达变换的分母来代替它。

### 零频可去奇点和质量方向

设一次完整 cycle 长度 `C=d+tau_b*`，`m=E C=1/J*`。定义

\[
 Q(s)=\int_{b_*}^L h_s(y)\,dy=\frac{\tanh(kZ)}{k},\qquad
 B(s)=\mathbb E\int_0^C e^{-st}\,dt=\frac{1-e^{-sd}H(s)}s.
\]

于是 `chi=J* Q/(D B)`，`Q(0)=Z`、`B(0)=m`，故

\[
 \boxed{\chi(0)=\frac{J_*^2 Z}{D}=\Phi'(b_*).}
\tag{T2}
\]

归一化质量扰动上的反馈特征式为

\[
 C_\tau(s)=1+\tau_b s-w\chi(s)=0.
\tag{T3}
\]

直接乘分母会得到

\[
 F(s)=(1+\tau_b s)[\cosh(kZ)-e^{-sd}\cosh(kA)]
      -wJ_* k\sinh(kZ),
\]

它在 `s=0` **总有一个额外零点**。不能把这个质量守恒方向当作失稳。实际采用

\[
 G(s)=\frac{(1+\tau_b s)[1-e^{-sd}H(s)]-wJ_*k\tanh(kZ)}s,
 \qquad G(0)=\frac{1-w\Phi'(b_*)}{J_*}.
\tag{T4}
\]

`cosh(kZ)` 在闭右半平面没有零点；`G` 在该域解析，包括 `s=0` 的连续延拓。若确在 fold 上 `w Phi'=1`，除去恒有的质量因子后仍然留下真实零特征根。对于 `s!=0`，积分线性 PDE 并加上年龄密度 `j exp(-s xi)`，自动得到活动加不应期的总质量扰动为零。

首达分布因 `D>0` 为连续非格点分布，故 `K(s)=E exp(-s C)` 在 `Re s>=0,s!=0` 满足 `|K(s)|<1`。因此上述 renewal 分母没有被隐藏的非零右半平面极点。实际谱还需区分未被边界控制器观测的扩散模态；它们不能由一个不加说明的标量式被宣布不存在。这里 killed diffusion 模态自身严格在左半平面；完整右半平面 eigenmode 的非零 boundary/flux 部分由 (T3) 覆盖。

## 4. 精确反例：静态稳定分支在完整瞬态反馈下失稳

继续使用静态文件的有理参数

\[
 D=L=1,\quad a=9/10,\quad d=351/200,\quad b_0=-5/2,\quad w=45/8.
\]

三个完整稳态的边界是 `-1,0,1/2`；两外根均满足 `w chi(0)=4/5`，中根为 `10/9`。静态标量控制器把外根标记为稳定，但取 **tau_b=1/100**，两个外根都具有严格正实特征根：

- 在 `s=0`，`C_tau(0)=1/5>0`。
- 在正实 `s=1`，`0<e^{-d}H(1)<1`，故 `w chi(1)>wJ* tanh(Z)`。
- 低边界 `b*=-1`：`wJ*=3/2`、`Z=2`。由 `exp(4)>13>17/3` 得 `tanh(2)>7/10`，因此 `w chi(1)>21/20>101/100`。
- 高边界 `b*=1/2`：`wJ*=3`、`Z=1/2`。由 `exp(1)>5/2` 得 `tanh(1/2)>3/7`，因此 `w chi(1)>9/7>101/100`。

两分支都有 `C_tau(1)<0`，连续性保证 `(0,1)` 内有正实根。这是**解析的实际 population 线性失稳反例**，不依赖网格、时间积分或把准静态代理当真实系统。数值求根及独立分段 BVP 只是复验。

中根因 `w chi(0)>1`，有 `C_tau(0)<0`；而任意 `tau_b>0` 时，实 `s` 趋向正无穷有 `C_tau(s)->+infty`，所以中根对所有正控制器时间常数都有正实根。

## 5. 外根的充分慢反馈谱定理

在任意一个满足 `g=w chi(0)<1` 的此类稳态，存在有限 `tau_0`，使所有 `tau_b>tau_0` 的闭右半平面都没有 (T3) 的根。

**证明。** `chi` 在闭右半平面包括零频连续并解析延拓，且 `chi(s)=O(sqrt(|s|))` 在该半平面的大半径处一致成立。先取小 `epsilon>0`，使半盘内 `w|chi(s)-chi(0)|<(1-g)/2`。对任意正 `tau_b`，此处

\[
 \operatorname{Re}[1+\tau_b s-w\chi(s)]>(1-g)/2.
\]

盘外

\[
 M_\epsilon=\sup_{\operatorname{Re}s\ge0,|s|\ge\epsilon}
                  \frac{w|\chi(s)|}{|s|}<\infty.
\]

取 `tau_b>M_epsilon`，由 `|1+tau_b s|>=tau_b|s|>w|chi(s)|` 排除全部盘外根。证毕。

这是明确模型的**特征谱充分条件**。它没有证明任意闭环、任意初值的非线性稳定，更没有证明训练优化的收敛性。

## 6. 可复核的全频小增益界

实际固定 `tau_b=50` 时，可以用解析低频/高频界，加上中间有限频段的逐区间包围，检验

\[
 \sup_{\omega\in\mathbb R}\left|
   \frac{w\chi(i\omega)}{1+i\tau_b\omega}\right|<1.
\tag{T5}
\]

这比在离散频点画图强；脚本会保存区间覆盖、严格余量以及所用 outward interval arithmetic 精度。下列解析条件是这一检验的基础。

### 6.1 低频半盘界

`|Q(s)|<=Z` 对闭右半平面成立。设 `m2=E C^2`，则由积分表示

\[
 |B(s)-m|\le |s|m_2/2,\qquad
 |B'(i\omega)|\le m_2/2.
\]

这里

\[
 \mathbb E_a\tau_{b_*}^2
 =\frac{5Z^4-6Z^2A^2+A^4}{12D^2},\quad
 m_2=d^2+2d\frac{Z^2-A^2}{2D}+\mathbb E_a\tau_{b_*}^2.
\]

只要 `delta m2/(2m)<1`，半盘 `|s|<=delta,Re s>=0` 内

\[
 \left|\frac{w\chi(s)}{1+\tau_b s}\right|
 \le\frac{g}{1-\delta m_2/(2m)}.
\tag{T6}
\]

### 6.2 高频右半平面尾界

令 `r=|s|`、`x=Re sqrt(s/D)>=sqrt(r/(2D))`。由双曲函数模的恒等式

\[
 |H(s)|\le R_H(x)=\frac{\cosh(xA)}{\sinh(xZ)},\qquad
 |\tanh(kZ)|\le\coth(xZ).
\]

`R_H(x)` 在 `x>0` 严格下降，因为 `A tanh(xA)-Z coth(xZ)<0`。若 `R_H(x_R)<1`，则全部 `Re s>=0,|s|>=R` 有

\[
 \left|\frac{w\chi(s)}{1+\tau_b s}\right|
 \le \frac{wJ_*}{\tau_b\sqrt{DR}}
       \frac{\coth(x_R Z)}{1-R_H(x_R)},
 \quad x_R=\sqrt{R/(2D)}.
\tag{T7}
\]

一个严格小于 1 的右端已排除该尾部全部特征根，且无需按频率继续采样。

### 6.3 中频逐区间包围

对 `omega in[l,r]`，取中点 `omega_c`、半宽 `h`，用任意精度区间运算得到 `|B(i omega_c)|` 的下界 `B_c^-`。只要 `B_c^- -h m2/2>0`，整个区间都有

\[
 \left|\frac{w\chi(i\omega)}{1+i\tau_b\omega}\right|
 \le \frac{wJ_*Z}
 {D[B_c^- -h m_2/2]\sqrt{1+\tau_b^2 l^2}}.
\tag{T8}
\]

端点用有理数保存；脚本自适应二分直到每个区间的界通过预设门槛，同时核查无缝覆盖 `[delta,R]`。结合 (T6)、(T7)，以及适当大半圆上的衰减，可由最大模原理把虚轴的小增益界延拓到整个右半平面。这给出一个可复算的充分证书，可信范围仍取决于上述模型、推导和区间计算实现；不宣称经过形式化 proof assistant 检查。

## 7. 谱穿越与数值结果的措辞

纯虚非零根满足

\[
 \operatorname{Re}[w\chi(i\omega)]=1,\qquad
 \tau_b=\frac{\operatorname{Im}[w\chi(i\omega)]}{\omega}>0.
\]

简单根处

\[
 \frac{ds}{d\tau_b}=-\frac{s}{\tau_b-w\chi'(s)}.
\]

这些方程可定位真实延迟反馈的 **Hopf 谱穿越候选**。即使横截穿越通过数值核验，没有非线性中心流形和第一 Lyapunov 系数，就不能宣布存在稳定极限环。有限网格的辐角绕数、有限起点的复数求根都是数值证据；解析高频排除并不会自动使未作区间控制的有限轮廓采样变成形式化全谱证书。

## 8. 与原始金融机制的关联及剩余距离

本构造闭合了一个有限而关键的机制问题：在同一有噪声首达/reset 过程上，用最简单的正线性 rate-to-boundary 反馈即可产生静态双稳态和鞍结；保留真实通量与不应期后又能出现可定位的谱失稳，并且存在足够慢反馈排除右半平面特征根。其与 rollover panic 的对应是“更高事件率提高违约/发放边界，缩短下一轮首达时间”，不是把一个 put value 本身等同于再生力。

仍未闭合：任意非线性网络耦合的全局解、深层网络训练的稳定可微性、真实瞬态控制器的全局 gap 保持、非线性振荡吸引子的证明、以及该机制相对 Transformer 的性能或算力优势。零频隐梯度在 fold 发散与真实瞬态谱失稳是两个不同风险，不能只看 `1-w Phi'(b*)` 来保证训练稳定。
