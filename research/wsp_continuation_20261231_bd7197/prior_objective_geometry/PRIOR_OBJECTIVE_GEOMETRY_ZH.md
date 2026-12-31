# 后验缓存上的生成先验估计与条件权重编辑

本稿接续已审阅的 NDU 变量桥接，仅作数学推导。新增模型、样本、拟合、LP、求根器和生产采用均为零；当前字段、验证面板与 shadow 不变。

## 可恢复的量

固定有限模型银行、历史 H、标签 y，以及相对于同一参考测度的联合生成量 L_k(H,y)。旧先验 π_k>0，历史证据 Z_π(H)>0，保存量为 q_π(k,s|H)=π_kL_k(H,s)/Z_π(H)。对新先验 θ∈Δ_K，令 a_k=θ_k/π_k，则 Σπ_k a_k=1，且

\[
\sum_k\theta_kL_k(H,y)=Z_\pi(H)\sum_k\theta_k q_\pi(k,y\mid H)/\pi_k.
\]

q 可恢复右侧的似然比，不能单独恢复被归一化消去的 Z_π(H)。π_k=0 的模型须另取原始生成量，不能通过除法重新引入。

## 凹的生成目标

对固定训练资料 (H_i,y_i)，写 v_ik=q_π(k,y_i|H_i)/π_k。完整联合生成 log-likelihood 除去与 θ 无关的常数后为

\[
\ell(\theta)=\sum_i\log(v_i^\top\theta),\qquad
\nabla^2\ell(\theta)=-\sum_i\frac{v_iv_i^\top}{(v_i^\top\theta)^2}\preceq0.
\]

在各分母为正的域上，目标凹。在非空紧凸域上另有统一下界 v_i^Tθ≥ε_i>0，则连续且取得最大值。零似然点应按扩展值−∞处理，梯度公式不能用于零分母；唯一性还需识别条件。

普通 simplex 的可微候选 θ_hat 满足

\[
\ell^*-\ell(\widehat\theta)\le\max_k g_k-g^\top\widehat\theta,
\qquad g_k=\sum_i\frac{v_{ik}}{v_i^\top\widehat\theta},\quad
g^\top\widehat\theta=n.
\]

这是凹切平面与 simplex 支持函数的直接结果。有保持约束时须计算实际可行域的支持函数；数值实现还需包围分母、梯度和目标值。这提供了免 encoder 反传的有限参数拟合路线，仍有数据、优化和计算成本。本稿没有实际运行该拟合。生成模型失配、非平稳机制缺失或历史筛选改变样本 law 时，凹性不能推出物理校准或端到端收益。

## 它与条件编辑不同

新先验的条件 log 报告是

\[
\log P_\theta(y\mid H)=\log\sum_k\theta_kL_k(H,y)-\log\sum_k\theta_k\sum_sL_k(H,s).
\]

两个 log-linear 项之差一般不凹；前一桥接稿的严格凸反例正发生在此。生成拟合同时评价对 H 的解释力，条件分类只评价给定 H 后的报告，不能互称全局最优。当前实际字段 g24′(H)+Σa_k[q(k,+)−q(k,−)] 又是修改后旧读出与未归一化残差的竞争，通常不等于规范化条件报告。

## NDU 不能省略历史证据常数

普通求和似然可以去掉 c_i=log Z_π(H_i)。但若 NDU 叶为 Y_i(θ)=c_i+log(v_i^Tθ)，改用 Y′_i=log(v_i^Tθ) 会改变

\[
\operatorname{Var}(Y)=\operatorname{Var}(Y')+2\operatorname{Cov}(Y',c)+\operatorname{Var}(c).
\]

协方差通常随 θ 改变，可能改变梯度和排序。即使 c 在各情景相同，非线性隐式根的值与费用语义也不能由随意减常数冒充原目标。保留完整 c_i 后，叶仍对 θ 凹，才可在固定 law、全域和费用条件下接入递归凹性定理。相对于不同参考测度的密度也不能直接混用。

因此，后验缓存通常不足以恢复完整生成 NDU：还需历史证据、参考测度、配对 law、实际费用与范围。PRED 的物理先验估计与 ACT 的风险偏好输出规划必须区分。本方法若进入实验，应另冻模型银行、旧先验、训练资料、正域、输出语义与独立确认样本；不得据当前已暴露面板重选 θ 后，再把它称为独立确认。
