# Hepta NDU 多模态计算时钟：最优分配与路径依赖

本文给出把“多模态 output portfolio”落实到生成过程的一组控制结果：控制各模态的推进时钟，保留其耦合状态与实际成本。结论是，在仿射动力学和线性资源约束下，局部最优通常表现为选择某一路继续推进；要得到 Merton 式的内部混合解，必须在真实模型中出现相应的共同噪声、曲率或非线性成本。本文为本轮完成的解析推导与实施设计，尚未执行自然四模态生成实验；GitHub 限流期间保存为待推送稿。

# 1. 与仓库现有工作的关系

固定主分支快照为 66837aac10f5fd6a76637a49de41470673195461。其 joint_entropic.rs 已有固定正 eta 的经验联合 outcome/successor 估值，输出的 tilted_weights 是 counts、reward 和 eta 固定时的 continuation 灵敏度。它没有生成时钟、STOP owner 或全模型梯度。四模态 MP1 已有 Emit 与四种 Refine 的状态机，因此最小接法应在既有 owner 上提供真实候选值，而不是复制另一套预算逻辑。来源：[联合估值源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/66837aac10f5fd6a76637a49de41470673195461/codex-rs/hepta-bellman-operator/src/joint_entropic.rs)、[已有接线边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/66837aac10f5fd6a76637a49de41470673195461/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md)。

OmniFlow 的多模态 rectified flow 已采用分模态的噪声时间与联合特征交互，覆盖文字、图像和声音。下面把可控生成路径作为 Hepta 的设计选择；视频分支和 NDU 资源控制仍需另行实现与验证，不能从该论文直接继承。来源：[CVPR 2025 原文](https://openaccess.thecvf.com/content/CVPR2025/papers/Li_OmniFlow_Any-to-Any_Generation_with_Multi-Modal_Rectified_Flows_CVPR_2025_paper.pdf)。

# 2. 输入编码、生成状态与计算时钟

令输入为 x，缺失模态掩码为 m，用户要求的输出集合为 R。初值应写成条件初始核，而不只是一串没有角色定义的向量。xi 是生成所用的随机变量；若采用确定性生成，可以省去它，但就不能从确定性编码器本身推得完整的条件输出分布。

```math
S_0 = \mathcal E_\phi(x,m,R,\xi),\qquad
S=(z_1,\ldots,z_M,\tau_1,\ldots,\tau_M,h,p,b,\mathcal R,\nu).

```

z_i 是各输出的生成 latent；tau_i 是剩余生成时间或噪声级；h 保留 Hepta Neuron 的必要状态与已生成前缀；p 是原 NDU 所需的偏好状态；b 是剩余资源；R 保留输出要求；nu 绑定模型、目标与成本版本。session 的执行身份与可复用的建模状态身份应分开。encoder 的压缩是否足够，需要比较被压到同一状态的历史在合法动作、联合后继、成本与终端目标上是否一致。

在一个明确的参考 profile 中，tau_i 从 1 降到 0，参考生成路径满足 dz_i/dtau_i=v_i(S)。令 t 是实际控制时间，a_i(t) 是模态 i 的推进速率。以下公式把负号固定到这一个方向约定；若模型定义的是降噪速度，必须相应改名，不能再反转一次。

```math
\dot \tau_i=-a_i,\qquad
\dot z_i=-a_i v_i(S),\qquad
\dot b=-\sum_i a_i\kappa_i(S),\qquad
a_i\ge0,\quad \sum_i a_i=1.

```

这个单纯形表示单份连续计算容量的分配。允许 idle 时可改成总和不超过 1 并加入 idle 顶点；允许并行 GPU batch、共享 attention 或固定启动成本时，要重新写容量集合与成本函数。token、声学帧和视频帧也可以采用有明确原子费用的离散动作。连续时钟是设计模型，不能把它当成 MP1 已测的 MAC 费用。

# 3. 定理：仿射时钟控制的点态最优在顶点

假设在考察的内部状态，价值函数 V 可微，合法速率集合是单纯形，向量场和预算漂移按上式对 a 仿射，NDU driver 在固定状态、V 和所需导数后为 f0+sum_i a_i fi。显示式中未写出的 h、p 等坐标在此参考 profile 中保持不变，或其与 a 无关的漂移已并入 C；若 a 改变这些坐标，还必须把相应的价值方向导数加入 H_i。记与动作有关的 Hamiltonian 为 H(a)。

```math
\mathcal H(a)=C(S,V)+\sum_i a_i H_i,\qquad
H_i=-\partial_{\tau_i}V-v_i^\top\nabla_{z_i}V
-\kappa_i\partial_bV+f_i.

```

则最大值等于 C+max_i H_i；任何达到最大分数的顶点都是点态最大化解。证明：sum_i a_i H_i 是这些分数的凸组合，不超过最大分数，取对应单位向量即取等。若几个分数并列，它们之间的混合也最优。对粘性解，在光滑测试函数的局部 Hamiltonian 上同样适用这个代数结论。

该定理给出局部 Hamiltonian 的结构，不直接证明某个受限 shared actor 可以实现所有顶点选择，也不保证带最短驻留时间、切换费用或终端等式约束的原问题必有一个处处纯动作最优策略。那些限制必须进入状态与合法动作集合；从 relaxed control 回到普通控制还需相应的存在性或逼近条件。

一个精确算例是 H1=2、H2=1。平均分配得到 3/2，全部分给第一路得到 2。即使这些 H_i 来自全局递归 NDU，强制等权混合仍会损失局部目标。这个算例是代数说明，不是模型评测。

# 4. 什么时候才会产生内部 portfolio 解

真正的内部解需要 Hamiltonian 在速率上具有相应曲率或受到其他约束。例如，加入真实存在的严格凸资源成本，使目标含有 -kappa*||a||²/2。在两路、分数 (2,1)、kappa=4 的固定数学例中，令 a=(u,1-u)，可直接求导。

```math
\mathcal H(u)=2u+(1-u)-2\{u^2+(1-u)^2\}
=-1+5u-4u^2.
\qquad
u^*=5/8,\quad \mathcal H(u^*)=9/16.

```

这证明非线性成本能够导致内部解。它不证明应在人为目标里任意加入一个惩罚来制造 portfolio；成本或控制正则化必须有明确的任务含义、单位和版本。

随机项的建模也会改变答案。固定正 eta 的 entropic utility 对一个合法扩散模型的 HJB 项为下式，其中 A 是真实瞬时协方差。

```math
\frac12\operatorname{tr}(A(a)\nabla^2 V)
-\frac{\eta}{2}\nabla V^\top A(a)\nabla V.

```

第一种情况是独立计算时钟：每一路推进时间 a_i dt，对应扩散系数按 sqrt(a_i) 缩放，独立噪声给出 A(a)=sum_i a_i A_i。这两个 HJB 项对 a 仍然线性。如果其余项也仿射，单靠引入风险敏感性并不会打破上一节的顶点结论。

第二种情况是同一个物理噪声上的同时混合：sigma(a)=sum_i a_i sigma_i，于是 A(a)=sigma(a)sigma(a)^T 包含交叉二次项。只有这一机制真实存在，并且完整 Hamiltonian 在可行子空间上具有适当凹性，才有理由推导 Merton 风格的内部一阶条件。Hessian 项和生成状态依赖也参与曲率，不能只看一个估计协方差矩阵就断言问题凹。

一个完整的点态算例固定标量方向 V'=1、V''=0，两路线性分数都为 1，sigma1=1、sigma2=-1，且其余项与分配无关。共同噪声混合的 Hamiltonian 为 1−eta*(2u−1)²/2，其最优集合为 {1/2}；独立计算时钟的 Hamiltonian 为常数 1−eta/2，其最优集合为 [0,1]。两种机制使用相同的单路方差，却有不同的分配结论。这里显式固定了价值曲率；一般状态必须计算完整 Hessian 项。因此，分别记录四路输出分数的边缘统计，不能自动识别可同时抵消的物理联合噪声。

# 5. 为什么生成顺序可能比连续权重更重要

把每一路对完整增广状态的向量场写成 g_i。对足够光滑的两个场，在同一状态上先沿 i 走 h、再沿 j 走 h，与反过来的状态差为：

```math
\Phi_j^h(\Phi_i^h(S))-\Phi_i^h(\Phi_j^h(S))
=h^2\{Dg_j(S)g_i(S)-Dg_i(S)g_j(S)\}+O(h^3).

```

证明：分别对两次精确流作二阶 Taylor 展开。两个顺序的 h(g_i+g_j) 相同；单个场的自身二阶项也相同；交叉项分别是 Dg_j g_i 和 Dg_i g_j，作差即得。余项的统一 O(h³) 需要考察邻域中的足够光滑性和有界导数，不能只由一组采样差值推得。

精确例子：g1(x,y)=(1,0)，g2(x,y)=(0,x)。先第一路后第二路得到 (x+h,y+hx+h²)，反序得到 (x+h,y+hx)，差恰为 (0,h²)。若两个场分别为 (1,0) 与 (0,1)，差恒为零。由此可见，先让一个模态改变公共条件，再推进另一个模态，确实可能改变最终结果。

若在完整相关区域中这些场满足合法流交换的条件，执行成本与最终推进量也和顺序无关，还必须要求整个信息揭示 filtration、运行中的 NDU driver、递归算子、公共前缀与终端 assessment 在两个顺序下等价，才能由同终点进一步推出同效用。仅有相同 latent 终点不足以保证递归 NDU 值相同。输出终点、预算、停止、路径成本、揭示时序或运行项一旦变化，就需要重新比较完整程序。这个条件分析为“解析神经元算子正确但端到端收益不足”提供了可检验的动力学原因。

# 6. 递归目标、停止与训练梯度

总体问题应同时定义初始编码、受控生成和递归效用。以下是带停止的 Brownian 参考形式；若有离散 reset、跳变或额外噪声，还要加入匹配的跳变项与边界条件。

```math
U_t=G(O_\tau,x,\mathcal R)
+\int_t^\tau f_\psi(s,S_s,a_s,U_s,Z_s)\,ds
-\int_t^\tau Z_s\,dW_s,\qquad
O_\tau=\mathcal D_\theta(S_\tau).

```

硬资源扣费由预算 owner 执行，软效用费用只计一次。decoder 的必要 reserve 不能被 refinement 消耗。是否允许 Emit 取决于当前状态和输出要求；Emit 的终端效用需要真实来源。预测 successor 只能用于估值，真实生成完成后才允许确认状态变更。

在 main 的固定 eta 联合离散 profile 中，令 x_k=r_k+V(s'_k)，概率 p_k 与 x_k 都可以依赖训练参数 theta。固定支持、正概率和可微性条件下的全导数为：

```math
Q=-\eta^{-1}\log\sum_k p_k e^{-\eta x_k},\qquad
w_k=\frac{p_k e^{-\eta x_k}}{\sum_j p_j e^{-\eta x_j}},
\qquad
\nabla_\theta Q=\sum_k w_k\nabla_\theta x_k
-\eta^{-1}\sum_k w_k\nabla_\theta\log p_k.

```

证明只需对 log partition 求导并分别收集 x_k 和 p_k 的项。固定 eta 是这个公式的前提；若训练 eta，还需另加其导数项。当前源码的 tilted_weights 可用于第一项中冻结条件下的 continuation 灵敏度；其经验整数计数并不提供可学习联合律的 score，因而不能凭这一个向量完成 encoder、动力学、decoder 的全部训练。

对可重参数化的生成器可以沿实际随机变量求路径导数；对离散动作、停止和不可重参数化分支，需要合适的 score 或独立估计。硬 RNE、argmax 和阈值 reset 的实际输出与平滑代理不同，代理曲率不能直接证明真实部署目标改善。

本轮已推送的 Riccati profile 验证给出一个独立的警示：非线性代入梯度即使使用独立样本也可能有偏，40 项固定精确检查全部通过；另一个 57 项检查明确展示了忽略 law-changing 项会把真实负梯度误判成正梯度。这些是有限数学结果，不能把其中 F_E 的常数直接套到这里的 entropic profile。来源：[40 项实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/be68b8f944f132e192cf2c22b5c7786c1172da30/research/ndu_completion_20261219/recursive_control_20261222/approximate_actor_critic_v1/fixed_exact_f2_v1/actual_v1)、[57 项推导与结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ed231911e96160c5b5520d5540abf1ccd4cb8cc2/research/ndu_completion_20261219/recursive_control_20261222/finite_law_shift_gradient_v1)。

# 7. 可直接落实的研究顺序

第一步复用已经存在的 E64 四模态 encoder bank，把缺失模态、用户要求、各生成时间、必要历史、预算和模型版本组成明确的状态。E64 已报告 16 个上下文、64 次 encoder 前向和 16×4×768 的 bank；它还没有证明自然 decoder 质量或 NDU 增益。来源：[main 的范围记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/66837aac10f5fd6a76637a49de41470673195461/experiments/multimodal_output_portfolio/native_joint_20261223/SCOPE.json)。

第二步先测量同一模型、同一输入与同一总实际预算下的生成路径：固定最佳顺序、均匀时间分配、风险中性反馈、固定 eta 的联合反馈。记录每次预测与实际 successor 的差别，以及所有候选估值、输入编码、传输、refinement、decoder 和失败清理的耗时。共享随机变量的比较只有在生成机制允许时才能使用；不能人为拼出不存在的联合噪声。

第三步在真正耦合的状态上测量顺序交换差异，并与输出语义和一致性的变化一起报告。若收益主要来自节省一次昂贵 decoder 或识别无需 refinement 的样本，应据实归因；若耦合弱、固定终点和成本几乎不变，应先改善状态与动力学，而不是继续加大 portfolio 求解器。

第四步在冻结生成器上验证控制，再进入 adapter、Hepta 动力学和 decoder 的联合训练。每个参数版本都要重新处理其联合律与梯度假设；训练、调参和最终风险评价使用明确分离的数据与观察窗口。旧 CAL 已暴露的结果不能重新当作独立盲测。

第五步由现有 owner 执行完整动作表的预检、选择和实际确认。当前 main 的接线稿指出 E64 模态顺序为 text/image/audio/video，而 MP1 为 text/audio/image/video；必须按模态名映射。一个 latent digest 也不绑定预算、phase、refinement 次数和目标版本。来源：[INTEGRATION_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/66837aac10f5fd6a76637a49de41470673195461/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md)。

# 8. HIA 的具体角色

HIA 适合承载已经定型的数值与控制内核、明确的资源边界和可核验的执行路径。先让同一参考实现定义输入、输出、量化、舍入、溢出、工作量和失败语义，再比较 HIA 的实际吞吐与整体调用成本。不能以一个整数选择器通过，推出完整浮点 tensor、设备 kernel、自动微分和自然 decoder 均已完成。

本轮 HIA 已保留目标算术检查的成功结果，也保留了完整 artifact 路线的超时与未完成状态。carry normalization 的完整源码与静态接合已推送，新的四查询 lemma 和原 181 查询 artifact 仍待实际执行。其作用是把实现缺口变成可继续运行的工作，不是替代自然模型的质量证据。来源：[carry 实现与执行材料](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e7c26e4f22a992ffc0507d2fb14c8014c7720a23/research/ndu_completion_20261219/english384_reference_training_20261222/native_reader_v1/hia_k256_interaction_v1/checked_arithmetic_v4/carry_normalization_v1)。

# 9. 已发表理论能支持的部分

ICML 2025 的 OCE reductions 工作把相应风险目标转为增广 MDP，并在其离散 reward 等条件下给出 policy-gradient 改进与收敛结果；ICML 2023 的 ECRM 工作针对其时间一致风险类和指定参数化给出全局收敛分析。它们支持认真处理增广状态和递归风险的路线，不能替代本文生成动力学、偏好过程、共享 actor 或自然连续状态所需的前提验证。来源：[OCE](https://proceedings.mlr.press/v267/wang25bl.html)、[ECRM](https://proceedings.mlr.press/v202/yu23j.html)。

# 10. 当前执行状态

本轮研究分支最后一次成功推送为 bc11dea196d917d187cabf52c91b3cf79004bf45。其原 key Colab release 的前台执行器与完整请求已保存；源审通过，尚未派发。MiniLM 的 build 与传输已完成，原 4 次 ORT 加 1 项 Cell 集成仍待执行。新的 HIA carry 证明也待执行。当前 H host_list 返回 tunnel_client_not_seen，CaaS 环境 unavailable；随后 GitHub 返回 API rate limit exceeded，未提供 reset 时间。

连接和限流状态不改变上述数学推导的结论，但它们阻止了真实宿主实验与新增 Git 提交。本文作为未推新稿持久保存，已完成的源、完整结果和失败记录仍以各自 Git 提交为准。没有新建按小时续研任务，也没有将长作业时长当作持续研究时间。

## 独立代数复核

runtime_hia 对第 3—5 节完成了独立静态复核：单纯形顶点公式、二次成本的 5/8 与 9/16、两种噪声机制、交换子的符号及精确 h² 算例一致。复核提出的三个条件已进入正文：未写坐标的漂移、共同噪声例中的价值曲率、以及端点相同之外的信息揭示和递归 driver 一致性。本次复核没有新增模型、H、数值求解或实测质量结果。
