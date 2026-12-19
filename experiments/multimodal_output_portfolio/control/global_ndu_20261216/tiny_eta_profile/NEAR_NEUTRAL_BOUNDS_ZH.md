# 极小风险参数的显式均值近似预算

## 1. 目标与分支含义

当 eta 很小，直接计算 entropic CE 或其梯度可能遇到浮点消减、乘积下溢和比值问题。一条可审核的替代路线是：**只有在明确的 value/gradient 误差预算内，才将真 CE 近似为均值**。请求中的 eta 仍是原目标的风险参数，不能静默改成零。

本稿提供总体偏差界、梯度界和策略 regret 合同。独立的 [tiny-eta profile](README.md) 消费合同做选择；旧 CE 实现及其冻结测试保持原身份。近似许可、总误差预算和机器执行合同分别记录。本稿没有执行新的 oracle，profile 的实际验收由 runtime_compute 单独保存原始回执。

## 2. 共同坐标、幅宽和矩合同

固定一个根条件或已声明的联合根分布。奖励 \(R_\theta\) 可以是完整折扣轨迹回报。定义

\[
\mu_\theta=E_\theta R_\theta,\qquad
C_\eta(\theta)=-\eta^{-1}\log E_\theta e^{-\eta R_\theta},
\qquad R_\theta\in[L,U],\quad W=U-L.
\]

eta>=0、L、U 是固定目标常数，不随 theta 或当前采样批次变化。用于策略选择的幅宽合同须对同一个固定可行策略类成立；仅在某个参数点有效的合同不推出该类上的 regret。允许 W=0。eta=0 按定义单独使用 C_0=mu。

梯度结论还假定有共同参考坐标与密度 \(p_\theta\)，并定义

\[
D=\partial_\theta R_\theta,\qquad S=\nabla_\theta\log p_\theta,\qquad ES=0,
\qquad D_2=(E\|D\|_2^2)^{1/2},\quad S_2=(E\|S\|_2^2)^{1/2}.
\]

D2、S2 是 **L2 范数，不是二阶矩本身**。需要合法交换参数导数和积分，例如在参数邻域内有共同可积支配；单点二阶矩有限不单独证明这一交换。score 必须包含完整联合 law 的适用 policy、gate、reset 和 decoder 因子，各计一次。固定 gap 时保留 V=b-U 的 payoff transport 导数。物理 Fisher trace 必须经过完整参数 Jacobian 拉回，才能用于这里的 S2。R、D、S 之间无需独立。

## 3. 真 CE 与均值的单侧误差

**定理 1。** 对 eta>0，

\[
0\le\mu-C_\eta\le b_{\rm n}:=\frac{\eta W^2}{8}. \tag{1}
\]

这是经典 Hoeffding 有界指数矩不等式的直接形式，出处为 [Hoeffding (1963)](https://doi.org/10.1080/01621459.1963.10500830)。为说明常数和条件，给出自足证明：写 r=R-L，令 \(\phi(s)=\log E e^{-sr}\)，则 \(\phi(0)=0,\phi'(0)=-Er\)，且 \(\phi''(s)=\operatorname{Var}_s(r)\)。指数倾斜后的分布仍支持于 [0,W]，所以

\[
0\le\phi(\eta)+\eta Er
=\int_0^\eta(\eta-s)\operatorname{Var}_s(r)\,ds
\le\eta^2W^2/8.
\]

这里用到有界变量方差至多幅宽平方的四分之一。除以 eta 即得 (1)。eta=0 或 W=0 时 value 偏差为零，单列精确分支。上界超过预算表示这份合同不足以许可近似，不表示每一个更窄的实际分布都违反预算。

## 4. Law 与 payoff 两部分的梯度误差

令 \(t=\eta W\)、\(h=e^{-\eta r}\)、\(Z=Eh\)，于是 \(e^{-t}\le h,Z\le1\)。共同坐标下

\[
\nabla\mu=E[D+rS],\qquad
\nabla C_\eta=\frac{E[hD]+E[(1-h)S]/\eta}{Z}. \tag{2}
\]

**定理 2。** 在第 2 节的梯度合同下，

\[
\boxed{\|\nabla\mu-\nabla C_\eta\|_2
\le \frac{e^t-1}{2}(D_2+WS_2)
\le \frac{\eta W e^t}{2}(D_2+WS_2).} \tag{3}
\]

**证明。** 写 \(w=h/Z\)、\(f(r)=(1-e^{-\eta r})/(\eta Z)-r\)。由 (2)，

\[
\nabla C_\eta-\nabla\mu=E[(w-1)D]+E[f(r)S].
\]

因为 Ew=1，标量有界变量的标准差不超过幅宽的一半，故

\[
\|w-1\|_{L^2}=\operatorname{sd}(h)/Z
\le\frac{1-e^{-t}}{2Z}\le\frac{e^t-1}{2}.
\]

对当前 theta，Z 为常数，\(f'(r)=e^{-\eta r}/Z-1\)，其绝对值在 [0,W] 上至多 \(e^t-1\)。因此 f 的幅宽至多 \(W(e^t-1)\)，标准差至多其一半。由 ES=0，将 f 换成 f-Ef，再对两项分别使用向量 Cauchy–Schwarz，得到第一式；第二式使用 \(e^t-1\le te^t\)。没有假定 payoff 与 score 独立。

逐项三角不等式也能得到较松的 \(\eta e^t[WD_2+(3/2)W^2S_2]\)，与 (3) 兼容。eta=0 时两目标相同；若相应梯度公式有效，梯度偏差为零，不通过 0/0 求极限。

### 无需计算 exp 的有理上包络

当 \(0\le t<1\)，指数级数逐项被 geometric series 支配，故 \(e^t-1\le t/(1-t)\)。因此 exact rational planner 可使用

\[
\boxed{b_{\rm g}^{\rm rat}
=\frac{t}{2(1-t)}(D_2+WS_2).} \tag{4}
\]

输入 eta、bounds、D2/S2 上界和预算若为精确十进制字符串或有理数，(1)、(4) 的比较不需先转 F64，不会把正 eta 或正偏差界下溢为零。t>=1 时此有理上包络无效；可以另用经核验的指数上界或保留原 CE 路径，不能使用负分母批准近似。

D2/S2 缺失时，value 分支可以有独立许可，gradient 近似保持未获证状态。eta=0 也不替代 law-gradient 公式有效性的验收。若要整个策略类或参数邻域上的梯度保证，D2/S2 及正则条件也须在该范围内统一有效。

## 5. Value 小误差不推出 gradient 小误差

令 Rademacher 变量 A 等概率取正负1，\(R_\theta=A s(\theta)\)，\(s(\theta)=(1+\sin(K\theta))/2\)。任意 K 下奖励均在 [-1,1]，均值及其梯度恒为零，但

\[
C_\eta(\theta)=-\log\cosh(\eta s(\theta))/\eta,\qquad
C_\eta'(0)=-\frac K2\tanh(\eta/2). \tag{5}
\]

对固定 eta>0，梯度差能随 K 任意大，而 value 偏差仍至多 eta/2。这里 S2=0，在 theta=0 时 D2=K/2，故 (3) 保留了这个增长。value tolerance 不能自动赋予 gradient tolerance；有界输出也不自动限制完整 encoder/循环网络 Jacobian。

## 6. 极小 eta 的严格预算例子

取 \(\eta=10^{-200}\)、L=-1、U=1，则 \(b_{\rm n}=5\times10^{-201}\)。它满足 \(10^{-12}\) 的近似偏差预算；总 value tolerance 还须扣除采样、机器及其他误差。它不满足 \(10^{-210}\) 的预算。

还有真实分布反例：R 等概率为正负1，则

\[
\mu-C_\eta=\frac{\log\cosh\eta}{\eta},\qquad
\eta/2-\eta^3/12\le\mu-C_\eta\le\eta/2. \tag{6}
\]

由 \(\tanh x\le x\) 和 \((\tanh x-x+x^3/3)'=x^2-\tanh^2x\ge0\)，得 \(x-x^3/3\le\tanh x\le x\)，再积分即得 (6)。对所述 eta，左界已大于 \(10^{-210}\)，所以静默替换确实违反严格预算。整个比较可用 Fraction，不需通过有限精度的 log(cosh(eta)) 观察已经消失的低位。

## 7. Plan 的执行合同

profile 应保留原目标与全部误差项，至少包括：

- 原 eta、固定 bounds、根目标类型和合同覆盖的参数/策略范围；拒绝已经先下溢的浮点输入来冒充精确 eta。eta=0 是独立精确分支。
- value 近似偏差 b_n，以及外部提供的 e_sample、e_num 和其他模型/critic/payoff 误差。只有它们之和不超过 value tolerance，才批准声明范围内的 mean value 分支；缺失项不能默认已证明为零。
- 若申请训练梯度替代，另需共同坐标、换积分、ES=0 合同，D2/S2 有效上界，gradient sampling/numerical 误差及 gradient tolerance。value 许可独立于它。
- 输出明确是“原 CE 的有界均值近似”，附预算与适用条件；不是精确 CE，也没有重采样、clip 或修改原 Brownian reset law。

planner 消费外部误差合同，不会自行验证合同为真。实际 F64 reward 计算、mean reduction、梯度累加、后端非确定性及数据相关范围选择仍需实现提供 e_num 或其验收范围。原 CE 引擎拒绝某数值域时，也不能跳过预算判断强制进入 mean 分支。

若 \(|\widehat\mu-\mu|\le e\)，可报告非对称区间
\(C_\eta\in[\widehat\mu-e-b_{\rm n},\widehat\mu+e]\)，绝对误差至多 b_n+e。采样误差须有固定/可预测 query 与新鲜 IID 条件；完整轨迹内部允许相关。

固定单一根分布时，均值 value 可用有界变量浓缩界；均值梯度估计 \(D+(R-L)S\) 的 L2 范数至多 D2+W*S2，M 个 IID 完整轨迹的方差至多 \((D_2+WS_2)^2/M\)。这不自动给出同批选择策略或连续全参数域的统一保证。

## 8. 单侧偏差进入策略 regret

对固定可行策略类 Pi，假定全部 pi 均满足 \(0\le\mu^\pi-C_\eta^\pi\le b\)，且 \(\sup_\pi|\widehat\mu^\pi-\mu^\pi|\le e\)。若求解器满足
\(\widehat\mu^{\hat\pi}\ge\sup_\pi\widehat\mu^\pi-\epsilon\)，则

\[
\boxed{\sup_{\pi\in\Pi}C_\eta^\pi-C_\eta^{\hat\pi}
\le b+2e+\epsilon.} \tag{7}
\]

证明为
\(\sup C\le\sup\mu\le\sup\widehat\mu+e
\le\widehat\mu^{\hat\pi}+e+\epsilon
\le\mu^{\hat\pi}+2e+\epsilon
\le C^{\hat\pi}+b+2e+\epsilon\)。
单侧风险偏差只出现一次。比较全部可行策略时另加受限策略类 gap。点态 b、仅对选中样本成立的预算或单点小梯度都不证明 uniform 假设及全局 solver epsilon。

在多个不能展平的递归节点使用近似时，要进入原有限 horizon 的逐层误差账本，不能把这里一个根的 b 直接当作整棵递归控制问题的误差。

## 9. 固定输入、平均条件目标与联合根目标

对平均条件 CE \(E_X C_{\eta,X}\)，可逐输入使用固定 W_x 和 eta_x，在同一策略类上得到
\(0\le E_X\mu_X-E_X C_X\le E_X[\eta_xW_x^2/8]\)。
可交换导数/期望且相应界可积时，梯度误差由 \(E_X b_{{\rm g},x}\) 控制；策略 regret 使用该平均的统一偏差加 2e+epsilon。共享 theta 没有被忽略，而是通过显式偏差预算约束平均目标。

对将 prompt 也放入概率分布的联合根 CE，需要覆盖 **prompt 之间差异** 的全局奖励范围。平均 conditional 幅宽不能替代它：两个确定 prompt 奖励分别为正负1时，每个 conditional 幅宽为零，平均 conditional CE 等于均值，但联合根 CE 的风险缺口仍是 (6)。固定输入验收、平均条件风险和联合根风险须分别标明。

## 10. 审阅与验证边界

root、runtime_compute、repo_audit 已独立核对 (3)、(4)、(7) 的代数与条件。本稿仅给证明和计划合同，没有新增采样、模型、训练或数值运行。runtime_compute 独占实现和冻结 profile/预声明 fixtures，并在 root 审核后执行一次有界 oracle；实际结果以其独立原始回执为准。

