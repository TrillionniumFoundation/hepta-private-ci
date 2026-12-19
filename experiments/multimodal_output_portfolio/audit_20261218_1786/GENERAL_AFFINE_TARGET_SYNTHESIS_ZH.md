### 5.13 一般递归 NDU 怎样变成可编辑的监督目标

固定真实 forward law、policy、信息过滤、终端量和 driver 后，仅改变一个用于估计价值的 critic 参数 \(w\)，不会改变该固定系统的真实 \(U_0\)。因此“优化 critic 权重”首先是估计问题；要改善真实效用，还需把估计结果用于控制，或者改变生成参数并处理相应 forward/driver/terminal 敏感度。§5.6 的切线方程适用于后者，不能把 critic 的回归导数直接称为真实效用对生成参数的导数。

对标量方程
\[
dU_s=-g(s,U_s,Z_s)\,ds+Z_s^\top dW_s,\qquad U_T=\xi,
\]
在冻结基点 \((\bar U,\bar Z)\) 处取
\[
a_s=g_y(s,\bar U_s,\bar Z_s),\quad
b_s=g_z(s,\bar U_s,\bar Z_s),\quad
c_s=g(s,\bar U_s,\bar Z_s)-a_s\bar U_s-b_s^\top\bar Z_s.
\]
冻结基点适应于同一过滤，积分系数取可预测版本。线性化方程为
\[
dV_s=-(a_sV_s+b_s^\top Z_s^V+c_s)\,ds+(Z_s^V)^\top dW_s,\qquad V_T=\xi.
\]
在可积性和随机积分真鞅条件成立时，\(V_t\) 等于下列路径目标的条件均值：
\[
\Lambda_{t,s}=\exp\!\left(
\int_t^s(a_r-\tfrac12\|b_r\|^2)dr+\int_t^s b_r^\top dW_r
\right),\qquad
T_t^{\rm lin}=\Lambda_{t,T}\xi+
\int_t^T\Lambda_{t,s}c_s\,ds,\qquad
V_t=E[T_t^{\rm lin}\mid\mathcal F_t].
\]
证明直接来自 \(d(\Lambda_{t,s}V_s)\) 的乘积公式：两个 \(b^\top Z^V\) 项抵消，剩下 \(-\Lambda c\,ds\) 和零条件均值的鞅增量。目标平方可积时，条件均值就是平方损失的总体最优预测；冻结该目标和特征后，可使用前述 ridge 参数编辑；受限 affine head 仍有相应表示、参数类投影和正则误差。这里的平方损失拟合的是已经变换的线性化路径目标，而不是把原始终端量直接当作任意 NDU 的 MSE 标签。

令 \(r_s=g(s,U_s,Z_s)-a_sU_s-b_s^\top Z_s-c_s\)。同一终端下，
\[
U_t-V_t=E\!\left[\int_t^T\Lambda_{t,s}r_s\,ds
\mid\mathcal F_t\right].
\]
若终端也被近似成 \(\Xi\)，需再加
\(E[\Lambda_{t,T}(\xi-\Xi)\mid\mathcal F_t]\)。
若 driver 对 \((y,z)\) 的梯度是 \(L_g\)-Lipschitz，则
\[
|r_s|\le \tfrac{L_g}{2}
\bigl(|U_s-\bar U_s|^2+\|Z_s-\bar Z_s\|^2\bigr).
\]
这给出冻结局部目标的误差项；没有 \(\bar Z\)、路径增量或真鞅条件时，公式本身不会生成缺失的数据。driver 本来就是同一仿射式且终端未变，是精确性的充分条件。

只知道终端的边际分布仍不够。例如同一 Brownian 过滤下，固定 \(g=\kappa z\)、\(0<\kappa T<\pi\)，取 \(\xi_\sigma=\sigma\sin W_T\)、\(\sigma\in\{-1,1\}\)。两个终端具有完全相同的边际分布，而直接代入 Itô 公式得
\[
U_t^\sigma=\sigma e^{-(T-t)/2}
\sin\!\bigl(W_t+\kappa(T-t)\bigr),
\]
故两个 \(U_0^\sigma\) 符号相反。driver 对路径噪声的作用和终端的耦合不能被终端直方图替代。

上述目标也不自动满足现有 Q24 标签的 \([-8,8]\) 域：即使 \(b\) 有界，指数鞅通常没有确定的逐路径上界。例如，当 \(b=0\)、\(|a|\le A\)、\(|c|\le C\)、\(|\xi|\le M\)、剩余时长 \(\Delta\)，有直接的
\(|T_t^{\rm lin}|\le e^{A\Delta}(M+C\Delta)\)。
Entropic 子类可使用其自身指数变换，但未来总回报必须是 \(\xi+\int_t^T r_sds\)，已付成本应留在状态或既有效用中，不能在每次 continuation 又收一遍。

本节是从已审阅推导重新写成的综合说明。旧独立数学正文在离线 workspace 中暂不能读取，本节不冒充其原 SHA 文件；已保留的 [一般参数编辑独立复核](general_ndu_parameter_edit_runtime_peer_20261219.json) 和 [Affine-y 独立复核](affine_y_recursive_target_runtime_peer_20261219.json) 仍分别标明它们审阅的原始身份。

### 5.14 先把仿射递归目标接到真实生成片段

一个可实施的子域是 \(g(s,U,Z)=a_sU+c_s\)、\(a_s\le0\)、\(g_z=0\)。设 \(N<\infty\)，各 \(\tau_i\) 是同一过滤下有界、有序的停止时刻，\(\tau_N=T\) 为终端 \(\xi\) 所属时点，系数与目标满足上述可积条件。对真实连续区间 \([\tau_i,\tau_{i+1}]\)，定义
\[
D_i=\exp\!\left(\int_{\tau_i}^{\tau_{i+1}}a_sds\right),\qquad
B_i=\int_{\tau_i}^{\tau_{i+1}}
\exp\!\left(\int_{\tau_i}^{s}a_rdr\right)c_sds.
\]
完整路径目标满足 \(T_i=B_i+D_iT_{i+1}\)、终点 \(T_N=\xi\)。由于本段 \(B_i,D_i\) 在下一时点可测，条件期望与塔性质给出
\[
U_{\tau_i}=E[B_i+D_iU_{\tau_{i+1}}\mid\mathcal F_{\tau_i}].
\]
若本段 \(a=-\delta,c=\kappa\) 常数、真实时长 \(\Delta_i\)，则
\(D_i=e^{-\delta\Delta_i}\)，
\(B_i=\kappa(1-e^{-\delta\Delta_i})/\delta\)；\(\delta=0\) 时连续取 \(\kappa\Delta_i\)。

当终端界为 \(M\)、\(|c|\le C\)、真实剩余 horizon 不超过 \(H\) 时，完整路径 \(|T_i|\le M+CH\)。这不能自动保证任意 bootstrap \(B_i+D_i\bar U_{\tau_{i+1}}\) 在同一范围；必须同时给 continuation 的剩余 horizon 界和估计误差。现有 bounded discount 的离散投影核也不能通过裁剪 \(D>1\) 来代表正 \(a\) 的原问题。

下一实现需要实际 producer 保存原 Decision/action、开始与结束观察、同一时钟域及 epoch、费用单位与缺失状态、终局或真实 successor、冻结 driver/continuation 身份，并沿原签署和更正链保留来源。已有终局 cohort 把每个 Decision 绑定到唯一 episode 和当前 terminal Outcome，尚不能当作多步 transition。自然媒体完整树的总进程时间也不能除以叶数来补出路径时长。

针对这些具体接口，已完成 [19 个固定源码的 Segment producer 审计](AFFINE_Y_SEGMENT_PRODUCER_SOURCE_AUDIT_ZH.md)。实际接点是现有 native 的真实发送和 correlated terminal 观察，以及原 durable capture/Observer/ACK 链；当前仍缺四模态选中路径 worker、真实逐段时钟/费用和 successor 接线。该项是后续代码工作的明确边界，不是已经执行的新采集实验。

