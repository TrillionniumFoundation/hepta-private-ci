# 严格正 margin 下的解析风险激活：有限维连续逼近

## 结论和限定

**结论成立。** 固定任意长度尺度 \(\ell>0\)。对任意紧集
\(K\subset\mathbb R^d\)，只要允许可调仿射 margin、任意有限宽度和
**带符号的实数线性读出**，所有隐藏 margin 在整个 K 上严格为正的网络
\[
u\longmapsto\sum_{i=1}^m c_iP_\ell(w_i^\mathsf Tu+b_i)
\]
在实连续函数空间 \(C(K)\) 的一致范数下稠密。

这里的 m、参数大小和构造精度可以随目标及容差改变。
这不是固定宽度、有限精度或优化效率保证；也不是无限分辨率算子、
任意长序列或 LLM 泛化结论。本备忘只有独立推导，没有新增数值实验。

非多项式激活与偏置在通用逼近中的作用属于经典结果，参见
[Leshno、Lin、Pinkus、Schocken（1993）的正式论文](https://www.sciencedirect.com/science/article/pii/S0893608005801315)，
Neural Networks 6(6):861–867，
DOI [10.1016/S0893-6080(05)80131-5](https://doi.org/10.1016/S0893-6080(05)80131-5)。
下文专门验证正 margin 约束，并推导显式有限差分余项；
不把这项受限域适配宣称为新的普遍 UAT，
也不把原论文的非受限表述直接当作正 margin 结论的证明。

## 1. 函数类与激活性质

令
\[
P_\ell(x)=2\bigl[(1-z^2)\Phi(-z)+z\phi(z)\bigr],
\qquad z=x/\ell>0,
\]
其中 \(\phi\) 与 \(\Phi\) 为标准正态密度和分布函数。
记 \(\mathcal H_+(K)\) 为上述所有有限线性组合，要求每个单元满足
\[
w_i^\mathsf Tu+b_i>0\quad\text{对每个 }u\in K.
\]
系数 \(c_i\in\mathbb R\) 没有符号限制，也没有预设统一范数上限。
每个 margin 连续；K 非空且紧时，严格正性还意味着该单元有正的最小 margin。
空集的结论平凡，下文取 K 非空。常数单元 \(w_i=0\) 被允许。

令 \(p(z)=P_\ell(\ell z)\)。对 \(z>0\)，分部积分给
\[
p(z)=2\int_z^\infty(t^2-z^2)\phi(t)\,dt>0.
\]
该表达式与题设公式一致，因为
\(\int_z^\infty t^2\phi(t)dt=z\phi(z)+\Phi(-z)\)。
同时直接求导得
\[
p'(z)=-4z\Phi(-z)<0,\qquad
P_\ell'(x)=-\frac{4z}{\ell}\Phi(-z).
\]
正态函数解析，所以 \(P_\ell\) 在正半轴实解析。
由 \(\Phi(-z)\le\phi(z)/z\) 及 Gaussian 尾衰减，可得
\(P_\ell(x)\to0\) 当 \(x\to+\infty\)。

因此 \(P_\ell\) 在正半轴不是多项式：
若它在那里等于一个多项式，该多项式在正无穷趋于零只能恒为零，
与严格正性矛盾。对每个整数 \(n\ge1\)，必存在 \(b_n>0\) 满足
\[
D_n:=P_\ell^{(n)}(b_n)\ne0.
\]
否则 n 阶导数在整个正半轴为零，会使该函数成为次数不超过 n−1 的多项式。
不同 n 可以使用不同偏置；这个存在性选择不提供数值良态保证。

## 2. n=0：常数可以精确表示

任选 \(b_0>0\)。由于 \(P_\ell(b_0)>0\)，
\[
1=\frac{P_\ell(0^\mathsf Tu+b_0)}{P_\ell(b_0)}.
\]
乘任意实数即得到任意常数。无需额外输出偏置，也无需取极限。
这处理了零次多项式，避免把后面的正阶公式用于 n=0 的空积分。

## 3. 正 margin 的有限差分构造

固定 \(n\ge1\) 与 \(w\in\mathbb R^d\)，记
\[
s(u)=w^\mathsf Tu,\qquad M=\max_{u\in K}|s(u)|<\infty.
\]
如果 M=0，则 \(s^n\) 恒为零，已属于 \(\mathcal H_+(K)\)。
以下取 M>0，选
\[
0<\varepsilon\le\frac{b_n}{2nM}.
\]
定义
\[
S_{n,\varepsilon,w}(u)=
\frac{1}{D_n\varepsilon^n}
\sum_{j=0}^n(-1)^{n-j}\binom nj
P_\ell\bigl(b_n+j\varepsilon w^\mathsf Tu\bigr).
\]

每个隐藏单元的参数为 \(w_j=j\varepsilon w,\ b_j=b_n\)，并满足
\[
\frac{b_n}{2}\le b_n+j\varepsilon w^\mathsf Tu
\le\frac{3b_n}{2}\qquad(u\in K,\ 0\le j\le n).
\]
因此整个构造严格位于正 margin 域，且有显式的正间隔。
它不需要 K 位于正象限，不需要 \(w^\mathsf Tu\ge0\)，
也不需要碰到 threshold。

### 3.1 负投影同样成立

对任意实数 h，只要积分经过的区间仍在正半轴，
\[
\Delta_h^nP_\ell(b)
=h^n\int_{[0,1]^n}
P_\ell^{(n)}\bigl(b+h(\theta_1+\cdots+\theta_n)\bigr)\,d\theta.
\]
这是把
\(P_\ell(b+h)-P_\ell(b)=h\int_0^1P_\ell'(b+\theta h)d\theta\)
迭代 n 次得到的恒等式。它对 h<0 保留了 h 的方向和奇偶符号，
所以不能把负投影排除在证明之外。

令 \(h=\varepsilon s(u)\)，即可写成
\[
S_{n,\varepsilon,w}(u)=s(u)^n
\int_{[0,1]^n}
\frac{P_\ell^{(n)}(b_n+\varepsilon s(u)S_\theta)}{D_n}\,d\theta,
\quad S_\theta=\sum_{r=1}^n\theta_r.
\]
s(u)=0 时有限差分和为零，公式也成立。
分母没有遗漏 n!：n 阶有限差分的首项就是
\(h^nP_\ell^{(n)}(b_n)\)。

### 3.2 显式一致余项

设
\[
L_n=\max_{x\in[b_n/2,\,3b_n/2]}
|P_\ell^{(n+1)}(x)|<\infty.
\]
利用中值不等式及
\(\int_{[0,1]^n}S_\theta\,d\theta=n/2\)，有
\[
\begin{aligned}
|S_{n,\varepsilon,w}(u)-s(u)^n|
&\le
\frac{\varepsilon |s(u)|^{n+1}L_n}{|D_n|}
\int_{[0,1]^n}S_\theta\,d\theta\\
&\le
\boxed{\frac{n\,\varepsilon\,M^{n+1}L_n}{2|D_n|}}.
\end{aligned}
\]
L_n 在预先固定的紧区间上取上界，因而不随 epsilon 变小而失控。
故 \(S_{n,\varepsilon,w}\to(w^\mathsf Tu)^n\) 在 K 上一致收敛，
且每个有限 epsilon 的网络都满足严格正 margin 条件。

## 4. 由线性形式的幂得到所有多项式

\(\mathcal H_+(K)\) 是实线性空间：相加时合并有限个隐藏单元，
乘实数时只改变读出系数，均不破坏 margin 条件。
因此其一致闭包也是闭线性空间。

对 \(n\ge1\)，极化恒等式给
\[
x_1\cdots x_n=
\frac{1}{2^n n!}
\sum_{\eta\in\{-1,1\}^n}
\left(\prod_{r=1}^n\eta_r\right)
\left(\sum_{r=1}^n\eta_rx_r\right)^n.
\]
其证明是展开右侧：对每个符号求和后，只有每个变量都出现奇数次的项保留；
总次数恰为 n，故每个变量只能出现一次，系数为 \(2^n n!\)。

对任意多重指标 alpha、\(|\alpha|=n\)，把上述变量按 alpha 的次数取成
坐标函数的重复拷贝，便把单项式 \(u^\alpha\) 表为有限个
\((w^\mathsf Tu)^n\) 的线性组合。由第 2–3 节，所有单项式，
进而所有实多项式在 K 上的限制，都属于
\(\overline{\mathcal H_+(K)}\)。

这里没有声称网络类本身对乘法封闭；
使用的是它的闭线性空间包含了多项式代数。

## 5. 任意紧集上的密度

实多项式在 K 上的限制构成包含常数的代数，并分离 K 中任意两点：
两点若不同，至少一个坐标函数取值不同。
实 Stone–Weierstrass 定理因而给出
\[
\overline{\mathbb R[u_1,\ldots,u_d]\big|_K}=C(K).
\]
结合上节，
\[
\boxed{\overline{\mathcal H_+(K)}=C(K).}
\]

这不要求 K 有内部、连通或凸；有限集、低维嵌入紧集也包含在内。
给定 f 与容差，先选一个多项式使误差小于容差的一半，
再把该多项式有限个幂函数项分别逼近，使总误差小于另一半。
每个项都有自己的合法 epsilon，合并后仍是有限网络，
并且所有隐藏 margin 在整个 K 上严格为正。

若 d=0，定义域至多是单点，常数构造已足够。
若 K 为空，则连续函数空间的逼近陈述平凡。

## 6. 有限维向量输出

设目标 \(F:K\to\mathbb R^p\) 连续，p 固定且有限。
逐坐标应用标量结论，再合并所有坐标使用的隐藏单元；
某个输出不使用的单元，其读出系数设为零。
于是得到一个共享有限隐藏层和带符号的矩阵读出。

若采用 Euclidean 输出误差，只需令各坐标误差小于
\(\eta/\sqrt p\)，就使向量误差小于 eta。
这个有限维拼接不改变任何单元的正 margin 条件，
也不要求不同输出独立设置互相冲突的隐藏域。

## 7. 为什么存在性不等于稳定训练

n 阶构造的读出系数为
\[
c_j=\frac{(-1)^{n-j}\binom nj}{D_n\varepsilon^n},
\quad
\sum_{j=0}^n|c_j|
=\boxed{\frac{2^n}{|D_n|\varepsilon^n}}.
\]
即使所有隐藏 margin 都保持在安全的正区间，
epsilon 很小时，读出仍可能依赖很大的带符号抵消。

假设每个激活值的绝对计算误差在 K 上不超过 delta，
暂把最终线性求和视为精确，则该构造的读出误差最多为
\[
\frac{2^n\delta}{|D_n|\varepsilon^n}.
\]
再加截断误差，得到
\[
\|\widehat S_{n,\varepsilon,w}-s^n\|_{\infty,K}
\le C_n\varepsilon+D_n^{\mathrm{err}}\delta\,\varepsilon^{-n},
\]
其中
\[
C_n=\frac{nM^{n+1}L_n}{2|P_\ell^{(n)}(b_n)|},
\qquad
D_n^{\mathrm{err}}=\frac{2^n}{|P_\ell^{(n)}(b_n)|}.
\]
若读出求和本身还有误差，其误差需另行加入。

这个上界说明**本证明的构造可能病态**：把 epsilon 继续减小会降低截断项，
却会放大激活误差。高阶导数在选定偏置处很小，也会恶化系数。
这不是所有 HCSN 实现的误差下界，也不证明实际训练必须采用这个构造。
本证明没有给出关于目标复杂度、宽度、系数范数或有限精度的高效统一界。

## 8. 对 encoder 问题的直接含义

对固定有限输入维度、固定长度或分辨率的输入表示，若输入限制在紧集，
目标 encoder 是连续的有限维映射，则“严格正 margin 的解析风险激活”
本身没有造成上述函数类的通用表达能力障碍。
这里甚至固定了同一个正长度尺度 ell，不需要训练它来完成存在性证明。

但将此结论应用到具体 Hepta 架构还需满足前提：
该架构至少应能实现本证明使用的可调仿射 margin 和带符号线性读出。
额外的共享边界、状态耦合、权重符号限制或容量限制不能被略去。

特别是：

- 若要求所有读出系数非负，本证明不成立；在没有额外读出自由度时，
  激活恒正，连负常数都不能逼近。
- 可调偏置是构造的一部分。不能删去偏置后继续直接引用此证明。
- 普通连续网络不因该定理就能在包含跳跃边界的紧集上，
  一致逼近任意不连续目标。连续 encoder 目标是明确前提。
- 固定分辨率、多模态特征向量可落在有限维设定；
  无限分辨率函数输入、任意长序列和统一跨维度结论需要不同的空间及定理。
- 对有限数据集的表示存在性不等于未见样本泛化。
  本证明不提供数据量、优化收敛、训练速度或相对 Transformer/SNN 的优势。
- 解析系数构造以已经得到的目标多项式为输入。
  它没有免费给出目标函数、多项式或隐藏神经元监督，
  因而不能据此宣称替代 BP 或直接训练全模态大模型。

本备忘的有限结论是：在明确的有限维、连续目标和带符号读出前提下，
严格正 margin 仍允许该解析激活构成稠密的编码函数类。
它补充的是表达能力依据，不是生产训练方案。
