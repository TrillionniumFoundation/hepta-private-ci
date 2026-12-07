# 真实 agent 观测接入：已有模型合同、可训练目标与首个样本

## 审查范围与结论

本报告只读审查 `hepta-private-ci` 的 `9c0dd24a40723fb1b4529530eb35d4c2bf11928f`。这次静态审查未连接 Hepta/x230，未取得实际用户轨迹，未执行模型、拟合或修改生产代码。该主机的部署、当前配置、原始数据可用性由另一审计线程盘点。随后版本化编码器的实现和 native 测试单独记录，不在这份静态合同报告中计算为实机训练成功。

**当前最短路径是先接入一个有真实字段、固定动作集合和因果顺序的窄动作模仿任务。** 现有严格 SourceSet 能在共同特征 ABI 上训练并合并小型 affine action head；它没有把外部 agent 的文本、工具参数和内部推理轨迹转换为该 ABI 的语义编码器。另一个已实现的 terminal-cell 家族可直接从符合约束的真实 ledger 学习动作的终端价值，但它是常量状态表格模型，而且拒绝 reserved V3 记录。不能把这两条路径互换，也不能将任意文本摘要的哈希当作 HCSN 生理状态后宣称完成 foundation model 训练。[S1][S3][S8][S10]

## 1. 已有模型家族究竟接收什么

| 既有实现 | 实际输入与输出 | 本轮接入用途 | 必须保留的边界 |
| --- | --- | --- | --- |
| `CellActivationIdentityEncoderV1` → `CellHeadV1` | identity 接收 5–256 个非负 Q24 坐标，范围 0–8；原样复制。head 输出 1–16 个动作分数、value、uncertainty，使用 i128 累加与 Q24 向零截断 | 可解释结构化特征上的局部动作分类；可沿 SourceSet 更新动作行 | identity 不做 tokenizer、embedding、归一化或基础模型 forward；输出分数不自动成为校准概率。[S1][S2] |
| `CellHeadUpdateLearnerV1` 的 action-only / SourceSet profile | 更新入口进一步要求特征宽度 ≤64；严格一热动作标签；共同 parent、encoder、动作顺序/语义与 target recipe | 多个原始 source 的共同任务行为模仿 | SourceSet 最多 16 个 source context、256 条训练行；action-only 冻结 value、uncertainty 和 abstain threshold；并非任意无限用户模型聚合。[S3][S4][S5] |
| `CellReadoutModelPortV1` | `drive=x`，预测约为 `round(x*w/Q)` 的对角重建 | 固定特征重建或数值/运行路径检查 | 残差是重建残差，不能称未来预测、工具选择或语言理解。[S6] |
| `HcsnShadowReadoutV1` | 七个有确定物理含义的 flow 特征：事件数、两类 marked-event 数、first-risk、margin、occupation、continuation | 已固定 flow 语义的 streaming readout | 是只读 artifact 消费接口；特征生成在外；legacy initial-active-risk 与 full-population-risk 是不同观测律。[S7] |
| `HcsnPenPhaseV1` | 8 个 x/y 点，共 16 个 0–100 坐标；24-cell FP32 动力学；48 特征；10 类 logits | 真实笔迹轨迹分类，与输入单位和标签都有明确含义 | 此接口加载冻结 10,664 字节模型并只读预测；不能用文本 token 替换笔画坐标，亦不能把已有推理接口写成已具备在线更新。[S9] |
| `TerminalCellProfileV1` / tabular terminal value | 从真实 ledger 的 DecisionV2 取所选 action，从独立 Outcome 取终端 value；同一固定 state 的每动作值 | 直接测量一个固定环境下实际动作的终端价值 | 必须共同 objective、run snapshot、action set、unit profile，满足每动作最少样本；拒绝 reserved V3、非终端/缺 value/异构状态，不能跨普通任务直接混训。[S8] |
| `PinnedCognitiveRanker` | query 的内容哈希是查表键，memory 的精确 revision/content 是动作键 | 对已见 query、已准入 memory 做有限重排 | 源码明确不是 embedding，未见 query 全排名 abstain。哈希在此是分类标识，不提供语义泛化。[S11] |
| `MultimodalStem` | 已编码 Q24 数值向量，经固定 affine projector 后拼接 missing mask | 统一已明确编码的多个数值模态 | 输入本身仍需有语义；存在 affine stem 不等于已有文字/图像/音频 encoder。[S12] |

## 2. 严格 SourceSet 已经闭合的部分与尚未提供的部分

数值路径是明确的。令每行扩展特征为 `x̄=[x;1]`，动作标签为一热向量 `y`，共同父头为 `W₀`。action-only 使用包含 bias 的父参数正则：

\[
\min_W\;\sum_i\|W\bar x_i-y_i\|_2^2+\lambda\|W-W_0\|_F^2,
\qquad W=(B+\lambda W_0)(A+\lambda I)^{-1},
\]

其中 `A=Σ x̄x̄ᵀ`、`B=Σ yx̄ᵀ`。各 source 的 Q48 i128 moments 可在共同坐标与目标语义下相加；FP64 求解后冻结为 Q24 artifact。它提供的是这个有界线性问题的求解，不能把公式直接扩展成任意非线性 HCSN 隐藏权重或语言基础模型的训练公式。[S3][S4]

严格 per-source retention 要求每个规范化 source 都有非空、明确归属的 holdout group，并要求各组 action loss 不增加，以及原有 aggregate/pointwise guards。它保护已声明的保留样本，不认证未知任务、用户独立性、标签真实性或真实效用。训练和 retention 的 input digest 必须分离；实际同一输入不能通过换 row ID、追加 episode ID 或加随机噪声伪装成独立 holdout。[S5]

生产库已提供 `with_cell_head_memory_replay_v1` 与 `with_policy_owned_cell_head_reserved_memory_replay_v1`：在实际 Memory/原 Ledger owner 作用域内复核完整 source-row payload，另行消费严格 ModelUpdate，再进入原 journal 的 admit/run。Memory 文档解码得到的 descriptive rows 不能自行构造真正的 `SharedFeatureBatchV1`。该接口要求宿主提供已编码的真实 rows，并明确不提供所有早期预处理授权、外部 issuer 或 daemon routing。[S13][S14]

因此，以下四件事仍必须由实接适配完成，不能用一个非零摘要代替：

1. 从实际 agent 的原始、决策前输入中生成确定数值特征，并保留原始观测与转换版本；
2. 将真实 teacher 的动作对应到冻结的有序 candidate ID，保持每个参数槽的语义；
3. 将输入、发生在其后的动作与独立结果观察作不可倒置的关联；
4. 由实际 encoder owner 生成私有 batch，并沿当前 Replay/ModelUpdate、journal、publication/adoption 的原有边界流转。[S1][S10][S13][S14]

## 3. 当前原生观测能证明哪些事实

`AgentdObservedInvocationInputV1` 保存真实 `CalibratedDecisionRequestV1` 和 canonical run context 的完整结构化 bytes。候选包含 `candidate_id, legal, hard_veto, utility, calibrated_confidence, ood_score, assignment_probability, support_digest`；请求还带 risk class、校准/OOD/完整性绑定。该记录不含所选动作与后续 outcome，因此可作为防止标签泄漏的输入边界。[S10][S15]

但源码也明确：它不包含 teacher token/tool trace；捕获打开前已存在的 Decision，不能靠相同 join ID、时间戳或事后 relation signature 变成有已证明先后关系的新训练样本。reserved V3 将原始 reservation/capture 链与后续 decision 的 envelope/trace/prepared-policy commitments 分开；普通 V2 消费者不能丢弃这段 ancestry 后兼容处理。[S10][S16]

`NativeTerminalObservationV1` 提供 run/thread/turn/model/provider、request/source/correlation/output 的 commitments、可选 output-token 数、物理结束状态和 boundary。它本身既不是完整文本/工具轨迹，也不是 usefulness label。`AuthenticatedOutcomeV1` 的 value 可以缺失；真实 terminal 学习目标需要独立 observer 的签名、单位、终端/最终化信息及对应原始证据。`Completed`、exit 0、输出较长或哈希相符均不能自动映射为 value=1。[S17][S18]

这给首条实机数据一个清楚的验收标准：**先拿到同一真实 invocation 的决策前原值、实际所选动作以及原始 source 关联；再分别记录后续结果。** 若只有终端摘要，只能称原生运行捕获完成；若只有 teacher 的动作标签，可以做动作模仿但不能声称学到了效用；若有独立有效 outcome，才具备进一步评价真实任务收益的目标。

## 4. 首个可训练窄任务：固定两候选的结构化路由模仿

本节定义**独立版本化适配设计**，不声称 x230 已拥有这些记录。优先使用主机盘点确认的两个实际、长期语义不变的 candidate ID，冻结顺序 `[a₀,a₁]`。不在研究端臆造 `read_file/search` 名称，不把任意变长工具参数等同两个动作。若主机只有一个始终不变的动作类别，首轮没有可评估的二分类学习信号，应如实报告。

### 输入 recipe

仅用原始 structured request 中的决策前字段，设置一个有明确单位的 14 维 profile：每个候选依次取 `legal`、`hard_veto`、`calibrated_confidence`、`ood_score`、映射到 `[0,1]` 的 `utility`，共 10 维；再取 risk class 的 3 维 one-hot 与 `minimum_confidence`，共 14 维。布尔使用 `0/Q`；概率按公开固定 Q32→Q24 规则量化；utility 的固定区间 `[L,U]` 在采样前冻结，使用 `(u-L)/(U-L)`，区间外拒绝或进入明确的 OOD 分支，不能逐样本自适应缩放。所有坐标均属于 identity encoder 接受的非负范围。[S1][S15]

刻意不把 `selected_candidate_id`、assignment 随机 draw、后验成功率、outcome、文件名/用户 ID/episode ID 的哈希写入特征。candidate ID、原始全文和所有 digest 用作外部身份/来源绑定。对标签不在固定两候选内的 SlowPath/Abstain，需要保留为单独评价事件；不能悄悄丢弃后只报告“成功路由”子集。该初版只允许 deterministic assignment，并冻结 policy/generation、objective class、score semantics 和原 policy 的 maximum-in-domain OOD 阈值；否则相同 14 维输入可能因未编码阈值改变而获得不同标签。

即使冻结上述上下文，Q24 仍有损。原 utility 两个 Q32 raw 值仅差 1 时，归一化舍入可产生相同 14 维坐标，但原 deterministic policy 按 utility、confidence、ID 排序仍可能选出不同动作。因此不能声称全域精确复现；最终门控必须保留原 Q32 policy，后续评价需按决策 margin 分层并保留碰撞/拒绝样本。独立测试将构造这个反例，而不会将其排除后宣称精确等价。

### teacher 目标

从同一次已证明先后关系的实际 teacher decision 读取 `selected_candidate_id`：选 `a₀` 时 `y=[Q,0]`，选 `a₁` 时 `y=[0,Q]`。保留 teacher policy/model 版本、动作语义、原始 request 与 decision 的绑定。没有 value label 时使用现有 action-only profile，value/uncertainty/threshold 原样冻结。[S4][S10][S16]

此设计学习的是“在已有候选评分/约束输入下复现这位 teacher 的路由决定”。utility/confidence 本身由上游产生，因此它首先验证真实样本→owner encoding→SourceSet fit→fresh inference 的闭环；若仍需支付上游完整模型成本，就不能称它替代了该模型或减少了推理费用。应同时报告既有确定性路由规则的精确成本与准确率，避免把学回一个更简单的规则当成智能突破。

### 首个真实样本与首次可评价训练是两件事

首个样本无需编造数字：记录原始 `request_bytes`、冻结的两 candidate ID、14 个由该 request 确定提取的 Q24 数值、实际 teacher 所选 ID、原始 capture/reservation/decision 关联、source owner/profile/route/target recipe 版本。未获得实际值的字段保留缺失状态，整行不进入 fit。随后在后续事件中单独附加真实 outcome；不回填到输入。

一条样本只能验证接入与格式。首次训练与评价需要预先规定的后续独立样本、两类有效支持、逐 source retention、时间/任务分割及 OOD/拒绝统计。严格入口会拒绝输入重合；重复出现的相同 14 维向量不能跨 train/retention 冒充不同输入，也不能为绕过该限制增加 ID 坐标。最短闭环应报告实际通过/拒绝的行数、原始编码开销、hash/I/O/授权开销、求解开销、部署 Q24 输出与旧任务损失，而非仅报告 solver 时间。[S4][S5][S13]

## 5. 若目标必须是“其他 AI agent 的工具轨迹”

上述结构化路由不是通用工具轨迹蒸馏。要接入真实外部 agent，仍需显式的 observation/action adapter：

| 需要的原始事实 | 合法的窄表示 | 当前接口尚未自动提供的部分 |
| --- | --- | --- |
| 下一动作前可见的真实工具结果 | 有单位的 exit code、匹配数、是否截断、返回字节/行数、请求阶段等预先固定坐标；不泄漏未来结果 | 捕获实际工具事件与其时间顺序，并为每字段定义来源/归一化/缺失含义 |
| teacher 真实选择的工具 | 冻结的 2–16 个工具类别 ID，一热标签 | 把外部工具名映射到同义且稳定的 candidate 语义；处理未知工具/版本 |
| 工具参数 | 只能先固定一个有限参数模板任务，或把参数生成保留给原 teacher | affine finite-action head 不输出任意长 JSON、shell 命令或代码补丁 |
| 文本问题或代码语义 | 若要跨语义泛化，需可验证的 tokenizer/embedding/encoder 实际产物及其版本；明确谁运行它、成本多少 | 现有 identity、affine stem、哈希查表均没有补上通用语义 encoder |
| 有用性 | 独立任务判据，如实际测试通过、用户确认或指定验证器；带修正/终端时间与单位 | teacher 自己选择某动作只支持行为模仿，不支持该动作优于备选动作的因果结论 |

在真实字段可得时，“固定工具类别的下一步选择”可沿现有小 head 家族做首项外部轨迹研究。任务边界应收窄到这些数值观测确实足以决定行动的工作流；若成功取决于尚未编码的文本语义，就应把不可观测部分列成 blocker，而不是散列文字后让模型记住训练 ID。现有代码可承接有限任务的数值后端，尚不能据此宣称把所有现存大模型长处合成为一个 foundation model。

## 6. 与本轮 HCSN/通信实验之间仍隔着的合同

我们的 8-cell / 28-state / 3-message 研究网络与 native Q24 action-head ABI 是不同模型路径。研究中的 query-gated 8 参数浮点 head、归一化、FP32 部署与 native Q24 中固定 action rows、父参数正则、identity owner 不可直接混用。转换必须冻结 source semantics、坐标单位、取样时刻、scale/offset、量化规则与 message freshness；由实际 owner 生成 batch，不能把 NPZ 数组改标签充当 private capability。[S1][S2][S4]

已完成的 late-message 存储复核显示 12/12 case 的 event features 有非零响应，但最小 per-case max 幅度约 `4.842877388e-8`，小于 Q24 的一量子 `2^-24≈5.960464478e-8`。因此浮点“能感知到”不推出 Q24 桥接后仍能辨识。最终是否量化丢失还取决于基值和固定缩放；这里仅指出已观测信号幅度与目标量子相比的风险，没有运行新模型或给出未测的量化结论。该探针也未训练或证明任务准确率。证据为同研究目录的 `late_message_probe_review/LATE_MESSAGE_AUDIT.json` 与 review。

另一个独立问题是时间：若观测在最后一次边刷新后才到源 cell，sink 没有获得相关信息，任何共享固定 head 的训练/权重编辑都不能凭空恢复该信息。事件驱动刷新能补一条实际信息通路，但不能把这一结构性可达性结果当成学习收益。

## 7. 实接应逐项关闭的具体缺口

| 缺口 | 完成的可观察证据 | 不能冒充完成的东西 |
| --- | --- | --- |
| 真正数据入口 | 同一次实际 invocation 的决策前原值、动作、后续结果各自保存且有原始关联 | 示例 fixture、人工填写标签、只有输出 digest |
| 编码语义 | 原始字段→坐标的冻结可重算 recipe；缺失/OOD/单位明确；实际 encoder-owner batch | 任意文本 hash、事后选 normalization、给数组换 generation |
| 固定动作解释 | canonical ordered IDs 与工具/路由含义、版本绑定，未知动作有明确定义 | 把所有工具/参数摘要映成任意小整数 |
| teacher 与效用目标 | 明确区分 one-hot 模仿标签、独立 value/任务判据、未观测 counterfactual | 将运行完成或teacher自评等同有用工作 |
| strict SourceSet 实际消费 | 原 owner 当前 Replay + 原 model-update consumer + 原 journal receipt；逐 source retention | 已有库函数、静态类型、集成fixture通过即声称daemon已接通 |
| 真实收益 | 独立后续样本的 task/error/retention、总体覆盖率、总成本及退化路径 | solver 微秒、训练集拟合、均值改善掩盖单 source 回退 |
| HCSN-native 桥接 | 同语义编码、数值范围、FP32/Q24 与消息时序的真实 readback | 单独浮点可达性或笔迹模型结果 |

此清单约束的是当前已明确的接入工作。它不把外部 host 还未盘点的结果写成失败，也不把尚未取得的真实数据写成存在。

## 固定源码引用

全部链接固定到同一 commit；`ONLINE_SOURCE_MANIFEST.json` 记录每个文件的字节数、SHA-256、Git blob SHA。四个关键文件还通过 GitHub 直接 readback 的 blob SHA 与本地核对。

- [S1 Cell activation identity encoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-neuron/src/cell_activation_identity.rs)
- [S2 Native Q24 head and action input contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-neuron/src/cell_action_head.rs), [head arithmetic](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-neuron/src/cell_head.rs)
- [S3 SourceSet construction and common semantics](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-neuron/src/cell_head_action_only_source_set.rs)
- [S4 Parent ridge objective](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-neuron/src/cell_head_ridge.rs), [action-only targets](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-neuron/src/cell_head_update_action.rs), [update dataset bounds](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-neuron/src/cell_head_update_data.rs)
- [S5 Per-source retention](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-neuron/src/cell_head_update_source_retention.rs)
- [S6 Diagonal reconstruction model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-neuron/src/cell_readout_model.rs)
- [S7 HCSN seven-feature readout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs)
- [S8 Owner terminal-cell fitting](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-bellman-operator/src/owner_terminal.rs)
- [S9 Native HCSN PenDigits model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs)
- [S10 Predecision capture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-agentd/src/predecision_input.rs), [complete input encoding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-agentd/src/predecision_input_wire.rs)
- [S11 Read-only cognitive ranker](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-agentd/src/cognitive_ranker.rs)
- [S12 Numeric multimodal stem](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-neuron/src/multimodal_stem.rs)
- [S13 Memory/ModelUpdate source consumer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-agentd/src/cell_head_memory_source.rs), [exact payload binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-agentd/src/cell_head_memory_source_binding.rs)
- [S14 Reserved original-owner composition](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-agentd/src/cell_head_reserved_memory_owner.rs)
- [S15 Actual calibrated request fields](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-intuition/src/calibrated.rs)
- [S16 Original reservation fields](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-learning-ledger/src/input_reservation.rs), [Decision V3 ancestry](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-learning-ledger/src/reserved_decision.rs)
- [S17 Native terminal observation and signed result](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-agentd/src/native_terminal_capture_protocol.rs)
- [S18 Independent Outcome and missing-value semantics](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/codex-rs/hepta-learning-ledger/src/causal_v2.rs)
