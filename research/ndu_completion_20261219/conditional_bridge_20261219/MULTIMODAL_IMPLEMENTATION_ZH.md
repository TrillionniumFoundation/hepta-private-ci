# 从本轮条件生成器接到 Hepta 全模态训练

## 1. 需要实现的模型对象

本轮已训练并发布有限条件生成器，也完成了冻结 Qwen decoder 的 288 次后向引导生成与独立评分。真实 rank-4 adapter 的训练协议已冻结，但其 Colab 请求因提交与恢复状态不一致而阻断，尚未取得实际训练结果。以下定义把已完成的两条证据接到 encoder → forward output process → 全局 NDU 控制，区分当前模型能力、待执行训练和接口设计。

初态采用

\[
S_0=(E_\phi(X,M_{in}),X_{visible},M_{in},M_{req},J,u_0,B_0,v,\epsilon).
\]

`X_visible` 是可见输入，`M_in` 是输入模态存在性，`M_req` 是请求输出模态，`J` 是任务描述。`u_0` 是继承的偏好状态，`B_0` 是共同预算，`v` 绑定 encoder、decoder、critic、tokenizer、codec 和评价定义的版本；`epsilon` 是实际生成器需要的初始随机性。初态不是答案，也不必是四个模态各自的一个固定最终输出猜测。若使用预训练 flow/diffusion decoder，其噪声 latent 与 encoder 条件必须按该 decoder 的真实接口保留。

运行状态继续保存实际生成 prefix/latent、KV cache 的对应身份、已输出且不可撤销的内容、音视频时钟、预算、已观测反馈和当前步数。只有建立近似充分性界以后，才可用压缩表示替代这些信息；保留输入的散列能绑定身份，但不能代替被控制器用于预测的内容。

现有 `codex-rs/hepta-neuron/src/multimodal_stem.rs` 是有界 Q24 仿射投影与 missing-mask 接口。它可以承载特征融合的确定部分；它本身不是自然图像、音频、视频 encoder。此前四模态研究把每个 768 维 embedding 压到 4 维，合成 16 维初态，须分别检查预训练 encoder 与后续压缩造成的信息损失，不能靠增加读出优化步数补回不可区分的输入。

## 2. 输出组合对应联合生成动作

动作可表示为

\[
a_k=(m_k,o_k,\alpha_k,\ell_k,\nu_k),
\]

其中模态/模态集合 `m`、操作 `o`、资源配额 `alpha`、生成 chunk 长度 `ell` 和偏好形成控制 `nu` 分开记录。生成、细化、跨模态核对、切换和停止都有真实执行语义。若一次动作并行推进多个模态，它必须有联合结果核，不能把多个边缘成功率相乘来假定独立。

控制器输入的核为

\[
P_\omega(dS',dR,dC,d\Delta\tau,dF\mid S,a),
\]

同时包含后继状态、任务收益、费用、真实耗时和失败/中断反馈。随机费用、延迟与质量的相关性属于这个核。预算以实际采用的规则逐次扣除；超时、未完成、不可逆输出及剩余模态仍未生成的状态都必须可表达。输出份额用于分配生成资源；文字、像素、波形不能直接作为可相加的金融资产。

### 对当前 Rust 接口的连接

| 当前接口 | 已有职责 | 接入内容控制所需的实质补充 |
|---|---|---|
| `hepta-neuron` shared encoder / multimodal stem | 特征来源、投影、缺失模态、版本绑定 | 真实内容 encoder，充分性诊断，独立请求输出掩码 |
| `hepta-ndu::GenerationCompletionModelV1` | 固定有限模型上的预算、时域、期望/熵效用求解 | 内容敏感的可观测状态，学得条件分布的误差及新版本重校准 |
| `GenerationExecutionSessionV1` | 执行动作与反馈，版本、费用、支持和完成状态 | 将真实生成与验证记录映射到已校准状态；未知状态保留失败语义 |
| `GenerationWorkerSessionV1` / native generation | 模型调用、验证器反馈、异步边界、journal | 在同一模型版本下执行多模态 payload；同时计入真实输入、输出、准备和控制成本 |
| `NativeGenerationProfileV1::project_output` | 当前仅按声明字段的存在/非空/长度投影 | 固定版本的内容观察器；不能把字段完整当作语义正确 |
| 普通 Agentd intelligence provider | 声明 runner/provider 的组合接口 | 实际启动构造、端到端授权及训练/发布/恢复链路验证 |

本表的生成接口存在于研究基线 `aa7b639a`。`main` 与该研究分支分开演进，不能把研究分支上已接通的独立 CLI 描述为已在 `main` 普通 Agentd 启动中启用。已核对的主线快照为 `e793edc221216de8916d17c0db8ed7bd7458cb2d`，差异与阅读范围见 [MAIN_FOLLOWUP_20261220_ZH.md](../online_scoring_followup_20261219/MAIN_FOLLOWUP_20261220_ZH.md)。

后续固定快照 `2ac92f4b` 新增实际 head 文件加载、Linux 程序身份和 SequenceReader provider，经原有 feature V2/FinalUse/worker 执行实际 Q24 序列评分。完整新实现与测试源码已读，未在本轮重新测试该 main。它没有调用 encoder、GPU 或生成 decoder；需要把真实多模态特征来源、内容敏感 critic 和当前输出候选接入同一状态。详见 [主线 provider 跟进](../online_scoring_followup_20261219/MAIN_SEQUENCE_PROVIDER_20261220_ZH.md)。

## 3. 训练时要更新什么

建议将参数分为 encoder/fusion `phi`、实际生成器/adapter `omega`、资源 actor `eta` 和 value / transition estimator `psi`。原始 NDU 的偏好形成控制 `nu` 是运行控制，不是网络权重的另一名称。当前字符实验改变生成器 logits；真实 Qwen 引导实验保持基础网络权重不变。两者分别回答不同问题。

可执行的训练顺序如下。

1. **建立条件生成能力。** 使用现有预训练多模态 encoder/decoder，或在足够数据上训练联合模型。以同一批可见条件的条件 NLL、flow matching 或其他基础目标形成有用的生成动作。每项对照明确实际训练参数、初始化、数据、预算和输出评价。
2. **学习内容状态与条件 continuation。** 记录真实 chunk、后继观察、费用和时间。critic 预测给定已生成内容后继续/细化的净价值；状态估计器另行预测后继条件律。低 critic 拟合误差不能替代状态充分性与未见动作的覆盖。
3. **让全局 NDU 更新生成网络。** 用同一固定外部任务评价和可执行动作核计算轨迹目标。对离散选择使用与实际行为分布一致的 score gradient；对可微重参数化部分使用 pathwise gradient，不能重复计算同一分布变化。硬 mask、top-k、stop 和 tokenizer 支撑变化都需单独处理。
4. **交替更新并重校准。** 网络更新后，旧模型版本下拟合的动作核与 critic 不再自动有效。保留固定版本评估与旧能力测试；按新策略实际到达的状态刷新估计，再接受下一轮部署候选。

联合评价必须区分内容准确、跨模态关系、用户任务完成与资源。可用一个有明确单位和范围的联合终值 `G`，也可把必须满足的条件作为硬约束，剩余偏好进入效用。单模态最高得分、四个任意分数的平均、模型自评分提高，均不能单独证明用户任务完成。各模态最低要求会限制组合可行域；优化一个标量目标允许在非硬约束维度发生取舍。

### 一般递归 NDU 与两个明确特例

一般标量 BSDE 的 HJB、encoder/生成器/资源策略的完整局部梯度以及状态反馈链已在 [GENERAL_RECURSIVE_NDU_ZH.md](GENERAL_RECURSIVE_NDU_ZH.md) 推导并用两套解析家族核对。递归对偶权重同时包含 `f_y` 与 `f_z`，扩散梯度还包含完整 `Q` 项。连续前向系统必须与实际生成机制一致，离散 token 需要自己的轨迹概率或递归算子；不能将 Brownian 公式直接贴到任意 token controller。以下两条路线是一般目标的具体选择。

[离散递归实现](discrete_recursive_20261220/THEORY_ZH.md) 给出了非零 `f_y/f_z` 的二元隐式目标、全域单调准入、预算内当前候选交付及概率归一化的完整梯度，三组各 151,329 个策略独立对照通过。[连续极限研究](continuous_limit_20261220/THEORY_ZH.md) 另对明确 Bernoulli Euler 族证明条件性收敛与数值精度要求。二者分别解决离散目标与连续近似的接口；当前没有全词表多结果算子或神经参数梯度收敛实验。

原主文的 `f - lambda L - delta Y` driver 对应带前向偏好形成状态的折扣期望目标。若沿这条路线，学习任务收益、形成动态及其费用，并使用该目标自己的 Bellman/BSDE 语义。

本轮字符实验选择的是熵风险扩展。对共同任务总净收益 `R`，

\[
J=-\rho_0^{-1}\log\mathbb E[e^{-\rho_0 R}].
\]

其动态梯度需要风险倾斜后的轨迹占用；合法条件核还需包含配分函数导数，见 [DYNAMIC_PORTFOLIO_ZH.md](DYNAMIC_PORTFOLIO_ZH.md)。在折扣总收益的局部单位中，风险参数是 `rho_0 exp(-delta tau)`；每一步重置为同一个常数会定义另一种递归目标。任何一种都可以研究，必须先固定实际优化的问题。

## 4. 最近已发表方法怎样进入这条路线

下列为本次进一步核对的正式 proceedings。这里只据官方摘要界定可借鉴的技术位置，没有复现这些论文，也没有把其性能数值当作 Hepta 结果。

| 已发表工作 | 核对到的方法方向 | 对 Hepta 的具体用途与限制 |
|---|---|---|
| Nie et al., NeurIPS 2025, *Towards Unified Multimodal Interleaved Generation via Group Relative Policy Optimization* | 把文本/图像纳入同一解码轨迹，以相关性、图文对齐、结构和过程评价做后训练 | 比较联合输出训练的直接先行方法；Hepta 应增加明确预算、停止、失败与递归目标，而非仅重新命名混合奖励 |
| Chefer et al., ICML 2026, *Self-Supervised Flow Matching for Scalable Multi-Modal Synthesis* | 用不同 token 的异质噪声时间促进生成与表征联合学习，官方摘要覆盖图像/视频/音频 | 为 encoder 表征和生成过程的共同训练提供路线；不提供当前 Hepta 的内容状态充分性或资源最优性证明 |
| Zhang et al., ICML 2026, *Generative Online Reinforcement Learning* | 在可处理的 latent 分布中优化策略，用条件生成 decoder 合成动作，并采用两时间尺度交替更新 | 可以把昂贵 decoder 与小型资源/latent 策略分层；该论文实验是连续控制，不能直接解释为四模态内容生成结果 |

如果采用 latent 控制，完整可观察输出核是

\[
P_{\eta,\omega}(dy\mid s)
=\int D_\omega(dy\mid s,z)\,\pi_\eta(dz\mid s).
\]

仅更新 `eta` 改变 decoder 输入分布，不能据此宣称 decoder 权重已训练。更新 `omega` 会改变后继内容核，需要重新采集/重加权相应估计。该分层可减少直接穿过长生成链的优化负担，但不足以保证某个 latent 空间能表达用户要求的全部可行输出策略。若 `z` 或 `E_phi(X)` 丢失必要信息，后端算法再精确也不能补回它。

正式来源：

- <https://papers.nips.cc/paper_files/paper/2025/hash/0850848de2a37c65a055bf489ba63480-Abstract-Conference.html>
- <https://proceedings.mlr.press/v306/chefer26a.html>
- <https://proceedings.mlr.press/v306/zhang26fu.html>

NExT-GPT、GeLaTo、Ctrl-G、Merton 与 Duffie–Epstein 的已核对来源见本目录 README；更早四模态实验与相关工作见 [PUBLISHED_WORK_AND_TASK_SCOPE_ZH.md](../PUBLISHED_WORK_AND_TASK_SCOPE_ZH.md)。

## 5. HIA 的分工与最小验收

HIA 有用的第一层是 bounded state、预算可行域、候选动作比较、有限 Bellman / log-moment 小核、版本绑定以及可恢复执行。若要实现神经训练，还需要张量布局与算子、设备后端、自动微分或已推导的梯度内核、checkpoint 和真实并行训练；当前的标量 u64 / Q24 证据不能覆盖这些工作。

对控制核，应把数学目标固定为同一个参考实现，并验证近似概率、定点值与算术误差在动作间隙内是否保持决定，见 [HIA_TRANSFER_ZH.md](HIA_TRANSFER_ZH.md)。对于一般大模型，HIA 语言本身既不会给出未知生成核，也不会消除非凸优化或数据识别问题。

本轮实际编译并核验了 [四候选 HIA 选择器](../hia_portfolio_kernel_20261220/REPORT_ZH.md)：52 个 Core 操作，执行预算可行性、允许掩码、无符号定点价值和确定并列规则。独立 machine-model 验证及六项完整原件已经保留；正式评估已终态，完整逐案例测量文件的读取仍受原请求 unknown 状态阻断。旧 root 的 376 例实际调用观察全通过，但其本地原件在环境中断后丢失，已披露；另有完整保留的 [17 状态 Bellman 原生接口检查](../hia_portfolio_bridge_20261220/README_ZH.md)。这个核尚未部署到普通生成入口，没有净提速或神经训练结论。上游价值和费用仍需由实际模型校准，不能由原生正确性反推估计值正确。

下一项能改变根目标状态的验收，是在同一任务上真正生成至少两种相互约束的自然媒体，更新实际共享生成参数，并用同数据、同预算的 static / greedy / 期望效用 / NDU 对照展示结果。必须同时保留内容质量、跨模态一致性、完成率、各类真实成本和失败。只增加通道名称或更换内核语言，不会关闭这一项。

本地 HIA 功能证据已另补一轮明确的新恢复复核：源码/协议先推 `12886385`，然后同一原生文件对全部 376 唯一输入实际调用，全部匹配独立参考，完整参数、返回值和逐例日志已保留。见 [RESULTS_ZH.md](../hia_portfolio_requalification_20261220/RESULTS_ZH.md)。它修复当前可下载的本地功能证据缺口；旧文件仍丢失，远端 measurements 原请求 unknown 仍未闭合，且没有改变上述自然媒体验收条件。
