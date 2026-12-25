# 多模态 NDU 的物理时钟集成附录：有限动作、训练与执行合同

## 1. 可实现的落点与来源边界

本附录把已推导的物理时钟局部分配接到一个**有限步、联合载荷、真实费用**的生成控制器。首个可实现后端是带实际时长的离散跳转核；连续扩散只在明确条件下产生候选动作或 critic 结构。没有运行模型、训练、采样、新数值资格或远端作业，也没有修改既有 margin/性能原件。

固定来源见末尾 S1–S7 及 SOURCE_BINDINGS.json。S1 是已修订的 8662 B 理论；S2 明确审阅其较早的 8100 B 版本，修订关系由原 REVISION.json 给出。本次重新审阅修订后的全部边界。父代理给出的发布前缀为 50799…；本地没有该对象，本附录按实际文件 SHA 绑定，不伪称另做了一次 Git 远端回读。

S3 是 main bf415833… 上保存的源码审计，内部 typed NDU 源读取版本是 08b5ef86…，HIA 服务源是 Hepta 5d680b82…。本次直接阅读这份固定审计，没有重新读取这两个远端源码树。以下区分审计确认的现有接口与本附录提出的新适配器字段，不能把设计字段冒称已经部署的 Rust 类型。

## 2. 先固定全局目标，再选局部算法

S3 确认的 typed NDU 链路接收 ContributionSet、UtilityProfile、EvaluationPolicyV1 与可选 ScalarizationProfile，先核 immutable objective/generation/policy 身份及候选、owner 覆盖，再检查完整贡献、硬约束、风险与资源、Pareto 和可选注册标量化。缺失值不能填零；没有标量化而 Pareto 前沿含多个候选时须走慢路径。规划投影本身没有生产激活权限。[S3]

为多模态后端定义一个**新的 GenerationContract 适配对象**，至少包含下表；具体字段名和序列化待单独实现，不声称现有接口已经包含它们。

| 必须明确的内容 | 接线与拒绝条件 |
| --- | --- |
| 目标身份 | immutable objective、generation、policy、utility/risk/resource/uncertainty axis 注册身份；每轴单位、方向、归一化和 support 固定 |
| 联合交付 | 所需文字/音频/图像/视频、载荷 schema、时序同步、完成判定、终端 utility、可接受的部分交付；多个模态文件不是可任意相加的证券头寸 |
| 递归偏好 | affine/entropic/implicit 等确切聚合器、时间折扣、风险参数与 risk ceilings；研究 CVaR95 或二元支付不自动成为生产 NDU |
| 资源与价格 | 墙钟期限、设备时间/能耗/内存/费用等真实上限、单位和已注册价格；未知外部费用保持 unknown，不能填零 |
| 完整贡献 | 候选集合、required organs/owners、完整 ContributionSet、观测或估计来源、误差/不确定性语义和有效支持 |
| 执行语义 | 互斥单动作、串行轮转或真正同时速率；共享设备/缓存/同步约束；控制器本身的准入成本 |
| 版本与数值 | encoder/generator/controller/critic/kernel/evaluator 身份、状态 schema、RNG、合法支持、精度/舍入/平局规则 |
| 生命周期 | 有限步上限、deadline、STOP/拒绝/失败/取消/未知终态、资源预留与释放、幂等提交及实际完成证据 |
| 选择权限 | 已注册标量化或明确慢路径；authority-free 候选评估不等于模型切换、writer 或资源分配授权 |
| 更新范围 | 哪些 θ/φ/ψ 可训练，数据用途、预算/坐标归一化、支持切换和再校准条件；偏好和价格不能由模型自行改成有利分数 |

S3 中 HIA OBJECTIVE_SCHEMA 的 metric 为 latency_ns 或 artifact_bytes；其 external cost 不完整时净收益未证明。这个接口可以核实现与局部性能，不能单独替代上述 NDU 合同。搜索、失败尝试、模型/critic、发现、采用和未来调用次数均未齐全时，不宣称净收益或凭空摊薄费用。[S3]

## 3. 有限步后端：先做合法的真实请求

### 3.1 状态与真实核

使用同一个请求状态
\[
 S_k=(z_\theta,h_k,Y_k^{\rm text,audio,image,video},
       D_k^{\rm completion/sync},t_k,B_k,\text{cache/runtime context}),
\]
以及真实联合转移核
\[
 K_\theta(dS',dC,d\tau,dR,dD\mid S,u).
\]
其中 C 是资源向量，τ 是实际经过时间，R 是合同内的增量效用，D 表示合法终止。encoder、prefill、初稿和状态构造在首次决策前已经发生的费用计入账本。确定性 encoder 的参数链真实存在，但不伪造离散初始 score。[S5]

压缩状态若不是充分统计量，应保留所需历史或明示 belief/近似误差，不能仅因为称作 latent 就假定 Markov。token/模态选择仍是离散事件；图像/音频连续载荷与缓存的参数链分别保留。

只有在已注册的仿射、指数时间折扣目标下，才可写
\[
 Q(S,u)=\mathbb E_K[
 R+e^{-\delta\tau}\{D\Psi(S')+(1-D)V(S')\}].
\]
这里 R 可以包含已注册的直接资源价格，B' 同时扣除 C；直接价格与资源继续价值是不同项。一般递归 NDU 使用自己的聚合器，不能把它无声替换成上式或终端质量均值。[S1,S4,S7]

### 3.2 准入、STOP 与完整费用

一次决定之前须先确认能够支付观察/控制，再确认候选动作及仍需承担的合法完成、回退和提交责任。费用由实际执行后结算，未核实的取消或未知终态不得释放预留。若可用的是随机时长分位数，就只能声明相应概率合同，不能把 p95 当确定硬墙钟上界。

静态候选若无需 critic，应允许在付 critic/HVP 成本之前选用它；否则“静态回退”已经被昂贵规划收费。若计算了未选分支，它们属于规划成本，不能记成没有执行。并行设备工作量可以相加，但请求 wall time 须按实际共同时间记录，不能把设备时间和墙钟混为同一轴。

STOP 只有在完成/同步验证通过时才封存当前载荷。新增生成、转码、验证、释放成本不能藏进免费 STOP；不完整请求按合同拒绝或输出明确 incomplete。S1 的 a=0 仅为该控制变量 idle，仍有 b₀ 与 r₀，不能替代 STOP。在 B=0 或 U=0 时，还必须检查固定支出与截止责任是否允许继续待机。[S1]

有限步上限 Kmax、实际 deadline 和责任预留防止无限细步或无限反复规划。将某些微观成本视为零不等于现实能够无穷次调用控制器。

## 4. 从离散动作到物理时钟：四种控制不能混用

| 控制语义 | 噪声振幅与协方差 | 可以使用的结论 |
| --- | --- | --- |
| 独立创新的推进速率 aᵢ | 振幅 √aᵢσᵢ；C=Σaᵢσᵢσᵢᵀ | S1 独立通道线性 Hamiltonian 与端点/并列解 |
| 同一物理时间下同时运行的相关速率 | 交叉项 χᵢⱼ√(aᵢaⱼ)(σᵢσⱼᵀ+σⱼσᵢᵀ) | 支持该实际核时可用 S1 两通道公式 |
| 金融式线性暴露 wᵢ | 振幅 wᵢσᵢ；对角 wᵢ²、交叉 wᵢwⱼ | 是另一模型，不能拿协方差逆配权替代速率解 |
| 每步随机选择一个模态动作 | 实际为离散混合转移核 | 使用该核的概率、时长与费用；选择概率不是同时运行份额 |

速率 a 不是 actor 概率，也不是输出融合权重。最后的联合效用来自可交付载荷和注册目标，不来自将文字、声音、图像字节作线性组合。[S1,S4]

**串行轮转限制。** 若每一物理时刻最多运行一个受控通道，则 aᵢaⱼ=0（i≠j），受控通道局部鞅的交叉 quadratic variation 为零。快速轮转的份额不会恢复“同时运行”模型里的 χᵢⱼ√(aᵢaⱼ) 交叉项。因此一个串行 accelerator 上的轮转比例，不能直接实现 S1 相关双通道的内部解。此结论不意味着最终两输出独立：σᵢ 本身可作用于多个状态坐标，漂移、历史与共享状态仍可关联。

要从小跳转极限得到 S1，至少须在同一滤过、相同实际时间单位下验证条件增量的漂移/协方差缩放
\[
 \mathbb E[\Delta X\mid\mathcal F]/\Delta t\to b(a),\qquad
 \operatorname{Cov}(\Delta X\mid\mathcal F)/\Delta t\to C(a),
\]
以及适当的小跳转/Lindeberg、紧性与极限辨识条件；或者直接给预定有限步的近似误差。扩散时间、解码步数、token 数和 GPU 墙钟不可自动互换。共享 backbone 若只训练过同步噪声时间，任意异步模态时钟还需合法条件核。[S5]

S1 的 C² 条件只能施加于已定义的连续状态坐标。离散 token/STOP 的真实跳变需要混合 jump–diffusion 生成元或直接保留有限核，不能把 token ID 当普通实数求 Hessian。S1 另假设预算仅有漂移 dB=−Rdt；若真实成本具有不可忽略的随机扩散且与 X 相关，联合状态生成元还包含 V_BB 和 V_XB 项，现有 κ 不能原样覆盖。

实际吞吐量若非 a 的线性函数，队列/缓存/启动成本显著，或存在相关不可控噪声，须重新构造生成元和可行域。多资源共享约束通常也不是 Σa≤U；有限候选核仍可工作，无需为套闭式解而改掉物理限制。

## 5. Critic 与误差门：标量 value 还不够

### 5.1 必要输出与条件

对 S1 的连续状态和固定偏好，控制器至少需要
\[
 V,\quad p=\nabla_XV,\quad V_B,\quad
 G_{ij}=\sigma_i^\top V_{XX}\sigma_j,
\]
以及 bᵢ、σᵢ、χ、rᵢ、U、ρ、λ 和各自来源/有效域。这里 V_B 是预算继续价值，λ 是已注册的直接价格，二者不能合并成未经校准的自由旋钮。χ 须对称半正定；噪声或价格未知不能用零填充。[S1,S3]

可以用 Hessian-vector products 计算 G 而不物化完整 Hessian，但全部前向/反向、搬运和估计成本仍收费。生成器 θ 或状态表示改变后，旧系数和误差覆盖不能自动沿用。一个标量 head 可以经自动微分给近似导数，但“可计算”不等于“对真实值函数准确”。

停止边界和切换面上，真实值函数未必经典 C²。平滑 critic 是另外的近似；ReLU critic 几乎处处零 Hessian 不能证明真实价值零曲率。S6 控制的值/参数梯度残差不自动给状态 Hessian 误差。若无法提供所需曲率和近似范围，就比较有限 jump-Q 候选，保留估计不确定性，不声称闭式核已经全局最优。

### 5.2 两通道的条件性动作误差界

在**同一真实可行集** a≥0、a₁+a₂≤U，令
\[
 H=\kappa_1a_1+\kappa_2a_2+2b\sqrt{a_1a_2}.
\]
若整个本次可行集上 |κᵢ−κ̂ᵢ|≤ε_κ、|b−b̂|≤ε_b，则
\[
 |H-\widehat H|\le U(\epsilon_\kappa+\epsilon_b)=:\epsilon_H.
\]
证明只用 Σa≤U 与 2√a₁a₂≤U；不是把参数估计误差假设成已测事实。若近似动作满足
\(\sup_a\widehat H(a)-\widehat H(\widehat a)\le\delta_{\rm opt}\)，则
\[
 \max H-H(\widehat a)\le 2\epsilon_H+\delta_{\rm opt}.
\]
这里 δopt≥0，是求解误差，不是风险参数；没有更换合法菜单或预算时才可比较。

对两个真实有限步候选 u 与 u₀，若各自都满足
\[
 |Q_{\rm real}(u)-\widehat Q(u)|
 \le\epsilon_Q=\Delta t\,\epsilon_H+\epsilon_{\rm other},
\]
则 \(\widehat Q(u)-\widehat Q(u_0)>2\epsilon_Q\) 足以给出同一继续价值下的一步严格改进。εother 必须已经覆盖时间离散、状态/核/critic 误差、数值舍入和算法相关规划费用；不能只给 κ 的误差后漏掉这些项。不同实际时长不能未经换算共用 Δt。这个门不是全域统计置信声明，也不是后续全部政策更新的安全保证。

实际浮点接受必须使用保守误差包围与严格比较；仅保存一个看起来为正的 F64 差值，不等于证明实数下界为正。达不到门时可保留旧候选/慢路径，不能把“不足以保证改进”写成“真实必然更差”。[S6]

## 6. 训练：参数链、采样 law 和偏好分别固定

令 θ 控制 encoder/generator，φ 控制动作或速率，ψ 控制 critic。先冻结 GenerationContract 的偏好、价格、归一化和合法支持，再训练相应参数。若边训练边更改这些定义，前后 J 不再是同一个目标。

对于可表示为仿射路径收益的实际离散核，使用完整路径 law 的 score 加真实直接导数。凡是影响后续选择的 token、模态、候选、停止或等待选择都属于历史；即使某 proposal 最终被丢弃，也不能据此删掉其影响选择的 score。确定性 encoder 由直接状态链进入，不另伪造随机初态项。[S5,S7]

若执行的确是可学习连续时间跳转率 q_w，则 score 还包含
\[
 \sum_{\text{实际跳转}}D_w\log q_w
 -\int D_w\Lambda_w\,dt,
\]
并加真实初始 law 和额外 actor 抽样项。漏掉等待/生存项会换梯度。固定步解码则使用其本身的离散 law，不凭空补一个连续时间项。跨越零率、硬 mask、STOP 或预算支持变化的更新，不属于同一光滑公式。[S5]

对于一般递归 profile，局部链式规则是
\[
 g_n=d_n+\sum_j b_{nj}D_wq_{nj}
            +\sum_j\alpha_{nj}g_j,
\]
其中 d 包含显式参数、真实 encoder/状态、可微时长/费用/折扣链，b 是概率槽偏导，α 是子值槽偏导。相同状态依赖不能在 d 与 q 链重复计入。非线性聚合不能直接换成终端 reward 的普通 REINFORCE。[S6,S7]

已有精确 reach/adjoint oracle 的 λ/P 依赖完整子树及实际到达 law。若以学得 critic 代替，不自动继承无偏性；须另给联合条件矩或值/梯度误差与接受条件。冻结 ψ 的参数不等于 detach 经过 critic 输入的 live state 链；超梯度再训练 ψ 又是不同问题。全树、critic/HVP、反向、验证与回退均进入训练总成本。[S6,S7]

对闭式分配层求导，只能在支持不变、唯一光滑分支且远离符号/平局/零率/预算边界时使用相应导数。局部 envelope theorem 不允许删除实际 rollout 的状态与动作影响。人为加正率 floor、软 mask、entropy 或用 stop-gradient 稳定训练都会改变合同或估计器，须另列偏差，不能隐藏。

实际墙钟不是 autograd 自动给出的可微函数。训练用成本模型时须记录其版本、校准支持与误差；最终仍以实际账本验证。预算特征的单位固定后再训练多预算输入，不能事后将固定单位剩余量改成当前预算比例而称同一策略。

## 7. 一个最小 Controller 接口

下表是待实现的接口草案。它将 NDU 规划、物理执行和最终载荷提交分开，但不增加未经授权的生产能力。

| 接口 | 必需输入/输出与责任 |
| --- | --- |
| observe(request, versions) | 返回有版本的联合状态、payload IDs、完成/同步标志、实际 B/t、已付观察成本；不足信息返回明确错误 |
| capabilities(state) | 返回实际可执行离散菜单、并发/互斥限制、最小运行量、费用上界或概率语义、STOP 合法性 |
| propose_step(state, contract, cap) | 返回有限候选：静态动作、离散 actor、条件满足时的端点或双速率方案；记录 critic/模型及系数来源、规划费用与误差范围 |
| evaluate_plan(candidates, contribution_set) | 绑定 objective/generation/policy/owners，执行完整 typed NDU 可行性→Pareto→注册选择；未知项不得暗设零 |
| reserve_then_execute(selected) | 原子预留完整责任，按真 kernel 只执行选中动作；返回实际 RNG/选择、时长、费用、状态变化和权威终态 |
| commit_or_stop(receipt) | 核对预算、载荷和完成条件后提交；未完成/失败/未知按合同处理，未确认终态不假释放 |

控制器要能在调用昂贵 proposal 之前选择无需该调用的静态基线。候选扩展、读取未选子树、额外 confidence 估计和完整 trace 构造都明确计入调用范围。异步设备的 payload 提交须绑定实际版本，不能把迟到结果写入已变化的状态。

HIA 可实现已明确的有限域数值核、菜单和账本；现有 native actor/ABI 资格不会自动覆盖新 sqrt、HVP、矩阵 PSD 判定、近似误差包围或 full generator。每个新入口须固定 finite/overflow/tie/precision/失败不半写条件，并在整路径费用里计转换、FFI、fallback 与控制记录。

## 8. 相同世界、总成本和风险的验收计划

下表是后继预声明要求，本附录没有执行这些测试。

| 层面 | 最小比较与必须保存的负结果 |
| --- | --- |
| 数学/数值 | U=0；独立 κ 正/零/负与并列；b 正/零/负；λ₊正/零/负；强制满额与允许 idle；有限精度边界；保留所有拒绝 |
| 物理可实现性 | 独立、互斥轮转、真正同时相关三种 kernel 分开；共享缓存/排队/同步实测条件一致，不用理论 χ 代替实际识别 |
| 固定模型推理 | 固定 θ/ψ、输入和 Contract；静态、原有限步控制、端点控制、可实现双速率候选；所有方案支付各自完整控制费用 |
| 训练公平性 | 相同初始化、输入用途、数据访问、总训练资源与调参额度；θ/φ/ψ 更新范围明确；critic 与未选分支成本不能免费 |
| 随机比较 | 预声明 seeds/耦合；只有保留各自正确边际 law 时才称 common-random-number 比较；不要求本来不同政策交付完全相同载荷 |
| 执行费用 | 同机交错/重复、cold/setup 与 steady state 分列，包含记录/检查；设备工作量、wall、内存、失败与释放各自按真实范围统计 |
| NDU 与风险 | 先核完成/资源/硬风险可行性，再给完整 Pareto 或注册标量结果；风险定义、tail/失败/unknown、置信方法与覆盖范围预先冻结 |
| 决策门 | 完整报告所有预算、价格、模态和失败；不能试后换 λ/ρ、筛输入或只报更快片段来弥补负值 |
| 净收益 | upfront 发现/训练/编译/采用成本与预先声明调用次数分开；调用次数未知则不宣布摊薄后正收益 |

相同世界意味着同一生成任务、转移语义、外部条件与资源可用性；并发调度真实改变核时，必须作为可比较的新执行语义明示，不能当成免费替换。已经使用的 development/test 输入不得改名为未见验证。小完整树可作为离线 oracle，但它的算力不属于在线候选的零成本知识。

## 9. 闭式结果复核与推进顺序

修订后的 S1 已补齐有限非负 U、r 的非负消耗、预算正则性、idle 固定费用和 b<0 的零并列线段。本次没有发现核心代数、交叉项系数、特征值或 argmax 边界错误。χ 奇异仍可取平方根，不要求可逆；b>0 时 Perron 型正特征方向可行，b≤0 时坐标轴达到上界。强制满额是另一可行集，负值也不能免费 idle。[S1,S2]

尚未闭合的是**同一真实目标下的物理核与 critic 精度，以及完整费用后是否有收益**。最小实现顺序为：实例化 GenerationContract → 有限步联合载荷/费用账本 → 物理时钟与 critic 条件校准 → typed NDU 有限候选比较 → 分别验证训练梯度与整路径成本。扩散近似不成立时，保留离散 NDU 控制接口，不能为取得内部解而改造现实假设。

## 固定来源

- **S1**：[物理时钟分配理论](../physical_clock_allocation_20261221/THEORY_ZH.md)。
- **S2**：[原独立静态审阅](../physical_clock_allocation_20261221/INDEPENDENT_STATIC_REVIEW_ZH.md) 与 [修订记录](../physical_clock_allocation_20261221/REVISION.json)。
- **S3**：[main bf415833… 保存的 NDU 目标源码审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf415833ae2fc2f9549a276121aed82483b87f17/research/wsp_allowed_risk_preflight_20261221_0b80/NDU_OBJECTIVE_SOURCE_AUDIT_ZH.md)，本地原件为 main_bf415833_review_20261221/08.json；没有据本地不同 blob 的 evaluator 推断生产状态。
- **S4**：[Merton 资源分配条件桥接](../conditional_bridge_20261219/MERTON_RESOURCE_ALLOCATION_ZH.md)。
- **S5**：[可训练跳转时钟与完整梯度](../jump_clock_gradient_20261221/THEORY_ZH.md)。
- **S6**：[可学习递归 critic 的确定误差界](../recursive_critic_bounds_20261221/THEORY_ZH.md)。
- **S7**：[递归 reach/adjoint 实现合同](../recursive_reach_adjoint_20261221/IMPLEMENTATION_CONTRACT_ZH.md)。

