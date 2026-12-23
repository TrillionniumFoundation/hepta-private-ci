# 持续 Hepta 状态：有界输入、连续能量界与固定 RK4 的离散界

## 对象与实现对应

本文讨论已固定的两坐标 PhaseCell 及其分层 sample-and-hold 网络，给持续传递完整物理状态的接口提供数学依据。每个单元状态为 \(z=(x,v)\)，生成步骤之间保留全部单元的两坐标。新输入通过 \(U_0u+b_0\) 进入第一层，后续层在每个宏步按升序读取前层的当前端点 \(x-b\)，并在本层 RK4 子步中保持驱动。

使用的原参考源码不变：

| 源码 | SHA256 |
|---|---|
| fixed_upper.py | 7c8abb00d3866557b075c53c71d35490f0c39e2d1873ba71246d4d9b87749cb3 |
| phase.py | 7d275ca50c91f4e42291e4e054ec260c218c1afb223a1efe756faf95c3e0dc00 |
| network.py | bf34cde28e1350e6a30cc4b24cfa3ba1f8d418f29ec6be223c89bb87260b0b0f |

这一定义是分层数值系统：各层内部有连续向量场，每个宏步按指定顺序执行。它不等于同时积分所有层的连续ODE。PhaseCell把区间两端的通道值作常数延拓，得到全局C1通道；穿过端点没有first-passage事件、离散reset或不应期队列。这些事件机制属于另外的动力学合同。

## 1. 单单元的有界输入能量估计

记固定物理参数 \(d,\epsilon,\gamma>0\)、Call权重 \(r\ge0\)、Risk权重 \(w\ge0\)。在每一段保持驱动的区间内，

\[
\dot x=F(t,x)-dx-v,\qquad
\dot v=\epsilon(x-\gamma v),\qquad
F(t,x)=a(t)-r\,c(x)-w\,p(x).
\]

参考实现满足 \(0\le c(x)\le1\) 与 \(0\le p(x)\le A_p\)，其中 \(A_p\) 是已固定的 risk_amplitude。若驱动满足 \(|a(t)|\le D\)，则可取

\[
|F(t,x)|\le B:=D+r+wA_p
\]

而无需假设轨迹始终位于通道内区间。端点外的常数延拓仍保持这个界。

令

\[
V(x,v)=\frac12(\epsilon x^2+v^2).
\]

交叉项恰好抵消，因此

\[
\dot V=-\epsilon d x^2-\epsilon\gamma v^2+\epsilon xF.
\]

利用 \(|xF|\le d x^2/2+B^2/(2d)\)，得到

\[
\dot V\le-\frac{\epsilon d}{2}x^2-\epsilon\gamma v^2+
\frac{\epsilon B^2}{2d}
\le-\alpha V+\frac{\epsilon B^2}{2d},
\quad
\alpha=\min\{d,2\epsilon\gamma\}>0.
\]

于是对所有存在的前向时刻，

\[
V(t)\le e^{-\alpha t}V(0)+
\frac{\epsilon B^2}{2d\alpha}(1-e^{-\alpha t}).
\]

通道全局C1且有界，线性部分增长至多线性；配合这条能量界，有限初值和有界驱动的连续解不存在有限时间爆破。驱动分段保持时，估计逐段成立并拼接。

这是前向有界性结论。它不要求唯一平衡点，也不推出两个不同初值的轨迹距离收缩；有界非线性反馈仍可产生振荡。

## 2. 分层网络与有界公开反馈

第一层采用有界标量输入 \(u=\tanh(w_f^\top f+b_f)\)，因此 \(|u|\le1\)。固定参数盒给出每个第一层单元的有限驱动上界

\[
D_{0,j}\le |U_{0,j}|+|b_{0,j}|.
\]

假设前一层已获得全时间坐标界 \(|x_{\ell-1,k}|\le X_{\ell-1,k}\)。后续层使用当前端点margin，其驱动满足

\[
D_{\ell,j}\le
\sum_k |U_{\ell,jk}|
\bigl(X_{\ell-1,k}+|b_{\ell-1,k}^{\mathrm{boundary}}|\bigr)
+|b_{\ell,j}^{\mathrm{affine}}|.
\]

对层数归纳即可得到有限前向界。虽然标量输入由旧状态和公开观测构造，只要tanh输出有界，这个论证仍可使用；它不把44维公开特征压缩为一维后称作信息充分。

固定参数盒必须有统一上界。若每步更换模型参数，使用所有允许参数的统一驱动界才可以沿用同一结论；更换物理矩阵还需要重新验证下面的离散收缩条件。

## 3. RK4：稳定线性部分加有界非线性驱动

连续方程有界并不自动保证任意步长的显式积分稳定。对每个单元写

\[
\dot z=Az+g(z,t),\qquad
A=\begin{pmatrix}-d&-1\\ \epsilon&-\epsilon\gamma\end{pmatrix},
\quad g=(F,0)^\top.
\]

一个经典RK4子步长度为 \(h\)，四个阶段分别取 \(g_1,\dots,g_4\)。直接展开其既定执行表达式：

\[
z^+=R(hA)z+\frac h6
\left[
\left(I+hA+\frac{h^2A^2}{2}+\frac{h^3A^3}{4}\right)g_1
+\left(2I+hA+\frac{h^2A^2}{2}\right)g_2
+(2I+hA)g_3+g_4
\right],
\]

其中 \(R(Z)=I+Z+Z^2/2+Z^3/6+Z^4/24\)。

在任一诱导范数中，若 \(\|R(hA)\|\le q<1\)、\(\|A\|\le a\)、所有阶段 \(\|g_i\|\le G\)，则

\[
\|z^+\|\le q\|z\|+C_h(a)G,\qquad
C_h(a)=h\left(1+\frac{ha}{2}+\frac{h^2a^2}{6}+\frac{h^3a^3}{24}\right).
\]

迭代后

\[
\|z_n\|\le q^n\|z_0\|+
\frac{C_h(a)G}{1-q}(1-q^n)
\le\max\left\{\|z_0\|,\frac{C_h(a)G}{1-q}\right\}.
\]

此式对依赖阶段状态的非线性 \(g_i\) 仍成立，因为推导只使用逐阶段的统一幅度界。这里的q是**线性RK4多项式的范数**，不是完整非线性更新映射的Lipschitz常数，不能拿它证明梯度收缩。

## 4. 当前默认物理参数的显式可核验界

默认 \(d=\epsilon=1/10,\gamma=1\)，每宏步 \(dt=1/10\)，两个RK4子步，所以 \(h=1/20\)。在加权能量范数

\[
\|z\|_P=\sqrt{z^\top Pz},\qquad P=\operatorname{diag}(\epsilon,1)
\]

下，\(A=-dI+J\)，且 \(J\) 为P反对称、\(J^2=-\epsilon I\)。因此

\[
\|A\|_P=\sqrt{d^2+\epsilon}<1/3,\qquad
\|R(hA)\|_P=
\left|R\!\left(-dh+i\sqrt{\epsilon}\,h\right)\right|.
\]

按精确有理数展开，

\[
q^2=
\frac{1459887882883772285041}{1474560000000000000000}
<\left(\frac{249}{250}\right)^2<1.
\]

显示值 \(q\approx0.99501247920311\)。又有
\(\|g_i\|_P\le\sqrt{\epsilon}B\)，可以取保守常数

\[
C_h(1/3)=\frac{5227441}{103680000},
\qquad
\frac{C_h(1/3)}{1-249/250}
=\frac{5227441}{414720}.
\]

因此保持每个子步的有界驱动时，完整物理坐标存在显式统一上界；每宏步的两个子步和后续生成步骤可以连续拼接。

[ENERGY_ARITHMETIC.json](ENERGY_ARITHMETIC.json)同时保存理想十进制参数和实际binary64默认常数所代表的精确有理数计算。实际存储的0.1为
\(3602879701896397/36028797018963968\)，两个相同默认参数仍满足 \(d=\epsilon\gamma\)，\(dt/2\)是可精确表示的二分。对这些精确存储常数，\(\|A\|_P<1/3\)和\(q<249/250\)仍有严格正的有理差值。

这份算术记录验证的是以该常数定义的实数RK4多项式。运行时每一步的binary64舍入、任意长时间误差累积、并发或硬件行为没有因此获得全域保证。执行接口保留有限值检查；实际方向导数和跨块拼接需由对应实现检查。

## 5. 对实现与训练的直接要求

完整state carry应保存原始16个物理坐标的F64字，不在生成步骤间再次调用encoder初值映射。输出头可以消费单独的读出；读出坐标的仿射变换本身可逆，F32副本或有界读出也可以存在，但它们不能覆盖用于下一步动力学的原物理状态。

对有界公开投影 \(u=\psi(z,\mathrm{obs})\) 及物理推进 \(z'=\Phi_\theta(z,u)\)，反向必须计算

\[
\bar z=
(D_z\Phi_\theta)^\top\bar z'
+(D_z\psi)^\top(D_u\Phi_\theta)^\top\bar z',
\qquad
\bar{\mathrm{obs}}=(D_{\mathrm{obs}}\psi)^\top(D_u\Phi_\theta)^\top\bar z'.
\]

把同一输入在若干宏步保持时，输入cotangent必须把所有使用次数相加。跨块训练时，后一块对初态的全部16坐标cotangent返回前一块终态；共享参数的梯度也跨块求和。

这些等式是连续表达式和既定离散RK4表达式的链式法则。它们不提供穿过文本argmax、EOS停止或媒体离散编码的自动导数，也不证明联合训练的全局最优或端到端收益。上述前向能量界同样不保证训练梯度不爆炸；沿实际轨迹的Jacobian仍需单独控制或测量。
