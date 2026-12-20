# 从单 cell 数值误差到时序回路：条件性组合界

日期：2026-12-19。本文补充 HIA MEM 局部误差与完整 episode 评价之间的数学接口。它是推导，不是新训练、GRU 的 HIA 实现或全局 NDU 证据。已有六步状态 Jacobian 诊断测量局部导数；本推导要求覆盖声明状态域的统一界，二者不能替代。

## 1. 固定轨迹与统一数值误差

参考与部署状态分别满足
\[
h_{t+1}=F_t(h_t,x_t),\qquad
\widetilde h_{t+1}=\widetilde F_t(\widetilde h_t,\widetilde x_t).
\]

模型、profile、重置和允许输入域在评价前固定。对一个给定范数，假设两轨迹及比较所需线段位于已核验域，并有
\[
\|F_t(u,x)-F_t(v,y)\|\le\rho_t\|u-v\|+\kappa_t\|x-y\|,
\quad
\|\widetilde F_t(u,x)-F_t(u,x)\|\le\nu_t.
\]

第二项必须包含同一状态/输入处的导出、非线性及算术实现差；MEM 的误差界不等于它。输入差不超过 \(\delta_t\)，初态差不超过 \(e_0\) 时，定义
\[
e_{t+1}=\rho_t e_t+\kappa_t\delta_t+\nu_t.
\]
三角不等式和归纳给实际状态差不超过 \(e_t\)，且
\[
e_T=\left(\prod_{j=0}^{T-1}\rho_j\right)e_0+
\sum_{s=0}^{T-1}\left(\prod_{j=s+1}^{T-1}\rho_j\right)
(\kappa_s\delta_s+\nu_s).
\]

空乘积为 1；不要求误差独立、均值为零或抵消。相同显式 reset 后若状态逐位一致，新段可从零开始；仅清除部分状态时，剩余状态与 optimizer 不得当成零。

常数情形令 \(a=\kappa\delta+\nu\)。当 \(0\le\rho<1\)，
\(e_T=\rho^T e_0+a(1-\rho^T)/(1-\rho)\)；
当 \(\rho=1\)，\(e_T=e_0+Ta\)；
当 \(\rho>1\)，\(e_T=\rho^T e_0+a(\rho^T-1)/(\rho-1)\)。
这里 \(e_T\) 是上界序列，不是实际误差等式。两状态若在同一有界集合，可再与集合直径取小；宽松上界指数增长不代表实际误差必然增长。

## 2. 当前 GRU 参照能给什么界

固定源码 [models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/423817d64e5f07251c0dc9d9bf4f0b75506e46af/scripts/hepta_pred1/models.py) 的 gru 分支使用行向量权重：
\[
z=\sigma(xW_z+hU_z+b_z),\quad r=\sigma(xW_r+hU_r+b_r),
\quad n=\tanh(xW_n+(r\odot h)U_n+b_n),
\quad F(h,x)=(1-z)\odot h+z\odot n.
\]

精确实数初态在 \([-1,1]^d\) 时，逐坐标凸组合保持此盒。部署非线性或状态有额外误差时，须另外保证域不变或扩大域。下面不覆盖 dual_timescale 分支的额外 slow 状态。

令 \(u_g=\|U_g^\top\|_\infty,\ w_g=\|W_g^\top\|_\infty\)。sigmoid 导数至多 \(1/4\)，tanh 导数至多 1，故可使用
\[
\rho=1+\tfrac12u_z+u_n(1+\tfrac14u_r),\qquad
\kappa=\tfrac12w_z+w_n+\tfrac14u_nw_r
\]
作为状态与输入的保守 Lipschitz 常数。

证明：状态导数分为保留通道、\(n-h\) 乘 gate 导数、候选状态导数。输入导数没有保留通道，reset 路径为 \(U_n^\top\operatorname{diag}(h)D_xr\)。在状态盒上 \(\|h\|_\infty\le1,\|n-h\|_\infty\le2\)，其他 gate 范数至多 1，逐项三角不等式即得上述常数。

粗状态界至少为 1，不能据此证明收缩。更紧的 \(\rho<1\) 需要整个域上的 gate 范围、权重结构或分块不等式，及数值取界。保存轨迹上最大奇异值的均值不是统一上界，也不是无穷范数界。episode 内参数若更新，必须把更新器及其状态纳入系统；不能继续使用这个固定 profile 推导。

若声明状态域扩大为 \(\|h\|_\infty\le H,\ H\ge1\)，不能继续套单位盒常数。相同证明给
\[
\rho_H=1+(1+H)u_z/4+u_n(1+Hu_r/4),\qquad
\kappa_H=(1+H)w_z/4+w_n+Hu_nw_r/4.
\]
两条真实轨迹留在这个扩大域仍须另证，不能从设定 H 自动推出。

## 3. 从状态到 episode 损失

定义读出 \(z_t=R_t(h_t,x_t)\)。若它对状态/输入的 Lipschitz 系数为 \(L_{h,t},L_{x,t}\)，部署读出本身的实现差不超过 \(\mu_t\)，则
\[
d_{z,t}\le L_{h,t}e_t+L_{x,t}\delta_t+\mu_t.
\]
相同非负固定权重 \(v_t\) 下，沿用已证明的 loss 常数 \(L_{\ell,t}\)，有
\[
|\widetilde{\mathcal L}-\mathcal L|
\le\sum_{t=0}^{T-1}v_t L_{\ell,t}
(L_{h,t}e_t+L_{x,t}\delta_t+\mu_t).
\]

若在本步 observe 后读出，应将状态项换为 \(e_{t+1}\)；当前 GRU 的终端 head 读取 \(h_T\)，对应使用 \(e_T\)，并纳入 head 的动作输入误差。不能错用前一步状态界。

两侧目标、标签、截断与归一化必须相同。binary NLL 的常数 1 只对单个 scalar logit/margin；两类 logit 向量对无穷范数仍用 2。一般 softmax NLL 对无穷范数同样用 2；0/1 损失没有通用 Lipschitz 常数。权重和不是 1 时不能把总和称为平均。非固定长度需要声明最大长度或另行处理停止规则。

对 source/candidate 各自得到整个 episode 的误差界后，才可将两端之和代入配对 fresh gate。完整独立 episode 是统计单位；相关时刻不算额外独立样本。数值误差按时间传播，统计半径按独立单位缩小，二者不能混用。

## 4. 闭环动作不能默认为相同输入

前述递推只有在已经保证 \(\delta_t\) 时可使用。输出改变动作、动作改变环境和下一次观察时，输入差本身也需证明。可将环境、policy、各 cell 与共享状态合成 \(s_t\)，在相同外部扰动耦合下认证
\[
\|T_t(s,\xi)-T_t(s',\xi)\|\le K_t\|s-s'\|,
\qquad
\|\widetilde T_t(s,\xi)-T_t(s,\xi)\|\le\omega_t.
\]
此时对完整状态使用第一节递推。这是更强的新假设；局部网络有界或算术正确不保证真实工具、环境及闭环满足它。

反例：\(a(z)=\mathbf1\{z\ge0\}\)。logits 为 \(-\epsilon/2,+\epsilon/2\) 时，任意小 \(\epsilon>0\) 都触发不同动作；任务损失若等于动作，损失差始终为 1。没有严格决策 margin、连续控制假设或另外的分布性证明，不能由 logit 差趋零自动推出闭环任务损失差趋零。

同扰动路径界若成立，可取期望保留界；缺少合法耦合或路径界时不能假设噪声抵消。外部效果重试也不能当作相同轨迹。只在保存轨迹上诊断 Jacobian 不会补上这些假设。

## 5. 对 HIA 路线的决定

冻结 MEM 先选择明确的 native 任务目标，避免无必要的跨实现转移。迁移 PRED 时，把状态域、reset、完整 kernel/非线性、权重与 optimizer 版本放进同一数值 profile。逐段范数界用于设定可验证容差与评价预算，不是实际任务提升的证据。

若最终目标是完整 agent 任务，优先直接评价真实部署系统的完整独立 episode。目标和评分为同一完整 profile 时，跨实现误差可为零；统计计算、数据独立性、成本和外部效果仍须核实。从参考实现推断部署的全局 NDU 则必须补全闭环与效用条件，单 MEM 的整数 parity 不够。

本文只给条件性证明和代数反例。没有执行新实验，没有证明全系统 NDU、任意浮点导出、GRU 原生资格、更新器迁移或 RSI，也没有追溯升级原确认实验的结论。
