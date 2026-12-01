# 从概率尾界到 drift score 与 Hessian 的矩尾界

本补充针对[相关噪声理论](../THEORY.zh.md)及其已经冻结的
[数值实现](../numerical.py)。原径向截断在二维 survival 上给出 $e^{-50}$ 的质量尾界，
在标记 face 上给出半空间首达密度乘 $\Phi(-10)$；质量小本身还没有控制带终点权重的
一二阶矩。下面填补这一项，但不把它变成谱级数、求积或硬件浮点的整体证书。

所有结论假定：一个固定时长 $t>0$ 的连续吸收区间，严格正初态 $x$，常漂移 $\mu$，
已知固定正定协方差 $\Sigma$，域为正 orthant。观测是全体 survival 或指定单一
face 的精确首达时间。没有用离散端点检测替代连续路径吸收。

## 1. 白化、score 和需要截断的矩

取 $T\Sigma T^\top=I$，记

$$
z=Ty,\qquad z_0=Tx,\qquad v=T\mu,\qquad
m=z_0+tv,\qquad Q=\Sigma^{-1}=T^\top T.
$$

固定初态、时间和协方差后，killed transition 及其标记 face flux 具有相同 drift gauge：

$$
K_\mu(x,y;t)=
\exp\{\mu^\top Q(y-x)-\tfrac12t\mu^\top Q\mu\}K_0(x,y;t).
$$

对 flux，该结论来自边界上 $K_0=0$，因此法向微分 gauge 时多出的项为零。
把对应的精确、非负、未归一化终点测度记为 $d\nu_\mu(z)$，总质量为 $p$。
survival 的 $p$ 是概率；标记首达的 $p$ 是相对时间的密度，可能大于 1。
两种情形以下代数相同。

$$
s(z)=\nabla_\mu\log K_\mu=T^\top(z-m),\qquad
M_1=\int s\,d\nu,\qquad M_2=\int ss^\top d\nu.
$$

于是全域负对数似然的精确导数为

$$
g=-\frac{M_1}{p},\qquad
H=tQ-\left[\frac{M_2}{p}-\frac{M_1M_1^\top}{p^2}\right].
$$

定义径向 body 为 $\|z\|\le R$，其中

$$R=\|m\|+a\sqrt t,\qquad a>0.$$

令 $\Delta p,\Delta M_1,\Delta M_2$ 为 body 外的精确积分。
我们需要可计算的 $b_0,b_1,U_2$，使

$$
0\le\Delta p\le b_0,\qquad
\|\Delta M_1\|\le b_1,\qquad
0\preceq\Delta M_2\preceq U_2.
$$

**固定初态是实质条件。** 例如一维首达密度的初态 score 包含
$1/x-(x+\mu t)/(\sigma^2t)$，具有壁附近的 $1/x$ 项；它不是上面的漂移 score。
本补充不把漂移矩尾界直接套给可训练初态、未知协方差或非线性隐态漂移。

## 2. Survival：自由 Gaussian 的径向支配

连续吸收 kernel 不超过同漂移、同协方差的自由 transition density。
同时

$$\|z\|>\|m\|+a\sqrt t\ \Longrightarrow\ \|z-m\|>a\sqrt t.$$

若 $U\sim\chi_n$，定义

$$
P_n(a)=\Pr(U>a)=\frac{\Gamma(n/2,a^2/2)}{\Gamma(n/2)},
$$

$$
C_{n,k}(a)=\mathbb E[U^k\mathbf1_{U>a}]
=\frac{2^{k/2}\Gamma((n+k)/2,a^2/2)}{\Gamma(n/2)}.
$$

后一式直接来自径向积分及代换 $q=r^2/2$。自由 Gaussian 的球对称性给出

$$
b_0^{S}=P_n(a),\qquad
U_2^{S}=\frac{t\,C_{n,2}(a)}n\,T^\top T.
$$

这里给出的是矩阵 PSD 上界，保留了协方差方向信息。证明是对任意向量 $w$ 积分非负量
$(w^\top s)^2$，先用 killed density 不超过自由 Gaussian，再把域放大成中心径向尾。
中心 Gaussian 在该尾上满足
$\mathbb E[ZZ^\top\mathbf1_{\|Z\|>a}]=C_{n,2}(a)I/n$。

二维时公式简化为

$$
P_2(a)=e^{-a^2/2},\qquad C_{2,2}(a)=(a^2+2)e^{-a^2/2}.
$$

这说明二阶矩尾会多出多项式因子；不能把 $e^{-50}$ 原封不动当成 Hessian 误差。
维度增加时，同一个 $a=10$ 也不代表相同的尾部质量。

## 3. 从二阶 PSD 包络得到一阶向量界

记 $b_2=\lambda_{\max}(U_2)$。若 $\Delta M_1\ne0$，取
$w=\Delta M_1/\|\Delta M_1\|$，由 Cauchy–Schwarz，

$$
\|\Delta M_1\|^2
=\left(\int_{\rm tail}w^\top s\,d\nu\right)^2
\le \Delta p\int_{\rm tail}(w^\top s)^2d\nu
\le b_0b_2.
$$

因此可取

$$b_1=\sqrt{b_0b_2}.$$

这一推导不依赖尾部 score 的符号。相反，把半空间尾上带符号的一阶积分
直接当作真实子域尾的一阶上界通常不成立，因为删掉一部分积分会改变抵消。

## 4. 指定 face：半空间首达支配

物理 face $j$ 的白化内法向、初始距离和法向漂移分别为

$$
n_j=\frac{T^{-\top}e_j}{\sigma_j},\quad
\sigma_j=\sqrt{\Sigma_{jj}},\quad
d=\frac{x_j}{\sigma_j},\quad \beta=\frac{\mu_j}{\sigma_j}.
$$

$\|n_j\|=1$。对应半空间的首达时间密度是

$$
f_H(t)=\frac d{\sqrt{2\pi t^3}}
\exp\!\left[-\frac{(d+\beta t)^2}{2t}\right].
$$

设 $m_n=n_j^\top m=d+\beta t$，$P_T=I-n_jn_j^\top$，$m_T=P_Tm$。
白化后法向 Brownian 与切向 Brownian 独立，所以给定半空间首次命中时间 $t$，
切向终点恰为 $N(m_T,tI_{n-1})$，法向终点为零。

orthant 是该半空间的子域，因而 killed kernel 逐点受半空间 kernel 支配。
在公共 face 的相对内部，两者都为零；沿内法向除以距离并取极限，得到正 flux
的逐点支配。乘同一个正 drift gauge 保持次序。角点的零测度和 flux 正则性使用
[上层理论的 facet/corner 条件](../THEORY.zh.md)，没有在角点强行取光滑法向。

### 一般维数的可计算充分界

令 $k=n-1\ge1$，并设

$$b=\frac{R-\|m_T\|}{\sqrt t}\ge a.$$

在 face 平面上，$\|z\|>R$ 蕴含 $\|z-m_T\|>b\sqrt t$。把真实 face 尾放大到
整个切向平面的中心径向尾，利用其对称性，得到

$$
b_0^{F}=f_H(t)P_k(b),
$$

$$
U_2^{F}=f_H(t)T^\top
\left[
m_n^2P_k(b)n_jn_j^\top+
\frac{tC_{k,2}(b)}kP_T
\right]T.
$$

交叉项在这个对称的支配测度上为零，而真实 tail 上未必为零。
PSD 次序来自非负二次型的测度支配，故不要求真实条件分布具有对称性。
当 $n=1$ 时 face 只有原点，正半径外没有 face 终点尾；此时三个尾界均为零。

### 二维 ray 的更紧公式

二维 orthant 白化后是 wedge。给定一个 face，令 $e$ 为从顶点指向该 ray 的单位切向量，
$n$ 为内法向。写

$$m_e=e^\top m,\qquad m_n=n^\top m,\qquad b=\frac{R-m_e}{\sqrt t}\ge a.$$

记 $P=\Phi(-b)$、$\varphi=\phi(b)$。半空间终点沿 ray 的径向坐标满足
$r-m_e=\sqrt t Z$，在 $r>R$ 上，

$$
\int 1=P,\qquad
\int(r-m_e)=\sqrt t\,\varphi,\qquad
\int(r-m_e)^2=t(P+b\varphi).
$$

因此

$$b_0^{\rm ray}=f_H(t)P,$$

$$
U_2^{\rm ray}=f_H(t)T^\top
\left[
t(P+b\varphi)ee^\top
-m_n\sqrt t\,\varphi(en^\top+ne^\top)
+m_n^2Pnn^\top
\right]T.
$$

中间交叉项的符号必须保留。完整矩阵是一个正测度上 $ss^\top$ 的积分，天然 PSD。
取 $b_2=\lambda_{\max}(U_2^{\rm ray})$、$b_1=\sqrt{b_0^{\rm ray}b_2}$ 即得三种尾界。
因为 $b\ge a$，其质量界不超过原研究的 $f_H(t)\Phi(-a)$。

## 5. 有正分母下界时，传播到条件导数

设 body 的精确质量为 $p_R>0$，精确条件 score 均值和原始二阶矩为

$$
\bar s_R=M_{1,R}/p_R,\qquad S_R=M_{2,R}/p_R.
$$

令 $\ell>0$ 是全域质量 $p$ 的下界；精确的 $p_R$ 本身就是一个可选下界。
由分子分母同时变化的恒等式

$$
\frac{M_1}{p}-\bar s_R
=\frac{\Delta M_1-\Delta p\,\bar s_R}{p}
$$

可得

$$
e_1=\frac{b_1+b_0\|\bar s_R\|}{\ell},\qquad
\|g-g_R\|\le e_1.
$$

同理，

$$
e_2=\frac{b_2+b_0\|S_R\|_2}{\ell}
$$

控制归一化原始二阶矩的算子范数误差。利用外积差分解，

$$
\|H-H_R\|_2
\le e_2+(2\|\bar s_R\|+e_1)e_1.
$$

负对数似然的尾部截断偏差满足

$$
0\le-\log p_R+\log p
\le\log(1+b_0/p_R).
$$

这些式子同时适用于概率和时间密度，不需要假定 $p\le1$。
若已知的是全域下界 $\ell$，而不是 body 下界，则 $p_R\ge\ell-b_0$；
要从这里推出正 body 下界，必须先检查 $b_0<\ell$。

若 $\mu=B\theta+c$、$B,c$ 固定，则 score 变为 $B^\top s$，
二阶包络可直接换为 $B^\top U_2B$，基准 Hessian 项换为 $tB^\top QB$。
这比先用 $\|B\|^2b_2$ 再丢掉方向信息更紧。

### 参数依赖截断边界的特别说明

本研究按每个参数点使用 $R(\mu)=\|Tx+tT\mu\|+a\sqrt t$。
截断后的矩比值是全域 score/Hessian 的近似；它们一般不是这个移动截断域上的
$-\log p_{R(\mu)}$ 的精确一二阶导数。后者还有 Reynolds 边界项。
上面的误差界是逐参数点比较精确全域矩与 body 矩，并没有省略全域模型的导数项。

## 6. 罕见观测：充分界会失效，不能把“小尾概率”当成统一稳定性

考虑两个独立坐标，$t=1$、$\mu=0$、初态 $(1,\epsilon)$，观测为 face 1 在时间 1
首次命中。精确标记密度分解为

$$
p_\epsilon=f_1(1)\,[2\Phi(\epsilon)-1]
\sim f_1(1)\sqrt{2/\pi}\,\epsilon.
$$

但同一个 ray 半空间尾界为

$$
b_{0,\epsilon}
=f_1(1)\Phi\!\left[-\sqrt{1+\epsilon^2}-a+\epsilon\right].
$$

对任意固定有限 $a$，$b_{0,\epsilon}/p_\epsilon\to\infty$。
因此没有正分母下界时，单凭这套未归一化包络不能给出有用的统一条件 score/Hessian
容差。这个反例展示的是**充分界的保守性**：另一坐标给定存活时的终点分布有正常的
meander 极限，不能由上式反过来声称真实条件误差一定发散。

固定正初态和有限漂移下，$p>0$，提高 $a$ 会使 Gaussian 多项式矩尾趋零，
所以每个固定观测都存在足够大的截断半径。这不是任意小概率观测上统一使用 $a=10$
的保证。近奇异 $\Sigma$ 的 $T$ 范数及高维 $\chi_n$ 尾同样影响界的实用性。

## 7. 数值实现究竟闭合了什么

[bounds.py](bounds.py)实现一般维数 survival、一般 facet 的对称充分界、二维 ray 紧界，
以及 exact-body 假设下的导数传播；[checks.py](checks.py)使用独立高精度正积分及
六镜像真实连续吸收核核验。[协议](PROTOCOL.zh.md)先于这些数值结果固定。

以下边界保留：

- 当前 FP64 body 求积不是外向舍入的积分下界。因此，把其数值代入 $p_R$ 后得到的是
  “假定 body 精确”的径向尾影响估计，不能升级为整个求解器的形式证书。
- Bessel 级数截断、角点求积、有限精度矩运算仍有各自误差。原 v1 的端点失败与 v2
  的变量变换修复继续保留；本补充不改写那次实验。
- 本实现对严格为正却无法以 FP64 表示的尾值报错，避免把下溢零误报为严格零上界。
  它没有宣称任意大参数域的对数数值稳定性。
- 实际检查只覆盖冻结有限格点。它核验公式和实现的一致性，并不以网格代替上述数学证明，
  也不以这些局部似然界证明全网训练速度、任务准确率或无需 BP。

若以后给 body 积分另行建立包含谱尾与求积误差的可靠区间，则可将那部分误差与这里的
未归一化尾包络相加，再用正分母下界传播。那一步需要新的误差分析，当前结果没有代做。
