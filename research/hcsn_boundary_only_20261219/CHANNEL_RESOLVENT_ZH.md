# 双通道的首达支付解释、结构依赖与边界梯度

## 1. 问题与结论

本节补充现有 reset-QVI 与连续质量流模型的通道含义。已有实现的两个局部特征，固定物理参数后为

\[
C(s)=A[e^{-\lambda s}-1+\lambda s],\qquad
P(s)=(1+\lambda s)e^{-\lambda s},\qquad s>0,
\]

其中 \(s=V-b\)、\(A=a/(\rho\lambda)>0\)。在动作区域扩展为 \(C(s)=0,P(s)=1\)。下文证明：P 是一个明确的首达时刻支付的折现期望，也可以写成 R 的 resolvent；它不是普通违约概率。C 与 P 在固定物理参数下由同一个标量 margin 决定，并满足一个精确微分恒等式。两通道在边界附近的输入梯度均趋于零，因此不能仅凭 smooth-pasting 推出训练更快。

这些推导适用于本仓声明的常系数局部模型。它们没有把原金融论文的债务、股权及清算机制等同于重复放电，也没有证明非平稳耦合网络的全局最优边界。He–Xiong 的研究提供内生违约边界和价值匹配的建模启发；本文的 reset、风险支付和有限质量流仍需按各自定义检验。原始来源：[Rollover Risk and Credit Risk, Journal of Finance 67(2), 2012](https://www.princeton.edu/~wxiong/papers/rollover.pdf)。

## 2. 局部首达问题

在固定边界的相对坐标中，设

\[
dS_t=\mu\,dt+\sigma\,dW_t,\quad S_0=s>0,\quad
\tau=\inf\{t\ge0:S_t\le0\},\quad \rho>0,\ \sigma>0.
\]

所有含 \(e^{-\rho\tau}\) 的支付在 \(\tau=\infty\) 时定义为零。记

\[
D=\sqrt{\mu^2+2\sigma^2\rho},\qquad
\lambda=\frac{\mu+D}{\sigma^2}>0,\qquad
\kappa=\lambda D=\rho+\tfrac12\sigma^2\lambda^2.
\]

\(\lambda\) 满足 \(\tfrac12\sigma^2\lambda^2-\mu\lambda-\rho=0\)。负漂移的实际实现可使用等价且避免相消的 \(\lambda=2\rho/(D-\mu)\)。生成元为 \(\mathcal L=\mu\partial_s+\tfrac12\sigma^2\partial_{ss}\)。

### 命题 1：风险通道是时间加权的首达支付

在上述条件下，

\[
R(s)=\mathbb E_s[e^{-\rho\tau};\tau<\infty]=e^{-\lambda s},
\]

\[
\boxed{P(s)=\mathbb E_s[(1+\kappa\tau)e^{-\rho\tau};\tau<\infty]
=R(s)-\kappa\,\partial_\rho R(s).}
\]

这里 \(\partial_\rho\) 固定 \(s,\mu,\sigma\)，κ 是在该物理点计算的系数，未随微分展开。

**证明。** 函数 R 满足 \((\mathcal L-\rho)R=0\)、R(0)=1，且在非负状态上有 0<R≤1。将 Itô 公式用于停止过程 \(e^{-\rho(t\wedge\tau)}R(S_{t\wedge\tau})\)，先作局部化再取期望。未首达部分的终值绝对值至多 \(e^{-\rho t}\)，故 t→∞ 后消失，得到第一式。ρ 在任一严格正的紧邻域内，\(\tau e^{-\rho\tau}\) 有统一有界的支配函数，因而可以在期望内微分：

\[
-\partial_\rho R(s)=\mathbb E_s[\tau e^{-\rho\tau};\tau<\infty].
\]

又 \(\partial_\rho\lambda=1/D\)，所以 \(-\partial_\rho R=(s/D)e^{-\lambda s}\)。代入 κ=λD 即得到 P。证毕。

虽然最终 0<P≤1，支付 \((1+\kappa t)e^{-\rho t}\) 本身并非指示变量。κ>ρ，故该支付在一段正时间内还可超过 1。这不妨碍期望恰等于 \((1+\lambda s)e^{-\lambda s}\)，但禁止把 P 直接命名为普通概率或普通欧式 put 的价格。

### 推论 1：带源项的 killed resolvent

微分 R 的方程得到 \((\mathcal L-\rho)\partial_\rho R=R\)，从而

\[
(\mathcal L-\rho)P=-\kappa R,\qquad P(0)=1,\quad P(+\infty)=0.
\]

因此同样可写为

\[
P(s)=\mathbb E_s\left[e^{-\rho\tau}
+\int_0^\tau e^{-\rho t}\kappa R(S_t)\,dt\right].
\]

第一项为首达支付，第二项为到首达前累积的折现风险暴露。二者不要求引入一条独立的隐含随机状态；这是同一首达过程的两个函数。

### 自由边界随折扣改变时的注意点

上述偏导固定 margin。若在固定绝对状态 V 下令自由边界随 ρ 变化，即 \(s(\rho)=V-b(\rho)\)，则

\[
\frac{dR}{d\rho}=\partial_\rho R+\lambda R\frac{db}{d\rho},
\qquad
P=R-\kappa\frac{dR}{d\rho}+\kappa\lambda R\frac{db}{d\rho}.
\]

忽略最后的边界项，就不再是命题 1 的支付。移动边界、物理参数训练和停时分布的变化需要分别处理。

## 3. Call surplus 的相同生成元解释

### 命题 2：C 的 killed running-value 表示

设 a>0，则 C 是满足零边界、至多线性增长的下列方程的解：

\[
(\mathcal L-\rho)C=-g(s),\qquad C(0)=0,
\quad g(s)=a\left(s-\frac\mu\rho-\frac1\lambda\right).
\]

并且

\[
C(s)=\mathbb E_s\int_0^\tau e^{-\rho t}g(S_t)\,dt.
\]

**证明。** \((\mathcal L-\rho)R=0\)，\((\mathcal L-\rho)1=-\rho\)，\((\mathcal L-\rho)(\lambda s)=\mu\lambda-\rho\lambda s\)。将三项代入 C 的定义便得该方程。停止的 Dynkin 公式给出有限时间表示；C 至多线性增长，而 Brownian 过程的一阶绝对矩至多按 \(1+t+\sqrt t\) 增长，所以折现终值的期望趋于零。相同论证作用于任意两个具有同样增长条件的解之差，给出唯一性。证毕。

g 在一部分状态上可为负；C 的非负性由 \(e^{-z}-1+z\ge0\) 得到，不能由“每时刻现金流非负”推出。现有完整 reset-QVI 价值还含边界基值与重复启动的 renewal 条件；此处解释的是其 surplus 形状。

## 4. 两通道的精确关系与表达维数

### 命题 3：固定物理参数下的微分恒等式

对 s>0，

\[
\boxed{P(s)=1-\frac{sC'(s)-C(s)}{A}.}
\]

**证明。** 写 z=λs、F(z)=e⁻ᶻ−1+z，则 \(sC'-C=A[z(1-e^{-z})-(e^{-z}-1+z)]\)
\(=A[1-(1+z)e^{-z}]\)。代回即可。动作区域的常数扩展也满足这一恒等式。证毕。

这意味着，已知物理参数时，单个神经元的两通道轨迹处于一维特征曲线上。给它们两个权重可改变动力学非线性形状，但不能因此把单个 margin 的信息维数算成两个。若 a、ρ、λ 等也作为未知参数变化，则幅度和曲线本身改变；上述固定参数结论不能直接用来断言所有参数同时不可辨识。

在 s>0，\(C'(s)=A\lambda(1-e^{-\lambda s})>0\)，故精确的 C 可局部反推 s。该事实不提供统一的数值条件数，接近边界时反问题会退化。

## 5. smooth-pasting 同时带来的梯度退化

在 z↓0 时，

\[
\frac{C}{A}=\frac{z^2}{2}-\frac{z^3}{6}+O(z^4),\qquad
P=1-\frac{z^2}{2}+\frac{z^3}{3}+O(z^4).
\]

因此两通道均满足 value matching 和一阶 smooth-pasting；它们相对 margin 的导数为

\[
C'(s)=A\lambda(1-e^{-z}),\qquad
P'(s)=-\lambda z e^{-z},
\]

都在边界趋于零。映射 \(s\mapsto(C/A,P)\) 到边界输出的距离为 O(s²)，不存在覆盖边界邻域的正下 Lipschitz 常数。只传递这两个标量不会自动消除梯度消失，也不能以“解析解”推出良好的参数辨识条件。

动作区域的常数扩展使两个通道全局为 C¹，但一般非 C²：C 的活动侧二阶导数为 \(A\lambda^2\)，P 为 \(-\lambda^2\)，动作侧均为零。无硬阶跃不等于无限阶光滑。

本仓的边界消息 b 另有重要作用。在固定物理 reset-QVI 的活动分支，

\[
\frac{db}{dc}=\frac{\epsilon}{\epsilon+q(1-e^{-y})}\in[\epsilon,1],
\qquad y=\lambda(H-b),\quad q=e^{-\rho r},\ \epsilon=1-q.
\]

故直接保留 b 的路径可以避免只经 C、P 的二阶接缝信息瓶颈。它仍受 ε、跨层连接、动力学 Jacobian 及长时间传播条件限制；均匀收缩可以稳定扰动，同时也可以衰减长程梯度，不能同时无条件推出无限长记忆。

## 6. 对 Hepta 实现的具体含义

1. 若需要普通折现首达风险，单独暴露 R=e⁻ᶻ；若需要与 Call surplus 同样一阶平滑的风险暴露，使用上面的 P，并把支付和源项写入契约。
2. Channel A/B 的恢复与再生符号来自它们进入速度、控制或能量方程的方式。价值函数本身不会自动成为物理力。
3. 训练和编辑应同时检查输出预测、边界消息以及潜态的可辨识性；低预测误差不能推出唯一权重或唯一初态。
4. 本节不修改已发布资格实验的特征、数据或拟合设置。新增 R 或多折扣通道需要另行冻结消融协议，不能混入原结果。
5. HIA 的实现契约可直接采用这些标量恒等式、边界值、导数和失败域作为功能核对目标；仍需实际的浮点、特殊函数、向量化与设备后端支持。
