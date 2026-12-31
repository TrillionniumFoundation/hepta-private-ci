# 从 FBSDE 控制到共享权重：可实现性、精确代价差与分片耦合

日期：2026-12-31（America/New_York）。状态：自含推导已完成，独立复核已完成（仅限定数学，见 independent_peer/FBSDE_SHARED_WEIGHT_REALIZATION_PEER_ZH.md）。

本文补全“端点控制→可部署共享权重”的数学条件。以下为标准 Hilbert 空间投影和二次优化的自含推导及仓库接口对应，不主张基础方法首创。没有新增模型、特征提取、Gram 或 native 实验。

## 1. 固定系统与参数族

固定确定的动力学系数、噪声、滤过和读出，考虑
\[
dX_t=A_tX_tdt+B_tu_tdt+\Sigma_tdW_t,\qquad LX_T=y.
\]
假设 \(A\in L^1\)、\(BR^{-1/2},\Sigma\in L^2\)，初值与无控制终点平方可积，滤过满足通常条件，所用 SDE 适定。费用为 \(\frac12\mathbb E\int u^\top Ru\,dt\)，\(R\) 一致正定且有界。令 \(v=R^{1/2}u\)，
\[
\mathcal U=L^2_{\rm prog}(\Omega\times[0,T];\mathbb R^k),\qquad
\mathcal H=L^2(\Omega,\mathcal F_T;\mathbb R^m).
\]
记无控制终点为 \(X_T^0\)、状态转移矩阵为 \(\Phi(T,t)\)，定义
\[
d=y-LX_T^0,\qquad
\mathcal Kv=\int_0^T L\Phi(T,t)B_tR_t^{-1/2}v_tdt.
\]
假设 \(d\in\mathcal H\)，且
\(c_K^2=\int_0^T\|L\Phi(T,t)B_tR_t^{-1/2}\|_{\rm op}^2dt<\infty\)。
Cauchy–Schwarz 给出 \(\|\mathcal Kv\|_{\mathcal H}\le c_K\|v\|_{\mathcal U}\)，所以硬端点问题为
\[
\min_{v\in\mathcal U}\frac12\|v\|^2,\qquad \mathcal Kv=d. \tag{1}
\]
终端等式按几乎处处成立解释。相邻 [TIME_VARYING_GRAMIAN_ENDPOINT_ZH.md](TIME_VARYING_GRAMIAN_ENDPOINT_ZH.md) 给出了该问题一类完全可控读出情形的有限能量条件与反馈解。

给定已固定的渐进可测特征 \(F_1,\ldots,F_p\in\mathcal U\)，定义
\[
\mathcal F\theta=\sum_jF_j\theta_j,\quad \theta\in\mathbb R^p,\quad
S=\operatorname{range}\mathcal F.
\]
参数跨时间、样本和 cell 共享，且为确定值；\(S\) 是有限维闭子空间。它可描述固定特征读出、冻结轨迹控制基底或显式线性参数场。

特征必须在求解前固定。若编辑改变隐藏状态、事件时刻或路由，实际对象是非线性的 \(\theta\mapsto v^\theta\)，须重新研究端点与误差。固定权重的反馈网络可以产生随机、适应控制；“参数确定”不要求“控制过程确定”。

## 2. 同代价实现的充要条件

**命题 1。** 若 (1) 可行，则存在唯一最小范数控制 \(v_*\)。指定共享权重族能以相同费用实现它，当且仅当 \(v_*\in S\)。条件 \(d\in\mathcal K(S)\) 只保证该族能达到端点。

**证明。** \(\mathcal K\) 连续，所以可行集为非空闭仿射集，具有唯一最小范数点。对任意 \(w\in\ker\mathcal K\)，\(v_*+tw\) 可行；最优性给出 \(\langle v_*,w\rangle=0\)。故任意可行 \(v\) 满足
\[
\frac12\|v\|^2-\frac12\|v_*\|^2=\frac12\|v-v_*\|^2. \tag{2}
\]
同费用只能在 \(v=v_*\) 时取得，从而得到结论。证毕。

若 \(\ker\mathcal F\ne\{0\}\)，同一控制有多个参数表示；讨论参数唯一性前需选独立列或固定商空间代表。

## 3. 编译到指定族的精确额外代价

设 \(P_S\) 为到 \(S\) 的正交投影，并假设 \(d\in\mathcal K(S)\)。记
\(\mathcal K_S=\mathcal K|_S\)，其像有限维，伪逆在像上有界。令
\[
e_\perp=(I-P_S)v_*,\qquad
a=\mathcal K_S^\dagger\mathcal Ke_\perp .
\]
由于 \(\mathcal Ke_\perp=d-\mathcal KP_Sv_*\in\mathcal K(S)\)，上式有定义。

**命题 2。** 受限最优控制为 \(v_{S,*}=P_Sv_*+a\)，且
\[
\boxed{J_{S,*}-J_*=
\frac12\|(I-P_S)v_*\|^2+
\frac12\|\mathcal K_S^\dagger\mathcal K(I-P_S)v_*\|^2.} \tag{3}
\]

**证明。** 候选满足端点。对 \(z\in S\cap\ker\mathcal K\)，
\(\langle P_Sv_*,z\rangle=\langle v_*,z\rangle=0\)，且伪逆最小范数性质给出 \(\langle a,z\rangle=0\)。所以候选垂直于受限可行集的所有方向，为其最小范数点。又
\(v_{S,*}-v_*=a-e_\perp\)，其中 \(a\in S\)、\(e_\perp\perp S\)。代入 (2) 即得 (3)。证毕。

第一项衡量控制离可实现族的距离，第二项是端点修正向量 \(a\) 的平方范数项。直接投影 FBSDE 控制通常改变端点。

更精确地，由 \(\langle P_Sv_*,a\rangle=\|e_\perp\|^2\)，
\[
J(P_Sv_*+a)-J(P_Sv_*)=\|e_\perp\|^2+\frac12\|a\|^2.
\]
式 (3) 比较的是两个可行最优控制，而非从投影候选出发的全部增量费用。

令 \(\beta_S=\|\mathcal K_S^\dagger\|\)，则
\[
\frac12\|e_\perp\|^2\le J_{S,*}-J_*
\le\frac12(1+\beta_S^2\|\mathcal K\|^2)\|e_\perp\|^2. \tag{4}
\]
增加 cell 还需控制受限端点图的最小非零奇异值。表示误差小而端点修复条件数差，仍会增加费用。

若 \(d\notin\mathcal K(S)\)，硬端点不可行。对随机终端约束，有限维子空间并集稠密也不保证某一步包含目标：取 \(\mathcal U=\mathcal H=\ell^2\)、\(\mathcal K=I\)、\(d=(2^{-j})_{j\ge1}\)、\(S_N=\operatorname{span}(e_1,\ldots,e_N)\)，每个有限 \(N\) 均留有非零尾项。此例说明无限维终端约束的可行性；有限维确定性输出按其自身秩条件判断。

## 4. 有限统计的精确可行条件

去除 \(\ker\mathcal F\) 后，假设
\[
Q=\mathbb E\int_0^T F_t^\top F_tdt\succ0,\qquad
\Gamma=\int_0^T L\Phi(T,t)B_tR_t^{-1/2}F_tdt.
\]
\(F_t\) 的列为上述特征，且 \(\mathcal K\mathcal F\theta=\Gamma\theta\)。定义
\[
G=\mathbb E[\Gamma^\top\Gamma],\quad h=\mathbb E[\Gamma^\top d],
\quad c=\mathbb E\|d\|^2,\qquad
C=Q^{-1/2}GQ^{-1/2},\quad f=Q^{-1/2}h.
\]
这些对象包含动力学、噪声、特征、读出和共同参数化；一个输入与一个答案本身没有给出它们。

对 \(\eta\in\ker C\)，\(\mathbb E\|\Gamma Q^{-1/2}\eta\|^2=0\)，所以
\(\eta^\top f=\mathbb E\langle\Gamma Q^{-1/2}\eta,d\rangle=0\)，即 \(f\in\operatorname{range}C\)。
展开平方、令 \(z=Q^{1/2}\theta\)，得到
\[
\inf_\theta\mathbb E\|\Gamma\theta-d\|^2
=c-f^\top C^\dagger f\ge0. \tag{5}
\]
有限秩最小二乘极小值取得，故硬端点的精确可行条件是
\[
\boxed{c-f^\top C^\dagger f=0.} \tag{6}
\]
成立时，全部可行解满足 \(z=C^\dagger f+\ker C\)，两项正交。于是唯一最小能量参数与费用为
\[
\theta_*=Q^{-1/2}C^\dagger f,\qquad
J_{S,*}=\frac12\|C^\dagger f\|^2. \tag{7}
\]

若独立声明物理参数代价 \(\frac12\theta^\top M\theta\)、\(M\succ0\)，上述代数可以用 \(M\) 替换 \(Q\)。只有 \(M=Q\) 时它才等于这里的控制能量。基底变换 \(\theta=J\vartheta\) 下，代价矩阵变为 \(J^\top MJ\)。

有限样本统计 \(\widehat G,\widehat h,\widehat c\) 定义经验问题；经验残差为零只说明该面板兼容。原过程的期望、未见输入及后继状态另需证据。浮点 QR/SVD 的判秩、舍入和原始约束残差也须报告，不能把近零值直接认作 (6) 的精确零。

## 5. 软终端与 Galerkin 误差

对有限 \(\kappa>0\)，定义
\[
J_\kappa(v)=\tfrac12\|v\|^2+\tfrac\kappa2\|\mathcal Kv-d\|^2,\qquad
a_\kappa(v,w)=\langle v,w\rangle+\kappa\langle\mathcal Kv,\mathcal Kw\rangle .
\]
全空间与闭子空间 \(S\) 上分别有唯一极小点 \(v_\kappa,v_{S,\kappa}\)。
全空间一阶条件为 \(a_\kappa(v_\kappa,w)=\kappa\langle d,\mathcal Kw\rangle\)，受限条件对 \(w\in S\) 成立。相减得
\(a_\kappa(v_{S,\kappa}-v_\kappa,w)=0\)，因此
\[
\begin{aligned}
J_\kappa(v_{S,\kappa})-J_\kappa(v_\kappa)
&=\tfrac12\|v_{S,\kappa}-v_\kappa\|_{a_\kappa}^2\\
&=\tfrac12\inf_{s\in S}\|s-v_\kappa\|_{a_\kappa}^2\\
&\le\tfrac12(1+\kappa\|\mathcal K\|^2)
\inf_{s\in S}\|s-v_\kappa\|^2. \tag{8}
\end{aligned}
\]
有限特征下精确方程为
\[
(Q+\kappa G)\theta_\kappa=\kappa h. \tag{9}
\]
\(Q\succ0\) 保证唯一解。统计形成后可直接求解，无需对这个固定二次问题运行 BP；特征、期望、目标构造及验证仍计完整成本。

(8) 的常数随 \(\kappa\) 增大。互换惩罚趋于无穷与增加基底的次序，需要额外硬端点可行性及稳定性条件。有限惩罚误差减小不能独立证明硬端点成立。

## 6. 适应性必须进入实现

取 \(T=1\)，
\[
dX_t=u_tdt+\sigma(1-t)^\alpha dW_t,\quad X_0=0,\quad X_1=0,
\qquad \sigma\ne0,\ \alpha>0.
\]
已有积分器定理给出适应控制中的有限最优费用
\[
J_*=\frac12\int_0^1\frac{\sigma^2(1-t)^{2\alpha}}{1-t}dt
=\frac{\sigma^2}{4\alpha}.
\]
若控制由确定时间特征及参数组成 \(u_t=\sum_jf_j(t)\theta_j\)，则控制积分确定，而终端噪声方差为 \(\sigma^2/(2\alpha+1)>0\)，无法使 \(X_1=0\) 几乎处处成立。

控制定理所用的当前状态、滤过和记忆必须落实到运行时。固定权重反馈系统仍能利用随机状态生成适应控制；此例要求实现保留这些反馈信息。Hepta cell 的时钟、记忆、观测可用性与执行延迟都影响实际可实现族。HIA 改变成本时，还应测量实际信息时序与延迟。

## 7. 参数分片中的跨 cell 项

令 \(\theta=(\theta_1,\ldots,\theta_q)\)、\(F=[F_1,\ldots,F_q]\)，则 (9) 的块方程为
\[
\sum_j(Q_{ij}+\kappa G_{ij})\theta_j=\kappa h_i,\quad
Q_{ij}=\mathbb E\int F_i^\top F_jdt,\quad
G_{ij}=\mathbb E[\Gamma_i^\top\Gamma_j]. \tag{10}
\]
\(Q+\kappa G\) 块对角时可以独立求解；一般情形需保留跨块统计或交换其作用。

取 \(\Gamma=(1,1),d=1,Q=I\)，共同目标是
\[
\tfrac12(\theta_1^2+\theta_2^2)+
\tfrac\kappa2(\theta_1+\theta_2-1)^2.
\]
共同解为 \(\theta_1=\theta_2=\kappa/(1+2\kappa)\)。两个 cell 各自忽略另一 cell 并拟合完整目标，则各自产生 \(\kappa/(1+\kappa)\)，合并后并非共同极小点。取 \(\kappa=1\)，共同解费用 \(1/6\)，独立解合并费用 \(1/4\)。这是解析反例，没有新增实验。

按样本分片则可在同一基底上累加未重复的 \(G_i,h_i,c_i\)，保留正确全局权重，共同先验或能量项只计一次。矩阵无关方法可以交换乘积；每轮读取、通信、同步与验证仍有成本。逻辑 owner 数量与独立物理执行者数量分别记录。

待完成的 \(B^\top B\) 物理先验属于“所选坐标代表什么实际代价”的问题。删除跨组项或改用单位阵通常改变原目标。完整分块统计的等价性与速度可独立检验；它们不会消除原端口目标已经得到的改善上界。

## 8. 仓库对应与下一验收

| 对象 | 所需对应 | 当前依据与验收 |
|---|---|---|
| PFT/FBSDE 端点解 | 动力学、噪声、滤过、读出和控制空间 | 积分器、固定读出、时变 Gramian 证明已有；控制需再通过可实现族检查 |
| HCSN 七参数图 | 固定端点图与局部参数坐标 | 已有固定图逆解及区间验收；与真实 LLM tensor 的映射另需建立 |
| 真实 scorer | 冻结特征、共享有效权重与保护约束 | 两个原始固定目标相对零编辑的最大改善均小于 \(1.5\times10^{-7}\) |
| Hepta 参数分片 | 共同参数身份、跨块统计和信息时序 | (10) 明确共同方程；不同基点 patch 合并需另立问题 |
| HIA | 实现相同参数图、数值语义与版本消费 | 原 Unit9 已验证语义和实际路径，完整耗时仍慢于 Python；新优化独立验收 |
| 模型质量 | 权重改动后的独立任务效用与保留行为 | 由真实模型实验判定，控制可行及局部拟合不代替此项 |

数据来源：
[原始物理目标上界](../../real_checkpoint_edit_v2/real_source_zero_bound_v1/OBSERVED_RESULTS_ZH.md)；
[真实端口与分片合同](../WEIGHT_EDITING_PROTOCOL_V1_ZH.md)；
[本轮综合状态 R8](../../real_checkpoint_edit_v2/RESEARCH_PROGRESS_R8_ZH.md)。
各文档保留其源身份、执行次数、成本和适用范围。

下一实现按以下顺序检查：

1. 写清真实 \(\theta\mapsto v^\theta\) 或端点映射，以及共享、记忆、延迟和可写限制。
2. 固定特征时形成 \(Q,G,h,c\)，先检查 (6)；采用软目标时冻结有限 \(\kappa\) 与 (9)。
3. 对全空间控制，用 (3) 评估部署到指定族后的额外费用；未形成所需对象时记为未计算。
4. 分片保留跨块项、样本权重和共同先验，冻结版本与完整成本。
5. 部署后验证原端点、保护与独立效用，再把通过候选作为后继任务父版本。

