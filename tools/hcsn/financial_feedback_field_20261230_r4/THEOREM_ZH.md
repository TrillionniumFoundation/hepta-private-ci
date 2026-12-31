# 固定真实 HX 金融反馈场：全域正性与统一数值包含的构造

本单元固定原始理想 He–Xiong 解析对象与 BASE 的精确 binary64 参数，证明其金融准入，并规定独立区间 / 分片多项式实现的全域误差保证。源和协议冻结前后均未在本提交中运行科学面板；任何数值通过状态必须由后续独立执行产生。

记 \(R=r+\ell\)、\(D_f=\sigma_f^2/2\)、\(\mu_f=r-\delta-D_f\)、\(a_f=\mu_f/\sigma_f^2\)，\(z=\sqrt{a_f^2+2r/\sigma_f^2}\)、\(z_R=\sqrt{a_f^2+2R/\sigma_f^2}\)、\(\eta=z-a_f>1\)、\(\gamma=z+a_f>0\)。期限 m=1。金融票息记 C，税率记 \(\tau\)；本文件的 \(\eta\) 是金融特征根，不是上层泛指的参数向量。

固定 BASE 是 Python binary64 标签
\((.08,.02,.23,.6,.27,.01,1.,6.39,61.68)\) 的精确实数值。输入从每个浮点数的 as_integer_ratio 精确进入区间；不把这些标签替换成精确十进制。状态 \(x\in[0,16]\)，目标场为

\[
c(x)=E(b e^x)/(E(b e^x)+b),\quad p(x)=G_{R,1}(x),\quad g(x)=c(x)-p(x).
\]

E 是原始解析式 / killed resolvent 的理想值。没有使用 R11 的局部十阶 Taylor 或 C2 混合来定义目标函数。x≥16 的全半轴延拓固定为 g(16)，不得随计算分片改变饱和位置。

## 1. 不依赖新金融点计算的 BASE 边界与停止证明

所有 BASE 输入都满足以下宽松有理范围：

\[
\begin{gathered}
.079<r<.081,\ .019<\delta<.021,\ .009<\ell<.011,\quad
.229<\sigma_f<.231,\\
.59<\alpha<.601,\quad .26<\tau<.28,\quad
6.38<C<6.4,\quad61.67<P<61.69.
\end{gathered}
\]

令 \(s=\sigma_f\)、\(A=a_fs\)、\(Z=zs\)、\(Z_R=z_Rs\)。四则运算与正数平方给出

\[
.13<A<.16,\quad .41<Z<.44,\quad .43<Z_R<.46.
\tag{1}
\]

这也证明 \(\mu_f>0\)。原来的概率核满足
\(e^{-R}F(x)\le G(x)\le F(x)\le1\)。定义

\[
I_F=\int_0^\infty e^{-\eta x}F(x)\,dx,\quad
I_G=\int_0^\infty e^{-\eta x}G(x)\,dx,\quad d=e^{-R},
\]
\[
q_f=P-C/R<0,\quad K=(1-\tau)C,\quad
B_0=K+(1-d)q_f.
\]

相同 Brownian 路径下，正漂移首达不早于零漂移首达，因此
\(F(x)\le2\Phi(-x/s)\)。由非负积分得到

\[
0<I_G\le I_F
\le\int_0^\infty2\Phi(-x/s)\,dx
=s\sqrt{2/\pi}<.231,\quad I_G\ge dI_F.
\tag{2}
\]

原始非共振 B 商式恰为这些积分：对任意实 y，

\[
B(y)=
\frac{\Phi(ys)-e^{(z^2-y^2)s^2/2}\Phi(-zs)}{z+y}
=\int_0^\infty e^{-(z+y)x}\Phi(-x/s+ys)\,dx,
\tag{3}
\]

这里当前的分母非零；积分恒等式由分部积分及 Gaussian 配方给出，即使 z+y<0，Gaussian 尾仍使积分收敛。于是 \(I_F=B(a_f)+B(-a_f)\)，\(I_G=B(z_R)+B(-z_R)\)。

带正确增长条件的 killed-resolvent 光滑粘贴方程给出唯一候选

\[
b=\frac{\mathcal N}{\mathcal D},\quad
\mathcal N=B_0/\eta+dq_f I_F+(C/R)I_G,\quad
\mathcal D=D_f(\gamma+1)+\alpha I_G>0.
\tag{4}
\]

增长条件排除了 \(e^{\eta x}\) 齐次项；不能只给局部斜率方程而省掉这个条件。这里 \(\delta=D_f(\eta-1)(\gamma+1)>0\)，故 \(\eta>1\)。

先证明分子严格正。由于 qf<0、\(1-e^{-R}<R\)，

\[
B_0>K+Rq_f=RP-\tau C
>.088(61.67)-.28(6.4)=3.63496>3.6.
\]

又由 \(I_G\ge dI_F\)，

\[
dq_fI_F+(C/R)I_G\ge dP I_F>0.
\]

由 (1)，\(\eta<( .44-.13)/.229<10/7\)，且
\[
\mathcal D
<(.231^2+.231(.44+.16))/2+.601(.231)
=.2348115<.235.
\]
因此 \(\mathcal N>3.6(7/10)=2.52\)，从而 b>10。

上界也可完全代数得到。\(B_0\le K<4.736\)，\(\eta>1\)，
\(D_f(\gamma+1)=(s^2+s(Z+A))/2>.088\)。于是

\[
\begin{aligned}
\mathcal N-100\mathcal D
&<4.736-8.8+(C/R-100\alpha)I_G\\
&<4.736-8.8+(6.4/.088-59)(.231)\\
&=4.736-8.8+3.171=-.893<0.
\end{aligned}
\]

故得到无需继承旧点数值结果的严格界

\[
\boxed{10<b<100.}
\tag{5}
\]

特别地，两条全局停止充分余量严格为正：

\[
P-\alpha b>61.67-.601(100)=1.57,
\]
\[
C-R\alpha b>6.38-.092(.601)(100)=.8508.
\tag{6}
\]

这些证明针对固定 b 所给出的债务定价表与合同，没有在比较停止策略时重解 b 或改变现金流。

### 非共振分母

\(z-a_f=\eta>1\)、\(z+a_f=\gamma>0\)，而

\[
z_R-z=\frac{2\ell}{s(Z_R+Z)}
>\frac{.018}{.231(.9)}>.08.
\]

因此当前原始 B/A 普通商式无共振，\(|z\pm z_R|>.08\)。本构造不会调用 R11 的八点近共振积分近似。

## 2. E、c、p 的范围与 Lipschitz 性

固定边界价格表的运行现金流为

\[
w(x)=\delta b e^x-K+d_b(be^x,1)-P.
\]

由 (6)，债券的贴现现金流随首达时刻非降；同噪声耦合给出债价随资产非降。因此 w 连续严格增加且趋于正无穷。原边界方程等价于

\[
\int_0^\infty e^{-\eta y}w(y)\,dy=0.
\]

令 \(H(x)=\int_x^\infty e^{-\eta y}w(y)\,dy\)。严格单调性与零总积分使 H(x)>0 对 x>0 成立，并给 w(0)<0。原 killed-resolvent 解满足

\[
E_x+\gamma E=e^{\eta x}H(x)/D_f,\quad
E(x)=\frac{e^{-\gamma x}}{D_f}
\int_0^x e^{(\eta+\gamma)s}H(s)\,ds.
\]

因此 \(E(0)=E_x(0)=0\)，且 E(x)>0 对 x>0 成立。现金流的线性增长、\(\eta>1\) 以及贴现资产横截条件完成固定价格表的停止验证；对应最优价值随初始资产非降，故 E_x≥0。证明链及原始金融含义与已归档的
[2026-12-28 killed-resolvent 推导](../../../research/hcsn_rollover_review_20261228/MATHEMATICS_ZH.md)、
[2026-12-29 全局停止证明](../../../research/hcsn_rollover_theta_20261229/MATHEMATICS_ZH.md)
一致；本节补上了精确 BASE 的纯代数准入。

于是

\[
0\le c(x)<1,\quad 0<G(x)\le F(x)\le1,\quad
-1\le g(x)\le1,\quad g(0)=-1.
\tag{7}
\]

G 为原有限期限贴现首达量，不是 vanilla put。它在 [0,16] 上有右端光滑解析表达。原式中 b>0、分母非零，因此 E、c、G 在该闭区间有有界一阶导数。

也可给出保守的明确 Lipschitz 常数。债券现金流上界取
\(D_0=C+\max(P,\alpha b)<68.1\)。停止 / resolvent 关系给

\[
0\le E_x\le b(\gamma+1)e^x+D_0/(D_f\eta).
\]
由 b>10、\(D_f>.026\)、\(\eta>1\)、\(\gamma+1<4\) 得
\[
0\le c_x\le E_x/b<4e^{16}+263.
\]
首次到达公式给
\[
|G_x|\le 2/(s\sqrt{2\pi})+a_f+z_R<8.
\]
因此可取
\[
\boxed{\operatorname{Lip}(g;[0,16])<4e^{16}+271.}
\tag{8}
\]

这是保守数学界，不是数值拟合。常值饱和延拓保留相同 Lipschitz 界和 \(|g|\le1\)，因而满足持续反馈 SDE 的全半轴有界适定假设。这里没有把 x<0 的默认风险延拓说成跨边界 C1，也没有将固定 BASE 的数值资格扩为金融参数邻域的统一切线资格。

## 3. 独立 Gaussian 与指数乘积包含

完整资产域是 \(V\in[b,b e^{16}]\)。由 (1)，原始式所需 Gaussian 参数都在 [-71,1] 内；实现保留更宽的 [-72,72] 显式输入门，不继承旧 HIA 的 [-8,8] 资格。

对 |v|<4，使用 Gaussian 密度积分的 160 项级数：

\[
\Phi(v)=\frac12+\frac1{\sqrt{2\pi}}
\sum_{n=0}^{159}\frac{(-1)^n v^{2n+1}}{2^n n!(2n+1)}+\mathcal R.
\]

余项绝对值不超过首个遗漏项的绝对值，因为从 n=160 开始项绝对值严格递减。v<0 时整体符号改变，但同一个绝对余项界仍成立。每个保留项及余项均用区间算术包围。

对 z≥4，令
\(R_M(z)=\Phi(-z)/\phi(z)=\int_0^\infty e^{-zt-t^2/2}dt\)。
若 \(I_n=\int_0^\infty t^n e^{-zt-t^2/2}dt\)，分部积分给
\(1=zI_0+I_1\) 与 \(nI_{n-1}=zI_n+I_{n+1}\)。所有比值
\(r_n=I_n/I_{n-1}>0\)，所以
\(r_n=n/(z+r_{n+1})\)、\(R_M=1/(z+r_1)\)。
在分子 1,…,96 之后令未知尾取 0 或 ∞，得到相邻的第 96、95 收敛分数；正尾和逐层反单调性证明真实比值被二者夹住。特别地 C0=1/z 为上端、C1=z/(z²+1) 为下端。实现对所有运算向外包围，不把普通浮点相邻值当作严格上下界。

对负尾参数 v≤−4，

\[
e^e\Phi(v)
=\frac{e^{e-v^2/2}}{\sqrt{2\pi}}R_M(-v).
\tag{9}
\]

源中按这个联合式求值，避免先把 CDF 下溢成零再乘指数。其余范围使用已有外包 CDF 与外包 exp 的乘积。CDF 的区间输入通过单调性取两个端点；与 [0,1] 相交使用的是已知概率定理，并非用 clipping 补齐未经求值的尾区间。

以上数学包含依赖所用 mpmath.iv 基本运算、pi、sqrt、exp 的外向包含语义；本单元不是对该库或机器浮点实现的形式化验证。源码和实际版本必须随后续执行保留。

## 4. 原始 equity、光滑粘贴与导数包围

定义
\[
T_{\lambda,\beta}(x)=e^{\lambda x}\Phi(\beta-x/s),\quad
Q_{\lambda,\beta}(x)=e^{\lambda x}\phi(\beta-x/s).
\]
其精确方程是
\[
T'=\lambda T-Q/s,\qquad
Q'=(\lambda+\beta/s-x/s^2)Q.
\]
因此在任一实区间 I 上，已包围 T0、Q0 后可递推包含所有
\(T^{(n)}(x)/n!\)、\(Q^{(n)}(x)/n!\)，对每个 x∈I 同时成立：
\[
T_{n+1}=(\lambda T_n-Q_n/s)/(n+1),
\quad
Q_{n+1}=[(\lambda+\beta/s-x/s^2)Q_n-Q_{n-1}/s^2]/(n+1).
\]
约定 Q−1=0。这里用的是精确 Gaussian 微分恒等式，不是对 CDF 截断多项式求导后冒充真实导数。

F、G 分别是两个 T 项之和。原始 equity A 商式可按完全相同的代数重组为

\[
\begin{aligned}
U(x)&=T_{-\gamma,zs}(x)+T_{\eta,-zs}(x)-e^{-\gamma x}\Phi(zs),\\
A(x,y)&=e^{-\gamma x}
 \left[\frac{\Phi(ys)}{z-y}+\frac{\Phi(-ys)}{z+y}\right]\\
&\quad+\left[e^{(z^2-y^2)s^2/2}U(x)
-T_{-(a_f+y),ys}(x)-T_{-(a_f-y),-ys}(x)\right]
\left[\frac1{z-y}+\frac1{z+y}\right].
\end{aligned}
\]

源仅用它及其一阶导数包围 E、E′；高阶导数从原 equity ODE 生成。写
\[
w(x)=\delta b e^x-B_0-dq_fF(x)+(\alpha b-C/R)G(x),
\]
\[
D_fE''+\mu_fE'-rE=-w.
\]
令 \(E_n=E^{(n)}/n!\)、\(w_n=w^{(n)}/n!\)，有
\[
E_{n+2}=
\frac{rE_n-\mu_f(n+1)E_{n+1}-w_n}
{D_f(n+1)(n+2)}.
\tag{10}
\]

x=0 的两个种子精确取 E0=E1=0、F0=G0=1；这是价值匹配和光滑粘贴恒等式，不是 R11 局部多项式替代。对于非零点及区间，原式的相减误差全部保留。全域已证明 E,E′≥0，所以与非负半轴的交集仍是合法包含。

近零另有独立的 Volterra 包含可收紧原式：
\[
E(x)=-\int_0^x K(x-s)w(s)ds,\quad
K(t)=\frac{e^{\eta t}-e^{-\gamma t}}{D_f(\eta+\gamma)}.
\]
在 0≤t≤h，
\[
t e^{-\gamma h}/D_f\le K(t)\le t e^{\eta h}/D_f,\quad
e^{-\gamma h}/D_f\le K'(t)\le e^{\eta h}/D_f.
\]
若 w([0,h])⊂[wlo,whi] 且 whi<0，则
\[
\frac{-w_{\rm hi}e^{-\gamma h}}{2D_f}x^2
\le E(x)\le
\frac{-w_{\rm lo}e^{\eta h}}{2D_f}x^2,
\]
\[
\frac{-w_{\rm hi}e^{-\gamma h}}{D_f}x
\le E'(x)\le
\frac{-w_{\rm lo}e^{\eta h}}{D_f}x.
\tag{11}
\]
实现利用 w 的单调性，以原点 w0 的下端和查询区间 w 的上端包围整个 [0,h]；不能把不含原点的查询小区间误当作整个积分历史。只在右端不超过 1/8 且该 w 包围严格负时使用它，与原式种子相交后再用 (10)。没有循环假设：原式和 Volterra 各自先是有效包含，高阶导数随后由 ODE 推出。相交为空必须失败。

Call 的高阶系数由 \(1/(E+b)\) 的 Cauchy 乘积递推生成。分母下端至少为已证明的 b>10。减去 G 后得到 g 的任意 n≤21 阶归一化导数包含。

## 5. 有限分片如何给出真正统一的 delta_g

固定阶数 N=20。对一个二进制分片 I=[l,r]，宽度 h=r−l，取 t=(x−l)/h∈[0,1]。左端 jet 包含每个 \(g^{(k)}(l)/k!\)，全片 jet 的第 N+1 项包含每个 \(g^{(N+1)}(x)/(N+1)!\)。

把左端 Taylor 的归一化系数乘 h^k，舍入为实际保存的 binary64 pk。令 ak 为该系数区间，M 为全片第 N+1 系数的绝对上界，则

\[
\beta_I=
\sum_{k=0}^{N}\sup_{a\in a_k}|p_k-a|
+M h^{N+1}
\]
保证
\[
\sup_{x\in I}|g(x)-P_I(t)|\le\beta_I,\quad P_I(t)=\sum p_kt^k.
\tag{12}
\]
这里所有系数舍入和区间端点都转为精确 Fraction 记录。检查的是整个连续片，而不是采样网格。

为使近似场本身连续，所有相邻片共享同一个保存节点值 yl、yr；节点误差不超过 e。写
\[
Q_I(t)=\frac{P_I(t)-[(1-t)P_I(0)+tP_I(1)]}{t(1-t)}.
\]
它是 N−2 阶多项式，精确系数为
\(q_j=-\sum_{k=j+2}^N p_k\)。把 qj 保存成实际 binary64 \(\widehat q_j\)，定义
\[
\widetilde g_I(t)=(1-t)y_l+t y_r+t(1-t)\sum_j\widehat q_jt^j.
\tag{13}
\]
由 t(1−t)≤1/4，
\[
\|g-\widetilde g_I\|_\infty
\le2\beta_I+e+\frac14\sum_j|q_j-\widehat q_j|.
\tag{14}
\]
相邻片在共享节点精确一致，故有限分片的理想多项式表示连续、分片 C1，因而 Lipschitz。x≥16 固定为最后节点值，仍是同一个饱和模型的近似。无需硬裁剪到 [-1,1]；误差门本身给 \(\|\widetilde g\|_\infty\le1+\delta_g\)。

### 实际 binary64 求值也计入

源检查 IEEE binary64、round-to-nearest 环境，假设执行期间舍入模式不被外部修改。分片来自 [0,16] 的二分，深度≤12；端点和宽度都是精确可表示的二进制数。l>0 时 h≤l，所以 x−l 满足 Sterbenz 精确相减；l=0 亦精确。除以二进制宽度只可能产生次正规舍入。

令 \(H=|y_l|+|y_r|+\sum_j|\widehat q_j|\)，强制 H≤2³²。代码按 Horner 和式 (13) 求值，相关有界运算数少于 64。标准逐运算误差展开给出保守上界
\[
E_{\rm fp}\le\gamma_{64}(1+H)+2^{-900},
\quad\gamma_{64}=\frac{64\,2^{-53}}{1-64\,2^{-53}}.
\tag{15}
\]
所有中间量远小于溢出范围。次正规产生的绝对误差及 t 的微小误差传播合计小于额外项 \(2^{-900}\)：每条路径的增益由 H 和最高阶 20 控制，而最小次正规为 \(2^{-1074}\)；该项留有超过百个二进制位的余量。这里没有依赖硬件 FMA，不能把不同 fast-math 实现自动纳入同一门。

每片接受条件是
\[
\beta_I\le10^{-13},\quad e\le10^{-14},\quad
2\beta_I+e+\tfrac14\sum|q_j-\widehat q_j|+E_{\rm fp}\le10^{-12}.
\tag{16}
\]
再用精确有理算术检查覆盖无缝、无重叠、节点身份、连续性和实际保存系数。只有整个 [0,16] 的全部片都通过，才返回 accepted。较大片失败只触发事前允许的二分；所有失败、次数和余量保留。超过固定深度、叶数、操作数、时间或精度门则整体拒绝。

因此一次完整 accepted 输出给出的是对**所有**该区间 binary64 输入的实际函数求值误差，以及精确连续多项式场对所有实 x 的误差上界。它不是抽样最大差。常值延拓的端点误差已计入，故同一个值误差保证延伸到 x≥16。其它 Real 输入先按公开 API 转成 binary64，其转换前误差不在这个承诺中。

### 运行表示必须与验证对象一致

公开构造器先把输入的一份独立快照规范化为原生 float 和不可变 Fraction，再对这份快照验证误差。接受后仅保留由原生 float、系数 tuple 和 Fraction 误差组成的独立 tuple 运行表；不保留调用者的 patch 字典/列表或任意 Real 子类对象。evaluate 只读取这个冻结运行表。否则，即使验证时转为 float，后续输入别名或自定义数值算术也可能绕过已计算的误差界。

原 6fb987e 的预执行冻结有这个接口缺口，未进行科学执行。当前修正保留旧提交历史；新增的别名、算术陷阱类型和运行表不可变检查不调用金融或区间 oracle，也不改变任何理想数学公式。

## 6. 证明、资格和未覆盖范围

第 1、2 节是固定 BASE 的纯数学金融准入。第 3–5 节证明了所冻结包含算法在库语义、完整覆盖和接受门通过时提供什么保证。**源码冻结不表示有限预算下已经完成一次 accepted 构建。** 是否能够在预定预算内通过，须等待协议规定的唯一执行并保留全部失败。

独立高精度原始公式、Gaussian erfc 以及近零二阶关系只作为后续数值交叉核查。它们不能取代全片余项和有理误差门。此次没有新运行时间、通过项数或误差结果。

本单元不提供金融参数导数的数值误差保证，不运行 Green 积分算子，不声称有限时间首达 / reset current 已解。下一阶段才可把这个真正通过的 \(\delta_g\) 接到持续反馈算子的场扰动界；未通过时必须保留未准入状态。
