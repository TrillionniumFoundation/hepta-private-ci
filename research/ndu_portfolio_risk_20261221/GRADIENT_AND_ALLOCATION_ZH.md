# 条件风险梯度、分层计算预算与混合生成过程

日期：2026-12-21。以下连接延续本目录的条件 entropic/OCE 理论；指数效用、分层抽样、Neyman 分配和风险敏感 HJB 本身不是这里新发明的理论。新工作是把它们接到同一生成 law、共享参数、成本和可测试实现上。每项结论的前提分别给出。

## 1. 点态正比例不意味着全局训练方向正确

对有限输入经验分布，令
\[
V_x(\theta)=-\gamma^{-1}\log\mathbb E_{p_\theta(\cdot|x)}e^{-\gamma R_\theta},\quad
J(\theta)=\mathbb E_xV_x(\theta),\quad
M_x=e^{\gamma(c_x-V_x)}.
\]
假设轨迹支持固定、正概率上的参数映射可微，critic 对模型求导时冻结。已证明的 OCE 模型梯度给出
\[
g=\nabla J=\mathbb E_x\nabla V_x,\qquad
h=\mathbb E_x\nabla_\theta L_x(\theta,c_x)=\mathbb E_x[M_x\nabla V_x].
\]
虽然每个输入的倍率均为正，输入之间的权重变化仍可能反转平均方向。

**明确反例。** 两个输入各占一半，\(\gamma=5\)，净奖励确定：
\[
R_1(\theta)=0.5+\theta,\quad R_2(\theta)=0.5-0.9\theta,\quad |\theta|<0.1;
\quad c_1=0.5+\log(0.1)/5,\quad c_2=0.5.
\]
在 \(\theta=0\)，\(V_1=V_2=0.5\)，\((M_1,M_2)=(0.1,1)\)，因此
\[
J'(0)=(1-0.9)/2=0.05,\qquad h(0)=(0.1-0.9)/2=-0.4.
\]
两个 critic 数值都落在现有 bounded critic 的输出范围内。这个反例否定“正倍率必然保持全局梯度”，不是任何具体训练一定变差的证明。

**一致误差下的方向控制。** 若逐输入 \(|c_x-V_x|\le\epsilon\) 且 \(\|\nabla V_x\|\le G\)，则
\[
\|h-g\|\le (e^{\gamma\epsilon}-1)G,\qquad
\langle g,h\rangle\ge\|g\|\bigl(\|g\|-(e^{\gamma\epsilon}-1)G\bigr).
\]
证明是逐项用 \(|M_x-1|\le e^{\gamma\epsilon}-1\) 和三角不等式。若右侧严格为正，则 population 的 h 是 J 的上升方向。若 J 的梯度局部 L-Lipschitz，沿 h 的充分小普通梯度步还满足
\[
J(\theta+\alpha h)-J(\theta)\ge
\alpha\langle g,h\rangle-\tfrac12L\alpha^2\|h\|^2.
\]
这不直接覆盖随机 K4 梯度、Adam、共享 critic encoder 或迭代后分布漂移。平均 M 接近 1、平均 MSE 小，都不能替代逐输入误差前提。

## 2. 风险一致校准与它不能解决的问题

冻结模型和条件真值 V 时，population gap 精确为
\[
g_\gamma(c-V)=V-L(c)=\frac{e^{\gamma(c-V)}-1-\gamma(c-V)}{\gamma}.
\]
其对标量 c 的梯度为 \(e^{\gamma(c-V)}-1\)，二阶导为 \(\gamma e^{\gamma(c-V)}>0\)。唯一标量最优点是 c=V；网络参数上一般仍非凸。

在 \(R=V=0.5,\gamma=5\) 时，把 critic 从 0.1 改为 0.8，使 MSE 从 0.16 降至 0.09，但 gap 从 0.2270670566 升至 0.3963378141。故有限步 MSE 进展不是风险目标进展。MSE 和 gap 在可实现的点态极限仍具有相同最优值，不能把 MSE 的理想最优点说成错误。

`calibration_pilot.py` 实现 exact-gap warmup，但仍使用完整训练 law 的 oracle 标签。实验显示 gap 改善，并未显示最终 CE5 优于原 OCE。即使 critic 完全准确，有限样本梯度噪声、步长、Adam 状态和生成器表达能力仍是独立问题。

## 3. 分层轨迹估计的正确权重

把固定轨迹支持分成互斥且穷尽的 families \(\mathcal F_f\)。令 \(P_f=\sum_{i\in\mathcal F_f}p_i\)，正质量 family 内抽取 \(I_f\sim p_i/P_f\)。零质量 family 在固定支持假设下贡献零。

给定更新前参数和独立 critic，令
\[
w_i=e^{-\gamma(R_i-c)},\qquad
G_i=w_i\nabla R_i+\frac{1-w_i}{\gamma}\nabla\log p_i.
\]
每个 family 一次抽样的估计量
\[
\widehat h=\sum_fP_fG_{I_f}
\]
满足 \(\mathbb E[\widehat h]=\sum_ip_iG_i=\nabla_\theta L\)。证明直接对各条件分布求期望再求和；同样的权重可无偏估计 critic 梯度。

实现中 P_f、w_i 和 score 系数停止梯度；R_i 和完整 log p_i 不停止梯度。完整 score 已包含 family 概率变化，额外对外层 P_f 求导会重复加入一项，不能当作正确 OCE VJP。

**不能沿用 family-specific LOO。** 一般
\(\mathbb E[\nabla\log p_I\mid I\in\mathcal F_f]=\nabla\log P_f\ne0\)。不同 family 的 baseline 会留下 \(\sum_fP_fb_f\nabla\log P_f\)，不再自动抵消。本次对照双方都用零 baseline。

## 4. 等抽样数下并无无条件方差优势

固定一个标量梯度贡献 G，令条件均值 \(\mu_f\)、方差 \(\sigma_f^2\)。各 family 独立抽样时
\[
\operatorname{Var}(\widehat h_{\rm strat})=\sum_fP_f^2\sigma_f^2,\qquad
\operatorname{Var}(\widehat h_{\rm iid,F})=\frac{\operatorname{Var}_p(G)}F.
\]
这两个量都针对固定参数、固定输入和已给定的 oracle/critic，不等于训练全过程的协方差。

若 family 概率均为 1/F，分层法消除 between-family 均值差导致的那部分方差。若概率不均衡，则不保证较小：两个 family 的质量为 0.99、0.01，第一组贡献为等概率 -1、1，第二组恒为 0，分层方差为 0.9801，而 iid2 方差为 0.495。

新 pilot 对真实共享控制器 `beta[0]` 的全部已访问决策 score 求和，并与 exact CE5 autodiff 对照；只计算初始 32 输入上的单坐标精确方差。完整模型协方差和训练全程风险均未因此解决。

## 5. 训练抽样预算的连续最优分配

在固定 law、已知 \(\sigma_f\)、每 family 独立抽样 n_f 次时，估计器方差为 \(\sum_fP_f^2\sigma_f^2/n_f\)。若一次抽样实际成本为 \(\kappa_f>0\)，连续松弛问题
\[
\min_{n_f\ge1}\sum_f\frac{P_f^2\sigma_f^2}{n_f},\qquad
\sum_f\kappa_fn_f\le B
\]
在 \(B\ge\sum_f\kappa_f\) 时可行。对存在非零方差、资源约束活跃的情形，KKT 给出
\[
n_f^*=\max\!\left\{1,\frac{P_f\sigma_f}{\sqrt{\eta\kappa_f}}\right\},
\]
其中 \(\eta>0\) 由资源约束确定。全零方差时可取各 n_f=1。此式来自凸目标的一阶条件和互补松弛。

它是训练估计器的预算分配，不是推理输出的 Merton 投资比例。未知方差的估计成本、整数约束和真实 sparse execution 仍须单独解决。若用新鲜独立 pilot 决定 n_f，再抽条件训练样本，可保持条件无偏；不能未经分析就用当前抽到的奖励反过来选择保留样本。

## 6. 文本跳跃与媒体扩散的同一风险生成元

为连接离散 token 生成与连续媒体 latent，考虑有限活动、未补偿跳跃扩散状态 Z：漂移 b_a、扩散协方差 \(\Sigma_a=\sigma_a\sigma_a^\top\)、有限跳跃核 \(\nu_a(dz',dc)\)。c 是与下一状态联合建模的一次性跳跃成本，运行成本率为 k_a。所有控制须适应当前信息，状态包括预算、时间、已生成内容和必要的质量 belief。

在固定 \(\gamma>0\)、指数可积、足够光滑的局部 V 下，对
\(V(t+dt,Z_{t+dt})-\lambda k_a dt-\lambda\sum c\)
应用同一个条件 CE，得到续接风险生成元
\[
\mathcal H_aV=b_a^\top\nabla V+\tfrac12\operatorname{tr}(\Sigma_aD^2V)
-\tfrac\gamma2\nabla V^\top\Sigma_a\nabla V-\lambda k_a
+\frac1\gamma\int\!\left[1-e^{-\gamma(V(t,z')-V(t,z)-\lambda c)}\right]\nu_a(dz',dc).
\]
推导中连续扰动的对数矩展开给出二阶风险项；跳跃概率为 O(dt)，须保留完整指数项，不能只保留跳跃方差。随机成本与下一状态留在同一跳跃期望内，不能移到非线性风险算子之外。

若即时 Emit 合法且支付 G，则形式 Bellman 障碍条件为
\[
\max\{G-V,\ \partial_tV+\sup_{a\in\mathcal A(t,z)}\mathcal H_aV\}=0.
\]
Emit 不合法的状态只保留续接方程；预算耗尽等边界另给终值/可行动作。\(\gamma\to0\) 时连续风险项消失，跳跃项收敛为 \(\int(V(z')-V(z)-\lambda c)\nu_a\)，恢复期望控制生成元。

这是给定受控过程和收益下的局部一致推导，不是任意 NDU driver 的通用公式，也没有由此证明神经模型的全局 PDE 解、可实现最优 policy 或训练收敛。工程上应先用已验证的离散条件风险递推，避免先实现未经限定的大型 PDE 求解器。
