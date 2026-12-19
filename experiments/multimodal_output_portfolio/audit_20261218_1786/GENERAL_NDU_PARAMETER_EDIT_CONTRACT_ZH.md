# 一般 NDU 到参数编辑：冻结算子、路径目标与终局监督

本文是接口与条件证明补充，没有新增 solver、拟合、采样或部署。结论仍限标量 BSDE；原偏好动态、效用单位、可行控制及费用语义须固定。critic、策略/生成器和偏好模型不是同一个优化变量。

## 1. 已有证明与本次新增范围

固定研究提交 f430cbd333d46f53f505372a935e78e062937b0c 的 continuation_20261217 文稿已经覆盖：

| 已有文稿 | 已有结果，本次直接继承 |
|---|---|
| GENERAL_RECURSIVE_NDU_FORWARD_HJB_VARIATION_ZH.md §§4–6、10 | 完整 forward tangent、加权伴随、共享参数导数、合法线段上的误差改善门 |
| BILEVEL_ENCODER_CONTROL_ENVELOPE_ZH.md §5 | 一般离散隐式节点的完整 Jacobian；不能漏掉子值、z 或步长依赖 |
| MONOTONE_TILTED_NDU_SOLVER_ZH.md §§2–6 | 正权离散算子、scheme 误差与所需 joint innovation；终局 CE 不是通用 driver |
| 本次审计 general_ndu_sensitivity_zh.md | 固定 law 下的线性敏感度及参数/law/policy 变化的边界 |

本次仅明确：哪一种参数可以对什么目标编辑；如何把一个已冻结的线性 BSDE 变成合法的局部回归 target；以及为什么 K/L 的终局边际数据尚不足以构造一般 NDU target。完整伴随并不是一个尚待重新发明的算法。

## 2. critic 编辑与真实效用梯度是两个接口

令 w 只参数化一个未接管行为的近似器 q_w，真实 forward law、policy、driver g 与终端 ξ 全部冻结。原 BSDE 的解不依赖 w；其唯一性直接给 ∂_w U=0。训练 q_w 的预测损失仍可有非零梯度。把 critic 数值增加当成真实 U 增加，或者把 BSDE 的 Z 当作 w 梯度，都改变了问题。

若参数 ν 确实改变真实 driver/终端，在固定 forward law、同一滤过及已证明可微/可积的分支，已有敏感度式给

\[
D_\nu U_t[h]=E_t\!\left[
\Lambda_{t,T}D_\nu\xi[h]
+\int_t^T\Lambda_{t,s}D_\nu g_s[h]\,ds\right],
\quad
d\Lambda_{t,s}=\Lambda_{t,s}(g_y\,ds+g_z^\top dW_s),\quad\Lambda_{t,t}=1.
\tag{1}
\]

这里的 Dνg 保持状态、U、Z 固定；若 ν 还改变 encoder、生成过程或 feedback，必须改用既有完整 tangent/adjoint，保留初态、drift、diffusion、decoder 和 policy 的全部链式项。离散动作切换、时钟/STOP 边界及 Q24 量化不能直接套可微式。

因此参数编辑请求至少应区分 CriticProjection 与 PolicyGeneratorGradient。前者固定真实目标并拟合值；后者必须交付真实根效用导数或新旧根值的误差界。以基点的合法伴随生成梯度后再做局部更新，只支持原文所列误差/光滑性下的局部改善，不自动是全局 NDU 最优。学习评价器或偏好参数本身还需外部校准，不能以抬高自评分作为同目标改善。

## 3. 一个可监督的冻结线性 BSDE 目标

固定确定时段 [t,T]、实际可见 F_t、已执行动作和后续 policy；W 是声明滤过中的标准 Brownian，具有所需鞅表示。冻结一对适应的参考过程 (\bar U,\bar Z)，所有 coefficients、target artifact 和 path law 都不依赖本轮待拟合 w。沿该参考定义

\[
a_s=g_y(s,\bar U_s,\bar Z_s),\quad b_s=g_z(s,\bar U_s,\bar Z_s),\quad
c_s=g(s,\bar U_s,\bar Z_s)-a_s\bar U_s-b_s^\top\bar Z_s.
\tag{2}
\]

state/action/preference 依赖在记号中省略，仍来自同一实际路径。取有界渐进可测 a,b,c、有界 F_T 可测 continuation Ξ；线性解及乘积满足原敏感度文稿的 S^p/H^p、p>2 与真鞅可积条件。定义

\[
dV_s=-(a_sV_s+b_s^\top K_s+c_s)ds+K_s^\top dW_s,\qquad V_T=\Xi,
\]
\[
\Lambda_{t,s}=\exp\left\{\int_t^s(a_r-\tfrac12\|b_r\|^2)dr+
\int_t^s b_r^\top dW_r\right\},\qquad
T_{\rm path}=\Lambda_{t,T}\Xi+\int_t^T\Lambda_{t,s}c_sds.
\tag{3}
\]

则 V_t=E[T_path|F_t]。证明：Itô 乘积中的 b·K 互相抵消，
d(ΛV)=−Λc ds+Λ(K+Vb)ᵀdW；积分后取原 F_t 条件期望即得。b 有界给指数真鞅及所需矩，a 有界保留积分因子的矩；不能把没有可积依据的局部鞅直接取零期望。Λ 为正，但 a≠0 时通常不是概率密度；将其经验归一化会改变这个目标。

对 F_t 可测 feature x 和 q_w=xᵀw，条件平方损失恰有

\[
E[(q_w-T_{\rm path})^2\mid F_t]
=(q_w-V_t)^2+\operatorname{Var}(T_{\rm path}\mid F_t).
\tag{4}
\]

因此在所有 path targets 已正确冻结后，N≥1 行的局部数值问题可以是

\[
\min_w\ \frac1{2N}\sum_i(x_i^\top w-T_{{\rm path},i})^2+
\frac{\lambda}{2}\|w-p\|^2,\qquad\lambda>0.
\tag{5}
\]

它是严格凸的 fixed-feature mean/ridge 问题。平方监督不意味着把底层 NDU 风险改为零；风险/递归结构已经在 target 中。若 x 不是 F_t 的充分表示，(4) 仍成立但共享线性类保留表示/投影误差。冻结只是定义本次经验目标；从同一批标签选参考过程后再冻结，不会自动获得 iid 或此前的 martingale 总体界。

这一 target 与当前 K 的真实 Terminal Outcome.value 并非同一数据类型。只有原 source profile、输入/标签域、训练权限及新 target 的来源均满足，才可能复用 G 的数值求解核；不能重标原 K scope。

## 4. 必须保留线性化和 continuation 误差

设真实同 law 解为 (U,Z)，终端为 ξ。定义实际线性化残差
r_s=g(s,U_s,Z_s)−a_sU_s−b_sᵀZ_s−c_s。两方程相减并重复乘积证明，得到

\[
U_t-V_t=E_t\!\left[\Lambda_{t,T}(\xi-\Xi)
+\int_t^T\Lambda_{t,s}r_sds\right].
\tag{6}
\]

若 g 在连接参考与真实解的域上对 (y,z) 的梯度为 L_g-Lipschitz，Taylor 积分余项给

\[
|r_s|\le\frac{L_g}{2}\bigl(|U_s-\bar U_s|^2+\|Z_s-\bar Z_s\|^2\bigr).
\tag{7}
\]

式 (6) 中各项须有相应加权可积性。它把 continuation、线性化与回归误差分开；未知的 U/Z 误差不能填零。若 driver 本来就是冻结的 affine 形式且 Ξ=ξ，则两项均为零；一般非线性情形不能默认残差为零。完成一次 (5) 不自动解出原非线性 BSDE，更不证明多次重冻结必收敛。数值时间离散和 path integral 的求积误差还需另计。

## 5. 有界终局同分布仍不能识别一般 NDU：精确反例

取固定 T>0、一维标准 W、W_0=0、0<κT<π，两个固定动作 a=±1。同一个 globally Lipschitz driver 是 g(z)=κz，终端为 ξ_a=a sin(W_T)。显式解为

\[
U_t^a=a e^{-(T-t)/2}\sin(W_t+\kappa(T-t)),\qquad
Z_t^a=a e^{-(T-t)/2}\cos(W_t+\kappa(T-t)).
\tag{8}
\]

直接 Itô 计算：指数因子的 +1/2 项与 sin 的 −1/2 项抵消，留下 dU=−κZdt+ZdW；终端也正确。故

\[
U_0^{+}=e^{-T/2}\sin(\kappa T)>0,\qquad U_0^{-}=-U_0^{+}.
\tag{9}
\]

P 下 W_T 对称，故 ξ_+、ξ_- 完全同分布且均有界；任意相同 η 的终端 CE 都相等。把两动作的 decoder 符号同时反转会保留全部 (action,terminal value) 条件分布，却交换真实 NDU 的最优动作。仅靠这些终局边际样本的算法，即使有无限样本，也不能分辨两种系统；所缺的是 terminal 与声明 innovation/driver 的共同路径关系。

这只针对允许方向性 g_z 的一般 Lipschitz driver 类。它没有否定标准 entropic driver 的正确 CE 表示；若某个原 NDU profile 另要求 z↦−z 对称或其它风险/旋转对称性，必须另查该 profile 是否允许 κz，不能将本例越域套用。改变噪声坐标时，driver 的系数也须按同一坐标变换，不能把任意重命名当物理收益。

## 6. 终局 CE 什么时候足够，现有有界数值核什么时候能接

既有充分例是固定 η、完整 Brownian 表示域、g=r−η||Z||²/2：若真实标签确为同一固定 policy 下、当前决策时点 t 之后的完整净回报 R_t=ξ+∫_t^T r_s ds，费用恰计一次，所用决策条件信息正确，则条件 CE 的 proper loss 可学习该 selected-action 值。0..t 的既付费用不在这个未来净回报中重复计入；若采用 root 累计口径须明确相应的已实现费用调整。只记录 ξ 而遗漏随机 r、换 continuation policy、遗漏已声明的 discount/risk-clock 转换，都不属于这个充分例。对更一般 driver，应先证明相应算子或变换，不能仅更换 η 数值。

另一个具体接线限制是样本范围：即使 Ξ,c 有界，(3) 的 T_path 未必有确定界。令 a=c=0、b=β≠0 为常数、Ξ=1，则 V_t=1，但 T_path 是无上界的 lognormal 指数。当前 K/G 的 ±8 标签域不能直接接收所有这样的路径；随意 clipping 会改变 (5) 的目标。

最窄可验证新 profile 可以先取 b=0，|a|≤A、|c|≤C、|Ξ|≤M、Δ=T−t 已冻结；此时逐路径

\[
|T_{\rm path}|\le e^{A\Delta}(M+\Delta C).
\tag{10}
\]

若按明确效用单位该界≤8，且真实特征仍满足原≤64布局及其域，则目标范围与现有数值核相容。取 driver 本来就是 a_s y+c_s 时无 driver 线性化误差；允许一般非线性 g_y 时须继承 (6)–(7)。b≠0 的扩展需另给合法 bounded-law/尾误差/求积 profile 或匹配的求解器，不能因条件值有界就宣称加权样本有界。

## 7. 尚缺的最小真实数据接口

| 接口组 | 必须由原 owner/目标实现提供的冻结对象 |
|---|---|
| 目标 | g、原偏好规则/状态、终端/费用单位、scalarization、policy 与参数用途；由谁提供真值/导数 |
| 信息与过程 | 当前 Decision/Cell admission 的 F_t frontier；真实区间与资源时钟；配对 path/innovation、协方差坐标、运行费用、reset/STOP 语义 |
| continuation | Ξ 的确切 artifact/版本/输入/行为 policy；若终局则绑定真实 Outcome；不能使用未来标签作当前输入 |
| 冻结算子 | 参考 U/Z、a/b/c、线性化点、积分/离散 scheme 与误差；所有 target 随同一版本一起冻结 |
| 数值编辑 | feature/profile/prior、action mask、sample 去重、标签界、(5) 的 λ、实际部署误差；shared-head 投影不等于逐状态自由控制 |
| 重新求值 | 当前 Memory/Ledger/registry、完整来源、参考过期和目标变化；真实梯度/根值误差与原独立评价/使用程序 |

固定 L 的 cell_terminal_head.rs、cell_terminal_cohort.rs 当前只配对真实所选动作的终局值；HeadLearningContractV1 绑定了 encoder、prior、动作和单位，未为上述路径创新、a/b/c 或 continuation 提供这份新 target 来源。既有 hepta-ndu 协方差/递归数值部件与 SNGR affine shadow 也不自动补齐这条 owner 数据关系。

训练环先构造并验证匹配目标的冻结 rows/算子，再拟合 critic 或按真正的伴随更新生成参数，随后评价同一真实目标。推理环使用当前已允许的 critic/controller、完整状态与合法资源做动作选择；它不会在一次 head evaluate 中重新证明 target law、闭合 BSDE 或获得新的行为授权。

一手可微性背景沿用 Ankirchner–Imkeller–dos Reis (2007), Theorem 2.1 与其条件，见 [作者全文](https://webhomes.maths.ed.ac.uk/~gdosrei/publications/AnkirchnerImkellerReis2007.diffbsde.pdf)。本文 (3)–(10) 在已声明条件下直接推导；没有将经典伴随、条件期望回归或 Itô 计算称为新的基本理论。
