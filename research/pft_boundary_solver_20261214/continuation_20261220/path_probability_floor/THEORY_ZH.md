# 固定输出头的整条路径概率下限：标准凸约化

本稿研究固定隐藏特征、线性输出头和给定可写 token 集合下的凸优化。它不是新的通用优化算法，也不推导原始全模型权重的可辨识性。运行方法是有界的解析梯度迭代，不是闭式求解。

## 1. 问题与完整词表

设目标路径有 T 个位置，词表大小为 M，固定隐藏特征 H∈R^{T×d}，父 logits 为 Z∈R^{T×M}。可写集合 S 是词表的真子集，包含所有目标 y_t；k=|S|。更新 U∈R^{d×k} 只写 S 对应的输出头行，故目标位置 logits 的可写增量是 HU。保持特征 P 给出硬线性条件 PU=0。Q 是对称正定矩阵。

固定 rho=0.95，alpha=−log(rho)。研究

\[
\min_U\ E_Q(U)=\tfrac12\operatorname{tr}(U^TQU),\qquad
PU=0,\quad L(U)=\sum_{t=1}^T\operatorname{CE}(Z_t+(H_tU)_S,y_t)\le\alpha.
\]

CE 是完整 M 个词表项的交叉熵之和，不取平均。Q≻0 保证能量严格凸；CE 对线性 logits 是凸函数，所以可行集凸。若非空，能量的 coercivity 保证最优解存在，严格凸性保证原始 U 的最优解唯一。这是给定约束与 Q 选出的最小能量更新，不是对未知历史权重的恢复。

定义冻结组的 log-mass

\[
b_t=\log\sum_{j\notin S}e^{Z_{tj}}.
\]

对可写 logits a_{ts}=Z_{ts}+(HU)_{ts}，完整 CE 恰为

\[
\ell_t=\log\!\left(e^{b_t}+\sum_{s\in S}e^{a_{ts}}\right)-a_{t,y_t}.
\]

因此每次内解只需 k+1 个 logsumexp 输入。被合并的是冻结的原始 logits；冻结组的归一化概率仍随可写 logits 改变，没有被错误固定。实现先减去父行最大值，再以当前目标 logit 为基准计算 CE，减少数值消去。最后独立重建完整词表 logits 复核，不仅重复分组计算。

## 2. SPD 白化、保持零空间与目标行空间

取下三角 Cholesky 因子 C，使 Q=CC^T。令 W=C^TU，则 U=C^{-T}W，E_Q(U)=||W||_F²/2。白化特征为 H_w=HC^{-T}、P_w=PC^{-T}。实现使用三角求解，不显式形成 Q 的逆。

令 N 的列为 ker(P_w) 的正交基。所有保持可行更新均可写成 W=NX，且 E=||X||_F²/2。设 G=H_wN，令 R 的列为 G 的行空间的正交基。任意 X 可分解为 RR^TX 与正交余项。后者不改变 GX，只增加平方范数，因此总存在最优解 X=RV。

定义

\[
F=C^{-T}NR,\qquad A=HF=GR,\qquad U=FV.
\]

于是 PF=0、F^TQF=I，原问题与

\[
\min_V\tfrac12||V||_F^2\quad\text{s.t.}\quad L(AV)\le\alpha
\]

具有相同最优值与经 F 回拉的同一最优 U。变量数为 r k，r=rank(G)≤min(T,d−rank(P))。所有 k 列联合优化；共享 softmax 分母使这些列耦合。

代码用 SVD 确定注册的数值秩，拒绝处于明确模糊带的正奇异值，不添加 jitter。白化、PF、Q 正交性与行空间重建均检查。数值舍弃的极小模式不等于严格数学零空间；本稿的等价证明使用精确秩，执行记录明确区分浮点诊断。特别地，后续 stationarity 使用完整保持坐标 X 的梯度，而不只测 V 坐标，避免完全忽略数值舍弃的目标方向。

## 3. 解析梯度与标量对偶

令 pi_{ts} 为完整 softmax 中可写 token s 的概率，D_{ts}=pi_{ts}−1[s=y_t]，则

\[
\nabla_VL=A^TD.
\]

对 lambda≥0，内问题为

\[
f_\lambda(V)=\tfrac12||V||_F^2+\lambda L(V),\qquad
\nabla f_\lambda(V)=V+\lambda A^TD.
\]

它至少 1-强凸，所以对每个有限 lambda 有唯一内最优解。实现通过 SciPy L-BFGS-B 与上述解析梯度求近似内解，不执行神经网络反向传播。这个梯度求解仍然有真实计算成本和迭代次数。

对偶函数 d(lambda)=inf_V f_lambda(V)−lambda alpha。精确内最优解处 d'(lambda)=L(V_lambda)−alpha。由隐函数求导，

\[
\frac{d}{d\lambda}L(V_\lambda)
=-\nabla L^T(I+\lambda\nabla^2L)^{-1}\nabla L\le0.
\]

所以可用 lambda 倍增找到概率可行侧，再二分寻找边界。若存在 L<alpha 的保持可行点，Slater 条件给出强对偶。一个充分条件是 G 满行秩：可独立提高每个目标位置的目标 logit，使完整路径 CE 趋于零。秩不足时不自动推出不可行。

有限精度内解并不保证观测损失严格单调。实现保留所有内解状态，并在末尾使用原坐标可行性与对偶 gap 检查。到达 multiplier、内迭代或评估上限只表示本次有界搜索没有通过，不能当作一般不可行判定。

## 4. 强凸下界诊断与最终门槛

在完整保持白化坐标 X 中，令 g=∇f_lambda(X)。1-强凸性给出任意 Y 的下界

\[
f_\lambda(Y)\ge f_\lambda(X)+\langle g,Y-X\rangle+\tfrac12||Y-X||^2.
\]

右侧对 Y 最小化后得到

\[
\mathrm{LB}(X,\lambda)
=E(X)+\lambda(L(X)-\alpha)-\tfrac12||g||^2
\le d(\lambda)\le E^*.
\]

这不要求当前内解完全收敛。实现保留所有内解给出的最大下界，并与 lambda=0 的零下界比较。对于概率可行候选，E−LB 是精确算术中的最优性上界。

最终原坐标梯度为 Q U+lambda H^T D，映射回完整保持白化切空间后

\[
g_X=N^TC^{-1}(QU+\lambda H^TD).
\]

实现独立计算完整词表 CE、上述梯度、Q 能量、PU、HU 与约化增量差。必须同时通过：L≤alpha；max|PU|≤1e−8；原始/约化能量相对误差≤1e−8；原始/约化增量相对误差≤1e−8；||g_X||≤1e−7 max(1,sqrt(2E))；相对 gap≤1e−6。完整的固定归一化与微小负 gap 的舍入容差写入 PROTOCOL 和源代码。

执行用 ordinary F64，而非区间算法。因此输出名称是 `dual_lower_diagnostic`，不会把浮点数声称为严格下界保证或严格区间误差保证。数值误差、秩选择和内解近似均有显式检查，但没有被包装成精确证书。

## 5. 路径概率与 greedy 的条件性结论

对给定目标前缀的条件概率 p_t，有 exp(−L)=∏p_t。若该乘积≥rho>1/2，则对每个位置 p_t≥∏p_i≥rho>1/2，因为其他条件概率乘积≤1。该位置目标概率严格大于所有竞争项。

若 H 确实来自同一确定性、冻结 backbone 的目标前缀，且只修改 untied 输出头，就可按位置归纳：前缀正确使下一位置隐藏特征等于登记特征，目标为唯一 greedy 最大项，因此整条登记路径正确。若要求停止，EOS 必须包含在这 T 个目标中。仅对 fixed-feature F64 数组通过检查，不等于实际模型/F32 安装、完整前向和生成已经验证；本目录没有执行这些动作。

## 6. 与 exact-q 的能量关系

若某个同 Q 的 exact-q 候选 U_q 满足 PU_q=0 且完整路径概率≥rho，则它也是上述概率下限问题的可行点，所以 E_floor^*≤E_Q(U_q)。例如逐位置目标概率均等于 rho^{1/T} 的可行 exact-q 候选满足路径边界。这个对称分配只是可行分配之一；整条路径下限允许不同位置承担不同 CE 预算，也不固定所有可写 token 的相对赔率。

因此相比为每个位置指定全部可写相对赔率，本问题的约束较少，最优能量不会超过同 Q 下任一可行 exact-q 候选。该结论要求同一 H、P、S、Z、Q 和真正满足完整路径边界的候选。当前没有读取真实 exact-q 候选或进行实际能量比较。

## 7. 工作量与方法来源

冻结组 log-mass 一次需要 O(T(M−k)) 工作。约化后每次损失/解析梯度评估的主要工作是 O(Trk+Tk)，仍要支付白化、SVD、初始/最终完整词表复核，以及全部内迭代和外层搜索的成本。默认上限为 41 次 bracket 内解、60 次二分内解，每次最多 4000 次真实目标/梯度评估；硬评估包装器阻止 L-BFGS-B 越过这一评估预算。另记录每次内解后的下界评估和两次原坐标完整词表评估。

这里使用标准凸优化、拉格朗日对偶、强凸不等式和 L-BFGS-B；没有新颖性声称。一般对偶与 Slater 条件可参见 [Boyd 与 Vandenberghe 的 Convex Optimization](https://web.stanford.edu/~boyd/cvxbook/)，第 5 章；SciPy 的选项与解析梯度接口见 [L-BFGS-B 官方文档](https://docs.scipy.org/doc/scipy/reference/optimize.minimize-lbfgsb.html) 和 [minimize 官方文档](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.minimize.html)。上述具体矩阵约化、路径推论和下界推导在本文完整展开。
