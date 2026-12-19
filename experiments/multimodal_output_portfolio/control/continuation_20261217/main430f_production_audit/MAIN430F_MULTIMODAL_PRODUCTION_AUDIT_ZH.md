# 固定 main 430f：多模态生产接线语义审计增量

## 1. 结论与范围

本轮完整静读 30 件、481172 字节、12872 行。它使本人五项旧 partial 成为全文覆盖，另有 25 件在所对照三份阅读账本中未曾列为全文。这个数字不等于“全仓已全量语义审计”，也不宣称其他代理从未读过这些文件。逐件完整 Git SHA、SHA256、字节、行数、实际阅读范围及旧范围保存在 SOURCE_READ_LEDGER.json。

固定 main 为 `430f7da79585611adc14e192c1c349aa822f37ee`。对上次 `009f20254945e6a3b7220c9f43a22a0522d35940` 的完整 compare 为 ahead 15 / behind 0，净变化只有 `organ_registry_lifecycle_tests.rs` 新增四行断言；生产源码净变化为零。因此下文是补足旧盲区，不是把十五次提交误报为生产回归。该测试只读实际差分及相邻上下文，没有列为第 31 件全文。

真实 provider 执行到独立 Observer、再到 owner 终态学习账本的入口存在；当前所读 native provider 入口只构造文本请求。共享 encoder 和 Q24 多模态 stem 也有实现，但其输入合同接收已经形成的特征，不能代替原始媒体处理、物理 encoder forward 和四模态 decoder 的生产接线。[S06–S15]

本轮没有发现需要立即改变权限或算式的新增运行时缺陷。发现两处可核的注释与实现范围不一致，给出了不改变 V1 行为的完整候选差分；更大的生产缺口必须另做带真实输入与 owner 边界的接口变更，不能靠注释修订宣称闭合。

## 2. 必须修正的旧状态判断

| 旧判断若如此表述会失真 | 本轮源码证据 | 应采用的状态 |
| --- | --- | --- |
| 没有真实 learner / 生产 owner 入口 | Agentd 实际组合 ledger、intelligence、plasticity、shared-terminal owner；proposal 检查七类证据；native learning 可持久化 provider 观测。[S01–S04,S14,S15] | 已有真实受限路径；完整 NDU 梯度到可授权参数更新仍须按新 profile 接线。 |
| 四模态 portfolio 没有进入程序 | 独立 Cargo binary 用 path 模块引入 MP1 owner/protocol；不是必须从 lib 导出才可运行。[S26–S30] | 有可执行有限研究协议；它不运行 encoder/decoder。 |
| SharedEncoder 一次调用就是一次新模型 forward | RecordedFeaturePort 返回已有特征，源码明确不是新 Qwen forward。[S06,S07] | 是一次 driver 调用；物理工作和费用须由具体 driver 原件证明。 |
| 多模态 stem 已接四种原始媒体 | ModalityInputV1 是已形成的 Q24 特征；stem 做投影、缺失掩码和摘要。[S08] | 有特征融合，不等于 tokenizer、PCM、图片、视频解码链闭合。 |
| NDU 递推 / covariance 已是全局随机效用 critic | recursive 明确 scalar、zero-noise；covariance 是有限维 F64 shadow。[S19–S22] | 保留数值核范围，不扩成学习式一般 NDU、总体误差或全局最优。 |

旧 partial 的增量也要收窄：plasticity_host 与 plasticity_owner_evidence 原范围已覆盖生产主体，这次主要补齐测试尾部。runtime、bootstrap 与 neuron/lib 则补读了此前未完整覆盖的生产内容。没有把重新阅读算作新实现。

## 3. 真实调用链与断点

### 3.1 Provider 到终态学习存在，但入口是文本

native CLI 先解析配置，建立 Unix final-use authorizer 和 durable control journal，再读取有界 UTF-8 prompt。AppServerModelDriver 的 run_once 建立当前 agent/generation/home/session/model 边界，构造 `UserInput::Text`，实际发送 TurnStart 前持久化 dispatch binding、重验 owner 并取得最终使用 token。未知执行只 reconcile，不能再发一次物理请求。[S09–S12]

`run_intelligence_with_learning` 与 `run_intelligence_with_durable_learning` 是真实 API。前者取得独立 Observer attestation 后提交 owner；后者先落持久请求，再落签名答复，然后 commit，恢复时读取已有尝试/历史回执。它们不把 provider success 自动变成质量标签，不通过重放模型补造结果。[S14,S15]

NativeTurnObservationOwner 在 opt-in 后保留实际请求字节、typed terminal DTO 与已结算输出。其 256 条/16 MiB 是 retained serialized payload 口径，明确排除 RSS 与调用者 Arc；不宣称完整原始 JSON-RPC 流或逐 token 全记录。[S13]

尚缺的接线是让这条 owner 流程承载有界多模态请求和输出原件，而不是从 CLI 外塞回四个 hash。最小修改位置是 S09/S10/S11：先新增明确版本的 typed media 输入及 canonical payload binding，再接实际能力允许的 backend；旧文本合同不变。capture/source/Observer 合同也要同步绑定输出类型和 bytes。backend 不支持的模态应拒绝，不能用非零摘要冒充生成。

必要集成验收：media manifest 原字进入派发身份；替换 media/preprocess/model 任一身份被拒；unknown/retry 不产生第二次执行；输出从可解码 bytes 得出摘要；原权限、取消和持久恢复门继续有效。本轮只定位变更和验收，未生成未经证明的通用 media adapter。

### 3.2 Encoder 初值：Q24 特征融合不能追溯原媒体工作

SharedEncoderOwner 校验 request/generation/encoder/input/feature digest，只调用一次配置 driver，并向 cell id 集提供同一不可变特征。它允许合法的“读取已生成特征”driver；S07 是具体证据，故不能把该调用计数填成物理 forward 次数或训练成本。[S06,S07]

MultiModalStem 每个模态是有界 Q24 affine projector；参数、manifest 顺序、generation、缺失 mask 和拼接均有真实代码。source digest 覆盖模态 id 与 Q24 输入；原始媒体 bytes、时间窗、重采样或 decoder 算法没有从该类型自动恢复。[S08]

最小真实桥应新增 raw-media-to-feature producer，把媒体 checksum、解析/时间窗规则、掩码、模型/权重/tokenizer/preprocess 版本、实际输出 words 和新执行/缓存读取状态一起冻结，再经 owner 核当前使用与预算后转换到 Q24 接口。缓存重用合法，但要保留缓存身份及原 producer 原件；不能把引用缓存记作新 forward。

验收须分开证明“原 bytes 到特征内容”与“多个 cell 读取同一 artifact”。hash、Arc 复用或 driver count 只能完成后者的一部分。

### 3.3 Output portfolio：有限状态 owner 不执行输出生成

FeedbackGenerationOwner 与 MP1 检查 snapshot/version、refinement、剩余预算及 emit 条件；emission 要求四个非零输出摘要。MP1 明确限固定 profile：最多两次 refine，固定初值/decoder/refine 成本和小索引范围。CHOOSE 的 action values 来自调用者；REFINED/EMITTED 的 latent/output 身份也是外部输入。[S24–S27]

这些检查保护有限协议一致性，不能证明 action values 来自 joint NDU critic，不能验证四份输出真的生成，也不能把固定成本当成任意模型的实测成本。应新增独立版本接实际 producer/decoder/费用回执，在旧实验之外验收；不把历史 MP1 改名为通用生产 NDU。

### 3.4 Joint critic 与 credit：有数值核和 owner 账，中间量不能凭 digest 补齐

Conditional moments 处理同一声明 stratum 的 2–512 个成对 increment/utility，中心化并按 population divisor n 计算。源码要求上游保证 provenance 与 pre-boundary 信息；相同 conditioning digest 不证明条件识别。Covariance profile 限维度、时长、数值范围与条件数；Cholesky 回归检查 F64 residual，并区别 increment covariance 与 rate covariance。这些是有限数值门。[S20–S22]

ProjectionJournal 保存 bounded、checksummed preference/utility/selection/revoke 身份；dynamic plasticity resolver 核当前选中的有界调制向量、eligibility 与 broadcast。bootstrap 的 modulator 数值来自固定 descriptor，不在该处从四模态回报算出 NDU 梯度。[S02–S04,S23]

OutcomeCreditClosure 真实校验 Outcome 与独立 CreditAllocator 的签名绑定，保持守恒及 partial append 回执。它是信用分配的验证入口，不是已经实现的 NDU credit 算法。[S17]

下一最小 critic 接线应先提供真实联合行及不可变来源：state/history、action、同一 atom 的 payoff/next-state、clock/reset，以及模型确实定义了的 innovation。原数据没有 Brownian 增量时保持缺失，不能为了 z 回归接口伪造 W。然后才用现有核和已发表误差预算核固定 critic 的误差、可行集合与实际部署策略。owner 批准与数学正确性是独立验收。

## 4. 更新后的阻塞矩阵

| 项目 | 固定 main 源码状态 | 仍需的真实验收 |
| --- | --- | --- |
| B1 owner / learner | 有 runtime、plasticity、native signed terminal ingress，不能写成全部不存在。[S01–S04,S14,S15,S17] | NDU profile 的 mask、credit、成本与发布权限；研究分支 Terminal-table V2 用自己的固定 source 工程门。 |
| B2 joint NDU critic | 有 paired moments、covariance shadow、零噪声递推、projection 身份。[S19–S23] | 联合执行数据、状态/控制、训练/部署误差及 clock/reset；固定 η 经验 CE 不替代一般 driver。 |
| B3 自然控制收益 | 本轮没有新增实验结果。 | 同任务/费用/观察条件基线，冻结自然数据与独立评估，真实输出质量。 |
| B4 四模态模型 | native entry 为文本；stem 接 Q24；MP1 接外部值及摘要。[S06–S15,S24–S30] | 原媒体→真实 encoder→可观察初值→决策→真实输出 bytes 的完整 lineage。 |
| B5 资源成本 | composition 是声明 logical bytes；native slot 不是 provider RAM/费用；capture 限序列化保留量。[S12,S13,S16] | 明确计量口径和缺测拒绝，不替换 RSS、独占 peak 或 decoder 费用。 |
| B6 HIA | 本轮未新增完整 HIA 源码/张量/GPU 阅读或运行。 | 沿已有独立资格与后端证据账，不由 Rust 静读外推。 |

本报告只固定 main430f。ROOT 已发表的联合 law、经验 CE、严格区间、工作回执、缓存 V4、observed-fit、process-memory、private Terminal-table V2，不因尚未在 main 出现而重新写成“未实现”。其编译/测试/格式化/科学范围属于各自 source/run 原件；本轮未再次验收或更新队列状态。

## 5. 两项兼容的最小注释修订

1. S06 把一次 driver 调用写成“一次 physical Encoder call”，与 S07 实际 RecordedFeaturePort 不一致。候选改为“至多一次配置 driver 调用；成功返回共享不可变 artifact；这不单独证明新物理 forward 或成本”。
2. S08 常量注释称上限为 affine parameters，实际只限 `input_width * output_width` 权重 entries；bias 另有最多 1024 项。候选只说明现有 V1 口径，不静默收紧已接受的域。最大存储标量数可达 262144+1024=263168，不能只用该常量报全部参数，更不能当 RSS 上界。

CONTRACT_COMMENTS.patch、两个完整候选源和 PATCH_IDENTITIES.json 含固定前像/后像；剔除 doc-comment 行后逐字不变。公式、参数校验、cfg(test)、权限、DENY_ALL 和 owner 行为均不变。这只关闭两项语义标注错误，不关闭物理 encoder/raw-media/全局 NDU 缺口。

候选没有 AST/import、编译、测试或 fmt。由 ROOT 核当前研究前像后决定应用，不能据本报告称“已落主仓”。

## 6. 本轮逐件原件

S01–S30 均按固定 main430f 全文读取；bytes / lines 是实际 UTF-8 文件。SHA256、阅读范围及旧账本关系见 SOURCE_READ_LEDGER.json。

| 号 | 路径与固定源链接 | 完整 Git blob | bytes / lines |
| --- | --- | --- | ---: |
| S01 | [codex-rs/hepta-agentd/src/runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-agentd/src/runtime.rs) | `03c44e6e8dab34632e9a85ecbbf8be2d2ed4b0d3` | 21991 / 574 |
| S02 | [codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs) | `9916ec5ab7751b981738d993bd441480fd672b29` | 34348 / 936 |
| S03 | [codex-rs/hepta-agentd/src/plasticity_host.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-agentd/src/plasticity_host.rs) | `163677cb0b6320b7d027597d85bb8aa9dfbf232f` | 49395 / 1272 |
| S04 | [codex-rs/hepta-agentd/src/plasticity_owner_evidence.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-agentd/src/plasticity_owner_evidence.rs) | `c3db02b42db094556889774b40306198292dc27e` | 52605 / 1438 |
| S05 | [codex-rs/hepta-neuron/src/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-neuron/src/lib.rs) | `3aefbb428544b6f13044ea00329d2535e8e50711` | 16807 / 449 |
| S06 | [codex-rs/hepta-neuron/src/shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-neuron/src/shared_encoder.rs) | `de693d7e60bbee25ce132f63c6c93d643e65f5a7` | 11146 / 361 |
| S07 | [qualification/cell_circuit_route_20261208/native_profile.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/qualification/cell_circuit_route_20261208/native_profile.rs) | `5305246590f1b171cd9820de32d2543aff62d9ee` | 11015 / 282 |
| S08 | [codex-rs/hepta-neuron/src/multimodal_stem.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-neuron/src/multimodal_stem.rs) | `624e4fcbd86d3d0b6604015db547d0a416b3afa9` | 21603 / 638 |
| S09 | [codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs) | `e1722f4f219ef60c0672159508239531c106be58` | 4046 / 98 |
| S10 | [codex-rs/hepta-infer-worker-host/src/native_cli.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-infer-worker-host/src/native_cli.rs) | `c8d43e5469dacbe094a7ef40f7d0c2132dfe4586` | 5076 / 130 |
| S11 | [codex-rs/hepta-infer-worker-host/src/native_app_server.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-infer-worker-host/src/native_app_server.rs) | `9879a974af05c094450fe4fe3c02335035fd23b1` | 67440 / 1593 |
| S12 | [codex-rs/hepta-infer-worker-host/src/native_run_control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-infer-worker-host/src/native_run_control.rs) | `3fa347b310b5f00655d8ae0f0d83679763de0732` | 8723 / 239 |
| S13 | [codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs) | `a09659a2811107415306935ea6bb054d839289a2` | 11046 / 300 |
| S14 | [codex-rs/hepta-infer-worker-host/src/native_terminal_learning.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-infer-worker-host/src/native_terminal_learning.rs) | `01f5f2095c414e8f56b011d017ba0af92b96394b` | 15134 / 369 |
| S15 | [codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs) | `53336447ef0547710f0dcde66e888f95e2b49f1e` | 21167 / 513 |
| S16 | [codex-rs/hepta-infer-worker-host/src/composition.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-infer-worker-host/src/composition.rs) | `4bcd105edea9d89dd68500c935cfac0f214f872c` | 23363 / 656 |
| S17 | [codex-rs/hepta-intelligence/src/outcome_credit_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-intelligence/src/outcome_credit_v2.rs) | `b46598498d827b7bff37c46fe50029c35d6bf77f` | 24177 / 652 |
| S18 | [codex-rs/hepta-ndu/src/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-ndu/src/lib.rs) | `77b4d9f9e90c3753cfcc231222f067044e41d8fd` | 9051 / 210 |
| S19 | [codex-rs/hepta-ndu/src/recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-ndu/src/recursive.rs) | `e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d` | 5219 / 143 |
| S20 | [codex-rs/hepta-ndu/src/conditional_moments.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-ndu/src/conditional_moments.rs) | `b0ab72d328508013f07aa915e7ab258924d43d7e` | 4962 / 133 |
| S21 | [codex-rs/hepta-ndu/src/covariance_profile.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-ndu/src/covariance_profile.rs) | `4c288a14e6f1763515a325d9d7bf21deb7a0c12a` | 3483 / 108 |
| S22 | [codex-rs/hepta-ndu/src/covariance.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-ndu/src/covariance.rs) | `985df3333fc8b7664ac867c53a9f7111e6dd999f` | 8695 / 241 |
| S23 | [codex-rs/hepta-ndu/src/projection_journal.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-ndu/src/projection_journal.rs) | `4e71c9bb2a127d356994ac1bb82740bd8489e59f` | 18144 / 544 |
| S24 | [codex-rs/hepta-ndu/src/feedback_generation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-ndu/src/feedback_generation.rs) | `bcd8beeacbada65810c9d2addbf37dcac64e1449` | 8175 / 255 |
| S25 | [codex-rs/hepta-ndu/src/feedback_generation_protocol.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-ndu/src/feedback_generation_protocol.rs) | `1be2be0b3df960012025d8f7871afa2631d977c9` | 6028 / 174 |
| S26 | [codex-rs/hepta-ndu/src/modality_portfolio.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-ndu/src/modality_portfolio.rs) | `a2413234dc0a53a63b200120699e0f002a4ae126` | 9455 / 309 |
| S27 | [codex-rs/hepta-ndu/src/modality_portfolio_protocol.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-ndu/src/modality_portfolio_protocol.rs) | `0d89ce9470f767dfe45441e0326c16b062f799fb` | 7842 / 215 |
| S28 | [codex-rs/hepta-ndu/src/bin/ndu-feedback-generation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-ndu/src/bin/ndu-feedback-generation.rs) | `e1999faac139dee3d3ca8a44a218250fe7a767e9` | 218 / 7 |
| S29 | [codex-rs/hepta-ndu/src/bin/ndu-modality-portfolio.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-ndu/src/bin/ndu-modality-portfolio.rs) | `84c474e0f398d33b3a99d194059fa2b73adb45fc` | 348 / 10 |
| S30 | [codex-rs/hepta-ndu/Cargo.toml](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/430f7da79585611adc14e192c1c349aa822f37ee/codex-rs/hepta-ndu/Cargo.toml) | `d92d388b0c5bd29552ed0b2719551af973b5cfc4` | 470 / 23 |

## 7. 没有执行的工作

未调用 H、候选 AST/import、编译、测试、fmt、模型、RNG、训练或科学重跑，未建立 tree/commit/ref。工具只做正常 Git 原字读取、字符串/JSON/hash/text-diff 和自有目录 IO。六个代码搜索只作定位；未命中或只命中若干文件都不是仓库不存在其他实现的证明。结论按以上入口和完整文件限定。
