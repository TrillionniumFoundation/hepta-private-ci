# 四模态训练／推理生产接线：固定 5fb 的源码审计

## 1. 结论与范围

固定源为 `5fb0eb7c9f749048d5fdaf6ed03cc10f92b88a7d`，tree `0af932e739cd61cafaea22cda4b12e3adf6170a2`。这是本轮读取对象，不声称发送时 research HEAD 仍停在此处。

**现有代码已具备实际 F32-word→Q24 投影→Cell owner 请求／提交，以及真实 CellHead→Group NDU 数值转换；本轮未读到把它们与真实四模态 producer、部署模型、decoder 和 Agentd canonical 入口连成同一条生产执行链的调用。** 缺链针对这个端到端目标，不把已有数值层、owner、learner 一概写成不存在。

优先缺口是生产 composition：原始 4×768 words 的实际 producer/readback、与新 feature layout 相符的冻结模型、持久 Cell owner，以及 canonical stage 的真实调用。研究 typed16 权重不能直接当作当前生产 Q24/state profile 的权重；已有 CellDecision 的 drive/confidence 也不能直接当作 NDU value/uncertainty。

本轮全文阅读或复读 46 件，另有 5 件明确选段、2 件仅取回身份；每件路径/blob/SHA/字节与范围见 READ_LEDGER.json。46 包括测试、Cargo 与历史已读文件，不是“首次新增 46 件生产全文”，更不是全仓逐行语义审计。
另对固定目录 Agentd 根级 149 个 .rs、infer-worker-host 根级 34 个 .rs 做完整原文字面检索。这是有边界的调用线索检查，不是 AST、宏展开、外部 embedder 或递归全仓调用图。
未运行候选、测试、编译器、formatter、AST/import、模型或 H；未写 tree/commit/ref。既有工程门的结果不能由本报告替代。

## 2. 当前实际入口与数据方向

### 2.1 ObjectiveStart／canonical 路径

objective_runtime.rs（1bbc54f…）处理已认证 objective 与 durable RunStart；objective_input.rs（b503466…）保留受限的真实 objective observation，不因此产生 encoder 或模型使用 grant。
intelligence_ingress.rs（ffbe3b1…，全文 134 行）的 provider 是 host-owned composition seam，build 以 AgentdIdentity 和 RunStartRecord 为入参；wire caller 不能通过它挑选模型、策略或签名材料。
state.rs（3f95e32…，本轮只读 610–785）637–638 要求 product runner 与 invocation provider 同时存在；后续仍有 generation、run/context、intuition host 与 admission 检查。
main.rs（6059542…，全文 203 行）可在显式条件下附加 product runner，但本文件没有附加 invocation provider、F32 Cell host 或四模态 producer。config 的 provider 初始为 None；外部 embedder 可以显式配置，不能由这个 binary 的缺调用推断所有 embedder 都不存在。

canonical 的数值方向见 intelligence_product.rs（1781996…）：

- 379–410：调用真实 evaluate_candidates_with_policy，向下一 canonical 阶段传的是 evaluation_digest_v2。
- 413–438：从 owner inputs 取 SparseConfig/SparseTick/previous，核 objective 与 predecessor digest，调用 sparse_tick；阶段回执返回 checkpoint_after digest。
- 215–266：neural_tick 是 host composition 提供的数值输入，不是此阶段刚从四模态 producer 或 F32 Cell owner 取得的输出。

这里有真实 NDU 与 sparse 数值运算，但当前 canonical 连接主要是身份／摘要序列，尚不能认定“同一次四模态编码→实际 Cell 推理→NDU continuation value→decoder”。
**接线顺序限制：state.rs 679–700 先 provider.build 与 runner.prepare；702–775 才认证 intuition 并 start_run/attach_context。runner 的 spawn_blocking prepare 明确只做无持久副作用计算，timeout 后运算仍可能结束而结果被丢弃。不能在旧 collect_neural_signal 中直接插入持久 Cell execute／模型 dispatch。** 应先携带实际数值事实，再由已准入 owner 边界决定后续使用。
AgentdNeuronOwner（58b1963…）确实共同持有长期 NeuronRuntime 与 NeuronInferenceControlPort，tick 通过真实 feature-receipt adapter；原文第 7 行明确构造不激活 daemon。它持有旧 NeuronRuntime，不能只改名字就成为新 CellOwnerJournal/F32WordCell 的已接消费者。

### 2.2 新 F32／Cell 数值链

f32_word_stem.rs（d17d1b8…）真实保留四个有序 slot 的完整原 words／Raw-Unit 标记／声明身份，按 exact F32 bits 做有界 Q24 nearest-ties-even，再调用原不可变投影。
multimodal_stem.rs（624e4fc…，本轮只读 124–174、206–425）用 i128 累加 Q24 权重与 bias，单次整数除法向零；缺模态补零且不加其 bias，尾部 missing mask 的 1 表示缺失。
source/producer digest 和 Raw/Unit 声明不认证 producer，Unit 标签不验证单位范数；外层必须提供真实冻结 projector，代码没有默认训练权重。

f32_word_cell.rs（f7ce561…，全文 302 行）构造实际 feature：
`20 + 9 + candidate_count + Σ(2 + ceil(byte_capacity/3)) ≤ 512`。
三个 u64 用 16/24/24 位 limbs；decoder/context/generated_prefix 保 presence、长度和原字节，区分 None、空串和零字节。ordered candidate mask、profile/dimension、source frontier 与 deadline−monotonic=remaining 一起检查。
execute 进入真实 enter→infer_cell_with_clock→decide→commit；重放返回原回执，pending 走原 readback。状态并非只做 digest。
这些数值属于该请求的观察时刻；排队后实时剩余预算未重新编码入 feature。既有 admission/commit 时钟检查仍有效，不扩大为 fsync/ACK 或后来 effect 的时效保证，也不据有限编码证明全局 NDU 状态充分性。

### 2.3 producer／inference-control 接点

shared_encoder.rs（29d8188…）一次 driver.encode 后核输出，建立私有 SharedFeatureBatch；接口收发 Q24，没有完整原 F32 words 或耐久 producer 结果。
model_worker_stem_v4.rs（591df90…）有真实冻结 Q24 CPU projection 与 numeric reader；输入已是 Q24，source_bytes 是短期事实，不能逆变换成“实际模型原 F32 输出”。
该 worker 在 reader 失败前可能已增加 forwards/MAC，Err 不能被当作未运行；Cell post-control 事实保全不自动覆盖 producer 内部所有错误。
model_worker.rs（ddbf432…）有泛型 ModelDriver/NeuronFeatureDriver 与请求绑定；961–978 把实验 batch dispatch、GatedHeadCpuDriver 模块和相关共享 driver trait 保留在 cfg(test)。不能删 cfg(test) 来代替模型加载／授权接线。
本轮检索只覆盖 worker 根级 34 文件，不证明所有仓外 driver 都不存在。
native_app_server.rs（9879a97…，只读 180–410、485–700）所见 TurnStart 组装 UserInput::Text，保留 current-use authorizer／durable control；它是实际文本适配器，不能作为四模态 embedding producer 已接证据，也不代表其他未读 provider 的能力。

## 3. 已存在的 Cell→NDU 数值桥

cell_head.rs（43e2259…）已有冻结确定性的 logits/value/uncertainty head；cell_circuit_route.rs（fb5986c…）实际 evaluate 同一 SharedFeatureBatch，检查路线／余量，保私有 batch/head/roster 绑定，selected evaluation 仍要求同一 batch。
cell_evidence.rs（de7c0f0…）的 bind_cell_evidence_v1 接 CellHeadOutput 与 NeuronRuntimeOutput，检查形状、摘要和 DENY_ALL，保 value/uncertainty 与 runtime resource receipt。52–57 行明确函数不认证输入，生产 provenance 由调用方建立。
hepta-intelligence/src/neuron_observation.rs（219b550…）实际将 Q24 value/uncertainty checked 扩成 Q32，cost 为 execution_micros+queue_age_micros，形成 GroupCellObservationV1。
所以“仓库没有 Cell→NDU 数值转换”是错误表述；已有转换应尽量复用。

新 CellDecisionReceiptV1（cell_types 0debddf…，157–179）含 drive/prediction、policy/selected_candidate、confidence/ood、frontier/checkpoint 与成本，却没有 CellHead 的 scalar value/uncertainty。
两种 receipt/owner 不是同一类型；confidence 不是 uncertainty，drive 不是 continuation value。适配器必须使真实 value head 消费同一冻结 feature/tuple，保留实际来源，不能用摘要相等或任意结构体拼装替代。
149 个 Agentd 根级文件未命中上述 Group converter、CellEvidence binder、CellCircuitRoute 或 F32WordCell 的直接名称；已读 canonical/daemon 主路径也无这些调用。这是本范围接线证据，不是对宏、别名或未读目录的绝对不存在证明。
ndu_snapshot.rs（38346e0…）与 pipeline_v3（15c1e91…）提供摘要型 snapshot/currentness 联接，不是隐藏的数值价值或 Bellman 计算器。

## 4. 训练／部署语义尚未同一

独立研究 blob 91620b4daa31f7d36a7846b03a01f93424516f66 的 NeuralMedia.initial 做每模态 768→4 affine 后 tanh、乘 present-mask，再拼成 16 维；policy 另收 remaining/2、spent/2、present-mask。
该研究源本轮全文阅读，不假定它被固定 production tree 自动加载。

生产 profile 是 Q24 舍入＋向零 affine16＋missing-mask4，再附实际 clock/deadline/budget/candidate/context/prefix。二者有 tanh、两次舍入、mask 极性、宽度、时钟缩放、状态字段和模型 tuple 的差异。
即使 4×4×768 权重形状相同，也不能直接复用研究 checkpoint。需按生产 layout 训练／导出，或提供经有效域与误差核验的 lowering；已有 profile/dimension 拒绝必须保留。

真实 learner 并非空缺：

- shared_terminal_bound_training（50621d3…）与 shared_terminal_table_update/runtime（a46f788…/f428ddd…）有 source relation、signed freeze、实际 fit、二次重验、私有 proposal 与 publish/readback 链。
- 该版本更新 terminal table 的 full-mean 参数，不等价于 SparseConfig、通用 NDU credit、encoder 或四模态 decoder 训练。
- objective_frozen_credit（01b9fe9…，本轮全文 194 行）计算两方向 frozen temporal credit preview；objective_runtime 209–224 仅在 frozen-credit-preview feature 下调用，关闭时拒绝。它使用 signed body 绑定的受限 rows/drive/feedback，返回无授权 preview，不更新四模态模型。
- cell_update.rs（98450a4…）有 owner capability、dataset/frontier/generation/credit/mask 与候选成本一致性门，算法委托 CellUpdatePortV1；所检 Agentd 根级文件没有该 trait/propose_cell_update 的直接接线。

故缺口是“此四模态训练产物→此 production layout/owner 的具体 adapter、发布与使用”，不能写成“全部训练或 credit 不存在”。

## 5. decoder／反馈闭环

feedback_generation（bcd8bee…）、modality_portfolio（a241323…）及协议（1be2be0…/0d89ce9…）是有限研究控制：比较传入 continuation 值、登记固定 MAC 费用、核 refinement/output 的摘要响应。
portfolio 原文明确不解 Bellman、不执行 kernels、不认证 hashes、不授 dispatch 权；对应两个 bin 只处理研究 stdin/stdout。
这些实现有真实有限状态转移与预算计算，却不提供实际四模态 decoder 输出字节、由 decoder 产生的新 prefix、实测费用和带来源的再编码反馈。
端到端增量须持有实际输出／失败原件，先记录原请求终态，再将已观测公共反馈和成本状态送下一次 Cell/NDU；未知费用保留未知。固定 MAC 表不是任意未来模型的实测费用。

## 6. 测试证明范围

f32_word_cell_tests（d9f46f3…）全文 279 行的 5 条叶验证实际 feature/ordered mask、真实 FileJournal+FileAnchorWitness、同输入重放、indeterminate 后原 request readback、宽 clock/bytes、profile/frontier 拒绝。
但 projector 是显式手工权重，只有 text slot 造 word；Control 返回测试 feature_receipt。它没有运行四塔 encoder、训练 head 或四个 decoder。真实持久 owner 不应被贬为假 owner，测试模型也不能被升为生产模型。
Agentd neuron_runtime_tests（c7f7d08…）全文 42 行仅检查 type_name 编译表面，无 tick、daemon 或模型执行。
intelligence_product_tests（2406d2e…）本轮只读 421–530：fixture 先计算真实 NDU digest，再手填 SparseTick drive/prediction，不能作为 F32→canonical 集成用例。
本轮未重新收 JUnit 或运行旧门，不将静审、leaf 存在或某次旧 pass 当作此端到端路径已执行。

## 7. 可实施的后续顺序

具体文件、调用点、必要实际输入与测试见 IMPLEMENTATION_PLAN_ZH.md。建议先闭合“真实 producer observed result→长期 Cell owner→host-derived canonical neural stage”，缺 producer／模型时保持未配置，不先造无人调用的接口。
再保留 NDU 完整数值结果并接真实 value head／Group observation，随后接 decoder 与成本反馈，最后接此 profile 的训练发布。每步复用现有 currentness、authority 与 readback。
这些是基于实际接口的接线设计，不是已提交 Rust 或编译保证。没有默认 projector、虚构 producer、放宽 cfg/test／grants 或新启动请求。
本报告不宣称全仓、HIA、模型环境、自然媒体 bank 或四模态生产已完成。未读 external driver/provider、其他 binary、全部 integration tests 和 artifact loader 的行为仍需单列。任何未见调用的范围均在 CALLER_LEDGER.json；selected/retrieved-only 不能计入全文。
