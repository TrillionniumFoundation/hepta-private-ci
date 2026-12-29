# KR 强响应补充：完整首达记录的 TV 可微性、FIFO 释放卷积与八单元反馈参数导数

状态：独立纯数学候选，供完整静态审查；0 模型、0 数值资格、0 ROG、0 Git ref 修改。此前 continuous_feedback_existence_20261225 的四个文件保持原字。本稿不追改其定理 B 的历史状态，而在明确的有限参数族下补上足以使用它的 KR 引理。

母稿 THEORY_ZH.md blob 为 18956016a432ce21dcd827dd39d897936556fa62，SHA256 为 1ab11d34872029d97f1f647271016341e22d88ac48cafeaddbe9906f8145a5e3；配套 manifest 为 97497da58de093454f6246d684d1b6bbf1c3b49305f47b29ffa7fcd9ce53bee9。母稿给出的前向存在、质量守恒、统一 flux/release 上界及反馈收缩在本稿中作为已完整写出的上游证明，而不是重新运行的数值事实。

## 1. 结论与准确的函数空间

沿用固定 \(D,L,\tau,\kappa,s>0\)、\(\ell,\mu,r\) 和正 reset margin。扩散系数、区间长度、物理 reset、等待时间与切换时刻均不随参数改变。

令 \(\theta\) 属于有限维开集 \(\Theta\subset\mathbb R^p\)。局部紧参数邻域中要求：

1. 初始 \(b_0^\theta\) 为 \(C^1\)。初始 active/age/escape 是概率 law，关于 \(\theta\) 在
   \(X=L^1(0,L)\oplus L^1(0,\tau)\oplus\mathbb R\)
   中为 \(C^1\)，且其前向 \(W^{1,\infty}_0\) active 范数、\(L^\infty\) age 范数有共同有限上界。
2. 反馈网络在有限可见观测、boundary、参数和输入坐标上为 \(C^1\)，其导数在所用紧域上连续且统一有界。测试场除满足母稿前向条件外，\(b\mapsto f_\alpha(\cdot,b),q_\alpha(\cdot,b),h_\alpha(b)\) 必须按相应 \(L^\infty\) 函数范数为 \(C^1\)，导数局部一致连续；例如在闭空间区间与紧 boundary 域上联合 \(C^1\) 即足够。固定的有界 age 测试场不依赖 \(b\) 时自动满足此参数条件。仅有点态可微或有界 Lipschitz，不能被追认为这一更强条件。
3. 参数化输入映射 \(\theta\mapsto x^\theta\) 在 \(L^\infty([0,T])\) 中为 \(C^1\)，每条输入仍符合前向有界/固定切换合同。参数不改变切换时刻。
4. 所有参数邻域均保留共同正 reset margin。由母稿前向递推得到共同有限的 \(I_*\) 与 active 梯度界。

母稿固定基加 softmax 的有限 encoder 满足第 1 项，而且初始参数映射甚至在更强范数中可微。本稿不要求以后每段 age 的参数导数属于 \(L^\infty\)；需要的是实际 age 密度统一有界，而其参数导数在 \(L^1\) 中强存在。这个区别在 §7 中单独证明。

**补充定理 K。** 上述 profile 的八单元闭环解映射局部为
\[
\theta\longmapsto b^\theta\in W^{1,\infty}([0,T];\mathbb R^8),
\]
\[
\theta\longmapsto
(u^\theta,\rho^\theta,E^\theta)\in C([0,T];X^8),
\qquad
\theta\longmapsto(F_0^\theta,F_L^\theta)\in L^1([0,T];\mathbb R^{16})
\tag{K1}
\]
的 \(C^1\) 映射。导数满足母稿的完整弱切向及 FIFO 历史传递。这里 \(C^1\) 包括强差商和导数的算子范数连续性，不是仅给一个形式线性方程。

本定理不声称：所有 \(L^1\) release 与任意移动点源组成的无限维乘积空间上无条件 \(C^1\)；flux 导数在 \(L^\infty\) 中存在；实际 boundary 必为 \(C^2\)；粒子路径首达时刻逐条可微；或已有 400 网格反向算子已收敛到此导数。

以下使用 signed-measure 总变差范数
\[
\|\gamma\|_{\mathcal M}=\sup_{\|f\|_\infty\le1}\left|\int f\,d\gamma\right|.
\]
对概率差，它等于母稿 \(d_{\rm TV}\) 的两倍。所有后续导数范数都按此约定，避免误差一个 2。

## 2. 共同的完整记录空间与绝对连续性

在固定区间 \([s,t]\)、\(h=t-s>0\) 上，给定确定性的时间漂移 \(\nu\in L^\infty\)。过程
\[
Y_q=z+\int_s^q\nu(a)\,da+\sqrt{2D}(W_q-W_s)
\]
于首次碰到 \(0,L\) 时吸收，首达时刻记 \(H\)。

记录 \(Q^\nu_{s,t}(z)\) 的空间为
\[
\mathcal R_{s,t}=
(\{\mathsf A\}\times(0,L))
\sqcup(\{\mathsf L,\mathsf R\}\times(s,t]).
\tag{K2}
\]
alive 分量保存 \(Y_t\)；否则保存首达时间和左右侧别。其总质量恰为一。不把完整自由路径作为不同起点可比较的 TV 对象。

共同支配测度是 alive 的 Lebesgue 空间测度加两份时间 Lebesgue 测度。零漂移时，alive 密度是区间 Dirichlet 热核；两端首达密度是该热核的端点通量。内部起点下，短时间端点导数含 off-diagonal Gaussian 因子，因此无时刻零的原子。图像核的 Green/停止恒等式识别这些通量，亦排除时刻 \(t\) 的原子。

对任意有界确定性 \(\nu\)，自由路径 law 与零漂移 law 在有限时域互相绝对连续。推送到 (K2) 保留绝对连续性。因此
\[
Q^\nu_{s,t}(z)\ll m_{s,t}\qquad(z\in(0,L)).
\tag{K3}
\]
以后若某个差商在 \(\mathcal M\) 中收敛，其极限仍绝对连续，因为具有共同支配测度的有限测度集合在总变差范数下闭合。故 TV 强导数确实给出两端首达时间**密度**的 \(L^1\) 导数，不只是左右总吸收概率的导数。

## 3. 漂移的 Fréchet 导数：先在路径 law 上完成

固定起点。对方向 \(k\in L^\infty(s,t)\)，在基准漂移 \(\nu\) 下定义
\[
M_k=\frac1{\sqrt{2D}}\int_s^t k(q)\,dW_q^\nu,\qquad
a_{k,l}=\frac1{2D}\int_s^t k(q)l(q)\,dq.
\]
改变漂移为 \(\nu+k\) 的 Radon–Nikodym 密度为
\[
Z_k=\exp(M_k-\tfrac12a_{k,k}).
\tag{K4}
\]
确定性有界方向满足 Novikov 条件。标准 Cameron–Martin/Girsanov 原式出处见 [R1]；下面的强导数和界直接对 (K4) 推导。

对任意有界记录测试函数 \(f\)，
\[
D_\nu Q^\nu(z)[k](f)=E_\nu[f(\Xi)M_k],
\tag{K5}
\]
\[
D_\nu^2Q^\nu(z)[k,l](f)
=E_\nu[f(\Xi)(M_kM_l-a_{k,l})].
\tag{K6}
\]
记录映射在共同坐标路径空间上固定，不能在微分时再偷偷改变 \(f\)。两个方向的 Gaussian 矩与 Cauchy–Schwarz 给
\[
\|D_\nu Q^\nu(z)[k]\|_{\mathcal M}
\le\sqrt{\frac h{2D}}\|k\|_\infty,
\qquad
\|D_\nu^2Q^\nu(z)[k,l]\|_{\mathcal M}
\le\frac hD\|k\|_\infty\|l\|_\infty.
\tag{K7}
\]
这些界对内部或靠近端点的固定起点均一致。

在 \(\nu+\alpha k\) 下，相应中心化 score 仍是方差 \(a_{k,k}\) 的 Gaussian。沿 \(\alpha\in[0,1]\) 积分二阶式得到
\[
\|Q^{\nu+k}(z)-Q^\nu(z)-D_\nu Q^\nu(z)[k]\|_{\mathcal M}
\le\frac h{2D}\|k\|_\infty^2.
\tag{K8}
\]
Gaussian 指数矩还允许在 \(L^1\) 中逐项微分；(K6) 及同一界沿线段积分给 \(D_\nu Q\) 对 \(\nu\) 的局部算子范数连续性。因而这是 \(L^\infty\) 漂移到完整记录测度的 Fréchet \(C^1\)，不是只对一个光滑 payoff 的方向导数。

可以把 (K5) 中的 score 用条件期望改写为截止首达时刻的 score；记录既已吸收，后续独立 Brownian 增量的条件期望为零。使用完整固定时域的 Gaussian score 是解析证明的方便，不是让推理控制读取首达后的未来。

本节固定 \(D\)。改变扩散系数不能使用这个漂移 score 代替。

## 4. 内部起点的真 TV 可微性：局部 cutoff 证明

### 4.1 先写一个可直接核对的积分恒等式

固定 \(\|\nu\|_\infty\le N\)、\(z\in[d,L-d]\)，取 \(d\le L/4\)，并先要求
\[
Nh\le d/4.
\tag{K9}
\]
对任意 \(\|f\|_\infty\le1\)，令
\(U(a,y)=Q^\nu_{a,t}(y)(f)\)，其中记录时间仍使用同一个绝对时间坐标。
它满足内部 backward 方程
\[
U_a+D U_{yy}+\nu(a)U_y=0,\qquad |U|\le1.
\tag{K10}
\]

这里不预设 \(U\) 已有空间导数。其弱方程可由 Markov 性和停止 Itô 得到；一种完整的正则化路径是先取光滑相容的 terminal/boundary 数据与平滑漂移，减去光滑边值延拓后用 Dirichlet 热核 Volterra 构造。接着固定光滑数据，将有界漂移在 \(L^2\) 中平滑逼近：Girsanov/Pinsker 使对应完整路径 law 的误差趋零。最后将 bounded record 测试在共同测度 \(m_{s,t}\) 下作有界光滑逼近，由 (K3) 和支配收敛传到每个内部起点与中间时刻。以下积分式可按这一顺序从光滑情形传到所有 bounded record 测试，未调用 \(\nu'\)。

取一个 \(C^2\) cutoff：
\[
\chi=1\text{ on }[d/2,L-d/2],\quad
\chi=0\text{ outside }(d/4,L-d/4),\quad 0\le\chi\le1,
\]
\[
\|\chi'\|_\infty\le 8/d,\qquad
\|\chi''\|_\infty\le96/d^2.
\tag{K11}
\]
例如用 \(10x^3-15x^4+6x^5\) 在两个宽度 \(d/4\) 的不交端带拼接；其一、二阶导数分别不超过 2、6。该辅助 cutoff 不改变原物理边界，并且固定于一整个起点邻域，不能随每个差商点另选不一致的 \(\chi\)。

设 \(w=\chi U\)。分布乘积法则给
\[
w_a+Dw_{yy}+\nu w_y
=2D\partial_y(\chi'U)+(\nu\chi'-D\chi'')U.
\tag{K12}
\]
令
\[
c=\frac{d^2}{512D},\qquad \eta=\min(h/2,c),\qquad
G_{a,b}(x,y)=G_D(b-a,y-x-\int_a^b\nu).
\]
全线 Gaussian 传播与一次空间分部积分给，当 \(\chi(x)=1\) 时
\[
\begin{aligned}
U(s,x)={}&\int G_{s,s+\eta}(x,y)\chi(y)U(s+\eta,y)\,dy\\
&+\int_s^{s+\eta}\!\!\int
\big[2D\,\partial_yG_{s,a}(x,y)\chi'(y)
+(D\chi''(y)-\nu(a)\chi'(y))G_{s,a}(x,y)\big]U(a,y)\,dy\,da.
\end{aligned}
\tag{K13}
\]
右侧没有 \(U_y\)，这是关键。积分号前的正负号来自 backward Duhamel 的减号以及 \(\partial_y(\chi'U)\) 的分部积分；\(\chi\) 紧支撑内部，所以没有空间端点项。

### 4.2 对所有有界测试统一的空间一、二阶界

对 \(|x-z|\le d/8\)，\(\chi'\)、\(\chi''\) 的支撑距 \(x\) 至少 \(3d/8\)；又由 (K9)
\(|\int_s^a\nu|\le N\eta\le d/8\)，故可保守使用
\[
|y-x-\int_s^a\nu|\ge d/8
\]
作为 cutoff 项的离对角间隔。

定义
\[
g_0=\sqrt2,\quad g_1=2/\sqrt\pi,\quad
g_2=3\sqrt2/2,\quad g_3=7/\sqrt\pi .
\]
直接微分 Gaussian 并把指数一分为二，得对 \(j=0,1,2,3\)
\[
\int_{|w|\ge a}|\partial_w^jG_D(q,w)|\,dw
\le g_j(Dq)^{-j/2}e^{-a^2/(8Dq)}.
\tag{K14}
\]
例如无量纲多项式分别为
\(1,-u/2,u^2/4-1/2,-u^3/8+3u/4\)；
积分 \(|P_j(u)|e^{-u^2/8}/(2\sqrt\pi)\) 的保守上界给上述常数。这里使用多项式绝对值的上界，不假定其符号固定。

因为 \(\eta\le c\)，对于本节需要的 \(0\le\alpha\le3/2\)
\[
\int_0^\eta q^{-\alpha}e^{-c/q}dq
=c^{1-\alpha}\int_{c/\eta}^\infty v^{\alpha-2}e^{-v}dv
\le c^{1-\alpha}.
\tag{K15}
\]
所以 (K13) 可以在 \(x\) 上微分两次，所有积分对 \(\|f\|_\infty\le1\) 统一绝对收敛。一个明确的上界为
\[
|\partial_xU(s,x)|\le B_1(h),\qquad
|\partial_{xx}U(s,x)|\le B_2(h),
\tag{K16}
\]
其中
\[
B_1(h)=g_1(D\eta)^{-1/2}
+\frac{16g_2}{d}
+\frac{96g_1}{\sqrt{512}\,d}
+\frac{8g_1N}{\sqrt{512}\,D},
\]
\[
B_2(h)=g_2(D\eta)^{-1}
+\frac{16\sqrt{512}\,g_3+96g_2}{d^2}
+\frac{8g_2N}{Dd}.
\tag{K17}
\]
特别地 \(B_1(h)=O(h^{-1/2}+1)\)、\(B_2(h)=O(h^{-1}+1)\)，常数仅依 \(D,d,N\)。可用
\((D\eta)^{-1/2}\le\sqrt2/\sqrt{Dh}+\sqrt{512}/d\)
和
\((D\eta)^{-1}\le2/(Dh)+512/d^2\)
使所有常数完全显式。

### 4.3 从统一 Taylor 余项得到测度强导数

对每个有界 \(f\)，(K13) 已产生标量导数；(K16) 给
\[
\left|
\frac{Q^\nu(z+\delta)(f)-Q^\nu(z)(f)}{\delta}
-\partial_zQ^\nu(z)(f)
\right|
\le\tfrac12B_2(h)|\delta|.
\tag{K18}
\]
右边不依赖 \(f\)。因此差商在 \(\mathcal M\) 范数中为 Cauchy，极限是有限的可数可加 signed measure。不是先在 \(L^\infty\) 的巨大对偶中定义一个可能仅有限可加的泛函就称它为概率导数。

同一估计还给 \(D_zQ\) 对 \(z\) 的局部 Lipschitz 连续性。由 (K3) 和总变差闭合性，\(D_zQ\) 的 alive、左/右首达分量均为共同 Lebesgue 测度下的 \(L^1\) 密度。总质量导数为零，因为 \(Q^\nu(z)(1)=1\)。

至此已经证明内部起点的真 TV-\(C^1\)。此后才可以使用母稿 reflection 界锐化其范数：取起点差商，并在需要时把共同 margin 从 \(d\) 暂减为 \(d-|\delta|\)；(K9) 保留严格几何余量。得到
\[
\boxed{
\|D_zQ^\nu_{s,t}(z)\|_{\mathcal M}
\le \frac2d+\frac1{\sqrt{\pi D(t-s)}}=:L_z(t-s).
}
\tag{K19}
\]
这不是用 Lipschitz 代替可微性，而是可微性已经由 (K13)–(K18) 证明后的范数上界。

## 5. 两种参数一起变化时的混合余项

分别可微还不够；必须核实导数对另一变量也连续。下面给一个不用先构造混合 PDE 导数的办法。

记 \(L_\nu(h)=\sqrt{h/(2D)}\)。在共同内部邻域与共同漂移上界中，对足够小的实数 \(a>0\)，空间有限差分和 (K18) 给
\[
\|D_zQ^\nu(z)-D_zQ^{\widetilde\nu}(z)\|_{\mathcal M}
\le \frac{2L_\nu(h)\|\nu-\widetilde\nu\|_\infty}{a}
+B_2(h)a.
\tag{K20}
\]
先令 \(a\) 与 \(\|\nu-\widetilde\nu\|_\infty^{1/2}\) 同阶，再取极限，得到 \(D_zQ\) 对漂移的连续性。这里仅需要相应 neighborhood 内统一的 \(B_2\)。

反过来，对任意 \(\|k\|_\infty\le1\)，把 \(D_\nu Q[k]\) 用漂移有限差分逼近。由 (K8) 和统一空间一阶界，
\[
\|D_\nu Q^\nu(z)-D_\nu Q^\nu(\widetilde z)\|_{\rm op}
\le\frac{2B_1(h)|z-\widetilde z|}{a}+\frac hD a.
\tag{K21}
\]
共同漂移上界应提前略扩大，以包含 \(\nu+ak\)，不能在用完估计后忽略这个邻域。取 \(a\) 随 \(|z-\widetilde z|^{1/2}\) 缩小即得连续性。

(K6) 给漂移导数对自身的连续性，(K16) 给空间导数对自身的连续性。结合 (K20)–(K21)，
\[
(\nu,z)\longmapsto Q^\nu_{s,t}(z)
\quad\text{在 }L^\infty(s,t)\times(d,L-d)\text{ 的局部域中为 }C^1.
\tag{K22}
\]
端点 \(z=d,L-d\) 的同一结论通过更小共同 margin 的开邻域解释。沿两变量的线段积分连续的偏导，即得联合 Fréchet 余项；不遗漏 drift/reset 同时改变的交叉余项。

对 \(t-s\ge\varepsilon>0\)，以上模量与界在所有子区间上一致。对 \(t-s\downarrow0\)，不使用不够可积的 \(B_2\) 直接做整段积分，而使用已经证明的 \(C^1\) 与可积的一阶界 (K19)。这是下一节的关键分割。

## 6. 移动 reset 卷积：完整 record 与逐时 active 必须分开

在局部段 \([0,h]\)、\(h\le\tau\) 上，令
\(z(s)\in[d,L-d]\)、\(0\le I(s)\le M\)。
先固定 \(I\)。源在终时 \(t\) 的记录混合为
\[
\mathcal S_t(\nu,z)
=\int_0^t I(s)Q^\nu_{s,t}(z(s))\,ds.
\tag{K23}
\]
所有首达时间均用绝对时间坐标嵌入共同记录空间。对漂移方向 \(k\) 和源位置方向 \(\zeta\)，候选导数为
\[
D\mathcal S_t[k,\zeta]
=\int_0^t I(s)\left\{
D_\nu Q^\nu_{s,t}(z(s))[k|_{[s,t]}]
+D_zQ^\nu_{s,t}(z(s))\zeta(s)
\right\}ds.
\tag{K24}
\]

### 6.1 可积支配与统一终时误差

由 (K7)、(K19)，
\[
\sup_{t\le h}\|D_z\mathcal S_t[\zeta]\|_{\mathcal M}
\le M\left(\frac{2h}{d}+\frac{2\sqrt h}{\sqrt{\pi D}}\right)
\|\zeta\|_\infty,
\tag{K25}
\]
而 drift 部分至多
\(M h\sqrt{h/(2D)}\|k\|_\infty\)；若连同初始 active 并使用本段总尝试质量不超过一，可锐化为
\(\sqrt{h/(2D)}\|k\|_\infty\)。

为证 (K24) 是强 Fréchet 导数，把每个积分分成 \(q=t-s<\delta\) 和 \(q\ge\delta\)。

在短段，对差商、线性项与其差都用同一个一阶界支配；(K19) 的积分为
\[
M\int_0^\delta L_z(q)dq
=M\left(\frac{2\delta}{d}+\frac{2\sqrt\delta}{\sqrt{\pi D}}\right)
\longrightarrow0.
\tag{K26}
\]
漂移对应积分为 \(O(M\delta^{3/2})\)。在长段，(K22) 的联合余项对起点、子区间和有界方向一致为 \(o(\|k\|_\infty+\|\zeta\|_\infty)\)。
先让参数增量趋零，再令 \(\delta\downarrow0\)，得到对所有 \(t\le h\) 的统一强差商。相同分割证明导数的算子范数连续性。

### 6.2 不能从终时 alive 位置“投影”出中间 alive 位置

\(Q_{0,h}\) 的 exit-time 分量可以截断到 \([0,t]\)，但终时 alive 位置 \(Y_h\) 并不能确定 \(Y_t\)。所以不能用一个终时 record 的可微性就宣称全部 active 时间轨迹可微。

本证明为**每个** \(t\) 使用 (K23) 的 \(Q_{s,t}\)，再由 (K26) 的统一界取 \(\sup_{t\le h}\)。将该时刻的左达记录推送到 age \(t-H\)、右达记录推送到 escape，是同一时刻的合法线性映射。初始 active 使用同样的 \(Q_{0,t}\)，尚未释放的旧 age 按确定性平移。它们的算子范数均不超过一。

所有实际 forward carry 路径属于 \(C([0,h];X)\)，由母稿的 active 强连续、age \(L^1\) 平移和 escape 积分已证。统一时间范数下的差商极限仍属于这个闭空间。因此这里得到的确实是 \(C([0,h];X)\) 强导数。

### 6.3 首达时间密度的 \(L^1\) 强导数

对本段全部首达密度，只需取终时 \(h\) 的 exit-time 部分：
\[
\mathcal H_{0/L}
=\int u_0(y)\,[Q^\nu_{0,h}(y)]_{0/L}\,dy
+\int_0^h I(s)[Q^\nu_{s,h}(z(s))]_{0/L}\,ds.
\tag{K27}
\]
初始 active 的 drift 导数有 (K7) 对起点的统一界；不要求其全部初始质量离端点有共同正距离。源位置部分由 (K25) 控制。

(K27) 的差商在总变差中强收敛。每个差商的首达分量都对时间 Lebesgue 测度绝对连续，所以极限亦如此。总变差范数就是这些 signed densities 的 \(L^1(0,h)\) 范数。这填补母稿 KR 对“端点时间密度差商”的要求，不把仅有的端点总概率导数冒充密度导数。

没有从这一论证得到点态或 \(L^\infty\) 的 flux 导数。下一段 FIFO 需要的是时间 \(L^1\) 方向与实际密度的共同 \(L^\infty\) 上界，见下节。

## 7. 跨段 release 只在 \(L^1\) 可微时，为什么仍可闭合

### 7.1 需要保留的共同前向界

局部段的 release 是旧 age 的线性重排：
\[
I^\theta(s)=\rho^\theta(0,\tau-s),\quad 0<s<h.
\tag{K28}
\]
归纳中 \(I^\theta\) 在 \(L^1\) 中为 \(C^1\)，而母稿前向定理同时给所有邻近参数
\(0\le I^\theta\le M\)。因此实际增量
\(|\Delta I|\le2M\)，但归一化方向 \(\Delta I/|\Delta\theta|\) 不必在 \(L^\infty\) 中有界。

源混合导数须额外加
\[
D_I\mathcal S_t[\iota]
=\int_0^t\iota(s)Q^\nu_{s,t}(z(s))ds,
\qquad
\sup_t\|D_I\mathcal S_t[\iota]\|_{\mathcal M}\le\|\iota\|_1.
\tag{K29}
\]
不能把 release 的参数方向设成零。

### 7.2 混合余项的显式控制

设 \(m=\|\Delta I\|_1\)、\(\epsilon=\|\Delta z\|_\infty\)。在共同内部邻域，
(K19) 沿位置线段积分，给
\[
\|Q^\nu(z+\Delta z)-Q^\nu(z)\|_{\mathcal M}
\le C\epsilon(1+q^{-1/2}),
\]
也总不超过 2。于是对位置与 release 的混合余项
\[
\sup_t\left\|\int_0^t\Delta I(s)
[Q^\nu_{s,t}(z+\Delta z)-Q^\nu_{s,t}(z)]ds\right\|_{\mathcal M}
\le 4M\delta+C m\epsilon(1+\delta^{-1/2}).
\tag{K30}
\]
取 \(\delta=\epsilon^{3/2}\)（小于段长时；超过则只用短段界）得到
\(o(\epsilon+m)\)。\(\epsilon=0\) 时该项恒零。drift/release 混合余项直接由 (K7) 给
\(\sqrt{h/(2D)}\,m\|\Delta\nu\|_\infty\)。
所以没有隐去 \(\Delta I\) 与 kernel 变化的乘积。

还可用一个有用的连续性界：若 \(0\le a\le A\)、\(\int a=m\)，层饼积分给
\[
\sup_t\int_0^t\frac{a(s)}{\sqrt{t-s}}ds
\le\int_0^\infty\min(m,A/u^2)\,du=2\sqrt{Am}.
\tag{K31}
\]
因此在同一 \(M\) 下，\(I\) 的 \(L^1\) 变化使
\(\int I D_zQ\) 的算子范数变化趋零，且有 \(O(m+\sqrt{Mm})\) 的明确控制。
这适用于完整 drift/reset 导数，而不要求 \(\partial_\theta I\in L^\infty\)。

### 7.3 有限参数族的 \(C^1\) 连续性

\(D_\theta I^\theta\) 取值于有限维参数空间到 \(L^1\) 的算子空间。
在一个固定参数点，单位方向的像是 \(L^1\) 中的紧集，故统一绝对连续；在小参数邻域，导数的 \(L^1\) 算子范数连续保持同一性质。

对于 (K29) 的导数随参数变化，分成
\[
\int (D_\theta I^\theta-D_\theta I^{\theta_0})Q^\theta
+\int D_\theta I^{\theta_0}(Q^\theta-Q^{\theta_0}).
\]
第一项由 \(L^1\) 算子范数直接控制。第二项在 \(t-s<\delta\) 的部分由上述统一绝对连续性控制，在其余部分由 (K22) 的一致连续性控制。先让参数增量趋零，再令 \(\delta\downarrow0\)，得到对所有 \(t\) 和单位参数方向的统一收敛。结合 (K25)、(K30)、(K31)，完整混合响应对 \((\nu,z,\theta)\) 是所需的联合 \(C^1\)。

初始 active 密度的参数变化是对同一个 Markov kernel 的线性积分，其范数不增；与漂移变化的混合余项由 (K7) 直接控制。旧 age 未释放部分和旧 escape 也是线性的。初始相对 active 密度不因 \(b_0\) 改变另被平移；\(b_0\) 的 reset 位置作用另走 \(z(s)\) 通道。这与母稿 encoder 合同一致。

### 7.4 为什么不能扩大成所有 \(L^1\) 输入的无条件定理

共同 \(L^\infty\) 前向界不是装饰。在全线零漂移的源混合中，取基准 \(I=0\)、终时 1、源点 \(z_0\)，令
\[
I_\varepsilon(s)=\varepsilon^{-1}\mathbf1_{[1-\varepsilon^2,1]}(s),
\qquad z_\varepsilon=z_0+\varepsilon.
\]
则 \(\|I_\varepsilon\|_1=\varepsilon\)。源位置与质量的混合余项在事件
\(y>z_0+\varepsilon/2\) 上至少为
\[
\varepsilon\left[2\Phi\!\left(\frac1{2\sqrt{2D}}\right)-1\right]>0.
\]
这是把释放时间写成 \(1-\varepsilon^2 q\)、\(0<q<1\)，直接比较两份 Gaussian 尾得到的符号界，没有数值求值。它不是 \(o(\|I_\varepsilon\|_1+|z_\varepsilon-z_0|)\)。

这个反例违反统一 \(L^\infty\) 密度界。它说明不能将本稿的有限参数族和共同前向界，改写成任意 \(L^1\) release 与任意移动点源的泛函空间 \(C^1\) 结论。也无需为闭合本合同而额外追认旧 age profile 已有经典时间光滑性。

## 8. 由线性强响应闭合真正反馈的参数导数

### 8.1 给响应留一个开邻域，不在闭速度球上偷用隐函数定理

令 \(V=\kappa s>0\)，母稿的实际固定点在速度球 \(\|v\|_\infty\le V\) 中。
为本节的可微证明，在线性响应上取更大的开邻域，例如
\(\|v\|_\infty<2V\)，并使用共同
\[
N^\sharp=|\mu|+2V,\qquad
h\le\min\{h_*,\,\tau,\,d/(4N^\sharp)\}.
\tag{K32}
\]
这里 \(h_*\) 是母稿按统一参数常数给出的收缩步长。若需要进一步的小参数邻域，提前缩小即可；这是证明分段，不改变物理 \(\tau\) 或旧实验数值协议。

候选 \(b^v=b_a+\int v\) 的偏移仍在扩展 boundary 定义域内，reset 仍具有共同 margin。对合法候选的 record/drift/reset TV 估计中，\(N^\sharp\) 只影响几何允许时间，母稿的
\[
K(h)=\sqrt{h/(8D)}
+I_*\{h^2/(2d)+2h^{3/2}/(3\sqrt{\pi D})\}
\]
不需修改。因而同一 \(\Phi(v,\theta)\) 在这个邻域中可微，并在固定点附近保留
\[
\|D_v\Phi\|\le q(h)\le1/2.
\tag{K33}
\]
这个界来自已证明的差商极限与原收缩不等式；没有仅假设线性化稳定。

还可以直接核对常数：位置方向为
\(\zeta(s)=-\int_0^s k(a)da\) 时，(K19) 给 source 方向的 signed-measure 界
\[
I_*\left\{\frac{h^2}{d}
+\frac{4h^{3/2}}{3\sqrt{\pi D}}\right\}\|k\|_\infty.
\]
加上初始 active/释放质量合计至多一的 drift 界
\(\sqrt{h/(2D)}\|k\|_\infty\)，恰为 \(2K(h)\|k\|_\infty\)。
转换回母稿概率 TV 后，就是原 \(K(h)\)，没有遗漏或重复一倍。

### 8.2 一段上的可微收缩

固定段首 carry 的有限参数族。§3–§7 证明给定速度的完整响应对
\((v,\theta)\in L^\infty\times\mathbb R^p\) 为联合 \(C^1\)：

- \(v\mapsto\nu=\mu-v\) 与 \(v\mapsto z=r-b_a-\int v\) 是有界仿射映射；
- 旧 release 对 \(v\) 固定，只经段首 carry 依赖 \(\theta\)；
- 参数化初态与 release 的 \(L^1\) 方向、共同前向密度界满足 §7；
- 有限观测和网络的 \(C^1\) 链可接到 \(C([0,h];X)\)；
- 指数滤波 \(B^v\) 是连续线性时间积分加初值项。

于是 \(\Phi\) 是真正的 \(C^1\) 自洽映射。对固定点
\(v^\theta=\Phi(v^\theta,\theta)\)，Neumann 级数给
\[
D_\theta v^\theta
=(I-D_v\Phi)^{-1}D_\theta\Phi,\qquad
(I-D_v\Phi)^{-1}=\sum_{n\ge0}(D_v\Phi)^n,\quad
\|(I-D_v\Phi)^{-1}\|\le2.
\tag{K34}
\]
证明可直接将固定点差商相减，移走 \(D_v\Phi\)，用联合 Fréchet 余项和 (K33) 吸收；导数连续性再用
\(A^{-1}-B^{-1}=A^{-1}(B-A)B^{-1}\)。
这完成了先前“KR 若成立则可微”的实际缺口，而不是重复形式隐函数公式。

只有在 fixed point，\(B^v=b^v\)。整个可微证明仍使用母稿正确的两路径区分；并没有改成错误的候选物理路径。

### 8.3 有限段延拓，不把 age 方向重置为零

本段末 \(b\) 在 \(W^{1,\infty}\) 中可微，完整 carry 在 \(X\) 中可微；
两端 flux 在 \(L^1\) 时间中可微。下一段的旧 age 是先前 flux 的确定性平移拼接，故在 \(L^1\) 中保持 \(C^1\)。与此同时，所有实际 forward age 密度仍由母稿的 \(J_m\) 统一控制，不需要把方向也放进 \(L^\infty\)。

因此可以再次使用 §7 和 §8.2。固定的有限 \(T\)、统一 \(h\) 与固定输入切换时刻使段数有限。逐段归纳得到 (K1)，不会发生通过参数依赖分段时刻引入的漏项。

本结论没有把所有输入当作无条件可微的无限维参数族。这里参数维数有限；这正是 encoder、有限网络和有限参数化输入的实际使用范围。若要推广至任意 Banach 输入族，还需对其 release 导数单位球另给统一可积性，不能省略 §7.3 的紧性理由。

## 9. 已得到的完整弱切向与仍不声称的经典迹

记
\[
\beta=D_\theta b,\quad \xi=D_\theta u,\quad
k=D_\theta\rho,\quad e=D_\theta E,\quad
\gamma=D_\theta I.
\]
固定物理参数下，
\[
D_\theta\nu=-\beta',\qquad D_\theta z=-\beta.
\]
对母稿的全测试 Green 恒等式作上述强差商极限，所有项均可在时间 \(L^1\) 中通过；得到
\[
\xi_t=D\xi_{yy}-\nu\xi_y+\beta'u_y
+\gamma\delta_z+I\beta\delta'_z.
\tag{K35}
\]
对一般 \(\phi\in C^2([0,L])\)，其完整弱式为
\[
\begin{aligned}
\frac d{dt}\int\xi\phi={}&
\int\xi(D\phi''+\nu\phi')
-\beta'\int u\phi'
-F_0^{(1)}\phi(0)-F_L^{(1)}\phi(L)\\
&+\gamma\phi(z)-I\beta\phi'(z).
\end{aligned}
\tag{K36}
\]
\(F_0^{(1)},F_L^{(1)}\) 是 §6.3 已证明的时间 \(L^1\) 密度导数，亦由此式定义弱 normal flux；没有未经证明就宣称存在经典点态 \(\xi_y(t,0/L)\)。

FIFO 与 escape 方向为
\[
k_t+k_a=0,\quad k(t,0)=F_0^{(1)}(t),\quad e'=F_L^{(1)},
\]
\[
\gamma(t)=
\begin{cases}
k_0(\tau-t),&0<t<\tau,\\
F_0^{(1)}(t-\tau),&t>\tau.
\end{cases}
\tag{K37}
\]
encoder 的 boundary sigmoid、全部 softmax 质量槽与固定基方向，以及反馈的直接参数、全部 boundary、全部可见观测和合法输入项，仍按母稿 (38)–(40) 全部保留。

若另外已证明 reset 两侧具有经典单边迹，则 (K35) 给
\[
[\xi]=-I\beta/D,\qquad
D[\xi_y]+(z'-\nu)[\xi]=-\gamma,\qquad z'-\nu=-\mu.
\]
本稿无需将这个经典升级作为强 law 导数的前提。一般切向有跳，不属于全局 \(H^1\)；\(\delta'\) 的弱源与完整质量账本不可被删掉。取 \(\phi=1\) 并合并 (K37)，总切向质量恒零。

因此，对于由这些完整 carry 的有限 bounded \(C^1\) 观测构成的确定输出，有限参数链式法则现在有相应强导数基础。它不是一份已实现的连续反向求解器，也不是样本路径首达时刻的逐条导数公式。

## 10. 精确闭合范围与保留事项

本补充在明示的有限参数族下，完成：

- 固定扩散、确定性有界时间漂移的 record law Fréchet 导数；
- 内部起点到 alive/精确首达时间/侧别记录的真 TV-\(C^1\)；
- drift 与 reset 一起改变的联合余项；
- 有界释放积分后的统一时间 strong active/carry 差商；
- 端点首达时间密度在 \(L^1\) 中的强参数差商；
- 不要求方向 \(L^\infty\) 的 age/release 跨段传递；
- 可微反馈固定点与完整有限时域切向。

它没有追改母稿的四个不可变文件；母稿 KR 的历史条件状态由这份新定理在上述范围内补充。不能将“有限参数族的 \(C^1\)”改写成“任意不受限 \(L^1\) 初态/source 的 \(C^1\)”。

仍未解决：

1. 参数变化的 \(D,L,\tau,r\)、参数依赖切换时刻，以及新的 jump/reset 规则；
2. 粒子级随机或空间依赖反馈漂移的同一显式 Gaussian cutoff 合同；
3. flux 方向的点态/\(L^\infty\) 界、全局 \(H^1\) 切向或无相容性条件的 \(C^2\) boundary；
4. 既有 400 网格、B3 沉积、phase 近似、离散 VJP 与连续导数的统一极限；
5. 机器舍入、codec、数值求解与实测成本；
6. 八个边际之外的联合噪声、joint target/output law、可见 belief、一般 NDU 最优控制与真实训练收益。

前两项是本次作用域之外，不应通过改名当作已覆盖。后四项也不能由本补充的 law-level \(C^1\) 自动推得。

## 11. 原始资料、复用与本次证明归属

[R1] Sergey Lototsky, *A Summary of The Cameron-Martin-Girsanov-Meyer Theorem(s)*，作者公开稿，Cameron–Martin 密度、Girsanov 与 Novikov 条件：
https://dornsife.usc.edu/sergey-lototsky/wp-content/uploads/sites/211/2023/06/CmMartGsvMeyerTheorem.pdf
只引用标准换测度合同；本稿 (K5)–(K8) 的强导数与显式界另外写出证明。

[R2] UCSD, *Math 280C, Spring 2005: Girsanov's Theorem*：
https://mathweb.ucsd.edu/~pfitz/downloads/courses/spring05/math280c/girsanov.pdf
已只读核对指数密度与局部绝对连续的标准范围；不引用其为新的 FIFO 参数定理。

[R3] 母稿四文件，manifest
97497da58de093454f6246d684d1b6bbf1c3b49305f47b29ffa7fcd9ce53bee9；
正文 blob 18956016a432ce21dcd827dd39d897936556fa62。
其 Dirichlet 热核、首达/flux 识别、反射 TV、可见反馈固定点与前向密度界保持原字。

[R4] moving FIFO v2，blob 05ea84565053c8cccd6bf518282fcc4e195c1a14；
原生 hcsn_qvi.rs，blob bf8a50aa595d30513303ee744c6fcbcf6ecc2890。
本次继续保持固定物理 reset、elapsed-age、left wait/right escape 的语义；未运行或改写这些源码。

局部 cutoff 的散度恒等式、统一 TV 差商、release 混合余项及有限参数反馈提升在本补充中给出完整推导。它们不是从数值差分“通过”推出的定理。本文没有新的科学进程、模型调用、旧资格重放或数据读取。
