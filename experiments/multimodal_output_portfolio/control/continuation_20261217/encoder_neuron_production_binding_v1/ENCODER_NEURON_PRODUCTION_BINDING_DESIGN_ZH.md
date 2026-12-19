# Encoder → Neuron 生产接线：固定源码复核与最小实现边界

## 1. 本轮结论

固定研究源码为 `fc46c116600bc1e40e1c3308d6c57624887a4213`。已有真实 Q24 投影、受控单次推理、V2 运行元组及私有 prepare/commit；不能再写成“全链只有接口”。
仍缺的是：把实际四模态 producer 的原始输出和其拥有者事实绑定到这些入口，并在物理执行失败后保留原始结果/未知成本。
本轮未修改产品源码；下述是可实施的最小接线设计，所有建议类型/文件均明确尚未实现。没有 AST、导入、编译、测试、模型或 H 调用。

共全文阅读 19 个生产文件（9006 行/331823 B）、3 个研究例（1058 行/40325 B）和 root AGENTS。
相对六份明确列出的旧阅读账，仅 4 个生产路径（2635 行/95550 B）与 3 个研究路径是新增；其余为实际研究版本复读，不能再次计作新增覆盖。
逐文件完整 SHA、bytes、全文范围与去重依据见 `SOURCE_READING_LEDGER.json`。目录/检索结果只作定位，不代表全仓语义审计。
本轮未取得完整 64-forward 原件或生产 source grant；研究 producer 身份、生产授权与数值正确性分别验收。

## 2. 已存在的真实入口

| 位置 | 实际行为 | 接线含义 |
|---|---|---|
| `hepta-neuron/src/multimodal_stem.rs` [S07] | 私有冻结 projector；实际 i128 Q24 矩阵乘法、bias、缺失 slot 和末尾 mask；输出保 source/manifest/stem digest | 可以直接复用实际投影，不必另造空的“多模态融合”trait |
| `hepta-neuron/src/shared_encoder.rs` [S06] | owner 固定 encoder/generation；真实调用 driver 一次；全输出校验后构建私有 Arc 批快照 | 输入已经是 Q24 数字，不能把此接口当作媒体解码/真实 Transformer |
| `hepta-infer-worker-host/src/model_worker.rs` [S14] | grant、model、request、预算、真实 driver、终态与输出校验；有不确定副作用时 poison worker | 可复用物理 driver 边界，但要有真实控制所有者提供已授权 request |
| `hepta-neuron/src/inference_control.rs` [S11] | 完整验证 feature receipt，再转换为模型输出 | 公开 receipt builder 是一致性编码，不能认证调用者提供的算出结果 |
| `hepta-agentd/src/neuron_runtime.rs` [S10] | AgentdNeuronOwner 同持 runtime/control；tick 只走 typed receipt adapter | 是具体 host 组合点；文件明确未自动接 daemon startup |
| `runtime_bound.rs/runtime_binding.rs` [S02/S04] | V2 元组独立持久化，要求新 journal/明确 recovery 和完整一致身份 | 必须冻结 producer/projection/head/quantizer/runtime/device 的真实新 profile |
| `runtime_prepared.rs` [S03] | private owner incarnation token；先执行和 preview，再检查前像和 witness 后提交 | 应保持私有；不能由 caller 伪造 prepared 或重跑模型来“恢复” |
| `cell_inference.rs` [S20] | 先持久化 admitted request；失败保 pending，只读原 request 恢复；host queue 测量不以恢复时间代替 | 对失败去重有真实机制，但完整 native 失败成本仍取决于控制拥有者的原持久事实 |

[S08] 的通用 `NeuronRuntime::tick` 在非 test 中明确返回 MissingFinalUseAuthorization。
真正的 host 入口是 `tick_with_inference_control`；它保 receipt 合同，最终授权仍属控制拥有者。
不能删除 cfg、增加 allow、把 Hash 或 V2 runtime binding 当签名来接通。
[S16] 的共享批 driver/执行与验证函数仍在 cfg(test)；公开 request/result/digest 类型不表示该批执行已经投入生产。

## 3. 数值接线必须固定的差异

| 表示/模块 | 当前真实合同 | 不可静默互换之处 |
|---|---|---|
| 研究 encoder 输出 | raw/unit 的 768 个 F32 字；原媒体、forward、模型 tuple 分别绑定 | 不是 512 维 Neuron 输入，也不是 Q24 |
| Neuron feature/request [S12/S09] | 输入、输出宽度均受 512 上限约束，Q24 范围 ±8 | 不能把 4×768 拼接或提高上限掩盖缺投影 |
| MultimodalStem [S07] | 每模态输入≤4096；Q24 affine 累加后整数除法向零；超 ±8 拒绝 | 不是 F32 tanh 层；不是 ties-even 或饱和 clamp |
| FrozenQ24ProjectionStemV4 [S15] | 每次输入≤512；真实 fixed projection 的 ties-even 和 clamp；active mask 1/0 | 不能直接吞每个 768；不等于上行的 rounding/range/missing mask |
| MultimodalStem 缺失位 | present→0，missing→1，按固定 manifest 顺序附于输出末尾；缺失块为零且不加 bias | 不得按 active-mask 极性解释；失败/未观测不等于合法 missing |

建议第一版 profile 固定四个 slot，各 768→4，随后附四个缺失位，总宽度 20；使用既有 MultimodalStem，不增加任何现有 cap。
这是新的生产 profile，不冒称等于研究 typed-16 的 F32/tanh 架构或保持原 head/calibration 有效。
每个 projector 3072 weights+4 bias；四个参数 payload 共 12304 个 i64、98432 B，最多 12288 次 MAC。
这些只是冻结数组/算术计数；不包括 allocator、Arc、身份字符串、producer 模型、head 或日志，不能写成 RSS/峰值工作集或实测成本。
其他宽度只有在新 manifest 明确冻结且 Σ输出+4≤512 时可另行准入，不能本轮自动替换。

F32→Q24 建议新 quantizer profile：读取原 IEEE-754 words，拒绝 NaN/Inf/超域；按精确实数乘 2^24，ties-even 得 i64，负零归零；不静默 clamp。
量化后才调用原 MultimodalStem 向零除法。两个舍入步骤分别绑定，不能只写“Q24 compatible”。
若后续需要复现研究 F32 tanh，就另写并绑定该精确算子/权重；不能给现有 affine 模块换名字作等价声明。
本轮尚未冻结实际生产 projector 权重及有效 calibration，因此该 profile 只是明确实现目标，不是获准模型。

## 4. 最小真实 owner 接线增量

建议只新增两层独立版本，并扩展现有 Agentd 组合点；保留全部旧入口及私有权限。

1. `hepta-neuron/src/encoded_multimodal_input.rs`（建议文件）：纯计算层接固定原 F32 words、四 slot presence 和冻结 Q24 projector，实际量化/投影后返回私有只读结果。
   其结果包含原 words digest、逐 slot 内容/存在性、量化 profile、完整 projector manifest、最终 20 个 Q24 字及 stem digest。
   该层一律非授权；正常失败仅返回错误，不声称原模型从未运行。所有输入在分配/投影前有界，运行本身不调用媒体/网络。
2. `hepta-agentd/src/encoded_neuron_owner.rs`（建议文件）：由真实 inference/source owner 构造，持有已验证 producer 事实及 AgentdNeuronOwner；不提供“caller 填 receipt/hash 即批准”的 public constructor。
   接收操作 ID 和原 fact reference；从 owner 自身已保存的 forward 原件恢复 vector，不接受另传的未经绑定向量。
   核对同 scope/principal/generation/fence、当前来源与原终态、实际 model/weights/processor/normalizer/device/runtime、media digest、raw/unit 标志，再调第 1 层。
   依旧由真实 inference.control 所有者检查当前 lease/grant、clock/deadline 和 worker generation，随后调用实际 head driver。
3. 扩展 `hepta-agentd/src/neuron_runtime.rs` 的真实调用组合，采用既有 V2 bound bootstrap/recover，经过 typed port 调 private prepare/commit。
   新 source-binding 放独立版本化字段/持久事实；不塞入既有 ndu_snapshot_digest、body_generation 或 tokenizer 字段冒用含义。
   仅当这种具体 producer owner 确实可构造时启用新消费者。daemon config 的真实入参及 source grant 仍须随后单独全读/接线。

目前全文范围内的 NeuronInferenceControlPort 具体研究实现 [S21–S23] 证明“能实际执行 projection/Python backend”这一点，但不提供四模态生产授权。
研究例使用 22→8 固定投影/研究 manifest；其中旧通用 tick 调用在本固定产品版本会被非 test 门拒绝，不能把旧研究运行升级成当前生产消费证据。
未搜索/全文读取的其它 crate 仍可能另有实现；这里不作“全仓不存在真实 driver”的断言。
也不能通过直接采用研究 Backend、固定 fixture digest 或 caller 自报 memory/cost 来填补缺失 source owner。

## 5. 失败事实应去哪里

先独立记录 encoder attempt 的 admitted 身份，再真实 forward；结果包含成功/失败/未知、原错误、实际 OS/driver 窗口及每个已完成 forward。
在任何 head dispatch 前把 encoder 结果写入其 owner 的耐久事实；head 的原 observation 同样先由 inference.control 所有者保存，然后才交 receipt adapter。
[S11] 将 Failed/Cancelled 转为 Rejected、Indeterminate 转为 Indeterminate；其 Result 不携原完整 receipt/cost。因此原 observation 必须在该转换之前保留。
若 projector/验证在真实 forward 后失败，仍保已发生的执行；不得使用“拒绝”推导成本零。
若原 native 错误没有已观测量，字段保 None/Unknown；完整成功向量不可由恢复重跑补造。
同 operation 恢复只读原 admitted request；现有 [S20] 可保 pending，但没有自行产生缺失的 inference owner receipt。
commit 的 witness CAS 失败沿现有 PendingWitness 恢复，不能重复 head/encoder；prepare 后但 journal 前丢失的窗口需要上述 owner 事实。

[S17/S18] 已有真实 durable inference ledger：独占文件锁、sync append、partial-write poison、只读 history，native 路径还保 output-token Unknown。
但 ordinary settlement 的 usage_units/consumed_tokens 是非 optional；native 事实又要求 Codex thread/turn/output 相关身份。
不得把 encoder 的未知 memory/usage 填 0，或虚构 Codex turn 来复用这两种 schema。
最小 storage 复用必须增加专门的 bounded feature-attempt 事实版本，或连接真实已有 feature owner 的原保存接口；本次未找到可直接调用的该接口。
这与已实现的 terminal-table attempt settlement 是不同目标/请求合同，不相互替代。

## 6. 必要工程验收与尚未关闭项

| 验收 | 必须实际捕捉的行为 |
|---|---|
| 数值边界 | 原 F32 中点两侧、负零、非有限/超界拒绝；实际 Q24 量化；原 projector 向零除法负值；missing 不加 bias |
| 身份互换 | 同数值但不同原 media/producer/slot/raw-unit/profile；scope/fence/generation 改变；均不得沿旧 prepared/receipt 使用 |
| 私有真实调用 | 使用 owner 生成的真实 producer 原件、实际 non-test 计算路径及 fixed runtime tuple；不能只伪造成功 receipt |
| 单次执行 | 正常 encoder/head 各一次；post-forward 拒绝、lost reply、witness CAS 失败和只读恢复均不追加一次 forward |
| 失败与成本 | 保留已完成部分和原 Err；未知仍未知；储存失败不给可用成功输出；queue/latency/RSS 口径分别保留 |
| 范围 | 所有新头维度≤512；原 DENY_ALL/cfg/lease 门不变；旧入口与完整 crate 测试仍需执行 |

本轮关闭的是固定代码路径和接线差异的阅读范围，未关闭四模态 production producer、daemon activation、失败事实 schema、真实校准、decoder 或自然任务控制收益。
下一实际源码增量应先冻结 producer owner 的真实构造入口及持久 readback，然后实现上述第 1/2 层的具体消费者；没有这一步，单个通用 trait 或 caller-receipt wrapper 不算生产接通。
