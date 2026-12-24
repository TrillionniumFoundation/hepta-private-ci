# Hepta Neuron、Encoder 初值与全局 NDU 多模态生成控制

2026-12-23，America/New_York。研究依据为仓库快照 `c11481263abbf48c01b4b5ae5c928df5b2810f0b`、本目录冻结控制实验源码、已读取的 Hepta Neuron 运行机制，以及文末列出的原始研究来源。

## 当前实现进度与适用范围

本文件保留统一模型及其条件推导；当前可执行进度以 [总审计](AUDIT_ZH.md) 和 [源码/结果索引](PUBLICATION.json) 为准。已完成的真实结果包括固定数字任务的条件控制收益、自然多模态编码、文字头训练与固定评价，以及完整F64状态、Torch接线和有限DAG递归效用的数值实现。

新 [持续状态模块](../ndu_continuous_carry_20261223/DESIGN_ZH.md) 保留两层四个双状态cell的全部16个坐标，支持公开反馈驱动与完整VJP。实际核是按层sample-and-hold的RK4离散演化，通道端点采用原常数延拓；第5节中的first-passage/reset是拟议模型族中的独立机制，不是该核已经实现的事件语义。新 [递归后端](../ndu_recursive_dag_20261223/README_ZH.md) 实现固定有限DAG上的 V=c+gamma CE_kappa(r+beta V_child)，区别于任意连续时间SDU/FBSDE。

当前关键经验问题已经具体化：[原MLP推进明显压缩context分离尺度](../ndu_natural_proposal_20261223/head_geometry/HEAD_GEOMETRY_ZH.md)，[常量灰图/静音具有很高的现有SSE质量分数](../ndu_natural_proposal_20261223/zero_raw_baseline/RESULTS_ZH.md)，[固定文字评价的正确配对优势较小](../ndu_heldout_eval_audit_20261223/RESULTS_ZH.md)。后续训练应同时验证输入内容对应、各模态相对基线改进、联合效用和实际成本；完整状态或更低内部loss单独成立均不足以代替这些任务证据。

最初固定1/8的[持续状态联合更新](../ndu_stateful_saved_audit_20261223/results/RESULTS_ZH.md)已实际完成：18块、825,228坐标的保存梯度对照和单步参数词核验通过；连续代理平均条件CE提高0.000948740800，实际count16/codec平均条件CE下降0.005197287442。完整F64状态修复与正确求导已经进入真实模型，但它们尚未消除代理/整数化/实际反馈的差异。对应的[转移条件](../ndu_soft_actual_transfer_20261223/SOFT_ACTUAL_TRANSFER_ZH.md)明确给出何种误差界足以传递增益；本次没有声称满足该充分条件。

[后续保存路径归因](../ndu_stateful_law_reweight_20261223/results/RESULTS_ZH.md)已完成：M16下概率贡献+0.007037711294、输出内容/反馈贡献−0.012234998735；连续同下限法则与M256仍下降约0.0119。该描述性分解未重新forward跨检查点NN actor，不是参数因果识别；它明确排除了“采样精确化本身就修复此次输出退化”的推断。

[精确整数桥](../ndu_exact_policy_bridge_20261223/results/RESULTS_ZH.md)首次12组合法输入/21项拒绝功能检查通过。其[推导](../ndu_randomized_count16_20261223/RANDOMIZED_COUNT16_ZH.md)给出同一floor中心的count16混合、最小16倍数分母及u32容量门；本次host检查未调用HIA。后续实际回溯已沿固定评价合同和四模态保护门完成，见下段。


[原HIA ABI接线](../ndu_exact_policy_hia_adapter_20261223/results/RESULTS_ZH.md)随后已完成一次真实运行：11组精确法则的110个区间首尾全部匹配；原ELF与caller保持不变，两层实际exit0。该有限接线结果与前述host参考检查分开保留。

[实际输出score梯度](../ndu_actual_score_gradient_20261223/ACTUAL_SCORE_GRADIENT_ZH.md)明确了直接训练实际字节回报的下一层接口：先声明执行中的随机输出核，固定实际事件历史后沿持续Hepta状态计算动作和输出log概率的VJP；逐输入处理风险归一化、参数相关成本与递归信用。确定性codec管线的代理梯度和该实际概率梯度分属不同合同。

后续[三档实际回溯](../ndu_actual_backtrack_saved_audit_20261223/results/RESULTS_ZH.md)已全部完成并独立核验。沿同一原梯度的1/32因audio/video下降拒绝，1/128与1/512均通过，按预定顺序选择1/128：平均条件实际CE增加0.007453733804，G增加0.002385027836且四模态q均不降。三档各72节点仍同为(3,3,3,3,4)，因此这是固定训练输入上的真实目标改善，还没有建立随输入变化的动态模态分配或新输入泛化。

[严格实数CE核验](../ndu_rational_ce_20261223/results/RESULTS_ZH.md)进一步以定向整数舍入包住五个保存checkpoint的40个条件律。选中1/128的真实平均条件CE差严格为正，约0.0074537338041690275；原1/8严格为负。该步骤区分逐输入CE的平均与pooled CE，保留原F64 first-pass和四q质量门，数值包络不提供新增语义或泛化证据。完整余项推导见[证明](../ndu_rational_ce_20261223/PROOF_ZH.md)。

## 1. 结论：可以形成训练与推理的统一范式

该思想可以组织为一个统一问题：encoder 将可见输入映射到共享语义与 Hepta Neuron 初始状态；细胞群的连续演化、首次到达和 reset 构成微观生成动力学；模态细胞与 decoder 形成具体输出；全局 NDU 对联合产物和继续生成的后果递归估值，并为宏观资源分配与微观参数更新提供共同的信用信号。

这比给现成模型外接一个调度器更完整。外接控制是可先验证的一个子问题；完整框架让初始表示、细胞动力学、跨细胞连接、模态生成头和控制策略都受同一个外部任务目标约束。

形式上应写成

$$
\max_{\pi\in\Pi_{\rm admissible}}U_0^\pi
\quad\text{subject to 生成动力学、信息限制、完成条件和路径资源约束。}
$$

NDU 是目标，output portfolio 是受控决策，生成与资源方程是约束。“先给出一个最优 portfolio，再以它约束 NDU”会循环定义问题。Merton 问题提供从随机动力学、效用与预算导出反馈控制的结构；生成过程需要自己的状态和物理动作，随后才能判断是否出现相同的二次优化形式。[P1]

“最优”对应明确的任务分布、可用信息、生成动作族、效用和预算。对有限动作模型求得全局最优，不等于已经解决未知自然语言、声音、图像和视频上的全局生成最优性。这个区分决定应该训练什么、评价什么，以及哪些结果可以复用。

本报告整理和衔接已有研究。仓内已经证明了原始 NDU 与熵效用的区别、时间分配与二次组合的区别、条件信息价值、有限控制和误差传递；已有精确有限求解器及小型真实生成训练。[R1][R2][R3][R4] 本轮具体推进是：在冻结数字双输出生成器上学习廉价的 **observable continuation**，检验此前内容选择弱、控制费用大的瓶颈。下列基本命题用于明确契约，不作为数学首创声明。

## 2. 当前研究证据与本轮位置

`joint_control_digits_20261220` 已实际训练共享 encoder、数字 token head、8×8 像素 head、T/I refiners 和 actor。320 个叶子的生成概率与连续像素路径参与精确期望微分。这提供了 encoder→多输出→全局目标的可运行机制，也明确暴露动态控制尚未建立收益。[R5]

| 已有对象 | 支持的判断 | 下一层需要的证据 |
| --- | --- | --- |
| 数字 token 与像素共同生成、共同训练 | 全局目标可以影响初始表示和多种生成路径 | 自然文字、语音、图像、视频的表示及生成质量 |
| joint 组比监督＋控制器提高原净效用 | 小模型固定目标下有联合训练作用 | 质量约束、跨任务与规模泛化 |
| 12/12 动态策略输同 checkpoint 的 validation 所选静态路线 | 原 actor 没有回收其额外费用 | 能识别真实条件增益的有效控制 |
| HIA 选择器实际驱动 greedy 生成 | 原生选择可以接入生成状态机 | 完整张量、训练和设备执行 |
| Hepta Neuron 的时钟、稀疏状态和 HCSN 研究推理模块 | 有可接入的局部状态/事件接口 | 用这些动力学生成高质量全模态内容的直接实验 |

原 joint 动态净值约为 0.565405，validation 所选静态 T 在同一评价中的净值约为 0.583673，差约 −0.018267。原训练没有 critic，不能把该负结果归因为 critic 拟合误差。原 greedy 的实际观察路线全部是 T→STOP；HIA 与参考选择一致说明执行语义一致，不能证明动态控制有收益。[R5]

本轮冻结生成器，单独检验内容控制。它没有把现有数字模型改成 HCSN 全模态网络；完整 Hepta Neuron 路径是下文明确提出、仍需逐层实施的架构。

## 3. Encoder 如何成为 forward output process 的初值

输入记为

$$
x=(x^{\rm text},x^{\rm audio},x^{\rm image},x^{\rm video},m_{\rm in}),
\quad c=E_\phi(x),\quad z_0=G_\phi(c,\xi),\quad\xi\sim\nu.
$$

`m_in` 表示缺失模态，c 为条件信息，z0 为生成初值。随机初值或后续明确的随机采样负责条件多样性。若固定输入下初值与整个演化都唯一且确定，则最终只能得到一个确定输出。

可以把 c 作为不变状态坐标，满足 `dc=0`。生成过程仍可通过 attention、条件调制或记忆读取原始证据。时间戳、缺失 mask、必须保持的已观察内容应有明确的保留方式。把信息不可逆压到一个向量后，增加控制器复杂度无法恢复已丢失的区别。

**命题 1：编码碰撞的必要限制。** 若 `E(x)=E(x')`，下游仅读取该编码，两个输入的生成分布相同，记为 q。对不同目标条件分布 `p_x,p_x'`，

$$
\max\{\operatorname{TV}(q,p_x),\operatorname{TV}(q,p_{x'})\}
\ge\tfrac12\operatorname{TV}(p_x,p_{x'}).
$$

**证明。** 全变差三角不等式给出 `TV(p_x,p_x')≤TV(p_x,q)+TV(q,p_x')`，再以两项最大值界定右侧。

实际控制不必要求 latent 重建所有输入细节；它需要保留会改变最佳动作的区别，并支持当前动作下的后继和效用预测。给定编码与动作后，额外可见历史是否仍能预测下一步改善，是有用的闭合检验；有限探针不能自动证明严格 Markov 充分性。[R3][R4]

UniDiffuser、Transfusion 和 NExT-GPT 分别提供联合/条件多模态建模、共享模型中的离散文字与连续图像生成、以及多种 encoder/decoder 通过适配器连接的技术参考。[P3][P4][P5] 它们说明构造生成器有可借鉴路径，NDU 控制仍需要自己的状态、目标与验证。

## 4. 全局状态、信息和物理动作

可用的统一状态形式是

$$
S_t=(c,\chi_t^{1:N},z_t^{1:M},o_t^{1:M},h_t,\tau_t^{1:M},B_t,p_t,J,v).
$$

其中 chi 为细胞/细胞群状态，z 为模态 latent，o 为已生成产物，h 为必要历史或 belief，tau 为各通道进度，B 为资源账本，p 为登记偏好，J 为固定任务与完成要求，v 为模型及运行版本。文字 token、音频时间、视频帧、去噪步数、现实执行时间和参数学习时间不是同一个时钟。

策略只能读取当前已出现的信息。clean target、未来输出、独立评测答案和事后评分可作训练标签或评价，不可成为运行特征。压缩状态还须保留实际预算、完成 mask 和决定动作是否合法的量。[R1][R4]

| 动作 | 物理含义 | 要建模的后果 |
| --- | --- | --- |
| 时间/计算分配 a | 给细胞群或通道多少执行时间、细化步 | 进度、转移、占用与费用 |
| 兼容变量融合 w | 混合同一表示空间内的增量或统计量 | 联合漂移、协方差与可解码性 |
| 采样分配 n | 分配候选或估计样本数 | 估计误差、候选机会与采样成本 |
| 生成控制 u | 选择专家、条件、指导项等 | 转移核变化及训练支持 |
| 停止/交付 | 锁定已有联合产物 | 完成条件、最终解码和终值 |

文字、图片、波形和视频没有共同的线性相加空间。`sum_m w_m output_m` 一般没有定义。portfolio 应表示联合产物的形成和选择；只有在明确的共同空间内，融合权重才有相应含义。用户要求的模态进入完成条件，不能因昂贵而被控制器自行删去。

```mermaid
flowchart TD
    A[多模态输入与任务] --> B[Encoder 与细胞初态]
    B --> C[细胞群与联合生成状态]
    C --> D[全局 NDU 继续价值]
    D --> E[分配资源与调制生成]
    E --> F[细胞演化及模态输出]
    F --> C
    D --> G[满足完成条件后交付]
```

## 5. Hepta Neuron 与 HCSN 应位于模型内部

### 5.1 初态是膜状态样变量或群体分布

对细胞 i，可以由 encoder 初始化状态 `chi_i(0)=A_i c+b_i`；若采用带群体密度和不应期的 HCSN profile，则初始化的是归一化群体分布、年龄状态和条件边界，而非强行压为一个标量。当前 HCSN QVI 模块是固定规模的研究推理模型；`continuous_time.rs` 明确区分积分时间、预测时域与金融期限，不能混用。[R9][R10]

在拟议生成网络中，细胞态可以包含膜状态样变量、局部记忆、兴奋/抑制或双通道量、不应期年龄和必要的 belief。共享 c 提供任务条件，模态细胞读取共同语义并形成自己的输出状态。这里没有“神经元状态等于金融财富”的既有等价；单位、状态空间与边界由生成任务决定，金融模型只提供可研究的算子和控制结构。

### 5.2 局部连续演化与 first-passage/reset

一个可研究的微观形式是

$$
d\chi_i=F_{\theta_i}(\chi_i,I_i,c,u_i)dt
+G_{\theta_i}(\chi_i,I_i,c,u_i)dW_i,
\qquad dI_i=-I_i\,dt/\tau_i+\sum_jW_{ij}dN_j.
$$

当阈值函数 `g_i(chi_i,c)=0` 首次被到达时，发出事件 `dN_i`，并按已声明的 reset map 更新状态。模态输出由相应细胞群的 readout 和 decoder 得到：

$$
z_m(t)=R_{m,\psi_m}(\{\chi_i,N_i\}_{i\in\mathcal C_m},c),
\qquad o_m\sim D_{m,\omega_m}(\cdot\mid z_m,c).
$$

文字可以采用离散 token 分布，音频采用 codec/波形状态，图像和视频采用连续 latent 生成头。局部生成器与全局控制共享状态和任务目标，宏观分配实际改变细胞群演化及输出，而不只是选择最终文件。

该方程是下一阶段的模型定义模板，不能由现有有限 HCSN classifier 的运行推出其全模态生成能力。仓内稀疏内核目前实现有界状态、top-k、homeostasis 和局部 eligibility；其文档明确该 eligibility 不是完整稠密权重梯度。[R11]

### 5.3 全局 NDU 如何向微观学习提供信用

宏观控制使用 `V(t,S,B)` 比较继续运行哪些群体及何时停止；微观学习需要对同一全局 U 的正确参数敏感度。对有限转移核，导数同时包含转移概率变化与后继价值变化：

$$
\partial_\theta\sum_{s'}P_\theta(s'\mid s,u)V_\theta(s')
=\sum_{s'}(\partial_\theta P_\theta)V_\theta
+\sum_{s'}P_\theta\partial_\theta V_\theta.
$$

连续路径可采用经过论证的伴随/敏感度，离散事件可使用相应概率估计器。局部 eligibility 与全局调制信号形成三因子更新是可实现的接口；只有明确其 estimator、状态依赖及事件导数，才能将它解释为全局效用梯度。现有 `plasticity.rs` 提供按参数组投影的 eligibility、独立 modulator 和有界更新统计，没有据此证明任意微观局部规则都优化全局 NDU。[R12]

对于无噪声、事件之间光滑且阈值横截穿越的轨迹，事件时刻 tau 满足 `g(x(tau,theta),theta,tau)=0`，隐函数求导给出

$$
\partial_\theta\tau=
-\frac{D_xg\,\partial_\theta x(\tau^-)+\partial_\theta g}
{\partial_tg+D_xg\,F(\tau^-)}.
$$

分母非零是横截条件；reset 后的敏感度还须包含事件时刻变化。直接忽略 reset 和触发时刻会漏梯度。该光滑事件公式不能不加说明地套到 Brownian first-passage 样本路径；随机模型可从合法转移核或分布方程出发，另行验证估计器。

不需要每个 neuron 每次激活都运行一次完整 FBSDE。可在细胞群/任务边界计算或缓存全局 continuation，再通过登记的边际价值、预算影子价格和信用统计调制局部执行。局部目标必须与同一任务 J 一致，单独提高某个 cell 的私有评分不能代表联合产物改善。

## 6. 三种协方差：时间、融合与样本数

### 6.1 时间分配

对独立通道，在内部运行时钟中设

$$
dZ^m_{\tau_m}=b_m(S)d\tau_m+\sigma_m(S)dW^m_{\tau_m},
\qquad d\tau_m=a_m(t)dt.
$$

相应时间变换的局部扩散表示为

$$
dZ^m_t=a_m b_m(S_t)dt+\sqrt{a_m}\sigma_m(S_t)d\widetilde W^m_t.
$$

在独立驱动和合法时钟条件下，协方差贡献为 `a_m sigma_m sigma_m^T`，对份额线性。实际过程须支持这种运行时钟模型；代码循环叫 step 不代表它自动满足 Brownian time change。相关通道需另行声明共同驱动和联合时钟。[R1][R2]

若离散微步每次只选一个通道 m，选择概率为 `a_m`，后继核为 `P_a=sum_m a_m P_m`。它与同一步混合多个随机增量不同。

### 6.2 融合兼容增量

令 `dR=mu dt+L dW`，实际融合量为 `dQ=w^T dR`，则

$$
E[dQ\mid S]=w^\top\mu\,dt,
\qquad d\langle Q\rangle=w^\top\Sigma w\,dt,
\quad\Sigma=LL^\top.
$$

这种语义自然出现二次协方差。独立通道没有交叉项；共同噪声或同一采样路径可能产生交叉项，需要估计相应条件联合量。不同输入上汇总的总体相关性不能直接当作固定状态下的创新协方差。

### 6.3 采样次数分配

若独立样本均值的方差为 `sigma_m^2/n_m`，固定融合系数 w 后，

$$
\operatorname{Var}\left(\sum_mw_m\overline X_m\right)
=\sum_m\frac{w_m^2\sigma_m^2}{n_m}.
$$

在连续近似、正样本数和线性成本 `sum_m c_m n_m=B` 下，

$$
n_m^*=\frac{B|w_m|\sigma_m}
{\sqrt{c_m}\sum_j|w_j|\sigma_j\sqrt{c_j}}.
$$

**证明。** 令 `A_m=w_m^2 sigma_m^2`，对 `sum_m A_m/n_m+lambda(sum_m c_m n_m-B)` 求导，得到 `n_m=sqrt(A_m/(lambda c_m))`，代入预算即可。正坐标上的凸性给出该连续子问题最优性。零系数、最低样本数、整数取整和相关样本须另行处理。这是标准方差分配，不是全模型训练算法。

时间分配的线性方差、固定增量融合的二次方差、样本均值的倒数方差不能共用一个未注明语义的 covariance 接口。仓内 Merton 说明已处理前两者；这里将它们与采样预算放在同一契约中。[R2]

## 7. NDU 目标与适定性条件

仓内原始 NDU 对齐说明区分外部/生成状态、偏好状态、物理控制、形成控制和网络参数。原始目标含折扣积分与终值，BSDE driver 对价值仿射、对 Z 无依赖；固定风险参数的熵确定性等价是另行声明的扩展。[R1]

通用生成控制写为

$$
dS_t=b(S_t,u_t)dt+\sigma(S_t,u_t)dW_t,\qquad
dB_t=-c(S_t,u_t)dt,
$$

$$
dU_t=-f(t,S_t,B_t,u_t,U_t,Z_t)dt+Z_t^\top dW_t,
\qquad U_\tau=\Phi_J(S_\tau).
$$

Phi 评价联合产物，可包含任务正确性、感知质量和一致性，也可与质量下界共同使用。偏好形成若改变 p，须有明确转移、成本和版本；固定外部评价仍用于判断输出是否改善，模型不能通过重写成功指标增加效用。

`f=r-delta U` 给出仿射递归。若采用

$$
f=r-\frac\kappa2\|Z\|^2,\qquad\kappa>0,
$$

在零额外折扣及合适有界性/可积性条件下，对应

$$
U_t=-\kappa^{-1}\log E_t\exp\left[-\kappa\left(
\Phi_J(S_\tau)+\int_t^\tau r_sds\right)\right].
$$

同时加入 `-delta U` 和二次 Z 项后，须采用该递归模型自己的分析，不能忽略折扣沿用常数 kappa 的终局 CE。Duffie–Epstein 提供递归随机效用背景，具体 Hepta driver 与生成控制衔接依赖所声明模型。[P2][R1]

BSDE 分析至少需要前向过程适定、控制可测、终值和 driver 满足相应可积性/增长/单调性条件，以及过滤支持所选鞅表示。Lipschitz driver 条件不能直接用于二次 Z driver；若驱动无法表示全部效用鞅，应增加正交鞅项或换用适合模型，不能把缺失随机性隐藏在拟合 Z 头中。[R6]

## 8. HJB、预算机会成本与事件项

在状态满足 Markov 充分性、动态规划成立且值函数足够光滑时，`V(t,S,B)=sup_pi U_t^pi` 满足

$$
0=V_t+\sup_{u\in\mathcal A(S,B)}\left\{
b^u\cdot D_SV-c^uD_BV+
\tfrac12\operatorname{tr}(\sigma^u\sigma^{u\top}D^2_{SS}V)
+f(t,S,B,u,V,\sigma^{u\top}D_SV)\right\}.
$$

`-c D_BV` 是消耗未来预算的机会成本。计算、能耗或时延的直接效用价格另写进 r；资源可行性与节约偏好不同，同一工作不重复扣费。内存峰值采用当前占用和释放状态，不能视为永不恢复的累计消耗。

允许停止的状态满足障碍形式

$$
\max\{\Phi_J-V,\;V_t+\sup_u[\mathcal L^uV+f(\cdots)]\}=0.
$$

边界来自真实完成协议。未完成必需模态时不能自行加入 STOP；预算为零采用吸收终值还是状态约束，也须与执行一致。最终解码、提交和控制调用都需要预留费用。[R2][R4]

熵扩展产生风险项

$$
-\frac\kappa2\|\sigma^{u\top}D_SV\|^2.
$$

它衡量生成噪声对未来效用的影响。embedding 协方差要通过正确动力学和价值敏感度才能进入这里。仿射 NDU driver 不会因添加 covariance 字段自动得到此项。

若细胞以强度 `lambda_j(S,u)` 跳至 `R_j(S)`，非补偿状态过程生成元增加

$$
\sum_j\lambda_j(S,u)[V(R_j(S))-V(S)].
$$

first-passage 阈值 reset 应使用相应边界，不能自动替换为 Poisson 强度。连续状态、token、脉冲和预算可组成混合系统，但每类事件均需正确的状态更新及后向约定。

**混合驱动的接口补全。** 仓内已有跳扩散推导 [R13] §4、§7，不能在使用熵风险扩展时只增加上面的线性跳生成元。有限活动、非补偿前向跳状态配合补偿后向方程时，应保留价值跳变量：

$$
dU=-f\,dt+Z^\top dW+\sum_jK_j\,d\widetilde N^j,\qquad
K_j=V(R_j(S))-V(S).
$$

对固定风险参数、零额外价值折扣的熵确定性等价，相容 driver 为

$$
f=r-\frac{\kappa}{2}\|Z\|^2
-\frac1\kappa\sum_j\lambda_j
\left(e^{-\kappa K_j}-1+\kappa K_j\right).
$$

与非补偿前向生成元的线性跳项合并后，跳贡献为

$$
\frac1\kappa\sum_j\lambda_j
\left(1-e^{-\kappa[V(R_j(S))-V(S)]}\right).
$$

这是承接既有 [R13] 的接口说明，不是本轮新理论。补偿前向记法需要同步修改漂移；无限活动情形需要额外可积性与补偿分析。固定时刻 token 抽样使用其实际有限分支 backup；首次到达 reset 使用边界。原仿射 NDU 不自动获得上述指数风险项，V1/V2 的固定线性目标也没有因此被改写。

## 9. 动态切换与 Merton 条件解

**命题 2：独立运行时钟的切换规则。** 采用仿射 driver `f=r-delta V`，或固定 kappa 的扩展 `f=r-delta V-kappa*||Z||^2/2`；若漂移、费用和运行效用对 a 仿射，协方差为 `A0+sum_m a_m A_m`，可行域为 `a≥0,sum_m a_m≤1`，则固定价值导数后的 Hamiltonian 满足

$$
H(a)=H_0+\sum_ma_m\ell_m,\qquad
\max_aH(a)=H_0+\max(0,\max_m\ell_m).
$$

**证明。** 扩散 Hessian 项对协方差线性，固定 kappa 的风险项也为 `-kappa*D V^T A(a)D V/2`，因此 Hamiltonian 对 a 仿射。a 是空闲与各单通道顶点的凸组合，线性函数不超过顶点最大值。平局时混合亦可最优。一般非线性 driver、动作相关风险参数或完成条件改变此结构时，须重新求解。[R2]

这不表示任务只能生成一种模态。状态与预算改变 ell，策略可先建立语义计划、再生成图像、再对齐声音。并行吞吐、最低配额、切换费用和拥塞可以改变结构，但要作为真实机制写入。

**命题 3：二次组合的条件解。** 若 Hamiltonian 确实为

$$
H(w)=H_0+g^\top w-\tfrac12w^\top Qw,
\quad Q\succ0,\quad w\in C,
$$

且 C 非空闭凸，则唯一解为 `Proj_C^Q(Q^{-1}g)`。

**证明。** 配方将目标化为常数减 `||w-Q^{-1}g||_Q^2/2`；正定性给出严格凹性。实现使用稳定线性求解和约束算法，避免显式求逆。simplex 候选有负坐标时须处理活跃约束，简单截断归一化通常不是原问题的解。

一般 Q 同时含噪声风险和值函数 Hessian，协方差半正定不保证 Q 正定。常系数标量质量过程 `dQ_t=mu^T w dt+w^T L dW`、entropic 终值且无其他耦合是精确特例；`V=q+v(t)` 使内层问题成为 `mu^T w-kappa w^T Sigma w/2`。仓内已给出条件、数值检验和全局残差界。[R2]

局部二次近似求解准确，与原始全模态问题全局最优，是不同误差问题。

## 10. 有限事件递归与可验证最优性

真实 token、细化和停止可先使用有限事件核。公开状态 s、预算 b、剩余深度 k 满足

$$
Q_k(s,b,u)=\mathcal R_{s,u}\left(r(s,u,S')+
\beta(s,u,S')V_{k-1}(S',b-c(s,u,S'))\right),
$$

$$
V_k(s,b)=\max\{\text{合法停止值},\;\max_{u\in\mathcal A(s,b)}Q_k(s,b,u)\}.
$$

R 必须是登记的递归算子。仿射期望、单调非线性事件算子和风险 CE 分别遵守自己的条件。既有 `finite_ndu.py` 区分隐式根的唯一性与后继价值单调性；根能求出来，不足以保证支持动态控制。[R7]

**命题 4：有限递归最优性。** 有限时域、有限动作、非空可行完成路径和对后继值单调的递归算子下，向后最大化给出该模型内的最优非预知策略。

**证明。** 终端比较合法输出。假设下一层已最优，单调性保证替换较差 continuation 不会降低当前值；有限动作最大值可达，归纳完成。这是既有动态规划结构的应用。[R3][R7]

entropic CE 的单调性与平移等变给出 `|CE(X)-CE(Y)|≤||X-Y||∞`，有统一折扣小于一时得到压缩，有限深度不要求该条件。静态 mean–variance 一般不能如此逐步条件化，因为全方差还含条件均值之间的方差；应选择明确递归偏好、增加足够状态或另行声明预承诺问题。

硬预算通常要求

$$
c(s,u,s')+c_{\rm emit,min}(s')\le b
\quad\text{对全部正支持后继 }s'.
$$

期望费用限制不能保证每条轨迹可完成。随机费用无确定上界时须另行定义概率约束；平均核预测精度不能替代执行器的资源检查。[R4]

## 11. 本轮：固定生成器与固定后续策略

本轮保持原生成器、效用和价格固定。`numpy_model.py` 重放冻结权重，`fit_policy.py` 拟合两份子头与根部双头，`runner.py` 实现按图像分离训练、validation 选择、封存和评分。具体见 [METHOD.md](METHOD.md) 与 [PROTOCOL.json](PROTOCOL.json)。其问题是可见状态下的继续优势，不是全模态 HCSN 已完成。

特征由 h16、当前 token onehot10、当前像素64、已计算文字概率10 组成，并保留 90 维消融。在这个小模型中，移除概率特征不自动导致 non-Markov；特征和正则化也可能只是改变可拟合函数及有限样本误差。

**命题 5：固定后续策略的根目标。** 对已冻结可见状态 child 策略 `pi_c`，根状态 H、首动作 a 的正确优势为

$$
A^{\pi_c}(H,a)=E[G^{a,\pi_c}_{\rm terminal}-G_{\rm stop}
-\lambda(C_a+C_{\rm child}+C_{\rm optional})\mid H].
$$

**证明。** 执行 a 后，对真实后继转移积分；每个后继采用 `pi_c` 根据已公开状态作出的动作。塔式法则得到该策略的继续值。根 head 的共同费用在动作差中消去，最终路径账本仍扣一次。

训练响应可用 training label/clean target 评价所选分支；child 决策只读公开特征。若用真实标签在每个后继取最好动作，得到的是 `E[max_a G_a|H]`，通常大于可实现的 `max_a E[G_a|H]`，相当于把目标知情决策嵌入 teacher。

本轮按完整图像 ID 分离 child 与 root，先拟合 child，再按其实际决策形成 root 标签，之后不 refit child。节点按真实生成概率加权。预测响应误差、线性方程残差与条件数回答不同问题；平均诊断不是覆盖全部状态的统一误差界。

**命题 6：条件贪心误差。** 固定 child 后，若所有合法动作的根优势误差至多 epsilon，估计贪婪的单节点遗憾至多 `2 epsilon`；只在优势超过非负 margin tau 时继续，可用 `2 epsilon+tau` 上界。

**证明。** 在真实最优与估计选择之间加减两项估计优势，利用估计最大值性质；margin 导致停止时，放弃的正优势至多 `tau+epsilon`。多阶段还需计算真实占用下的后续误判，不能只报根节点界。[R3]

这明确了回归目标，不提前保证策略胜过静态。冻结生成器的 continuation 没有更新整个 encoder/decoder、主动偏好形成或一般 BSDE driver。

## 12. 表达瓶颈：内容与当前 token 的相互作用

V1 根特征为 `[phi(x),onehot(t)]`；phi 含 h、初始图像和初始文字概率，均在采样 token 前确定。每个动作 a 的线性优势头分别具有

$$
\widehat A_a(x,t)=u_a(x)+v_a(t).
$$

对同一个精修动作，这种头不能一般表达“匹配内容的 token 没有正继续优势，而两个错配位置都有正继续优势”。这是单个动作优势函数类的限制，不等于已证明真实任务最优策略恰好具有该模式。多个动作头的最大值有额外表达能力，例如两个不同动作可以分别覆盖两个错配位置；下面的命题不能被解释为整个多动作策略不能表达任何匹配/错配模式。

**命题 7：交叉和障碍。** 固定一个动作并省略下标 a，任意两内容、两 token 的加性模型满足

$$
\widehat A(x_1,t_1)+\widehat A(x_2,t_2)
=\widehat A(x_1,t_2)+\widehat A(x_2,t_1).
$$

因此不能让两个对角位置都停止（优势不超过 margin tau），两个交叉位置都执行（优势严格超过 tau）。

**证明。** 两边展开都是 `u(x1)+u(x2)+v(t1)+v(t2)`；所需模式要求左边不大于 `2 tau`、右边大于 `2 tau`，矛盾。

例如两种内容分别偏向两类，匹配 token 时该动作优势低于阈值、两个错配位置对同一个 T 精修动作的优势都高于阈值，就需要超出上述加性头的表达。普通线性 head 读取完整 p，也不能一般实现 `p[current_token]`，因为选择概率坐标取决于 onehot。

V2 按已观察 token 选择线性 head：

$$
\widehat A(x,t)=w_t^\top\phi(x)+b_t
=\sum_j\mathbf1\{t=j\}(w_j^\top\phi(x)+b_j).
$$

每个 token 可用不同内容系数，例如选择概率向量的第 t 坐标。若 encoder 不能区分内容，token 条件化仍无法恢复信息，也不保证所有边界线性可分。

token 是实际生成的公开状态，不是 label。根按 draft token 选 head；T 后按新 token；I 后按保留 token。训练目标仍可用 training label，但 head 选择、运行特征和根的后续决策不能读取 label 或未来输出。I 后图像本身已非线性依赖 token，不能把根部加性障碍直接推广到全部节点。

每次仅执行所选组双头/单头时，注册计算保持根 `2d`、子 `d` MAC；不能先算十组再选。存储、参数量和拟合开销增加：d=100、含偏置，根 `10*(2d+2)`、两个子节点各 `10*(d+1)`，共4040参数，V1为404。缓存和访存也可能变化，MAC相同不表示总成本相同。

按各 token 的真实生成概率加权拟合，报告各组有效权重与条件数，保留V1和原静态对照。罕见 token 的有效样本有限。这项修正针对可证实的表达限制，不在实测之前宣布动态收益已建立。

## 13. 动态收益与真实费用

同一冻结生成器的固定路线净值记为 V_r，动态频率为 w_r。原五路线研究已证明

$$
J_\pi-V^*_{\rm static}=S_\pi-M_\pi-\lambda E[C_{\rm controller}],
\quad M_\pi=\sum_rw_r(V^*_{\rm static}-V_r)\ge0.
$$

S比较动态质量与同频率、但不按内容选择的静态混合，是有符号量。[R8]

**证明要点。** 动态质量加减 `sum_r w_r E[G_r]`，生成成本并入 V_r，再减控制费用。若参照 validation 选定路线而非当前真正最佳静态，同一代数成立，但混合损失不保证非负。本轮 runner 明确标注区别。

d=100 的注册费用为根200、实际child100 MAC：STOP5992、T9292、I11020、TI/IT14220。静态费用不变。validation阶段离线决定完全使用静态，可以不跑gate；先跑gate再回退，费用不能消失。[METHOD.md](METHOD.md)

对同一明确路由类，设 `q_r(H)=E[G_r-lambda C_r|H]`，加减 `E max q` 得

$$
J_{\rm gate}-V^*_{\rm static}
=E[\max_rq_r(H)]-\max_rE[q_r(H)]
-E[\max_rq_r(H)-q_{\pi(H)}(H)]-\lambda E[C_{\rm gate}].
$$

依次是可见条件选择空间、控制遗憾和费用。目标知情oracle、开始前选路线、看到中途token后的策略信息不同，不能混为同一个上界。新实验应同时报告费用下降与内容选择改善。

[逐决策运行成本与 adjoint](../ndu_recursive_running_cost_20261223/RUNNING_COSTS_AND_ADJOINT_ZH.md)进一步固定费用的时间归属：节点已知的共同成本写进当前值项 $c_s$，动作或结果相关成本写进 CE 内的 $r_{se}$，其直接导数分别为 $-\bar V_s$ 与 $-\bar V_s\gamma_s w_{se}$。当 $\gamma_s>0$ 时，把 $c$ 中的费用 $d$ 移入 CE 必须改成 $d/\gamma_s$；随机费用也一般不能用其均值替代。费用在同一递归图内延后结算，与把递归压成一个终端 CE，要求不同的条件。新说明给出路径尺度、反例与资源事件账本接口；当前固定研究价格仍按已发布训练协议执行。

## 14. 从可运行子问题走向训练与推理范式

### 14.1 先让微观生成器产生可评价的联合产物

全局效用不能补足不存在的生成能力。应先建立有真实任务覆盖的模态输入、共享条件表示和可用 decoder，并定义每种模态的监督或生成损失。文字 token 分布、连续 latent 的 flow/diffusion、音频 codec 和视频时序状态可以共存，但需要明确对齐、采样和解码接口。Flow Matching 提供连续生成路径的训练参考，Transfusion、NExT-GPT 与 Show-o2 提供不同的多模态组合方式；这些来源各自覆盖的模态和模型不相同，不构成 Hepta 全模态 NDU 已实现的证据。[P4][P5][P6][P7]

Hepta 路线应把选定的细胞动力学放进真实生成器中：encoder 产生细胞初态，群体事件和状态驱动模态 readout，后续生成显式依赖这些状态。若 Hepta 状态仅作为日志附加字段，神经网络仍按无关路径生成，就没有验证这条架构。应与参数量、训练数据、生成步骤及计算预算相匹配的普通共享 latent 基线比较。

### 14.2 全局效用与模态质量约束联合训练

令全部参数为 `eta=(phi,theta,psi,omega,alpha)`，分别包含 encoder、细胞动力学与连接、readout、decoder、控制策略。可研究

$$
\max_\eta U_0(\eta),\qquad
E[\ell_m(O_m,Y_m)]\le\epsilon_m,\quad
E[\ell_{\rm align}(O,J)]\le\epsilon_{\rm align},
$$

并同时执行路径预算与任务完成限制。监督质量约束防止为了一个乘积效用提高文字正确率而牺牲图像质量；阈值必须在看到最终评价前声明。可用拉格朗日乘子构造训练代理

$$
\mathcal L(\eta,\lambda)
=U_0(\eta)-\sum_m\lambda_m(E\ell_m-\epsilon_m)
-\lambda_{\rm align}(E\ell_{\rm align}-\epsilon_{\rm align}),
\qquad\lambda\ge0.
$$

参数上升与乘子投影更新是一种实现选择；在非凸网络中，它不自动保证可行性、全局鞍点或强对偶。平均质量约束也不表示每一输出都合格。独立评价与执行器预算检查仍各自承担职责，不能用训练损失趋稳代替。

原仿射有限树特例中，对固定输入的终端叶 `l`，令概率为 `p_eta,l`、可微质量为 `G_eta,l`、参数无关费用为 `C_l`，则

$$
\nabla_\eta J=
\sum_l\left[(G_{\eta,l}-\lambda C_l)\nabla_\eta p_{\eta,l}
+p_{\eta,l}\nabla_\eta G_{\eta,l}\right].
$$

**证明。** 对有限和逐项使用乘积法则。这也说明只传播连续像素梯度、却固定 token 或路由概率，会遗漏真实依赖。原数字实验已实施这一有限求导，不是本轮重新建立的成果。[R5]

对本轮已固定的熵终端特例，设有限路径的概率 $p_{\eta,l}>0$，风险系数 $\kappa>0$ 固定，净终端效用为 $R_{\eta,l}=G_{\eta,l}-C_{\eta,l}$。在所用代理可微的点，

$$
V_\eta=-\kappa^{-1}\log Z_\eta,\qquad
Z_\eta=\sum_l p_{\eta,l}e^{-\kappa R_{\eta,l}},\qquad
w_{\eta,l}=\frac{p_{\eta,l}e^{-\kappa R_{\eta,l}}}{Z_\eta},
$$

因此

$$
\nabla_\eta V_\eta
=\sum_l w_{\eta,l}
\left(\nabla_\eta R_{\eta,l}
-\kappa^{-1}\nabla_\eta\log p_{\eta,l}\right).
$$

**证明。** 对有限和中的概率与指数同时求导，再乘以 $-1/(\kappa Z_\eta)$。这同时覆盖状态、readout、质量与路由概率的依赖；路径费用依赖参数时也保留其导数。零概率或变化的支持需要另行处理，当前连续 floor 策略保持正支持。逐叶最小模态项在并列点不光滑；实现采用明确的并列次梯度约定，不能因此宣称处处可微。这个公式对应可微生成代理，不能把整数动作取整或实际 codec 的离散字节映射当成同一个导数。

还必须固定跨输入的聚合方式。若输入权重 $\alpha_i>0$、$\sum_i\alpha_i=1$ 与参数无关，目标 $\sum_i\alpha_iV_i$ 的梯度为 $\sum_i\alpha_i\nabla V_i$；把输入也放进同一个指数得到的 pooled 值则为

$$
V_{\rm pooled}=-\kappa^{-1}\log\sum_i\alpha_i e^{-\kappa V_i}
\le \sum_i\alpha_iV_i.
$$

Jensen 不等式给出上述关系；$\kappa>0$ 时等号要求所有正权输入的 $V_i$ 相同。pooled 梯度使用额外的输入权重 $\alpha_i e^{-\kappa V_i}/\sum_j\alpha_j e^{-\kappa V_j}$，会改变训练偏好。本轮联合更新明确优化八个条件 CE 的算术平均，pooled CE 单独列作诊断。终端折叠仍要求本文件前文的递归时钟兼容条件；这个聚合区别不消除该条件。

从有限枚举扩展到采样时，还需处理对数偏差。对独立样本 $R_1,\ldots,R_n$，令 $W_j=e^{-\kappa R_j}$、$\widehat Z=n^{-1}\sum_jW_j$。虽然 $E[\widehat Z]=Z$，通常却有

$$
E[-\kappa^{-1}\log\widehat Z]\ge-\kappa^{-1}\log Z.
$$

这是 $-\log$ 的凸性导致的上偏；归一化风险权重所得的有限样本比值梯度也不能自动称为无偏。若已知 $R\in[L,U]$，则 $W\in[a,b]=[e^{-\kappa U},e^{-\kappa L}]$。在事件 $|\widehat Z-Z|\le\varepsilon$ 上，两者至少为 $a>0$，所以由对数的均值定理，

$$
|\widehat V-V|\le \varepsilon/(\kappa a).
$$

独立、有界抽样时可令 $\varepsilon=(b-a)\sqrt{\log(2/\delta)/(2n)}$，得到至少 $1-\delta$ 的有限样本界；这里使用 Hoeffding 对独立有界和的双侧界。[P11]相关 rollout、适应性选取样本、未有界效用或按结果停止都不直接满足这个固定样本证明。当前实验完整枚举固定小树，不把该采样界冒充大模型结果。

递归近似还会沿时间传播。在相同概率、即时项和非负系数 $\gamma,\beta$ 下，熵 CE 的单调性与平移等变性给出
$|\operatorname{CE}(X)-\operatorname{CE}(Y)|\le\|X-Y\|_\infty$。
因此节点自身估计误差至多 $e_t$、后继值误差至多 $\delta_{t+1}$ 时，有

$$
\delta_t\le e_t+\gamma_t\beta_t\delta_{t+1}.
$$

逐层展开即可得到带 $\gamma\beta$ 乘积的误差预算。这只约束同一已定转移模型中的值近似；错误状态表示、未覆盖动作、模型漂移和 codec/代理差异需要各自核验，不能并入一个未经估计的小 $e_t$。

大模型无法枚举全部叶子。可对连续部分使用合法重参数化或伴随，对离散动作和事件使用相应概率梯度；重复计入同一依赖会造成偏差。一般递归 NDU 还需对逐层递归算子的敏感度传播；不能把期望奖励的普通 return 直接替换为一个任意 NDU 标签。对于光滑单调有限递归，后继信用权重为相应偏导，可能因状态与效用不同而改变。

局部 eligibility 更新可以作为这种信用传播的近似或结构化 estimator。要宣称代替完整反向传播，需要与正确参数导数比较偏差、方差、资源和任务质量，特别覆盖 first-passage、reset 和 shared encoder 的依赖。全局 Z 是效用鞅的坐标系数，一般不是参数梯度，也不等于每个细胞的信用信号。[R6]

当前实际负结果要求把“训练导数正确”和“交付目标改善”设为不同验收。归一化代理使用连续floor策略与soft feedback，部署采用count16与实际codec反馈；两者既不是同一概率律，也不是同一reward map。对每个固定checkpoint，若统一回报误差至多ε、路径TV至多τ、实际净回报跨度为D，则在固定κ下

$$
|J^S-J^A|\le\epsilon+\kappa^{-1}\log\!\left[1+\tau(e^{\kappa D}-1)\right].
$$

对各输入取均值，并对before/after各计一次误差，才能给实际增量的充分下界。完整推导及count16平手跃迁见[代理—实际传递](../ndu_soft_actual_transfer_20261223/SOFT_ACTUAL_TRANSFER_ZH.md)。这个条件没有被本次工程tolerance替代；实际输出独立评分仍保留全部负值。

### 14.3 冻结控制、联合更新与稳定性

一个可检验的推进顺序是：先冻结生成器识别可见 continuation；证明廉价控制能在固定质量与真实成本下回收费用；随后放开 readout/decoder 与控制器联合训练；最后再放开 encoder 和 HCSN 动力学，并重做状态、模型和控制误差诊断。该顺序用于定位失败来源，不限制最终统一目标。

交替训练时，生成器改变会使旧 transition、critic 和 head 失配。模型版本、特征顺序、价格与任务合同必须绑定；参数更新后重新生成训练响应，不能用旧价值宣布新模型最优。可信的 rollout 校验应观察最终真实输出，不能只看内部 Bellman 残差。小残差在数据不覆盖状态、转移模型错误或可见信息不足时仍可能产生较差策略。[R3][R4]

扩散生成的强化学习微调、随机控制微调以及冻结 backbone 的控制修正已有原始研究。[P8][P9][P10] 因此“给生成过程加入控制”本身不是新贡献。Hepta 需要用实际状态/事件语义、可验证 NDU 递归、细胞级信用和跨模态资源约束证明其具体增量。

策略正则项还必须放在已选定递归中的明确位置。[风险递归的策略接口](NDU_POLICY_REGULARIZATION_ZH.md) 推导：有限动作下，把路径费用 $\tau\log(\pi/\pi_0)$ 放进熵确定性等价，固定条件 $Q$ 时得到 $\pi^*\propto\pi_0e^{Q/\tau}$，其精确次优差是 $\tau D_{1+\kappa\tau}(\pi\Vert\pi^*)$；把平均 KL 放到确定性等价之外一般得到不同最优解。该文给出反例、合法支持和局部参数条件，供后续风险递归 actor 接入；已冻结实验仍按原仿射目标执行。

### 14.4 运行时执行实际选择

一次请求先编码并初始化细胞与预算。每个决策节点读取真实已生成状态，构造可行动作，计算或近似 continuation，执行所选细胞/模态操作，登记实耗与新产物，再决定继续或停止。最终交付的是被估值和细化的同一候选，不能评分后重新采样另一份输出。

保留必需解码与交付的预算，允许对新观测重规划。若采用 receding horizon，要声明截断终值及其误差；局部规划的最优解不能自动升级为完整时域最优。推理中通常读取冻结模型，训练参数更新属于另一条受版本控制的过程。

### 14.5 已实现的 encoder 初值—细胞—双输出梯度链

新 [初值桥接](../ndu_hcsn_bridge_20261223/DESIGN_ZH.md) 将现有数字双输出模型的 128→32→16 tanh encoder 接入两层、每层四个双状态细胞。令 $h=E_\phi(x)$，实际执行

$$
s_0=-0.2+0.1\,\operatorname{reshape}(h,2,4,2),\qquad
s_K=\Psi_\theta^K(s_0),\qquad
z_K=(\operatorname{flatten}(s_K)+0.2)/0.1,
$$

再从 $z_K$ 生成十类数字 token 概率和 64 个图像像素。这里 $\Psi$ 是原 PhaseNetwork 的逐层 sample-and-hold RK4 映射，固定四个宏步、每宏步两个子步；没有把数值映射写成精确连续流。两个生成头实际使用演化后的状态，细胞不是日志附属字段。

当前终端目标是 $E[G]=p_y(1-\mathrm{WMSE})$，属于 $r=\delta=0$ 的仿射 NDU 特例。令 $L=-E[G]$，其初态链式导数为

$$
\nabla_\phi L
=(D_\phi E)^\top\,0.1\,(D_{s_0}\Psi^K)^\top\,
\frac{\nabla_{z_K}L}{0.1}.
$$

缩放的两项来自不同接口，$\Psi$ 的轨迹仍依赖缩放后的初态。实际反向调用把两层全部终端 cotangent 交给原离散 VJP，再沿 `adjoint.initial` 返回 encoder；固定为零的外部输入权重使 `adjoint.inputs` 在此不能替代初态梯度。全 16 初态坐标和 24 个可训练 drive/coupling 坐标、真实联合 G 对 encoder/body/head 的方向导数及 2+2 分段一致性均已通过 [资格核验](../ndu_hcsn_bridge_20261223/QUALIFICATION_ZH.md)。

固定物理参数与 body 参数框下，已另推导并严格有理数核验具体步长的状态界 $\|s_{n+1}\|_P\le q\|s_n\|_P+\beta M$，其中 $q<0.995013$、$\beta<0.015944$。这是实数算术离散状态有界充分条件，不是完整非线性或反向梯度的收缩结论。[离散状态界](../ndu_hcsn_bridge_20261223/DISCRETE_STATE_BOUND_ZH.md)。

三臂训练的 [正式协议](../ndu_hcsn_bridge_20261223/TRAINING_PROTOCOL.json) 在实际 Colab train-only 成本测量后冻结：直接 MLP、固定 phase body、可训练 phase body 共享数据曝光与更新次数。九组真实训练和预先固定的独立分析已经完成：可训练 phase 相对固定 phase 的 G 平均差为 +0.001695574，三个初始化均为正；相对直接 MLP 的平均差为 −0.001288884，保留两负一正。全部九组选择最后一个预定 epoch，不能据此宣布收敛或全局最优。[完整结果与原件](../ndu_hcsn_bridge_20261223/TRAINING_RESULTS_ZH.md)。

这个实际增量是合法动力学参数参与全局终端 G 的优化。当前逐样本 phase 的执行费用很高。新的批量forward已按固定协议通过48组实际权重、16组边界状态、276个channel点和16个非法输入检查，完整轨迹／无损归档也经独立reader复核；实际状态最大绝对差1.78e−15，64步边界用例最大2.84e−14，均在事前容差内。匹配的54对Colab计时现已完成并独立复核：batch32/128每行吞吐分别为原标量的11.765/31.196倍；batch1慢90.1192%。全部18对/批量、6组预热、完整轨迹及环境均保留；API内校验、复制、RK4和读出计入计时，不能推断VJP、优化器或完整训练同比提速。[批量forward实测](../ndu_hcsn_vectorized_20261223/RESULTS_ZH.md)。固定步数和固定偏好仍不能代替一般递归 NDU 或动态 portfolio 的联合训练。四模态原网络还带有 28 维动作/反馈/预算/mask 上下文，后续接入应保留该输入及其 VJP。[实际四模态接口](../ndu_hcsn_bridge_20261223/FOUR_MODAL_CONNECTION_ZH.md)。

批量反向随后已完成单独标识的第二次 Colab 资格：64组kernel、48组完整桥接、204个差分方向，全部1,901逻辑case与816个目标点积由root独立核验通过。原标量trace与批量VJP最大绝对差为7.1054e−15，Richardson最大scaled error为4.9486e−11；完整原件已发布，第一次环境替换导致的原包丢失仍单独保留。该结果关闭固定接口的批量反向数值子项，不给出训练提速结论。[VJP实际结果](../ndu_hcsn_vectorized_20261223/VJP_RESULTS_ZH.md)。

对本固定物理 profile，另有 [实数 RK4 可逆性界](../ndu_hcsn_bridge_20261223/INVERTIBILITY_AND_REPRESENTATION_ZH.md)：小步长下每个保持驱动的子步可由压缩映射逆解，逐层顺序允许反向解出所有16个保留状态。它说明理想状态变换本身不必丢失额外信息，但没有保证既定有限 encoder 家族能表示该逆映射、训练易于优化或浮点实现全域单射。

熵风险递归的后续联合训练接口已逐项推导：每个动作内部使用风险倾斜分支权重，动作层使用最优softmax权重，把token概率、状态VJP、费用和prior的导数一起送回初值与body。精确最优actor的概率导数可以相消；近似critic、受限actor或仅冻结网络权重时不能自动删去该项。该接口及小风险系数的稳定改写见 [NDU生成器梯度](NDU_GENERATOR_GRADIENT_ZH.md)，它没有改记已有实验的目标与完成范围。

## 15. HIA 的用途与边界

HIA 有用的前提是它把已经固定的模型语义变成正确且可测的执行。当前历史实验实际证明的是原生选择器驱动神经输出，与参考 greedy 轨迹一致；当时 encoder、actor 和 generator 仍由 Torch 执行，观察路线全部为 T→STOP。[R5] 本轮 Python 控制实验也不能仅因仓库存在 HIA source 就宣称全模型已经原生化。

本轮随后完成了新 Q24/u32 原生选择器的直接编译、限定机器语义核验和实际生成接入；五组同进程性能实验又覆盖了 3,823×3 条首轮 HIA 路径及三轮重复。所有动态路径字节一致，独立核过 18,660 次首轮原生决策的全部 ABI 参数。实际墙钟显示 HIA 比预备 NumPy 版本多耗时 8.4572%，而一次参数准备使 NumPy 相对 raw 实现快 7.398593 倍。这把当前已闭合的正确接入与尚未建立的速度优势分开了。[完整性能与语义结果](inference_benchmark/RESULTS_ZH.md)。

| 数学对象 | HIA/运行时所需算子与状态 | 具体核验对象 |
| --- | --- | --- |
| Encoder 与初态 | 张量输入、mask、模型版本、细胞初值 | 与参考表示、缺失模态和初态一致 |
| 连续细胞演化 | 有单位的时钟、积分、噪声流、阈值/reset | 步长收敛、事件顺序和重放 |
| 模态生成 | 条件 readout、采样、decoder 与设备操作 | 真正生成的 token、音频、像素、帧 |
| Continuation | dot product、递归核、条件矩与稳定求解 | 单位、轴、数值误差和支持域 |
| 动态 portfolio | mask、head 索引、argmax/QP、停止 | 真实当前状态、平局规则与选中动作 |
| 路径预算 | 预留、实际扣费、释放与终结 | 所有实际调用费用和可完成路径 |
| 学习信用 | 敏感度/概率估计器、eligibility、投影 | 与正确导数的关系及更新后的任务质量 |

本轮 token bank 很适合先迁移：从当前 token 取得一组系数，执行根两个或子一个 dot product，再应用阈值和预算。需要比较 raw score、动作、阈值边界、路线、随机流、最终产物与账本。不同归约顺序可能在接近零时改变动作，所以“分数差很小”不足以声称决策等价。合法模型输入的验证与 bank 访存也应计入墙钟测量。

张量、设备调度、随机数、数值精度、反向/伴随、checkpoint 和版本管理分别需要运行证据。语言本身不能让错误的协方差变正确，不能为不可识别的状态补充标签信息，也不提供非凸全局最优保证。它在本路线中的作用是固定执行语义、让费用优化可实际测量，并建立可核验的训练/推理组合；每个性能主张仍须由具体实现承担。

## 16. 对原目标可以作出的判断

encoder 初值、Hepta 局部动力学、全局递归 NDU 和动态 output portfolio 可以放进同一个信息受限、资源受限的随机生成控制模型。其数学构成可以逐步求解和验证，也能形成共同训练与反馈推理的接口。Merton 型闭式只在已声明的漂移、协方差、效用、约束和价值函数条件下成立；一般任务应使用有限递归、受约束近似控制或经过校验的数值求解。

当前已有证据支持小型数字双输出的联合效用训练与部分执行语义；原动态策略的实测负结果要求保留最强静态对照。本轮冻结 continuation 和 token 条件化针对可定位的信息利用与表达瓶颈。即使它们胜过静态，也只闭合该冻结生成器、任务、动作类和费用协议下的子问题；四模态质量、一般递归 NDU、HCSN 微观生成与信用、规模训练、设备执行和独立泛化仍需要自己的可复现实验。

模型应在“预测下一步真实改善、实际执行、输出独立评价”这条闭环上取得进展。更多求解器、文档、调度时间或连续运行时长本身不构成上述条件的证明。这里列出的是可实施范式、已有证据及可验证命题，没有将全部研究目标登记为完成。

## 参考依据

### 仓库固定快照与本轮源码

以下 R1–R13 均指向已核对存在的 `c11481263abbf48c01b4b5ae5c928df5b2810f0b` 文件。历史研究和当前 main 不应互相代替；本轮源码以同目录的冻结协议和发布回执为准。

- [R1]：原始仿射 NDU、偏好形成、熵扩展及参数梯度语义桥。
- [R2]：Merton 资源控制、时间份额、二次 Hamiltonian、约束解和误差条件。
- [R3]：可见 refinement 信息、条件选择价值和误判遗憾。
- [R4]：状态压缩、模型误差、递归控制与硬预算。
- [R5]：真实数字双输出联合训练、全部静态对照、HIA 执行与负结果。
- [R6]：NDU/FBSDE 的单位、条件矩、鞅坐标、层级及学习接口规格。
- [R7]：有限一般递归 NDU 的隐式求解与单调性实现。
- [R8]：五路线真实费用与内容适应性的严格代数分解。
- [R9]：HCSN QVI 研究模型源码。
- [R10]：连续时间运行规划与不同时间单位的边界。
- [R11]：稀疏 Hepta Neuron 执行、homeostasis 与 eligibility 的实际语义。
- [R12]：塑性统计、调制和投影更新接口。
- [R13]：已有联合完成条件、有限活动跳扩散 NDU、指数跳风险、有限误差传播与概率/路径参数梯度。
- [METHOD.md](METHOD.md)、[fit_policy.py](fit_policy.py)、[numpy_model.py](numpy_model.py)、[runner.py](runner.py)、[PROTOCOL.json](PROTOCOL.json)：本轮冻结生成器 continuation 的实际目标、费用、拟合、状态转移和评价协议。

### 原始研究来源

- [P1]：Robert C. Merton，1971，*Optimum Consumption and Portfolio Rules in a Continuous-Time Model*，Journal of Economic Theory。引用其动态随机控制结构，不移植未经证明的金融状态等价。
- [P2]：Darrell Duffie、Larry G. Epstein，1992，*Stochastic Differential Utility*，Econometrica。引用递归随机效用背景，具体适定性仍按所选 driver 分析。
- [P3]：Fan Bao 等，2023，*One Transformer Fits All Distributions in Multi-Modal Diffusion at Scale*，ICML。UniDiffuser 的多模态联合/条件生成。
- [P4]：Chunting Zhou 等，2025，*Transfusion: Predict the Next Token and Diffuse Images with One Multi-Modal Model*，ICLR。共享模型中的文字与图像生成。
- [P5]：Shengqiong Wu 等，2024，*NExT-GPT: Any-to-Any Multimodal LLM*，ICML。编码器、适配器和多模态生成解码器组合。
- [P6]：Yaron Lipman 等，2023，*Flow Matching for Generative Modeling*，ICLR。连续生成路径的训练方式。
- [P7]：Jinheng Xie、Zhenheng Yang、Mike Zheng Shou，2025，*Show-o2: Improved Native Unified Multimodal Models*，NeurIPS。自回归与 flow 的文字、图像和视频组合；不据此声称音频也已覆盖。
- [P8]：Kevin Black 等，2024，*Training Diffusion Models with Reinforcement Learning*，ICLR。生成轨迹的强化学习微调。
- [P9]：Yinbin Han、Meisam Razaviyayn、Renyuan Xu，2025，*Stochastic Control for Fine-tuning Diffusion Models: Optimality, Regularity, and Convergence*，ICML。其具体控制与正则化假设不能自动扩展为任意全模态 NDU。
- [P10]：Tong Yang 等，2026，*Diffusion Controller: Framework, Algorithms and Parameterization*，ICML。冻结生成骨干和轻量控制修正的已有研究；不把该基本想法重复登记为本轮首创。

- [P11]：Wassily Hoeffding，1963，*Probability Inequalities for Sums of Bounded Random Variables*，Journal of the American Statistical Association，58(301):13–30。仅用于独立有界抽样的有限样本概率界。

[R1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/continuation_theory/NDU_SEMANTIC_BRIDGE_ZH.md
[R2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/continuation_theory/MERTON_RESOURCE_CONTROL_ZH.md
[R3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/continuation_theory/REFINEMENT_IDENTIFIABILITY_ZH.md
[R4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/conditional_bridge_20261219/MODEL_AND_STATE_ERROR_ZH.md
[R5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/joint_control_digits_20261220/REPORT_ZH.md
[R6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/docs/learning/NDU_FBSDE_SPEC.md
[R7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/conditional_bridge_20261219/discrete_recursive_20261220/finite_ndu.py
[R8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/joint_control_digits_20261220/FIVE_ROUTE_COST_AND_ADAPTIVITY_ZH.md
[R9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/codex-rs/hepta-neuron/src/hcsn_qvi.rs
[R10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/codex-rs/hepta-neuron/src/continuous_time.rs
[R11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/codex-rs/hepta-neuron/EXECUTION.md
[R12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/codex-rs/hepta-neuron/src/plasticity.rs
[P1]: https://www.sciencedirect.com/science/article/abs/pii/002205317190038X
[P2]: https://people.bu.edu/lepstein/files-research/SDU1992.pdf
[P3]: https://proceedings.mlr.press/v202/bao23a.html
[P4]: https://proceedings.iclr.cc/paper_files/paper/2025/hash/12678c3948153f4bc391f51e2082bd6e-Abstract-Conference.html
[P5]: https://proceedings.mlr.press/v235/wu24e.html
[P6]: https://openreview.net/pdf?id=PqvMRDCJT9t
[P7]: https://proceedings.neurips.cc/paper_files/paper/2025/hash/43e8fd8b9581faa71a6a61602bc28435-Abstract-Conference.html
[P8]: https://proceedings.iclr.cc/paper_files/paper/2024/hash/14f75513f0f1ca01de1e826b52e6b840-Abstract-Conference.html
[P9]: https://proceedings.mlr.press/v267/han25g.html
[P10]: https://proceedings.mlr.press/v306/yang26bk.html

[R13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/THEORY_ZH.md

[P11]: https://doi.org/10.1080/01621459.1963.10500830
