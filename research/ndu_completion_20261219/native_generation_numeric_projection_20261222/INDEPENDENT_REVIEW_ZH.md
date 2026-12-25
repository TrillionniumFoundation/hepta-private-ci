# Native Q24 producer 与原 journal FinalUse 独立源码窄审

## 结论与准确范围

在本次固定候选及所列原接口范围内，未发现新的确定源码阻断。候选确实调用原 Q24 Encoder 和 sequence-head 算子，把完整数值来源、当前 Cell 与 owner FinalUse 证据写入原 DurableInferenceControl journal；写入位于原 effect enter / send 之前，并保留原失败 abort 路径。建议保留当前冻结源，不因本审再增加一套 owner 或门。

这不是编译、测试或部署通过结论。新 12 例、保留的 8 例 Native 回归，以及“新具体 NumericProvider → 真实 Cell → App Server send → completion”同一次成功执行，均没有在本审中运行。原 worker 40 例、Q24 旧资格与作者自审不能替代这些结果。候选也没有实现本轮 digits 的 η=5 entropic CE 训练目标或全局动态 NDU 最优选择：现有 DP 选择 action，新 NDU 入口检查该 action 在本次可行集中；另一个 action 可以获得更高 advisory 分数。

仓库为 TrillionniumFoundation/hepta-private-ci。固定正常父为 7e2a6b898b55eaf77a1cf73427f97c5a07122700。作者 DELIVERY_INDEX 为 db41dfbc5db3375c15d9802cc23b32b036724ff8，11845 B，SHA256 c022858f20bb5f7035fb9cc49f0553ec717f917e5970e935a6d381f396efba11；SOURCE_MANIFEST 为 b56b4dd5c7d9c3aae403a6e712de59f07bdd2045，8244 B，SHA256 5e9f9da5f1447cd9a1d2806f03b450e24a81198dcf1d3118bc2a50b1b27c6f4f。

本 agent 用同仓 Git fetch 成功全文取得上述 index、projection 源和全部交付件；Root 曾报告同 index 404。本审不推断该可读性差异的原因，不重造作者源。另对 9 个新增源码路径在固定父 ref 所见 404，只用于其原父不存在证明，不能混同上述 index 访问问题。

## 一、独立读取、重构与覆盖

完整首末回读 67 个读取对象、822039 B，均相等：候选/patch/support 33 件 359573 B；正常父及相关依赖 32 件 442377 B；index 和 manifest 2 件 20089 B。计数按对象一次字节计，不把两次回读相加。候选实际含 18 个 Rust 源文件、9 个精确 patch、6 个支持文档。逐文件 pins、实际新路径 404、语义覆盖与全文字节覆盖分别保存在 READ_IDENTITIES.json。

9 个被修改文件都从正常固定父全文取得，独立零模糊正反重构成功：27 hunks、+159/−12。9 个新文件共 1456 行，所以总新增/删除为 +1615/−12。不是仅从作者新文件逆构后就宣称父版本已读。

| 文件 / 相关符号 | 本审范围 |
| --- | --- |
| infer-core/src/native_ndu_evidence.rs、native_ndu_evidence_tests.rs | 全文；同 dispatch 证据、幂等/冲突、冷 replay、真实文件写失败 |
| infer-core/src/native_control.rs | 五处差分及 reserve / dispatch / abort token / commit / replay 相邻函数 |
| worker/src/native_generation_projection.rs | 全文；完整 query 字节、两个 digest、fixed shape/mask、原 Encoder 与费用 |
| worker/src/native_generation_consequence.rs、native_generation_numeric_provider.rs | 全文；实际 Reader、完整 action 映射、Q24→Q32、Cell port 和三阶段 |
| worker/src/native_generation_numeric_evidence.rs、native_generation_binding.rs、native_generation_binding_gate.rs | 全文；私有 proof、原 evaluator、完整序列化、单次 gate 与 enter 前复核 |
| worker/src/cell_sequence_generation_v1.rs | 全文；原 Cell readback/currentness、来源内容摘要与旧 adapter |
| worker/src/native_generation.rs | 全文；原 V1 循环、导出、真实 output 之后的状态反馈 |
| worker/src/native_app_server.rs | 三处差分及 run_once 中 claim 到 send 的相关范围；不重审整个旧 server |
| worker/src/model_worker_stem_v4.rs | 唯一可见性改动与原 new / validate_source / encode / canonical digest / ties-even 完整函数 |
| 五个相关新增/修改测试文件 | 全文；8 新数值/Cell 例、原 fixture 与原 async loop 加强断言 |

上表 worker 为 codex-rs/hepta-infer-worker-host，infer-core 为 codex-rs/hepta-infer-core。原 Reader、Cell journal/readback/lock、query、run control、exact candidate、Cargo/BUILD 和 CLI 直接依赖也按 READ_IDENTITIES 的函数范围检查；sequence_feature_v3 与 cell_population_staged 的完整字节固定不等于其全部语义在本轮重新审过。

## 二、真实数值来源与完整 query

native_generation_projection.rs 的 encode 路径调用原 FrozenQ24ProjectionStemV4::encode；model_worker_stem_v4.rs 只有该函数的可见性由 fn 变为 pub(crate) fn，整数乘加、ties-even 舍入、范围检查和 clamp 的正文未改变。native_generation_consequence.rs 的实际 sequence-head 计算调用原 evaluate_sequence_heads_v3，沿用 Q/K/V/local 投影和 attention，不是把 caller 声明的浮点分数直接包装成神经计算。

该候选的明确 profile 是固定有界 Text byte projection。完整 UTF8 query 的每个字节按 b×2^16 转为 Q24；固定行宽，不足的末行补零，其后整行 mask 为零。长度/固定容量不合时拒绝，不截断 query。这个数值表示不等于已训练的语言语义 encoder，也不提供真实全模态模型权重的来源证明。

两个摘要用途分开：

1. 原 complete query 字节摘要绑定当前 profile/action catalog、状态、剩余 modeled units、generation/request/task、上一真实输出及 prompt。
2. 原 Stem 的 canonical source 摘要绑定实际完整输入字节、形状、Q24 word、mask、坐标与来源结构。

NativeEncodedQueryV1 是私有 proof，只能在原 kernel 返回后形成。新的 projection policy 必须消费该 proof；旧 evaluate_current 接口不能仅靠 caller 填一个匹配 digest 就充当这条数值来源。static query identity 与 live 时间检查也分开：语义摘要不因时间流逝而变化，但使用时仍核有效期/currentness。

相关定位：native_generation_projection.rs 的 proof/双 digest 与 encode；原 model_worker_stem_v4.rs 的 validate_source、encode、canonical source digest；原 native_generation_binding_query.rs 的 complete query、FinalUse 及 refreshed identity。完整 blob 身份见 READ_IDENTITIES。

## 三、Cell 当前性与两个 evaluator 阶段

GenerationCellObservationV1::from_cell_sequence 继续走原 runtime/definition/scope/request/source/checkpoint/receipt 核验及 HCSQ 完整解码，新加内容摘要没有替代这些门。原 CellOwnerJournalReadbackV1 持原 journal 的共享锁和 witness head；snapshot / lookup / pending 会重新核 witness。gate 持有附加 Arc lease 到实际 send 前，provider 下一笔写入前释放此前 view；没有在每一步新建一个独立 journal 来冒充递归状态。

数值模型必须完整映射当前 action catalog 及 abstain，每个 action 对应自己的 head；缺少、重复、错误身份或不 eligible 明确拒绝。Q24 value 到 Q32 axis 的乘 256 是 checked 整数变换；modeled cost 到 Q32 的乘 2^32 也做溢出检查。此 profile 是一个 maximize utility 轴、一个资源单位轴、一个 required organ，没有风险轴。

Admission 与 FinalUse 都调用原 NDU evaluator。FinalUse 用 owner 已形成的 dispatch record/request binding 重建当前 objective，但复用 Admission 的同一个不可变数值 observation，不再跑第二次 encoder/head。测试源码明确核原工作计数不增加。LocalSeal 继续使用原 exact-candidate 输出、source 与 candidate 的一致性检查，不新派一次模型。

这里保留两项来源义务：

- declared uncertainty scale 只是固定 profile 数值，不是校准统计误差界。
- modeled units 不是实际 MAC、RAM、加载费或账单计量；该包装不能自动证明这些资源的真实上界。

选择语义也没有改变：native_generation_binding.rs 最终核 selected action 的 feasibility，未要求 selected 等于 evaluator advisory 最优。新增 native_projection_real_cell_and_nonconstant_action_values 用例刻意允许二者不同。因此该包补的是数值来源与执行前可行性接合，不能表述为完成全局 NDU argmax。

## 四、原 owner 中的顺序、journal 与失败

实际顺序由 native_app_server.rs 的原 run_once 和三个新增局部调用组成：

1. 原请求 reserve / binding 与 authority claim；
2. 原 durable dispatch，生成原一次性 pre-effect-abort token；
3. gate 取得新 FinalUse receipt，构造完整数值/Cell/query/owner 证据；
4. 在原 DurableInferenceControl 的同一 journal、同一锁下同步写该 evidence；
5. 原健康、ingress、cancel/context fence；再核 Cell/query/current use、已保存 JSON 与当前 owner digest；
6. 原 VerifiedUseToken.enter 后才执行原 send。

原 V1 / exact 循环只在真实 output 成功返回后更新文本/JSON mask 与下步输入；证据落盘不是模型输出或完成事件。关键相邻位置为 native_app_server.rs 约 742–765、806–929 行，native_generation_binding_gate.rs 的 FinalUse / persisted-before-enter，及 native_generation.rs 真实输出后的分支。精确行号以冻结全文为准。

native_ndu_evidence.rs 的事件挂在原 dispatch revision，NativeRunRecord 和 revision 不被推进；原 pre-effect-abort token 仍可用。相同记录、相同 evidence 是幂等读取，不追加第二事件；不同 evidence、错误阶段、错误 request 或陈旧 record 拒绝。完整 JSON 同时有原正文/身份摘要，不靠一个 caller 简写字段代表当前数值。

正文上限 512 KiB；仍受原 8 MiB line / 64 MiB journal 总门。新增 append 的 headroom 保留原 capture/local-candidate/neuron/native-candidate 等 reservation，并另留两条最大 line。原 durable_control.rs 的 write_all → flush → sync_all → poison 顺序未改。

如果 evidence 写入或同步失败，send 不发生；原 writer 被 poison 后，abort 本身可能返回 WriterUnavailable，形成原 indeterminate 失败状态。这不能改写成已释放预算或成功 completion。候选没有吞掉此情形。冷 replay 能读取新增历史证据，但不能从旧 evidence 自动取得再次 dispatch 的授权。新 reader 可读旧 journal；旧二进制不知道新 event，不应宣称双向格式兼容。

## 五、测试与真实调用覆盖的交叉核对

TEST_PLAN 的新 12 项是 infer-core 4 个真实文件 journal 用例，加 worker 8 个非恒定数值/Cell 用例；保留原 8 个 Native 回归，其中一个实际原 loop 源码新增持久化断言。完整 exact_name 已逐项对照源码及 Linux 模块附着。验收必须来自真实 Cargo lib test artifact，先列出每个完整名称恰一次，再执行精确名称；零过滤命中、平台 skip 和旧 40 例都不能代替。

4 个 journal 用例覆盖同 revision/冷读、错误阶段/替换、JSON/摘要篡改、真实只读文件 append 失败与 poisoning。8 个数值用例覆盖非恒定字节与 head oracle、完整长度/shape/mask、来源/有效期/容量拒绝、真实 Cell、完整 action 映射、FinalUse 不重算、原 Cell 失败保留费用及无 Admission/改变 query 拒绝。

源码静态工作上界为新 Encoder 8 次、Reader 4 次、原 Cell dispatch 3 次；新 fixture Encoder MAC 至多 65536、Reader dot MAC 至多 3072、attention products 至多 12672。它们不是实际执行计量，也不包含原 Cell、哈希、journal IO、backend 子进程或完整部署费用。工作对象在正常失败中保留 reserved/completed 数，但内存对象不能充当被强杀后的耐久全费用台账。

关键覆盖限制应在实际验收记录中保留：新增数值用例跑的是真实 Q24 + Cell，并手工进入真实 owner FinalUse；原 App Server async loop 用的是旧 TestProvider。加强原 async 用例的十行只是验证 evidence 确实写入，不会把这个旧 provider 变成新具体 NumericProvider。当前是分段覆盖，尚无同一成功用例贯穿新具体 provider、真实 Cell、原 Native send 和 completion。

最小后续验收可以沿原 CognitiveTestHost / 本地确定 SSE backend，把新 NumericProvider 和已有真实 Cell port 接入一条有至少两步的原 loop，用有限非恒定 Q24 权重核输出后 query 更新、每步新 FinalUse、同 revision evidence、费用与失败 abort。无需新 owner；这样的有限例仍不能冒称真实预训练多模态模型已通过。

## 六、生产接入仍缺的边

固定父 CLI 的 hepta-infer-worker.rs output-generation 分支仍调用 AppServerModelDriver 的未绑定 run_generation / run_generation_exact_candidate；它没有构造新具体 provider。带 provider 的库入口对缺失/未实现 provider 拒绝，旧 context/intelligence 混用门保留。不能把此说成默认 CLI 的所有未绑定 generation 都被拒绝，也不能说默认 CLI 已切换到新链。

NativeProjectionCellPortV1 的真实 host 实现、实际选定的 encoder/head 权重来源、当前模型加载/grant 的归属与计量、每步真实 request payload 到 Cell journal 的部署接线仍须补齐。这些不能由源码 fixture 或泛用 JSON 声明替代。该包没有把 HCSNPD01、HCSNQ001、joint JSON 或 digits η=5 目标互载，也没有把此前有限表 LP 的最优性迁入生产 evaluator。

本审建议：先把新 12 + 原 8 在真实依赖闭包中准确编译/列名/运行，再补上述单条具体 provider loop 对照；随后才可讨论真实模型/CLI 部署。没有源码证据支持跳过中间步骤宣称全模态完成。

## 原件与执行状态

本报告与 READ_IDENTITIES.json 是独立创建的不可变反馈，不修改作者候选、正常分支或历史失败。全程只有 Git 只读和本报告 blob 创建/全文回读；没有 H、host、模型、AST/import、Cargo、fixture、训练、ref 写入。

actual_build = null；actual_new_12_tests = null；actual_retained_8_tests = null；actual_concrete_numeric_provider_to_app_server_completion = null。
