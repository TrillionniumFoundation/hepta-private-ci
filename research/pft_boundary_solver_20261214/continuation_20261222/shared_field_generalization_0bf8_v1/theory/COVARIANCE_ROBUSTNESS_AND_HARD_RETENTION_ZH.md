# 固定输出约束：协方差稳健解释与硬保留极限

本推导接续 COVARIANCE_WEIGHTED_PROTECTED_HEAD_ZH.md，只讨论固定特征线性输出头。当前 covariance_head_fixed_endpoint_v1 仍只构造原定 epsilon=trace(C)/128 的一个 AQ；本文不增加候选、数据读取、超参数搜索或实验执行。

## 1. 定义

A为m×d的输出头增量，H为d×k目标hidden，D为m×k固定logit增量，P为d×p保护hidden。假定闭仿射可行集非空：

\[
\mathcal F=\{A:AH=D,\ AP=0\}.
\]

缓存训练hidden组成X∈R^{n×d}，C=X^\top X/n。定义
\[
R_C(A)=\operatorname{tr}(ACA^\top)=\|AX^\top\|_F^2/n,\qquad g(A)=\|A\|_F^2.
\]
风险对context取平均，对所有vocabulary坐标求和，不再除词表大小。它与交叉熵不同。

epsilon>0时，A_epsilon为F上R_C+epsilon g的唯一极小元。存在性由目标coercive与F闭性给出，唯一性由严格凸性给出。白化解见前文。

## 2. 精确二阶矩稳健解释

定义
\[
\mathcal U_\epsilon(C)=\{\widetilde C\succeq0:
 \|\widetilde C-C\|_{\mathrm{op}}\le\epsilon\}.
\]
任意A满足
\[
\sup_{\widetilde C\in\mathcal U_\epsilon(C)}
 \operatorname{tr}(A\widetilde C A^\top)
 =R_C(A)+\epsilon\|A\|_F^2. \tag{1}
\]

**证明。** E=tilde C−C满足E<=epsilon I，故tr(AEA^\top)<=epsilon||A||²。取tilde C=C+epsilon I达到上界；它半正定，算子范数距离正好epsilon。E自身不必半正定。证毕。

因此A_epsilon恰解
\[
\min_{A\in\mathcal F}\sup_{\widetilde C\in\mathcal U_\epsilon(C)}
 R_{\widetilde C}(A). \tag{2}
\]
任意半正定矩阵都可作为实随机向量的未中心化二阶矩，所以这是一个明确的矩阵不确定集解释。

**假设与比较对象。** epsilon=trace(C)/d是固定设计，尚未证明真实新任务二阶矩C_star落在此集合中。在该额外假设下，只能推出
\[
R_{C_\star}(A_\epsilon)\le R_{C+\epsilon I}(A_\epsilon)
\le R_{C+\epsilon I}(A),\quad A\in\mathcal F. \tag{3}
\]
第二项比较共同最坏情形上界，并不表示对集合内每一个C_star都有R_Cstar(A_epsilon)<=R_Cstar(A)。

## 3. 输出变化界与交叉熵的符号

冻结backbone下原logit为z(h)，修改后z(h)+Ah。交叉熵梯度p−e_y的二范数不超过sqrt(2)，因此
\[
|\Delta\ell(h,y)|\le\sqrt2\|Ah\|_2,\qquad
\mathbb E|\Delta\ell|\le\sqrt{2R_{C+\epsilon I}(A)}. \tag{4}
\]
第二个不等式要求E[hh^\top]=C_star∈U_epsilon(C)。

log-sum-exp Hessian的谱范数不超过1/2，其Bregman散度给
\[
\mathrm{KL}(p_z\|p_{z+Ah})\le\tfrac14\|Ah\|_2^2,\qquad
\mathbb E\mathrm{KL}\le\tfrac14 R_{C+\epsilon I}(A). \tag{5}
\]
这些式子控制变化幅度，不控制Delta CE的有利符号。前文二维反例仍成立：训练平方logit风险下降可以同时伴随未见标签CE上升。AE与AQ的未见任务表现仍需先固定参数，再评价。

## 4. 全部缓存hidden硬保留的可解条件

令G=[P,X^\top]，N0列正交且张成ker(G^\top)，U0=N0^\top H。同时要求
\[
AH=D,\quad AP=0,\quad AX^\top=0 \tag{6}
\]
可解，当且仅当
\[
D=D U_0^+U_0. \tag{7}
\]
满足条件时，唯一最小Frobenius范数解为
\[
A_{\mathrm{hard}}=D U_0^+N_0^\top. \tag{8}
\]

**证明。** AG=0等价于A=K N0^\top，目标条件成为KU0=D。其可解条件是(7)，全解为
\[
K=D U_0^+ + L(I-U_0U_0^+).
\]
两项Frobenius正交，且||A||_F=||K||_F，所以第二项为零给唯一最小范数解。N0没有列时，条件相应要求D=0。证毕。

d=128、p=32、n=64仅给dim ker(G^\top)>=32；此维度下界不保证八个投影目标独立，也不保证(7)。本文没有计算当前数据U0的rank，没有构造另一实际head。硬保留只覆盖这些缓存hidden。

## 5. epsilon趋零与单调权衡

若(7)成立，则R_C(A_hard)=0。最优性给
\[
R_C(A_\epsilon)+\epsilon\|A_\epsilon\|_F^2
\le\epsilon\|A_{\mathrm{hard}}\|_F^2.
\]
于是
\[
R_C(A_\epsilon)\le\epsilon\|A_{\mathrm{hard}}\|_F^2,\quad
\|A_\epsilon\|_F\le\|A_{\mathrm{hard}}\|_F,\quad
A_\epsilon\to A_{\mathrm{hard}}\quad(\epsilon\downarrow0). \tag{9}
\]

**收敛证明。** 范数界保证有界。任何收敛子序列极限仍在F内，由风险趋零知它满足AX^\top=0，且范数不大于A_hard；(8)的唯一性说明所有聚点都是A_hard，从而全族收敛。没有硬保留可行性时，最低缓存风险不能写成零。

对于0<epsilon1<epsilon2，对两个极小元写出并相加各自最优性不等式，可得
\[
\|A_{\epsilon1}\|_F^2\ge\|A_{\epsilon2}\|_F^2,\qquad
R_C(A_{\epsilon1})\le R_C(A_{\epsilon2}). \tag{10}
\]
减小epsilon降低最优缓存风险并增大范数；它没有指示哪一个epsilon的未见CE更好。

## 6. 研究用途与已有工作

(1)–(3)为已经固定的AQ目标提供精确minimax解释。(7)–(10)把完整缓存保留的可解性和正则化权衡化为几何条件。它们不从一个input/output识别全模型原始权重，也不把有限hidden保留扩大成全输入保留。

相关线性编辑先例：ROME https://arxiv.org/abs/2202.05262 ，MEMIT https://arxiv.org/abs/2210.07229 ，AlphaEdit https://arxiv.org/abs/2410.02355 。本文证明针对本仓库固定F、C与矩阵不确定集，不把加权伪逆本身作为新的通用逆解算法。
