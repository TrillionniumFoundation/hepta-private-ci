# 分化之后究竟增加了什么：历史维数、可读出维数与联合零空间扰动

状态：2026-12-09 的新数学推导。未执行本文件建议的模型实验，未修改产品代码。此前 CD=0 三核四臂协议继续保持 input_dim=3；本文件的 input_dim=4、两步历史命题不属于它的预先登记范围。本文件不声称首创，也不将可达状态维数等同任务收益或 RSI。

## 1. 三个不能混淆的命题

1. 同一旧坐标的两个克隆有不同参数或不同数值状态。
2. 输入历史到完整状态的映射能保留更多局部独立变化方向。
3. 这些状态变化能被真实输出读出，并改善同信息、同预算下的任务效用。

第一项不推出第二项。例如两份状态分别是同一个标量的平方和立方，数值不同却仍只有一个局部自由方向。第二项也不推出第三项：额外状态可能被输出矩阵完全消去，或对目标没有用处。

以下从实际 diagonal-SSM 方程得到第二项的一个明确充分条件，再指出当前 rank-one CD 构造对第三项仍有约束，最后推导一个保持初始函数的联合扰动候选。每项结论都限定到所声明的实数方程；IEEE 数值稳定性需要另行验证。

固定源为 [60f4d384 的 models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_pred1/models.py)。实际 `Model._step` 对 diagonal-SSM 使用

\[
s_t=\alpha\odot s_{t-1}+(1-\alpha)\odot\tanh(x_tW+b),
\]

其中 \(\alpha=\operatorname{sigmoid}(\mathrm{decay})\)。head 直接把当前 state 与候选 action 拼接，经 Wh、tanh、Wy 得到 logits；候选 action 不改写历史状态。

## 2. 两步历史的一个严格维数增益命题

### 2.1 条件

取原 input_dim=hidden_dim=4，原输入矩阵 \(W\in\mathbb R^{4\times4}\) 可逆。从零 initial_state 读入两步 \(x_1,x_2\in\mathbb R^4\)，并记 \(z_t=x_tW\)。每个旧状态坐标复制成两个，保留同一输入矩阵列和同一 \(0<\alpha_i<1\)，允许两份 bias 为不同的有限数 \(b_{i,+}\ne b_{i,-}\)。

对每个 i，要求两步实际投影不同：\(z_{1,i}\ne z_{2,i}\)。这些条件描述一个开放集合，不要求增加历史长度到很大，也不要求运行长时间实验。

复制后两份最终状态为

\[
s_{i,\pm}=(1-\alpha_i)
\left[\alpha_i\tanh(z_{1,i}+b_{i,\pm})+
\tanh(z_{2,i}+b_{i,\pm})\right].
\tag{1}
\]

将状态按每个克隆对排列、历史按 \((z_{1,i},z_{2,i})\) 排列，Jacobian 是四个 \(2\times2\) 块组成的分块对角矩阵。设 \(r_\pm(z)=\operatorname{sech}^2(z+b_{i,\pm})\)，则第 i 块为

\[
K_i=(1-\alpha_i)
\begin{pmatrix}
\alpha_i r_+(z_{1,i}) & r_+(z_{2,i})\\
\alpha_i r_-(z_{1,i}) & r_-(z_{2,i})
\end{pmatrix}.
\tag{2}
\]

### 2.2 每个块可逆的证明

有限实数上的 \(r_\pm\) 均严格为正。考虑比值

\[
R(z)=\frac{r_+(z)}{r_-(z)},\qquad
\frac{d}{dz}\log R(z)
=2\left[\tanh(z+b_{i,-})-\tanh(z+b_{i,+})\right].
\tag{3}
\]

tanh 严格单调，所以当两份 bias 不同时，式 (3) 在整个实轴上有同一个严格非零符号。R 因而严格单调；两步投影不同即有 \(R(z_{1,i})\ne R(z_{2,i})\)。于是

\[
\det K_i=\alpha_i(1-\alpha_i)^2
\left[r_+(z_{1,i})r_-(z_{2,i})-
r_+(z_{2,i})r_-(z_{1,i})\right]\ne0.
\tag{4}
\]

按式 (2) 的“输出为行、输入为列”Jacobian约定，从 \((x_1,x_2)\) 到 \((z_1,z_2)\) 的坐标变换有两个可逆 \(W^T\) 块；源码的行向量微分写法则是 \(dz=dxW\)。忽略不影响非零性的行列重排符号，完整 Jacobian 行列式的绝对值为

\[
\left|\det\frac{\partial s_2}{\partial(x_1,x_2)}\right|
=(\det W)^2\prod_{i=1}^{4}|\det K_i|>0.
\tag{5}
\]

因此，**在上述条件下，八维扩后状态对两步八维输入历史的 Jacobian 满秩 8，并在每个这样的点附近存在可微局部逆。** 若 bias 仍完全复制，两个 Jacobian 行相同，原复制映射最多只有 rank 4。

### 2.3 这不是把状态数组长度当能力

若同一个完整八维状态目标函数能精确分解为一个可微四维 encoder \(e:\mathbb R^8\to\mathbb R^4\) 和可微 decoder \(d:\mathbb R^4\to\mathbb R^8\)，链式法则要求

\[
\operatorname{rank}D(d\circ e)\le4.
\]

它与式 (5) 矛盾。因此这个特定、已声明的八维状态映射不能在该开放邻域上由可微四维瓶颈精确重现。结论针对完整状态函数及可微模型，不是任意有限样本近似误差下界，不排除显式历史、额外外部记忆、不连续无限精度编码或更大普通模型。

## 3. 与一次真实冷 Adam 机制的关系

此前 CD=0 推导给出了一个源码可允许的单零输入、零 initial_state、非零分类 loss 构造。原 BPTT 在该构造只改变 diagonal recurrent bias，不改变 Wx 或 decay；经同一全局 clip 和原非零 epsilon 冷 Adam 后，每个 active 克隆对的 bias 符号相反。

因此，如果另外选择本节所需 input_dim=4 与可逆 Wx，该机制的实数结论可以给式 (1)–(5) 提供不同 bias，而保持 W 和 alpha 的条件。一个存在性构造可显式取 Wx=I；这属于声明过的受控参数干预，不是原随机初始化或已训练生产父体的实测事实。也可以保留实际构造器的 W，但必须先对其固定数组证明非奇异，不能把连续 Gaussian 理想化的“几乎处处可逆”冒充有限精度伪随机数组的已核结果。

**当前三核 CD 数值协议的 d=3 没有覆盖这个 d=4 定理。** 不因本推导而更改它的维度、输入、调用数或通过门槛。未来若验证本节，应使用一个新的冻结协议并保留其全部成本。

## 4. 数学满秩仍可能非常脆弱

\(\det K_i\ne0\) 只表示局部可识别，不表示这个逆对噪声稳定。对于每个二维块，

\[
\sigma_{\min}(K_i)=\frac{|\det K_i|}{\sigma_{\max}(K_i)}
\ge\frac{|\det K_i|}{\|K_i\|_F}.
\]

但当 bias 差趋于零、两步投影接近、alpha 接近 0/1，或 tanh 饱和时，最小奇异值可趋于零。由 \(|(\operatorname{sech}^2)'|\le2\)，两份 Jacobian 行之差满足

\[
\|\operatorname{row}_+(K_i)-\operatorname{row}_-(K_i)\|_2
\le2(1-\alpha_i)|b_{i,+}-b_{i,-}|\sqrt{1+\alpha_i^2}.
\]

对单位左向量 \((1,-1)/\sqrt2\) 取值，进一步得到

\[
\sigma_{\min}(K_i)
\le\sqrt2(1-\alpha_i)|b_{i,+}-b_{i,-}|\sqrt{1+\alpha_i^2}.
\tag{5a}
\]

这是新方向可随bias差线性变弱的上界，不是保证达到该上界。新方向可能需要较高数值精度或较大后续分化才能稳定使用；这些条件也不单独保证任务效用。

实际验证应保留完整 Jacobian/解析块、最小奇异值的可靠界、量化与输入噪声下的恢复误差。不能只打印 `matrix_rank == 8`，更不能用任意 NumPy 默认 rank 阈值代替预先声明的可辨认余量。

## 5. 当前 rank-one CD 构造还有一个即时读出上限

沿用独立的 state/head 复制矩阵 \(C,J\)，右逆 \(A\)，原 state→head 矩阵 \(U\in\mathbb R^{4\times4}\)。当前 active 构造使用

\[
U'=AUJ+D,\qquad CD=0,\qquad\operatorname{rank}D=1.
\]

所以

\[
\operatorname{rank}U'\le\operatorname{rank}U+1\le5.
\tag{6}
\]

在该单零输入冷步骤中 Wh 的真实梯度为 0，故这个矩阵在一步后仍不变。对任意数量的**预先固定或外生给定、在当前状态上进行的候选 action 查询**，当前 head 均先把状态压为 \(sU'\)，然后才加 action 项与 bias。把任意有限个这样的查询输出堆叠，仍可写成 \(\Phi(sU')\)，其对 s 的 Jacobian 秩最多为 5。

若自适应查询策略仅依据此前同一head的输出和共同的外部输入，同一 \(sU'\) 的两state也会给出相同的查询/回复轨迹；这是可逐步归纳的不可区分性，分支点处不必存在Jacobian。若查询者能直接读取完整state并令 \(a=a(s)\)，action本身可以携带其它state方向，此时不能再无条件写成 \(\Phi(sU')\)。这个额外信息通道不在本节的head读出限制内。

这不限制加入新 observation 后的整段动态可观测性，也不限制后续 Wh 学习；它精确说明：即使某个后续 d=4 构造已有八维可达状态，也不能仅凭当前 rank-one 扰动宣称八个方向都已被**即时读出**。CD 的初步 clone-gap 检查是较低层机制资格。

## 6. 联合 CD=0 与 JE=0 的初始函数保持

本节明确沿用特定的复制与平均映射：\(C\in\mathbb R^{h\times H}\)、\(J\in\mathbb R^{m\times M}\) 每列恰含一个1且每行至少含一个1，其余元素为0，并取

\[
A=C^T(CC^T)^{-1},\qquad Q=JJ^T,\qquad B=J^TQ^{-1}.
\]

因此CA=I、JB=I，且Q为正对角矩阵。仅要求B为某个任意右逆，不能推出下文式 (8) 的特定平均项；逐元素tanh和导数的交换也依赖上述one-hot复制结构。

考虑两个同时存在的扰动：

\[
U'=AUJ+D,\quad CD=0;\qquad
W'=BW+E,\quad JE=0.
\tag{7}
\]

这里 W 是原 head 输出矩阵 Wy，B 是刚声明的平均右逆。嵌入状态为 sC、action 输入与 bias 仍按 J 复制。初始 head 激活恰为 vJ，因此

\[
\ell'=(vJ)(BW+E)+c=vW+c.
\]

只要 recurrent 方程仍使用已证明的复制映射，这个实数初始函数等式对相同完整历史与任意候选 action 成立。它不声称更新后继续相等，也不涉及 owner 状态重绑定或任何采纳权限。

若 \(\delta\) 是 logits 的同一损失梯度，r 是原 head tanh 导数，则扩后 head preactivation 梯度可以分为

\[
q'=qQ^{-1}J+q_E,
\quad q_E=(\delta E^T)\odot(rJ),
\quad q_EJ^T=0.
\tag{8}
\]

后一个等式来自复制与逐元素 r 的交换关系和 JE=0。对 state 的伴随量为

\[
\lambda'=qU^TA^T+
(qQ^{-1}J)D^T+q_ED^T.
\tag{9}
\]

若额外选择 \(DJ^T=0\)，D 单独存在时第二项也为零；E 单独存在时不能通过 AUJ 给 recurrent 克隆不同信号；**两者同时存在时，交叉项 \(q_ED^T\) 可以非零。** 这提供了一个明确的二因子相互作用假说，而不是“噪声越大越好”。

## 7. 一项保持函数但避免低秩输入头的具体候选

取二复制、相同 h=m=4，并令

\[
K=\begin{bmatrix}I_4\\-I_4\end{bmatrix},\quad
C=J=[I_4\ I_4],\quad
D=\rho KK^T,\quad E=\gamma KF.
\tag{10}
\]

其中 \(\rho>0\)，F 是四行相同的 \((1,-1,0)\)，\(\gamma=1/8\)。此二复制情形采用的平均右逆为 \(A=B=C^T/2\)。于是 CD=0、DJ^T=0、JE=0。这个 D 的 rank 为 4，E 的 rank 为 1；二者的数学职责不同。

固定head activation时，E的rank1意味着 \(\delta\mapsto q_E\) 的线性映射秩至多1，不能把单个当前loss计为四个独立normal信用方向。r随history/action变化时，这个局部方向也可能变化，不能把这一固定activation的限制推广为整个训练轨迹的累计信用秩上限。

对共同/反对称正交坐标，输入矩阵变成

\[
P^TU'P=
\begin{pmatrix}U&0\\0&2\rho I_4\end{pmatrix},\qquad
P=\frac1{\sqrt2}\begin{pmatrix}I_4&I_4\\I_4&-I_4\end{pmatrix}.
\tag{11}
\]

因此当 U 可逆时，U' 可逆，\(\det U'=\det U\,(2\rho)^4\)。这消除了式 (6) 的结构性 rank-5 上限；**它仍不自动证明 logits 或概率查询对八维状态可观测**，因为 Wy、非线性饱和、action 输入和查询选择还可能丢失方向。

在同样零输入/零初态、原 Wy 的前两列为0、第三列为 \(\kappa=1/8\)、label=0 的受控构造中，\(\delta=(-2/3,1/3,1/3)\)，r=1。因此 q_E 上半部均为 -gamma、下半部均为 +gamma，交叉项的两个半部为 \(-2\gamma\rho\) 和 \(+2\gamma\rho\)。若设 \(L=\max|AUJ|\)、\(\rho=1+L\)，原共同项的绝对值不超过 \(L/6\)，而

\[
2\gamma\rho-L/6=1/4+L/12>0.
\tag{12}
\]

所以每个 recurrent 克隆对仍获得相反符号、有明确余量的伴随量。原三个 recurrence 的单步 bias 因子和冷 Adam 证明可在这个新交叉项下重新使用；必须重新核实际代码、数值误差和账单，不把原 rank-one CD 实验自动算成式 (10) 的验证。

## 8. 下一项实验应当怎样最小化

当前仍没有本节的新协议或远端执行。若决定验证，应先完成独立数学审查，再冻结一项有明确目的的研究：

| 项目 | 必须保留的对照与判据 |
|---|---|
| 联合扰动的因果机制 | 同一 source/parent/history/loss/optimizer 的四臂：D=E=0、仅 D、仅 E、D+E；两项单独作用与交叉作用分开 |
| 增加历史可保留方向 | 新 d=4、T=2 的 diagonal case；固定可逆 Wx、不同投影及完整解析 Jacobian。三核 clone-gap 的旧结果不替代这个目标 |
| 状态能被实际读取 | 固定候选 action 集，核真实 logits/probability 的局部响应与不可见方向；U' 满秩只是必要结构条件之一 |
| 稳定性 | 预先固定输入、量化和噪声尺度；报告可靠的最小奇异值与恢复误差，拒绝仅靠尾数差的 rank 宣言 |
| 任务效用 | 在独立新任务上另比显式历史/普通滤波器/同预算普通宽模型。机制成功不授予这项结果 |

这不会要求为每个职责重新制造一个优化器。PERC、MEM、PRED、CTRL、ACT、VERIFY 和 LEARN 共享的基础问题是：保留的信息是否独立、能否按任务读出、信用是否到达正确参数，以及其费用是否值得。干细胞与分化的选择应以这些可检验对象为依据。
