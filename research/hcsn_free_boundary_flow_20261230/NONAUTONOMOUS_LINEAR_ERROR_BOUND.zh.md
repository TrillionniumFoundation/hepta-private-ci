# 仿射时间漂移首达—更新算子的显式实数一阶误差界

## 0. 结论、范围与冻结对象

本文给出固定仿射时间漂移原型的**连续对象与固定网格离散图之间的统一实数 \(O(h)\) 上界**，覆盖全部到达—释放三角域、续发流，以及 \(x,\sigma,a,b\) 四个参数的一阶切向。所有常数都由本文列出的有限四则运算、幂、指数及 \(\pi\) 明确计算；不留下未知函数的最大值作为“常数”。

这一推导没有运行科学计算，没有使用网格细化结果来替代证明，也没有修改旧源码、协议或数值结果。它补全源码 README 中尚未给出常数的条件性一致性分析。**这组通用常数很保守，不能提供当前四档网格的实用精度保证。** 第 9 节甚至仅用符号不等式证明：在 \(N=256\) 时，本文给出的某个流率误差上界表达式仍大于 \(10^{20}\)。这说的是所给上界的大小，不是实际误差的大小。

证明针对理想实数求值，不包含权重计算、指数函数、矩阵求解或反向传播的浮点误差，不构成 F64 包含界。固定 \(T,r,N\)；不对它们求导，不处理状态依赖漂移、人口固定点或有限随机 cell 的相关性。参数盒边界上的偏导是光滑公式的环境导数；可采用方向仍须满足参数盒约束。

对应冻结源：

| 文件 | SHA-256 |
| --- | --- |
| [operator.py](../../tools/hcsn/nonautonomous_linear_20261230/operator.py) | 2dc81578f95aa8964a986f07a68b824bd03892d09fffa94aa84ee6f62e5d4a91 |
| [reference.py](../../tools/hcsn/nonautonomous_linear_20261230/reference.py) | 49db3e7b5eda20d5d6ed9ff68191c29fc22ef5bb8291a3fe70673c7c76ecc24f |
| [README.md](../../tools/hcsn/nonautonomous_linear_20261230/README.md) | 756c6065fe1f19815f10d1749ba455f92aa3ab1e5bebeb4d1ff279514a4501a8 |

连续首达、日历时间 reset 和非自治更新的定义及可微性基础见 [NONAUTONOMOUS_RENEWAL.zh.md](NONAUTONOMOUS_RENEWAL.zh.md)。下文对这个受限仿射模型给出独立的显式估计。它是已知 Volterra、乘积积分和更新结构的具体误差分析，不主张新的普遍首达理论。

## 1. 连续对象与离散格式

固定

\[
T=2,\qquad r=\frac14,\qquad
x\in[1/4,1],\quad \sigma\in[1/2,1],\quad
a,b\in[-1/4,1/4],\qquad \mu(t)=a+\frac{bt}{T}.
\tag{1}
\]

从日历时刻 \(s\) 的位置 \(x\) 释放，首次触及零的密度记为 \(f(s,t)\)。规定 \(f(s,t)=0\) 当 \(t\le s\)。首次 spike 前没有不应期；每次 spike 后等待固定 \(r\)，再从同一 \(x\) 释放。

令 \(u=t-s\)、\(q=(t+s)/4\)、\(c=a+bq\)，并定义

\[
P(u,q)=\frac{1}{\sigma\sqrt{2\pi u}}
 \exp\!\left[-\frac{(x+cu)^2}{2\sigma^2u}\right],
\qquad H(u)=\frac xu-\frac{bu}{4},\qquad g(s,t)=H(u)P(u,q).
\tag{2}
\]

由源码 README 的 Fortet 边界密度消项，首达方程为

\[
f(s,t)=g(s,t)+\int_s^t L(v,t)f(s,v)\,dv,
\tag{3}
\]

\[
L(v,t)=\sqrt{t-v}\,\mathscr B(v,t),\qquad
\mathscr B(v,t)=\frac{b}{4\sigma}
 \phi\!\left[\left(a+b\frac{t+v}{4}\right)
             \frac{\sqrt{t-v}}{\sigma}\right].
\tag{4}
\]

这里 \(\phi\) 是标准正态密度；规则因子 \(\mathscr B\) 可以写成关于 \(v,t\) 的光滑指数。虽然 \(L_t\) 含可积的 \(1/\sqrt{t-v}\) 项，\(L\) 在对角处为零。

取 \(h=T/N\)、\(t_i=ih\)、\(R=r/h=N/8\)，公共入口仅允许 \(N=32,64,128,256\)。以下推导也适用于同一实数格式的其他对齐网格，不扩展当前 API 或执行范围。记

\[
F^h_{ij}\approx f(t_j,t_i),\qquad G_{ij}=g(t_j,t_i),
\]

两矩阵均在 \(i\le j\) 处为零。对 \(k<i\)，定义

\[
w_{ik}=\int_{t_k}^{t_{k+1}}\sqrt{t_i-v}\,dv
=\frac23\bigl[(t_i-t_k)^{3/2}-(t_i-t_{k+1})^{3/2}\bigr],
\]

\[
K^h_{ik}=w_{ik}\,\mathscr B(t_k+h/2,t_i),\qquad
(I-K^h)F^h=G.
\tag{5}
\]

也就是精确积分平方根权重、左端冻结 \(f\)、中点冻结规则因子。两个源码的不同权重求值方式表示同一个实数式 (5)，本文不估计它们各自的浮点舍入。

更新流满足

\[
J(t)=f(0,t)+\int_0^{(t-r)_+}f(s+r,t)J(s)\,ds.
\tag{6}
\]

当 \(t\le r\) 时积分解释为零。离散式为

\[
A^h_{ik}=
\begin{cases}
 hF^h_{i,k+R},&k+R\le N,\\
 0,&k+R>N,
\end{cases}
\qquad
(I-A^h)J^h=F^h_{\cdot0}.
\tag{7}
\]

因 \(F^h\) 的因果结构，只有 \(i>k+R\) 的元素可能非零。三个连续读出与离散读出为

\[
\begin{aligned}
M(T)&=\int_0^T J(t)\,dt,
& M^h&=h\sum_{i=0}^{N-1}J_i^h,\\
\mathcal F_1(T)&=\int_0^T f(0,t)\,dt,
& F1^h&=h\sum_{i=0}^{N-1}F^h_{i0},\\
\mathcal J_T&=J(T),
& JT^h&=J_N^h .
\end{aligned}
\tag{8}
\]

所有参数偏导 \(\partial_\theta\) 的 \(\theta\) 均逐个取自 \(\{x,\sigma,a,b\}\)，固定其余参数、\(T,r,N\)。下文对四个坐标使用同一组保守常数。

## 2. 源项的完全显式常数与对角平坦性

### 2.1 Gaussian 包络

在 (1) 的盒与整个三角域上，有 \(0<u\le2\)、\(0\le q\le1\)、\(|c|\le1/2\)。展开指数得到

\[
-\frac{(x+cu)^2}{2\sigma^2u}
=-\frac{x^2}{2\sigma^2u}-\frac{xc}{\sigma^2}
 -\frac{c^2u}{2\sigma^2}.
\]

因此

\[
|P(u,q)|\le 2e^2u^{-1/2}\exp[-1/(32u)].
\tag{9}
\]

这里用了 \(x^2/(2\sigma^2)\ge1/32\)、\(|xc|/\sigma^2\le2\)，并保守丢掉 \(1/\sqrt{2\pi}\)。有限次时间或参数微分只产生 \(u\) 的有限负幂乘这个指数，所以源项及本证明需要的混合导数在对角处均平坦延拓为零。

令 \(w=1/u\)。对任意非负系数多项式 \(Q(w)=\sum_k c_k w^k\)，定义有限数

\[
\mathcal S(Q)
=2e^2\sum_k c_k
 \left(\frac{32(k+1/2)}{e}\right)^{k+1/2}.
\tag{10}
\]

因为对 \(p\ge1/2\)，

\[
\sup_{0<u\le2}u^{-p}e^{-1/(32u)}
=\left(\frac{32p}{e}\right)^p,
\]

所以凡被 \(2e^2u^{-1/2}e^{-1/(32u)}Q(1/u)\) 控制的量，都被 \(\mathcal S(Q)\) 控制。式 (10) 只有有限项，不需要再求未知函数的上确界。

### 2.2 源项与混合导数多项式

下列非负系数多项式分别控制 \(H\)、\(H_u\)、任意 \(H_\theta\)、任意 \(H_{\theta u}\)：

\[
H_0=w+\frac18,\quad H_u^*=w^2+\frac1{16},\quad
H_1=w+\frac12,\quad H_{1u}=w^2+\frac14.
\tag{11}
\]

\(H_q=H_{\theta q}=0\)。记 \(\ell_\alpha=\partial_\alpha\log P\)。统一包络为

\[
L_u^*=2w^2+\frac12w+\frac12,\qquad L_q^*=2,
\]

\[
L_1=8w+14,\qquad L_{1u}=8w^2+2,\qquad L_{1q}=10.
\tag{12}
\]

它们依次控制 \(|\ell_u|,|\ell_q|,|\ell_\theta|,
|\ell_{\theta u}|,|\ell_{\theta q}|\)。为使常数可逐项核查，基础导数为

\[
\begin{aligned}
\ell_u&=-\frac1{2u}+\frac{x^2}{2\sigma^2u^2}
                     -\frac{c^2}{2\sigma^2},
&\ell_q&=-\frac{b(x+cu)}{\sigma^2},\\
\ell_x&=-\frac{x+cu}{\sigma^2u},
&\ell_\sigma&=-\frac1\sigma+\frac{(x+cu)^2}{\sigma^3u},\\
\ell_a&=-\frac{x+cu}{\sigma^2},
&\ell_b&=-\frac{q(x+cu)}{\sigma^2}.
\end{aligned}
\tag{13}
\]

四个坐标对应的混合导数绝对值可分别用下表控制：

| 坐标 \(\theta\) | \(|\ell_{\theta u}|\) | \(|\ell_{\theta q}|\) |
| --- | ---: | ---: |
| \(x\) | \(4w^2\) | \(1\) |
| \(\sigma\) | \(8w^2+2\) | \(8\) |
| \(a\) | \(2\) | \(2\) |
| \(b\) | \(2\) | \(10\) |

定义多项式

\[
\begin{aligned}
Q_0&=H_0,\\
Q_1&=H_1+H_0L_1,\\
Q_u&=H_u^*+H_0L_u^*,\qquad Q_q=2H_0,\\
Q_{1u}&=H_{1u}+H_1L_u^*+H_u^*L_1
            +H_0(L_{1u}+L_1L_u^*),\\
Q_{1q}&=2H_1+H_0(10+2L_1).
\end{aligned}
\tag{14}
\]

最后设

\[
G_0=\mathcal S(Q_0),\qquad G_\theta=\mathcal S(Q_1),
\]

\[
G_t=\mathcal S(Q_u)+\frac14\mathcal S(Q_q),\qquad
G_{\theta t}=\mathcal S(Q_{1u})+\frac14\mathcal S(Q_{1q}).
\tag{15}
\]

由于在固定另一时间变量时
\(\partial_t=\partial_u+\tfrac14\partial_q\)、
\(\partial_s=-\partial_u+\tfrac14\partial_q\)，有

\[
\begin{gathered}
|g|\le G_0,\quad |g_\theta|\le G_\theta,\quad
|g_t|,|g_s|\le G_t,\\
|g_{\theta t}|,|g_{\theta s}|\le G_{\theta t}.
\end{gathered}
\tag{16}
\]

这是对四个坐标和全闭三角域的统一界。特别地，(14) 中的乘积项来自实际混合微分，没有通过对某个前向误差不等式求导来得到。

## 3. 核及其参数—时间混合导数

设 \(c_0=1/\sqrt{2\pi}\)、\(u=t-v\)、\(A=a+b(t+v)/4\)，写成

\[
\mathscr B=\frac{b}{4\sigma}\psi,\qquad
\psi=c_0e^E,\qquad E=-\frac{A^2u}{2\sigma^2}.
\tag{17}
\]

在整个参数盒与三角域上，\(|A|\le1/2\)、\(u\le2\)、\(E\le0\)。对 \(\eta=v\) 或 \(t\)，直接微分给出

\[
|E_\eta|\le\frac34,\qquad
|E_\theta|\le4,\qquad
|E_{\theta\eta}|\le\frac72.
\tag{18}
\]

例如
\(E_v=A^2/(2\sigma^2)-Abu/(4\sigma^2)\)、
\(E_t=-A^2/(2\sigma^2)-Abu/(4\sigma^2)\)。
参数—时间混合导数在 \(x,\sigma,a,b\) 四个坐标上分别可用
\(0,3,5/2,7/2\) 控制。故

\[
|\psi|\le c_0,\quad |\psi_\eta|\le\frac34c_0,\quad
|\psi_\theta|\le4c_0,\quad
|\psi_{\theta\eta}|\le\frac{13}{2}c_0.
\tag{19}
\]

系数 \(|b/(4\sigma)|\le1/8\)，其任一参数偏导的绝对值不超过 \(1/2\)，并且该系数与 \(v,t\) 无关。定义

\[
\beta_0=\frac{c_0}{8},\qquad
\beta_\theta=c_0,\qquad
\beta_v=\frac{3c_0}{32},\qquad
\beta_{\theta v}=\frac{19c_0}{16}.
\tag{20}
\]

于是

\[
|\mathscr B|\le\beta_0,\quad
|\mathscr B_\theta|\le\beta_\theta,\quad
|\mathscr B_v|,|\mathscr B_t|\le\beta_v,\quad
|\mathscr B_{\theta v}|,|\mathscr B_{\theta t}|
 \le\beta_{\theta v}.
\tag{21}
\]

设

\[
W_0=\frac23T^{3/2}=\frac{4\sqrt2}{3},\qquad
q_0=W_0\beta_0=\frac1{6\sqrt\pi}<\frac1{10},\qquad
q_\theta=W_0\beta_\theta=\frac4{3\sqrt\pi}.
\tag{22}
\]

连续积分算子
\((Vf)(s,t)=\int_s^t L(v,t)f(s,v)\,dv\)
在三角域的 supremum 范数下满足
\(\|V\|\le q_0\)、\(\|V_\theta\|\le q_\theta\)。
因为 (5) 的权重正且精确积分，离散绝对行和范数也满足

\[
\|K^h\|_\infty\le q_0,\qquad
\|K^h_\theta\|_\infty\le q_\theta.
\tag{23}
\]

这些是核的绝对范数，不要求 \(b\) 或矩阵元素非负。

对到达时间的导数，

\[
L_t(v,t)=\frac{\mathscr B(v,t)}{2\sqrt{t-v}}
       +\sqrt{t-v}\,\mathscr B_t(v,t).
\]

两个项都可积，因而

\[
\sup_{0\le s\le t\le T}\int_s^t |L_t(v,t)|\,dv
 \le d_0:=\sqrt T\,\beta_0+W_0\beta_v
 =\frac1{4\sqrt\pi},
\]

\[
\sup_{0\le s\le t\le T}\int_s^t |L_{\theta t}(v,t)|\,dv
 \le d_\theta:=\sqrt T\,\beta_\theta+W_0\beta_{\theta v}
 =\frac{31}{12\sqrt\pi}.
\tag{24}
\]

上限微分的边界项为零，因为 \(L(t,t)=L_\theta(t,t)=0\)；不能把 \(L_t\) 本身当作无奇异的闭三角域连续核。

## 4. 全三角域正则性与统一密度界

置 \(z_0=(1-q_0)^{-1}\)，并定义

\[
\begin{aligned}
B_0&=z_0G_0,\\
B_\theta&=z_0(G_\theta+q_\theta B_0),\\
B_t&=G_t+d_0B_0,\qquad B_s=z_0G_t,\\
B_{\theta t}&=G_{\theta t}+d_\theta B_0+d_0B_\theta,\\
B_{\theta s}&=z_0(G_{\theta t}+q_\theta B_s).
\end{aligned}
\tag{25}
\]

这些常数均不依赖 \(h,N\) 或参数盒内所选点。它们分别给出

\[
\begin{gathered}
\|f\|_\infty\le B_0,\quad
\|f_\theta\|_\infty\le B_\theta,\quad
\|f_t\|_\infty\le B_t,\quad
\|f_s\|_\infty\le B_s,\\
\|f_{\theta t}\|_\infty\le B_{\theta t},\quad
\|f_{\theta s}\|_\infty\le B_{\theta s}.
\end{gathered}
\tag{26}
\]

这里所有函数范数都在 \(0\le s\le t\le T\) 上取值，对角处用零延拓。

### 正则性与估计的证明

首先，\(V\) 在连续三角域函数空间上范数小于 1，因此 (3) 由一致收敛的 Neumann 级数唯一解出。第 2 节的源项平坦性、规则因子 (21) 与有界逆，使得四个参数的一阶微分可在该空间中进行：

\[
f_\theta=g_\theta+V_\theta f+Vf_\theta.
\tag{27}
\]

由 (16)、(22) 立即得到 (25) 前两项。核和源项在每个参数点的正 \(x,\sigma\) 邻域中都保持所需光滑性，所以盒边界处也有上述环境偏导。

到达时间微分只作用于源项、核和积分上限，不作用于积分中的 \(f(s,v)\)。使用 (24) 得

\[
f_t(s,t)=g_t(s,t)+\int_s^t L_t(v,t)f(s,v)\,dv.
\tag{28}
\]

释放时间微分的下限项含 \(f(s,s)=0\)，因此

\[
f_s=g_s+Vf_s.
\tag{29}
\]

同理，

\[
f_{\theta t}(s,t)=g_{\theta t}(s,t)
 +\int_s^t L_{\theta t}(v,t)f(s,v)\,dv
 +\int_s^t L_t(v,t)f_\theta(s,v)\,dv,
\]

\[
f_{\theta s}=g_{\theta s}+V_\theta f_s+Vf_{\theta s}.
\tag{30}
\]

式 (28)–(30) 给出 (25) 的其余四项，不存在未界定的高阶时间导数。

为说明这里不是先假定所需正则性：可以先在截去对角的小三角域内微分 Picard 迭代，再使用 (9)、(21)、(24) 的统一可积包络及 \(\|V\|<1\) 取极限。也可以先由 (28) 的可积核直接得到到达时间导数，再对释放时间的差商使用 (29) 的有界逆。对角附近的 \(g,g_\theta,g_t,g_s,g_{\theta t},g_{\theta s}\) 一致趋零；小时间宽度内 \(V\) 的范数为 \(O(u^{3/2})\)，而 (24) 的对应局部积分为 \(O(\sqrt u)\)。故所得 \(f,f_\theta,f_t,f_s,f_{\theta t},f_{\theta s}\) 也连续延拓至对角，且值均为零。释放时间差商可能出现的短下限区间项由这一平坦性趋零，不产生漏掉的边界 forcing。

相同的逆范数估计用于 (5) 以及其真实离散参数微分，得到

\[
\max_{ij}|F^h_{ij}|\le B_0,\qquad
\max_{ij}|F^h_{\theta,ij}|\le B_\theta.
\tag{31}
\]

(31) 是最大元素界，不是整个 \(F^h\) 的绝对行和界。

## 5. 首达乘积积分误差及四个切向

固定一个释放格点 \(s=t_j\) 和到达格点 \(t=t_i\)。在 cell
\([t_k,t_{k+1}]\) 上，精确 integrand 与 (5) 的差可分解为

\[
\begin{aligned}
&\mathscr B(v,t)f(s,v)
-\mathscr B(t_k+h/2,t)f(s,t_k)\\
&=\mathscr B(v,t)\,[f(s,v)-f(s,t_k)]\\
&\quad+[\mathscr B(v,t)-\mathscr B(t_k+h/2,t)]f(s,t_k).
\end{aligned}
\]

因此绝对值不超过
\(h(\beta_0 B_t+\beta_v B_0/2)\)。
乘上精确平方根权重并求和，定义

\[
R_0=W_0\left(\beta_0B_t+\frac12\beta_vB_0\right),
\tag{32}
\]

得到所有起点和终点共同的积分残差界 \(hR_0\)。第一项来自左端 \(f\)，第二项来自规则因子中点；后者取中点不会消除前者的一阶误差。

对参数微分后的精确 integrand
\(\mathscr B_\theta f+\mathscr B f_\theta\)
分别使用同一 cell 分解，定义

\[
R_\theta=W_0\left(
 \beta_\theta B_t+\frac12\beta_{\theta v}B_0
 +\beta_0B_{\theta t}+\frac12\beta_vB_\theta
 \right).
\tag{33}
\]

于是微分后积分残差统一不超过 \(hR_\theta\)。这里直接估计了微分后的积分表达式，不是对 \(hR_0\) 求参数导数。

令 \(F^c_{ij}=f(t_j,t_i)\)，\(e_F=F^c-F^h\)；
同样定义 \(e_{F\theta}\)。按各列使用矩阵 \(\infty\) 范数，有

\[
(I-K^h)e_F=\rho_0,\qquad
(I-K^h)e_{F\theta}=\rho_\theta+K^h_\theta e_F,
\tag{34}
\]

其中每列的 \(\rho_0,\rho_\theta\) 分别不超过 \(hR_0,hR_\theta\)。第二式中的 \(K^h_\theta e_F\) 必须保留。

定义

\[
C_F=z_0R_0,\qquad
C_{F\theta}=z_0(R_\theta+q_\theta C_F).
\tag{35}
\]

于是全到达—释放三角域同时满足

\[
\boxed{\ 
 \max_{ij}|F^c_{ij}-F^h_{ij}|\le hC_F,\qquad
 \max_{ij}|F^c_{\theta,ij}-F^h_{\theta,ij}|
     \le hC_{F\theta}.\ }
\tag{36}
\]

四个坐标都适用同一 \(C_{F\theta}\)，包括 \(b=0\)；核在该点的值为零，不代表 \(K_b^h\) 为零。

## 6. 连续更新流：只在真实概率核上使用质量界

设 \(\kappa=\lceil T/r\rceil=8\)。由于每次活动等待严格为正、首次 spike 前没有不应期，有限窗内事件数 \(N_T\le8\)。令第 \(n\) 次事件的日历时间密度为 \(j_n(t)\)。非自治情形仍可按上一次事件时间条件化，但不能替换成恒漂移的距离相加公式。更新算子记为

\[
(\mathcal R u)(t)
=\int_0^{(t-r)_+} f(s+r,t)u(s)\,ds.
\tag{37}
\]

时间支持给出 \(\mathcal R^8=0\)，故
\(J=\sum_{n=1}^8 j_n=\sum_{\ell=0}^7\mathcal R^\ell f(0,\cdot)\)。
对真实首达核，\(f\ge0\)，且每个释放时刻之后的有限窗命中概率不超过 1。因此

\[
\|\mathcal R\|_{L^1\to L^1}\le1,\qquad
\int_0^T J(t)\,dt=\mathbb E N_T\le\kappa.
\tag{38}
\]

每个 \(j_n\) 的总质量不超过 1。由条件化表示和 \(f\le B_0\)，每个 \(j_n(t)\le B_0\)，于是可取

\[
B_J=\kappa B_0,\qquad \|J\|_\infty\le B_J.
\tag{39}
\]

这比对连续 \(J\) 使用 \((TB_0)^7\) 的绝对逆界更紧。下面不会把 (38) 自动转移给离散矩阵。

微分 (6) 得

\[
J_\theta=f_\theta(0,\cdot)
       +\mathcal R_\theta J+\mathcal R J_\theta.
\tag{40}
\]

因为
\(\|\mathcal R_\theta J\|_1\le T B_\theta\|J\|_1\)，
且由 (38) 得
\(\|(I-\mathcal R)^{-1}\|_{L^1\to L^1}\le\kappa\)，所以

\[
L_{J\theta}:=\kappa(\kappa+1)T B_\theta=144B_\theta
\quad\Longrightarrow\quad
\|J_\theta\|_1\le L_{J\theta}.
\tag{41}
\]

再回到 (40)，逐点使用 \(\|J\|_1\le\kappa\)，得到

\[
B_{J\theta}:=(\kappa+1)B_\theta+B_0L_{J\theta},
\qquad
\|J_\theta\|_\infty\le B_{J\theta}.
\tag{42}
\]

上端边界项含 \(f(t,t)=f_\theta(t,t)=0\)。对到达时刻微分：

\[
\begin{aligned}
J'(t)&=f_t(0,t)
 +\int_0^{(t-r)_+}f_t(s+r,t)J(s)\,ds,\\
J_\theta'(t)&=f_{\theta t}(0,t)
 +\int_0^{(t-r)_+}f_{\theta t}(s+r,t)J(s)\,ds\\
&\quad+\int_0^{(t-r)_+}f_t(s+r,t)J_\theta(s)\,ds.
\end{aligned}
\tag{43}
\]

因此

\[
B_{Jt}:=(\kappa+1)B_t,\qquad
B_{J\theta t}:=(\kappa+1)B_{\theta t}+B_tL_{J\theta}
\tag{44}
\]

分别控制 \(\|J'\|_\infty,\|J_\theta'\|_\infty\)。源项对角平坦和积分核的对角零使这些导数跨 \(t=r,2r,\ldots,T\) 仍连续；不存在必须另算的瞬时质量原子。

式 (38)–(44) 使用的是连续模型的真实首达概率及更新结构。对于可能带符号的离散近似 \(F^h,J^h\)，本文不假设相同的概率质量界。

## 7. 离散更新逆、积分残差与切向误差

### 7.1 有限幂逆

由 (31)，定义

\[
D=TB_0,\qquad D_\theta=TB_\theta,\qquad
S_D=\sum_{\ell=0}^{7}D^\ell .
\tag{45}
\]

则 \(\|A^h\|_\infty\le D\)、
\(\|A^h_\theta\|_\infty\le D_\theta\)。
每个非零因子至少跨过 \(R+1\) 个格点；八个因子需要跨过
\(8(R+1)>N\) 个格点，因此

\[
(A^h)^8=0,\qquad
(I-A^h)^{-1}=\sum_{\ell=0}^{7}(A^h)^\ell,\qquad
\|(I-A^h)^{-1}\|_\infty\le S_D.
\tag{46}
\]

不要求 \(D<1\)，也不要求 \(A^h\) 非负。式 (46) 是 \(h\) 无关的有限界，但可能很大。

令 \(A^c_{ik}=h f(t_k+r,t_i)\)，以相同因果零和截断列定义。由 (36)，

\[
\|A^c-A^h\|_\infty\le ThC_F,\qquad
\|A^c_\theta-A^h_\theta\|_\infty\le ThC_{F\theta}.
\tag{47}
\]

### 7.2 左矩形更新残差

在给定到达时刻 \(t_i\) 下，对积分变量 \(s\)，

\[
\frac d{ds}\{f(s+r,t_i)J(s)\}
=f_s(s+r,t_i)J(s)+f(s+r,t_i)J'(s).
\]

因为 \(r/h=R\) 为整数，更新积分端点与网格对齐，没有额外的残余 cell。每个 cell 的左矩形误差不超过
\(h^2\sup|\partial_s(\cdot)|/2\)。定义

\[
Q_J=\frac T2(B_sB_J+B_0B_{Jt}),
\tag{48}
\]

则原更新积分残差不超过 \(hQ_J\)。

参数微分后的 integrand 为
\(f_\theta(s+r,t_i)J(s)+f(s+r,t_i)J_\theta(s)\)。
对 \(s\) 微分有四项，定义

\[
Q_{J\theta}=\frac T2\left(
 B_{\theta s}B_J+B_\theta B_{Jt}
 +B_sB_{J\theta}+B_0B_{J\theta t}\right).
\tag{49}
\]

相应积分残差不超过 \(hQ_{J\theta}\)。这直接控制混合时间—参数导数，未把前向积分误差的上界当作可微函数。

### 7.3 更新流与参数切向

令 \(J^c_i=J(t_i)\)，\(e_J=J^c-J^h\)，并令
\(f_0^c=F^c_{\cdot0}\)、\(f_0^h=F^h_{\cdot0}\)。
按
\(J^c=f_0^c+A^cJ^c+\rho_J\)
定义残差，则

\[
(I-A^h)e_J=(f_0^c-f_0^h)+(A^c-A^h)J^c+\rho_J.
\tag{50}
\]

定义

\[
C_J=S_D\bigl[(1+TB_J)C_F+Q_J\bigr].
\tag{51}
\]

由 (36)、(46)–(50) 得 \(\|e_J\|_\infty\le hC_J\)。

参数切向的精确误差恒等式是

\[
\begin{aligned}
(I-A^h)e_{J\theta}
={}&(f_{\theta0}^c-f_{\theta0}^h)
 +(A^c_\theta-A^h_\theta)J^c
 +A^h_\theta e_J\\
 &+(A^c-A^h)J_\theta^c+\rho_{J\theta}.
\end{aligned}
\tag{52}
\]

其中 \(e_{J\theta}=J_\theta^c-J_\theta^h\)。
特别需要保留 \(A_\theta^he_J\) 以及
\((A^c-A^h)J_\theta^c\)；只控制右端源项偏导是不完整的。

定义

\[
C_{J\theta}=S_D\bigl[
 (1+TB_J)C_{F\theta}
 +D_\theta C_J
 +T B_{J\theta}C_F
 +Q_{J\theta}\bigr].
\tag{53}
\]

于是四个参数均满足

\[
\boxed{\ 
 \max_i|J(t_i)-J_i^h|\le hC_J,\qquad
 \max_i|J_\theta(t_i)-J_{\theta,i}^h|\le hC_{J\theta}.\ }
\tag{54}
\]

这里对 \(J^c,J_\theta^c\) 使用连续界，对离散误差传播使用 (46)；两者的适用对象没有混用。

## 8. 三读出及四坐标梯度的统一一阶结论

把 (36)、(54) 与最后一层左矩形误差相加，得到

\[
\boxed{
\begin{aligned}
|M^h-M(T)|&\le h\left(TC_J+\frac T2B_{Jt}\right),\\
|F1^h-\mathcal F_1(T)|&\le h\left(TC_F+\frac T2B_t\right),\\
|JT^h-\mathcal J_T|&\le hC_J.
\end{aligned}}
\tag{55}
\]

对每个 \(\theta\in\{x,\sigma,a,b\}\)，

\[
\boxed{
\begin{aligned}
|\partial_\theta M^h-\partial_\theta M(T)|
 &\le h\left(TC_{J\theta}+\frac T2B_{J\theta t}\right),\\
|\partial_\theta F1^h-\partial_\theta\mathcal F_1(T)|
 &\le h\left(TC_{F\theta}+\frac T2B_{\theta t}\right),\\
|\partial_\theta JT^h-\partial_\theta\mathcal J_T|
 &\le hC_{J\theta}.
\end{aligned}}
\tag{56}
\]

各行右侧相同常数也控制对应四维梯度误差的 \(\infty\) 范数。对某个固定方向 \(\delta\theta\in\mathbb R^4\)，相应方向导数误差至多为该行右侧乘 \(\|\delta\theta\|_1\)。盒边界处应另外检查这一方向的物理可行性，误差公式本身不实施投影或裁剪。

从 (10)–(15)、(20)–(25)、(32)–(35)、(39)–(45)、(48)–(53) 顺序代入即可得到所有数值常数。没有未确定的 \(f,J\) 或其导数上确界；也不依赖当前数值资格是否通过。固定对齐网格族上，这些常数均与 \(N\) 无关，因而给出统一一阶前向与四坐标切向误差结论。

该结论针对求解完整离散方程后的精确偏导。它与独立解析参考及 Torch 图所表达的固定离散数学对象对应；普通 F64 计算得到的读出与梯度还需要另加其计算误差，本文未给这部分包含界。

## 9. 保守程度、已闭合与未闭合范围

### 9.1 不做数值实验也能看出本界不实用

这些明确常数的主要损失来自 Gaussian 源项的粗包络，以及只按绝对范数控制离散 reset 逆。可以仅用符号不等式下界本文的上界表达式，展示其保守程度。

由 (10)、(14)，

\[
G_0=\mathcal S(w+1/8)
>2e^2(48/e)^{3/2}
=2\sqrt e\,48^{3/2}>576.
\]

故 \(B_0=z_0G_0>576\)，
\(D=2B_0>1152>1000\)，从而 \(S_D\ge D^7>10^{21}\)。
又由 (32)，

\[
R_0\ge\frac{W_0\beta_v}{2}B_0
=\frac{B_0}{16\sqrt\pi}>\frac{B_0}{32}>18,
\]

所以 \(C_F=z_0R_0>18\)、
\(C_J\ge S_DC_F>18\times10^{21}\)。
在最细允许网格 \(N=256\)、\(h=1/128\) 下，

\[
hC_J>10^{20}.
\tag{57}
\]

式 (57) 是**本文给出的误差上界公式自身的下界**，绝不是实际误差的下界；它与实际读出可能很准确完全相容。由于较粗网格的 \(h\) 更大，四档公共网格都不能从这套常数得到小误差保证。这一事实也不否定网格细化的一阶性质：一阶性质要求常数有限且与 \(h\) 无关，不要求该常数在当前预算下有用。

### 9.2 实际完成的理论增量

本稿闭合的是下列受限推导：

- 在整个紧参数盒上，源项与四参数混合时间导数有无未知上确界的有限显式包络。
- 平方根核的规则因子、可积到达导数及参数—时间混合项有统一常数。
- 全到达—释放三角的首达密度与切向，包含对角延拓和释放时间导数，有完整正则性及误差控制。
- 参数误差递推保留 \(K_\theta e_F\)、\(A_\theta e_J\) 和首达误差乘连续切向的项。
- 真实连续更新流使用最多 8 次事件、\(L^1\) 质量和有限更新逆；离散系统只使用已证明的有限幂绝对范数逆。
- M、F1、JT 及其四坐标偏导都有明确的实数一阶上界。

尚未闭合的是**足够紧的实用误差控制**和**包含实际浮点求值的上下界**。改善这些内容可能需要更紧的源项与导数估计、对离散核正性/质量的独立证明，或严格控制每一步算术误差；本文没有声称已完成这些工作，也没有为此修改算子或增加实验。

本稿不证明训练优势，不比较网络架构，不把离散 BP 与参考一致性替代连续梯度误差分析，也不把这个外给仿射漂移特例推广成任意历史相关闭环的已实现算法。
