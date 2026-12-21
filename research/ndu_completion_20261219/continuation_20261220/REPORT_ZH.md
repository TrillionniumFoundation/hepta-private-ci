# 全局 NDU 控制多模态生成：仓库审计与实质续研

日期：2026-12-20，America/New_York。

## 结论

把多模态 encoder 的表示作为联合生成过程的初态，再以全局递归 NDU 控制生成、精修、重置、资源分配和停止，具有明确的数学实现路径，可以同时定义训练目标和推理策略。当前 Hepta 已有有限控制、条件生成、原生选择和持久化执行部件，但尚未形成经独立数据验证的全模态神经训练闭环。

本轮新增真实输出的 critic 诊断与截距修复、K 类事件递归算子及整树梯度、参与者级任务风险/NDU 选择器、有非零量化误差的 HIA 原生调用验证，并完成原生产函数的实际 CPU autograd 资格、复核原 Colab 训练状态。有效的生成动作、真实神经参数训练、联合语义评价和普通产品入口整合仍须分别完成。

## 1. 审计范围与版本

| 固定对象 | 覆盖 |
|---|---|
| main `dd25ea192c1be82044066706d38d894f74865ee6` | 完整 Git 文件树：12,636 文件，176,528,579 blob 字节，239 Cargo manifest，1,535 个 `codex-rs/hepta*` Rust 文件 |
| 候选 `5e6e4981f4884f45ff521e55207f83af7692f335` | 完整 Git 文件树：13,795 文件，201,666,052 blob 字节，239 Cargo manifest，1,516 个 Hepta Rust 文件 |
| 远端 branch | 5,832 个 head；491 个名字含 `ndu`，371 个名字含 `hia`，仅为名称匹配 |
| 内容级审阅 | NDU completion/continuation、实际生成与评分、critic、HIA 桥、worker、native/local-candidate、Agentd、Sequence Reader/Cell 桥 |

本轮做了全仓文件和引用盘点，并审阅目标调用链与相关研究；没有把所有文件、所有分支声称为逐行审阅。完整计数、路径与 blob 身份见 [REPOSITORY_INVENTORY.json](REPOSITORY_INVENTORY.json)、`MAIN_TREE.tsv.gz`、`CANDIDATE_TREE.tsv.gz`、`REMOTE_HEADS.tsv.gz`。

主线和候选各有独有增量。主线有新的 Sequence Reader/Cell 接入，候选有 completion、native generation、local candidate。共享文件的接线也不同：候选的 local-candidate journal 替换了主线 Neuron journal，并缺主线部分 source-fingerprint 构建输入。必须增量整合，不能整树覆盖。详见固定版本 [MAIN_INTEGRATION_ZH.md](runtime/MAIN_INTEGRATION_ZH.md)。本轮发布到已有 `research/ndu-adaptive-generation-20261219-cbdf`。

## 2. 原构想的严格模型

### 初态与信息

令输入为文字、声音、图片、视频及缺失 mask，一个可实施的状态为

\[
S_0=E_\phi(x,\mathrm{task},\mathrm{mask},\xi),\qquad
S_k=(z_{shared},z_{1:M},\mathrm{prefixes},\mathrm{belief},B_k,t_k).
\]

它包括共享语义、各输出过程的 latent、已生成内容、不确定性、剩余预算和同步时间。若压缩状态不是充分统计量，应保留 belief/history；一个向量不自动构成正确的 Markov 模型。Encoder 只使用已知输入，不接触未来正确答案。

任务必须明确要求哪些模态。必需模态缺失不能仅由另一模态高分抵消；也不是每个文本问题都必须生成另外三种媒体。各模态的内容相容性、事实一致性和时间对齐应进入联合任务评价。

现有代码已有具体落点，以下两份文件在被审 main 与候选中相同：

- [`multimodal_stem.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-neuron/src/multimodal_stem.rs) 为已给定的 Q24 模态特征执行有界 affine projector；按 manifest 顺序拼接，缺失模态补零并附 missing mask，最多 32 slots、总 4,096 features。它提供可复用输入契约，这个算子本身不构成自然音视频 codec 或语义模型训练。
- [`shared_encoder.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-neuron/src/shared_encoder.rs) 每个 request 调用一次具体 `SharedEncoderDriver`，把同一不可变特征切片共享给获准 Cell；request/input/encoder/generation 与数值范围都绑定。具体 encoder 模型仍由宿主 driver 实现。

因此可先把真实媒体编码器接到现有 stem/shared-owner，再把共享语义与每个输出过程的 prefix、belief、预算一起交给 NDU controller；需要保留这些状态之间的内容关系，不能仅以结构完成 mask 代替语义状态。

### 控制与停止

\[
S_{k+1}=F_\theta(S_k,a_k,\epsilon_k),\quad
B_{k+1}=B_k-C(S_k,a_k),\quad a_k\in\mathcal A(S_k,B_k).
\]

动作包括选择/继续生成过程、计算分配、精修、reset、验证和交付，必须适应运行时可观察信息。token、音频块、图像 latent、视频帧可以有不同时间尺度；共享随机性和跨模态依赖必须保留。

以终端收益 G 和固定递归算子 T 表述有限控制：

\[
V_k(s,b)=\max\left\{G(s),\ \sup_{a\in\mathcal A(s,b)}
T_{s,a}\big(V_{k+1}(S',b-C(s,a))\big)\right\}.
\]

终止项仅在任务 contract 允许时可选，运行失败进入评价分母。连续扩散版本可以进一步使用 BSDE 与 HJB，但存在性、比较和数值逼近必须针对实际 driver 与动力学证明。

### Merton 类比与 NDU

Merton 提供联合状态、资源限制、风险偏好和动态再分配框架。经典闭式配置依赖特殊财富动力学与效用，不能直接把 `inverse(covariance) × expected quality gain` 当作多模态最优解。

尤其要区分“增加生成器运行时间”与“放大噪声幅度”：前者的漂移/方差随时钟强度变化，后者的协方差出现二次项，Hamiltonian 因而不同。此前研究已有这一推导，本轮没有把重写 Merton 方程算作新成果。

本轮统计选择器使用特定 monetary entropic profile：

\[
R=Q_{joint}-\mathrm{actual\ cost},\quad
J=-\rho^{-1}\log E[e^{-\rho R}],\quad\rho>0.
\]

一般递归 NDU 未必化为终端指数矩。任务风险、偏好和价格应在比较前固定；不能靠修改尺度或把失败的廉价输出算作完成来增加效用。

## 3. 既有研究的实际水平

下表是已保留结果，不计入本轮新训练。

| 既有证据 | 实际结论 |
|---|---|
| 原约 827k 参数四模态网络、S32 | 控制链可运行；代表文本退化为 `p`，图像近常量；末轮 S32 joint ungated − pure ungated 的有限 law 下 E[quality−fee] 差中，99.99496% 对应逻辑费用下降，不能解释为语义提升 |
| 848,350 logits 条件字符生成器 | 同初值 NLL/NDU 实际训练；新增 6 参与者、48 上下文的主 CE 差 +0.0016776562；3 人增、3 人减，实际抽样正确率略低 |
| Qwen3-0.6B v2 | T4 实际 96 次 constrained generation，mask 全通过；完整 caption 0/96 |
| Qwen v3 加有限 guide | 同次运行 NDU−NLL 的测试缺字正确率 +1.9717 个百分点、CE +0.0170580584；Qwen 权重未更新，288 条完整 caption 全部未恢复 |
| rank-4 adapter v4 | 四臂源和协议已固定；56 次更新、四 checkpoint、384 次评估尚无合格回执 |

来源：[conditional_bridge_20261219/README.md](../conditional_bridge_20261219/README.md)，S32 精确比较另见 [原 RESULTS_ZH.md](../RESULTS_ZH.md)。v3 是有限但实际的神经输出引导证据，尚不足以证明全模态联合训练或未知总体优势。

## 4. 本轮真实数据审计与 critic 修复

按原归档身份恢复 36 个 critic、12 个选定 family、23 个冻结 policy，核对 192 次真实 Qwen 输出、96 对输入、736 条冻结决策及 384 项独立评分。原权重、决策和输出保持原身份。

原指数矩头的 ridge 同时惩罚截距。令输入第一维为 1、target 为 Y>0：

\[
L(w)=\overline{e^{x^Tw}-Yx^Tw}+\frac\lambda2\|w\|^2.
\]

截距一阶条件强制 `mean(prediction−Y)=−λw0`。实际 stop/refine 训练平均矩偏移为 +0.1300251541、+0.1242700125；72 个头的一阶条件残差最大 4.18235e−11。原 12 个 family 都因策略 CE 并列规则选到 λ=1；相同动作不能辨识矩预测是否准确。

新实现仅惩罚 slopes，解析消去截距：

\[
b(\theta)=\log\overline Y-\log\overline{e^{X\theta}},\qquad
\nabla^2L_p=\overline Y\operatorname{Cov}_{softmax(X\theta)}(X)+\lambda I.
\]

profile 后的 slope 空间具有 λ 强凸性，未截断训练预测满足平均矩匹配。实际用原 32 个 train 样本、固定原 λ=1 拟合两个头，没有按新结果挑超参数。

| 原已揭盲测试切分 | stop moment RMSE | refine moment RMSE |
|---|---:|---:|
| 原全参数 ridge | 0.122381 | 0.118603 |
| 新解析截距头 | 0.026733 | 0.028075 |
| train 平均矩常数基线 | 0.026842 | 0.028318 |

训练平均矩误差为 0；全部 96 个动作没有变化，语义收益没有变化。修复主要消除截距系统偏移，额外内容预测能力仍接近常数基线。gradient/Hessian 独立差分误差为 4.74359e−12、2.75824e−12。训练平均匹配不自动提供测试或每个历史状态的条件校准。

![Retrospective exponential moment prediction](figures/Critic_Moment_Repair.png)

更根本的问题是可执行动作：原 `known_projected` 下全部 96 个 refine 缺字正确率为零；initial 仅一条训练样本恢复 1/12 缺字。主费用率 η=1/256 下，96 条已实现 refine 的净收益都低于对应 initial；事后读取答案从这两条已实现路径择优也无新增收益。此诊断未识别真实条件期望 law，但说明仅重分配这批动作不会产生新的语义能力。

完整实现与原件身份见 [critic_semantic_audit_20261220](../generative_controller/critic_semantic_audit_20261220/README.md)。旧队列已揭盲，本轮属于开发机制诊断。

## 5. K 类事件递归算子与整树梯度

新增具体光滑递归子类：

\[
p=softmax(\ell),\quad\mu=\sum_i p_iv_i,\quad s=\operatorname{Var}_p(v)/h,
\qquad y=\mu+h\left[\alpha\tanh y-\beta\frac{s}{1+s}+c\right].
\]

K 是一次动作的后果数，不是模态数。要求 h>0、β≥0，所有后继 continuation 属于声明值域 [L,U]；`h|α|<1` 给全域唯一根，`2β(U−L)<1` 给比较单调性。令 `D=1−hα sech²(y)`：

\[
\frac{\partial y}{\partial v_i}=\frac{p_i[1-2\beta(v_i-\mu)/(1+s)^2]}D,
\quad
\frac{\partial y}{\partial\ell_i}=\frac{p_i[(v_i-\mu)-\beta((v_i-\mu)^2-\operatorname{Var}(v))/(1+s)^2]}D.
\]

continuation 权重和为 1/D，不能归一化为概率。duration 导数还包含 `Var/h` 的链式项，忽略它在固定例中产生约 0.0305941 的偏导误差。完整树反传必须同时计入后继值、logits、duration 和共享参数。max 动作处仅在严格间隙与固定合法结构下可用普通分支梯度。

实际完成 72 组根、2,616 项偏导对照、576 项结构检查；独立 Brent/成对方差参照最大根差 7.8271e−15，偏导差 2.4184e−10。另对两个抽象通道、两单位预算的 12 模型枚举全部 1,308 个完整条件计划：Bellman 值差 8.9928e−15，共享 logit tilt 整树梯度差 2.1553e−11。

独立审查发现并修复近临界根残差误判、极小 duration 中间溢出、稀有大 continuation 风险导数溢出。两项临界根相对 90 位 Decimal 的差小于 7e−17。浮点残差指示量不是严格区间包围。证明与最终原件见 [multi_event/THEORY_ZH.md](multi_event/THEORY_ZH.md)。这些是有限已知模型结果，不是自然媒体或神经联训结果。

## 6. 同时控制任务风险与 NDU

[calibrated_selection.py](theory/calibrated_selection.py) 要求先冻结 L 个完整策略、指数矩的有限取值范围，再在 n 个独立同分布的部署 participant 上汇总失败和指数矩。同一人的任务可相关；应先平均各条 `exp(−ρR)`，不能平均 R 后取指数。

同时保护全部策略的风险上界与矩上下界，再求

\[
\min_{\lambda\in\Delta_L}\sum_\ell\lambda_\ell\bar m_\ell,
\qquad\sum_\ell\lambda_\ell\bar r_\ell\le\delta.
\]

在同时覆盖事件上，校准后选择仍满足任务失败率≤δ，且 `J≥−log(sum λ*m_upper)/ρ`。极点最多混合两项完整策略；必须在任务开始时独立抽取并保持。输入依赖 router 须作为新的完整策略校准。

实现用 Fraction 做区间/LP，保守 dyadic 半径避免把 log/sqrt 舍入误当保证。675 项已知 law/精确分数检查通过。可行性保护用 3L 个尾事件；相对有风险余量比较器的近优界另需 4L，文档明确区分。

原切分仅 4 名独立参与者。n=4、L=12、α=.05 时实际半径 1.118034；零失败也仅给风险上界 1。特定零失败 Bernoulli 反演、L=12、α=.05、δ=.05、3L 分尾需要 129 个独立单位；这是该程序的门槛，不是普遍样本下界，participant 内平均失败也不能套该 Bernoulli 特例。证明见 [CALIBRATED_RISK_NDU_ZH.md](theory/CALIBRATED_RISK_NDU_ZH.md)。

旧策略及新参考头现已导出参与者级接口；数据资格、完整费用和下一次独立验证见 [CURRENT_EVALUATION_PROTOCOL_ZH.md](../generative_controller/critic_semantic_audit_20261220/CURRENT_EVALUATION_PROTOCOL_ZH.md)。已揭盲开发记录不能转成独立 calibration。

## 7. HIA 与实际训练状态

本轮用共同平移和 Q16 floor 将有符号 continuation 接入既有 HIA 原生 selector，实际调用 212 次，全部与独立整数参考一致。106 例有非零量化误差，16 个刻意设计的近并列菜单改变精确最优动作，最大真实损失 1/262144。全部变化保留。

若 critic 一致误差≤ε、格距 δq=2^−16，单步 regret 严格小于 `2ε+δq`。当前检查不证明真实神经 critic 已有该一致误差界。HIA 适合承载有界状态、预算/mask、候选值比较、确定性 tie-break、版本绑定、交付与恢复。本 NDU 产品路径尚未完成全模型张量、GPU/NPU、自动微分、codec 与混合精度训练的接入和验收；这不是 HIA 其他仓库完全不存在相关能力的断言。212 次整数选择不能推出端到端加速。

最近一次只读 inspect 位于 **2026-12-20 22:51:03 America/New_York**，原 Colab v4 业务身份、provision key 和训练源码 SHA 均与此前一致，完整读回 6,248 字节 stdout。状态仍为 `RECONCILIATION_REQUIRED`，历史 submit 效果 unknown；原错误 `DISPATCH_LEDGER_INVALID`，当前 observer `FIXED_RUNTIME_NOT_FOUND`。返回的 artifact 清单仍是计划内容，没有合格训练轨迹或 checkpoint，实际 GPU 费用和释放状态未知。没有把预定次数计作已完成训练。最新完整观察见 [V4_CLOSEOUT_OBSERVATION_20261220T225103_EST.json](runtime/V4_CLOSEOUT_OBSERVATION_20261220T225103_EST.json)，此前观察和桥验证见 [runtime/REPORT_ZH.md](runtime/REPORT_ZH.md)。

### 新补齐的生产函数 CPU autograd 实测

随后找到并核对了此前已经完成安装的独立 Desktop 环境，在已发布冻结源和原协议下执行一次 CPU 函数资格。实际 Torch 为 2.14.1+cpu、NumPy 为 2.4.6、单线程；原 adapter、mask、policy、objectives 生产模块的字节身份不变。结果 `passed=true`，进程正常退出，完整结果与事件日志已读回并核对摘要。

| 实际检查 | 结果 |
|---|---|
| 固定路径与真实生产 sampler | 4 条固定 token 路径、8 条生产采样路径，每条 60 个 adapter 坐标 |
| 全部分组批次 | 2 context、每组 2 路径、4 独立组，完整枚举 4,096 种批次 |
| M 原始期望梯度 vs 独立精确目标导数 | 最大差 2.4289362752e−10 |
| 精确 M 导数 vs 独立中心差分 | 最大差 3.8305996829e−12 |
| 自归一化分支 | 与自身有限批梯度参照一致；相对 log M / ρ 梯度的最大有限批偏差 0.0005996119，完整保留 |
| 优化器与冻结参数 | 4 次合成 optimizer step；初始零 B、非零梯度、冻结参数/grad 与 clipping 检查通过 |
| 本次资格 elapsed | 8.018507 秒，含导入与检查；不作为训练或吞吐基准 |

这里使用 12 词表、hidden=3 的有限 frozen-feature fixture，共 83 次合成 backbone forward。它关闭了“原生产函数的梯度图没有真实 Torch 执行证据”的缺口。真实 Qwen 权重、真实 tokenizer、T4 CUDA gate、原 v4 四臂训练仍各需独立证据。详情和脱敏后的完整数值原件见 [CPU autograd 交付](cpu_autograd_followup/README_ZH.md)。

## 8. 联训与产品整合的剩余工作

| 优先级 | 实质工作 | 完成标准 |
|---|---|---|
| P0 | 原云请求闭合与真实 adapter 训练 | 原身份可对账；训练日志、四 checkpoint、冻结参数身份、实际费用和评估原件齐全 |
| P0 | 有效生成/精修动作 | 同预算能改变未知语义；报告 exact/缺字或事实指标、失败与实际成本，不能只报格式/已知字符 |
| P0 | 语义状态与同候选停止 | 内容改变能改变状态/价值；Emit 交付被评价的同一候选，异步路径不额外再生成 |
| P1 | 主线 intelligence/Sequence Reader 整合 | 保留双方独有接线；owner、journal、恢复、取消/timeout、普通入口组合回归通过 |
| P1 | encoder/decoder/actor/critic 联训 | 同初值同预算比较 NLL、固定分配、expected utility、NDU；记录生成器实际权重变化和完整梯度链 |
| P1 | 至少两种真实输出模态 | 联合任务、一致性/同步、必需模态下界与完整资源计价，然后扩展四模态 |
| P1 | 新数据上的完整策略验证 | 策略先冻结；独立单位上的同时风险/NDU 界可接纳；保留所有失败和基线 |
| P2 | 扩展 HIA 执行面 | 同负载同精度比较张量/控制吞吐与端到端费用，再判断性能收益 |

训练目标必须与评价的跨输入聚合一致。当前 conditional bridge、v4 和本轮统计接口都先池化指数矩再取一次 log；各实验的 R、ρ 仍按各自协议固定，跨实验 CE 数值不能直接混比。具体地，bridge/v4 训练用 ρ=2、R=缺字质量；本轮 participant export 用 ρ=1、R=缺字质量−output tokens/256，实际硬件费用尚未进入这些训练奖励。令 φ、θ、ψ 分别为 encoder、生成器、actor 参数，条件 CE 为 Y0(x)，该 profile 应优化

\[
\max_{\phi,\theta,\psi}J_{pool},\qquad
J_{pool}=-\rho^{-1}\log E_{x,\epsilon}e^{-\rho R}
=-\rho^{-1}\log E_x e^{-\rho Y_0(x)}.
\]

它一般不等于 `E_x[Y0(x)]`。例如 ρ=1、两个等概率输入，策略 A 的确定回报为 (0,2)，B 为 (.8,.8)：平均条件 CE 选 A（1>.8），pooled CE 选 B（.5662<.8）。共享参数或资源受限时，这会改变训练选择。一般递归 NDU 应用事先固定的输入到达前递归聚合器，而不能无说明地换成均值。

本次对齐依据为 [bridge.py](../conditional_bridge_20261219/bridge.py)、[score_bridge.py](../conditional_bridge_20261219/score_bridge.py)、[v4 objectives.py](../generative_controller/neural_adapter_v4/objectives.py) 和 [v4 score_common.py](../generative_controller/neural_adapter_v4/semantic_scores/score_common.py) 的实际计算顺序；这是总报告的目标表述校正，没有据此改动原实验代码或结果。

另设 critic 参数 ω，以 proper loss 或固定递归方程残差拟合条件价值，不能自由增大 critic 自报值来提高目标。可枚举事件可用本轮递归梯度；大词表和连续媒体须推导抽样/路径导数或伴随估计。偏好、价格和语义评价契约不能由模型随意改变来提高自身评分。

## 9. 已发表研究参考

- Merton (1971), [Optimum Consumption and Portfolio Rules in a Continuous-Time Model](https://www.sfu.ca/~kkasa/Merton_71.pdf)：动态资源与风险控制框架；仍需本问题的动力学。
- Duffie and Epstein (1992), [Stochastic Differential Utility](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)：递归效用、时间一致性与广义 HJB 的基础。
- [FlowBind, ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/623e5a86fcedca573d33390dd1173e6b-Abstract-Conference.html)：共享 latent 与可逆模态 flow，为 encoder/decoder 接口提供已发表参考。
- [NExT-OMNI, ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/ee60f53717bd9c2abdcca66dfbec65da-Abstract-Conference.html)：离散 flow 的文字、图像、视频、音频 any-to-any 生成。
- [UniDFlow, ICML 2026](https://proceedings.mlr.press/v306/susladkar26a.html)：多任务 flow、任务专用低秩适配器与偏好适配。
- [Adjoint Matching, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/852f50969a9e523ec41d26f2f68bd456-Abstract-Conference.html)：扩散奖励微调的随机控制回归与伴随路线；仍需满足具体噪声日程等条件。

这些论文支持相邻技术模块存在，不构成 Hepta 已复现整套系统或全局最优的证据。

## 10. 复现与交付

各子目录保留最终源、最终结果、输入身份与复现命令。数值/统计检查需要 Python、NumPy、SciPy；critic 审计保留原归档，使用新输出目录；原生桥用仓库既有 ELF。原实验和不利结果没有覆盖。本轮自身两份过期多事件结果已移除，只保留 qualified 和 portfolio 最终原件。

本环境未安装 `just`，实际 `just fmt` 返回 command not found。直接调用同一 recipe 的 `python -B scripts/format.py` 成功；其规则未覆盖 `research/` Python，返回无所属 formatter。本轮未改产品 Rust，没有把历史 Rust 测试写成本轮通过。源 AST、摘要和发布树核对独立记录。
