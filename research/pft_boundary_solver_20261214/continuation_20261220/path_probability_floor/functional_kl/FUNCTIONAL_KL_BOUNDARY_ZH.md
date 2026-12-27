# 功能分布保持的参数边界：精确 KL 与联合行空间

2026-12-20（America/New_York）。真实V3三例满足目标与16行保护，但旧64行观察NLL增加。本文件将功能保持直接放入固定backbone问题，不把已暴露观察集改称独立测试，不改变此前协议或结果。

## 1. 精确的完整词表功能损失

校准特征R∈R^(m×d)，每行父logits z⁰，父分布p⁰=softmax(z⁰)。U∈R^(d×q)仅编辑完整词表的q列S；Δ=RU。未编辑列logits保持。定义
\[
K(U)=\frac1m\sum_iD_{KL}(p_i^0\|p_i^U).
\]
完整softmax分母记Z_i(U)，则精确恒等式为
\[
K(U)=\frac1m\sum_i\left[\log Z_i(U)-\log Z_i(0)
-\sum_{k\in S}p_{ik}^0\Delta_{ik}\right].
\]
未编辑列的指数和可预先聚合为一个标量；这是实数算术中的精确压缩，不是删除冻结词表或仅在S上重归一化。

记p_S^U为当前完整分布的可写子向量，有
\[
\nabla K(U)=R^\top(p_S^U-p_S^0)/m,
\]
\[
\nabla^2K(U)[V]=\frac1mR^\top\{p_S^U\odot(RV)
-p_S^U[\sum_k p_{S,k}^U(RV)_k]\}.
\]
方括号按行求和后按列广播。即使p_S之和小于1，该式仍为完整softmax协方差的主子矩阵，正半定，谱范数≤1/2。于是
\[
0\preceq\nabla^2K\preceq\|R\|_2^2/(2m)\,I.
\]
K凸、非负，K(0)=0。F64实现中极小值的消去误差必须原样报告并另行评估，不能任意截断后仍声称导数完全对应。

这里的p⁰与log Z(0)必须同时来自同一份z⁰。若以后以R(F64)乘封存parent head(F32提升至F64)构建z⁰，再以z⁰+RU定义候选，本式精确描述该固定特征代理；它不保证与真实父/候选F32 forward logits位级相同。实际完整词表forward KL须独立评价。不能把另一套F32 forward产生的父概率混入代理log-partition，否则K(0)=0与梯度中心关系不再对应同一个KL。当前prepare_calibration内部使用同一baseline，没有此混用。

## 2. 联合目标与可辨识性

给定κ≥0、Q正定，可求
\[
\min_U F_\kappa(U)=\tfrac12\operatorname{tr}(U^\top Q U)+\kappa K(U),
\quad PU=0,\quad L_{\rm target}(U)\le-\log\rho.
\]
这里L_target为固定目标前缀的完整轨迹NLL，含EOS。非空可行集上目标强制增长且严格凸，故唯一最优解存在；唯一性仍来自选择准则。

对0≤κ₁<κ₂，令对应精确最优解为U₁,U₂。将两条最优性不等式相加得到K(U₂)≤K(U₁)，再得E(U₂)≥E(U₁)。所以κ控制明确定义的Pareto折中：更低校准KL通常支付更高参数能量。这个单调性不推出真实标签NLL、未见输入、长期学习或全局NDU都单调改善。

KL不能消除目标与原功能间的冲突。若同一校准前缀的原目标概率a<ρ，修改后概率≥ρ，按目标/非目标合并的log-sum不等式，
\[
D_{KL}(p^0\|p^U)\ge
a\log(a/\rho)+(1-a)\log((1-a)/(1-\rho)).
\]
右侧是p_y^U≥ρ约束下Bernoulli KL的最小值（对p_y^U>a严格递增）。若m行中含该行，平均K至少为该下界/m。没有修改能同时满足任意严格新目标和零功能变化。

更精确地，在q小于完整词表且所有父logits有限时，K(U)=0当且仅当RU=0。证明：均值KL为零使每行完整分布相同；至少一个冻结列的logit不变，其概率相同迫使两个partition相同；继而每个可写logit增量均为零。逆向立即成立。因此零KL与硬保护共同要求[P;R]U=0。若[P;R]满列秩，或H位于其行空间，父模型已经失败的目标不能零KL修复。

这些是条件性冲突，不能据有限面板行数就宣称任意实例不可行。若H在null([P;R])上的映射满行秩，则任意有限目标logit增量在数学上仍可零KL实现。实际秩、条件数、能量与F32安装误差必须另行测量。将旧64行观察面板改作校准只产生已暴露开发数据，不会产生独立测试集。

## 3. 必须使用联合行空间

用对称正定Q^(1/2)白化，令N为null(PQ^(-1/2))的正交基。所有可行U=Q^(-1/2)NB。记
\[
A=HQ^{-1/2}N,\qquad C=RQ^{-1/2}N,\qquad
V\text{ 为 }\operatorname{row}\begin{bmatrix}A\\C\end{bmatrix}\text{ 的正交列基}.
\]
分解B=VVᵀB+(I−VVᵀ)B。后项同时位于A与C的核，故删除它不改变目标路径或校准分布，并弱减能量；非零时严格减能量。最优解因此满足
\[
U=Q^{-1/2}NVZ,
\quad r=\operatorname{rank}\begin{bmatrix}A\\C\end{bmatrix}
\le\min(d-\operatorname{rank}P,T+m).
\]
目标和KL可在r×q变量上共同计算。原只含H的row-basis一般不足；当前V2求解器不能不改降维就新增KL项。

在联合白化坐标，固定目标乘子λ≥0的内层Hessian满足
\[
I\preceq\nabla^2\{\|Z\|_F^2/2+\kappa K+\lambda L\}
\preceq\left[1+\kappa\|C V\|_2^2/(2m)+\lambda\|A V\|_2^2/2\right]I.
\]
原空间强凸下界也可用：R_d=QU+κ∇K+λ∇L+PᵀΞ，则
\[
F_\kappa(U)+\lambda(L(U)-\alpha)+\langle\Xi,PU\rangle
-\tfrac12\|Q^{-1/2}R_d\|_F^2\le F_\kappa^*.
\]
这是由二次强凸切线下界和弱对偶得到的条件数值诊断式；普通F64值不是严格区间包围。

## 4. 行空间错误的解析反例

二分类，只有目标列可写u∈R²、父head全0，目标特征h=(1,0)，校准特征r=(1,1)，无P，Q=I。ρ∈(1/2,1)，m₀=log(ρ/(1−ρ))。目标门为u₁≥m₀，校准KL为
\[
K(u)=\log\cosh((u_1+u_2)/2).
\]
仅目标行空间强迫u₂=0。真正联合最优解在u₁=m₀，u₂是
\[
u_2+(\kappa/2)\tanh((m_0+u_2)/2)=0
\]
的唯一根；κ>0时根在(−m₀,0)，因为左侧导数≥1。对线性门g_linear=m₀−u₁≤0，乘子λ_linear=m₀−u₂>0。对原单步NLL门g_nll=log(1+exp(−u₁))+logρ≤0，其边界梯度为−(1−ρ)，所以
\[
\lambda_{\rm nll}=\frac{m_0-u_2}{1-\rho}.
\]
两种约束具有同一可行集，但乘子的尺度不同；ρ=.95时相差因子20。测试分别记录两种乘子，并核对原NLL的stationarity、feasibility与complementarity。KKT与凸性给出全局最优解。它严格降低校准KL，但增加能量。κ趋于无穷时u₂趋于−m₀，校准KL趋0，能量趋m₀²，而原能量为m₀²/2。目标行空间删除的方向恰好可用于取消校准漂移。

若校准特征也等于h，则下界KL(Bern(.5)||Bern(ρ))不可避免；节点更多或计算更久不改变它。

## 5. Cell聚合与实现范围

轨迹行owner可在同一U/版本下计算本地校准KL、梯度和HVP，再按真实行数或事先固定权重聚合。共享词表分母必须完整；仅以局部输出重归一化会改变目标。参数列owner的R也需要全局联合行空间/Gram，不能独立优化后平均。

该方向把一个可核对的功能保持代理加入目标；将其解释为NDU仍需明确实际效用、成本、任务权重和独立评价。当前文件与functional_kl.py只给数学和数值内核，没有新的模型拟合、背骨反传、去中心化或HIA执行。
