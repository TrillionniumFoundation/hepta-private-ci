# Hepta Neuron 全模态生成的 NDU 组合控制与训练设计

日期：2026-12-26。本文说明 encoder 初值、forward output process、全局 NDU、动态 output portfolio、训练与推理如何组成同一个模型。设计建立在仓库既有理论之上；本轮新增实现与实验在第 9 节单列。

## 1. 判断与完整数据流

**这个思想可以成为一条明确的全模态训练和推理路线：把联合生成看成有任务约束与物理预算的受控随机过程，用固定目标下的递归效用评价整段轨迹，再学习生成动力学和控制策略。** Merton 提供动态随机控制的组织方式；不同模态的原始输出不需要拥有共同的线性加法空间。[1,2]

给定输入 `x=(text,audio,image,video)`、已观察模态 `observed_mask`、必须交付的模态 `required_mask`、不可变目标 `J` 和初始预算 `B0`，定义
\[
c=E_\phi(x,\mathrm{observed\_mask},J),\qquad
S_0=I_\theta(c,\xi,B_0,\mathrm{required\_mask},J).
\]
`c` 是条件表示，`xi` 是声明来源的生成随机性。条件也可作为不可变 memory 或 cross-attention 输入持续参与生成。若只保留一个压缩初值，需要验证它对后续控制和生成足够；确定初值配合确定动力学不会自行产生条件多样性。

随后按反馈策略重复“读取当前状态—确定合法生成动作—执行真实 refinement—观察真实后继—重新估值”，最后由各 decoder 共同交付
\[
Y_{\rm joint}=\{D_{\psi,m}(z_T^m,c):m\in\mathrm{required\_mask}\}.
\]
联合终端评价 `G_J(Y_joint)` 同时覆盖任务完成、各模态质量、跨模态一致性和既定成本约定。它应能识别“文字正确但声音或画面矛盾”，不能用几个边际均分自动替代联合质量。用户没有要求的额外模态也不应仅因提高内部总分而被强行输出。

## 2. 生成状态、偏好状态与价值函数各是什么

与仓库 [NDU FBSDE 规范](../../docs/learning/NDU_FBSDE_SPEC.md) 对齐，使用增广状态
\[
S=(X,H,P,B,c,J,\Theta,\kappa).
\]
其中 `X` 是各模态 latent、已提交文字前缀或媒体片段、生成进度和缓存；`H` 是 Hepta Neuron/cell 的内部动态状态；`P` 是 NDU 的潜在偏好；`B` 是剩余物理资源；`Theta` 是当前运行冻结的生成模型；`kappa` 包含必要 belief、噪声状态和当前控制政策约束。`c,J,Theta` 在一次运行中的动态坐标保持不变。

**`P` 不是 `X` 的新名字，效用 `U` 也不是已生成的输出。** `P` 可在固定任务范围内改变合法的资源分配或风险取舍，但不能把任务是否完成、观察标准或 `J` 自己改成更容易得高分的定义。

一个合格的标量 Brownian 子模型可写为
\[
dS_t=b_\Theta(t,S_t,a_t)dt+\Sigma_\Theta(t,S_t,a_t)dW_t,\qquad
dU_t=-f_\chi(t,S_t,a_t,U_t,Z_t)dt+Z_t^\top dW_t,
\]
\[
U_T=G_J(Y_{\rm joint}),\qquad \sup_{\pi\in\mathcal A(B_0,J)}U_0^{\Theta,\pi}.
\]
这里 `NDU` 是目标，`portfolio choice` 是控制变量，生成动力学、输出义务和预算是约束。先假设 portfolio 已最优再将其作为 NDU 的约束，会把待解问题循环定义。

原规范允许 `M^P`、`M^U` 两种逻辑驱动和向量效用；转换为上式必须先声明共同信息、协方差、martingale representation 与标量化。离散估计沿用 `Z_k Sigma_k=B_k`，只有 `Sigma_k=dt I` 时才简化为 `Z=B/dt`。该规范中的 `B_k` 是条件交叉矩，与预算 `B` 无关。`Z` 表示效用的噪声敏感度，不是参数梯度。下文 `chi` 表示效用模型参数，`eta` 专指 entropic profile 的风险系数。

## 3. Merton 类比中三种不同的权重

| 权重含义 | 动力学含义 | 对优化的影响 |
|---|---|---|
| 同空间、可兼容生成更新的同时组合 | 例如 `b_a=sum a_m b_m`、共享驱动下 `Sigma_a=sum a_m Sigma_m` | 噪声协方差可形成关于权重的二次型；须保留相关项 |
| 各生成器的计算时间份额 | `d tau_m=a_m dt`；独立时间变换通常产生 `sqrt(a_m) Sigma_m dW_m` | 生成元常对份额线性，不能直接套同时持有组合的风险公式 |
| 随机选择一个动作的概率 | `A~pi(.|S)`，实际每次只执行一个动作 | 估计的是 categorical 混合律；非线性效用要对其真实混合分布计算 |

文字 token、音频波形、图像像素和视频帧不能凭一个 `sum a_m y_m` 获得共同输出。可以组合的是已定义的 latent 更新、资源计划、候选轨迹或解码决策。跨模态共享语义应由公共条件、联合状态和一致性评价建立。[3,4]

经典逆协方差比例公式依赖特定状态、效用和机会集。实际全模态问题还包含状态依赖、预算、相关失败、停止和不可逆的已提交输出；一般需要动态控制。本轮 HIA 二次微核只对由合格模型给出的局部 Hamiltonian 系数适用，不能把任意四个模态分数当成这些系数。

## 4. HJB、停止与 Hepta 的 reset

在充分 Markov 状态、紧的可行控制、适定 BSDE、比较原理和相应正则性成立时，光滑候选值函数满足
\[
\partial_tV+\sup_{a\in\mathcal A(t,s)}\left\{
b\cdot\nabla V+\tfrac12\operatorname{tr}(\Sigma\Sigma^\top D^2V)
+f_\chi(t,s,a,V,\Sigma^\top\nabla V)\right\}=0.
\]
这是明确子模型的条件性动态规划方程。[2] 对一般向量 NDU、非比较型 driver、非充分状态或没有正则性的网络，不能直接宣布同一验证定理成立。二次 driver 也需要它自己的有界性/可积性等条件。

`Sigma Sigma^T` 应使用完整增广状态协方差。共享生成原因、同一随机数或共同错误会带来跨模态 Hessian 项，分别对四路求值后相加通常会丢失这些项。

若允许合法停止，在继续区间和停止区间之间增加
\[
\max\{G_{\rm emit}(t,s)-V(t,s),\ \partial_tV+\sup_a\mathcal H^aV\}=0.
\]
只有已保留必需输出的 decoder 资源、且满足相应交付条件时才能 Emit；停止收益与最终 decoder/outcome 的定义必须一致。decoder 仍随机时，`G_emit` 是该合同下解码后效用的条件估值，不能把尚未观察的终端标签泄漏为运行时输入。评估器的预测不能充当输出实际交付。

First-passage/reset 需要进入动态模型：确定边界重置在固定 entropic profile 下可使用 `V(s^-)=r_reset+V(R(s^-))`；一般 NDU 则使用已声明的事件聚合器。有限强度、未补偿的跳跃模型在生成元中增加 `sum lambda_k[V(R_k(s))-V(s)]`，同时处理 BSDE 的跳跃 integrand。只在普通扩散公式后面标注 reset 并不足够。

高维场景的可实现路线是近似价值函数、有限动作表、策略迭代或滚动控制；网格、采样、critic、模型和优化误差分别记录。MPC-Flow 的 ICML 2026 工作为 flow 推理时滚动控制提供了正式相关基础，但其结果不能直接转移成 Hepta 的全局最优保证。[5]

## 5. 训练第一阶段：建立可用的联合生成动力学

训练参数可分成 encoder `phi`、Hepta 动力学 `theta`、decoder `psi`、外部效用模型 `chi`、critic `omega` 和控制策略 `beta`。各组的任务与数据来源必须明确。

第一阶段先学输入条件到输出分布的基本能力。文字可使用 next-token 或合格离散生成目标，媒体可使用 flow matching/diffusion 目标，同时加入有依据的跨模态对齐与联合监督；一个示意损失为
\[
\mathcal L_{\rm base}=\lambda_T\mathcal L_{\rm text}
+\sum_{m\in\rm media}\lambda_m\mathcal L_{\rm flow/diffusion}^{m}
+\lambda_C\mathcal L_{\rm joint}.
\]
每个目标按实际生成参数化选择，不能把不同公式形式上相加就视为实现。Flow Matching 提供条件概率路径的向量场学习方法；Transfusion 在同一模型中结合文字和图像的不同训练目标；OmniFlow 给出相关的 any-to-any flow 路线。[3,4,6]

输入缺失 mask 与输出需求 mask 要分开训练和检验。模态缺失应进入条件分布，不能用补零伪装已观察数据。评估包括单模态质量、联合一致性、缺模态条件生成、多样性和完整交付。

这一阶段建立可用的生成先验和 decoder。只有控制器而没有合格的条件生成分布，无法通过优化几个 utility 数字获得全模态基础能力。

## 6. 训练第二阶段：冻结生成器，学习联合 critic 和控制

先固定一版 `Theta=(phi,theta,psi)` 及外部任务评价合同；若需拟合效用参数 `chi`，先用独立偏好/结果数据拟合和校准，再锁定本轮所用版本及 profile 风险系数。随后收集真实联合记录
\[
(S,a,R,S',\mathrm{duration},\mathrm{resources},\mathrm{required\ outputs},\mathrm{model\ identity}).
\]
`R` 是该节点约定的净即时 outcome；完整 episode 的终端质量不能重复当作每一步 reward 再叠 continuation。状态特征只使用动作前可见信息，未来输出可以作标签，不能泄漏进推理输入。

世界模型保留 `(R,S')` 的联合律，critic 估计对应 continuation，策略在完整合法动作集合上改进。固定正 `eta` 的原生子问题是
\[
Q(s,a)=-\eta^{-1}\log\sum_i p_i
\exp\{-\eta[R_i+V_\omega(S'_i)]\}.
\]
联合配对、稀有共同失败和目标版本都影响这个值。采样数据按 episode 和真实时间拆分，critic 用冻结或 cross-fit 版本，独立测试样本不回用于选模型或调阈值。先与 validation-selected 固定 schedule、uniform、risk-neutral 和相同预算的强控制基线比较。

本轮接线包括两种入口。`JointPortfolioValuatorV1::choose` 对全部合法 refinement 调用 `evaluate_joint_action_table_controlled_v1`，结合显式 `PortfolioEmitValueV1` 后只执行一次 owner `choose`；该外部 Emit 声明绑定 snapshot、context、contract 与完整 target，但绑定本身不能证明其 CE 数值正确。新增 `choose_joint_emit` 用同一个冻结模型和 target 估计全部合法动作，包括随机解码 Emit；专用终端 continuation 必须为零，所有 Emit atoms 必须到该终端。其完整合同与均值替代导致 stop 翻转的负例见 [Emit 合同](EMIT_CONTRACT_ZH.md)。任何合法动作缺支持或缺 continuation 都在 owner 变更前失败。

`joint_portfolio_state_id_v1` 当前绑定 latent、剩余预算、refinement 次数、objective、PolicyV1 及完整 committed plan，以及 `generation_context`。后者声明生成器/encoder 版本与快照外的条件、cache、belief、噪声状态。session ID/version 留给执行快照核对；数据模型状态可以跨同义 session 复用。名字或摘要本身不证明 context 充分，exact-state 表也不自动泛化到未见 latent。

模态映射使用 `joint_portfolio_refine_id_v1` 的名字，避免把 E64 的 text/image/audio/video 顺序误接成 MP1 的 text/audio/image/video。真正 refinement 后仍须 `confirm_refinement` 回填实际 latent；decoder 完成后须 `confirm_emission`，预测后继不能代替执行确认。

## 7. 训练第三阶段：由全局 NDU 更新整个模型

在第二阶段有效且误差可测后，才对 encoder、Hepta 动力学、decoder 与策略进行候选参数联合更新。选定的优化量是同一固定任务定义下的 `U0`；基本生成监督与校准损失继续约束输出分布，防止仅对内部评价器过拟合。

若输入 context 在动作前可见，但训练目标定义在 context 揭示前，固定 entropic profile 的 root 目标为
\[
J_\rho(\Theta,\beta)=-\eta^{-1}\log
\mathbb E_{C\sim\rho}\exp\{-\eta V^{\Theta,\beta}(C)\}.
\]
它与条件 CE 的算术平均不同。共享参数或跨 context 资源约束下，两者的训练取舍通常也不同。数据分布 `rho`、目标版本和聚合层级必须写入训练协议。

对固定正 `eta`、固定有限原子索引、正可微质量的联合律，令
\[
\mathcal C(\Theta)=-\eta^{-1}\log\sum_i p_i(\Theta)e^{-\eta X_i(\Theta)},
\quad w_i=\frac{p_i e^{-\eta X_i}}{\sum_jp_j e^{-\eta X_j}},
\]
则完整导数为
\[
\partial_\Theta\mathcal C
=\sum_iw_i\partial_\Theta X_i
-\eta^{-1}\sum_iw_i\partial_\Theta\log p_i.
\]
这是仓库既有梯度推导的复用。第二项在动力学、离散动作概率或终止分布变化时不能随意省略；仅有 frozen-law continuation 梯度不足以训练整个生成器。若还训练 `eta`，需要另外推导其导数；上述公式明确固定 `eta`。

若改用 `X=T_Theta(epsilon)`、且基底 `epsilon` 的分布与参数无关，可在适当可微与可积条件下使用重参数化路径导数；该坐标下概率项为零。不能对同一个已重参数化分布再加一遍原输出密度的 score 项而重复计数。混合离散/连续模型可同时使用各自对应的 score 与路径项，但必须明确每项来自哪一个随机坐标。

本轮[完整梯度核验](TRAINING_GRADIENT_ZH.md)给出了遗漏概率项导致更新方向反转的闭式例子，并在九参数有限生成器上完成144坐标数值核验及8个初值的完整消融。完整梯度提高固定CE，同时原始质量下降；因此需要的质量底线应写入约束并单独验收。该有限例检验求导实现，不代表自然多模态模型训练已经完成。

离散 token、动作、停止、first-passage 和 reset 还需适用的 likelihood-ratio、事件敏感度、合格松弛或其他估计器，并报告偏差与方差。通用反向传播、BSDE 的 `Z` 或一个小 Bellman residual 都不自动提供这些导数。连续时间生成模型的控制微调已有正式相关方法可作为对照。[7,8]

`J` 和外部评价标准在 actor/生成器优化期间固定。若允许 utility 估计器通过任意平移、缩放或改写成功定义来最大化自身输出，目标会失去任务含义。效用模型应拟合独立观察，不参加这种自我增分；学习 preference 也受相同固定任务约束。

数值尺度变化需成套处理：reward 和 continuation 同除以 `S>0` 时，`eta` 同乘 `S`，最后将值恢复尺度。变长轨迹不能随意给每步加一个常数。训练更新先作用于候选参数；一次推理的选定参数身份保持冻结，下一版经过独立评价后再使用。

## 8. 真实成本、输出 reserve 与 HIA

物理资源是硬约束，效用中的软成本是已登记的偏好代价；同一 MAC 或时间费用不能在两处重复当作软惩罚。资源状态可包含剩余 wall time、能耗和 MAC 预算，峰值显存是容量约束，不能简单当作每步可累加的消耗。

完整计费包括 encoder、critic/候选搜索、模型采样、通信、实际 refinement、所有必需 decoder、失败重试和训练/部署开销。refinement 前必须留出完成必需输出的资源。MAC、估值器结构 work unit 和 wall time 是三种量，需要真实设备测量建立对应。

估值采样本身也会消耗资源。当前原生代码直接遍历已拟合的有限 count-law atoms；反复重采同一张表不会增加关于真实生成器的独立信息。本轮 anytime 方法适用于满足其冻结条件的新样本情形。若这些样本需要实际生成或外部观察，采样动作与费用也必须进入资源状态。已有 [`information_action.rs`](../../codex-rs/hepta-ndu/src/information_action.rs) 可复用单注册效用轴的声明费用与预付检查，但其 backup 是精确 Q64 原始权重线性和，不是本轮 entropic backup，也不提供真实价格或总体误差校准。未知费用不能按零处理。

当前 MP1 的 351232 总 MAC、3584 初始化、330240 decoder reserve、每次 8704 refinement 和最多两次 refinement 属于固定研究 profile；不能直接宣称这些数值是自然大模型的实测成本。普通运行时接通与设备延迟属于另一个验收层。

**HIA 有用，落点是可测、可验证的生成控制与数值内核。** 本轮 [HIA 微核](hia/README.md) 对两个兼容过程的局部相关二次 Hamiltonian，按 17 点网格执行精确整数选择；风险与协方差资格、整数范围、并列规则和有限网格误差都有明确合同。全局神经模型提供的系数是否正确仍要独立验证。

新增[HJB系数桥接](hia/COEFFICIENT_BRIDGE_ZH.md)从明确critic、漂移和共享Brownian矩阵推得有效曲率 `Gamma_mn=tr(B_m^T(eta*gradV*gradV^T-HessV)B_n)`。102组合法输入的实际HIA调用与直接HJB枚举一致；该有效曲率已经包含风险参数和critic曲率，不能再重复乘风险系数。

实际发现的 direct Linux x86-64 profile 以整数/布尔标量为主，微核由 `hia-direct` 发出机器码。该合同没有浮点 tensor/GPU 或完整 autodiff；仓内软件浮点内核的存在不会改变这个已观察的 native opcode 边界。基础模型训练目前应使用已可运行的 tensor 后端和优先可用的 HeptaRuntime Colab/Kaggle 资源；HIA 扩展按具体算子与设备资格逐步接入。

## 9. 已有基础、本轮增量与下一步验收

既有一般模型、Merton 区分、HJB、联合律和梯度参见 [原理论](../../experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md)，固定分阶段样本结论参见 [原有限时域附录](../../experiments/multimodal_output_portfolio/native_joint_20261223/FINITE_HORIZON_SPLIT_ZH.md)。

本轮真正新增：原生联合估值到 MP1 owner 的接线、完整政策/context 状态编码，以及必完成 decoder profile 的同表联合 Emit；[随时有效区间、预算停止和防饥饿独立 holdout](ANYTIME_ENTROPIC_ZH.md)；实际 HIA 局部有限网格微核。它们分别推进执行、统计决策和原生数值能力，范围不能互相替代。

下一项模型验收应在一版实际冻结的联合生成器上，采集真实 `(state,action,outcome,successor)`，将完整估值—实际 refinement—后继回填—decoder 交付贯通，再做等总资源、预先固定数据拆分的质量对照。只有在这一步有效后，才把第三阶段的全模型 NDU 更新视为可检验的训练改进。

一般连续状态 HJB 求解、未知状态泛化、完整自然四模态生成、端到端全参数效用梯度以及全局神经网络最优性仍是不同问题。当前有限表、统计区间和微核结果给出了可继续建设的实现基础，没有把这些尚待验证的能力提前计为完成。

## 10. 已核验原始资料

[1] Merton (1971), *Optimum Consumption and Portfolio Rules in a Continuous-Time Model*, Journal of Economic Theory. <https://www.sfu.ca/~kkasa/Merton_71.pdf>。

[2] Duffie and Epstein (1992), *Stochastic Differential Utility*, Econometrica. <https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf>。

[3] Zhou et al. (2025), *Transfusion: Predict the Next Token and Diffuse Images with One Multi-Modal Model*, ICLR. <https://proceedings.iclr.cc/paper_files/paper/2025/hash/12678c3948153f4bc391f51e2082bd6e-Abstract-Conference.html>。

[4] Li et al. (2025), *OmniFlow: Any-to-Any Generation with Multi-Modal Rectified Flows*, CVPR. <https://openaccess.thecvf.com/content/CVPR2025/papers/Li_OmniFlow_Any-to-Any_Generation_with_Multi-Modal_Rectified_Flows_CVPR_2025_paper.pdf>。

[5] Webber et al. (2026), *Solving Inverse Problems with Flow-based Models via Model Predictive Control*, ICML. <https://proceedings.mlr.press/v306/webber26a.html>。

[6] Lipman et al. (2023), *Flow Matching for Generative Modeling*, ICLR. <https://openreview.net/pdf?id=PqvMRDCJT9t>。

[7] Han, Razaviyayn and Xu (2025), *Stochastic Control for Fine-tuning Diffusion Models: Optimality, Regularity, and Convergence*, ICML. <https://proceedings.mlr.press/v267/han25g.html>。

[8] Domingo i Enrich et al. (2025), *Adjoint Matching: Fine-tuning Flow and Diffusion Generative Models with Memoryless Stochastic Optimal Control*, ICLR. <https://proceedings.iclr.cc/paper_files/paper/2025/hash/852f50969a9e523ec41d26f2f68bd456-Abstract-Conference.html>。
