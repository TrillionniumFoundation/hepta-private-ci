# 多模态生成的统一状态、控制与递归效用模型

本节整理既有理论，未声明新发现。区分物理执行时间 \(t\)、模态内部进度 \(\tau_m\) 与训练迭代 \(n\)。令

\[
c_0=\operatorname{Fuse}_\phi\{E_{\phi_m}(x^m),m_{\rm in},t_m\},\quad
S_0=I_\Theta(c_0,\xi_0,B_0,J),\quad
S_t=(c_0,H_t,z_t^{1:M},P_t,B_t,q_t,\mu_t).
\]

这里 H 是共享 Hepta 状态，z 是分模态生成状态，P 是独立的 formation/preference 状态，
q 保存已提交输出、完成标记和必要历史，μ是隐藏状态的条件信念。mask、时间戳和模型版本须显式绑定。
初值必须保留影响最佳控制的信息；新声音、视频帧或工具结果通过过滤/驱动更新状态，不能假定一次 encoder 已包含未来信息。[S1,S2]

## 动力学、资源与协方差

控制 \(u_t=(a_t,\vartheta_t,\text{route}_t)\) 非预见、合法，\(a_m\ge0\)，资源约束由可行集给定。
生成器权重 Θ 在一次运行中冻结；ϑ是允许的 formation 控制，两者不混用：

\[
\begin{aligned}
d\tau_m&=a_mdt, &dz^m&=a_mb_m(S,u)dt+\sqrt{a_m}\,\sigma_m(S,u)dW^m,\\
dP&=h_\vartheta(P,O,u)dt+\sigma^P_\vartheta(S,u)dW^P,&dH&=b_H(S,u)dt+\Sigma_H(S,u)dW,\\
dB&=-c_{\rm phys}(S,u)dt-dC_{\rm event}.&&
\end{aligned}
\]

在单位内部时间扩散为σ、独立驱动且时间变换满足适应性条件的profile中，计算时钟给出
\(\sqrt{a_m}\) 扩散。若直接规定物理时间驱动

\[
d\langle W^m,W^n\rangle_t=R_{mn}dt,
\quad d\langle z^m,z^n\rangle_t
=\sqrt{a_ma_n}\,\sigma_mR_{mn}\sigma_n^\top dt,
\]

则联合协方差含上述交叉项；R必须半正定。它不能从“同一 Brownian 在不同内部时钟取值”未经证明地推出。
P、H和z共用创新时也保留交叉协方差。随机选择一个动作是混合核，和同时分配计算、线性组合金融收益各不相同。[S2]
以下HJB中的Σ是吸收R平方根后的完整扩散矩阵；不能一边使用相关驱动，一边遗漏生成元中的R。

## 停止与递归效用

停止时间 \(\tau\le T\) 只可在全部必需输出可交付且 decoder reserve 足够时采用。终端净值记为
\(G_J(S_\tau)\)；终端质量只计一次，不能作为即时奖励后再加 continuation。
物理扣费与效用价格分开记账，同一软费用仍只出现一次。[S3]
每次继续都须保留完成义务所需的可执行资源；期限制约下未完成的情形须事先定义失败终端，不能记成合法交付。
任务目标J、评价器和输出义务保持固定，formation可以改变已准入的偏好状态，不得改写成功判据。

下式是面向生成系统的标量 Brownian 扩展 profile；Z 依赖、跳跃与停止要分别满足自己的数学条件，不能自动继承原文所有定理。令 \(g=f-\lambda\mathcal L\)：

\[
dU_t=-g_\vartheta(t,S_t,u_t,U_t,Z_t)dt+Z_t^\top dW_t,
\qquad U_\tau=G_J(S_\tau),\qquad V=\sup_{u,\tau}U.
\]

适定性、比较原理、充分状态及正则性成立时，候选停止方程为

\[
\max\!\left\{G_J-V,\;
\partial_tV+\sup_u\left[\mathcal L^uV+
g_\vartheta(t,S,u,V,\Sigma_u^\top\nabla V)\right]\right\}=0.
\]

纯扩散生成元为 \(\mathcal L^uV=b_u\cdot\nabla V+\tfrac12\operatorname{tr}(\Sigma_u\Sigma_u^\top D^2V)\)。
离散token、reset或跳跃须增加其非局部生成元/边界条件及对应效用martingale；信息过滤没有Brownian表示时还需正交martingale。
这不是一般多模态模型已经具有光滑全局解的声明。[S1,S2]

## 固定风险特例、初始law与训练

当前固定η、相容风险时钟的特例可写

\[
V(x)=-\eta^{-1}\log E[e^{-\eta R}\mid x],\quad
J_\rho=-\eta^{-1}\log\sum_x\rho_xe^{-\eta V(x)},\quad
\nabla J_\rho=\sum_x
\frac{\rho_xe^{-\eta V(x)}}{\sum_y\rho_ye^{-\eta V(y)}}\nabla V(x).
\]

ρ是预定训练/评价初始分布；运行中观察更新的是μ及条件价值，不应重置ρ或用有利batch改写目标。
平均条件CE是另一合法偏好。一般NDU含内生formation和递归driver，不能全部缩成这个单一终端指数矩。[S1,S4]

固定事件支持及可微实际概率核时，令 \(Q(\omega)\propto p_{\Theta,\psi}(\omega)e^{-\eta R_\Theta(\omega)}\)，则

\[
\nabla J_\rho=E_Q\!\left[
\nabla R_\Theta-\eta^{-1}\nabla\log p_{\Theta,\psi}(\omega)\right].
\]

此处导数固定事件标签；初值、持续状态、共享参数、成本和概率变化都必须保留。
ω包含初始context，\(p(\omega)=\rho(x)p_{\Theta,\psi}(\text{trace}\mid x)\)，ρ不参与训练。
同一分布变化不能同时用score和另一条pathwise链重复计入。确定codec/整数概率平台不凭softmax标签获得这个导数。
一般递归DAG按节点传播风险倾斜权和γβ伴随；训练产生新候选版本，再独立评价采纳。[S4,S5]

### 精确来源

- **S1**：`TrillionniumFoundation/NDU@78621c69f702591914979f36b021ac69edecf797`，`papers/Neural_foundations__ECTA_/source/ECTA.tex`；定义599–621行，适定性627–640行，动态一致性752–777行，联合HJB1166–1201行。
- **S2**：`hepta-private-ci@8ff72549f6972c29fa4466e1b77be918ad353b83`，`docs/learning/NDU_FBSDE_SPEC.md` §§3、5；`experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md` §§1–3。
- **S3**：同一 main，`experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md` §§2–5。
- **S4**：`hepta-private-ci@ab86a98df6613e5dddca9e1b0479612c4f3a9d2b`，`research/ndu_actual_score_gradient_20261223/ACTUAL_SCORE_GRADIENT_ZH.md` §§1–5。
- **S5**：同一 continuation 分支，`research/ndu_recursive_dag_20261223/README_ZH.md`；`research/ndu_continuation_20261223/NDU_GENERATOR_GRADIENT_ZH.md`。
