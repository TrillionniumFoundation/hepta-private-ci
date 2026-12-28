# 用全局 NDU 控制全模态生成：模型、训练与实现路线

日期：2026-12-27。本文接续已审主干 `a09f6a410113eea200c5d4651d1c61d8dc7e0fea` 和输出控制研究快照 `c689b229bcaaa1da160b5259ce99f72bb97ffad6`；仓库与论文来源见文末。

## 1. 对原始设想的判断

**可行的数学对象是：encoder 建立条件初态，Hepta Neuron/Cell 承载联合生成动力学，控制器按真实后继状态调整生成资源和输出进程，以整个 episode 的 NDU 为目标。** 训练同时改进生成器与控制器，推理时执行固定模型下的反馈控制。Merton 的价值在于状态、资源、递归价值与反馈最优化的组织方式。

最终输出是文字、声音、图像、视频的一个联合随机对象。它们不必共享同一种 decoder，也不要求把原始成品线性相加。所有必需输出及其语义一致性进入同一个任务目标；portfolio 控制生成过程中的合法选择。[R1,R2]

已有 Flow Matching、UniDiffuser、OmniFlow 分别提供连续生成轨迹、多模态联合分布和多流联合生成的技术基础；MPC-Flow 提供推理时控制生成轨迹的近期实例。这些已有工作支持路线可构造；Hepta 的实际贡献需要由自身的控制结构、训练方法及等成本实验建立。[P3–P6]

## 2. Encoder 初值与完整生成状态

令输入为 `x={x_m}`，其中 `m` 属于文字、声音、图像、视频，附带观察 mask、时间戳、任务目标 `J` 和必需输出 mask。先定义

\[
c=E_\phi(x,\mathrm{mask},\mathrm{timestamps},J),\qquad
S_0=I_\iota(c,\xi,B_0,J),\quad \xi\sim p_0.
\]

`c` 是条件表示，`xi` 提供生成随机性；它们共同决定初始 Hepta 状态和各输出 latent。输入条件也可通过固定 memory/cross-attention 保留。只有确定性初值和确定性动力学时，给定输入的输出也确定，不能据此得到条件输出分布。生成方向的“forward”是从初始随机状态推进到输出，并不等同于扩散训练的加噪方向。[R2,P3]

推荐状态为

\[
S_t=(c,z_t^{1:4},H_t,P_t,\tau_t^{1:4},L_t,C_t,B_t,\mathcal B_t,J,\mathrm{model\_id}).
\]

| 坐标 | 作用 |
|---|---|
| `z^{1:4}` | 各模态当前潜状态；共同条件和交互算子保留跨模态关系 |
| `H,P` | Hepta 神经/细胞记忆及原 NDU 偏好状态；生成状态与偏好状态保持各自含义 |
| `tau^{1:4}` | 每个模态的生成进度；允许异步推进 |
| `L` | 已发布文字前缀、音频片段或视频帧，以及尚未完成的输出义务 |
| `C` | 实际 cache、已加载专家和执行状态；这些状态会改变成本和后继律 |
| `B` | 剩余计算资源、期限及必要的资源账；峰值内存另按实际占用状态约束 |
| `mathcal B` | 必要的条件信息态：普通 posterior，或隐藏累计收益下的风险 belief |
| `J,model_id` | 本轮冻结的任务语义、评价口径与模型版本 |

生成进度、媒体内容时间、机器 wall time、参数训练迭代是不同的钟。一个音频采样步和一个视频细化步没有天然相同的成本；已发布片段也不能被后续优化当成可随意撤回的 latent。

最终输出为 `y_m=D_psi_m(z_T^m,L_T,c)`，联合终值 `G_J(y_1,...,y_4,c)` 同时评价各模态质量、语义一致性和交付完整性。只训练类别读出或只编码四模态输入，不会自动得到四种输出 decoder。

状态充分性须针对未来核、任务评价和可行集合成立。特别地，隐藏累计收益与当前隐状态相关时，仅保留普通 posterior 会丢失全局风险控制信息；其精确条件、反例和已执行验证见 [风险信息态](RISK_BELIEF_ZH.md)。若历史收益完全可见，普通 belief 可以继续使用。[P7]

## 3. 三种 portfolio 必须采用各自的执行语义

| 控制含义 | 实际更新 | 风险结构与适用范围 |
|---|---|---|
| 兼容 latent／增量的物理混合 | `dz=(b0+sum u_i b_i)dt+(sigma0+sum u_i S_i)dW` | 噪声真实同时混合时，协方差含 `u_i u_j` 交叉项；混合后分布须由实际模型验证 |
| 随机选择动作或整条策略 | `A~Categorical(w)`，只执行选中动作 | 结果律是概率混合；均值、指数矩按概率求和，不能套同时持有资产的方差公式 |
| 计算时间份额 | `d tau_m=a_m dt` | 独立模态扩散在公共钟下是 `dz_m=a_m b_m dt+sqrt(a_m) sigma_m dW_m`，生成元通常对份额线性 |

最后一行依赖所声明的时间变换和独立驱动。共享噪声、排队、并行硬件及缓存竞争需要重新写联合动力学和费用；把噪声误写成 `a_m sigma_m` 会把风险从线性误改成二次。[R2]

有限冻结候选的随机组合有一个可精确求解的子问题：若候选 k 的 root 指数矩和期望成本为 `M_k,Cbar_k`，在 episode 开始前按与输入独立的权重抽取候选，则

\[
\min_{w\ge0}\sum_k w_kM_k,
\quad\sum_k w_k=1,\quad\sum_k w_k\bar C_k\le B.
\]

这是有限 LP；可行时，一个期望预算约束下存在支撑不超过两个候选的最优解。组合的是完整策略的概率律，不是 CE 算术平均或输出像素。该期望成本约束允许单条路径超过 `B`，必须与逐路径硬上限分别处理。仓内已有该子问题及原始—对偶核验，不把它重新计作本轮新增。[R5]

## 4. 一般 NDU 与可执行的 entropic 特例

在充分 Markov 状态、标量效用、适当 Brownian 表示下，固定参数的受控模型为

\[
dS_t=b_\theta(t,S_t,a_t)dt+\sigma_\theta(t,S_t,a_t)dW_t,
\quad dU_t=-f_\rho(t,S_t,a_t,U_t,Z_t)dt+Z_t^\top dW_t,
\quad U_T=G_J(y_{1:4},c).
\]

目标是 `V(t,s)=sup_{admissible pi} U_t`。portfolio 是待优化的控制，NDU 是目标；先把“已最优 portfolio”作为约束再定义最优 NDU，会循环定义问题。合法控制还须满足非预见性、资源与交付要求。[R1,R2,P1]

在解适定、比较原理、动态规划、光滑性和可实现反馈都成立时，候选 HJB 是

\[
V_t+\sup_{a\in\mathcal A(t,s)}
\{b\cdot\nabla V+\tfrac12\operatorname{tr}(\sigma\sigma^\top D^2V)
+f_\rho(t,s,a,V,\sigma^\top\nabla V)\}=0.
\]

原 NDU 规范的偏好驱动与效用驱动逻辑上不同。合并为上述共同 `W` 需要明确联合协方差与 martingale representation；不满足时需要适当的正交 martingale 或其他模型。原规范的 `Z Sigma=Bcross` 回归约定也必须保留，`Z` 是噪声敏感度，不是模型参数梯度。任意神经网络 driver 不自动拥有存在唯一性或比较原理。[R1]

第一阶段可使用固定 `eta>0`、有界数据的 entropic profile：

\[
f(t,s,a,u,z)=r(t,s,a)-\tfrac\eta2\|z\|^2,
\quad U_t^\pi=-\eta^{-1}\log\mathbb E_t^\pi
 e^{-\eta[\int_t^T r_sds+G_J]}.
\]

其 HJB 增加 `-eta ||sigma^T grad V||^2/2` 风险项。有限联合核则直接使用 `CE_eta(R+V(next))` 递推，保留即时收益与后继的配对。固定同一个 eta 时，这与完整路径总收益的 entropic 目标一致；一般 NDU driver、折扣或动态风险参数须重新推导，不能隐式替换。[R2]

初始输入与初始化噪声的联合分布也属于目标。若初始状态对控制器可见，则

\[
J_{\rm root}=-\eta^{-1}\log\mathbb E_{c,\xi}
\exp[-\eta V(0,I_\iota(c,\xi,B_0,J))].
\]

它通常不等于初始状态价值的算术平均。共享参数训练和跨输入资源分配尤其依赖这个区别；若初态部分不可见，则先构造相应信息态再优化。[R2,R3]

## 5. Merton 式局部 QP：完整交叉项和成立条件

以下是一个明确的局部结构，适用于兼容增量的真实物理混合。选定可相加的标量进展 `q`、环境状态 `e`、预算 `B`，令控制 `u` 满足

\[
dq=(b_0+u^\top\mu)dt+u^\top\Sigma dW,\quad
de=b_e dt+\Gamma dW,\quad
dB=-(c_0+k^\top u)dt,
\quad r=r_0+\ell^\top u-\tfrac12u^\top R u.
\]

这里的 `q` 需要独立定义，例如注册的共同进展变量；四种原始输出本身没有这种线性加法。`Sigma` 和 `Gamma` 使用同一噪声坐标，因此共同扰动产生价值函数的交叉项。

将第 4 节 entropic HJB 按 `u` 展开，置

\[
C=\Sigma\Sigma^\top,\qquad
\kappa=\eta V_q^2-V_{qq},\qquad M=\kappa C+R,
\]
\[
h=V_q\mu+\Sigma\Gamma^\top
(\nabla_eV_q-\eta V_q\nabla_eV)+\ell-V_Bk.
\]

控制相关 Hamiltonian 正好为 `h^T u-u^T M u/2`。交叉 hedging 同时含普通扩散 Hessian 项和 entropic 风险项；`-V_B k` 是消耗剩余预算的机会成本。只保留一个“预期收益减风险”分数会漏掉这些项。

若 `M` 正定、控制集合非空闭凸，就得到严格凹 QP。充分条件之一是 `kappa>0`、`C` 正定、`R` 半正定。无约束解为 `M^{-1}h`；有 simplex、上限或线性资源约束时，解为其在 `M` 度量下的可行投影。数值实现应解线性系统，检查条件数与约束残差。离散专家选择或整数生成步数需要相应离散优化。

经典逆协方差权重只是更特殊的情形：例如无环境、无额外成本项、恒定机会集、线性终值的 entropic 模型有 `V_q=1,V_qq=0`，于是 `u*=C^{-1}mu/eta`。Merton 的常机会集和相应效用结构同样需要专门假设。[P2]

这没有把 HJB 变成免费已知公式：真实 `V` 的一阶、二阶及交叉导数仍须求解或可靠估计。换成估计 critic 后所得是近似反馈；`M` 非正定时也不能继续称其为已验证的凹 QP。

## 6. 停止、解码与真实执行成本

停止是控制动作。只有所有必需输出及交付约束满足时，`STOP` 才合法。令 `G_emit` 是已扣除末端解码与交付费用的终值；可停止区域内的连续模型满足障碍问题

\[
\max\{G_{\rm emit}-V,\quad
V_t+\sup_a(\mathcal L^aV+f(t,s,a,V,\sigma^{a\top}\nabla V))\}=0.
\]

离散实现将 `STOP` 转为吸收后继，终值计一次。HCSN 首次越界／reset、已发布前缀和 cache 更新必须进入转移；有跳跃时使用跳跃生成元和相应递归效用，不能直接沿用纯 Brownian HJB。[R1,R2]

执行循环是：读取实际状态与资源账 → 计算合法动作和 continuation → 执行选中动作 → 收集真实反馈、成本与后继 → 更新状态 → 再控制。只在离线计划中写出后继，然后把执行失败或不同后继忽略，不构成该反馈闭环。

预算必须包括 encoder、控制器、critic／评价器、生成器、decoder、cache、重试及必要的传输成本，且保证未来必需步骤仍可执行。期望成本、逐路径预算、期限和峰值内存各有不同的约束。上述费用可同时影响预算与质量目标，但进入效用的同一项不可重复扣减。[R1,R2]

## 7. 联合训练：完整参数梯度与实际生成能力

将生成器与 actor 的参数记为 `Theta=(phi,iota,theta,psi,omega)`，分别对应 encoder、初始化、Hepta 动力学、decoder 和控制 actor；外部任务语义 `J` 固定。若 critic 或可学习控制求解器参与实际动作计算，其参数与依赖也计入 `Theta`。以一条完整轨迹 `zeta` 表示连续噪声、离散选择及输出，令

\[
M(\Theta)=\mathbb E_{p_\Theta}[e^{-\eta R_\Theta(\zeta)}],
\quad J(\Theta)=-\eta^{-1}\log M(\Theta),
\quad \widetilde p_\Theta=p_\Theta e^{-\eta R_\Theta}/M(\Theta).
\]

在共同支持、可微且允许交换微分与积分的条件下，固定轨迹坐标有

\[
\nabla_\Theta J=
\mathbb E_{\widetilde p_\Theta}
[\nabla_\Theta R_\Theta-\eta^{-1}\nabla_\Theta\log p_\Theta].
\]

这个表达式同时保留结果对参数的变化和轨迹概率律对参数的变化。若连续部分写成参数无关噪声的可微重参数化，则用其完整 pathwise 梯度；离散 token、专家或停止分支用精确求和或 score-function 估计。必须明确选择同一计算图上的表示，避免把同一依赖的 pathwise 和 likelihood 项重复计算。[R3]

冻结某动作的实测成本使其路径内导数为零，并不使其期望成本梯度为零：动作概率还会随参数改变。硬 mask、支持集变化、首次越界与 reset 也需要明确的分段或事件求导条件，不能对离散决策假造普通导数。

训练至少有三种职责：生成器学习真实联合输出分布；critic 学习指定任务下的 continuation；actor 根据实际状态选择合法动作。critic 不能通过修改自己的评价规则把失败解释成成功，参数更新也不能悄悄改变本轮不可变任务契约。[R1]

因此应以 likelihood／flow matching 等适当的生成监督建立 decoder 能力，再加入联合一致性、外部质量校准和 NDU 控制目标。只最大化一个可被模型自行重定义的内部效用，不足以产生文字、声音、图片和视频的可验证生成能力。[P3–P5]

仓内研究快照已经覆盖有限完整分支的参数梯度、成本概率项，以及有界指数矩的 Armijo 改善验证；它们是本路线的已有基础。固定样本上的改善不等于总体分布改善，minibatch `-log` 估计也通常有偏。reverse-mode 自动微分仍属于反向传播；若目标要求免 BP，需要另给学习规则与有效性证据。[R3,R4]

## 8. 可编程的 positive continuation-vector controller

对 [风险信息态文档](RISK_BELIEF_ZH.md) 的有限已知核、有限动作／观测／时域模型，假定可行集合只依已声明可见状态和预算、与 `alpha` 数值无关。每棵完整合法策略树产生一个正向量 `v`，其分量是从各隐状态开始的条件指数矩。精确 moment 价值为

\[
W_t(\alpha,b)=\min_{v\in\mathcal V_t(b)}\alpha^\top v,
\quad v_H(i)=e^{-\eta g(i)},
\quad v_t=\sum_o (K_{t,o}^{a})^\top v_{t+1,o}.
\]

因此可以将控制器做成一组有版本的正 continuation 向量、预算索引和动作／观测指针：在线执行是风险信息态更新、正点积和合法候选取最小。逐分量被另一向量支配的候选可以安全剪枝。`W` 是正齐次、分段线性凹函数；在概率 simplex 上，`-log W/eta` 是凸函数。[P7]

这来自已有有限部分可观测风险控制结构，不宣称是新原理。精确向量集可指数增长；压缩向量、量化核、近似 belief 或截断时域均需要各自误差分析。它提供可编程且可验证的控制层，不会直接给出全模态生成器的解析最优权重。

HIA 的适合切入点包括受限正矩阵乘、定点计费、合法性 guard 和有限控制器执行。必须区分语言语义、算术范围、lowering／机器码一致性、实测执行和真实模型效益；一个正确的 dot-product 微核不等于完整过滤器或生成系统已验证。

## 9. 三阶段实现路线

| 阶段 | 实际工作 | 进入下一阶段的证据 |
|---|---|---|
| A：冻结生成器的反馈控制 | 接入确实能输出所需模态的已有生成器；记录真实 latent、反馈、联合核、decoder 与费用；实现合法动作、有限 continuation 与 STOP | 真实生成任务上与固定调度、greedy、无风险策略比较；等质量／等预算；独立审计所有后继、完整输出和路径预算 |
| B：小型联合训练 | 先在可枚举小模型核对全参数梯度，再更新 encoder、Hepta refiner／adapter、decoder 和 actor；使用固定外部任务评价与独立数据 | 分别报告生成质量、跨模态一致性、尾部失败、全部训练和推理成本；消融信息态、控制、动力学和学习规则 |
| C：全模态与长时流式扩展 | 增加真实四模态联合数据、异步时钟、已发布前缀、reset、cache 和长时预算；按测得瓶颈逐步迁移 HIA 热点 | 长任务和分布变化下的交付质量、可靠性、成本及迁移等价性；声明适用域和剩余误差 |

Hepta Cell 可以承载状态与联合动力学，HCSN 可以提供具有明确 reset 语义的事件机制，HIA 可以实现受限计算和控制算子。语言无法代替真实输出 decoder、数据、评价协议或优化证据；优先编译已被实验确认的热点，能使其价值可衡量。[R1,R2]

## 10. 什么时候可以称为“global”

| 表述 | 需要满足的内容 |
|---|---|
| 全局 episode 目标 | 对全部必需输出、整个生成路径和所有已声明费用计算同一个 NDU；局部动作分数不能替代它 |
| 有限模型全局策略最优 | 已知联合核、充分信息态、有限时域、完整合法策略集及精确 DP／穷举；本轮风险信息态实验仅在此范围内闭合 |
| 有限候选组合全局最优 | 已列出的冻结候选与声明的期望预算 LP 内有最优性证据；不外推到所有神经策略 |
| 连续控制全局最优 | 对指定连续模型给出适定性、HJB／BSDE 解、验证定理、可实现控制和边界条件；近似 critic 的局部 QP 不足以满足 |
| 神经训练参数全局最优 | 需要覆盖实际参数空间和真实目标的额外理论；现有非凸训练、下降证明或多种子实验均不等同于此 |
| 全模态大模型方案完成 | 真实四种输出、联合任务与质量、全链预算、训练／推理实证和部署能力均达标；有限控制证明不自动闭合这一项 |

当前可负责任推进的是：先把一个清楚定义的完整生成任务变成可测、可执行的反馈系统，再逐步扩大生成器能力与控制范围；每一步同时标明已证明的模型内结论和实际实验支持的结论。

## 来源：仓库快照与原始论文

- [R1：主干 NDU FBSDE 规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/docs/learning/NDU_FBSDE_SPEC.md)：任务、时钟、偏好／效用驱动、Z 的含义和成本契约。
- [R2：主干联合输出控制理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md)：已有 joint-entropic 与有限控制范围。
- [R3：完整联合训练审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c689b229bcaaa1da160b5259ce99f72bb97ffad6/experiments/multimodal_output_portfolio/joint_training_20261227/JOINT_REVIEW_ZH.md)：完整分支、全参数与成本概率项。
- [R4：有界指数矩单调训练](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c689b229bcaaa1da160b5259ce99f72bb97ffad6/experiments/multimodal_output_portfolio/monotone_joint_20261227/METHOD_ZH.md)：已实现的有限训练改进及其适用范围。
- [R5：期望计算预算 portfolio](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c689b229bcaaa1da160b5259ce99f72bb97ffad6/experiments/multimodal_output_portfolio/expected_compute_portfolio_20261227/THEORY_ZH.md)：冻结策略概率混合与 LP。
- [P1：Duffie & Epstein, Stochastic Differential Utility, 1992](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)：递归随机效用及连续时间控制。
- [P2：Merton, Optimum Consumption and Portfolio Rules in a Continuous-Time Model, 1971](https://www.sfu.ca/~kkasa/Merton_71.pdf)：连续时间投资组合与机会集条件。
- [P3：Lipman 等, Flow Matching for Generative Modeling, ICLR 2023](https://openreview.net/pdf?id=PqvMRDCJT9t)：可训练连续生成流；并非最优 portfolio 证明。
- [P4：Bao 等, One Transformer Fits All Distributions in Multi-Modal Diffusion, ICML 2023](https://proceedings.mlr.press/v202/bao23a.html)：UniDiffuser 的联合／条件图文分布。
- [P5：Li 等, OmniFlow: Any-to-Any Generation with Multi-Modal Rectified Flows, CVPR 2025](https://openaccess.thecvf.com/content/CVPR2025/papers/Li_OmniFlow_Any-to-Any_Generation_with_Multi-Modal_Rectified_Flows_CVPR_2025_paper.pdf)：文字、图像、音频的多流联合建模；不据此宣称视频已经闭合。
- [P6：Webber 等, Solving Inverse Problems with Flow-based Models via Model Predictive Control, ICML 2026](https://proceedings.mlr.press/v306/webber26a.html)：图像逆问题的推理时 flow 控制，不是全模态大模型实证。
- [P7：Bäuerle & Rieder, Partially Observable Risk-Sensitive Markov Decision Processes, 2017](https://pubsonline.informs.org/doi/10.1287/moor.2016.0844)：风险敏感部分可观测控制与扩展信息态。
