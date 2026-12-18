# 确定性移动边界的 C¹ 首达风险通道

## 结论与适用范围

对**固定的、确定性的连续折线边界** b，有限期限 T>0、常数扩散 sigma>0 和严格正贴现 q>0，令

\[
k=F_x(0+,T)/G_{q,x}(0+,T),\qquad
P(x)=[F(x,T)-kG_q(x,T)]/(1-k)\quad (x>0),
\]

并在 x<=0 延拓为 1。下述解析证明给出：0<k<1；P 为 C¹，P(0)=1、P'(0)=0；对 x>0 有 0<P(x)<1，P 单调递减且趋向零。

**全局界和单调性不只来自 value matching / smooth pasting。证明还需要 killed Brownian kernel 的 TP2 性质，本文对折线边界逐段证明。** 该结论属于精确随机模型；当前浮点 F/G 实现尚未自动构成经过验证的 k/P 通道，也没有完成同一金融合约下的移动 equity/debt 双通道自由边界问题。不主张此推导是文献首创。

## 1. 入口斜率与归一化系数

平移 b(0)=0，令

\[
X_t^x=x+\int_0^t a(s)ds+\sigma W_t,
\quad a(s)=\mu-b'(s),\quad
\tau_x=\inf\{t\ge0:X_t^x\le0\}.
\]

a 有界、分段常数。对 x 求导时**整条边界路径保持固定**。记

\[
S_t(x)=\Pr(\tau_x>t),\quad F=1-S_T,
\quad G_q=\mathbb E[e^{-q\tau_x}\mathbf1_{\{\tau_x\le T\}}].
\]

对 t>0，有限严格正的入口斜率为 A_t=partial_x S_t(0+)。第一个常漂移片段的显式核满足

\[
\partial_x k_a(h;0,y)
=\frac{2y}{\sigma^2h}
\frac{e^{-(y-ah)^2/(2\sigma^2h)}}{\sqrt{2\pi\sigma^2h}}>0. \tag{1}
\]

与后续正核及生存函数复合，即得 A_t>0 及相应右导数的存在、连续性。对小 t，第一个常漂移片段还给出 A_t=O(t^{-1/2}+1)。

Stieltjes 积分分部给出精确恒等式

\[
D_q(x):=1-G_q(x,T)
=e^{-qT}S_T(x)+q\int_0^T e^{-qt}S_t(x)dt. \tag{2}
\]

令

\[
B_q=D_q'(0+)
=e^{-qT}A_T+q\int_0^T e^{-qt}A_tdt. \tag{3}
\]

极限和积分交换有可积支配：取 M=max(0,sup a)，同一 Brownian 增量耦合给 S_t(x)<=S_t^M(x)，而常漂移公式给

\[
S_t^M(x)/x\le\sqrt{2/\pi}/(\sigma\sqrt t)+2M/\sigma^2.
\]

生存事件随期限缩小而增加，因此 A_t>=A_T；当 t<T，入口核严格正且后续有正的吸收概率，故实际上 A_t>A_T。因此

\[
B_q-A_T=q\int_0^T e^{-qt}(A_t-A_T)dt>0,
\quad k=A_T/B_q\in(0,1). \tag{4}
\]

## 2. 分段 killed kernel 的 TP2

常漂移片段的 killed density 为

\[
k_a(h;x,y)=\frac{e^{-(y-x-ah)^2/(2c)}}{\sqrt{2\pi c}}
(1-e^{-2xy/c}),\quad c=\sigma^2h.
\]

对 x,y>0，除去分别只依赖 x 或 y 的正乘子，核等价于 sinh(xy/c)。令 z=xy/c，则

\[
\partial_x\partial_y\log k_a
=\frac1c[\coth z-z\operatorname{csch}^2z]>0. \tag{5}
\]

因为 sinh(z)cosh(z)-z 在零点为零，导数为 2sinh²(z)>0。这证明每段核 TP2：x1<x2、y1<y2 时，其相应 2×2 行列式非负。

核复合保留 TP2。若 K(x,z)=int K1(x,y)K2(y,z)dy，则连续 Cauchy–Binet 恒等式为

\[
\det[K(x_i,z_j)]
=\int_{0<y_1<y_2}
\det[K_1(x_i,y_j)]\det[K_2(y_i,z_j)]dy_1dy_2\ge0. \tag{6}
\]

任意 0<t<=T 的核 K_{0,t} 都由有限段复合而成。t 落在片段内部时，在 t 切开该段即可；这是精确 semigroup 关系，不含时间离散近似。因此 K_{0,t} 为 TP2。

## 3. 生存比单调性

给定 t 时未停止的终点条件密度为

\[
p_x(y)=K_{0,t}(x,y)/S_t(x).
\]

TP2 表明 x2>x1 时 p_x2/p_x1 随 y 增加。因此任意有界递增函数 h 在该条件密度下的期望随 x 增加。其直接证明是：把密度比记为 L，期望差符号由 Cov(h,L) 决定，其双重积分被积项为 (h(y)-h(z))(L(y)-L(z))>=0。

取 h_t(y)=Pr_{t,y}(tau>T)。同一未来增量耦合给 h_t 随 y 增加。由 Markov 性，

\[
\frac{S_T(x)}{S_t(x)}
=\mathbb E[h_t(X_t)\mid\tau_x>t]
\]

随 x 增加。等价地，**S_t/S_T 随 x 减少**。

据 (2)，

\[
R_q(x):=D_q(x)/S_T(x)
=e^{-qT}+q\int_0^T e^{-qt}\frac{S_t(x)}{S_T(x)}dt \tag{7}
\]

也随 x 减少，并且

\[
R_q(0+)=B_q/A_T=1/k,\qquad R_q(\infty)=1. \tag{8}
\]

## 4. 全局值域与单调性

关键分解为

\[
1-P(x)=\frac{S_T(x)-kD_q(x)}{1-k}
=\frac{S_T(x)[1-kR_q(x)]}{1-k}. \tag{9}
\]

S_T 是非负递增函数。R_q 递减且不超过 1/k，所以 1-kR_q 也是非负递增函数。两者的乘积递增，故 **P 单调递减且 P<=1**。

用导数表达即

\[
-(1-k)P'(x)=S_T'(x)[1-kR_q(x)]-kS_T(x)R_q'(x)\ge0. \tag{10}
\]

另一方面，0<=G<=F 和 0<k<1 给

\[
P=F+\frac{k}{1-k}(F-G)\ge F\ge0. \tag{11}
\]

有限期限、非退化 Brownian 噪声及有限边界保证有限 x>0 时 F>0；严格 TP2 与未来生存函数的严格增加给 P<1。x 趋向无穷时 F/G 均趋零，故 P 趋零。

这里没有把概率总误差或任何有限网格近似当作上述全局论证。

## 5. C¹ 拼接

F(0+)=G(0+)=1，所以 P(0+)=1；由 (3)–(4)，

\[
P'(0+)=\frac{-A_T+kB_q}{1-k}=0. \tag{12}
\]

第一个正长度片段的显式核和 Gaussian 支配给出一阶导数连续延伸到零点。因此在 x<=0 定义为常数 1 后，P 是 C¹。未声称它必然 C²。

## 6. q=0 与数值边界

q=0 时 G=F、k=1，原式成为 0/0，不可直接使用。可以另行实现 q 趋零的连续极限：令

\[
L(x)=E[\tau_x\mathbf1_{\{\tau_x\le T\}}]
=\int_0^T S_t(x)dt-TS_T(x),
\quad C=\int_0^T(A_t-A_T)dt>0.
\]

q 的一阶展开给

\[
P_q(x)\longrightarrow F(x,T)+(A_T/C)L(x). \tag{13}
\]

当前 MovingBoundary 默认 discount=0；不能把该默认输出直接代入原 k/P 公式。

数值实现必须另外解决：

- 停止分支在 x=0 的 autograd 梯度为零，不是 F_x(0+) / G_x(0+)；应显式实现入口导数。
- 可用 (1) 的正入口密度传播求 A_t，用 (3) 的正时间积分求 B_q，避免 first-hit 初始负导数与后续正通量相消。首区间用 t=u² 去除 t^{-1/2} 的可积奇点。
- q 小时 1-k 很小，会放大 F/G/k 的浮点误差；需明示条件及稳定极限，不能静默 clip。
- 本证明在整个半轴积分。固定上界 U 的截断会使未来的截断生存函数未必随初始状态增加，所以不能把精确 TP2/Markov 结论直接当作有限网格输出的全域保证。
- 已有正式资格实验测试 F/S/G 和一个标量化梯度，尚未实现或验证这里的 k/P 通道。

## 7. 不受本证明覆盖的推广

1. 由同一噪声驱动的随机反馈边界需要联合 Markov 核；把某条已实现边界路径冻结代入并不等价。
2. 若边界随被求导的 x 改变，总导数还有 P_b db/dx。本证明是对每条固定路径的 margin 偏导和单调性。
3. 自由选择 k 得到合法 C¹ 首达风险通道，不自动得到某个可行债务合同。要识别为 debt-loss Put，仍须证明合同系数比等于 k、coupon/recovery 参数可行，并与 equity Call 共享同一自洽自由边界。
4. 已知 b 的首达分析没有求解最优 b。内生边界、equity PDE、价值/导数匹配、网络 reset 和 recurrent dynamics 仍需各自方程和验证。
5. 此处不主张文献首创，结论来源认定为本轮的解析推导与代码之外的数学证明。

## 附：仅有局部匹配不足的抽象反例

该例说明 Brownian-kernel 结构不可省略；**不是上述确定性 Brownian 边界定理的反例**。

令 u(x)=1-e^{-2x}，v(x)=.1(1-e^{-9.1x})+.9(1-e^{-.1x})。Jensen 不等式给 v<=1-e^{-x}<=u。取 q=log2、T=2，让 tau_x 在 0、1、无穷上的概率分别为 1-u、u-v、v。这些为合法概率，并可用两个有序随机阈值的共同分位数耦合使 tau_x 随 x 增加。

此时 F=1-v，G=1-u/2-v/2；u'(0)=2、v'(0)=1 给 k=2/3。因此 P=1+u-2v，P'(0)=0，但 P''(0)=629/50>0。小的正 x 下 P>1 且增加；在 x<=0 延拓为 1 后仍为 C¹。

这个族对 x>0 给予 tau=0 正概率，因此不是从正距离开始的连续 Brownian 首达 law。它只表明局部 C¹ 归一化本身不含全局值域和单调性；上述 TP2 生存比论证才完成那一步。
