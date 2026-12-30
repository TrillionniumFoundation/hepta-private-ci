# 连续 allocation 的局部误差到初始 NDU：已有结果与剩余接缝

状态：固定 main `2b59076f64d65e5068fddbbae5590b07c517368f` 的独立源码/理论审阅。无新数值求解、项目函数、H 或科学执行。本文不修改原稿，不将下述接线建议记成已实施算法。

## 1. 回答

**已有明确的局部→全局误差递推，不能从零重写其研究归属；但当前已读 main 尚未把“连续 allocation＋cash-additive G+＋Stop/reset finite-fuel DAG＋初始聚合”合成一份已实现、可消费原图的完整合同。**

已读来源的精确位置如下；相对路径都在 `research/ndu_portfolio_continuation_20261229/`。

| 文件 / Git blob | 已有公式 | 准确适用范围 |
|---|---|---|
| `output_allocation_error_v1/THEORY_SOURCE_ONLY_V1_ZH.md` / `efd3aa35adecd0b263cacbde210fe52f8ac62764` | 式 (5) 近似 LMO/梯度 gap；(6) 系数误差；(7) 局部实际采用损失；(12)–(13) 完整多阶段策略误差 | 固定共同可行集、可实现的仿射共同场景、moment-NDU 隐式根；有限时间层；source-only |
| `output_allocation_envelope_v1/THEORY_SOURCE_ONLY_V1_ZH.md` / `2053f840a833a32eadc561c424ac2fc36d89f193` | (1)–(3) 精确包络及 law/内容导数；(5)–(7) 配置/根/Jacobian/分母梯度误差；(9) 参数预算乘子；(11) 条件一次更新 | 全局最优配置、固定或明确参数化约束；强凹/混合导数条件另证；不是全局网络最优 |
| `ndu_kernel_error_v1/THEORY_ZH.md` / `53aa8eba8b6e144b1421063c47fd11862e85a940` | §3 TV 常数；§4 `E_t` 递推及 `γ+2E_0` | 完整有限 count law、共同合法动作和值域；模型误差与原生数值误差分列 |
| `LEARNED_MODEL_ERROR_ZH.md` / `2d37b0e26f6dcb0b76f63702a49bacbda80269b1` | §1 统一模型误差；§2 单锚点残差；§3 moment-NDU TV/rate 界 | 收缩固定点；只有当前锚点误差时不得调用全域模型比较 |
| `rust_moment_ndu/finite_horizon_ndu_v1/THEORY_ZH.md` / `4d70b133e08b2bcca4a8def6c28f3501df9715bf` | §3 最优区间与 own-policy 区间分别传播，根 `optimal.upper-policy.lower` | 确定性相邻层图；预算充分性由 caller 提供 |
| `rust_moment_ndu/stochastic_finite_ndu_v1/THEORY_ZH.md` / `f9d99c43075be4679121efb9a6f8a65869df8c25` | §4 随机图两套区间和完整反馈策略损失 | 已知 count law、下一层随机后继、矩形 Markov 策略类；没有连续 allocation solver 或同时间 reset |
| `rust_moment_ndu/POLICY_INTERVAL_THEORY_V1.md` / `f8fb117921e0cce797694a143db56c79db1d4518` | §2 固定策略端点区间；§3 有正余量动作替换 | 收缩有限模型；完整采用策略另验，不是实际连续控制器 |

`output_allocation_semantics_v1/THEORY_SOURCE_ONLY_V2_ZH.md`（blob `4f1c0c4c7ead9d249bf159931c072d44daaeb3c0`）还已明确区分随机选一个 kernel 与同场景同时份额、证明单步凹性/KKT，并明确其 §5 的真实继续值通常未必对 allocation 仿射。不能把这个限制略去后套用局部配置求解器。

## 2. 已有局部和有限层公式

令原 moment-NDU 的
\[
H_t(u)=(1+\Delta_t\rho_t)u+\Delta_t\lambda_t\log\cosh u,
\quad C_t=[1+\Delta_t(\rho_t-\lambda_t)]^{-1}.
\]

对真正可实现的共同场景 `Y(a)=q0+aᵀR`、同一个合法集合 A，原文的预像系数误差为
\[
\epsilon_t=\epsilon_{0,t}+\epsilon_{\mu,t}+\epsilon_{c,t}
                 +\tfrac{\beta_t}{2}\epsilon_{v,t}.
\]
其中 `εμ`、`εv` 必须在整个合法 A 上分别界定均值线性项和协方差二次型；费用用预像效用单位。原文式 (5) 给可复核的估计问题求解差距
\[
\eta_t\le \ell_t+\epsilon_{{\rm LMO},t}+D_t\epsilon_{g,t},
\]
其中方向和点积误差、真实可行性均要核实。若真实差距只知道这个右端，就保存该上端，不把近似 LMO 的输出值称为全局差距。

在共同 `[-M,0]` 值盒、`βM≤1`、全部动作不变域和固定终端条件下，原文已给
\[
E_t^*\le C_t(E_{t+1}^*+\epsilon_t+\eta_t+\tau_t),\qquad
E_t^\pi\le C_t(E_{t+1}^\pi+\epsilon_t+\tau_t),
\]
因而
\[
0\le V_t^*-V_t^\pi\le
\sum_{j=t}^{H-1}\Big(\prod_{k=t}^{j}C_k\Big)
(2\epsilon_j+\eta_j+2\tau_j)
+2E_H\prod_{k=t}^{H-1}C_k.\tag{A}
\]
`τ` 是包含评价舍入的实数预像残差，不能以 float residual 或有限差分差冒充。最优值和采用策略值各自对近似表的误差相加，解释了 `2ε`、`2τ`；不是把最优后继用于实际采用策略。

这已经覆盖“每层局部配置 gap＋系数误差→全局初始值”的有限层版本。现有声明是 source-only，且没有承诺已取得自然模型的统一统计/导数界。

## 3. 为什么这还不是完整 cash/reset 图接线

首先，`Φ_p(y)=E_p y−βΔ(√(1+Var_p(y)/Δ)−1)` 的确 cash-additive；但 `H^{-1}(Φ_p(y)+Δr)` 一般不 cash-additive，特别 `λ>0` 时平移后的 `logcosh` 变化不能忽略。原文 (A) 使用 `C_t` 正是为此。f4/473a 的 G+、flow discount、reset fee 和 initial G+ 应用自己的数值合同，不能改名后直接继承 H 逆的证明。

其次，同时间 reset 不能被当作普通时间前进一步并乘同一个 `C_t`。有限燃料使 `(剩余时间,剩余 reset)` 的合法后继严格降 rank；它给有限 DAG，而不是让每条 reset 自动拥有收缩常数。Stop 也不应继续乘一个完整剩余时域的折扣。

第三，连续配置的局部子问题通常只是一类动作。必须把 Stop、reset、不同模式、失败/回退及边界不可行动作纳入同一个全合法 options 上界。局部流动作最优不等于整个 Bellman 最优。控制共享参数/不可分预算没有放入状态时，逐节点最优动作可能不能由同一个策略实现；此时所得值是松弛上界，不能用作可部署 lower。

第四，已读 Rust 接口要求每个后继严格进入下一时间层；它没有本轮所需同时间 reset 的身份/现金/输出 carry。研究 f4 的 current-parent 原图提供更接近的语义，但与主干运行时的 actor 可见状态、目标不可见部署和 owner generation 仍需显式适配。

## 4. 下一步最小的通用误差账目合同

以下是建议实现的接线规格及直接归纳，不是本轮已执行的新求解器。

令有限图节点 i 按严格递减 rank 排列。节点包含完整 cash、clock、fuel、history、持久输出、model/owner identity。每个合法动作 a 的精确备份 `Q_i^a` 对所有实际孩子逐坐标单调，并有已证明的 `L_ia` 上确界 Lipschitz 界。Stop 是无孩子动作。对真实可部署、状态间可拼接的策略类，
\[
V_i^*=\sup_{a\in A_i}Q_i^a(V^*_{C(i,a)}),\qquad
V_i^\pi=Q_i^{\pi_i}(V^\pi_{C(i,\pi_i)}).
\]

保存共同近似值表 `vhat`；在它的孩子值处，每个合法动作的估计 `Qhat` 满足统一真实误差 `ε_i`，所选真实可行动作满足 `sup_a Qhat_i^a−Qhat_i^{π_i}≤η_i`，并有 `|vhat_i−Qhat_i^{π_i}|≤τ_i`。连续动作的 sup 必须由有效 gap/包围覆盖整个合法集合，不以有限未覆盖样本替代。

定义终端 `e_i^*=e_i^π=已建立终端误差`，向上按 rank 计算
\[
e_i^*=\epsilon_i+\eta_i+\tau_i+
       \sup_{a\in A_i}L_{ia}\max_{j\in C(i,a)}e_j^*,\tag{B1}
\]
\[
e_i^\pi=\epsilon_i+\tau_i+
       L_{i\pi_i}\max_{j\in C(i,\pi_i)}e_j^\pi.\tag{B2}
\]
无孩子的最大值取零；也可保留动作逐项的更紧误差后取 max。由三角不等式、`|sup f−sup g|≤sup|f−g|` 和备份 Lipschitz 性，从终端归纳得到
\[
|V_i^*-\widehat v_i|\le e_i^*,\quad
|V_i^\pi-\widehat v_i|\le e_i^\pi,\quad
0\le V_i^*-V_i^\pi\le e_i^*+e_i^\pi.\tag{B3}
\]
估计模型与真实模型必须具有共同合法动作和孩子坐标；没有这个条件时应另报动作集合/状态抽象误差。

对 monotone cash-additive G+，1-Lipschitz 来自 `w−d≤v≤w+d` 的单调夹逼和现金平移。若 flow 为 `γG+(children)−c`，取 `L=γ`；原式若把费用放 G 内则仍按其真正定义计。精确 reset 为 `V(child)−c_reset` 时取 `L=1`，而不是人为折扣。有限 fuel 保证归纳终止；有循环的原图不能用此 DAG 公式。

若初始同一固定 law 的 monotone cash-additive G+ 使用各 row 的真实 `V*` 与 `Vπ`，其 regret 不超过 `max_row(e*+eπ)`；若该初始算子还有数值/模型误差，必须用自己的上下包围再计入。 learned ν 与固定 μ、跨 endpoint 不同 law 的值比较是不同问题；前述同-law regret 不能把重权收益算作 row 策略改善。

公式 (B) 为 (A) 的图结构接线版本：把 moment-NDU 的 `ε/η/τ` 从预像单位乘一次 `C`，并用正确动作 Lipschitz；不能重复乘两次 `C`，也不能把 reset 漏出账目。

## 5. 有限 saved verifier 的必要输入

下一实现应只消费已保存且被原独立 reader 准入的图、区间与误差依据，不重新运行模型/codec。

1. 完整节点、所有合法 actions、children、严格 rank，actual selected policy 与不同 profile 的 owner/parameter identities。不可只保存已选路径。
2. 每动作单调域与 `L_ia`、值单位、discount/fee 位置，Stop/reset 语义和终端禁用条件；reset 的持久输出/时钟/cash 不允许隐式重置。
3. 同一个合法连续集合及逐节点 gap：LMO upper、梯度误差、点积外向误差、实际量化份额和硬预算。若违反仿射共同场景条件，显式额外结构误差或拒绝。
4. 系数/联合 law/终端/费用/算术误差，分别标确定上界、固定事件的置信界或未识别；confidence 的并集范围覆盖全部被策略选择影响的节点。
5. optimal upper 使用全 options；feasible lower 使用自己选定动作和自己的所有孩子。计算 (B) 的 Fraction 加法、乘法、比较及 outward 端点，保存每个节点来源和最大贡献路径。
6. actor 仅使用声明可见信息。评估用后验 target 不是 actor 输入；若可见特征 alias，不得借完整状态策略 lower 给 memoryless actor 同等能力。

真正的剩余 blocker 是这些条件在当前实际图/连续配置执行层的共同实例化和读回闭合，而非一般误差传播定理缺失。本轮没有给出自然任务中这些常数已成立、共享 W 全局最优或 main 已生产采用的结论。
