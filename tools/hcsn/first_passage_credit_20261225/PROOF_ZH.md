# 固定边界 first-passage 的停时充分统计与 EM

## 1. 模型身份

每个样本含 K 个独立的膜电位 episode。记第 j 段的固定特征列向量为 \(\phi_j\in\mathbb R^d\)，学习参数 \(w\in\mathbb R^d\) 也取列向量。第 j 段从已知正距离 x_j 开始，在固定观测窗 τ_j 内演化：

\[
dU_t=\nu_j\,dt+\sigma_j\,dW_t,\quad U_0=x_j>0,\quad \nu_j=\phi_j^{\mathsf T}w.
\]

代码中的 `X` 形状为 `(N, K, d)`，最后一维保存这些特征坐标：`X[i, j, :]` 对应列向量 \(\phi_{ij}\) 的坐标；`X @ w` 对最后一维收缩，计算 \(\nu_{ij}=\phi_{ij}^{\mathsf T}w\)。

吸收边界为固定的 0。设 H_j=inf{t≥0:U_t=0}，S_j=min(H_j,τ_j)，D_j=1[H_j≤τ_j]。第一次越界时将存储符号改为 d_j，否则保持先前符号。只观察 X、x、σ、τ、候选符号 d 和最终符号 Y。

每段结束后，无论是否越界，下一个 episode 都从指定 x 重新开始；只有存储符号跨段保存，一段最多写入一次。这是时钟重置模型，不能把未重置的连续膜状态当作独立段。

x_j、σ_j>0、τ_j>0 在学习期间固定，仅学习 drift 权重 w。若 x 随 w 或可学习边界变化，下面完整似然的基准项也会变化，不能沿用此二次 M 步。

[He–Xiong, Rollover Risk and Credit Risk, Journal of Finance (2012)](https://www.princeton.edu/~wxiong/papers/rollover.pdf) 式 (1)、附录 (A1)–(A2) 给出几何 Brownian 基本面和 log-distance 变量。固定 V_b 时，x=log(V/V_b) 的 drift 为 r−δ−σ²/2。这里借用固定边界第一穿越结构；停时 EM 是本模块另行建立的学习模型。将 ν 改成 \(\phi^{\mathsf T}w\) 不会自动保留论文的股权定价方程或内生边界均衡。

## 2. hit 与 survival 两类完整密度

省略 episode 下标。第一次越界时间的缺陷密度是

\[
f_\nu(s)=\frac{x}{\sigma\sqrt{2\pi s^3}}
 \exp\!\left[-\frac{(x+\nu s)^2}{2\sigma^2s}\right],\quad s>0.
\]

未越界且终点 y>0 的吸收转移密度是

\[
k_\nu(\tau;x,y)=\frac1{\sigma\sqrt{\tau}}
\phi\!\left(\frac{y-x-\nu\tau}{\sigma\sqrt{\tau}}\right)
\left[1-\exp\!\left(-\frac{2xy}{\sigma^2\tau}\right)\right].
\]

它由漂移热核和镜像项得到，在 y=0 为零且内部非负；此写法避免两个接近密度的直接相减。

潜变量只需记录 (S,Δ)，其中 Δ=U_S−x：

- hit：S=H∈(0,τ]、Δ=−x，密度 f_ν(S)；
- survival：S=τ、Δ=y−x，密度 k_ν(τ;x,y)。

两类支集和基准测度都与 ν 无关。展开指数便得到共同密度比：

\[
\frac{p_\nu(S,\Delta,D)}{p_0(S,\Delta,D)}
=\exp\!\left[\frac{\nu\Delta-\nu^2S/2}{\sigma^2}\right].
\]

因此完整对数似然为
\[
\log p_\nu=\text{常数}+\frac{\nu\Delta}{\sigma^2}
-\frac{\nu^2 S}{2\sigma^2}.
\]

这是停时 Brownian 似然在固定支集上的具体形式；无需把整条离散化 Brownian 路径传给训练器。

## 3. 概率、充分统计及 ν=0 极限

令 z=x/(σ√τ)、u=ν√τ/σ，

\[
A=\Phi(-z-u),\quad B=e^{-2\nu x/\sigma^2}\Phi(u-z),\quad
p=A+B,\quad q=1-p.
\]

p 是窗内第一次触达概率。设 I=E[S1(D=1)]、J=E[Δ1(D=0)]。当 ν≠0：

\[
I=\frac{x(B-A)}{\nu},\qquad J=\nu\tau q+2xB.
\]

因为 \(\partial_\nu p=-2xB/\sigma^2\)，将完整 score 积分到 hit 部分有
\[
\sigma^2\partial_\nu p=-xp-\nu I,
\]
解出 I。survival 部分则给出
\[
\sigma^2\partial_\nu q=J-\nu\tau q=2xB.
\]

ν=0 是可去奇点。对 B−A 求一阶连续极限：

\[
I_0=\frac{2x\sqrt{\tau}}{\sigma}\phi(z)
-\frac{2x^2}{\sigma^2}\Phi(-z).
\]

需要的条件矩为
\[
E[S\mid D=1]=I/p,\quad E[\Delta\mid D=1]=-x,
\]
\[
E[S\mid D=0]=\tau,\quad E[\Delta\mid D=0]=J/q.
\]

J 和 survival 位移可为负，不应裁成非负。条件 hit 平均时长关于 ν 为偶函数；ν=0 时等于
\[
\tau z\left[\frac{\phi(z)}{\Phi(-z)}-z\right].
\]

## 4. 小 drift、近边界和尾部的稳定表示

实现不直接计算 (B−A)/ν，也不以 1−p 恢复很小的 survival 概率。定义 Mills 积分

\[
M(c)=\frac{\Phi(-c)}{\phi(c)}
=\sqrt{\frac\pi2}\operatorname{erfcx}(c/\sqrt2)
=\int_0^\infty e^{-ct-t^2/2}\,dt
\]
及正的对称 divided difference
\[
D(c,h)=\frac{M(c-h)-M(c+h)}{2h},\qquad D(c,0)=1-cM(c).
\]

积分形式为
\[
D(c,h)=\int_0^\infty t e^{-ct-t^2/2}\operatorname{sinhc}(ht)\,dt>0.
\]

因此 D 关于 h 为偶函数且连续，可把公式改写成

\[
p=\phi(z+u)[M(z-u)+M(z+u)],\quad
q=\phi(z+u)\,2zD(-u,z),
\]
\[
\frac{E[S\mid D=1]}{\tau}
=\frac{2zD(z,u)}{M(z-u)+M(z+u)},
\]
\[
\frac{E[\Delta\mid D=0]}{\sigma\sqrt{\tau}}
=u+\frac{M(z-u)}{D(-u,z)}.
\]

这同时移除了显式 1/ν 和小 q 分母。较小概率先在 log 域计算，再用 log1p 得到较大概率的 log；p、q、log p、log q 分别保留，即使 p 舍入为 1，独立计算的小 q 仍保留。

|h|≤0.05 时，代码采用有限展开
\[
D(c,h)\simeq-\sum_{m=0}^{6}
\frac{M^{(2m+1)}(c)}{(2m+1)!}h^{2m},
\]
\[
M'=cM-1,\qquad
M^{(n)}=cM^{(n-1)}+(n-1)M^{(n-2)}.
\]

这里是截断到 13 阶奇导数的 FP64 近似，不把有限多项式称为所有 h 的精确恒等式。实数模型使用完整 divided difference；高精度和独立积分核查提供实测精度，没有全域浮点误差上界或机器算术的形式化证明。

数值合同为 1e−8≤z≤12、|u|≤8；x、σ、τ 各在 [1e−12,1e8]，|ν|≤1e12。所有输入有限，x、σ、τ 严格为正，最终标签证据至少 1e−200。超出此合同拒绝，数学公式本身并不只在此范围内成立。

## 5. 只有最后写入标签时的后验

c∈{0,1} 表示当前存储符号是否等于 Y，m_j=1[d_j=Y]。设 f_{j-1}(c) 是写入前状态概率，B_j(c) 是第 j 次写入后状态的未来终点概率：

\[
f_j(c)=q_jf_{j-1}(c)+p_j1[c=m_j]\sum_{c'}f_{j-1}(c'),
\]
\[
B_{j-1}(c)=q_jB_j(c)+p_jB_j(m_j),\qquad B_K(c)=c.
\]

f_0 集中在 c=1[d_0=Y]，证据 Z=f_K(1)。令
\[
H_{1j}=\left(\sum_c f_{j-1}(c)\right)B_j(m_j),\qquad
H_{0j}=\sum_c f_{j-1}(c)B_j(c).
\]

p_jH_{1j}+q_jH_{0j}=Z，故后验充分统计为
\[
\bar S_j=\frac{I_jH_{1j}+\tau_jq_jH_{0j}}Z,
\qquad
\bar\Delta_j=\frac{-x_jp_jH_{1j}+J_jH_{0j}}Z.
\]

使用无条件矩后无需除以很小的 p_j 或 q_j，只除以观测证据 Z。独立验收另外枚举 2^K 个写入历史，比较全部后验矩；solver 不读取真实写入、停时、路径或生成权重。

## 6. M 步、梯度与单调性

加入 λ||w||²/2，λ>0。旧参数后验给出：

\[
H=\lambda I+\sum_{i,j}\frac{\bar S_{ij}}{\sigma_{ij}^2}
\phi_{ij}\phi_{ij}^{\mathsf T},\qquad
r=\sum_{i,j}\frac{\bar\Delta_{ij}}{\sigma_{ij}^2}\phi_{ij},
\qquad w^+=H^{-1}r.
\]

H 正定，M 步唯一。代码以 Cholesky 求解。实际观测目标梯度为
\[
\nabla_wF=\sum_{i,j}\phi_{ij}
\frac{\nu_{ij}\bar S_{ij}-\bar\Delta_{ij}}{\sigma_{ij}^2}+\lambda w.
\]

支集固定，标准 EM 的 Jensen/KL 分解给出
\[
\ell_{\rm post}(w^+)-\ell_{\rm post}(w)
\ge Q(w^+\mid w)-Q(w\mid w)\ge0.
\]

因此精确实数 E/M 步不增加带先验负对数似然。浮点有限验收不代替定理；它也不保证非凸观测目标全局最优、参数可识别或所有初值收敛。无约束 M 步若离开数值合同，代码拒绝继续，不裁剪后再声称精确 M 步。

与固定方差 Gaussian latent-score 模型不同，H 中的 \bar S 随迭代变化，通常不能缓存一次 Cholesky 后永久复用。每步法矩阵和求解为 O(NKd²+d³)，前后向概率及矩为 O(NK)，分数为 O(NKd)。后向概率消息仍然存在，解析 M 步不代表已经证明训练更快。

## 7. 身份反例与未覆盖的扩展

ν=0、x=σ√τ 时，first-passage 概率是 2Φ(−1)=0.3173105078629141；只看终点低于边界的 Gaussian tail 是 Φ(−1)=0.15865525393145707。两者不是改名后的同一模型。

一般 moving boundary 的 hit/survival E 步不再使用本文件的闭式矩。已知且不依赖参数的移动边界，停时密度比的思路仍可能保留二次完整目标，但须另求对应的后验矩，不能据此宣称已实现。已知线性边界 b(t)=ct 是可转换特例，drift 要改成 ν−c。x=σ=τ=1、ν=0、c=0.5 时，正确概率为 0.4901383399453298，不是固定边界的 0.3173105。

若边界或 x 本身随学习参数变化，完整支集/基准项与参数的关系改变，当前 M 步推导不能直接沿用。状态依赖 drift、窗口内反馈、未重置膜状态、窗口内多次放电、联合学习 σ 或 τ，都需要新的后验或辅助目标。

本模块没有训练 He–Xiong 权益恢复力，没有把两个金融价值通道组成闭环神经元，也没有把权益 smooth-pasting 扩展到全部概率通道。新增的是固定边界、给定时钟、线性 drift、最后符号监督的第一穿越学习原型，不是全模态 backbone 的 BP 替代方案。
