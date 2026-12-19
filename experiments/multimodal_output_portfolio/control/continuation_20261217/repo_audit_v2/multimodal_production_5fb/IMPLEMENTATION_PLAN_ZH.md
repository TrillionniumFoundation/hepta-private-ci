# 最小生产接线增量：固定 5fb 的实施顺序

## 1. 先做可独立落地的真实数值保全

实际前像：
- hepta-agentd/src/intelligence_product.rs：1781996175ec7f16f44b9f58ac3e2c2bd41358af。
- hepta-agentd/src/intelligence_product_runner.rs：d287cb7a77a06cf906252e1311bfd3f53fb74114。
- hepta-agentd/src/lib.rs：935384a659dca170473e4760295af0697b9637a0。
- 真实 fixture/intelligence_product_tests.rs：2406d2e71efaabded835b0a0bcda1ec7b51c8b2d；新测试应复用其 signed evaluation / authority fixture。

当前 prepare 调用真实 NDU evaluator 与 sparse_tick，却只保阶段 digest。第一增量在实际调用点保存 NduEvaluationReceiptV2、SparseCheckpoint 和原 SparseSignalReceipt，放入私有 typed prepared result。
只从已成功的原阶段取得这些对象，不接受 caller 替换回执；保留原 objective/NDU predecessor/checkpoint 绑定。无默认数值、无再次计算、无新模型调用。
该 result 随原 Ready 结果经过 final freshness fence 以及现有 run/context admission；后续 owner 从已准入结果读取。准备数据本身无效力，不能当作 producer 认证、授权或 durable checkpoint 已提交。
旧 envelope/dispatch digest、公开方法签名和现有拒绝应保留；新增 payload 不变成 wire 或 journal schema。需明示 timeout/Abstain/SlowPath 不发布可执行结果。
ROOT 已认可该分阶段方向；候选 Rust 尚需单独封源码、差分、静审与正常 crate 工程验收，本文件不冒称其已完成。

必要回归：完整真实数值与阶段 digest 对齐；prepare 不改 run coordinator／不发 native 请求；只有原 admission 成功后读到原事实；objective/predecessor 不一致仍拒绝；缺失或被替换的内部结果不得伪造 Ready。复用真实 authority/evaluator fixture，不借旧 pass。
此增量只关闭“实际计算结果被丢弃”的数据连线，producer、长期 Cell host、decoder 与训练发布仍待下节。

## 2. producer 必须从实际执行边界进入

新 producer 结果需由实际执行 owner 构造，而非把公共 F32WordSlot/几个 digest 当证明。至少保：
- 原始四个 slot 的顺序、缺失状态、Raw/Unit 表示与完整 768 个 F32 words；
- 实际源媒体/预处理/model artifact/runtime/request 身份，读取或执行时的原字段与终态；
- 原结果/失败/readback 绑定与已观测成本，缺测独立表示；
- 当前 owner generation、frontier、实际当前使用授权；已有授权流程仍在原 owner，事实对象不授新权。

已读 SharedEncoderDriver 与 FrozenQ24 worker 只提供 Q24，不能反推原 F32。当前观察到的 app-server driver 是 Text turn。
因此必须先选定真实四塔 producer/进程通道，或明确它仍未配置；研究 E 输出可作为有来源的离线输入，不能凭其 JSON/hash 宣称 daemon 已拥有生产模型。
不在本阶段加入自动下载、默认头、伪签名、隐含 Replay 或将 cfg(test) driver 升为生产。

## 3. 实接长期 Cell owner，保持 prepare 无副作用

可复用 CellOwnerJournalV1<FileAnchorWitnessStore>、F32WordCellProfileV1::bind、F32WordCellInputV1::execute/recover 和原 NeuronInferenceControlPort。
AgentdNeuronOwner 持有旧 NeuronRuntime，不应强行用其名称掩盖不同 owner 状态机。新的 opt-in host 应持有真实 Cell journal、冻结 definition/profile、已授权 inference-control 与 producer readback。
接线位置必须在现有 authenticated/current RunStart 与 run/context admission 之后，不能在 provider.build 或 canonical spawn_blocking prepare 内执行。
同一请求的 deadline/monotonic/remaining、完整 ordered candidate mask、decoder/context/prefix 原字节由实际 owner 观察提供；现有 profile/dimension/512 cap 保持。
dispatch 前 durable intent、post-control 事实、queue-write 不确定与同请求 readback 沿既有路径。错误或 timeout 不自动重新派发，历史成功不替代新的 current-use。
一个可合入 patch 必须同时落真实 host 调用点和入参来源；只添加新 trait/构造器、只在 tests 里调用，不算此项关闭。
未获得 producer、模型 artifact 或 current-use 时，保持明确未配置/拒绝；不改旧 compatibility 路径的默认行为。

## 4. NDU 数值消费必须与模型输出类型一致

现有可用桥：CellHeadV1.evaluate → bind_cell_evidence_v1 → group_cell_observation_from_evidence_v1。
但 binder 接的是 CellHeadOutputV1+NeuronRuntimeOutputV1，新 CellDecisionReceiptV1 只有 representation/policy/calibration/cost；不能把 drive 当 value、confidence 当 uncertainty。
下一适配器应让明确冻结的 value/uncertainty head 消费本次同一 feature/tuple，把真实原输出与对应 owner cost 一起绑定；若采用新版 Cell receipt，给窄版本化转换，不能伪装旧 runtime receipt。
保留完整 NDU evaluation 的数值、policy、generation 和候选关系；digest 用于身份，不取代实际值。原 converter 的 Q24→Q32 checked widening 与费用口径可复用，且不构成来源认证。
测试需能区分“同数值不同 source/head/profile”和“同 digest 声明但实际不匹配”在真实 owner 边界的拒绝；测试自身不制造签名权。

## 5. 训练／decoder 的后续边界

typed16 研究源 91620b4… 的 tanh+present-mask 与生产 affine-Q24+missing-mask20+状态字段不同。先冻结一个训练/部署共同 profile，再训练或证明 lowering；不提高 cap，不把形状相同当语义相同。
真正模型包需绑定 weights、normalizer/projector、feature layout、candidate order、时钟缩放、calibration、资源口径和 generation/current registry。旧 terminal-table full-mean learner 保留自己的窄用途。
decoder 必须产生完整输出字节和可读回失败，public feedback/已生成 prefix 与成本状态送回下一请求；旧研究 MAC/hash 协议不代替实际 model/codec 调用。
端到端验收最终需要正常 owner 一次完整实际 forward→Cell→数值 NDU→decoder→反馈→下一步，并保全原件。现有 owner fixture 只证明状态机；质量、自然分布、一般 NDU 最优性和全参数收敛另有独立范围。

## 6. 修改与验证纪律

下一生产增量新非测试 Rust 单文件小于 500 行，单次非机械 diff 不超过 800 行；功能按实际依赖分开，不能通过把复杂逻辑塞文档绕过审阅。
所有拟新增文件与旧前像独立固定；ROOT fresh 核前像后才应用。当前工作仅静态源码候选/数据校验，不运行编译、测试、模型、H 或写 refs。
正式工程验证沿本仓 whole affected crate 的 just test→scoped fix→fmt；预算、源身份、全 JUnit/日志和 postprocessed_content_tested=false 依实际新门，不引用旧数值 pass 替代。
