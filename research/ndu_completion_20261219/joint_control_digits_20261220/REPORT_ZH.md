# Hepta Neuron：联合输出生成、NDU 训练与动态资源分配
## 全仓进度核对、数学定位、实际训练和 HIA 执行报告

日期：2026-12-20，America/New_York。实验标识：joint_control_digits_20261220。固定主线快照：dd25ea192c1be82044066706d38d894f74865ee6。既有研究起点：977189be6495ef5b37a38c36f95468c7484183e6。实验与归档源码固定于 0ea3651c1c4378c6fdd723f74893cbb988daf163；本文件及绘图是随后对冻结结果的报告增量。

## 1. 判断与本次实际完成内容

提出的方向在数学和工程上可行：把多模态输入编码为共享生成状态，使各输出 Cell 在同一任务、同一候选内容和同一资源账本下演化，用全局效用决定下一步生成、细化、校验和停止；训练时让该目标同时影响 encoder、生成器和控制器的参数。它应成为一个受约束的联合生成与停止问题。Merton 的动态最优化结构可以借用，金融资产权重的闭式解需要重新证明适用条件。

本次完成了完整主线树枚举、关键产品调用链核对、既有理论和实验的进度审阅，并新增真实共享 encoder、数字文本与图像双输出生成器、动态 actor 的联合训练。三 seed、四训练分组、360 个固定测试图像上的结果支持一个有限结论：当前原仿射 NDU 目标可以共同训练表示和输出参数，联合训练比本实验的监督加控制器对照有更高的期望净效用。三个 seed 的联合 NDU 组各有 15,735 个参数坐标实际变化，冻结组也核对为没有越界更新。

同时，12 个已训练动态策略全部输给各自用验证集选择的静态路线。联合组平均 J 从监督对照的 0.547006 提高到 0.565405，但同一个联合模型直接采用静态 T 路线得到 0.583673。因而本轮支持“联合训练有收益”，尚不支持“动态分配优于静态执行”。像素误差也有所变差，完整保留这一权衡。

HIA 原生选择器已真正驱动 8,628 次生成轨迹，共 17,256 次选择调用，与已保存 greedy-actor 输出在 token、像素、路线和线性层 MAC 上全部一致。观察到的真实路线全部为 T→STOP。这闭合了特定选择器与当前神经模型的执行衔接，没有闭合 HIA 全模型训练、真实四模态质量、一般递归 NDU 或 ordinary Agentd 产品集成。

## 2. 全仓审计范围与主线实际状态

完整枚举固定 main 的根及全部 23 个一级目录，所有递归树结果均未截断；root 有 56 个直接条目。另审阅研究分支相关源码，并对 15 个关键 Rust 文件及既有研究总报告做 Git blob 核对。详细路径与身份见 [repo_audit_manifest.json](repo_audit_manifest.json) 和 [repo_audit_notes.md](repo_audit_notes.md)。

| 主线结构指标 | 核对值 |
| --- | ---: |
| Blob 路径 | 12,636 |
| Tree 路径 | 1,671 |
| 当前树逻辑字节 | 176,528,579 |
| Rust 源码 | 6,918 |
| HIA / Hepta 扩展名文件 | 0 / 0 |
| Cargo workspace 显式成员 | 190 |
| 名称含 hepta 的成员 | 52 |
| main 下 research blob | 8 |

这是一轮完整结构审计和任务相关源码审查，不能表示已逐行验证全部 12,636 个文件，也未穷尽约 5,800 个历史分支。没有用文件数量或文档数量推断产品完成度。

| 组件 | 实际已实现 | 与用户目标的差距 |
| --- | --- | --- |
| main modality_portfolio | 比较外部给定效用、固定 MAC profile、最多两次 refinement、真实确认合同 | 不学习联合生成转移、不求真实媒体 Bellman、不执行生成 kernel |
| main recursive | 有限时域标量零噪声递归 | 不是已训练的随机 FBSDE |
| 研究 generation_completion | 给定有限模型上的反向归纳、完成与预算控制 | 不是自然媒体的学习型转移；边界为 256 states、budget 4096、horizon 32 等 |
| shared_encoder / Cell | 一次编码共享、Cell 模型与权重绑定、admission / receipt / recovery 基础 | 普通 CLI 示例为 IdentityEncoder，尚未贯通原始四模态 learned encoder |
| intelligence_product | 同次候选效用评价与记录；消费 SparseConfig / SparseTick | supplied sparse 信号不能代表实际神经模型 forward |
| Agentd composition | provider trait、owner、runtime、ingress 边界已存在 | 默认 provider / runner 为空；真实普通产品装配仍缺 |
| native generation V2 | 成功 Refine 后封存同一个候选 | 普通入口每步 intelligence/context binding、内容状态和真实成本未完成 |
| native CLI | 明确拒绝未装配的 output-generation 与 intelligence/context 组合 | 应完成衔接后解除限制，直接删除 guard 不能闭合链路 |
| 独立 HIA 候选 | 产品迁移分支及研究控制核 | 不等于 main 已全量 HIA 化 |

来源：[固定 main](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/dd25ea192c1be82044066706d38d894f74865ee6)、[modality_portfolio.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-ndu/src/modality_portfolio.rs)、[recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-ndu/src/recursive.rs)、[研究起点](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/977189be6495ef5b37a38c36f95468c7484183e6)。

研究增量持续推送在 research/ndu-completion-control-20261219-ec2b；对应既有 PR #8660。未把这条包含大量其他改动的分支直接合入 main。审计快照中的 HIA product PR #8733 仍为独立 draft 候选。既有 native 验证中的四个不同 timeout 尚无修后通过记录，本次机制实验通过不能替代那些产品测试。

## 3. 原构想怎样成为明确的模型

### 3.1 Encoder 产生的是有信息的生成初态

设输入 x 包含文字、声音、图片、视频及其缺失模式。共享表示 h=Eψ(x)，初始状态可写为

\[
S_0=(h,z^T_0,z^I_0,z^A_0,z^V_0,\mathcal K_0,b_0,p,\mathcal C).
\]

这里 z 是各通道生成状态，K 是 cache、时序对齐和已有候选，b 是剩余资源向量，p 是用户任务偏好，C 是必需输出与完成合同。图像扩散 latent、文本 KV cache、音频 codec 状态和视频时序状态不必压成同一种数据结构；应共享语义和事件合同。

h 只有在保留未来可行动作、转移、质量与费用所需信息时才能作为充分状态。若同一个 h 混淆了需要不同后续处理的输入，任何控制器都无法从丢失信息中恢复最优选择。可增加显式质量不确定性、模态缺失标记和历史摘要；更一般需要可见历史下的 belief state。仓内已有 encoder 推前核及误差传播推导，本轮没有把它重算为新成果。

### 3.2 各模态输出是共同候选的组成部分

动作 a 可以是运行某个 Cell、投入一段计算、细化某通道、跨通道校验或停止。对应真实事件核

\[
S_{k+1}\sim P_\theta(\cdot\mid S_k,a_k),\qquad
a_k\sim\pi_\phi(\cdot\mid S_k).
\]

同一个状态必须绑定候选内容、模型版本、实际执行结果、费用和承诺中的输出。STOP 封存这个候选；不能在评价一个候选之后另采样一个“最终答案”。文本—图像一致、语音—口型同步、视频时间连续等应进入联合任务目标和完成约束。

文字、图片、声音、视频并非可随意互换的金融资产：若任务要求说明加图示，不能以生成更多文字抵销缺失图示。模型应分离“必须完成什么”与“剩余资源如何分配”。预算、类型、文件完整性等可做执行级硬约束；真实语义质量仍需经过独立评价与校准，不能因 critic 自报高分就视作已满足。

### 3.3 NDU 与 Merton 的对应及边界

Merton 提供的是动态状态、可行控制、收益—成本和 Bellman 最优化的组织方式。输出生成的状态空间、非线性质量、离散 token、不可逆解码和随机耗时必须由生成过程定义。[Merton 1971](https://www.sfu.ca/~kkasa/Merton_71.pdf)

原仿射 NDU 的一个有限期特例是

\[
J(\psi,\theta,\phi)
=E\!\left[e^{-\delta\tau}G(S_\tau)
+\int_0^\tau e^{-\delta t}\{r(S_t,a_t)-\lambda c(S_t,a_t)\}\,dt\right].
\]

本次实验取固定偏好、δ=0、无中间 r，仅终端联合质量减真实线性层 MAC 费用。这与仓内原仿射路线一致。在布朗滤过下的连续扩散设定，以及适当的可积性、停止时刻和生成元适定条件下，递归随机效用可用

\[
dY_t=-f(t,S_t,a_t,Y_t,Z_t)\,dt+Z_t\,dW_t,\qquad
Y_\tau=G(S_\tau)
\]

描述，再在适定性、可测控制和预算条件下最大化初始 Y。本轮离散 token / 事件树使用有限递归；若未来采用跳变过程或更一般的信息滤过，需要相应的跳跃或其他鞅项，不能直接沿用这个 Brownian 表示。Duffie–Epstein 的递归随机效用框架提供相应背景；它不意味着任意神经参数化都有全局收敛保证。[Duffie–Epstein 1992](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)

一般递归 NDU、entropic 风险目标与当前无折扣期望目标应分别验证。改变偏好状态而提高内部效用，也不能替代任务质量改善。训练的 θ、ψ、φ 是非凸参数，求得一个梯度训练结果与证明全局最优是不同命题。

### 3.4 时间份额不自动产生 Merton 二次风险项

若 a_m≥0 且 Σa_m=1 表示在互斥模式间切换的时间份额，在生成元／鞅问题意义下的 relaxed-control 模型中，漂移和局部协方差分别为

\[
b(a)=\sum_m a_m b_m,\qquad
A(a)=\sum_m a_m\sigma_m\sigma_m^\top.
\]

若 a 表示同时叠加的幅度，则可能出现 \(\sigma(a)\sigma(a)^\top\)，包括相关噪声交叉项。实际生成事件决定采用哪种形式。不能仅为得到内部最优权重而把时间份额替换成幅度。最新 relaxed-control 研究也明确区分不同控制和收敛条件。[Carmona–Laurière 2026](https://epubs.siam.org/doi/full/10.1137/25M1782856)

因此，最优动态策略可以集中于单一路线、切换或停止；“总要多模态平均分配”不是理论要求。当前结果恰好说明，在给定模型和费用下，支付动态控制费用可能不划算。

## 4. 训练与推理应怎样联动

目标应直接约束实际输出，且梯度覆盖三类参数：

\[
\max_{\psi,\theta,\phi}J
\quad\text{subject to executed resource and completion constraints}.
\]

encoder 改变表示和后续概率；generator 改变 token 分布和连续载荷；actor 改变事件路线及停止时间。完整梯度要计入这些依赖。离散事件可使用合适的概率梯度，连续重参数化路径可使用路径梯度；同一依赖不能重复计数。对本轮固定 token 支撑、参数无关合法菜单和可微像素奖励的 320 个终端叶子，可以同时对终端概率与连续载荷的参数依赖完整求导，所以没有必要引入近似 critic。

对一个固定输入，令 η=(ψ,θ,φ)，叶 ℓ 的概率为 pη,ℓ、质量为 Gη,ℓ、固定路径费用为 Cℓ。联合组的有限模型梯度为

\[
\nabla_\eta J
=\sum_\ell\left[(G_{\eta,\ell}-\lambda C_\ell)\nabla_\eta p_{\eta,\ell}
+p_{\eta,\ell}\nabla_\eta G_{\eta,\ell}\right].
\]

第一项保留 token 和动作概率对共享表示的依赖，第二项保留连续像素载荷的依赖。这里 Cℓ 对参数固定，合法菜单不随参数移动；参数化费用或可行域需要另计相应变化。训练还要对输入分布取平均。这一有限和恒等式说明本轮联合更新的具体含义，不提供非凸参数优化的全局最优保证。

到大模型规模后，这一枚举方式不可行。需要在监督联合生成基线之上，使用冻结模型的可验证 rollout、可训练的条件价值估计和受约束策略更新，逐步联合微调。训练集承担质量建模与参数学习，验证集承担方案选择，测试集只做冻结评估。所有阶段应保留同一生成器上的静态路线基线，避免把更好的生成器误归因于更好的调度器。

推理时 actor 只能观察实际可见状态，质量价值只能是对隐藏正确性的条件估计。原始目标标签、未来生成样本和评测分数不得进入动作选择。资源账本必须计入 encoder、draft、actor、refiner、校验、完成预留和未决任务，而不只计模态 decoder。生产实现还需测实际延迟、峰值内存、能耗及异步结算；MAC 只是本轮可核验的一个成本口径。

## 5. 本次真实联合训练实验

### 5.1 数据、模型与预先冻结协议

使用 sklearn 的 1,797 张真实 8×8 digits 图像，分层分为训练 1,078、验证 359、测试 360。划分 seed=20261220；未发现跨划分精确重复图像，数据没有 writer ID，不能声称作者独立泛化。[sklearn 数据说明](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html)

固定逐图像损坏为三档随机高斯噪声与 30% mask。输入为 64 个可见像素和 64 个可见性标志。生成与控制的输入特征不包含 label、clean target、图像 ID、噪声 sigma 或分数。输出为一个数字文本 token 和 64 个实际生成像素；图像由学习的生成 head 产生，没有按 label 渲染模板。

| 部分 | 结构 / 规模 |
| --- | --- |
| Encoder | 128→32→16，4,656 参数 |
| Draft 与两个 refiner | 文本 10 类、图像 64 像素，合计 9,524 参数 |
| Actor | 当前 90 维内容、used 标志及剩余预算，93→16→3，1,555 参数 |
| 合计 | 15,735 参数 |
| 合法路线 | STOP、T、TI、I、IT |
| 终端枚举 | 10+100+100+10+100=320 叶 |
| 每任务预算 | 18,000 线性层 MAC |

T 表示文本细化，I 表示图像细化；每个至多一次，两次都执行后直接停止。初始 token 在首次选择之前已经采样。I 保留 token，STOP 保留当前 token 与图像。费用由实际执行路径上的 Linear hooks 核对，静态路线不支付未执行的 actor 费用。

固定评价为

\[
w_j=1+3\,target_j,\qquad
MSE_w=\frac{\sum_jw_j(image_j-target_j)^2}{\sum_jw_j},
\]
\[
G=\mathbf 1_{\text{token正确}}(1-MSE_w),\qquad
J=E[G-0.05\,MAC/10000].
\]

目标像素仅用于训练损失或独立评分，不是 actor 输入。MAC 不包含激活、偏置、采样、序列化、IO 和 HIA 调用开销；这里没有墙钟加速结论。

三个训练 seed 为 1103、2207、3301。各自先进行 240 次监督 warmup，再从同一个 warmup 权重分别运行四组 240 次更新。batch=64、相同 batch 索引、相同固定优化器设置，没有选择“最好看”的 checkpoint。

| 训练分组 | Encoder | Generator | Actor |
| --- | --- | --- | --- |
| 仅控制器 | 冻结 | 冻结 | J |
| 监督＋控制器 | 监督 | 监督 | J |
| 联合 NDU | J | J | J |
| 联合但冻结 encoder | 冻结 | J | J |

监督对照是 terminal token CE + 5×MSE 的明确 surrogate，token visitation 概率停止梯度；其与完整期望梯度的区别写入了协议。实际总计 3,600 次更新，训练作业 105.835 秒，两 CPU 线程。这个运行时长是实验事实，不把它描述为 20 小时研究已经完成。

### 5.2 冻结、盲评与独立指标

全部 24 份验证/测试生成导出完成后才读取相应评分目标。先评分验证集，12 个 checkpoint 都选择静态 T；选择文件 SHA256 为 94e31095211bcce90a706ac499036baca3498bbeb5d05c0453c4abf9e09ea6cd，已在 commit 096bc9d2afc0b865833a633699e2a909a62670e4 中公开到研究分支，然后才开始测试评分。测试结果未反向用于修改本协议的费用、权重或超参数。

额外图像分类器仅用 clean training 数据拟合，不参与模型目标、梯度或 actor 特征。报告图像分类正确率、文本图像一致性和联合成功：文本正确、图像类别正确且 MSE≤0.08。该分类器在 clean test 上为 94.17%，在 corrupted input 上为 63.33%，这些是评价器自身能力说明，不是生成器的理论上界。

主指标枚举有限随机 actor/token law 求期望，不引入轨迹 Monte Carlo 采样误差；仍存在浮点舍入误差。另保存一次 stochastic path 与 greedy-actor path 的实际 uint8 像素、token 和 trace；greedy actor 仍使用随机文本采样，不能混作“全程确定性解码”。

### 5.3 完整测试结果

下表是三个 seed 在同一批 360 张测试图像上的均值。它们不是 1,080 个独立测试任务，也没有据此宣称总体显著性。

| 分组 | 期望 J ↑ | 文本正确率 ↑ | 图像分类正确率 ↑ | 联合成功率 ↑ | 加权 MSE ↓ | 期望 MAC ↓ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 仅控制器 | 0.494621 | 58.768% | 60.634% | 45.867% | 0.055910 | 12,430.55 |
| 监督＋控制器 | 0.547006 | 63.977% | 65.858% | 54.458% | 0.051864 | 12,435.81 |
| 联合 NDU | 0.565405 | 66.136% | 66.065% | 55.875% | 0.054489 | 12,546.53 |
| 联合但冻结 encoder | 0.552366 | 64.660% | 64.650% | 54.565% | 0.053088 | 12,501.22 |

联合 NDU 对比监督＋控制器：J +0.018399，文本正确率 +2.159 个百分点，联合成功率 +1.417 个百分点；加权 MSE 增加 0.002625，表示这个像素指标变差。图像分类只增加约 0.207 个百分点，并非所有 seed 都改善。联合 NDU 对比冻结 encoder 的 J 增加 0.013039，支持在这个小机制中共同训练初始表示。

| 同一 checkpoint 的比较 | 验证集选定静态 J | 动态 J − 静态 J |
| --- | ---: | ---: |
| 仅控制器 | 0.512736 | −0.018115 |
| 监督＋控制器 | 0.565121 | −0.018115 |
| 联合 NDU | 0.583673 | −0.018267 |
| 联合但冻结 encoder | 0.570788 | −0.018422 |

12/12 动态策略均落后于自己的验证集选定静态路线。把联合组与监督对照都固定走验证集已选定的同一条静态 T 路线，联合组 J=0.583673，对照 J=0.565121，差值仍为 +0.018551。这是已冻结结果的补充同路线比较，说明该训练收益在不执行 actor 时仍然存在；没有改变检查点、路线选择或测试协议。联合组动态平均支付 12,546.53 MAC，静态 T 为 8,992 MAC，增加约 39.53%；其终端 G 反而约低 0.000495。这里没有观察到用质量收益补偿动态 actor 费用。

![完整分组与静态路线比较](figures/joint_control_results.png)

三 seed 联合组 J 分别为 0.543491、0.565139、0.587586；均超过对应 seed 的监督对照。图中的均值和散点是描述性结果，未绘制虚假的置信区间。每输入配对差异和全部静态路线前沿保留在归档。

![未按质量筛选的实际输出](figures/actual_outputs.png)

图例是保存顺序的前 12 个测试 ID，seed 1103，四组均展示，没有按正确与否挑选。像素来自真实输出；可以直接看到错误 token、模糊图像及分组差异有限的样本。它们不能支持自然语言、语音、视频或大模型质量结论。

## 6. 与真实成本对应的数学诊断

固定同一个 encoder/generator checkpoint。在路线 r 上，P_r 表示静态路线的输入—叶联合概率，Q_r 表示动态策略选择此路线并到达该叶的子概率，w_r 是其总质量。定义

\[
V_r=E_{P_r}G-\lambda c_r,\qquad V^*_{\rm stat}=\max_rV_r,
\]
\[
S_\pi=\sum_r\int G\,d(Q_r-w_rP_r),\quad
M_\pi=\sum_rw_r(V^*_{\rm stat}-V_r)\ge0.
\]

把动态质量加减同频率的静态混合，得到严格有限和恒等式

\[
\boxed{J_\pi-V^*_{\rm stat}
=S_\pi-M_\pi-\lambda\sum_rw_ra_r.}
\]

S 是有符号的内容/历史选择收益，M 包含偏离最佳静态路线的生成净值损失，最后一项为额外 actor 费用。不能遗漏不同路线的生成费用，也不能把 S 直接假定为正。不同训练分组改变了生成器，不能把它们的全部差异套进这一同模型调度分解。

本模型 actor 首次总调用一次，非立即 STOP 再调用一次，所以

\[
\lambda E[a]=0.00768(2-w_{\rm STOP}).
\]

由于 G∈[0,1]，令

\[
D_\pi=\frac12\sum_r\|Q_r-w_rP_r\|_1,
\]

则得到不读取目标标签的上界

\[
\boxed{J_\pi-V^*_{\rm stat}
\le D_\pi-0.00768(2-w_{\rm STOP})=:B_\pi.}
\]

该式只依赖冻结生成概率 law、路线频率与已定义费用。本轮全部 24 份验证/测试 law 的数值 B 为负，范围 −0.012935 至 −0.006669；D 为 0.002330 至 0.008598。可见策略内容选择的变化幅度本身就较小，足以解释其控制费用难以回收。

边界必须保留：这是同一模型和有限输入分布的诊断；比较对象是该分布下理论最佳固定路线，不自动等于验证集所选路线；当前浮点导出没有严格区间误差包围，不能把数值容差说成严格数值证明；也未对全部可实现策略取最大值，因此没有排除未来更好策略的可能性。一般适应性价值与控制成本在仓内早已研究，本轮新增的是与实际五路线代码对应的分解和诊断。完整推导见 [FIVE_ROUTE_COST_AND_ADAPTIVITY_ZH.md](FIVE_ROUTE_COST_AND_ADAPTIVITY_ZH.md)。

## 7. HIA 的实际用途与本轮验收

复用既有 52 操作 HIA source 和 Linux x86_64 原生映像，执行带预算和 action mask 的选择器。输入包含四个 packed score/cost，过滤不可行项，最大值并列取较小索引。保留的 ELF 为 13,712 bytes，SHA256：

31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206

分为两个独立验证：Q16 bridge 对实际学习状态作记录重放；native rollout 重新产生神经输出，原生选择器的返回值真正控制下一步执行。后者不调用旧 sampled_rollout 代替生成。对非负有限 F32 概率使用顺序保持的位表示排序，并规范化零，避免 Q16 量化改变 argmax。

| HIA 验证 | 实际数量 / 结果 |
| --- | --- |
| Q16 记录重放 | 8,628 案例、17,256 状态；0 整数 / 浮点 / 记录不一致 |
| 原生驱动重新生成 | 24/24 导出报告通过 |
| 实际轨迹 / 原生调用 | 8,628 / 17,256 |
| token、像素、路线、MAC 不一致 | 全部 0 |
| 真实观察路线 | 全部 T→STOP |
| 单条 greedy 路线神经线性 MAC | 12,064 |
| 原生集成运行时间 | 90.600 秒；不作速度基准 |

8,628 是验证 359 与测试 360 图像复用在三个 seed、四组模型的执行次数，不是独立数据数量。真实 HIA 驱动轨迹没有覆盖 I 或双 refiner 后的 forced STOP。这些路径在 Torch 模型执行器的合成测试中已覆盖，但本轮没有相应 HIA 驱动路径的实测证据。HIA 只执行选择器，encoder、actor MLP 和生成器仍由 Torch 运行，没有把神经层 MAC 成本当成 HIA 已消除的开销。

HIA 对下一阶段最有用的部分是明确状态表示、动作可行性、预算预留、精确候选封存和原生事件执行。要让训练/推理全栈原生化，还需要实际 tensor、attention/卷积、GPU/NPU 调度、随机数、autograd、checkpoint 和数值一致性支持。本次不据选择器对照推断那些能力已经存在。

首次 native 作业因 checkpoint 路径缺少 run/ 而在生成前失败，随后取消并改正；44 份失败批次日志和 50 份修正批次日志都保留，未仅留下成功记录。

## 8. 验证、资源与可复现交付

八项机制测试实际通过，涵盖 320 叶执行/枚举对应、概率归一、非均匀路线闭式对照、十坐标有限差分、encoder 概率与载荷梯度分解、全部动态/静态 MAC、预算边界及 STOP/目标隔离。最大有限差分误差约 3.20×10⁻¹²；这里是双精度小模型导数验证，与 F32 大规模训练稳定性不同。

先通过 HeptaRuntime 检查了三项 Kaggle 和三项 Colab 候选。Kaggle 未取得有效认证；Colab 认证存在但 keyring 探测未就绪或持久性未验证，故没有声称分配到云 GPU。随后使用 desktop 两线程 CPU 完成适合该规模的固定实验，未绕过认证或重放不明旧作业。数据、依赖和运行环境记录在 preflight。

稳定 ZIP 文件名为 hepta-ndu-joint-20261220.zip，大小 13,725,360 bytes；SHA256：

e94679e38ff2466fda46510e945f8756dac5a7e0fa6f51b9259a9f2f60498872

Git blob identity：

0ab786b4f782a385646f0baaee7d4f11bb43c36e

完整归档含 581 个原始 payload 文件及三个生成清单/说明，共 584 个 ZIP 成员，逐成员读回通过。包括固定源码、数据、三 seed 全部 checkpoints、训练日志、全部生成 outputs/traces、验证和测试分数、静态选择、配对差异、preflight、HIA 源码/映像、原生输出、失败日志和完整 24,075,554-byte Q16 报告。报告与图片在同一 Git 项目中保存，没有另建 Library 副本。

Git MCP 接口的单请求上限为 16 MiB，原 ZIP 的 base64 请求超过该限制，首次上传返回 HTTP 400，没有取得对象创建回执。随后把完整归档无损转换为 hepta-ndu-joint-20261220.tar.xz，大小 9,199,020 bytes，SHA256 为 fcf44c688d7127e9b4605a51db3761663e6fc169346b2e89103823b06008c11b。重新读取两个归档，584/584 成员的路径、字节数和 SHA256 完全相同。Git 中的完整归档采用这个 tar.xz 文件，原 ZIP 另提供本地下载。转换仅改变归档格式，保留全部 payload；详见 [TRANSPORT_RECEIPT.json](evidence/TRANSPORT_RECEIPT.json)。

只省略 24 份可由固定权重和数据重建的 terminal_law.npz，共 46,065,328 bytes；逐份记录 SHA256、Git blob、重建 argv 和原始 export manifest。随后从稳定 ZIP 独立解包，按固定 argv 使用包内源码、checkpoint、data 和保存的 evaluator 重建全部 24 份缓存，24/24 的大小、SHA256、Git blob identity 完全一致，0 失败、0 超时；24 次导出合计 106.901 秒。这证明了记录的固定 CPU 软件环境下的独立重建，未声称跨硬件位级一致。原始缓存未作为输入，新建副本核对后清理，稳定 ZIP 保持不变。见 [CACHE_REBUILD_RECEIPT.json](evidence/CACHE_REBUILD_RECEIPT.json)，回执 SHA256 为 b4c96e8cc187c6efb380787857dfd3398efc14404a660ef0b1ac5c152d400360。归档的完整性表示完成声明的文件覆盖，并不表示整个四模态研究目标已完成。详见 [REPRODUCING.md](REPRODUCING.md)。

## 9. 结合最新研究的实现路线

NExT-GPT 展示了编码器、LLM、适配器与多模态扩散解码器组合的任意模态输入/输出架构；这支持先建立真实可用的多模态生成器，再训练全局控制。[ICML 2024](https://proceedings.mlr.press/v235/wu24e.html)

Transfusion 将自回归文字与图像扩散统一训练，支持研究共享表示和不同输出过程共存。[ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/12678c3948153f4bc391f51e2082bd6e-Abstract-Conference.html) Qwen3-Omni 官方能力是文字、图像、音频、视频输入以及文字和语音输出，不能仅因 omni 名称把它当作四类输出全部就绪。[官方仓库](https://github.com/QwenLM/Qwen3-Omni)

ICML 2025 的随机控制微调工作、ICML 2026 的 Diffusion Controller 提供生成过程控制和微调的具体参考，其假设和支持的模型范围应单独核对；这些成果没有直接证明 Hepta 的联合全模态 NDU 最优性。[Han 等 2025](https://proceedings.mlr.press/v267/han25g.html)；[Yang 等 2026](https://proceedings.mlr.press/v306/yang26bk.html)

据本次证据，最有价值的推进顺序是：

1. 固定真实可用的联合生成基线和 held-out 自然媒体任务；先满足模态质量、一致性和同步，再扩展目标规模。不能用更多常量文本或灰度输出关闭四模态质量。
2. 保留联合训练路径和静态执行基线。要证明动态优势，任务必须有可观测、可泛化的“哪个 Cell 还能改善多少”的差异，控制器必须在新验证/测试协议下回收自身费用。
3. 在冻结生成器上测每个实际 Cell 的条件增益和成本，再训练内容敏感价值估计。总调用数、实际延迟和峰值内存计费；固定不利测试结果，不在该 test 上继续调参。
4. 加入长序列停止和异步预算账本，再引入一般递归 NDU。用递归残差、独立任务质量和实际行为共同验收，避免只优化内部 critic 数值。
5. 衔接普通 Agentd provider、同候选内容、逐事件版本与账单、提交/恢复。然后运行当前源码树的 native gates，分别闭合旧 timeout。
6. 将已固定且已验证的语义迁移到 HIA，先状态与控制，再真实张量/设备后端；把性能验收和语义正确性分开。

## 10. 剩余 blocker 的明确状态

| 原目标 | 本轮进度 | 尚未闭合的实际条件 |
| --- | --- | --- |
| Encoder 共同受 NDU 训练 | 在 15,735 参数双输出机制中已执行并核对梯度 | 自然文字/声音/图像/视频统一输入与表示质量 |
| 多输出共同训练 | 数字 token＋真实像素已执行；联合 J 改善 | 高质量语言、声音、视频，规模扩展及独立泛化 |
| 动态最优 output portfolio | 五路线事件/费用、完整有限梯度、静态对照已闭合 | 12/12 策略的 J 均低于各自验证集选定的静态路线；动态优势未建立 |
| 全局递归 NDU | 原仿射固定偏好特例真实训练 | 一般 f、Z、随机时长、偏好形成及可靠 critic |
| HIA 参与推理 | 原生选择实际驱动生成，全部观察输出一致 | HIA 张量、autograd、GPU/NPU、完整模型执行 |
| 普通产品闭环 | 关键调用链问题已定位 | provider / per-step binding / 真实成本与恢复 |
| 全栈验证 | 本机制八测试和原生对照通过 | 旧四类 timeout 与当前产品组合 gates |

因此，本轮已经交付可运行的联合训练机制、实测正负结果、实际 HIA 连接和可核验研究包；尚不能宣布全模态大模型或全部 blocker 闭合，也没有把短实验、定时任务或后台等待等同于用户要求的持续 20 小时推导与开发。后续研究应以这份冻结证据和上述明确条件继续推进。
