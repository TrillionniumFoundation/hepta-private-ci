# HCSN Pen Phase：瞬时单调性与八步掠过阈值反例

## 范围与来源

本文分析 [固定生产源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22e2aa9fac5d6c4aa230210d52a49c5645db86cc/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs) 对应的理想实数混合系统，沿用 [一状态基底归约](THEOREM_ZH.md) 的符号及源身份。结论是一个驱动层面的数学结果，不是数据集实验、实际 f32 反例或冻结 embedding 可达性的断言。

令步长 \(h=1/5\)、阈值 \(\theta=1/2\)、相位系数 \(\lambda=1/5\)、地板 \(\varepsilon=10^{-7}\)。每步驱动位于 \([3/20,37/20]\)，零初态下推进

\[
v'=d-v,\qquad f'=-f,
\]

并在到达阈值时执行 \(v\mapsto0, f\mapsto f+1\)。合法状态的输出为

\[
y=f+q+\lambda\psi_\varepsilon(q),\quad q=2v,\quad
\psi_\varepsilon(q)=\exp\!\left(4-\frac1{\max(q(1-q),\varepsilon)}\right).
\]

两个结果分别涉及瞬时输出函数和完整八步映射。前者严格单调，后者在整个合法驱动立方体上不具有全局 Lipschitz 性，甚至不是连续映射。泄漏基底 \(z=f+2v\) 的收缩，不能直接成为完整相位输出的收缩证明。

## 1. 瞬时输出对相位严格单调

定义 \(F(q)=q+\lambda\psi_\varepsilon(q)\)。在地板不活跃处，设 \(u=1/[q(1-q)]\ge4\)，则

\[
|\psi_\varepsilon'(q)|
=e^{4-u}u^{3/2}\sqrt{u-4}.
\]

该表达式在 \(u>4\) 的对数导数为

\[
-1+\frac{3}{2u}+\frac1{2(u-4)}.
\]

其唯一极大点是 \(u_*=3+\sqrt3\)，得到

\[
M=\sup_{q\in[0,1]\,: \psi_\varepsilon'(q)\text{ 存在}}|\psi_\varepsilon'(q)|
=e^{1-\sqrt3}(3+\sqrt3)^{3/2}\sqrt{\sqrt3-1}.
\tag{1}
\]

最大值在地板不活跃的区域取得。地板活跃区导数为零；两个接点处允许单侧导数不同。

可以不用小数近似得到 \(\lambda M<1\)。由
\(5/3<\sqrt3<7/4\)，

\[
(3+\sqrt3)^{3/2}\sqrt{\sqrt3-1}
<\sqrt{(19/4)^3(3/4)}
=\frac{\sqrt{20577}}{16}<9.
\]

又由 \(e^{2/3}>1+2/3+(2/3)^2/2=17/9\)，

\[
e^{1-\sqrt3}<e^{-2/3}<\frac9{17},
\qquad \lambda M<\frac{81}{85}<1.
\tag{2}
\]

因此对任意 \(0\le q_1<q_2\le1\)，

\[
\boxed{\frac4{85}(q_2-q_1)
\le F(q_2)-F(q_1)
\le\frac{166}{85}(q_2-q_1).}
\tag{3}
\]

证明只需在有限个光滑区间积分导数，再跨越连续的地板接点相加。这给出固定 \(f\) 时的瞬时单调性及双侧斜率界；它没有约束重置发生时刻对输入的敏感性。

## 2. 从零初态可达的八步反例

令 \(a=e^{-h}\)，固定

\[
\tau_A=\frac1{20},\qquad\tau_B=\frac3{20},
\qquad 0<\delta\le\frac1{100},\qquad d_\delta=\frac12+\delta.
\]

分别定义

\[
v_i=\frac12-\delta(e^{\tau_i}-1),\qquad
p_i=\frac{v_i}{1-a^2},\qquad i\in\{A,B\},
\]

以及八步驱动

\[
D_i(\delta)=(p_i,p_i,d_\delta,
\tfrac3{20},\tfrac3{20},\tfrac3{20},\tfrac3{20},\tfrac3{20}).
\tag{4}
\]

### 2.1 全部驱动与状态合法

利用前文已证的 \(2/3<e^{-2/5}<25/37\)，有
\(12/37<1-a^2<1/3\)。同时 \(e^{3/20}<e^{1/5}<5/4\)：最后一个不等式可由指数级数逐项小于几何级数得到。因此

\[
\frac{199}{400}<v_i<\frac12,
\qquad
\frac{597}{400}<p_i<\frac{37}{24}<\frac{37}{20}.
\]

这些驱动均处于合法区间。前两步电位单调上升，末值恰为 \(v_i<1/2\)，所以没有事件，且 \(f_2=0\)。

第 3 步首次到达阈值的时间严格等于

\[
\log\frac{d_\delta-v_i}{d_\delta-1/2}
=\log\frac{\delta e^{\tau_i}}{\delta}=\tau_i.
\tag{5}
\]

本步恰好一次事件。重置后的末电位为

\[
v_{3,i}=d_\delta(1-e^{-(h-\tau_i)})
<\frac{51}{100}\frac3{20}
=\frac{153}{2000}<\frac3{20}.
\]

其后五步驱动均为 \(3/20\)，电位从该值单调趋近 \(3/20\)，不会再到达阈值。

### 2.2 输入距离和基底距离趋于零

令 \(E=e^{\tau_B}-e^{\tau_A}>0\)。两条驱动仅前两项不同，故

\[
\|D_A(\delta)-D_B(\delta)\|_\infty
=\frac{\delta E}{1-a^2}\longrightarrow0.
\tag{6}
\]

第 2 步基底差为 \(z_{2,A}-z_{2,B}=2\delta E\)。之后驱动完全相同，泄漏基底递推给出

\[
z_{8,A}-z_{8,B}=2a^6\delta E\longrightarrow0.
\tag{7}
\]

### 2.3 完整输出差趋向严格正数

第 3 步相位为

\[
q_{3,i}(\delta)=2d_\delta(1-e^{-(h-\tau_i)}).
\]

后五步无重置，因此

\[
q_{8,i}(\delta)=\frac3{10}
+\left[q_{3,i}(\delta)-\frac3{10}\right]e^{-1}.
\tag{8}
\]

令

\[
Q_i=\lim_{\delta\downarrow0}q_{8,i}(\delta)
=\frac3{10}
+\left[1-e^{-(h-\tau_i)}-\frac3{10}\right]e^{-1}.
\]

由于 \(\tau_A<\tau_B\)，有
\(3/20<Q_B<Q_A<3/10<1/2\)。下界来自
\(e>2\) 及 \(q_{3,i}>0\)。这些相位的地板不活跃，且 \(\psi_\varepsilon\) 在此区间严格递增。于是

\[
C=\frac15\left[\psi_\varepsilon(Q_A)-\psi_\varepsilon(Q_B)\right]>0,
\]

\[
\boxed{\lim_{\delta\downarrow0}
\left[y_{8,A}(\delta)-y_{8,B}(\delta)\right]=C>0.}
\tag{9}
\]

结合式 (6)，不存在能覆盖全部这些合法输入的有限全局 Lipschitz 常数；映射也不是一致连续的。两条输入路径还共同收敛到合法输入

\[
D_0=\left(\frac{1/2}{1-e^{-2/5}},
\frac{1/2}{1-e^{-2/5}},\frac12,
\frac3{20},\frac3{20},\frac3{20},\frac3{20},\frac3{20}\right).
\]

同一点的两条趋近路径具有不同的末输出极限，故完整八步驱动映射在包含 \(D_0\) 的合法域上不连续。这个现象来自临界驱动附近事件时间的敏感性；瞬时输出在重置处连续，并不足以使有限时间解映射对驱动连续。

## 3. 对 stem 合同与实验的具体影响

一状态基底的稳定性定理仍成立。以上反例针对完整相位输出，说明不能把基底的 \(e^{-h}\) 收缩率直接用于其完整状态、特征或 readout。它也不否定其他 HCSN profile 的既有定理。

原生产实现每次从零开始；反例也从零开始并使用恰好八步，因而不是通过注入任意外部初态得到的。另一方面，本构造把驱动作为独立合法输入，尚未证明冻结坐标 embedding 能生成这些驱动，也没有声称固定 readout 一定保留末特征的差异。实际 f32 输入和参数是有限集合；本实数极限不构成已经观测到的 f32 故障。

下一步有两个不同的验收问题。固定模型消融应保留真实逐步状态和驱动，测量相位贡献及接近阈值的情况；如果某个生产合同需要统一输入扰动界，则必须另外证明其可达域与横截阈值的条件，或选择具有所需连续性的新动力学 profile。不能通过给基底收缩结论换一个名字来补齐该条件，也不能在未评估质量和成本前替换现有冻结模型。

本文没有执行训练、测试集评估、原生 HIA 调用或生产采用。它提供的是下一步数值合同必须处理的一个精确反例，以及瞬时相位映射可直接使用的斜率界。
