# 输入输出、参数端点与最小能量参数场

## 1. 可计算的目标

给定模型结构、初始 checkpoint θ₀、任务输入 x 与期望输出 y，可以求一个满足任务约束且代价最小的参数改变量。这里需要区分三个问题：恢复产生观测的历史权重、构造产生所需输出的新权重、优化在新数据上的训练效用。三者的观测要求和验收条件不同。

输入 token x 是前向计算的初始数据；它通常不是参数动力学的初值 θ₀。输出 y 是一个观测或任务约束；它通常不是终端参数 θ_T，也不是反向方程的终端伴随量。PFT/FBSDE 可用来组织已经定义的参数控制问题，不能替代尚未给出的 checkpoint、动力学、控制代价或观测。

本文给出一个直接连接：在明确的参数积分器动力学下，端点最小能量编辑正好等价于连续时间参数场的最小作用量问题。这为本轮固定特征求解器提供了一个有限、可复核的控制解释。

沿网络深度 s 建模时，X₀=encoder(x) 可以是激活状态的初值，θ(s) 则是驱动激活演化的参数控制场；终端约束是 readout(X₁) 接近 y。沿训练时间 t 建模时，Θ₀ 来自已知 checkpoint，终端约束是 F_{Θ_T}(x)=y。双轴参数场 θ(s,t) 还需要明确深度结构、训练动力学和函数空间。同一激活端点通常容许许多控制场，两个时间轴也不能直接混用。

## 2. 可识别性与正则选择

设观测映射 G: Rᵖ→Rᵐ 在某个解 θ* 邻域可微，且该邻域的 Jacobian 秩恒为 r。常秩定理给出：在局部适当坐标下，G 的等值集具有 p−r 个自由方向。若 r<p，观测在该邻域不能识别唯一参数。

这个结论需要正则性条件，不能只用“方程数少于未知数”代替证明。例如 θ₁²+θ₂²=0 在实数中只有零解，虽然只有一个方程；其解恰是非正则点。神经网络还可能有神经元置换等参数等价性，恢复同一函数与恢复某一历史参数表示也须区分。

只观察离散输出 token 通常提供 argmax 不等式。若所有比较都有严格正的间隔，连续性保证一个参数邻域内仍输出相同 token。即便提供完整概率向量，是否识别参数也取决于跨输入的独立信息和模型等价性。

添加最小能量、先验或规范条件可以选择一个解。严格凸目标在非空凸可行集中至多有一个最优点；这是对明确定义优化问题的唯一选择，不能据此宣称恢复了未知的历史权重。本文的固定 head 子空间具有这种可计算结构，一般全网络约束未必凸。

## 3. 端点编辑与连续参数场的精确等价

令 Q₀≻0、T>0，考虑绝对连续参数路径 Θ(t)∈R^{d×q}：

\[
\dot\Theta(t)=V(t),\qquad \Theta(0)=\Theta_0,
\qquad \Theta(T)-\Theta_0\in\mathcal K.
\]

其中 V 平方可积，\(\mathcal K\) 是允许的端点改变量集合。作用量为

\[
\mathcal A(V)=\frac12\int_0^T
\operatorname{tr}(V(t)^\top Q_0V(t))\,dt.
\]

**命题。** 对任意固定端点改变量 U，所有到达 U 的路径中最小作用量是

\[
\inf_{\int_0^TV(t)dt=U}\mathcal A(V)
=\frac1{2T}\operatorname{tr}(U^\top Q_0U),
\]

且唯一的最优速度（几乎处处意义）为 V(t)=U/T。因此

\[
\inf_{\Theta(T)-\Theta_0\in\mathcal K}\mathcal A
=\frac1T\inf_{U\in\mathcal K}E_0(U),\qquad
E_0(U)=\tfrac12\operatorname{tr}(U^\top Q_0U).
\]

**证明。** 写 V=U/T+W，其中 \(\int_0^TWdt=0\)。展开得到

\[
\mathcal A(V)=\frac1{2T}\operatorname{tr}(U^\top Q_0U)
+\frac12\int_0^T\operatorname{tr}(W^\top Q_0W)dt.
\]

交叉项因 W 的积分为零而消失，最后一项非负且仅当 W=0 几乎处处时等于零。对端点再取下确界即得结论。若端点问题达到最优值，则线性路径 Θ(t)=Θ₀+tU*/T 达到控制问题最优值。证毕。

等价性不要求 \(\mathcal K\) 凸；凸性用于进一步得到端点唯一性和充分最优性条件。本结论也明确限定动力学为可自由控制的参数积分器。若采用 minibatch 梯度动力学、控制受限、参数相关扩散或途中状态约束，需要重新求控制问题，不能沿用该等价式。

## 4. 正确的双端边界条件

采用 Hamiltonian

\[
\mathcal H(\Theta,V,Y)
=\tfrac12\operatorname{tr}(V^\top Q_0V)+\langle Y,V\rangle.
\]

在上述积分器中，最优性条件为

\[
V^*=-Q_0^{-1}Y,\qquad \dot Y=0,
\qquad \Theta(T)=\Theta_0-TQ_0^{-1}Y_T.
\]

若终端有软损失 \(\Phi(\Theta)=\ell(F_\Theta(x),y)\)，则

\[
Y_T=D_\Theta F_{\Theta_T}(x)^\top
\nabla_z\ell(F_{\Theta_T}(x),y).
\]

若终端为硬输出约束 F_{Θ_T}(x)=y，并有其他终端代价 Φ，在适用的约束资格条件成立时（例如删除冗余约束后的终端等式 Jacobian 行满秩），需要同时解未知乘子 Λ：

\[
Y_T=\nabla\Phi(\Theta_T)
+D_\Theta F_{\Theta_T}(x)^\top\Lambda,
\qquad F_{\Theta_T}(x)=y.
\]

一般闭终端可行集 C 应保留法锥条件

\[
Y_T-\nabla\Phi(\Theta_T)\in N_C(\Theta_T).
\]

在本积分器的可微端点目标下，局部最优点满足相应 Fréchet 法锥必要条件；有约束资格时才可将该法锥表示成终端约束梯度及其乘子的形式。不能在奇异点无条件套用普通乘子公式。例如 T=Q₀=1、θ₀=1、Φ=0、F(θ)=θ²、y=0，唯一可行终端为0，最优速度为−1，伴随为1；DF(0)=0，普通乘子公式无法表示这个伴随，而 C={0} 的法锥条件可以。

这说明输出 y 指定了端点约束，伴随终值由目标与约束几何决定。若有路径概率、保护与风险约束，相应的非负乘子、等式乘子和互补条件须在适用的资格条件下同时求解。对于一般非线性 F，这仍是耦合非线性边界问题。本轮凸读出问题具有已给出的严格概率可行点和独立等式基，未用上述奇异反例的无资格乘子推断数值结论。

对于含噪参数动力学

\[
d\Theta_t=b(\Theta_t,V_t)dt+\Sigma(\Theta_t,V_t)dW_t,
\]

随机控制的反向变量还包含鞅系数 Z，Hamiltonian 包括 Z 与扩散的配对项。终端梯度结构仍由终端目标决定；它不会把标签直接转换成已经知道的参数或伴随边界。本轮没有把随机训练的存在唯一性或全局复杂度从确定性积分器命题中推出。

为给出一个明确而有限的随机例式，令扩散 σ(Θ) 不直接依赖控制，控制集凸，并假定所需的光滑性、可积性与最优控制存在。采用本文的最小化符号，第一伴随系统写为

\[
\begin{aligned}
d\Theta_t&=b(\Theta_t,u_t)dt+\sigma(\Theta_t)dW_t,\\
dY_t&=-\partial_\theta H(\Theta_t,u_t,Y_t,Z_t)dt+Z_t dW_t,\\
H(\theta,u,Y,Z)&=L(\theta,u)+Y^\top b(\theta,u)
 +\operatorname{tr}(Z^\top\sigma(\theta)).
\end{aligned}
\]

控制方向的必要变分不等式在 Hamiltonian 对 u 凸时可写成 u_t∈argmin_u H，终端条件仍来自上述目标和约束。仅控制方向凸，不足以把一般全网络必要条件变为充分全局最优条件。若扩散受控制且允许非凸控制域，不能不加说明地只沿用这一简化的一阶系统；一般随机最大值原理还涉及相应的二阶变分与伴随结构。给定 x,y 不会同时确定 b、σ、L、过滤和这一前后向系统的解。

## 5. 哪一类端点能直接消元

固定特征时，精确 logit 端点可写成 AU=B。若 B 在 A 的值域内，最小能量问题

\[
\min_{AU=B}\tfrac12\operatorname{tr}(U^\top Q_0U)
\]

具有唯一解

\[
U_0=Q_0^{-1}A^\top(AQ_0^{-1}A^\top)^\dagger B.
\]

**验证。** 任意其他可行点为 U₀+W 且 AW=0。由 Q₀U₀=AᵀΛ 得 \(\langle W,Q_0U_0\rangle=0\)，故 E₀(U₀+W)=E₀(U₀)+E₀(W)，Q₀ 正定给出唯一性。这是受限线性逆问题的原坐标结论。

例如 F_W(x)=Wx、已知 W₀ 且 x≠0 时，所有满足单个目标输出的更新为

\[
\Delta W=\frac{(y-W_0x)x^\top}{\|x\|^2}+K,\qquad Kx=0.
\]

最小 Frobenius 能量选择 K=0；正交分解可直接验证其唯一性。其余 K 说明同一个 x,y 并未识别历史权重。若 x=0，则 y≠0 时不可行；y=0 时输出本身不约束 W，最小更新选择 ΔW=0。

本轮增加独立风险预算 \(\|FU\|_F^2/2\le b\)，保持原 Q₀ 能量，所得标量乘子解见 `DUAL_QUADRATIC_BOUNDARY_ZH.md`。把 Q₀ 直接改成风险矩阵会改变优化目标。

完整序列概率约束比固定全部目标 logits 更宽。对于已知教师路径特征 H，写入列 U 与冻结词表质量共同给出

\[
L(U)=\sum_t\left[
\log\!\left(e^{s_t}+\sum_{j=1}^{q}e^{z^0_{tj}+h_tU_j}\right)
-(z^0_{t,y_t}+h_tU_{y_t})\right].
\]

这里 s_t 是其余全部词表 logits 的 logsumexp，所有目标 token 都包含在 q 个可写列内。F_{sequence}≥ρ 等价于 L(U)≤−logρ。L 在 U 上凸，因此与 PU=0、独立二次风险预算及正定能量结合，形成明确的凸端点问题。

本轮 `.951` 设计候选由迭代凸优化和 KKT 精修获得；没有网络反向传播，但仍计算了损失梯度和 Hessian 向量积。应把“无需重训 backbone”与“无需任何数值优化”分别陈述。

## 6. 与全局效用及 Hepta Neuron 的关系

若目标是递归 NDU 或多任务长期效用，应先明确同一状态、信息流和控制动作下的全局目标，再推导终端价值与伴随。节点只知道本地的 x,y 时，通常不能自行得到全局终端伴随；共享目标的耦合必须保留在聚合、共识或主问题中。

当前可落地的工作单位是：版本一致的 checkpoint 和表示、明确的允许写入子空间、局部观测或充分统计量、共享目标与风险预算、可回读的参数安装、独立新数据评价，以及失败回滚。固定特征的局部编辑提供了一个可计算的训练组件。能否组成高效的去中心化训练，仍需同质量的多节点完整执行和资源比较。

模型前向、特征取得、数值优化、安装、独立评价和通信都属于该组件的实际成本。输入输出边界的表达不会消除这些成本；本轮分别保留这些计数，避免把小矩阵求解时间等同于整个训练流程。

## 7. 从经验风险到协方差不确定性

对随机上下文表示 h，记 \(C_*=\mathbb E[h h^\top]\)，经验矩阵记 \(\widehat C\succeq0\)。如果能独立建立统一的矩阵界

\[
C_*\preceq\kappa\widehat C+\nu Q_0,
\qquad \kappa,\nu\ge0,
\]

那么每个允许更新都满足

\[
R_*(U)=\tfrac12\operatorname{tr}(U^\top C_*U)
\leq\kappa R_{\rm empirical}(U)+\nu E_0(U).
\]

这是 Loewner 序在半正定矩阵 UUᵀ 上的迹不等式，因而对数据依赖的候选也成立，只要最初矩阵界本身是统一有效的。结合完整词表交叉熵的 Lipschitz 界，得到

\[
\mathbb E|\Delta\ell|\leq2\sqrt{\kappa R_{\rm empirical}(U)+\nu E_0(U)}.
\]

因此可以在保留原能量目标的同时，加入独立约束

\[
\kappa R_{\rm empirical}(U)+\nu E_0(U)\leq\varepsilon^2/4.
\]

这同时约束已观察方向和经验风险核中的方向。该约束的乘子与原能量目标仍是两回事。

当 Q₀=I，考虑明确的协方差不确定集合

\[
\mathcal C=\{\widehat C+D\succeq0:\ D=D^\top,
\ \|D\|_{\rm op}\leq\nu\}.
\]

其最坏二次风险恰为

\[
\sup_{C\in\mathcal C}\tfrac12\operatorname{tr}(U^\top CU)
=R_{\rm empirical}(U)+\nu E_0(U).
\]

上界由 D≼νI 得到；D=νI 属于集合并达到等号。这是给定协方差不确定集合的精确稳健约束。ν 的选择必须由适用的分布假设、独立数据或确定性表示界支持，不能从一个训练面板的成功自动推出。

本轮真实几何中，已暴露风险和保护仍留下 16 个自由方向，单独令经验风险接近零并未约束这些方向的新数据风险。最小能量减少了这一风险来源，但不等于给出了适用的 κ、ν。冻结的新64行已经完成实际评价：主候选通过原路径和保护门，平均 NLL 上升1.4061762256，失败于原0.01质量门，见 `fresh64/ACTUAL_REVIEW_ZH.md`。评价后的覆盖诊断见 `fresh64/coverage_diagnostic_v1/README_ZH.md`；同一面板现在用于诊断，不再作为未来候选的未见验收数据。

## 8. 资料与本轮关系

- [Li, Chen, Tai and E, JMLR 18(165), 2018](https://jmlr.org/papers/v18/17-653.html)：最大值原理用于神经网络训练的已发表背景。
- [Peng, SIAM Journal on Control and Optimization 28(4), 1990](https://epubs.siam.org/doi/10.1137/0328054)：一般随机最大值原理，包括控制进入扩散及非凸控制域的情况。
- [Peng and Wu, SIAM Journal on Control and Optimization 37(3), 1999](https://epubs.siam.org/doi/10.1137/S0363012996313549)：在其规定条件下，完全耦合 FBSDE 的存在唯一性及随机 Hamilton 系统背景。
- [Boyd and Vandenberghe, Convex Optimization](https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf)：凸二次问题、对偶与最优性条件的背景。
- `COVERAGE_AND_BOUNDARY_INFORMATION_ZH.md`：本轮风险覆盖的充要条件与精确存储数据秩。
- `POSITIVE_RISK_TANGENT_BOUND_PROOF_ZH.md`：原正风险预算的对偶下界与候选差距。

本文的控制等价、线性端点解和边界条件在正文给出推导。它们用于说明本次实现究竟解决了哪个参数场问题，不以已知最优控制和线性代数事实作为新理论发现的宣称。
