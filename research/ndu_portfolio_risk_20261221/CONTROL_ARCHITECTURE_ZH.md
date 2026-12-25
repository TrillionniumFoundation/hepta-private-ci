# 全模态 NDU 生成控制：训练、推理与产品接线

定位：用户提出的是共享生成系统的全模态训练与推理方法；“portfolio”是生成动作、续接价值和资源的动态组合，不是把文字、声音、图片、视频数值平均，也不只是选择现成模型输出。
本文给出架构建议与固定源码对接位置，不展开风险梯度证明或评分实现，不报告新增实验结果；可实现性不等于已经完成全模态大模型训练。

## 固定证据

- M：main `7e6060e2290d126527565933ba74a50836990ed0`。
- B：研究对象 `6bbb200946fc62dc32f817dbdbb80099738ac5ca`。
- R：研究头 `48d0160fee7c567fb0593591873050caa9832ff7`，分支 `research/ndu-completion-control-20261219-ec2b`。
- `B/R` 引用沿用此前审计：相关 Rust 与 joint_low_cost 文件在 B→R 未变；selected-trajectory 的新增实现单独归 R。本文不是一次新的全仓审计。

## 1. 观测初态与联合状态

初态为 \(z_0=E_\phi(x_{\mathrm{obs}},m_{\mathrm{in}},m_{\mathrm{out}},q,b_0)\)：仅用已观察输入、模态可用／必需掩码、用户任务与预算；q 是任务要求，不是隐藏答案。
未来目标、未生成媒体、未执行分支的结果不得进入 encoder、belief 或策略特征；训练标签可以进入损失和离线评价，不能泄漏到推理可见状态。

| 状态部分 | 必须表示的内容 |
| --- | --- |
| 共享及私有 latent | 共同语义、各模态当前 latent、实际已执行的更新；共享参数不等于每个 Cell 复制整套大模型。 |
| 部分媒体与时间轴 | token 前缀、音频片段、图像／视频进度、KV/decoder cache、对齐信息，以及已交付不可撤回的片段。 |
| belief | 从历史真实观察更新的条件不确定性、内容质量／失败信念；压缩 latent 未经检验不能自动视为充分 Markov 状态。 |
| 成本与责任 | 剩余 token/计算/内存/墙钟预算、已付成本、在途预留、队列时间、deadline，以及完成序列化／交付仍需支付的责任。 |
| 来源与版本 | run/task/objective、输入与观察身份、模型/encoder/head/weights 版本、generation、评价契约、原始执行回执及候选字节身份。 |

## 2. 全局质量不是独立 head 分数加权

评价对象是完整任务输出包 \(G_q(y^{text},y^{audio},y^{image},y^{video})\)，允许跨模态语义一致性、互补收益、叙述与画面对应、音视频同步等联合项。
必需模态的完成性采用 AND 约束，并与一致性／同步条件共同决定是否可 Emit；不能让一个高分通道补偿另一个必需通道缺失。
任务契约应区分“已满足交付条件”与“内容质量高”；不能将联合质量一般地替换为四个独立 scalar head 的固定权重之和。
推理时依据实际可取得的验证观察与校准预测决策；隐藏目标只服务训练／评价。必需输出掩码决定交付范围，不要求每个任务都输出全部模态。

## 3. Merton 幅度暴露与活动时钟

Merton 的配置幅度 \(\pi\) 直接乘噪声：\(dW/W=[r+\pi^\top(\mu-r\mathbf1)]dt+\pi^\top\sigma dB\)，方差率为 \(W^2\pi^\top\Sigma\pi\)，\(\Sigma=\sigma\sigma^\top\)。
只有在相应标准恒定机会集、CRRA、正定协方差及无约束内点条件下，才得到 \(\pi^*=\gamma_{CRRA}^{-1}\Sigma^{-1}(\mu-r\mathbf1)\)；配置约束和额外状态可能改变该形式。
物理活动率则改变时钟：\(\tau_i(t)=\int_0^t a_i(s)ds\)；相应 \(dX_i=a_i b_i dt+\sqrt{a_i}\sigma_i dB_i\)，单通道方差率为 \(a_i\sigma_i\sigma_i^\top\)，不是 \(a_i^2\) 倍。
独立通道作用于同一状态时，联合协方差率为 \(\sum_i a_i\Sigma_i\)；互斥时间片的局部生成元也按活动比例混合。
同时运行且噪声相关时，交叉协方差可含 \(\sqrt{a_i a_j}\Sigma_{ij}\)；因此“全部联合方差线性于 a”需要独立／正交等条件，不能省略相关噪声情形。
若生成元及运行收益／成本对 a 线性，在 \(a_i\ge0,\sum_i a_i\le1\) 下，当前状态控制通常可取极点；并列可混合，允许空闲时也可能不分配。这里没有自动产生逆协方差比例。
非线性吞吐、瞬时互补、凸成本、并发耦合或服务约束须由实际系统建模；仅有非线性价值／风险偏好不足以宣称 Merton 公式适用。**不作任何 \(\Sigma^{-1}\) 自动决定 GPU 比例的断言。**

## 4. 受控过程、有限动作 DP 与停止

可用受控扩散描述适用的连续 latent 演化，用跳跃／离散事件表示 token、媒体片段、工具观察与完成事件；这是一种待验证模型，不把真实 Transformer 强行等同于连续 SDE。
动作包括生成、精修、联合更新、验证、等待／取消和 Emit；world model 应提供条件联合核 \(K_\psi(ds',d\tau,dc,do\mid s,a)\)，保留后继质量、随机耗时、费用与观察的相关性，不能用平均成本替代逐路径准入。
在已声明、可枚举的有限状态／动作与预算／时限层上，DP 比较合法 Emit 的价值与各动作的续接价值；采用约定的 NDU 递推算子，不把非线性目标擅自替换为期望回报。
最优停止是“继续生成／验证”与“提交当前已完成候选”的比较；未完成状态不提供 Emit，不把不可行续接当成零值成功。连续状态离散化、学得核及有限覆盖的误差需要另行验证，不能称真实模型全局最优。
**Emit 必须提交同一个已评估、已冻结候选的原字节。** 如果仍需重新采样或会改变候选的解码，应作为新动作重新计费、观察并评价；确定性封装／交付成本也须计入预算。
状态提交、媒体生成与用户交付分别记账；已派发但未确认、取消后未结算、提交不确定均不得被记为成功或零成本。

## 5. 共享权重与控制器的训练／推理边界

训练候选应明确 encoder 参数 \(\phi\)、共享生成参数 \(\theta\)（含各模态 head/refiner）、策略 \(\pi_\eta(a\mid s)\) 及 world-model 参数 \(\psi\) 的共享／冻结关系；联合或交替更新都需记录真实参数变更。
全局任务目标同时约束训练总计算与每条推理预算；生成器改变公开状态会改变控制器输入，不能把“actor 权重冻结”误写成“整条行为策略冻结”。
训练成本包括编码、反事实分支、前向、反向、优化器、controller、验证与 I/O；部署路径 MAC 不代表训练总成本，相同步数不等于相同算力，墙钟与嵌套阶段不能重复相加。
推理固定获准的权重／策略版本，动态更新状态、belief 和预算；在线训练必须生成新候选并经过独立准入／发布，不能在同一回执链中静默替换 live weights。
现有 joint_low_cost 的目标是明确声明的仿射 NDU；非线性风险训练是扩展范围，不是其现有实现错误。冻结模型的再评分也不构成新的风险训练。

## 6. Hepta 端口与字段落点

下表区分已有端口与需新增／扩展的适配；拟议字段不是宣称当前 Rust 类型已经包含这些字段。

| 接线责任 | 具体端口／字段与固定源码 |
| --- | --- |
| 真实 encoder | 以 `CellInputEncoderV1::encode` 接 observation、scope/frontier，保留 consumed/truncated bytes；共享时用 `SharedEncoderDriver::encode` 绑定 request_id/generation/encoder_digest/input_digest。B/R · `codex-rs/hepta-neuron/src/cell.rs:113`；`codex-rs/hepta-neuron/src/shared_encoder.rs:146`。需安装真实媒体后端，不以 IdentityEncoder 代替。 |
| Cell 与模型执行 | `NeuronInferenceControlPort::execute_feature_view` 之前完成 admission；保持 model_id/head_digest/weights_digest、实际队列／期限与原始回执，随后决定及提交 Cell 状态。B/R · `codex-rs/hepta-neuron/src/cell_inference.rs:98`；`codex-rs/hepta-neuron/src/cell_population.rs:93`。 |
| 产品 provider | 安装 `AgentdIntelligenceInvocationProviderV1`，由 `provider.build` 组装同次真实 owner 输入；经 `with_intelligence_invocation_provider` 接入，而不是外部伪造 owner 回执。B/R · `codex-rs/hepta-agentd/src/config.rs:552`；`codex-rs/hepta-agentd/src/state.rs:641`、`:685`。 |
| world model／控制适配（需新增） | 从已发生轨迹建立联合转移、完成性与成本预测，绑定 model/law version、state/input identity、合法动作、预测误差及校准来源；有限投影可接 `GenerationCompletionModelV1`，不可把手填 profile 当作已学习的真实生成规律。B/R · `codex-rs/hepta-ndu/src/generation_completion.rs:44`、`:139`。 |
| 全模态不可变候选（需扩展） | 保存候选身份、各媒体不可变引用／字节摘要、对应联合状态、同步元数据、模型 manifest、验证结果及预留费用；在同一 task/profile 下整体冻结，禁止验证后替换某个媒体。现有 native V2 只提供已审阅原候选提交基础。 |
| 精确提交 | 沿用 `NativeCandidateBindingV1` 的 run_id/principal_id/session_id/decision_version/decision_digest/task_digest/profile_digest/source_request_id/source_revision/output_digest；`prepare_native_candidate` 绑定原字节，`commit_native_candidate` 核对 preparation_digest，保留真实终态／未知状态。B/R · `codex-rs/hepta-infer-worker-host/src/native_generation_exact_candidate.rs:128`、`:180`、`:202`。 |
| 权重候选 | `CellUpdatePortV1::propose` 绑定 dataset_digest、credit_profile_digest、trainable_mask_digest、base_bundle_digest、source_frontier、代际与预算；它返回不可变更新提案，不负责自动替换在线模型。B/R · `codex-rs/hepta-neuron/src/cell_update.rs:21`、`:59`。 |

## 7. 三阶段实现

| 阶段 | 实现范围 | 退出条件，不是本次已取得结果 |
| --- | --- | --- |
| 一：贯通真实数据与提交 | 在可核验小任务上装真实 encoder、联合状态、Cell/model 端口、provider 与原候选 Emit，先固定生成器／控制契约 | 无目标泄漏；同一请求的 admission→真实观察→合法决策→原字节提交可回读；完成条件与预算不靠合成成功回执补齐。 |
| 二：联合训练与控制更新 | 在共享参数上训练生成器和策略，校准 world model；保留 AND／同步质量与真实计算约束，新增风险目标使用各自已验证的实现 | 权重、目标、生成概率律、评价及计算账本一致；区分冻结重评分和实际新训练；训练／部署策略分别验证，不作未经实验支持的泛化或速度声明。 |
| 三：扩展到全模态产品 | 扩展自然文字／声音／图像／视频任务、流式并发和恢复，完成生产 provider、模型版本发布及端到端验收 | 全模态同源语义／时间同步、不可变交付、实际费用与故障终态闭合；HIA 仅在已核验控制／状态算子上逐步替换，单核资格不等于全模型加速。 |

## 8. 已有能力与新增架构的分界

- M 已有 shared encoder／Q24 stem／Cell 生命周期；这些接口和固定数值机制不是全模态 foundation model。参见 `codex-rs/hepta-neuron/src/multimodal_stem.rs:178`、`cell.rs:301`。
- B/R 已有真实 joint_low_cost 联合训练实现；`research/ndu_completion_20261219/joint_low_cost_training_20261221/THEORY_ZH.md:30` 明确它是仿射 NDU，不含额外一般递归 driver。
- R 的 `research/ndu_completion_20261219/selected_trajectory_training_20261221/train.py:1` 已是新增训练实现，**不是 design-only**；同目录 `BCD_INDEPENDENT_REVIEW_ZH.md` 的静态审阅不能代替、也不能否定另行取得的运行资格。
- B/R 新增有限完成控制和 native V2 原候选提交，M 没有相应新增文件；不能把研究分支能力写成已合入指定 main。
- 普通产品仍须实际安装 provider；B/R · `codex-rs/hepta-infer-worker-host/src/native_cli.rs:129` 仍拒绝未具备逐步绑定的 output-generation 与 intelligence/context 组合，本方案不绕过该边界。

本文件的设计建议不构成新增运行或验收结论；本目录另行记录的证明、训练和评分须按各自执行回执判断，不能以架构图代替实际接线。
