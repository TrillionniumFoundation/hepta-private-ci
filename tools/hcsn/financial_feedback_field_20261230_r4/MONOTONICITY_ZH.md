# 固定理想金融反馈场的结构单调性与中心化漂移上界

本文件只作数学推导和冻结源码阅读：0 新金融 oracle、0 ODE、0 网格/节点采样、0 参数编辑。它不更改 R12 已冻结的小域、构造目标、源码、数值门或预算。

## 1. 精确对象与既有来源

固定来源为提交
[93bbb130433dc0a2579e82bfa99a7682cee342ec](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/93bbb130433dc0a2579e82bfa99a7682cee342ec)：

- 本目录 THEOREM_ZH.md，Git blob b858a42efb8768f399f63354488df690a264a1c2。
- 本目录 model.py，Git blob 393b3204a1a5ac8b4698590149fdb3210a031427。

THEOREM 第 1 节以纯代数证明固定 BASE 的 b>0 与两个停止充分余量；第 2 节证明理想 equity 非负，并已有固定价格表下 E_x≥0 的停止论证。model.py 的 IdealField.jet 明确先构造原始 E、G，再返回 call−G，其中 call=1−b/(E+b)。本文件把单调性所需的比较步骤写全，不以数值导数或保存节点次序代替证明。

BASE 为 (.08,.02,.23,.6,.27,.01,1.,6.39,61.68) 各个原 binary64 数的精确实数值。金融期限 m=1、固定自由边界 b、固定债务回收合同均沿上述来源。令

\[
R=r+\ell>0,\quad D_f=\sigma_f^2/2,\quad
\mu_f=r-\delta-D_f,\quad
X_t^x=x+\mu_f t+\sigma_f W_t,\quad
\tau_x=\inf\{t\ge0:X_t^x=0\}.
\]

把 equity 的资产坐标复合记为 \(\mathcal E(x)=E(be^x)\)。本文的金融场为

\[
\mathfrak c(x)=\frac{\mathcal E(x)}{\mathcal E(x)+b},\qquad
G(x)=\mathbb E[e^{-R\tau_x};\,\tau_x\le1],\qquad
g(x)=\mathfrak c(x)-G(x).
\]

x∈[0,L]、L=16，x≥L 固定延拓为 g(L)。g 是原始理想解析式 / killed resolvent 所定义的函数；不是 R11 近边界局部 Taylor 混合，也不是保存的有限分片多项式。

## 2. 固定债价表的现金流单调性

既有来源已严格证明

\[
P-\alpha b>0,\qquad C-R\alpha b>0,\qquad \delta>0,\qquad b>0.
\tag{1}
\]

对固定 b 和固定回收 \(\alpha b\)，到期为 1 的债价可写成

\[
d_b(x)=\alpha b+\mathbb E\left[
(C-R\alpha b)\int_0^{\tau_x\wedge1}e^{-Rt}\,dt
+(P-\alpha b)e^{-R}\mathbf1_{\{\tau_x>1\}}\right].
\tag{2}
\]

这是通常的票息、到期本金与默认回收定价式的代数重写。同一条 Brownian 路径下，若 x₂=x₁+d、d>0，则 \(\tau_{x_2}\ge\tau_{x_1}\)。式 (2) 中两个随机量随首达时间非降，系数由 (1) 非负，所以 d_b(x) 非降。

固定运行现金流

\[
w(x)=\delta b e^x-(1-\mathrm{tax})C+d_b(x)-P
\]

因而严格增加，并有

\[
w(x+d)-w(x)\ge\delta b e^x(e^d-1)>0.
\tag{3}
\]

该比较始终使用同一个价格表和回收合同；不能在两条状态路径上重新求解不同 b 后套用这个结论。

## 3. 股权的显式耦合比较

上述冻结证明给出的理想解满足

\[
\mathcal E(x)=
\mathbb E\!\int_0^{\tau_x}e^{-rt}w(X_t^x)\,dt,\qquad
\mathcal E(0)=0,\quad \mathcal E(x)>0\ (x>0).
\tag{4}
\]

这里保留了正确增长 / 横截条件，排除了增长的齐次项。只满足局部 smooth fit 的任意 ODE 解不在此结论内。

式 (4) 的绝对可积性可直接检查：债券的有限期限现金流有常数上界，因此对 y≥0 有 \(|w(y)|\le\delta b e^y+C_1\)。而

\[
r-\mu_f-D_f=\delta>0,\qquad
\mathbb E\!\int_0^\infty e^{-rt}\delta b e^{X_t^x}\,dt=be^x.
\]

常数项的贴现积分为 C₁/r。故以下停止分解可先对有界时间进行，再由绝对可积性取极限，不需要假设 \(\tau_x<\infty\) 几乎处处。

固定 x>0、d>0。在较近路径的 \(\tau_x\) 时，较远路径恰在 d；强 Markov 性和 (4) 给出

\[
\begin{aligned}
\mathcal E(x+d)-\mathcal E(x)
={}&\mathbb E\!\int_0^{\tau_x}e^{-rt}
  [w(X_t^x+d)-w(X_t^x)]\,dt\\
&+\mathbb E[e^{-r\tau_x};\,\tau_x<\infty]\,\mathcal E(d).
\end{aligned}
\tag{5}
\]

两项非负；第一项由 (3) 与起点 x>0 的连续路径在命中前有正持续时间而严格为正。x=0 的比较直接由 \(\mathcal E(d)>0\) 得到。所以 \(\mathcal E\) 在 [0,∞) 严格增加。

理想原式在正半轴可微，故 \(\mathcal E_x\ge0\)。事实上对 x>0，由 (3)、(5) 除以 d 再取右极限，

\[
\mathcal E_x(x)\ge
\delta b\,\mathbb E\!\int_0^{\tau_x}e^{-rt}e^{X_t^x}\,dt>0.
\tag{6}
\]

原点仍是既有 smooth-pasting \(\mathcal E_x(0)=0\)，不矛盾。

注意：原证明中的 \(\mathcal E_x+\gamma\mathcal E>0\) 单独不能推出 \(\mathcal E_x\ge0\)。本节使用的是完整 resolvent、非负 continuation value 以及同合同现金流比较，避免这一符号推断错误。

## 4. 风险通道与反馈场单调性

映射 \(t\mapsto e^{-Rt}\mathbf1_{\{t\le1\}}\) 对 t∈[0,∞] 非增，取无穷处为零。由 \(\tau_{x+d}\ge\tau_x\) 得

\[
G(x+d)\le G(x).
\tag{7}
\]

对有限 x、非退化 \(\sigma_f>0\)，\(\mathbb P(\tau_x<1)>0\)，而正距离的第二个阈值不可能在相同有限时刻命中；R>0 使此比较严格。所需上界只依赖非严格版本 (7)。

又因为 b>0、\(\mathcal E\ge0\)，

\[
\mathfrak c_x(x)=
\frac{b\,\mathcal E_x(x)}{(\mathcal E(x)+b)^2}\ge0.
\]

因此 g 严格增加于 [0,L]，特别有

\[
\boxed{-1=g(0)\le g(x)\le g(L)\le1\quad(0\le x\le L).}
\tag{8}
\]

常值饱和延拓在整个 x≥0 上保持非降。它在 L 一般只需 Lipschitz，无需宣称跨 L 为 C¹；也不涉及 x<0 的默认/reset 状态延拓。

## 5. 对神经漂移的改进及其范围

现在使用与金融 \(\mu_f\) 不同的神经尾漂移参数 c，保持金融 BASE 和 b 不变：

\[
b_c(x)=c+\varepsilon[g(x)-g(L)],\qquad \varepsilon=1/10.
\]

由 (8) 得全半轴的精确上界

\[
\boxed{b_c(x)\le c.}
\tag{9}
\]

所以对任何固定 \(|c-c_0|\le\rho\)、\(c_0+\rho<0\)，理想场有

\[
b_c(x)\le c_0+\rho=-\beta,\qquad
\boxed{\beta=-c_0-\rho>0.}
\tag{10}
\]

这可以用于已证明的正 Green 核矩及 c 导数上界，例如
\(m^{(n)}\le a\,n!/\beta^{n+1}\)、
\(v^{(n)}\le Da(n+2)!/\beta^{n+3}\) 与
\(|J'|\le38Da^2/\beta^6\)。
不再需要仅从 \(|g|\le1\) 得出的理想上漂移余量 2ε=.2。

式 (10) 是结构证明的后果，不是一次新有限域数值验收。任何具体盒、J 分离、像内目标域仍需使用其固定保存数据和精确不等式单独核验。当前冻结 R12 继续消费原小域；本文件不扩大它的准入，也不改变原 R11 数值核心的更保守拒绝门。

## 6. 理想 g、保存多项式 P 与实际浮点求值不可混同

设保存 FIELD 提升成精确实系数的连续分片多项式 P，其已有统一误差为

\[
\sup_{x\ge0}|P(x)-g(x)|\le\delta_g
\]

（P 同样在 L 后常值延拓）。可以使用原 FIELD.maximum_error 这一含更多误差项的保守值；冻结 FIELD SHA256 为
46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6。

本文件没有证明 P 单调；即使 g 单调、所有节点近似有界，片内仍可能有微小回摆。正确的统一推论是

\[
P(x)-P(L)\le g(x)-g(L)+2\delta_g\le2\delta_g,
\]

所以保存多项式所定义的漂移只保证

\[
\widetilde b_c(x)=c+\varepsilon[P(x)-P(L)]
\le c+2\varepsilon\delta_g.
\tag{11}
\]

同一 c 盒内如需对数值多项式流本身建立负漂移界，应使用
\(\widetilde\beta=-c_0-\rho-2\varepsilon\delta_g>0\)，或保留已审源码中更保守的既有准入。不能从理想单调性直接删除数值流的这项余量。

实际 binary64 求值还须使用它所绑定的实际求值误差。离散的浮点输入输出映射不自动定义一个连续空间 SDE 系数。R11/R12 采用的是保存系数的精确多项式提升及原残差/场误差传播，其源码在本证明中完全未修改。

## 7. 证据边界

这是固定理想 BASE、固定期限和价格表、固定饱和位置、固定非负 ε 的结构结果。若改变合同使 (1) 失效，改变 equity 的增长条件，取负 ε，或让金融边界随被比较的状态重新求解，本证明均不能照搬。

本文件没有新计算的 FIELD、ODE、J、半径或目标结果；没有以节点抽查替代全域证明。其作用是为后续独立、预先固定的保存算术提供较紧的理想阻尼参数。
