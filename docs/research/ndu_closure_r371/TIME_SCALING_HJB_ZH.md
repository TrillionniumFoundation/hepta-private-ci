# 从离散 NDU 到连续输出控制：时间尺度、HJB 与可检验条件

状态：条件推导。这里研究生成过程的数学时钟；真实 token、音频帧、图像迭代、视频块与计算预算的时钟映射仍须由具体实现定义。本稿不把已有固定 delta=1 的终端训练自动改称连续控制实验。

## 1. 受控输出状态与一步效用

令完整受控状态 \(S_t\) 含语义条件、各模态生成进度、内部记忆、信念、剩余预算与必需输出。给定已训练参数 theta 和动作 a，假设在本节扩散模型中

\[
dS_t=b_\theta(t,S_t,a_t)\,dt+\sigma_\theta(t,S_t,a_t)\,dW_t.
\]

预算可作为无噪声状态分量，漂移为实际资源消耗率的负数。动作可以分配不同模态的生成资源；它不等于把不同类型的输出文件线性相加。联合噪声及其相关性进入 \(\sigma\sigma^\top\)，不能用独立任务混合的方差代替。

所有效用先使用声明过的无量纲尺度。选择时钟步长 \(\Delta>0\)，定义

\[
h_\Delta(u)=(1+\rho\Delta)u+\lambda\Delta\log\cosh u,
\quad \rho\ge|\lambda|,\quad\beta\ge0.
\]

这里 \(h'_\Delta\ge1\)，有唯一递增逆函数。对继续值 \(Y=\phi(t+\Delta,S_{t+\Delta})\)，取

\[
T_\Delta^a\phi
=h_\Delta^{-1}\left(
E_a[Y]+\Delta r_\theta(t,s,a)
-\Delta\beta\left(\sqrt{1+\frac{\operatorname{Var}_a(Y)}{\Delta}}-1\right)
\right). \tag{1}
\]

本节取 continuation gamma=1。若另外加入 \(e^{-\kappa\Delta}\) 折扣，极限中的线性贴现会再增加 kappa；不能重复计算同一贴现。

## 2. 局部生成元一致性命题与证明

设动作集合上的系数和测试函数有足够的有界光滑性与矩控制，使下式关于 a 在所考察紧集上一致成立：

\[
E_a[Y]=\phi+\Delta(\partial_t\phi+\mathcal L_\theta^a\phi)+o(\Delta),
\]
\[
\operatorname{Var}_a(Y)
=\Delta\|\sigma_\theta^\top\nabla_s\phi\|^2+o(\Delta),\qquad
\mathcal L_\theta^a\phi=b_\theta\cdot\nabla\phi+
\tfrac12\operatorname{tr}(\sigma_\theta\sigma_\theta^\top D^2\phi).
\tag{2}
\]

例如标准扩散的适当有界光滑测试函数，或具有对应一致条件矩和消失大跳尾的非负转移近似，可满足该要求。仅均值与协方差的形式相同、但含不消失大跳的离散核不够。

记 \(u_\Delta=T_\Delta^a\phi\)。式 (1) 右侧趋向 phi，且 \(h_\Delta^{-1}\) 稳定，故 \(u_\Delta\to\phi\)。将隐式等式准确移项，而不对未知数值求根误差作假设，得到

\[
\frac{u_\Delta-\phi}{\Delta}
=\frac{E_aY-\phi}{\Delta}+r_\theta
-\beta\left(\sqrt{1+\frac{\operatorname{Var}_a(Y)}{\Delta}}-1\right)
-\rho u_\Delta-\lambda\log\cosh u_\Delta.
\]

代入式 (2) 即得

\[
\lim_{\Delta\downarrow0}\frac{T_\Delta^a\phi-\phi}{\Delta}
=\partial_t\phi+\mathcal L_\theta^a\phi+r_\theta
-\rho\phi-\lambda\log\cosh\phi
-\beta\left(\sqrt{1+\|\sigma_\theta^\top\nabla\phi\|^2}-1\right).
\tag{3}
\]

这是该特定缩放的一致性结论，尚不是对高维神经生成器的全局收敛或训练最优性结论。一致性对动作一致时，才可将极限与动作 supremum 相接。

## 3. HJB、停止与固定策略 BSDE

据式 (3)，连续模型的候选继续方程为

\[
\partial_t V+\sup_{a\in A(t,s)}
\left\{\mathcal L_\theta^aV+r_\theta
-\beta(\sqrt{1+\|\sigma_\theta^\top\nabla V\|^2}-1)\right\}
-\rho V-\lambda\log\cosh V=0. \tag{4}
\]

sup 的达成需另给动作紧致性、连续性及可测选择条件。允许停止、终端值为 G 时，对应障碍问题写成

\[
\max\left\{G-V,\
\partial_t V+\sup_a[\mathcal L_\theta^aV+r_\theta
-\beta(\sqrt{1+\|\sigma_\theta^\top\nabla V\|^2}-1)]
-\rho V-\lambda\log\cosh V\right\}=0,
\quad V(T,s)=G(T,s). \tag{5}
\]

未满足必需输出、预算边界、状态约束和 reset 的地方，需要各自真实边界合同。跨时间质量期望约束也要进入增广状态或约束策略求解，不能直接由式 (4) 无约束求解替代。

固定一个可容许控制、给定平方可积终端值时，相应非反射 BSDE driver 为

\[
f(t,s,a,y,z)=r_\theta(t,s,a)-\rho y-\lambda\log\cosh y
-\beta(\sqrt{1+\|z\|^2}-1),\qquad
dY_t=-f(t,S_t,a_t,Y_t,Z_t)dt+Z_t\,dW_t.
\tag{6}
\]

因为 logcosh 的导数绝对值不超过 1，且 \(z\mapsto\sqrt{1+\|z\|^2}\) 的梯度范数不超过 1，

\[
|f(y,z)-f(\bar y,\bar z)|
\le(\rho+|\lambda|)|y-\bar y|+\beta\|z-\bar z\|.
\]

在 Brownian filtration、渐进可测控制与 driver、\(f(\cdot,0,0)\) 平方可积及终端 L2 等标准条件下，固定策略 BSDE 落入 Lipschitz 存在唯一性框架。这不证明约束最优策略存在，也不证明有 reset 的反射/跳跃版本已经获得相同结论。

## 4. 离散单调性、稳定性与收敛的不同责任

对固定概率、共同 continuation 范围跨度 W，有

\[
\frac{\partial\mathcal R_\Delta}{\partial Y_i}
=p_i\left(1-\frac{\beta(Y_i-\mu)}
{\sqrt{1+v/\Delta}}\right).
\]

若 \(\beta W\le1\)，这些偏导非负且和为 1。沿共同凸值盒连接两组 Y 积分，得到该盒内的单调性与
\(|\mathcal R_\Delta(Y)-\mathcal R_\Delta(\widetilde Y)|
\le\|Y-\widetilde Y\|_\infty\)。
结合 \(h_\Delta^{-1}\) 的 Lipschitz 常数至多 1，得到一步非扩张。动作 sup 与固定 STOP 的 max 保持此性质，前提是这个值盒覆盖所有动作和继续策略。

设终端和 STOP 的绝对值不超过 G0、运行收益绝对值不超过 R0，有限终点 T。取 \(K=G0+TR0\)，并要求 \(\beta(2K)\le1\)。常值比较和 \(h_\Delta(0)=0\) 给
\(\|V_t^\Delta\|_\infty\le G0+(T-t)R0\)。
证明为从终端反向归纳：继续值在前一界内，风险算子由单调性夹在两个常值之间，加一步收益最多增加 \(\Delta R0\)，逆变换不增大绝对值；STOP 也满足该界。界不依赖步数。

这已经证明一个明确有限值盒模型的一致性、单调性与稳定性分量。要使用完整粘性解收敛定理，还需核实整个离散算子的测试函数/局部化条件、边界与终端一致性、实际空间插值/概率近似，以及极限障碍方程的比较原理。不能仅凭某条轨迹满足 beta W 条件就把这些前件记为完成。原生算子数值门通过同样不自动证明它们。

## 5. 固定风险尺度会得到另一个连续问题

若风险尺度固定为 \(D>0\)，仅把偏好变换和 running reward 按真实时钟 Delta 缩放，风险惩罚是
\(D\beta(\sqrt{1+v/D}-1)\)。
有理化得到

\[
\frac{D\beta(\sqrt{1+v/D}-1)}{\Delta}
=\frac{\beta(v/\Delta)}{\sqrt{1+v/D}+1}
\longrightarrow \frac{\beta}{2}\|\sigma^\top\nabla\phi\|^2.
\tag{7}
\]

它对应二次 z 风险 driver，不是式 (3) 的平方根 driver。若风险尺度为 \(D_\Delta=\kappa\Delta\)，极限则为
\(\beta\kappa(\sqrt{1+\|z\|^2/\kappa}-1)\)。
这三个合同不可混用。

如果连 h 都保持固定，例如 \(h(u)=3u/2\)，而继续值恒为 1、running reward 与风险均为 0，则每一步输出为 2/3，
\((T_\Delta1-1)/\Delta=-1/(3\Delta)\)。
所以它没有上述有限生成元。已有 delta=1 的终端训练仍是合法离散目标，只是不能靠把步长名称改成 dt 获得同一个连续 NDU 方程。

固定 D 的二次 z driver 不能沿用第 3 节仅要求终端 L2 的 Lipschitz BSDE 结论。反例：rho=lambda=r=0、beta>0、\(\xi=-W_T^4\)（T>0）。xi 属于 L2，但 \(E[\exp(-\beta\xi)]=\infty\)。若存在确定有限初值的标准连续解 \(dY=(\beta/2)|Z|^2dt+Z\,dW\)，Ito 公式使 \(M_t=\exp(-\beta Y_t)\) 成为正局部鞅；局部化和 Fatou 给 \(E[M_T]\le M_0<\infty\)，矛盾。二次 driver 须另核终端界、指数可积性或相应解类；真正有界的 payoff 不因本反例自动失效。

### 数值一致性的误差尺度

用确定性误差界保证式 (3) 保持的一项充分条件是
\(\|\widehat T_\Delta\phi-T_\Delta\phi\|=o(\Delta)\)。
h 的逆 Lipschitz 常数至多1，隐式方程绝对残差 epsilon 至多造成 epsilon 的值误差；固定容差不能自动让 epsilon/Delta 消失。
式 (1) 的方差惩罚对 v 的导数绝对值至多 beta/2，故均值误差 o(Delta)、方差误差 o(Delta)、running reward 误差 o(1) 和标量残差 o(Delta) 是一组充分条件，并须对动作一致。
机器舍入与联合律近似均计入同一预算。固定精度可给出有限最小步长，不能据有限步长数值门宣称任意趋零步长一致性。

## 6. 风险尺度足以改变最优输出动作：精确反例

考虑单步两动作 A、B。A 的继续值恒为 0；B 为

\[
Y_B=\frac38\Delta+\frac43\sqrt\Delta\,\xi,
\quad P(\xi=1)=P(\xi=-1)=1/2,\quad \beta=1/2.
\]

取任意同一个严格递增 h，且 \(0<\Delta\le1/4\)。两动作的共同值跨度为 \(8\sqrt\Delta/3\)，故 beta W 至多 2/3，单调条件成立。

若风险尺度等于 Delta，则
\(\sqrt{1+\operatorname{Var}(Y_B)/\Delta}=5/3\)，
B 的变换前效用为
\(\Delta(3/8-1/3)=\Delta/24>0\)，因此唯一选 B。

若风险尺度固定 D=1，则 B 的变换前效用为

\[
\frac38\Delta-\frac12\left(\sqrt{1+\frac{16}9\Delta}-1\right)<0,
\]

因为两边均为正的平方比较给
\(\sqrt{1+16\Delta/9}>1+3\Delta/4\)
恰当且仅当 \(0<\Delta<40/81\)。故在上述整个步长范围唯一选 A。最优动作发生逆转，不是数值显示差异，也不依赖求根误差。

## 7. 对本项目实现的直接要求

1. 分开记录生成时钟、风险尺度与预算单位。若它们恰好相同，写出该建模选择；不得从固定 profile 默默继承连续语义。
2. 保存同一 context 的联合条件转移，包含动作如何改变漂移、噪声相关性、质量、费用及 STOP 可行性。仅有模态各自边缘预测无法确定这一控制问题。
3. 保留完整初始状态依赖。参数训练可通过有限层精确反向、隐式微分或已验证的连续伴随构造；每条路径均须覆盖 encoder、转移、偏好和费用，而非只优化冻结 head。
4. HIA 实现应先与相同合同的有限模型逐位/有界误差对照，再验证离散近似。机器码执行速度不替代概率模型、步长极限或质量约束的论证。
5. 固定 setup 或 reset 费用应作为独立边界/跳跃费用保留，不能将真实一次性成本按 dt 消去。HCSN first-passage/reset 需额外的边界或跳跃/干预算子。若允许自主 reset，还需排除零成本无限重启；本报告的纯扩散局部推导没有自动包含这些边界。

## 8. 可复核文献与本稿范围

Merton 的连续消费/投资控制提供“状态动力学、可容许动作、跨期目标和动态规划”的参照，不提供把语言、声音、图像、视频直接视作金融资产的同一性。本稿的具体 NDU 生成元、尺度比较和反例由上面的等式推导。

* Merton, R. C. (1971), Optimum Consumption and Portfolio Rules in a Continuous-Time Model, Journal of Economic Theory 3, 373–413. [原文](https://www.sfu.ca/~kkasa/Merton_71.pdf).
* Pardoux, E. and Peng, S. G. (1990), Adapted solution of a backward stochastic differential equation, Systems & Control Letters 14, 55–61. [作者原文](https://www.i2m.univ-amu.fr/perso/etienne.pardoux/_media/papeng1.pdf), DOI 10.1016/0167-6911(90)90082-6. 固定策略的 Lipschitz 条件用于连接标准存在唯一性理论。
* Barles, G. and Souganidis, P. E. (1991), Convergence of approximation schemes for fully nonlinear second order equations, Asymptotic Analysis 4, 271–283. [原文](https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf), DOI 10.3233/ASY-1991-4305. 其单调、稳定、一致和比较原理要求是后续完整数值收敛证明的前件，不能只引用论文名称来代替验证。

本稿不声称现有自然输入模型已经满足扩散近似、最优策略达成、完整收敛或逐模态质量门。时间尺度反例和局部生成元是一条可立即用来冻结后继实验合同的理论结果。


## 9. 已执行的有限算例

一次冻结源码与菜单的有理数实验已完成：24个 affine 一致性案例、6个两动作逆转案例、6个固定 h 发散案例，共36个案例，230条检查全部通过。六个步长从1/4按四分之一递减至1/4096。采用精确整数分数和正数平方比较，没有模型/native/数值求根/backward/训练调用。

[完整源码、菜单与逐项结果](../../../research/ndu_portfolio_continuation_20261229/continuous_control_time_scaling_r371/README.md)已保存。该实验只检验所列有限闭式算例，不能代替非零lambda、一般扩散、障碍边界或自然语义任务的验证。
