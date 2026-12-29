# 固定主树 canonical 源审阅：BATCH04

## 结论与范围

固定仓库 TrillionniumFoundation/hepta-private-ci，ref 28cb55193e2fb9373c293635dd464d9910f3790b。本批新全文阅读 14 个唯一 blob、202,401 字节；其中 13 个属于既定 canonical / priority 生产源候选，另 1 个为独立测试文件。另全文重读已在第一批计过的 cell_parameter_bundle_owner.rs，绝不重复增加覆盖。

当前有据的累计：本轮 138 个全文文件；canonical 新读 125，加已接合的旧 bellman / neuron 27 个，联合 152 / 4,081，尚有 3,929 个未读或范围未解。priority 新读 123，加旧 27，联合 150 / 532，尚有 382 个。全树 26,292 路径及 Git blob 去重只是元数据分类，不是全树语义完成。

本批确认具体 Q24 sequence Reader 和 same-batch Cell router 都会做数值推理，不能再从某个 ModelDriver trait 未找到产品实现推断仓库没有任何实际 CPU 推理核。但是这些输出是标量/定点评分和结构化 Cell head 输出，并非共同自然输入的四模态 decoder。完整的外部质量 → 同目标 NDU credit → 真实受限更新 → 发布/采用 → 下一请求消费闭环仍不能从本批源码推出。

新发现两个公开验证器的一致性缺口，分别是非相邻重复 artifact identity 未拒绝，以及弃权/慢路径回执可兼容末端 LearningRecorded 失败。本批未执行构造例、测试、编译、模型、求解器、参考程序或 H；未改冻结源码、普通 Git ref。结论是 SOURCE_ONLY，修复和实际回归由 Root 决定。

## 1. 新确认的真实数值路径

| 源码 | 精确作用 | 不能扩大的结论 |
|---|---|---|
| infer-worker-host/sequence_reader_artifact_v1.rs | host-opened regular fd 从 offset 0 有界读取 64 KiB，独立预期 digest 通过后从同 bytes 解析 immutable head；拒绝未知字段 | 摘要不证明训练来源、授权或外部质量 |
| sequence_reader_runtime_v1.rs | executable / 编译源 / OS / arch / word-size profile 绑定，明确 scalar CPU score-only、无 encoder/GPU；有界采样 VmRSS | 不是完整硬件认证，也不是峰值资源或全 paid work |
| sequence_reader_provider_v1.rs | NeuronFeatureBackendV2 的具体实现，真实调用 evaluate_sequence_heads_v3，source、head、runtime、grant 上下文均有绑定 | 不能称只有 trait；也不能称 raw media encoder 或生成器 |
| model_worker_sequence_v3.rs | bounded Q24 序列 readout，四组投影、因果/双向关系、固定时空桶、定点归约；i128 累加及 ties-even；head/width/pair cap 先检查 | 没有外部质量学习、参数更新或效果授权；源自称 research-only |
| sequence_reader_host_v2.rs | 已 Assigned 的普通 feature 路径，attempt fence 在 grant poll 前；await 后重建 plan，调用原 worker.run_authorized | 不自动证明 Agentd 启用了它；等待和排队不在 model receipt 内 |
| cell_sequence_reader_v1.rs | 原 scalar Reader 结果沿冻结 basis axis 嵌入；prepared dispatch 完整比对，FinalUse / intent 后立即重采原 Cell clock 再计算 | 不是学习的多输出 decoder；scratch payload 不是总内存 |
| intelligence/cell_circuit_route.rs | 实际 router head evaluate，按冻结行动次序 first-max / margin / U abstain，再对同一不可变 batch evaluate 至多一个 selected child | route 的 durable-before-child、效果授权由 host 承担；schema digest 不能证明 latent 语义等价 |

CellCircuitDecision 的 selected 字段私有；复用时绑定请求、policy、input、feature、roster、encoder 和 generation，不能任意替换 batch。其真实数字调用与权限姿态分开，明确不授予 publication/currentness/topology 权限。

## 2. 共享资源计数仍有明确边界

composition.rs 的 SharedEncoderPool 是逻辑驻留账本。相同 encoder / weights / tokenizer / preprocessing / normalization / quantization / runtime / device key 共享一次声明的 encoder bytes，每个 Cell 累加 private head bytes；容量、引用计数、重复 Cell、跨设备与整数溢出保护可见。源码开头明确不加载模型、不发 grant、不运行推理。

因此 encoder_loaded 与“8 / 64 / 256 / 1024 Cells”内嵌测试只是逻辑 accounting，不是实际权重只加载一次、端到端吞吐或 RSS 的测量。该文件内所有测试本批只读，未运行。

## 3. 参数 bundle 的确定验证缺口

精确源：codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle.rs，
Git blob 4a2363d5f3e28ae59952dddb9c7d9d07e11ec8d1。
相关 owner：cell_parameter_bundle_owner.rs，
blob 3d1386a8eeacd7580a955bf365c3e01b5df90792；此为第一批已读父件，本次重读不加覆盖。

CellArtifactManifestV1::validate_shape 在数量 1..16 的门之后，用 entries.windows(2) 判断相邻的 artifact_id 是否重复。validate 不排序，也不要求输入有序。该类型的 fields 全公开。于是按 A、B、A 顺序的非相邻重复身份不触发该检查；如果派生 digest 按该同一顺序形成，后续 digest 比对也不是独立的唯一性检查。这里没有密码学假设或攻击，问题是公开类型的结构不变量未被完整校验。

正常 from_entries / seal 会先排序，因而相同身份相邻并被拒绝。不能把这个正常构造路径的性质推广给直接接收的公开值。bundle 的 exact-three-reference 门会排序“actual/expected 引用多重集”再比较，但不独立要求三种引用的 artifact_id 不同。owner.publish 先调用 bundle.validate，后续也没有单独补上这一唯一性检查。这是入站结构校验问题；没有证据说原实际已经使用这种清单，更不能说它带来 install / activation 权限。

最小修复建议：在已有 <=16 count 门之后，对所有 entries 的 artifact_id 做有界去重；维持其它 digest 算序和公开接口。若采用严格排序检查，需明确这是额外规范化兼容变化，而不只是重复检测。回归应覆盖相邻重复、非相邻重复、唯一但乱序、正常 sealed 三引用；raw 构造用原私有 digest helper 更新派生字段，避免测试只因为 stale digest 被拒绝。owner 回归需确认拒绝前后 head / records / receipts 不变。

附带资源边界：from_entries 先 sort，seal 又先 sort，再检查 MAX_MANIFEST_ENTRIES=16。直接超量 Vec 会在拒绝前排序。建议将数量门前移，在允许的数量内继续原排序和校验；本批不以此声称 daemon 无界暴露，也不执行超量试验。

## 4. 影子流水线回执的确定状态一致性缺口

精确源：codex-rs/hepta-intelligence/src/pipeline.rs，
blob 1230d9b7c5ce8882451eb4c04065534e987863c5。

run_shadow_pipeline 是同步八 stage 协调器，snapshot / producer / predecessor / authority 都校验，budget 必须正且 stage 总和不超过总额。神经信号和 prompt stage 可降级；关键 stage 返回失败会形成完整 Failed trace。它不调用真实模型/tool/provider，时间预算必须由具体 port 合作执行。

LaneFShadowPipelineReceiptV1::validate 的 DispatchProposed 分支明确要求最后 LearningRecorded 的 outcome=Completed。Abstained 与 SlowPath 分支却只要求相应 intuition outcome、没有 context / dispatch、末 stage=LearningRecorded，没有同等的最后 Completed 条件。其通用 stage-chain 校验允许 LearningRecorded 的最后项为 Failed。因此在从存储/传输重构的回执中，“直觉弃权或慢路径 → 学习落盘失败”与 disposition=Abstained / SlowPath 的组合可以通过现有语义门，只要字段与派生 trace 一致。

正常 run_admitted_pipeline 在这个错误路径返回 disposition=Failed，故本批并没有发现正常生成器把落盘失败称为成功。问题是公开 readback validator 的接受域过宽。最小修复是在 Abstained 和 SlowPath 两个分支增加末 outcome=Completed，与 DispatchProposed 一致。回归必须分别覆盖两个分支、成功末项、带完整正确 fallback / trace 的失败末项、原 Failed disposition；不可仅篡改未更新 digest 而测试到无关错误。未运行测试。

## 5. 已排除的首错疑点

evaluated_shadow.rs，blob 51f32b736c9aa0bc067776b3b4ca9c80a3cb42aa，保存 Ledger primary error 到 adapter.failure 后返回带 admission evidence 的 Indeterminate。全文接合 pipeline.rs 后确认：required_stage 接受此合法 port failure，finish 形成 Failed 回执；外层之后读取 adapter.failure 并返回原 Ledger 错误。因此不能仅看到 run_shadow_pipeline(...)? 在 adapter.failure 检查之前就宣称首错覆盖。本批将该疑点明确关闭，而非列为 defect。

evaluated shadow 的真实进展是候选 payload / 原数据 / 独立评估签名与 qualification / generator support / 校准直觉 / coherent snapshot 接合，并由 adapter 第八 stage 实际 append production Decision。前七个 host ports 仍外供，返回仍是 eligible-independent-selection 与 DENY_ALL，没有训练、选择指针更新或安装模型。

## 6. 发布、撤回和状态切换

admission_v3.rs 把 artifact admission 绑定精确 withdrawal scope/head，发布前再验证 scope、head、manifest 时间与 dataset eligibility；必须在宿主 exclusive writer fence 内完成最后检查。该文档要求与 guard 是可复用实现，不是自己取得 writer 权限。

cell_bundle.rs 的 compatibility bundle 绑定 base/adapters/heads、encoder/tokenizer/normalizer、calibration、numeric/output/state semantics 与 lineage。Preserve 要求全部 components 相等，不把相同 shape 当相同状态含义；Reset / Migrate 必须给定非零固定目标等字段。readback 对 operation、owner、partition、plan、bundle、generation、checkpoint 逐项比对；源码明确它不认证 receipt，state owner 要先认证、执行 admitted plan 并 fence 旧 writer。这里仍不能把纯 readback 验证称为实际切换。

cell_parameter_bundle_tests.rs 共 9 个测试定义，完整读取但未执行。已覆盖 exact reference、继承、CAS、幂等、回滚 generation 与恢复字段；未覆盖上面的非相邻重复入站对象。

## 7. 本批之后仍需追踪的闭环

本批可以复用：真实 bounded Q24 Reader、同 batch router/child、candidate/withdrawal/compatibility 绑定、durable Decision adapter。仍缺少本批确认的产品闭环：一个外部任务的原始共同输入，在完整成本预算下得到实际生成物；固定外部 quality / preference 对同一真实 law 计分；完整 NDU 对生成参数的正确 credit；原 HCSN publication adapter 接受一个真实经限定更新的同目标候选；独立评估后 adoption；下一请求 load/predict 消费新权重。hcsn_candidate.rs 明确拒绝 NduCredit 的先前结论不变，不能仅放开 enum guard。

生产路径会有更多具体实现，本批不以未读为不存在。接下来继续按 fixed ref 全文读未覆盖核心。哈希校验、文件名检索、目录 metadata、导出、注释、测试与历史研究成功回执均不替代调用链证明。

## 8. 来源与历史范围

本批所有原文以 authority/ 路径完整保存，固定 Git blob / UTF-8 bytes / SHA256 / 行数 / 新覆盖与父件复用逐项在 SEMANTIC_READ_LEDGER.json。IDENTITY_CHECKS.original.json 只记录身份/结构核验，不能称 Rust 实验。SOURCE_IDENTITY_HELPER.js 是有界保存 UTF-8 身份计算器，不导入或执行仓库源码。

父件：311430e4da6a838a380e7a1debf2a00baf498f30（首86）、e3722d2210c43ab39028ab785c950e2fb1e8ac96（26）、4a53dcd344920ec62e4b53aa6ce07612de15ba92（12）。三批加本批按唯一固定 path/body 去重；重读 owner 不加数。

旧“647”最终语义 ledger 仍未确证：仅接合49条 READ_LOG / 63 aliases，ORDERED_PLAN 不作已读；d16d7f8a5e0b7533343730f5690785734bba8fd7 是 strict Rust / FIX / FMT 复用包，不是647语义审阅包。该历史误标不以摘要补全。SOURCE_ONLY 发现不自动更改既往 actual、冻结源码或 Root 的普通分支。
