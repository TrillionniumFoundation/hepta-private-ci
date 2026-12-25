# 常系数、精确空间积分下的连续时间误差

日期：2026-12-18（America/New_York）。本文是理论推导，不运行科学面板，也不
改变已冻结的 streaming、causal 或 Torch 源码。

## 1. 相比已有结果补齐什么

[旧 cusp 独立审阅 §5](../../hcsn_moving_boundary_20261218/audit/renewal_cusp_review/REVIEW_ZH.md)
已有“统一 BV 正则性、精确核、固定正不应期”条件下的二阶误差传播命题。
[旧聚合审阅](../../hcsn_moving_boundary_20261218/audit/aggregate_renewal_review/REVIEW_ZH.md)
证明的是同一有限求积映射的代数等价；
[指数记忆审阅](../../hcsn_moving_boundary_20261218/audit/aggregate_renewal_review/EXPONENTIAL_MEMORY_REVIEW_ZH.md)
给出了两种有限映射间的扰动与梯度界。不能把这些已有论证当作尚未提出的新原理。

本文把正则性条件在一个严格子域内真正验证：固定常相对漂移、正初始/reset
距离、正扩散、固定正不应期、精确的无限半轴空间积分。利用已有
[常系数再生有限和](../affine_renewal/THEORY_ZH.md)给出可计算常数，并连接原始
逐步释放的语义；还补上固定不应期时物理参数灵敏度的连续极限误差。
“全局”仅指有限窗口内全部时间节点，不指所有物理参数或网络结构。

## 2. 连续过程和原离散更新对应

相对边界距离满足 dX=a dt+sigma dW，在零处吸收。初始点距离 x0>0，每次吸收
后等待固定 r>0，再于距离 xr>0 重新开始；sigma>0。相对漂移 a 为常数，例如
给定仿射边界下的 mu 减边界速度。对距离 xi>0，记首达密度

\[
f_\xi(t)=\frac{\xi}{\sigma\sqrt{2\pi}}t^{-3/2}
\exp\!\left[-\frac{(\xi+at)^2}{2\sigma^2t}\right],\qquad t>0,
\]

并令 t<=0 时为零。设 g=f_x0、f=f_xr。冷态连续更新过程的事件强度和计数为

\[
J(t)=g(t)+\int_0^{(t-r)_+}J(s)f(t-r-s)\,ds,
\qquad C(t)=\int_0^t J(s)\,ds.
\tag{1}
\]

固定 T=Nh、r=dh，N、d 为正整数。精化时 T、r 与物理参数保持不变。
取精确 killed kernel K_t(x,y)。强 Markov 性给出

\[
\int_0^\infty K_t(x,z) f_z(s)\,dz=f_x(t+s),\qquad t,s>0.
\tag{2}
\]

原 streaming 更新在第 n 段起点释放 h J[n-d]，随后推进一整段 h；第零段
另注入初始点质量。冷态 J0=0。用(2)展开各个释放 cohort，得到的恰好是

\[
J_n^h=g(nh)+h\sum_{k=1}^{n-d-1}J_k^h f((n-k-d)h),\qquad J_0^h=0.
\tag{3}
\]

空和为零。首个可能非零释放量 h J1 在第 d+1 段起点进入，首次影响 J[d+2]。
这与原程序相同；不把物理 r 改成 r+h，也不为释放额外添加半权重。
式(1)在 0 与 t-r 两端的被积函数分别因 J(0)=0 和 f(0)=0 而为零，因此(3)
的内点和正是复合梯形公式。此对应依赖精确空间半群；固定 Gauss 节点的矩阵
乘法一般不满足(2)，不能被静默替换成这里的证明对象。

## 3. 正则性与显式有限常数

正距离使 f_xi 在零处全阶平坦。写成

\[
f_\xi(t)=c_\xi t^{-3/2}e^{-A_\xi/t-Dt},\quad
A_\xi=\frac{\xi^2}{2\sigma^2},\quad D=\frac{a^2}{2\sigma^2},\quad
c_\xi=\frac{\xi e^{-a\xi/\sigma^2}}{\sigma\sqrt{2\pi}}.
\]

任意有限次时间或物理参数导数都是指数因子乘有限个幂函数，趋近零时指数
压过这些幂，故零延拓为 C-infinity。令

\[
H_p(A)=\left(\frac{p}{eA}\right)^p
=\sup_{t>0}t^{-p}e^{-A/t},\qquad p>0.
\]

利用 exp(-Dt)<=1，可取以下全正时间上的上界 B_q(xi)>=sup|f_xi^(q)|：

\[
B_0=c_\xi H_{3/2}(A_\xi),
\]
\[
B_1=c_\xi\left[A_\xi H_{7/2}+\frac32H_{5/2}+DH_{3/2}\right],
\]
\[
B_2=c_\xi\left[A_\xi^2H_{11/2}+5A_\xi H_{9/2}
+\left|\frac{15}{4}-2A_\xi D\right|H_{7/2}
+3DH_{5/2}+D^2H_{3/2}\right].
\tag{4}
\]

同一行的 H 参数均为 A_xi。系数来自
f'/f=A/t^2-3/(2t)-D 和
f''/f=A^2/t^4-5A/t^3+(15/4-2AD)/t^2+3D/t+D^2。
这些是保守的实数上界，不声称它们在极端参数下数值条件良好。

令 L=floor(T/r)。连续再生恒等式给出

\[
J(t)=\sum_{m=0}^{L}f_{x0+m\,xr}(t-mr),\qquad 0\le t\le T.
\tag{5}
\]

所有非正时长项为零；每个进入点 mr 全阶平坦，因此 J 在整个窗口上平滑。
定义 F_q=B_q(xr)，并可取

\[
M_q=\sum_{m=0}^{L}B_q(x0+m\,xr)\ge\sup_{0\le t\le T}|J^{(q)}(t)|,
\qquad q=0,1,2.
\tag{6}
\]

这验证了此前条件命题所需的正则性，常数不依赖 h。参数在 x0、xr、sigma
均远离零且大小有界的紧集内、a 有界、T 与 r 固定时，常数也可统一。

## 4. 固定不应期下的有限误差传播

A_h 作用于 (J1,...,JN)，不把固定的 J0 当成可变坐标：

\[
(A_h)_{nk}=h f((n-k-d)h)\,1_{n-k\ge d+1}.
\]

每次矩阵作用至少跨 d+1 个索引，因而 A_h^(L+1)=0。核非负。对
m=n-d>=1，一行的和等于

\[
h\sum_{j=1}^{m-1}f(jh)
=\operatorname{Trap}_{[0,mh]}f-\frac h2f(mh)
\le 1+\frac{Th^2}{12}F_2.
\tag{7}
\]

这里用了 integral f<=1 和复合梯形的二阶误差；被减去的末端项非负。
其余行和为零。设 q_h=||A_h||_infinity、
Lambda_h=sum(l=0..L) q_h^l，则

\[
\|(I-A_h)^{-1}\|_\infty\le\Lambda_h
\le(L+1)\exp\!\left(\frac{LTF_2h^2}{12}\right).
\tag{8}
\]

不需要假设 q_h<1。L 对精化固定，因此(8)给出与 h 无关的有限上界，
例如把 h 替换为允许的最大步长 h0。

令 j_n=J(nh)，定义有符号缺陷 tau_n 为(3)把精确 j 代入后的“求积减积分”。
对 G_n(s)=J(s)f(nh-r-s)，乘积求导给出

\[
\|\tau\|_\infty\le D_0h^2,\qquad
D_0=\frac T{12}(M_2F_0+2M_1F_1+M_0F_2).
\tag{9}
\]

误差 e=J_h-j 满足 e=A_h e+tau，所以

\[
\boxed{\max_{0\le n\le N}|J_n^h-J(nh)|\le\Lambda_h D_0h^2.}
\tag{10}
\]

对原程序的累计梯形计数 C_n^h=h(J0/2+sum(k=1..n-1)Jk+Jn/2)，计数
权重非负且总和 nh<=T，因此

\[
\boxed{\max_{0\le n\le N}|C_n^h-C(nh)|
\le T\Lambda_hD_0h^2+\frac T{12}M_2h^2.}
\tag{11}
\]

这已经是有明确条件和常数的全时间节点二阶上界；常数保守不影响定理，但
不应从保守上界的通过推断实际误差常数很小。

## 5. 强度的二阶只是保守上界

对于 n>d，被积函数 G_n(s) 的每一阶端点导数都为零：左端含零点全阶平坦
的 J，右端含零点全阶平坦的 f。对每个固定正整数 p，Euler–Maclaurin 的
全部端点修正因而消失，余项给出

\[
|\tau_n|\le c_p h^{2p}\int_0^{nh-r}|G_n^{(2p)}(s)|\,ds,
\qquad c_p=\frac{2\zeta(2p)}{(2\pi)^{2p}}.
\tag{12}
\]

该常数来自周期 Bernoulli 函数的傅里叶展开之绝对和。这里更高阶的 M_q、F_q
指相应导数的有限上界，(4)只是显式列出了 q<=2 的短式。每个固定 p 的导数界
有限，且可由 sum(l=0..2p) binom(2p,l) M_l F_(2p-l) 控制。用同一个有限
resolvent，纯时间强度误差因此对任意固定 p 都是 O(h^(2p))。这不提供关于
p 的统一常数，也不表示指数收敛、有限空间精度或浮点误差会无限改善。

计数积分的右端点通常没有这样的消失性。固定终点 T，选择 p>=2 后，原始
梯形计数的展开为

\[
C_N^h-C(T)=\frac{h^2}{12}J'(T)+O(h^4),
\tag{13}
\]

因为 J'(0)=0。若 J'(T)=0，领先项也消失。因此“二阶上界”不等于每条曲线
都恰好呈二阶，也不能用某两个网格间的比值作为普遍阶数。强度在细网格上
较早触及浮点精度，与(10)的保守界并不矛盾。

## 6. 固定 r 的物理灵敏度

取 theta 属于 {x0,xr,a,sigma}，固定 T、r、h、d。记
S_theta=partial_theta J，e_theta=partial_theta J_h-S_theta|grid；
A_theta=partial_theta A_h。对 e=A_h e+tau 求导，完整恒等式为

\[
e_\theta=(I-A_h)^{-1}\left[\tau_\theta+A_\theta e\right].
\tag{14}
\]

不能省掉 A_theta e。令 M_theta,q 控制 |partial_theta J^(q)|，F_theta,q
控制 |partial_theta f^(q)|。对求积缺陷的参数导数使用同一梯形界，有

\[
\|\tau_\theta\|_\infty\le D_\theta h^2,
\]
\[
D_\theta=\frac T{12}\left[
M_{\theta,2}F_0+2M_{\theta,1}F_1+M_{\theta,0}F_2
+M_2F_{\theta,0}+2M_1F_{\theta,1}+M_0F_{\theta,2}\right].
\tag{15}
\]

每行最多 N 个项，因此 ||A_theta||_infinity<=T F_theta,0，进而

\[
\boxed{\|e_\theta\|_\infty
\le\Lambda_h\left[D_\theta+TF_{\theta,0}\Lambda_hD_0\right]h^2.}
\tag{16}
\]

固定梯形权重对这些 theta 无参数导数，计数的灵敏度误差满足

\[
\boxed{\max_n|\partial_\theta C_n^h-\partial_\theta C(nh)|
\le T\|e_\theta\|_\infty+\frac T{12}M_{\theta,2}h^2.}
\tag{17}
\]

这些常数不是额外未经核实的正则性假设。对每个正距离核，直接有

\[
\partial_\xi f_\xi=f_\xi\left[\frac1\xi-
\frac{\xi+at}{\sigma^2t}\right],\qquad
\partial_a f_\xi=-f_\xi\frac{\xi+at}{\sigma^2},
\]
\[
\partial_\sigma f_\xi=f_\xi\left[-\frac1\sigma+
\frac{(\xi+at)^2}{\sigma^3t}\right].
\tag{18}
\]

再作最多两次时间导数，展开为 exp(-A/t-Dt) 乘有限个 t^(-p) 项，p 均为
正数。逐项取系数绝对值并乘 H_p(A)，即可得到显式有限的混合导数界。
J 的混合导数由(5)相加：x0 的距离链系数为 1，xr 的系数为 m，a 和 sigma
直接对每个核求导。reset 核对 x0 的导数为零。于是(15)–(17)在相同正性
紧域上有不依赖 h 的常数。

参数导数也在时间零点全阶平坦；把(12)用于 tau_theta，并在(14)中使用
强度的同阶界，还得到任意固定有限偶数阶的纯时间强度灵敏度上界。
但本文不把 r 纳入 theta：连续模型的实数 r 导数虽然已由闭式有限和给出，
原离散程序的整数 delay 是固定结构。对 delay 取整、改变整数或把一条
精化序列的相邻点当作同一离散函数的 r 差分，都不满足(14)的前提。

## 7. 这项证明仍未覆盖的工程与数学问题

- 这是常系数、无限半轴精确空间积分的结果。固定 M 的 Gauss 积分、有限 cutoff、
  局部质量门和浮点运算有额外误差；越来越小的 h 还要求解析越来越窄的核。
  不能把标量 Volterra 的界直接贴到现有有限 M 的 GPU 运行上。
- 证明只覆盖 J、累计计数和列明的物理灵敏度。密度的 reset 贡献含年龄趋零
  时 K_t(xr,xr) 约为 t^(-1/2) 的奇核，不能复制本证明的统一二阶导数界。
  因此没有得到终态密度的同阶误差或逐步 active+refractory=1 的精确恒等式。
- 自适应或反馈边界通常使相对漂移不再为常数；边界权重的扰动即使在某条
  仿射基准路径上，也可能产生非仿射方向。一般网络权重、公共噪声联合过程、
  宏折点核和反馈误差稳定性仍需各自证明。
- 同一冷态有限序列的无损分块保留(3)，所以分块不另改这里的时间误差。
  任意给定 warm density/history 的连续初始化误差未在本文估计。
- 固定 r>0 是(8)的条件。若 d 固定而 h 趋零，则 r=dh 也趋零、L 不再固定，
  不能直接引用这里的统一常数。

## 8. 后续资格应验证的对象

可另冻结一个只执行(3)的标量时间求积实现，与已有闭式(5)及其积分比较，
保留全部网格节点、J、计数、显式上界和物理灵敏度的正负差分值。该实现
用于隔离纯时间误差，不替代也不重跑现有空间求积资格。

网格加密的单调性或实测阶数不作为从结果反推的门槛；尤其应保留粗网格的
非单调情况和细网格浮点误差底。任何新执行应先冻结源、参数和容差。本文
本身只有证明，没有任何新增实验结果、训练速度或全网优势声明。
