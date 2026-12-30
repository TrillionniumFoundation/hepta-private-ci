# NDU 权重规划：评价器绑定、误差界与可解的仿射子问题

2026-12-30。本文件给出解析推导及其在当前真实检查点协议中的适用条件；没有新增模型、训练或候选执行。当前语音模型的完整 tanh 重建目标不被改写成仿射目标。

## 1. 可编辑的价值预测不能充当接受补丁的真实回报

固定经验概率 p_i>0、Σp_i=1，并固定 β≥0、ε>0。当前采用的目标为

\[
F_p(y)=\mu_p(y)-\beta\{\sqrt{\varepsilon+v_p(y)}-\sqrt\varepsilon\},
\quad \mu_p=\sum_i p_i y_i,\quad
v_p=\sum_i p_i(y_i-\mu_p)^2.
\]

对任意常数 c，直接计算有

\[
F_p(y+c\mathbf 1)=F_p(y)+c.
\]

因此，如果候选能够把自身 NduValue/Continuation-Q 头的输出当作验收回报，增加一个公共 bias 就能提高报告分数，完全不必改善动作或任务。这是评价对象的绑定错误；不能把它误判为 NDU 优化成功。正确的接受目标应由不可编辑的外部评价路径，根据真实任务结果、目标、有效长度和实际费用重算。critic 可以提出候选和预测收益，不能自行提供最终验收事实。

本轮真实 speech 执行遵循已冻结的 `training_models.terminal`：

\[
\ell_i=\frac1{L_i}\sum_{j<L_i}(\hat x_{ij}-x_{ij})^2,
\qquad y_i=-\tfrac14-\tfrac12\ell_i.
\]

图像通道采用 y_i=−1/4−MSE_i。目标数据、mask、两类样本权重、图像边际、β 和 ε 均在候选外部绑定。末层权重编辑不能把 y_i 替换为自己输出的价值预测。该函数来源为提交 `82655405824dbd8bd56d55fd86ae0d11ae35d849` 的 `natural_inputs/global_ndu_training_round_v1/training_models.py`，本地精确副本 SHA-256 `815c5c6cbb34422069b2c81c035b26d57b80ba40ae96cebd6a987dac181b85a8`。

## 2. 固定样本律下的全局 Lipschitz 界

记 \(\|z\|_{p,2}^2=\sum_i p_i z_i^2\)。相对于这一加权内积，F 的梯度为

\[
g_i(y)=1-\frac{\beta(y_i-\mu_p)}{\sqrt{\varepsilon+v_p}}.
\]

中心化项与常数向量正交，因此

\[
\|g(y)\|_{p,2}^2
=1+\frac{\beta^2v_p}{\varepsilon+v_p}
\le1+\beta^2.
\]

沿两个回报向量之间的线段积分并使用 Cauchy–Schwarz，得到

\[
|F_p(y)-F_p(\tilde y)|
\le\sqrt{1+\beta^2}\,\|y-\tilde y\|_{p,2}.
\]

若一个规划器给出预测回报，且候选和基线分别有已经建立的加权 L2 误差界 η_c、η_b，则真实改善至少为

\[
F_p(y_c)-F_p(y_b)
\ge F_p(\tilde y_c)-F_p(\tilde y_b)
-\sqrt{1+\beta^2}(\eta_c+\eta_b).
\]

这里的 η 必须来自有效的推导或独立验证，不能把训练残差或critic自报不确定性直接代入。样本律、状态访问概率、动作、终止条件或费用随补丁变化时，上式不能沿用旧 p 来证明真实策略收益。

### 当前重建输出的一个可用特例

语音目标和两个待比较重建都在 [−1,1]，故每行

\[
|\ell_i-\tilde\ell_i|
\le 4\sqrt{\frac1{L_i}\sum_{j<L_i}(\hat x_{ij}-\tilde x_{ij})^2},
\qquad |y_i-\tilde y_i|\le2\delta_i.
\]

图像目标和重建在 [0,1]，同理 |Δy_i|≤2δ_i。δ_i 是同一实际目标空间、同一有效mask上的重建差 RMS。因此在同一混合样本律下，若 δ²=Σp_iδ_i²，就有

\[
|\Delta F|\le2\sqrt{1+\beta^2}\,\delta.
\]

这个界可把参数写回/数值实现造成的输出差传播到固定经验 NDU；它不会把该经验分布升级成新市场或新任务的泛化证明。

## 3. 真正仿射回报族具有闭式全局解

假设已经建立**真实回报**的精确关系 y(θ)=r+Gθ，而且 p、r、G、β、ε 在候选间固定。不是把一般非线性模型的一阶近似当成这个假设。记

\[
\mu_0=\mathbb E_p r,\quad b=\mathbb E_p G_i,\quad
\Sigma=\operatorname{Cov}_p(G_i),\quad
c=\operatorname{Cov}_p(G_i,r_i),\quad v_0=\operatorname{Var}_p(r_i).
\]

于是 μ=μ_0+bᵀθ，v=v_0+2cᵀθ+θᵀΣθ。先考虑 Σ 正定且 β>0。联合协方差半正定保证

\[
\kappa=\varepsilon+v_0-c^T\Sigma^{-1}c\ge\varepsilon>0.
\]

令 q=bᵀΣ⁻¹b。平移 u=θ+Σ⁻¹c，再在 Σ 度量下配方，目标成为

\[
F(\theta)=\mu_0-b^T\Sigma^{-1}c+\beta\sqrt\varepsilon
+b^Tu-\beta\sqrt{\kappa+u^T\Sigma u}.
\]

当 q<β² 时，该严格凹问题有唯一最大值，解为

\[
\boxed{\theta_*=
\sqrt{\frac{\kappa}{\beta^2-q}}\,\Sigma^{-1}b-\Sigma^{-1}c},
\]

且

\[
F_* =\mu_0-b^T\Sigma^{-1}c+\beta\sqrt\varepsilon
-\sqrt{\kappa(\beta^2-q)}.
\]

证明可将 z=Σ^(1/2)u、a=Σ^(−1/2)b 代入。对给定 ||z||，aᵀz 在 z 与 a 同方向时最大；剩下的一维严格凹函数驻点给出上式。其 Hessian 的负定性来自 κ>0，保证全局唯一性。

若 q>β²，沿 a 方向目标无上界；若 q=β²>0，只有有限上确界，任何有限 θ 都不能达到。实际编辑通常还受信赖域、保留能力和参数预算限制；这些条件应进入新的有界优化问题，不能把无约束公式裁剪后仍称为该有界问题的最优解。β=0 时目标退化为线性：b≠0 时无界，b=0 时所有 θ 同值。

若 Σ 奇异，联合协方差性质给 c∈range(Σ)。当 b 不属于 range(Σ) 时，存在不改变方差而提升均值的零空间方向，目标无上界。若 b 属于 range(Σ)，可在 range(Σ) 上应用同一推导，并以伪逆表示；零空间方向不影响目标，故全参数空间不再有唯一解。可编辑价值头的公共 bias 正好是“均值变化、方差不变”的典型方向，再次说明外部回报绑定的必要性。

### 只作代数检验的两点例

取等概率两点，r=(3/10,−1/10)、G=(6/5,−4/5)、β=1/2、ε=1。有 Σ=1、c=b=1/5、κ=1、q=1/25，故

\[
\theta_*=\frac{2}{\sqrt{21}}-\frac15,
\quad F_*=\frac{14}{25}-\frac{\sqrt{21}}{10},
\quad F(0)=\frac35-\frac{\sqrt{26}}{10}.
\]

这是公式的手工代数例，没有运行新的合成实验，没有对应实际检查点性能。

## 4. 对当前 Hepta 修复的约束

当前 speech 末层含 tanh，回报还含平方重建误差；它不满足第3节的精确仿射回报假设。正在实现的 masked ridge 解的是冻结隐藏状态的凸预激活目标，其真实重建误差与 NDU 仍需完整独立回放。

事件核编辑改变 First-Passage、Reset、Belief 或动作访问律时，应重新构造一阶核、二阶核和成本交叉项，按既有 `event_kernel_editor/DERIVATION_ZH.md` 计算新的真实回报矩。只增加Continuation Q均值，或只保持局部插值约束，都不构成完整的全局NDU改进结论。

Agent计划至少应绑定：完整模型generation；状态/normalizer；目标与费用实现；输入和有效长度；样本律与时间划分；β、ε和混合通道权重；实际写回dtype与候选摘要；真实评价器版本。候选不可修改这些验收绑定。验收失败恢复原模型快照；实际外部动作不能通过参数回滚撤销。
