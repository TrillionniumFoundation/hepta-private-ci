# 从初始编码到递归 NDU 控制：多模态输出组合的可实现结构

## 结论与证据

这条路线思想上成立。可实现的定义是：**带有持久条件状态、联合终端效用和预算约束的多模态随机控制问题**。encoder 提供初始条件，每个模态保留真实生成状态与解码器，NDU 对整个组合及其生成路径赋值，控制器选择动作、计算分配和停止时机。Merton 的动态规划方法提供数学参照；金融财富模型的闭式持仓不能未经推导直接移植。

本稿给出两个本轮推导：独立时钟与线性资源分配下的 Hamiltonian 顶点性质，以及正核递推的误差传播界。前提、数学结论与实际工程范围分别写明。

冻结时的产品提交 [8dc51c1](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8dc51c187491cdb2c154389ac04361c04db5a2d4) 追加了来自实际多模态树的 affine Rust 回归，新叶尚待整 crate 门。此前 [bc7ebc9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bc7ebc950fca2f5078a646975758d7dfb5c17eee) 保存另一次 176/176 的实际通过结果。Q3 源包已在 [691056d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/691056d3b2f6b374dae3189dce31f0d44378c44c) 冻结，正文不提前认定它成功。

Q1 的完整 CE 差值区间为负，原门 HOLD；120 原件和独立读取验收见 [65af9ec](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/65af9ec0dad6cde1b18cea100cf9323562965a93)。Q2 继续修复固定文字特征的 head 仍失败，精确仿射域存在盒约束矛盾；两份原 feature 的独立证明、完整诊断和 H2 算术见 [b889f76](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b889f76b87b32d1c1eb54622ad3952f77552381b)。该结论不替代尚未建立统一浮点误差界的一般实际 F32 排除。

当前基准是 16 个短场景、8 train/8 development-eval 的损坏模态条件修复。文字输入是部分字符遮盖的同 caption，历史 eval 已反复查看；自然总体、缺失文字输入的理解和大模型规模表现仍需独立实验。

## 1. 编码初值与完整状态

令可用输入及其掩码为 \(x,m_{\rm in}\)，输出需求为独立的 \(m_{\rm out}\)。定义

\[
c=E_\phi(x,m_{\rm in}),\qquad
S_0=(c,h_0,o_0,B_0,t_0,d_0),\qquad dc_t=0.
\]

\(h\) 是动态公共状态，\(o\) 是已生成内容，\(B\) 是剩余预算，\(t\) 是共同物理时钟，\(d\) 包括 decoder 内部状态、合法动作和完成标记。必要时加入充分历史或 belief，使下一步的条件分布在声明状态下闭合。输入是否存在与输出是否被请求必须分别表示。

把 \(c\) 作为静态坐标保留，整个系统仍由初值驱动。大模型可以用持久 cross-attention memory 或只读 context buffer 实现，让每一步继续查询输入语义，同时保留动态反馈 \(h\)。只用低维最终动态状态承载全部条件会产生结构性信息瓶颈。

Q3 的最小改动是文字每次真实调用 head(c, sigma)，其他模态继续用 h；创新变换仍由原 head 执行。它有独立路由版本，不能用相同权重 SHA 冒充功能不变。模型标识须结合布局、完整源码和运行时数值契约解释。

当前 H2 结构给出可检验的条件推导：初始与首生成步骤原本都读取 \(h_0=c\)，所以首输出、真实反馈、八个 \(h_1\)、actor 概率、整数 counts 和费用保持；第二步文字改变后已无第三步读取其反馈。若同一 context 的三个根文字输出都正确，则 73 条叶路径文字均正确。实际仍需 fresh 原字检查与原 CE∧B 接受门。H≥3 必须另行分析后续反馈。

## 2. NDU 应覆盖联合生成路径

给定生成参数 \(\theta\) 与适应性控制 \(\pi\)，有限递推可写为

\[
U_N=G(c,o_N),\qquad
U_k=\mathcal R_{S_k,a_k}\!
 \left(\mathcal L(U_{k+1},\Delta W_k,C_{k+1}\mid\mathcal F_k)\right).
\]

成本日期、条件创新和 continuation 须共同记录；边缘收益分布不足以恢复创新配对或 \(Z\)。已支付费用只扣一次，未来未知成本保持未知。

Brownian profile 为

\[
dX_t=b_\theta(t,S_t,a_t)dt+\sigma_\theta(t,S_t,a_t)dW_t,
\quad dY_t=-g(t,S_t,Y_t,Z_t,a_t)dt+Z_t^\top dW_t,
\quad Y_T=G(c,o_T).
\]

\(Z\) 是效用的创新暴露，不是 embedding 或权重梯度。token、模态启动、reset 与 STOP 还需要离散或跳跃控制。连续扩散是某些生成过程的描述，不能统一替代所有模态语义。

在适当的可测性、可解性、比较条件下，且策略允许按状态拼接，光滑 Markov 值函数满足（此处把共同时间 t 作为外部变量，生成元只作用于其余状态坐标，不再次微分时钟；自主增广写法则将时钟导数收入生成元并删除外部时间导数）

\[
0=v_t+\sup_{a\in A(S)}
 \{\mathcal L^a v+g(t,S,v,(\sigma^a)^\top Dv,a)\},
 \qquad v(T,S)=G(c,o).
\]

停止可加入障碍条件，预算、合法输出及完成约束进入可行动作集。不光滑情形需适当广义解；小的神经残差本身不是经典解存在证明。

固定参数 entropic CE 是特定二次 Z driver；当前 affine driver \(-\beta Y+\kappa^\top Z+r\) 是另一 profile。CE 的实现在数学上不能替代一般 NDU。连续模型、离散、critic 和真实 owner 的误差需要各自证据，未测项不能填写零。

## 3. “组合”必须有真实的资源动力学

应区分三类变量：离散动作概率 \(\pi(a\mid S)\)、同时运行的各生成过程速率 \(u_j\)、任务质量的偏好系数。随机选择一个 head 不等于同时向多个生成过程投入算力；允许模型自行选择评分权重也不能代替按固定任务目标优化输出。

设第 j 个生成过程的内部时间为 \(\tau_j\)，物理时间 t 下 \(d\tau_j=u_jdt\)。在独立 Brownian 时钟假设下，其单位内部时间 drift/diffusion 转为

\[
dX_t=\sum_j u_j b_j(S_t)dt+
     \sum_j\sqrt{u_j}\,\sigma_j(S_t)dW_t^j,\qquad
dB_t=-\sum_j c_j(S_t)u_jdt.
\]

因此把 drift 和 noise 都乘 \(u_j\) 会改变方差规律。ODE flow 对应零 diffusion，离散 token 则可用事件率/跳跃核。不同生成算法的“第100步”也不能直接当共同时间；需记录实际耗时、预算及各自内部进度。

### 命题 A：独立时钟的线性分配不会自动导出内点分散

固定 \((t,S,v,Dv,D^2v)\)。假设：

1. \(u_j\ge0,\ \sum_j u_j\le U\)，没有额外并行下限或切换成本。
2. 各 \(W^j\) 独立，\(b_j,\sigma_j,c_j\) 不依赖 u；预算坐标计入 b。
3. driver 为 \(r_0(S)+\sum_j u_j r_j(S)-\beta(S)y-\eta(S)\|z\|^2/2\)，其中 \(\eta\ge0\)。
4. 讨论的是上述光滑 HJB 的瞬时 Hamiltonian；可达性和边界满足相应控制条件。

此时

\[
H(u)=H_0+\sum_j u_j A_j,\quad
A_j=b_j^\top Dv+\tfrac12{\rm tr}(\sigma_j\sigma_j^\top D^2v)
+r_j-\tfrac{\eta}{2}\|\sigma_j^\top Dv\|^2.
\]

证明：独立时钟给 diffusion block \(\sqrt{u_j}\sigma_j\)，其协方差为 \(\sum_j u_j\sigma_j\sigma_j^\top\)；\(Z_j=\sqrt{u_j}\sigma_j^\top Dv\)，故二次风险项也是 u 的线性函数。代回 Hamiltonian 即得上式。线性函数在该紧单纯形上有顶点最大值：若所有 \(A_j<0\) 则取零速率；若最大值为正，可把全部 U 投入任一最大系数方向；并列时存在等价混合。证毕。

这并不要求整条轨迹只生成一种模态：\(A_j\) 随状态变化，最优动作可随时间切换。它说明单凭“多模态＋风险厌恶＋资源比例”不能推出一个严格内点的最优组合。

需要内点并行配置时，应有可解释的结构，如单位算力收益递减、各模态吞吐上限、明确完成下限、同步/切换代价，或共享随机驱动产生的交叉协方差。若另加固定 \(\kappa^\top Z\)，它通常含 \(\sqrt{u_j}\) 项，已超出命题 A 的 driver；不能把当前 affine profile 的结论未经重算移入此命题。

Merton 的财富动态中风险暴露与持仓线性、协方差随持仓二次变化，自融资和财富效用结构决定其最优持仓方程。本模型的计算预算一般只被消耗，质量不会自动给预算带来可交易回报，必须从各模态真实 dynamics 推导对应 Hamiltonian。[Merton, 1971](https://www.sfu.ca/~kkasa/Merton_71.pdf)

## 4. 有限精确控制与共享网络之间的距离

固定 decoder、有限状态和可行动作集合后，可以求精确 DP 或约束有限控制解。共享网络参数 \(\theta,\psi\) 同时限制许多状态上的动作和输出，通常不对“逐状态选择最优动作后再拼接”闭合。因此有限树最优值是该固定控制域的参考，不能直接宣称存在同样最优的共享网络权重。

当前 fixed-feature 盒约束矛盾就是一个具体的表示域限制。Q3 增广了初始语义坐标，改变可表达函数；其价值在于针对实际失败机制修改模型，而不是把有限优化器的成功数字转写成神经网络最优性。

### 命题 B：正核递推的误差按深度传播

对已有 affine 离散 profile，设已知步长 \(\Delta>0\)，\(p_i\ge0,\sum p_i=1\)，\(E[\Delta W]=0\)，\(E[\Delta W\Delta W^\top]=\Delta I\)，\(\beta\ge0\)，且每个 \(1+\kappa^\top\Delta W_i\ge0\)。令 \(\xi_i\) 为扣除该右端费用后的 continuation，则

\[
Z=\frac{E[\xi\Delta W]}{\Delta},\quad
U=\frac{E[(1+\kappa^\top\Delta W)\xi]+\Delta r}
        {1+\beta\Delta}-C_{\rm left}.
\]

等价权重 \(p_i(1+\kappa^\top\Delta W_i)\) 非负且总和为1，故该 backup 对 continuation 单调，sup norm Lipschitz 常数为 \(d=(1+\beta\Delta)^{-1}\le1\)。费用固定时不影响该差值界。

同参数 entropic CE 也单调且平移等变，因此为1-Lipschitz：若 \(\|\xi-\zeta\|_\infty\le e\)，由 \(\zeta-e\le\xi\le\zeta+e\) 及平移等变可得 \(|CE(\xi)-CE(\zeta)|\le e\)。动作最大化保持统一 Lipschitz 上界。

令真实有限 Bellman operator 为 \(T_k\)，常数 \(d_k\) 为其各动作、状态的统一上界。若实际有已建立的残差界
\(\|\widehat V_k-T_k\widehat V_{k+1}\|_\infty\le\epsilon_k\)，以及终值误差 \(\delta_N\)，则

\[
\|V_0-\widehat V_0\|_\infty
\le \sum_{k=0}^{N-1}\left(\prod_{j<k}d_j\right)\epsilon_k
 +\left(\prod_{j<N}d_j\right)\delta_N.
\]

证明：三角不等式给 \(e_k\le\epsilon_k+d_ke_{k+1}\)，逐步展开。若可以实现对 \(\widehat V\) 的精确逐状态贪心策略且使用同一模型，其值函数对 \(\widehat V\) 有相同误差界，所以该策略相对有限域最优值的损失至多为右侧两倍。近似贪心、模型误差、不可实现共享参数策略须另计误差项。

该命题不把均方训练 loss 换成 sup norm 上界，也不创造当前缺失的 critic、连续近似和 owner 误差数值。一般非线性 g 的稳定性需另作条件分析；负倾斜权重不能沿用此正核论证。

## 5. 训练与推理的分工

一次推理应冻结生成模型与控制器版本。encoder 形成只读 c，控制器根据当前共同状态选择生成、等待或 STOP；每个动作返回真实新输出、状态变化、耗时和费用。NDU critic 评价 continuation 并分配资源，输出组合在任务完成或预算边界结算。跨模态一致性属于联合终端效用或过程约束，不能仅把四个独立 loss 加在一起就宣称已经得到联合模型。

训练则改变未来可用的模型及控制器，至少包括三个可分开诊断的部分：

1. 学习 \(E_\phi\) 与各生成 drift/head 的条件表示和真实内容能力。
2. 学习 \(V_\omega,Z_\omega\) 的递归效用与条件创新关系，用精确小树、解析 profile 和实际保存轨迹作独立锚点。
3. 学习或编辑控制器 \(\pi_\psi\) 与生成参数 \(\theta\)，以全局初值效用为目标，在独立固定质量约束和资源条件下验收。

可用的训练信号包括联合任务监督、flow/discrete-flow 生成目标、BSDE/Bellman 一致性残差，以及真实任务效用。它们分别解决不同问题；仅训练 critic 不能自动提高 decoder 的表达能力。对离散动作可使用条件策略梯度，对可重参数化的连续路径可用路径梯度；权重空间编辑可作为某些结构化子问题的候选生成器。

当前直接编辑 inner step 与 Q3 零权重改路由均不意味着整个系统不再需要 BP。已用 encoder 和 seed 的学习成本、候选失败、真实重建及验证时间必须计入训练效率比较。即使未来无 BP 的局部编辑可行，也仍需比较同数据、同目标、同硬件和相同质量的端到端成本。

### 接受门需要符合真正目标

旧 strict-all-B 要求每个有界模态均严格提高。如果某一分量已经达到1，后续任何候选都不可能继续满足该条件。该障碍有直接反例与上界证明，不能用更长优化迭代消除。当前 Q3 仍使用冻结的原门，其结果不得改写。

后续独立协议应直接表达用户目标：

\[
\max_{\theta,\psi} U_0(\theta,\psi)
\quad\text{subject to}\quad
Q_{j,c}(\theta,\psi)\ge \ell_{j,c},\quad
{\rm Cost}\le B_0.
\]

这里 floor 的含义必须先确定：逐路径约束、每个 context 的条件均值、总体均值或风险约束并不相同。总体均值改善不能保证最弱 context；旧分布下质量通过也不能代替新策略实际分布的验收。阈值、输出需求、评价器及代价应在新候选前冻结，保留原失败历史。

可靠的有限比较可继续使用新旧 NDU 外向区间分离与每个明确 floor 的有效下界。实际自然总体保证需要额外统计假设、样本和未参与方法选择的 final test；反复查看的8个 development-eval 不应继续承担这种角色。

研究次序应由已发现的误差源决定：先确认 c 保持是否跨过本次表示障碍，再验证独立输入/输出 masks、全模态覆盖、质量 floor、长于两步的反馈稳定性，随后扩大真实数据与模型。只有数值和工程链已有一致语义后，才比较不同 g 与不同训练器。

## 6. 与已发表生成技术的关系

现有生成方法可提供真实 forward process，但没有替本项目解决 NDU 控制或预算问题。

- [OmniFlow, CVPR 2025](https://openaccess.thecvf.com/content/CVPR2025/papers/Li_OmniFlow_Any-to-Any_Generation_with_Multi-Modal_Rectified_Flows_CVPR_2025_paper.pdf) 的多流 rectified-flow 结构提供 text/image/audio 条件生成的参考。可研究将独立的资源时钟与联合效用控制接到多流生成状态上；本仓当前小模型尚未实现其规模或性能。
- [Self-Supervised Flow Matching for Scalable Multi-Modal Synthesis, ICML 2026](https://proceedings.mlr.press/v306/chefer26a.html) 将表示学习与 flow 生成联系起来，对 encoder 与 forward 联合学习有启发；不能由论文结果推出本项目的控制收益。
- [Unified Discrete Flow Matching, ICML 2026](https://proceedings.mlr.press/v306/susladkar26a.html) 的统一理解/生成框架说明离散流也可成为研究载体。task adapter 的职责与 NDU 资源控制器仍须分别定义。
- [Generative Flows on Discrete State-Spaces, ICML 2024](https://proceedings.mlr.press/v235/campbell24a.html) 给出连续时间离散状态生成流的原始研究，可用于认真定义 token 的事件过程；其具体实验领域不能直接当成全模态大模型证据。

上述2026论文的引用以 PMLR 正式出版记录为准。本稿查阅到官方摘要与已列方法片段，未声称完成这些论文的全实验复现。递归偏好的背景见 [Duffie–Epstein, 1992](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)；本项目的一般 driver、Hepta cell 控制与数值实现仍需自身定义和证明。

## 7. HIA 的实际作用与实现边界

HIA 可优先承载计算语义明确的控制层：不可变 context 的所有权、状态与 buffer 生命周期、预算扣账、成本日期、固定数值 profile、合法动作验证，以及经过资格验证的局部算子。它能使“同一份初值如何进入每次 forward”成为可核对的数据流，也有利于跨 cell 传递紧凑状态与版本绑定。

当前审到的 HIA catalog/backend 以 scalar integer/bool、所有权、buffer 和调用能力为主；已取得的特定 Linux x86 VM/native 资格结果不包含完整 F32 tensor、自动微分或 GPU 训练链。因此不能把语言采用本身视作实现全模态大模型或训练提速的证据。后续应逐算子建立原生与参考数值关系，再测性能和完整模型集成。

建议共同接口如下。名称是本文提出的契约，不冒称已经在 HIA 中实现。

| 记录 | 必须表达的内容 |
| --- | --- |
| EncodedContext | 输入身份、独立输入mask、时间对齐、只读c及dtype/layout |
| GenerationState | context引用、动态h、各模态decoder状态、已生成输出、剩余预算/时钟 |
| ControlAction | 合法模态、内部速率/事件、启动或停止、版本化控制参数 |
| StepObservation | 实际输出、条件创新与概率、状态变化、费用发生日期、耗时 |
| UtilityProfile | g或离散backup版本、Y/Z语义、数值舍入、误差未知项 |
| ModelBundle | 权重、路由、encoder/decoder源码、布局与实际数值运行环境 |
| TrainingDecision | 固定目标/floors、真实新旧效用、完整候选、保留或回滚身份 |

Hepta Neuron/Cell 可按这些接口组成多模态生成与控制网络。cell 的局部改进必须最终影响共同任务的 NDU 并经过固定约束；分布式工作量、去中心化共识与全局学习收益是不同命题，需要各自可观察结果。不能仅用局部 loss 下降或 receipt 数量代替系统学习收益。

当前可以交付的是逐步可验证的研究闭环：定义状态与目标，推导可检验结论，真实执行候选，保留成功与失败，依据反例修改表示或控制方法，再提交源码与完整数据。完整大模型训练、一般递归 g、长期多模态反馈、未污染 final test，以及 HIA tensor/GPU 能力仍是实质研究和工程距离。

