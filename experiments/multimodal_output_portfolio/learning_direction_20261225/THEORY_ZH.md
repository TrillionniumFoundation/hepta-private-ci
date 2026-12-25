# 实际 entropic 目标的有限样本方向区间与一步改进条件

日期：2026-12-25。接续的研究源为 `bfffb444e74313430427877dc5c433e64942b266`。
既有 [生成器梯度接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_continuation_20261223/NDU_GENERATOR_GRADIENT_ZH.md)
已经给出完整有限树的 score、pathwise、停止、状态 VJP 和采样接口；
[实际输出接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_actual_score_gradient_20261223/ACTUAL_SCORE_GRADIENT_ZH.md)
已经指出自归一化梯度的有限样本偏差。本文补上可直接检验的误差区间和曲率传播条件，
不把既有梯度公式重新记为新成果。

## 1. 固定一个目标、实际轨迹律和方向

令有限轨迹支持在所考察参数邻域内固定，所有轨迹概率 `p_theta(tau)>0`，
概率和回报对参数二次可微。随机停止写入同一轨迹律；固定最大长度或合法吸收延拓。
`R_theta` 包含所声明的真实净质量与成本，`eta>0` 是冻结偏好。
对于初始 context 混合的 root 目标，context 也属于轨迹，且其分布固定：

\[
J(\theta)=-\eta^{-1}\log E_{p_\theta}e^{-\eta R_\theta}.
\]

固定方向 `d`，定义实际轨迹的方向项

\[
H=\partial_dR-\eta^{-1}\partial_d\log p_\theta,\qquad
g=\partial_dJ=\frac{E[e^{-\eta R}H]}{E[e^{-\eta R}]}.
\tag{1}
\]

方向可以由另一批训练数据产生；条件于那批数据后，把 `theta,d` 冻结，再采集本节的
独立评价轨迹。对同批数据任意选择方向，不由下面的单方向结论覆盖。
实际字节质量不必可微：固定事件的回报与价格无参数依赖时，`partial_d R=0`，
但仍须取得实际执行核的正确 score。不能给确定性 argmax/codec 结果事后附上 softmax 概率。

假设已知总体界 `L<=R<=U` 和 `h_minus<=H<=h_plus`，不是样本观测范围。
令 `D=U-L`、`Delta_h=h_plus-h_minus`、`a=exp(-eta D)`。
`Delta_h=0` 时梯度恒等于该已知常数。否则设置

\[
A=e^{-\eta(R-L)}\in[a,1],\quad
B=(H-h_-)/\Delta_h\in[0,1],\quad
\mu=E[A],\quad \nu=E[AB].
\]

于是 `g=h_minus+Delta_h*nu/mu`。这只是数值平移，保留同一个目标。

## 2. 同一批样本也可给出正确比值区间

取 `N>=1` 个 iid 轨迹，定义 `mu_hat=mean(A)`、`nu_hat=mean(A B)`。
给定 `0<delta<1`，令

\[
b=\sqrt{\log(4/\delta)/(2N)},\quad
\epsilon_\mu=(1-a)b,\quad\epsilon_\nu=b.
\]

有界均值不等式分别给出两侧失败概率至多 `delta/2`；union bound 不要求两个均值彼此独立。
因此以概率至少 `1-delta` 同时有

\[
\begin{aligned}
\mu_-&=\max(a,\widehat\mu-\epsilon_\mu)\le\mu
 \le\min(1,\widehat\mu+\epsilon_\mu)=\mu_+,\\
\nu_-&=\max(0,\widehat\nu-\epsilon_\nu)\le\nu
 \le\min(1,\widehat\nu+\epsilon_\nu)=\nu_+.
\end{aligned}
\]

使用 `0<=nu<=mu` 和严格正的 `mu_minus`，得到同一事件上的方向区间

\[
\boxed{
g_- = h_-+\Delta_h\max(0,\nu_-/\mu_+)
\ \le g\le\
h_-+\Delta_h\min(1,\nu_+/\mu_-)=g_+ .}
\tag{2}
\]

这不需要把自归一化比值宣称为无偏。若区间含零，本批数据不能据此支持正改进方向。
大风险范围使 `a` 很小，区间可以退化为整个 `[h_minus,h_plus]`，必须保留这种结果。
统计前提不能由数据 ID、哈希、保存日志或本函数输入验证自动证明。

有 `K` 个事先冻结方向时，可对共享分母和 `K` 个分子使用
`b=sqrt(log(2(K+1)/delta)/(2N))` 获得同时区间，再从这 `K` 个方向选择。
当前代码只实现单方向版本。也可对全部坐标先建立同时区间，但高维代价与已知界不会消失。

对 mean-conditional 目标，应对每个 context 分别归一化并分配失败概率，再以固定非负
context 权重合成梯度上下界。把全部 context 直接放进一个分母对应 root/pooled 目标。
一般 `c+gamma CE_kappa(r+beta V_child)` 的非兼容时钟仍需要原逐节点 adjoint；本文不会把它
自动替换为单一 terminal CE。对其一个冻结 continuation 的局部 backup 可采用同样区间，
但 continuation 的模型误差及估计依赖另算。

## 3. 有限样本偏差的显式上界

令 `q=nu/mu`、`q_hat=nu_hat/mu_hat`。因为 `mu,mu_hat>=a`，且
`E[nu_hat-q mu_hat]=0`，可直接写出

\[
E[\widehat q-q]
=E\left[(\widehat\nu-q\widehat\mu)
\frac{\mu-\widehat\mu}{\mu\widehat\mu}\right].
\]

随机变量 `A(B-q)` 的均值为零，值域包含于 `[-q,1-q]`；其方差至多 `1/4`。
`Var(A)<=(1-a)^2/4`。iid 平均和 Cauchy–Schwarz 不等式于是给出

\[
|E\widehat g-g|\le
\Delta_h\min\{1,(1-a)/(4a^2N)\}.
\tag{3}
\]

这允许分子、分母共用样本。该界会随风险范围迅速变松，不是小样本近似无偏的依据。
同理对 `C_hat=L-log(mu_hat)/eta`，Jensen 与二阶余项给出

\[
0\le E\widehat C-C\le
\min\{D,(1-a)^2/(8\eta a^2N)\}.
\tag{4}
\]

这里二阶导数 `1/(eta x^2)<=1/(eta a^2)`，均值的一阶项期望为零。
两个偏差界都是固定总体界下的实数结论，不提供自然任务泛化。

## 4. 从正方向到有限更新：显式风险曲率

记倾斜律 `rho_theta=p_theta exp(-eta R)/Z`。有限和逐项微分给出

\[
\partial_d\log\rho=-\eta(H-g),\qquad
\boxed{\partial_d^2J=E_\rho[\partial_d H]
-\eta\operatorname{Var}_\rho(H).}
\tag{5}
\]

假设在整个拟议线段 `theta+u d, 0<=u<=alpha` 上，有已知
`partial_d H>=-B`，且每个参数点的 `H` 值域宽度至多 `W`。端点可以随 `u` 改变。
由有界方差可取方向曲率下界

\[
\partial_d^2J\ge-\mathcal L_d,\qquad
\mathcal L_d=B+\eta W^2/4.
\]

也可使用另行证明的更紧 `L_d`。Taylor 积分余项与式 (2) 给出覆盖事件上的

\[
J(\theta+\alpha d)-J(\theta)
\ge\alpha g_- -\tfrac12\mathcal L_d\alpha^2.
\tag{6}
\]

当 `g_minus>0`、`L_d>0`，且支持/预算/合法性在该线段保持时，
`0<alpha<=g_minus/L_d` 给出至少 `alpha*g_minus/2` 的改进下界。
`L_d=0` 时使用线性下界并仍受合法线段限制。梯度正而步长过大，式 (6) 可以为负。
只在一个点观测到 Hessian 或最大 score，不能作为整段的已知总体曲率界。
跨硬预算门、量化平台、top-k/EOS 支持变化的更新，不能用该平滑证明。

## 5. 可执行验证与接口

`direction_bounds.py` 实现式 (2) 与 (6)，输入是实际轨迹回报、方向项和已知界。
它平移指数以计算估计值；统计范围仍使用显式总体端点。
风险宽度超过当前浮点域时，返回完整方向范围，不伪造正方向。
普通 F64 计算没有向外舍入保证，因此理论覆盖结论还不等于全域机器数区间证明。

`verify_direction_bounds.py` 枚举 Bernoulli(logistic(theta))、回报 `R=Y` 的全部样本计数。
其方向项为 `H=(p-Y)/eta`，真实倾斜成功率为
`p_tilt=p exp(-eta)/(1-p+p exp(-eta))`，所以真实方向为 `(p-p_tilt)/eta`。
对 `p in {1/4,1/2,3/4}`、`eta in {1/4,1,2}`、`N in {4,16,64,256}`，
验证区间覆盖、式 (3)–(4) 的偏差和概率质量。覆盖通过二项分布计数求和计算，不是随机重复次数。
概率/指数求和使用 F64；数学上所枚举的计数集合完整。

另用冻结方向 `+1` 和独立固定种子的 8192 个 Bernoulli(1/2) 参考样本，验证正区间和一步界。
这个模型中 `H'=p(1-p)/eta` 且每点的 `H` 值域宽度为 `1/eta`，
可取整个实轴有效的保守曲率界 `1/(2 eta)`。同时验证更差曲率给出负界、样本不足不给正结论、
极大风险范围保留无信息区间，以及拒绝未知曲率和越过合法线段的请求。

本地首次执行：36 组、3096 个完整计数结果，最小数值覆盖概率 0.999481201171875；
该保守界的目标覆盖为 0.95。8192 样本的方向区间为
`[0.19720751843784023,0.2671168508882381]`，按已知曲率选一步后参考真实收益为
`0.0942773391282547`，覆盖事件上的收益下界为 `0.0388908053284111`。
这是有限律数学验证；真实四模态核、总体界、独立数据与实际回报接线仍须由调用方提供。

## 6. 与工程目标的关系

该接口让训练流程能够区分“估计梯度为正”和“在明确样本假设下支持正方向”，并把结果传到
一个具有已知曲率和可行范围的有限步长。它补的是既有实际 score 接口的采样误差层，
可接入 Hepta 的真实 score/VJP；它不替代生成能力预训练、目标校准或实际输出评价。
HIA 可移植稳定加权和、边界检查和有限归约，但需要独立数值一致性与性能验证。
