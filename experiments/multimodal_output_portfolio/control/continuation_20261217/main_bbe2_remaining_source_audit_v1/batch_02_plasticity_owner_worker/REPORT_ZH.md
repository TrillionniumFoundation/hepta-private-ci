# 固定 main bbe2：塑性 owner 与 worker 第二批全文审阅

## 1. 本批完成范围

固定 repository：TrillionniumFoundation/hepta-private-ci。固定 commit：bbe2f802c42748a3fbc53ad04937058f0dc459d9；完整 tree：620a80deab45f92a0787461bcfd299b4ef337e26。

本批新增全文阅读 28 个自研实现文件，共 16,007 行、611,798 B。每个文件均包括文件内的 inline tests，但没有执行任何仓库源码、测试、模型、AST、求解器或 H/HIA。外置测试文件不因父模块引用而计作全文阅读。

继承旧 94 文件与第一批新增 37 文件，本账累计为 **159 个全文文件**。这是固定字节的静态阅读覆盖，不是全仓功能验证。第一批 Neuron 仍为 50/50 实现全文；其 51 个独立测试/支持文件和 4 个 examples 仍未读。本批没有扩大那项声明。

151 项实际执行的检查仅验证源码字节、Git blob、SHA256、行数、无重复覆盖与清点算术。读者首轮误用了 inventory 分类键，已保存负记录并用真实 schema 修正；这不是产品测试失败。最终源码身份全部匹配固定 tree。

## 2. 真实 Agentd 塑性 owner 已有接线，启动条件是显式配置

完整正向链是：

`main.rs::main` → 同时提供 bootstrap descriptor 与其 digest → `load_plasticity_process_bootstrap_v1` → `AgentdConfig::with_plasticity_runtime_bootstrap` → `runtime.rs::run` 消费 bootstrap → `compose_plasticity_runtime_v1` → state 保存 producer handle、RuntimeTasks 注册 required `plasticity-owner` → `PlasticityRuntimeOwnerV1::run` → `propose_agentd_plasticity_v1` → `propose_authenticated_parameter_plasticity_v1`。

依据分别为 main 60595420、config 0d1a54ed、runtime 03c44e6e、plasticity_runtime d1c57448、plasticity_host 163677cb、plasticity_product 80a21bf5；完整 40 位针见下表。

这条链不是仅由 tests 构造：main 的真实 CLI 路径可显式加载 bootstrap，runtime 真实持有 sole mutable owner，并交给长驻任务监督器。默认 config 的 plasticity_bootstrap 是 None；没有 descriptor 时不会制造 owner、权限或制品选择。bounded queue 容量为 1..64，producer 只有发送句柄，mutable registry、writers 与 anchors 留在 owner。

RuntimeTasks 的 required task 失败会向 host 传播；optional task 必须有隔离回调，unknown external effect 不会因自动重启被再次执行。shutdown 的 task abort/join 不被当作外部效果回收或退休成功。这些是实际生命周期代码，不能只用 export 判断 orphan。

同时需要保留一个尚未闭合的调用边界：本批已读 `state.rs::submit_parameter_plasticity_v1` 及 `plasticity_learning_producer.rs::submit_parameter`，它们消费已经组装好的 request 与 caller-supplied now，没有在这两个函数内从一次 physical outcome 自动产生 request。已读 `start_canonical_intelligence` 是另一条明确调用。当前搜索索引并非固定 bbe2，搜索仅定位到 state、测试和说明，**不足以证明全仓不存在生产 submit caller**。后续必须继续读真实事件生产者，不能把 façade 名称当作自动训练闭环，也不能反过来判为未被消费的孤立实现。

## 3. Owner 输入绑定了哪些事实，哪些仍由外部生产

`plasticity_process_bootstrap.rs` 完整恢复：有界 descriptor、当前 artifact snapshot 与独立 retention receipt、ledger acknowledged anchor、dataset receipt、NDU projection journal、Neuron journal 单段或有界链、独立 proposal anchor。bootstrap-new、resume 与 reopen 是显式模式；没有出错后静默替换新 owner 的路径。

`plasticity_host.rs::resolve_agentd_plasticity_admission_v1` 检查实际 current artifact/ledger head、选定 baseline、generation successor、objective/window/dataset，再逐项取得 Dataset、UpdateRule、Modulator、ModulatorBroadcast、Eligibility、ParameterSignal、MutationPolicy 七类 owner facts。resolver receipt 的 owner 必须在明确 allowlist，query context 必须一致，时间需满足 observed <= now <= expires。提交前再次解析 admission 并要求与 request 相同。

`plasticity_owner_evidence.rs` 进一步给出具体来源，而非只比较一串摘要：

- dataset receipt 绑定 objective、dataset 与当前 ledger frontier；
- policy artifact 通过 registry eligible/current-head 与内容检查；
- modulation 数值来自明确 descriptor，完整向量与 objective/subject 的 selected NDU projection digest 对齐，原 journal prefix 被保留；不能说这些值由该 resolver 重新求解 NDU；
- eligibility 来自实际 Neuron checkpoint。允许 checkpoint 从既有 acknowledged anchor 向前推进，但原 anchor 必须仍位于恢复链中；
- eligibility Q24 到 Q32 为精确乘 256，broadcast 使用固定映射与有界权重组合；
- learning-rate 与 delta bounds 是 supplied signal 字段，虽参与完整 owner/context/hash 绑定，仍不能称为 resolver 独立测得的费用、质量或未来 law。

`now` 沿请求传入、各时间门依其比较；本阅读没有把它升级为独立测量的 wall clock。source provenance、授权、时钟、数值质量和候选全集是不同契约，不可互相用 digest 替代。

## 4. “完整生成”的精确定义是声明的有界 mutation profile

`generator_v3.rs::generate_parameter_candidates_v3` 对声明 signals 与最多 31 个正 scale 执行固定规则，另含显式 NoChange；单 signal 的 delta 沿 eligibility × modulator × learning_rate × scale 的 Q32 运算，再依 typed policy 约束与 trust-region 过滤。V2 累计 delta 上限 4096、candidate 上限 32、layer 上限 256；相对范数使用 checked 平方与整数量，不以浮点近似代替。

`parameter_mutation_policy_v1.rs` 绑定 mutation grammar、selected artifact、window、parameter/layer 与 learnable surface。生成器的回放验证可以重建这一声明域中的全部候选；coverage 另外要求 expected parameters、各 signal/gap、owner frontier 与 mutation grammar 对齐。

因此这里的 complete 是**声明 profile/grammar 的枚举完整性**，不是全权重空间的最优解、并非任意连续梯度搜索，也不是原 Python 四模态完整树的所有合法策略。expected parameter 集合的来源仍依 owner/Observer 契约，不是对 expected 集合再做一次 hash 就证明它覆盖真实模型。

V1 旧数据只做明确的结构性读取；V1 新写路径禁用。V2 candidate set 的注释也明确不自称 completeness proof。没有把版本差异抹平。

## 5. Proposal 产品有独立证据门，保存成功仍不是采用

`plasticity_product.rs::propose_authenticated_parameter_plasticity_v1` 先重验生成结果、coverage/admission，再要求 Generator、Observer、Evaluator 的签名角色、上下文与独立身份关系匹配。Observer 对 admission 与 coverage 使用同一观察身份；每个 Update candidate 都需要匹配 baseline、objective、dataset 与 generator 的独立 evaluation bundle，并达到 EligibleForIndependentSelection。NoUpdate 分支有自己的独立评价，不能虚构 candidate 的接受证据。

写入状态从 Healthy 到 AppendPendingAnchor；durable append 之后还须持久化独立 anchor。I/O 不确定状态会 poison owner，完整 receipt 只在该边界闭合后产生。proposal 的结果仍保持 DENY_ALL / 需要独立接受；本代码没有把“提案已保存”改成 model installed。

本批未全文读剩余 adoption/selection owner，所以不把 proposal-only 解释成全项目永远不会采用；它只是此处准确返回语义。

## 6. 推理 worker 的四个不同层次

| 层次 | 已读实际实现 | 能证明什么 | 不能证明什么 |
|---|---|---|---|
| 类型与 receipt | infer-core/neuron_feature.rs | Q24 范围/宽度、请求与 runtime tuple、成功/失败输出、完整 receipt identity | 不认证远端 worker，不产生权限、质量 law 或新成本事实 |
| 泛型真实 driver 边界 | model_worker.rs | load/run/unload、实际 driver 调用、unknown-effect poison、资源观察与 receipt 转换 | 该文件本身不是特定 pretrained backend，也不构成全四模态解码器 |
| 共享 V2 草案批处理 | model_worker_shared_v2.rs | 公共 request/result/digest 可用；完整 Arc/partition/shape/memory 校验代码存在 | physical batch trait、校验与 dispatch implementation 均受 cfg(test)；不可称默认生产 batch 已启用 |
| 序列 V3 与投影 V4 | model_worker_sequence_v3.rs、model_worker_stem_v4.rs | 真正有界 Q24 CPU 矩阵投影与多 Cell 序列 Reader 运算 | 明确是 research/reference；无 pretrained Transformer、tokenizer、owner authentication、FinalUse 或参数训练 |

V1 feature 路径在 dispatch 前验证 grant、model/weights、canonical payload、shape 和逻辑 memory floor；调用后验证实际 identity、输出/status 与 declared resource observations，未知 driver effect 会 fence worker。转换为 infer-core receipt 后仍无授权。

V3 Reader 在已冻结有序 rows、mask、空间/时间坐标上使用固定 Q24 kernel；causal/bidirectional 与有界 attention-pair 计数是其明确语义。它不是标准 softmax Transformer 的别名，也不是 NDU 聚合器。

V4 `encode_and_read` 先准入 source 与所有 heads，再执行一次真实固定矩阵 projection，随后调用 V3 Reader。source_bytes 与 numeric input 被完整共同绑定，但函数明确不 tokenize、不证明两者的语义对应，也不认证 source owner。它的 mask 是 row/padding mask，不能直接当作四种 requested-output mask。

共享 Stem binding 的借用/复制边界也有真实实现：`SharedStemQ24BufferV1` 构造时核完整不可变 Q24 内容，每次 borrow 重新检查 supplied scope/principal/epoch/generation/lease/head。该 access context 在类型上仍是外部 claim。重新计算 digest 不会把 claim 变成独立 owner 许可。

## 7. Native 运行记录保留 unknown 与费用来源边界

`native_control.rs` 的 durable reservation/dispatch/observe 状态机是另一条真实实现。unknown execution 保留 slot；未观察 token usage 为 None，不能当成零。provider completion、owner ObservedReady、boundary status、claim-time frontier 与 terminal correlation 分开记录；durable cancellation 后的 completion 可以结算容量但不会被重新标成成功。

一条有根据的 pre-effect abort 需要同 live process 的一次性 token；恢复 journal 不会重新造该 token。实际 terminal truth 与授权资格在历史数据上分别保留。此逻辑服务正确的事件/费用链，但没有生成未来 chance branches、完整四模态 payload 或 32 条质量 floor 的数值输入。

本批尚未全文读 native_app_server、runtime.codex adapter 与 terminal-learning consumers，因而不把 generic driver、native provider 和 Q24 reference 三者宣称已经自动合成同一条默认链。

## 8. 与原目标相关的实际边界与下一步

本批没有确认可立即应用的新缺陷补丁，也没有改任何产品源码。已闭合的是显式 owner startup、真实证据 resolver、声明域 generator、独立 proposal evaluation 与数值 worker/reference 的边界。

最有价值的后续读点：

1. 固定 bbe2 下查真实学习事件如何组装 `ParameterPlasticityProductRequestV1` 并进入 state submit。先核消费路径，不能新增一个没人消费的 shadow wrapper。
2. 继续 native_app_server / runtime_codex / terminal_learning，核真实 provider output、使用量、elapsed/currentness 如何进入既有学习和 utility owners。
3. 继续实际 ModelDriver 实现与 shared-feature/sequence cache owner，核 resource measurement 的定义与生命周期；现有逻辑 memory accounting 不自动等于 OS RSS。
4. 在真实生产入口具备 raw outputs、decoder/score provenance、prospective costs 和完整 conditional law 前，保留它们与局部 Q24 observation/有界 proposal 的类型差别。不能把 Q32 shadow 或固定 CE 当作 general recursive g 已生产闭合。

已知 main/research 坐标契约整合差距保持原分类：研究分支已有窄 projection 拒绝修复，本批不应用旧 23c1 候选，不重复该修复。对于本批其它边界，本批没有查询当前研究分支新差异，不能将固定 bbe2 的缺口外推成研究分支也未修。

## 9. 本批完整文件针

| 路径 | 固定 Git blob | 全文行数 |
|---|---|---:|
| codex-rs/hepta-agentd/src/plasticity_learning_producer.rs | 507dc9a4e89399a3a67dc48c8f8b12f2a1a46a67 | 47 |
| codex-rs/hepta-agentd/src/plasticity_runtime.rs | d1c57448d9c344171ae85d0abe888fe990e7a021 | 354 |
| codex-rs/hepta-agentd/src/plasticity_host.rs | 163677cb0b6320b7d027597d85bb8aa9dfbf232f | 1272 |
| codex-rs/hepta-agentd/src/main.rs | 60595420f4bf42089b5745830ac611df1c7ec2c2 | 203 |
| codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs | 9916ec5ab7751b981738d993bd441480fd672b29 | 936 |
| codex-rs/hepta-agentd/src/plasticity_owner_evidence.rs | c3db02b42db094556889774b40306198292dc27e | 1438 |
| codex-rs/hepta-agentd/src/lib.rs | bc691719ebbd1af7747814e41fc3cd668a647624 | 314 |
| codex-rs/hepta-agentd/src/runtime.rs | 03c44e6e8dab34632e9a85ecbbf8be2d2ed4b0d3 | 574 |
| codex-rs/hepta-agentd/src/state.rs | 3f95e32841ce326f80be77dac9e0279d1602351b | 932 |
| codex-rs/hepta-plasticity/src/lib.rs | ba10c760be1c448cb68b14b024ae2dde57e44601 | 210 |
| codex-rs/hepta-plasticity/src/types.rs | f72b6cd4fbe265db171c14cf0e16eb46ed76dd30 | 302 |
| codex-rs/hepta-plasticity/src/legacy.rs | 4afa2547eeecc3249d57d9ffb044c2515e2c0ece | 62 |
| codex-rs/hepta-plasticity/src/registry.rs | 615ce01e246ff284ae6378c9638a8d4b8dd5cc11 | 127 |
| codex-rs/hepta-plasticity/src/parameter_v2.rs | bfbfc27f8f4210ced8eee4210c6120e7cb8a2d00 | 454 |
| codex-rs/hepta-plasticity/src/generator_v3.rs | afb384276cc0b0deeed6d160e7c1390535d482ad | 1138 |
| codex-rs/hepta-intelligence/src/plasticity_product.rs | 80a21bf5b5c235eaa3fd9230550b1ec4f36188b9 | 804 |
| codex-rs/hepta-plasticity/src/parameter_mutation_policy_v1.rs | 263844f4dc23082ffa2d521ed281402c256db00a | 342 |
| codex-rs/hepta-agentd/src/neuron_chain_recovery.rs | 3a491a3a4a5ecc69acc25f6756a066adabaecc67 | 163 |
| codex-rs/hepta-agentd/src/config.rs | 0d1a54ed4e91bc44516d88575d116c12a193cfcf | 643 |
| codex-rs/hepta-infer-core/src/neuron_feature.rs | cb8fb7f2e75d134b6fc55272daadf850f779a147 | 414 |
| codex-rs/hepta-infer-worker-host/src/lib.rs | fcc7792a30203bf81758667513f74167345631d9 | 276 |
| codex-rs/hepta-infer-worker-host/src/model_worker.rs | 7404e20f3871aee3540f78aa822352a93d28b121 | 1024 |
| codex-rs/hepta-infer-worker-host/src/model_worker_stem_v4.rs | 591df9049a51f1ea54a2acbff58fa6e3d5064d2f | 445 |
| codex-rs/hepta-infer-worker-host/src/model_worker_sequence_v3.rs | 898bca71741669dd388f1b8bf5bd68297c3509e9 | 450 |
| codex-rs/hepta-infer-worker-host/src/model_worker_shared_v2.rs | 8592ed601e6cd70f1cc61b021c30c0f5ab036462 | 1213 |
| codex-rs/hepta-infer-core/src/stem_feature_binding.rs | 1830ff2ead109637e9995b0f81b0b32e29cdc860 | 487 |
| codex-rs/hepta-infer-core/src/native_control.rs | de71aa4a4b75b46cff0f95a9adfd69dd6704bab6 | 879 |
| codex-rs/hepta-agentd/src/runtime_tasks.rs | 8d083db1da3d9473e67012b2f661e3ea4b3d0ee6 | 504 |

## 10. 剩余覆盖

依据完整 12,604 文件 inventory，在扣除累计 159 个全文文件后，49 个 Hepta crates 尚有 753 个 implementation candidates、590 个独立 tests/support、24 个 examples 未全文读。优先 16 个 crates 尚有 258 个实现、279 个测试/支持、9 个 examples。全仓 implementation candidates 未读 4,139；64 个 workflow 未读。第三方、generated、archive、results/data 继续单列，未并入自研实现覆盖。

SOURCE_MANIFEST.json 保存每个新全文文件的完整 SHA256、Git identity、阅读注释和逐目录剩余分类。READ_LEDGER.json 是阅读范围声明；IDENTITY_CHECKS.json 是字节/覆盖检查。它们都不冒充新 CI、功能测试或科学结果。
