# HX 全局停止条件与输入调制 renewal 的增益界

日期：2026-12-29。本文以已读取的 `research/hcsn_rollover_review_20261228/MATHEMATICS_ZH.md` 为基线，补充该稿尚未给出的**一组全局障碍问题充分条件**，以及**任意时变输入下的 renewal 收缩、输入增益和条件参数梯度界**。旧稿已有的 killed-resolvent 边界公式、零流动性极限和事件导数不计为本轮新增结果。

原金融模型来源：He and Xiong (2012), *Rollover Risk and Credit Risk*, *Journal of Finance* 67(2), 391–430，DOI [10.1111/j.1540-6261.2012.01721.x](https://doi.org/10.1111/j.1540-6261.2012.01721.x)，[作者正式版 PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf)。以下证明为针对仓库现有算子所作的独立推导；renewal 系统是新增神经模型。

## 1. 全局障碍问题的一组可计算充分条件

### 1.1 定义和新增准入条件

沿用旧稿：\(r,\delta,\sigma,m,C,P>0\)，\(\ell\ge0\)，\(0\le\alpha\le1\)，\(0\le\pi<1\)，

\[
\mathcal L=(r-\delta)V\partial_V+\tfrac12\sigma^2V^2\partial_{VV},
\quad q=r+\ell,\quad c=C/m,\quad p=P/m,\quad K=(1-\pi)C.
\]

令 \(b>0\) 为既有 killed-resolvent 光滑粘贴方程的根。定义 \(R=\alpha b/m\)。新增的充分条件为

\[
\boxed{\alpha b\le P,\qquad q\alpha b\le C.}\tag{S}
\]

它们分别等价于 \(R\le p\)、\(qR\le c\)。条件 (S) 可以直接随一次边界求值检查；不满足时的结论是“本定理未覆盖”，并不等同于模型错误或边界非最优。

对 \(V>b\)，令 \(d_b(V)=d(V,m;b)\) 为原有限期限债券价格。为完整定义停止问题，在 \(0<V\le b\) 取立即清算延拓

\[
d_b(V)=\alpha V/m.
\]

该延拓在 \(b\) 连续。定义固定价格表下的运行收益

\[
g_b(V)=\delta V-K+d_b(V)-p.
\]

本文验证的是：当市场价格表按候选边界 \(b\) 定价时，股权最优停止规则是否与该候选边界一致。它不同时优化债务发行政策、期限结构或候选以外的定价均衡。

### 1.2 引理：债券价格与运行收益的单调性

**引理 1。** 在 (S) 下，\(d_b(V)\) 在 \((0,\infty)\) 非降，\(g_b(V)\) 严格增加。

**证明。** 对同一 Brownian 路径，从不同初值出发的 GBM 满足
\(V_t(v_2)=(v_2/v_1)V_t(v_1)\)。因此 \(v_2>v_1>b\) 时，到达同一固定下边界 \(b\) 的时刻满足 \(\tau_b(v_2)\ge\tau_b(v_1)\)，允许取无穷值。

若在 \(t<m\) 违约，该路径的贴现现金流为

\[
H(t)=\int_0^t e^{-qs}c\,ds+e^{-qt}R
     =\frac cq+\left(R-\frac cq\right)e^{-qt}.
\]

有 \(H'(t)=e^{-qt}(c-qR)\ge0\)。若存活至期限，现金流为
\(H_{\rm surv}=\int_0^m e^{-qs}c\,ds+e^{-qm}p\)，而
\(H_{\rm surv}-H(m)=e^{-qm}(p-R)\ge0\)。因此完整现金流对截断到达时刻非降。逐路径比较后取期望，得到 \(d_b(v_2)\ge d_b(v_1)\)。清算延拓在下方同样非降，且与上方连续。最后 \(\delta>0\)，所以 \(g_b\) 严格增加。∎

### 1.3 引理：光滑粘贴给出全域非负股权

令 \(x=\log(V/b)\)，\(D=\sigma^2/2\)，\(\mu=r-\delta-D\)。用正数 \(\eta>1,\gamma>0\) 表示特征根 \(\eta,-\gamma\)：

\[
D\eta^2+\mu\eta-r=0,\qquad
D\gamma^2-\mu\gamma-r=0.
\]

设 \(\widetilde g(x)=g_b(be^x)\)。既有边界方程等价于

\[
\int_0^\infty e^{-\eta y}\widetilde g(y)\,dy=0.\tag{1}
\]

**引理 2。** 在 (S)、\(b>0\) 及 (1) 下，原 killed-resolvent 股权 \(E(x)\) 满足 \(E(x)>0\) 对所有 \(x>0\)，且 \(\widetilde g(0)<0\)。

**证明。** 引理 1 给出 \(\widetilde g\) 连续严格增加，且 \(\widetilde g(x)\to+\infty\)。如果 \(\widetilde g(0)\ge0\)，则 (1) 左边严格正，矛盾。因此存在唯一 \(y_0>0\) 使 \(\widetilde g(y_0)=0\)。定义

\[
H(x)=\int_x^\infty e^{-\eta y}\widetilde g(y)\,dy.
\]

当 \(0<x\le y_0\)，由 (1) 得
\(H(x)=-\int_0^x e^{-\eta y}\widetilde g(y)dy>0\)；当 \(x\ge y_0\)，其定义中的被积函数非负且不是恒零，故仍有 \(H(x)>0\)。

将既有 Green 解在 \(y=x\) 两侧拆开，并使用 (1)，得到

\[
E_x(x)+\gamma E(x)=\frac{e^{\eta x}}D H(x).
\]

由 \(E(0)=0\)，

\[
\boxed{
E(x)=\frac{e^{-\gamma x}}D
\int_0^x e^{(\eta+\gamma)s}H(s)\,ds>0.}\tag{2}
\]

这里的积分有限，因为 \(\widetilde g(y)=\delta b e^y+O(1)\) 且 \(\eta>1\)。∎

### 1.4 定理：完整变分不等式与最优停止

**定理 1。** 满足上述假设及 (S) 的候选边界 \(b\)，令股权在 \(V\le b\) 延拓为零，则满足

\[
\boxed{\max\{(\mathcal L-r)E(V)+g_b(V),-E(V)\}=0,
\qquad V\in(0,b)\cup(b,\infty).}\tag{3}
\]

式 (3) 在边界两侧按经典意义成立。在整个 \((0,\infty)\) 上，延拓函数
\(E\in C^1\cap W^{2,1}_{\rm loc}\)，并满足弱互补条件
\(E\ge0\)、\(R:=(\mathcal L-r)E+g_b\le0\)、\(ER=0\) 几乎处处，
以及边界匹配 \(E(b)=E'(b)=0\)。这里 \(R\) 由局部可积函数表示，分布导数
没有边界原子；这给出全域的弱解及以下最优停止验证口径。二阶导数在 \(b\)
两侧一般不相等，故不要求在该点逐点代入经典式 (3)。并且

\[
E(V)=\sup_\tau\mathbb E_V\int_0^\tau e^{-rt}g_b(V_t)\,dt,
\]

其中最优时刻为 \(\tau_b=\inf\{t:V_t\le b\}\)。

**证明。** 在 \(V>b\)，既有 resolvent 方程给出 (3) 第一项为零，引理 2 给出 \(E>0\)。在 \(V<b\)，\(E=0\)，且由单调性
\(g_b(V)\le g_b(b)<0\)，所以 (3) 成立。

股权在 \(b\) 价值匹配且一阶光滑粘贴，因此延拓函数为 \(C^1\)，分区 \(C^2\)，
且具有局部可积弱二阶导数。应用广义 Itô 公式时，导数的接缝为零，不产生局部时项。
由于 \(\sigma b>0\)，未停止 GBM 在单点 \(b\) 的 Lebesgue 占据时间几乎必然为零，
故几乎处处的生成元不等式足以用于停止前的 Itô 验证。又因
\(|g_b(V)|\le A+\delta V\)，有
\(\mathbb E_V\int_0^\infty e^{-rt}|g_b(V_t)|dt\le A/r+V\)，
所有停止积分绝对可积；resolvent 有 \(|E(V)|\le A/r+V\) 的线性增长界。于是

\[
\mathbb E_V[e^{-rT}E(V_T)]
\le (A/r)e^{-rT}+V e^{-\delta T}\longrightarrow0.
\]

先在有限时间和有界空间上局部化 Itô 公式，再用可积性移除局部化，(3) 给出任意停止时刻的收益不超过 \(E(V)\)；沿 \(\tau_b\) 前的继续区方程为等式，停止时 \(E=0\)，横截项消失，故达到上确界。∎

**作用。** 旧稿的 \(b>0\)、\(g_b(b)<0\) 仅是局部检查；本定理通过 (S) 补充单调性、全域非负性、停止区不等式和横截条件。该结果提供一个可用的、条件明确的全局停止域，不等于覆盖全部原正参数盒。

### 1.5 数值准入应该如何使用本定理

如果边界计算返回 \(\widehat b\) 和误差上界候选 \(\varepsilon_b\)，保守的代数检查为

\[
\alpha(\widehat b+\varepsilon_b)\le P,
\quad q\alpha(\widehat b+\varepsilon_b)\le C,
\quad \widehat b-\varepsilon_b>0.
\]

当 \(\varepsilon_b\) 仅是 QUADPACK 的后验误差估计时，这叫数值准入；不能宣称严格区间证明。若要计算机辅助的全域结论，需要真正包围 \(b\) 的区间以及有向舍入。

一个非空域示例：\((r,\delta,\sigma,P,C,\pi,\alpha,m,\ell)=(.05,.02,.25,100,6,.27,.6,1,.02)\)。独立参考计算给 \(b\approx121.03741998938816\)，本金余量 \(P-\alpha b\approx27.3775480064\)，票息余量 \(C-q\alpha b\approx.9164283604\)，\(g_b(b)\approx-29.3367996066\)。该示例说明新增充分域非空，不计作新的边界算法或网络性能结果。

## 2. 任意时变输入下 renewal 的统一增益界

### 2.1 系统与输入域

令 \(u(t)=(c(t),p(t),h(t))\in[0,1]^3\) 可测，参数满足

\[
\rho>0,\quad\kappa>0,\quad
\alpha_c,\alpha_p,\beta\ge0,\quad
\alpha_c+\alpha_p+\beta\le1,\quad\beta<1.
\]

考虑与当前 stem 相同结构的系统

\[
\dot a=\rho-(\rho+h)a,\qquad
\dot b_n=\kappa[\alpha_c c+\alpha_p p+\beta h a-b_n].\tag{4}
\]

\(a\) 是 ready 占有量，\(b_n\) 是神经边界读出状态；\(b_n\) 与第 1 节金融停止边界 \(b\) 是不同对象。若要令 \(c,p,h\) 来自 HX，就使用通过第 1 节准入的股权和首次到达特征，再做已定义的归一化；本定理只要求得到的三个输入在 \([0,1]\)。

### 2.1.1 冻结实现的通道极性与解释范围

本轮冻结实现具体取 \((c,p,h)=(E/(E+b),G,F)\)，其中 \(G\) 是贴现首次到达量，\(F\) 是有限期限首次到达概率。这里把 \(F\) 的数值用作独立神经时间单位下的 renewal 率；它不是原金融模型的瞬时违约 hazard，\(G\) 也不是 vanilla put。第 1 节的金融边界 \(b\) 仍是特征计算中的候选常边界，\(b_n\) 是另行定义的神经读出状态。

按冻结系数，保持其他输入和状态不变时有

\[
\partial_c\dot b_n=\kappa\alpha_c=9/64>0,\qquad
\partial_p\dot b_n=\kappa\alpha_p=27/64>0.
\]

因此当前实现是两个 HX 通道的同向读出与 renewal 耦合，不能直接称为相互反向的“Call 恢复力 / Put panic 力”，也不是原金融方程自动推出的生理力。实际 \(c,G,F\) 会随同一个金融输入共同变化，上述偏导只描述独立通道的读出极性，不把它们误当作总输入导数。

若在另一明确声明的模型中把 \(b_n\) 定义为风险读出，并希望较高 Call 降低该读出，可在接口采用仿射变换 \(T(c,p,h)=(1-c,p,h)\)。此时

\[
\dot b_n=\kappa[\alpha_c(1-c)+\alpha_p p+\beta ha-b_n],
\quad \partial_c\dot b_n=-9/64,\quad \partial_p\dot b_n=27/64.
\]

\(T\) 把 \([0,1]^3\) 映入自身，且在无穷范数下是等距变换，所以定理 2 的不变域、同输入收缩率及输入增益界原样适用；状态差分矩阵也不变。这只是一个可检验的极性选择，未应用到本轮冻结源码、协议或实验结果。固定输入下系统仍有唯一吸引平衡；本构造没有产生自治振荡的证明或实验结果。

### 2.2 定理：不变性、非自治收缩与输入到状态增益

设

\[
\lambda=\min\{\rho,\kappa(1-\beta)\}>0,
\quad L=\max\{1,\kappa(\alpha_c+\alpha_p+\beta)\}.
\]

**定理 2。** 对任意上述输入，(4) 有唯一全局绝对连续解，正方形 \([0,1]^2\) 不变。同一输入下两轨道满足

\[
\|z(t)-\widetilde z(t)\|_\infty
\le e^{-\lambda t}\|z(0)-\widetilde z(0)\|_\infty.
\tag{5}
\]

不同输入下满足

\[
\|z(t)-\widetilde z(t)\|_\infty
\le e^{-\lambda t}\|z(0)-\widetilde z(0)\|_\infty
+L\int_0^t e^{-\lambda(t-s)}\|u(s)-\widetilde u(s)\|_\infty ds.
\tag{6}
\]

因而同初值时，整个时间范围的输入扰动增益至多 \(L/\lambda\)。这里的范围长度可以任意大。

**证明。** 在 \(a=0\) 处有 \(\dot a=\rho>0\)，在 \(a=1\) 处有 \(\dot a=-h\le0\)。\(b_n\) 的目标值在 \([0,1]\)，所以该分量也不能穿出区间。向量场对状态全局 Lipschitz，系数可测有界，给出存在唯一性和不变性。

取状态顺序 \(z=(b_n,a)\)。同输入差分的矩阵为

\[
A(t)=\begin{pmatrix}-\kappa&\kappa\beta h(t)\\0&-(\rho+h(t))\end{pmatrix}.
\]

其无穷范数对数矩阵范数满足

\[
\mu_\infty(A)=\max\{-\kappa+\kappa\beta h,-\rho-h\}
\le-\lambda.
\]

逐分量绝对值的上 Dini 导数比较给出 (5)。不同输入时，以第一条轨道的 \(h\) 构造同一个矩阵，把其余项留作 forcing；因另一条轨道 \(0\le\widetilde a\le1\)，forcing 的两个分量分别不超过

\[
\kappa(\alpha_c|\delta c|+\alpha_p|\delta p|+\beta|\delta h|),
\qquad |\delta h|.
\]

其无穷范数不超过 \(L\|\delta u\|_\infty\)。标量 Grönwall 比较给出 (6)。∎

当前 stem 的参数为

\[
\rho=.5,\quad\kappa=.75,\quad
\alpha_c=3/16,\quad\alpha_p=9/16,\quad\beta=1/4.
\]

因此 \(\lambda=.5\)、\(L=1\)，统一输入增益是 **2**。这将旧稿的“常输入三角系统稳定”推广到任意切换输入。它是状态核的界，不是带任意稠密残差投影后的完整网络界。

### 2.3 精确冻结步进继承该界

每一 token 内系数恒定，时长为 \(\Delta\ge0\)，精确解是仿射映射
\(z^+=M(u,\Delta)z+r(u,\Delta)\)。定理 2 给出

\[
\|M(u,\Delta)\|_\infty\le e^{-\lambda\Delta},\qquad
\|M_T\cdots M_1\|_\infty\le e^{-\lambda\sum_i\Delta_i}.
\tag{7}
\]

矩阵结合律允许 scan；(7) 进一步限制长序列状态 Jacobian。该结论针对实数精确流，FP32/BF16 的实际求值仍须检查数值误差和正域保持。

### 2.4 条件参数梯度

若输入 \(u(t,\theta)\) 在某合格参数紧域上为 \(C^1\)，且
\(\sup_t\|\partial_\theta u(t,\theta)\|_\infty\le M_\theta\)，由 (6) 的差商极限得

\[
\|\partial_\theta z(t)\|_\infty
\le e^{-\lambda t}\|\partial_\theta z(0)\|_\infty
+\frac{LM_\theta}{\lambda}(1-e^{-\lambda t}).\tag{8}
\]

对当前系数、固定初值即为 \(\|\partial_\theta z(t)\|_\infty\le2M_\theta\)。条件包括：HX 参数处于通过全局停止和数值检查的紧域；特征坐标避开未定义或不光滑的延拓；同层系数由输入决定。\(M_\theta\) 需要由实际特征 Jacobian 和投影范数给出，不能直接省略。

若时长也依赖 \(\theta\)，单步链式法则额外产生
\(f(z^+,u)\partial_\theta\Delta\)。若 \(\rho,\kappa,\alpha_c,\alpha_p,\beta\) 可训练，必须另加它们的直接 forcing 项。固定时长/固定恢复参数的 (8) 不能被当作这些更一般情况的完整梯度。

### 2.4.1 固定金融参数时的显式 HX 特征导数界

当金融参数固定而输入改变 \(x\in[0,x_{\max}]\)，可以给出保守但完全可计算的 \(M_\theta\) 因子。令 \(s=\sigma\sqrt m\)、\(a_0=\mu/\sigma^2\)、\(z_q=\sqrt{a_0^2+2q/\sigma^2}\)，分别以 \(F,G\) 表示原首次到达概率和贴现首次到达量。有

\[
|F_x|\le M_F:=\frac{2}{s\sqrt{2\pi}}+2\max(a_0,0),
\qquad
|G_x|\le M_G:=\frac{2}{s\sqrt{2\pi}}+a_0+z_q.\tag{9a}
\]

第一式来自正态密度恒等式
\(e^{-2a_0x}\phi(-x/s+a_0s)=\phi(-x/s-a_0s)\)、\(F_x\le0\)，以及 \(a_0\ge0\) 时的 \(e^{-2a_0x}\Phi(-x/s+a_0s)\le1\)。第二式可由
\(G(x)=e^{-(a_0+z_q)x}F_{-z_q}(x)\) 推出，其中 \(F_{-z_q}\) 是漂移参数为 \(-z_q\) 的同型到达概率；其绝对导数由第一式的负漂移分支控制。

在定理 1 的域中，由同噪声耦合及运行收益严格增加，最优停止价值也随初值非降。因此 \(E_x\ge0\)。设 \(D_0=C+\max(p,R)\)，现金流表示给出 \(0\le d_b\le D_0\)，所以 \(\widetilde g(y)\le\delta b e^y+D_0\)。由 (2) 的一阶关系及 \(E\ge0\)，

\[
0\le E_x\le\frac1D\left[\frac{\delta b e^x}{\eta-1}+\frac{D_0}{\eta}\right]
=b(\gamma+1)e^x+\frac{D_0}{D\eta}.
\]

若归一化 call 为 \(c=E/(E+s_E)\)、\(s_E>0\)，则

\[
|c_x|\le M_C:=\frac{b(\gamma+1)e^{x_{\max}}+D_0/(D\eta)}{s_E}.
\tag{9b}
\]

因此以 \((c,F,G)\) 为三个特征的 Lipschitz 常数可取
\(M_{\rm HX}=\max(M_C,M_F,M_G)\)。例如输入坐标用
\(x=x_{\min}+(x_{\max}-x_{\min})\operatorname{sigmoid}(Wu+v)\)，其附加因子至多 \((x_{\max}-x_{\min})\|W\|_\infty/4\)。这些界可能较保守，但可以作为 (8) 和反馈准入的明确上界；它们不控制金融参数本身被编辑时的导数。

### 2.5 事件数读出的范围

瞬时事件流是 \(j=ha\in[0,1]\)，时长 \(T\) 的期望事件数为
\(N(T)=\int_0^T h(t)a(t)dt\in[0,T]\)。它可以大于 1。对相同初值且 \(\|\delta u\|_\infty\le\varepsilon\)，当前参数下有

\[
|\delta j(t)|\le|\delta h|+|\delta a|\le3\varepsilon,
\qquad |\delta N(T)|\le3T\varepsilon.
\]

因此状态 Jacobian 不随总时长爆炸，不意味着未归一化累计事件数的导数不随时间增长。平均事件率或有界 token 时长可分别获得相应归一化界。

## 3. 正记忆核、时间变化与反馈

### 3.1 正指数记忆不会放大输入的无穷范数

对可测输入 \(s(t)\in[0,1]^d\)，并假设每个初值
\(m_j(0)\in[0,1]^d\)，设

\[
\dot m_j=\omega_j(s-m_j),\quad\omega_j>0,\qquad
\overline m=\sum_j w_jm_j,\quad w_j\ge0,\quad\sum_jw_j=1.
\tag{9}
\]

显式解是初值的指数衰减项与输入的非负指数卷积。于是 \(m_j,\overline m\in[0,1]^d\)，同初值两输入满足

\[
\sup_t\|\delta\overline m(t)\|_\infty
\le\sup_t\|\delta s(t)\|_\infty.
\tag{10}
\]

如果 \(u=\Phi(\overline m)\) 的 Lipschitz 常数为 \(M_\Phi\)，则前接该记忆模块后的 renewal 增益至多 \(LM_\Phi/\lambda\)。仅凭权重和时间尺度为正，不能推导其他未给定的 theta 算子也满足 (10)；必须检查其核非负且总质量不大于 1。

**与本轮 theta 原核接口的区别。** [tools/hcsn/theta_memory_20261229/memory.py](../../tools/hcsn/theta_memory_20261229/memory.py) 的原 `step` 实现为
\(\dot q_j=-\omega_jq_j+s\)，其 impulse kernel 是
\(r_N(t)=\sum_jw_je^{-\omega_jt}\)。它的有限时域卷积增益为

\[
I_N(T)=\sum_j\frac{w_j}{\omega_j}(1-e^{-\omega_jT}),
\]

无限时域增益为 \(\sum_jw_j/\omega_j\)，并非 1。该代码拟合的原 theta relaxation
\(r(t)=e^{\rho_\theta^2t}\operatorname{erfc}(\rho_\theta\sqrt t)\) 满足

\[
\int_0^T r(t)dt=
\frac{r(T)-1}{\rho_\theta^2}+\frac{2\sqrt T}{\rho_\theta\sqrt\pi},
\]

故持续输入的增益随 \(T\) 增长，不能宣称原卷积无限时域有界。这里的 \(\rho_\theta\) 是记忆核参数，不是 ready 恢复率。式 (9) 的单位 DC 增益低通对应 impulse kernel
\(k_N(t)=\sum_jw_j\omega_je^{-\omega_jt}=-r_N'(t)\)，属于明确区分的另一输入约定。原卷积可按给定有限时间范围使用；引入单位增益低通时应使用独立 API 和独立语义。

### 3.2 同一正时钟下的状态收缩

若把 (4) 全部乘以同一个可测时钟速度，要求
\(v\in L^1_{\rm loc}([0,\infty))\) 且 \(v(t)>0\) 几乎处处，定义
\(A(t)=\int_0^t v(s)ds\)。局部可积性保证每个有限物理时间内 \(A(t)<\infty\)，
以及时间缩放系统的局部绝对连续解；此时同输入差分收缩为

\[
\|\delta z(t)\|_\infty\le e^{-\lambda A(t)}\|\delta z(0)\|_\infty.
\]

不同输入 forcing 的卷积权重变成
\(v(s)e^{-\lambda[A(t)-A(s)]}\)，其积分至多 \(1/\lambda\)，所以输入增益不变。若要物理时间中的统一指数遗忘，还需 \(v\ge v_{\min}>0\)。如果不同轨道的时钟不同，或时钟依赖状态，差分中会新增项，不能使用相同时钟的结论。

第 2.5 节的 \(N(T)\le T\) 使用未缩放的神经时间。若事件计数也采用同一个操作时钟，则物理时间中的期望计数应写为
\(N_v(T)=\int_0^T v(t)h(t)a(t)dt\le A(T)<\infty\)，不能把上界中的 \(A(T)\) 直接替换成物理时长 \(T\)。这里仍是期望事件数，不是单条脉冲样本路径的确定性次数上界。

该神经状态时间缩放不等于原金融定价问题自动保持闭式。在原定价方程中，只有生成元、贴现率与现金流按同一时钟一致变换，才能直接沿用相同空间解；只替换生成元会改变价值问题。

### 3.3 恢复同层反馈时的小增益条件

若无记忆反馈写为 \(u=\Phi(v+Wz)\)，\(\Phi\) 将域映入 \([0,1]^3\)，且 Lipschitz 常数为 \(M_\Phi\)，则差分比较为

\[
D^+\|\delta z\|_\infty
\le-[\lambda-LM_\Phi\|W\|_\infty]\|\delta z\|_\infty
+LM_\Phi\|\delta v\|_\infty.
\]

所以一个充分的反馈准入条件是

\[
\boxed{LM_\Phi\|W\|_\infty<\lambda.}\tag{11}
\]

这时有严格收缩；超过该门槛仅表示该证明不再给出收缩，不能据此判定必然不稳定。同层反馈使系数依赖前态，也不再是原先预计算的一列仿射 scan。

加入 (9) 的正权重记忆反馈后，设输入为
\(u=\Phi(v+W\sum_jw_jm_j)\)、\(\dot m_j=\omega_j(z-m_j)\)。记 \(K_f=LM_\Phi\|W\|_\infty\)。其差分比较矩阵是正的箭头型系统：

\[
\dot Z\le-\lambda Z+K_f\sum_jw_jM_j,\qquad
\dot M_j\le-\omega_jM_j+\omega_j Z.
\]

若 \(K_f<\lambda\)，选 \(\varepsilon>0\) 使 \(K_f(1+\varepsilon)<\lambda\)，以权重 \((1,1+\varepsilon,\ldots)\) 取无穷范数，得到显式收缩率下界

\[
\min\left\{\lambda-K_f(1+\varepsilon),
\frac{\omega_{\min}\varepsilon}{1+\varepsilon}\right\}>0.\tag{12}
\]

因此正记忆能在可检验小增益域内接入反馈。这一结果既没有把任意 theta 非局部模型认作正记忆，也没有把有反馈的模型继续认作原输入条件化 affine scan。

## 4. 对实施和直接编辑的约束

可直接接入的检查包括：金融参数域、\(b>0\)、(S)、输入三个通道在 \([0,1]\)、状态在 \([0,1]^2\)、恢复与读出速率正、记忆权重非负并归一、以及需要反馈时的 (11)。这些检查分别服务于已证明的性质，不能用一个“全部正参数”替代。

对固定特征上的直接线性编辑，若编辑保持 \(\Delta W X_{\rm keep}=0\)，它只精确保留设计矩阵所代表的线性映射。把编辑接到动态状态后，应在真实递推中检查输入偏差。若可界定其特征扰动 \(\varepsilon\)，定理 2 给出当前 renewal 状态误差最多 \(2\varepsilon\)；如果还有记忆和特征映射，乘以相应已验证增益。这里得到的是有条件的状态保持界，不是所有未见输入的知识保持保证。

具体地，若 \(X_{\rm keep}\in\mathbb R^{d\times n}\) 的列是冻结特征，则精确保护仅延伸到其列空间；当 \(\operatorname{rank}X_{\rm keep}=d\) 时，该条件强制 \(\Delta W=0\)。秩不足时存在可编辑方向，但并不保证新目标在这些方向上可达。实际数值零空间与有限精度加法还需对物化候选重新检查保留输出和更新范数；特征坐标或骨干改变后，旧保持等式须重新验证。

这些定理没有从解析前向算子推出全网权重的闭式最优解。可训练性、直接编辑可行性、长序列状态稳定性和全模态任务能力是不同待验证对象，应分别保留对应的前向复演与质量证据。

## 5. 新增增益定理的独立数值核查

复现脚本：[renewal_gain_check.py](renewal_gain_check.py)；原始结果：[renewal_gain_check.json](renewal_gain_check.json)。固定种子 29122026，使用 SciPy 的 4×4 增广生成元矩阵指数，同时积分两状态、累计期望事件数和仿射常数。该检查不调用 stem 的精确步进实现。

| 检查 | 实际数量或结果 |
|---|---:|
| 随机冻结系数映射 | 1000 |
| 正方形四个角点的传播 | 4000 |
| 两条不同输入的切换轨道 | 50 对，每对 100 段 |
| 状态转移矩阵范数 / 理论收缩上界的最大值 | 0.9999988839929096 |
| 状态偏差 / 卷积增益上界的最大值 | 0.8321351990922233 |
| 累计事件数偏差 / 对应积分增益上界的最大值 | 0.7791926054084787 |
| 观测到的不变域超出量 | 0 |
| 最大观测平均期望事件率 | 0.7503253495308145 |

这些数据核对的是本文件声明的两状态系统及其数值求值，不是完整网络稳定性、训练收益或 Transformer 速度对比。定理 1 的全局最优停止结果来自第 1 节的证明；有限网格上的正值检查不能替代该证明。
