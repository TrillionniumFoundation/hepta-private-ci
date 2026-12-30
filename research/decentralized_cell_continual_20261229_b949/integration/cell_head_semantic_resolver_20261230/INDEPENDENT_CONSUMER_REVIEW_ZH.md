# CellHead semantic consumer 独立审查

## 固定源和状态

源码固定 `3203dd6426d298c3fe6efedd87f31b9f3ee4725f`，tree `b13a4f5bb56a2255b3c31ff8b0bc1e85593a0ce1`，基底 e468c34cfab97c3649c9cfb0082ae7f02823c311。审查通过 Git API 精确读回生产模块、原消费者、真实 SharedEncoder/bundle/artifact owner 及 19 项新测试源码；没有编辑重叠 Rust 源码或启动第二条原生队列。

在“数字语义解析、实际 owner 当前性、独立选择”的声明范围内，未发现需阻止合入的具体放行缺陷。此结论不包含编译/native 通过，也不把 semantic declaration 当成 source、training、adoption 或收益权限。

## 已核对的关键路径

- Wire 私有并 deny_unknown_fields；冷载先检查 Parameters/schema/16 KiB 上界，decode 要求 canonical JSON 逐字节一致。解析本身不生成观察或权限。
- 原 predict 的 CURRENT、full V2 和 fail-closed cache 路径提取为 crate 内部 with_current_head；record 读取实际已加载 numeric head、原声明和完整 manifest。
- bundle.validate 要求 manifest 恰为 shared base、adapter、head 三个引用；record 检查实际 bundle scope/Cell/head pin，逐组件调用真实 current_artifact_view_v2 并复验。非零 digest、合法 CAS 内错误引用或缺 full-manifest 正文均不足以通过。
- 新 contract 的 encoder、feature schema、normalization、target units、objective、width、ordered rows 必须保留当前 head 原声明。未知旧 profile 不能用新记录补造含义。
- head generation 和 bundle generation 分开；新 prior 来自实际当前 weights/bias。旧统计保留旧 contract，不允许更改 generation 后复用。固定锚点 campaign 不应被新声明重新贴标签。
- publish 需要调用方的真实 writer admission/signed CURRENT。记录在发布前刷新并核对 exact bytes、producer、完整来源集合和必需 lineage，再进入原 artifacts.publish。未知写入沿用原 request 查历史 ACK。
- selection verifier 验证同一实际 registry receipt、witness、trust 和 manifest 投影。原 V2 read_graph/read_current_manifest_record 将正文绑定原 publication checkpoint；没有仅从 caller digest 造 pinned view。
- 每次 declaration_for_features 重新检查 selector 配置、selection、current full manifest、owner trust/storage binding、bundle/组件和实际 batch。cache 先 take，失败不恢复。
- 当前撤回/到期拒绝使用；历史 publication ACK 保留。authority 始终 DENY_ALL。
- immutable cache 保持原已验证 bytes：磁盘同路径替换不能改变内存含义，新冷载会因 pin 失败。此合同并不声称文件替换自动撤销内存原值；宿主可另 close/撤回。

V2 predecessor 是同 kind/objective 的版本祖先，不是异构 neural-circuit 边。语义记录是无前驱 metadata schema，异构组件依赖通过显式实际 owner 检查。

## 后继 provider 必须落实的真实边界

### 模型执行身份

SharedEncoderOwnerV1::new 固定宿主给出的 digest/generation/driver；它实际调用 driver 并检查返回身份，但不会从 artifact bytes 鉴定 backend。Record::capture 读取三项真实 bundle 引用，尚未把 shared_base 的实际 bytes/selected backend 绑定成 head.encoder_digest。原文档已承认这是宿主职责，不能以 Echo/任意 driver 替代。

已有 neuron_feature_control_v2::run_authorized_feature_v2 通过 FinalUse grant、durable inference-control、worker WAL 运行真实 backend。SequenceReaderProviderV1 也有实际 sequence/head/runtime 绑定。它们返回的 NeuronFeatureReceiptV1 与当前 ridge/SharedFeatureBatch 合同不同，不得只复制输出再重贴 encoder 或 generation。

### 本次请求与 batch

SharedFeatureBatchV1 字段私有，只能由 SharedEncoderOwnerV1 在真实 driver 调用及 request/encoder/generation/input/feature 校验后生成。它可 Clone。semantic resolver 有意解析可复用的记录，只检查 encoder/generation/Cell/width，没有本次 invocation 参数，不检查当前 request_id/input_digest。

具体 provider 应绑定 durable RunStart、真实输入、编码 request、batch request_id/input_digest/feature_digest 和来源观察。一个过去成功的 batch 或语义记录不证明本次请求已经执行。

### 当前 owner 和合法后继

CellParameterBundleOwnerV1 是可 Clone 的进程内 CAS；本模块没有 durable bundle 恢复、唯一分布式 writer 或全局跨 owner 原子快照。宿主必须持有实际 live owner，在最后效果边界重新核查学习 scope、来源、选择和采用。

旧 SharedEncoder owner 对新代请求在 driver 前拒绝。新 head 后继需要匹配新配置的真实 owner/driver 调用；旧 batch 无 retag API。不能通过改 generation 字段或旧 journal 下注入新 head 完成采用。

### 独立评价与学习许可

返回的 CellHeadLearningDeclarationV1 只是数字输入。Replay/learning scope、真实 dataset receipt、参数/动作映射、新权重独立资格、发布和 active-head adoption 均需真实 owner。

现有 Agentd selected-evaluation binding 包含 run/objective/snapshot/context/candidate-set/selected-candidate，它消费已激活 trust 下的资格及本次使用签名。该 action/context 资格不能自动变成新 CellHead payload 的独立质量证据；训练损失、capture succeeded、publication ACK 也不能替代。

## 普通调用面的精确位置

1. state.rs::start_canonical_intelligence 验证 durable RunStart 和 objective material，然后以同一 AgentdInvocationBudgetV1 调 provider.build_published。
2. 返回后核对 objective inputs 精确一致、invocation/current RunStart，调用 provider.selected_evaluation，进入 runner.prepare_published_for_run_start。
3. runner 拒绝 dynamic/prebuilt 双来源；实际 selected candidate/context 形成后才消费 evaluator，保留阶段/总预算及 admission 检查。
4. AgentdOwnerPortsV1 仍为原 objective、utility、Sparse neural、prompt、calibrated intuition、context、learning.eval 七阶段，没有 CellUpdatePort、ridge 发布或 head adoption 调用。
5. bootstrap_agentd_intelligence_v1 可原子安装明确提供的 runner/provider/policy/terminal owners，校验同一 Arc learning sink、activated trust、Fleet identity；它不创建完整默认 provider 或权限。
6. CellHeadRidgeUpdatePortV1 已绑定完整 request/candidate receipt/参数映射，PreparedCellHeadPublicationV1 接真实 owner，LoadedPublishedCellHeadV1 接真实冷载/预测。后继 provider 必须解释这些现有边界间的实际连接，不能只添加转发 trait。

上述准确边界已同步实现 agent 和 root。本次未编辑其重叠生产文件。

## 测试和原生状态

逐读 4 项入口、5 项 binding、4 项 permission、6 项 lifecycle，共 19 项声明测试。内容包含真实 owner/独立签名/冷载、当前 prior、两种 generation、旧统计拒绝、实际 SharedEncoder driver 次数、lambda、selector/CURRENT 变化、full manifest 缺失和 immutable cache。Echo、数字行、小组件载荷和密钥仍是明确 fixture，不能当生产数据或性能/质量结果。

所有新测试未执行。必要后继目标为 cell_head_semantics、cell_head_publication、cell_head_campaign_publication；新增 provider/config 需据真正变化追加。最终先完成必要测试与修复，再按 AGENTS scoped just fix 和 just fmt，不在最终 fix/fmt 后重复同批测试。已通知实现 agent 修正 IMPLEMENTATION 文档末尾相反顺序。

Mac 仍固定 e468。原六阶段 key 为 b949-round6-e468-native-six-stage-queue-20261230；初始派发与精确同 key 回查无 job 回执，之后 tunnel-client 断开，本轮一次 host_health 再次 MCP timeout。不能由此断言作业未启动、已运行或通过，也不以新 key 重投。Bazel update/check 已成功的记录另有完整证据。

## 关键 Git blob

| 文件（相对 codex-rs） | blob |
| --- | --- |
| hepta-agentd/src/cell_head_semantics.rs | 91cc1b04a3ae19923419905b3b8e9b26147cd05f |
| hepta-agentd/src/cell_head_semantic_record.rs | 865327439c67ca912f529e34158fc00bded86c47 |
| hepta-agentd/src/cell_head_semantic_owner.rs | 834c23e497d5ca58c7c2b6a763afbc05ee4520b2 |
| hepta-agentd/src/cell_head_publication.rs | e2c17365e3b0333077dc68671300daef506951c2 |
| hepta-neuron/src/shared_encoder.rs | de693d7e60bbee25ce132f63c6c93d643e65f5a7 |
| hepta-learning-artifacts/src/cell_parameter_bundle.rs | 4a2363d5f3e28ae59952dddb9c7d9d07e11ec8d1 |
| hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs | 3d1386a8eeacd7580a955bf365c3e01b5df90792 |
| hepta-learning-artifacts/src/owner_dependency_view.rs | abe3005d9f3b63385f9d21a87726cad6c74be6c6 |
| hepta-learning-artifacts/src/pinned_v2.rs | 4804dacc8a04fdfb645f4057708f9d7ffaa2e0b2 |
| hepta-agentd/src/state.rs | 3867292c7c53f997854a8da77a1a71f2c4249cd9 |
| hepta-agentd/src/intelligence_ingress.rs | 9c1483a833f301bb674fa3146d6a895351e6f426 |
| hepta-agentd/src/intelligence_product.rs | 2de1b4d63467db5b8cb6e3594ba00f00d0347d8e |
| hepta-agentd/src/intelligence_product_runner.rs | f58f553c78303d7670b985565e850e7b09a2bb35 |
| hepta-agentd/src/intelligence_evaluation.rs | 26751bdfff861620a5710733dd6b3a63aa17d6a4 |
| hepta-agentd/src/intelligence_bootstrap.rs | 2ec89a7c8427fd1301dbf0c6ec5fafea82d26d97 |
| hepta-infer-worker-host/src/neuron_feature_control_v2.rs | 5c9d45924ffa8696f64413b750213ce3d37c0068 |
| hepta-infer-worker-host/src/sequence_reader_provider_v1.rs | a9e2eea9894ddc5b2218e4ac9d106c8aed5cc026 |
| hepta-neuron/src/cell_head_update_port.rs | 84122e80c3322396ff5ebc428f4c750e09b9848c |
