# 从固定时间状态块到可学时间状态单元：数学合同

本轮建立未舍入 backward Euler 的精确实数导数和离散 adjoint，设计固定
float64 有限差分夹具。写入时尚未执行夹具；所有计划调用数均为计划值。
先由根代理发布源码并外部固定 source pin，再运行。旧原生源码不修改。

部署域取自相邻 `hia_temporal/CONTRACT.md`：状态 Q24，`S=2^24`；
`delta=T/256`、`T=0..512`；`lambda=L/256`、`L=64..512`；
`omega=O/256`、`O=-768..768`；drive 两坐标为 `U/4096`、`U=-4096..4096`。
本文的导数首先属于这些网格点所在的连续参数盒，不属于整数转移的梯度。

## 1. 一步更新与精确 Jacobian

令

\[
J=\begin{pmatrix}0&-1\\1&0\end{pmatrix},\quad
F=-\lambda I+\omega J,\quad A=I-\delta F,
\quad B=A^{-1},\quad z=B(h+\delta v).
\]

写 `a=1+delta*lambda`、`b=delta*omega`，则

\[
A=\begin{pmatrix}a&b\\-b&a\end{pmatrix},\qquad
B=\frac1{a^2+b^2}\begin{pmatrix}a&-b\\b&a\end{pmatrix}.
\]

在正衰减率和非负时间步下，A 始终可逆。对隐式方程
`Az=h+delta*v` 微分，得到

\[
\boxed{D_hz=B,\qquad \partial_\lambda z=-\delta Bz,\qquad
\partial_\omega z=\delta BJz,\qquad D_vz=\delta B.}
\]

例如 `dA/domega=-delta*J`，逆矩阵微分的负号因此抵消；不能把频率导数
写成负号。lambda 与 omega 两列相互正交，且二范数相等，因为 B 与 J
可交换、J 为九十度旋转。`delta=0` 时状态 Jacobian 是 I，四个参数列全零。

若把时间步也作为连续变量，则另有

\[
\partial_\delta z=B(Fz+v).
\]

本轮夹具固定时间步，只数值检查状态及四个参数导数；时间步公式属于数学
推导，没有被冒充为本轮已执行的有限差分覆盖。

## 2. 跨时间离散 adjoint

固定一条未舍入轨迹

\[
h_{t+1}=B_t(h_t+\delta_t v_t),\qquad
\mathcal L=\sum_{t=0}^{N}\ell_t(h_t)+R(\theta).
\]

每一步参数和 drive 先视为外生量。令 `a_N=grad ell_N(h_N)`，从后向前计算

\[
b_t=B_t^\top a_{t+1},\qquad
a_t=\nabla\ell_t(h_t)+b_t,
\]

\[
g_{\lambda,t}=-\delta_t b_t^\top h_{t+1},\quad
g_{\omega,t}=\delta_t b_t^\top Jh_{t+1},\quad
g_{v,t}=\delta_t b_t.
\]

其中 `a_0` 是初态导数。共享参数需要累加其所有时间步直接贡献；若有 R
或损失显式依赖参数，还要加入对应直接导数。不能只保留最后一步梯度。
零时间步不产生参数梯度，但仍传递状态 adjoint，并加入该观察点的损失导数。

若 `v_t=g_psi(h_t,x_t)`，完整状态 Jacobian 变为
`B_t (I+delta_t*D_h g_psi)`，psi 梯度由 `g_v,t` 再经 drive 网络反传。
若 lambda、omega 也依赖当前状态，同样需要它们的链式项。
当前参考代码仅实现外生参数/drive 的精确偏导；没有隐含这些额外链式项。

## 3. 可行参数化、投影及稳定范围

连续可行盒为

\[
K=[1/4,2]\times[-3,3]\times[-1,1]^2.
\]

可用原始参数 r 映射

\[
\lambda=1/4+(7/4)\sigma(r_0),\quad
\omega=3\tanh r_1,\quad v=(\tanh r_2,\tanh r_3).
\]

Jacobian 为对角阵，元素分别为 `(7/4)*sigma*(1-sigma)`、
`3*(1-tanh(r1)^2)`、`1-tanh(r2)^2`、`1-tanh(r3)^2`。
共享映射参数的梯度为该对角阵乘上各步参数梯度之和。实数映射到开区间；
浮点饱和可能落到闭端点，仍在可行盒内。饱和也会令梯度很小。

另一种明确的连续优化规则是

\[
\theta^+=\Pi_K(\theta-\eta\nabla\mathcal L(\theta)).
\]

这里 `Pi_K` 是逐坐标区间裁剪的欧氏投影。若连续目标在 K 上有 beta-Lipschitz
梯度，则投影最优性与光滑性给出

\[
\mathcal L(\theta^+)\le\mathcal L(\theta)
-\left(1/\eta-\beta/2\right)\|\theta^+-\theta\|^2.
\]

因此经证明的 `eta<=1/beta` 可给下降条件。没有确定 beta 或步长验证时，
不能凭稳定的前向动力学就声称任意 SGD/Adam 更新会下降。边界投影不可处处
微分；本轮有限差分验证连续内点，不验证穿过 clip 边界的梯度。

状态传播的二范数增益为

\[
q=\|B\|_2=\frac1{\sqrt{(1+\lambda\delta)^2+(\omega\delta)^2}}
\le\frac1{1+\lambda\delta}.
\]

对外生 drive，已有半径 8 的不变性继续成立；正时间步严格收缩状态差。
参数 Jacobian 满足 `||d_lambda z||,||d_omega z|| <= delta*q*||z||`，
`||D_v z||=delta*q`。它们有界，但多步损失仍可累积梯度，不能推出训练稳定。
若 drive 反馈的 Lipschitz 常数为 Lv，状态增益上界是
`(1+delta*Lv)/(1+delta*lambda)`；仅限制 lambda 下界不足以保证反馈系统收缩。
对正时间步，`Lv<lambda` 是该充分界下的严格收缩条件。

## 4. 连续影子模型与 Q24 部署的不同语义

本轮选用连续影子模型：在未舍入的 h、lambda、omega、v 上计算目标和
adjoint。部署时再独立评价量化参数和 Q24 原生轨迹。连续梯度正确不等于
量化候选目标下降，也不等于参数发生了一个可见的整数网格更新。

有限整数网格本身没有通常的实数导数。若用最近舍入把它扩展为实参数函数，
该函数通常在舍入区间内部为常数、导数为零，在阈值处不光滑。把舍入的
反向导数设为 1 属于另外定义的 surrogate/straight-through 规则，不能说是
真实 Q24 映射的精确梯度。当前代码不实现、也不验证该规则。

比较同一个 delta 的连续轨迹和量化轨迹。记连续下一状态为 z，量化参数
为加帽变量，量化轨迹在最终状态舍入前为 `zhat_pre`。令
`Delta h=hhat-h`、`Delta v=vhat-v`、`Delta lambda=lambdahat-lambda` 等，
则精确恒等式是

\[
\widehat A(\widehat z_{pre}-z)
=\Delta h+\delta\Delta v-\delta(\Delta\lambda I-\Delta\omega J)z.
\]

因为

\[
\|\Delta\lambda I-\Delta\omega J\|_2
=\sqrt{(\Delta\lambda)^2+(\Delta\omega)^2},
\]

包括状态舍入后的误差满足

\[
\boxed{e_{t+1}\le\widehat q_t\left[
e_t+\delta_t\|\Delta v_t\|+
\delta_t\sqrt{\Delta\lambda_t^2+\Delta\omega_t^2}\,\|z_{t+1}\|
\right]+\epsilon_t.}
\]

这里 `qhat` 使用量化后的 lambda、omega，且 `lambdahat>=1/4`。
正时间步最近 Q24 舍入满足 `epsilon<=sqrt(2)/(2*S)<1/S`；零时间步的
native 实现对已准入整数状态精确 identity，所以额外 epsilon 为零。
比较要求两个初态都已满足各自的准入域；任意实数球面初态逐坐标入栅后，
不能不检查就假设仍在半径 8 的球内。

如果部署对连续可行参数使用最近舍入，现有参数网格给出

\[
|\Delta\lambda|,|\Delta\omega|\le1/512,\qquad
\|\Delta v\|\le\sqrt2/8192.
\]

这些误差量级不同于状态的 `2^-24`。在同一个 drive 仅作入栅、两条轨迹
始终使用相同可表示 delta、影子状态范数不超过 8 的条件下，令
`c=||Delta v||+8*hypot(Delta lambda,Delta omega)`，对正时间步有

\[
\frac{\delta\widehat q}{1-\widehat q}\le1/\widehat\lambda\le4.
\]

从而一个保守的全时长界是

\[
e_t\le\max\left\{e_0,\,
\frac{129\sqrt2}{2048}+\frac{1025}{2^{24}}\right\}.
\]

这个约 0.089 的宽界刻意把参数入栅和状态舍入分开；它不是已测误差，更
不能用旧固定参数夹具中的极小状态舍入误差替代。若两轨迹有状态反馈 drive，
`Delta v` 还包括反馈造成的差异，不能继续只用每坐标半个 drive 网格的界。

若 delta 也不同，恒等式还要增加
`(deltahat-delta)*(F*z+v)`，其他参数差项使用 deltahat。因此上面的同时间
步界不能覆盖未经说明的时间入栅、漏掉的时间间隔或不同时间源。

对于状态上 G-Lipschitz 的损失，单步损失差可再用 `G*e_t` 控制。但未确定
G 或真实任务下误差时，仍需直接评价部署后的原生概率/预测质量。

## 5. 参数可辨识性与时间含义

单步 Jacobian 是 2x4，不能同时从两个状态输出辨识四个自由参数。
当 delta>0 时，drive Jacobian `delta*B` 可逆；自由改变 drive 可以补偿
lambda、omega 的变化。具体地，对任何给定 h、z 和可逆候选动力学，

\[
v=(Az-h)/\delta
\]

都能解释该一步，只要该 drive 仍可行。允许每一步自由拟合 drive 的状态
重建成功，不足以证明学到了有意义的记忆衰减率或频率。

若 drive 已知、delta>0 且 z 非零，情况不同。令
`w=(h+delta*v-z)/delta`，则

\[
w=\lambda z-\omega Jz,\qquad
\lambda=\frac{z^\top w}{\|z\|^2},\qquad
\omega=-\frac{(Jz)^\top w}{\|z\|^2}.
\]

因此完全观测、无噪声的一步本身就有解析参数恢复对照。梯度学习在这种
夹具上成功，只能证明更新实现有效；不能宣称超越普通辨识方法。零时间步
或 z=0 时还会退化。部分观测、噪声和可学习读出会带来新的辨识条件。

### 已知 drive、完整状态时的流式解析编辑

根代理提出的多步形式同样成立。令已观测下一状态为 z_t，
`r'_t=z_t-h_t-delta_t*v_t`，设计矩阵的两列为
`[-delta_t*z_t, delta_t*J*z_t]`。两列逐样本正交且等长，所以

\[
D=\sum_t\delta_t^2\|z_t\|^2,\qquad
\lambda_{LS}=-\frac{\sum_t\delta_t z_t^\top r'_t}{D},\quad
\omega_{LS}=\frac{\sum_t\delta_t(Jz_t)^\top r'_t}{D}.
\]

D>0 时只需流式保存 D 和两个分子，即可一次求出该代数最小二乘解。
若有事先指定的非负权重，对三个和式同乘相应权重即可。避免先除以很小的
delta，能减少显式的小时间步噪声放大，但不能消除观测噪声。
其正规矩阵为 `D*I`，故限定 lambda、omega 的矩形连续盒约束时，精确
约束最小二乘解就是分别裁剪这两个解析值。D=0 时无辨识信息，应保留原参数
或显式弃权；小 D 的病态阈值需要在后续辨识协议中预先确定。

这项解析编辑能减少反复优化的成本，但其优化对象必须写清。隐式方程残差为

\[
r'_t+\delta_t\lambda z_t-\delta_t\omega Jz_t
=A_t(\theta)(z_t-z_{pred,t}),
\]

因此其平方范数等于
`[(1+delta_t*lambda)^2+(delta_t*omega)^2]*||z_t-z_pred,t||^2`。
该权重依赖待估参数；最小化代数残差通常不等于直接最小化前向预测 MSE。
有噪声时 z 还同时进入设计矩阵和目标，属于带自变量误差的问题，不能直接
宣称该 LS 无偏或是正确的最大似然估计。解析编辑仍需用真正的前向/native
预测目标验证。若 h、z 仅来自模型自己的无外部目标 rollout，解析逆只是
恢复自身参数，不能作为学习或改进证据。

原生实现也需要新的数值证明。以 `h=(6,0)`、`z=(4,0)`、delta=2、
lambda=1/4、omega=v=0 的合法一步为例，原始整数充分统计项
`T^2*Hz^2=512^2*(4*2^24)^2=2^70`，已经超过 signed64。
因此不能把当前单步核的无溢出证明直接套在解析统计累加器上；需另定缩放、
宽累加器或分块合同并证明误差。本文不实现或执行这些新增原生运算。

另外，对 delta>0，backward Euler 的每步旋转角和等效衰减为

\[
\varphi=\operatorname{atan2}(\delta\omega,1+\delta\lambda),\quad
\lambda_{eff}=\frac{\log[(1+\delta\lambda)^2+(\delta\omega)^2]}{2\delta},\quad
\omega_{eff}=\varphi/\delta.
\]

有限 delta 下它们不等于连续 ODE 的 lambda、omega。学习器可能补偿训练
时间网格的离散化偏差，所以后续研究必须单列未见过的时间间隔，不能把
“在同一离散网格拟合好”直接解释为恢复了生物或物理时间常数。

## 6. 固定夹具与下一步实施顺序

`protocol.json` 预先规定 45 个单步点、两个 12 步轨迹、三个有限差分步长。
单步检查初态和四参数；第一条轨迹独立改变各步参数，第二条共享受约束映射
参数并验证跨时间求和及映射链式法则。目标是包含 h0 在内的固定二次函数，
中心只是数学夹具常量，不是正式训练观察。两个零时间步验证 adjoint 传递。

只有固定的 `2^-16` 相对扰动决定数值验收，其余两个步长也完整保留，不能
事后挑最小误差。主阈值为 `abs_error <= 1e-6 + 1e-6*abs(analytic)`。
结构检查另外验证 B 的二范数恒等式、参数列正交、drive Jacobian 和零时间
行为。有限差分是独立数值交叉检查，数学证明不依赖某个步长误差最小。

若全部完成，计划执行 5,721 次 double BE 前向、5,745 次 resolvent 构造、
45 次局部 linearization、2 次 adjoint 共 24 个反向步、338 次 rollout/目标
评价和 37 次受约束参数映射。HIA kernel 调用、优化器更新、正式训练或确认
样本均为零。这些是预定函数调用计数，不是硬件指令数或已经发生的实验。

建议后续按以下顺序推进：

1. 发布并执行本轮导数夹具，独立复算其误差与真实调用数。若失败，保留失败
   与修订证据，不能改原报告把失败替换为通过。
2. 在单独冻结的辨识协议中固定已知 drive/输入映射，只学习跨步共享的
   lambda、omega。完全观测情形纳入上述解析式或普通最小二乘对照，避免
   把易恢复的教师参数包装成新范式优势。训练和评价时间间隔应独立。
3. 再加入受约束 drive 权重、部分观测及读出，并比较有相同信息、历史访问
   和真实计算账本的普通线性状态空间模型。分别报告时间分布变化、旧任务
   保持和部署后误差。可学习 drive 的辨识和反馈稳定条件要重新说明。
4. 为 HIA 反向计算及参数更新定义新的数值 ABI、量程和溢出证明，保存连续
   master 参数、实际部署网格参数、优化器、状态与时间来源。真实预测身份
   绑定 native 系数、kernel、量化和时间映射；master 参数变化但部署系数
   未变时，不能把它记成新的预测能力。最后通过既有 owner/VERIFY 的事务
   和评价合同验证恢复、准入及功能一致性。

当前阶段仅补齐可学时间状态单元的微分数学与可复核参考实现。原生 forward
已有独立功能证据；原生 backward/参数更新、真实预测收益、持续学习和系统
自改进仍是各自需要实验及集成闭合的工作，不能由本轮 Jacobian 验证代替。
