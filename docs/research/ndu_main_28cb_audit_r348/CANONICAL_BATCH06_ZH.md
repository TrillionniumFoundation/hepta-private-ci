# Canonical 核心全文审阅 BATCH06（固定 28cb）

## 范围与结论

固定仓库 TrillionniumFoundation/hepta-private-ci，ref 28cb55193e2fb9373c293635dd464d9910f3790b。本批完整阅读 15 个互异 Git blob，共 243,985 UTF-8 字节、6,561 行；包括文件内嵌测试的全部文字。所有源码、逐文件语义 ledger 和身份核对原件均随包。0 import / AST / model / solver / native / reference / compile / test / H / ordinary-ref write。

可确认的实现包括真实 prompt payload 读取和 token 计费接线、objective/run-start durable port、artifact publication 有序状态机、祖先撤销约束及经过三角色验证的 topology proposal。没有新增证据证明这些独立能力已经构成“同输入真实生成→外部效用→全局 NDU credit→受限更新→采用→下一请求消费”的统一闭环。本结论保留此前已确认的真实 loader、worker 和受限 learner 实现；不是把它们抹成空框架。

Root 已报告新 main 0b3bc11bfca8ee32417a7e07a99586440f526db2 在本固定树后 64 commits，compare 文件数 300 可能触顶。本包仍只记 28cb。下一批新 main 增量必须独立引用新 blob；不会重命名本批覆盖。

## 可复用的真实代码

### Prompt 的原字交付准备

prompt_pipeline.rs 的 compile_exercised_prompt_context_v1 使用当前 DurablePromptRegistry 执行 exercise_v1，再按选中 realization ID 读取实际存储 payload。每个 payload 由 ExactTokenizerV2 实测并与 registry token_cost 相等；model/tokenizer/template/tool-schema 元组均有显式检查。context 候选由这组已读取字节构建，禁止外加 base_candidates，并要求选中的 prompt 未被 context 编译省略。

prepare_prompt_delivery_v1 在交付准备前再次 exercise；重新读取的 materialization 必须与先前整对象相等。它证明实际选中字节按编译顺序出现在最终 payload 中，record_serialization 对含 framing 的最终 payload 再计数，并构造当前 admission successor 与 attachment。prompt_delivery.rs 的专用 adapter 负责写 realization ID、role、binding 和实际 payload 的确定性 framing。

这不是 provider 观察。observe_prompt_delivery_v1 明确无条件返回 ProviderEvidenceRequired；不会仅凭调用者的 terminal_observed bool 接受真实送达。也不是本包新增自然媒体 encoder/decoder：context 的 expected_value 固定 ONE，不能称该处已经使用学习所得 conditional NDU。

### Objective 与 publication

objective_run.rs 接合 authenticated objective admission、deterministic compilation、完整 native semantic bytes 与 ObjectiveFunctionV1 protocol bytes，最后调用 RunStartJournal。run-start 同时绑定 preference/model tuple/prompt registry/artifact set、epoch、generation、fence 和 expected head。冲突也经 owner conflict port 保留；ExplicitAbstain 是合法不可变 run-start。

publication.rs 是具体的五阶段合同：Prepared→PayloadDurable→RegistryDurable→WitnessDurable→Acknowledged。错误阶段不推进；registry/witness/ACK 各自重新核 withdrawal frontier，且 projection 和 predecessor 精确接合。该模块接收 durability receipts，不自身 fsync；物理落盘与恢复仍须使用之前已审的 durable owner，不能只凭 record_payload_durable 的名字宣称数据已经持久化。

registry.rs 在同一进程内有界追加、精确 event-id replay、snapshot 完整回放及祖先 eligibility 传播。祖先 quarantine/revoke 会阻断派生 artifact。eligible_candidates 返回所有符合 kind/objective 的 candidate，没有 winner/activation API。closure_v2.rs 的 manifest 数量门确实在排序前，明确区分 dataset-derived 与 independent，撤回 registry 和生命周期合同也存在。生命周期验证只返回事件 digest，不代替实际 owner 的当前状态或运行时采用。

### Topology 与 NDU 的准确边界

topology_product.rs 验证 Generator/Observer/Evaluator 三种证据和独立性，再调用 typed proposal、governance、durable registry append。topology_canary_product.rs 在 controller.observe 前接合独立 Observer 对 plan 与全部观测字段的证据。topology_governance.rs 为每个 Update 校验 typed writer handoff、from/to、递增 fence、source/migration/rollback/ACK 合同。上述均只构造或记录提案，不执行 writer 迁移或图替换。

pipeline_v2.rs 是带明确缺件证据的 stage 编排；不存在可选 adapter 时不调用 inner。pipeline_v3.rs 加 NduSnapshotRef 的时效/快照绑定后委托 V2，未加任何 NDU 数值或梯度。

ndu_stochastic_admission.rs 在真实 pinned bytes/current registry/withdrawal 合同之上接合 admitted coefficient profile、accepted convergence/well-posedness、objective/domain/producer/trust/solver identity。成功仍为 DENY_ALL。vertical.rs 则调用多轴 utility 聚合接口：调用者提供 utility/risk/resource/uncertainty，内部按 sum/sum/sum/max 与零 Pareto tolerance 聚合，再由 objective soft-preference weights 标量化。它与 mean-variance 隐式节点或动态 conditional NDU 是不同接口；不能用共同“NDU”名称互相替代资格。

## 新发现及严格范围

### B06-01：topology 产品外层仍在有界准入之前复制/排序

- topology_product.rs，topology_generation_signing_payload_v1，112–168：通过少数 header checks 后 clone 全 changes 和 handoffs、排序并完整编码。
- propose_authenticated_topology_plasticity_v1 在 208 首先调用该 helper；下游 propose_topology_v2 才于 validate_header 的 282–284 实施 31 changes 上限。
- topology_governance.rs，admit_governed_topology_v1，155–166：已验证最多 31 个 Update 后，仍先对任意长度 handoffs 全量排序并建 map，之后才查缺少/额外 handoff。

因此，合法 proposal 的 31/32 门不代表外层非法输入的额外复制、排序、编码成本也有该界。此为确定的 SOURCE_ONLY 准入顺序缺口；未运行大输入、未观察生产资源事故，也未证明 default daemon 已安装这个 facade。

最小后续方向是复用同一变化数量门，并在 clone/sort 前核 handoff 数量与可接受 Update 数。合法来源的 canonical 顺序与输出摘要必须保持；不要扩大 topology 操作集合或 NDU 权限。有限回归可用刚超帽、合法上界、逆序等价及额外 handoff；具体 patch 和实际测试尚未提出或运行。

下游 topology_v2 本身已有正确的 cap-before-copy：verify 先核最多 32 candidates 与所有 changes 合计最多 31，再重建 header。该已存在修复和内嵌测试必须保留，不能因外层缺口误称它也缺失。

### B06-02：projection 的声明摘要与 raw Q24 重验证不能混称

coefficient_profile.rs 的生产函数把完整 q24_raw 坐标连同 profile/covariance/source/conversion 直接编码到 output_digest，且在转换前核 profile、shape、expiry。这个正向来源绑定确实存在。

但 NduCoefficientProjectionV1 的所有字段是公开的；canonical_ndu_stochastic_solver_digest_v1 只检查 q24_raw 的二维长度、profile 与非零声明 digest，然后把 projection.output_digest 纳入 solver identity。它没有重算坐标对应的 output_digest。因此此接收边界不是完整 raw Q24 一致性验证，不能把它的成功回执写成“接收到的 Q24 矩阵全文重新核验”。

这不是对摘要算法的研究，也没有执行不一致输入或证明实际 solver 已消费错误矩阵。本批只指出公开数据结构和 consumer 合同的确定差别。若产品要求在此承诺 raw 数值一致，需复用 producer 同一编码函数重算并比较，或者限定可构造/已验证类型；不能仅再加一个非零摘要门。runtime 是否只消费已绑定 digest 而不消费该公开矩阵，需要继续追调用链。

## 覆盖账本

BATCH05 已读149个文件；修复包 f3d70d415a522e3ff24a0f4e76bc8d2463866645 新全文读取既有 pipeline_tests.rs，变150。本批新增15个互异原始源，合计165。四个 proposed after 不是固定树新源覆盖，原 owner 重用不重复计数。

为避免猜测旧分类规则，原完整 full-tree 分类表尚未与本批15路径重新做 exact join。本包保留最近一次精确 scope 数：canonical 联合 prior27 为163/4081、priority161/532，并把本批15标作“已全文读、待原scope精确重接”，而不硬填新的分母内计数。按路径和 Git blob 的完整列单已附，可由原分类表直接接合；这不影响15份全文身份及语义审阅事实。

旧647 final ledger仍未独立恢复；ORDERED_PLAN不是已读，d16d7属于strict Rust/FIX/FMT reuse而非647审阅原包。无任何全仓语义完成或生产资格声明。

## 完整原件索引

| 路径 | Git blob | UTF-8 B |
|---|---|---:|
| codex-rs/hepta-learning-artifacts/src/closure_v2.rs | a847dcd71b355b05f36107de491bdbee8559d3d5 | 27589 |
| codex-rs/hepta-learning-artifacts/src/publication.rs | aa4c5ddf61967715220d08d29389043e2f9de7e8 | 31904 |
| codex-rs/hepta-learning-artifacts/src/registry.rs | e723e3cf7c8e53ef59405bf71aa8cd4f5dc95f42 | 14433 |
| codex-rs/hepta-intelligence/src/ndu_stochastic_admission.rs | 64ce0c612f4212fa0465177a74036b1cf3667e22 | 12277 |
| codex-rs/hepta-intelligence/src/objective_run.rs | e06168476c00792fa1780cb0443e30042b0a2d84 | 9167 |
| codex-rs/hepta-intelligence/src/pipeline_v2.rs | 0dbc20e5eb0dbee8775d8cc2a74577db13bf05b4 | 6409 |
| codex-rs/hepta-intelligence/src/pipeline_v3.rs | 15c1e916832d014c70feaadfca899fb842580a03 | 3048 |
| codex-rs/hepta-intelligence/src/prompt_delivery.rs | 6669282f4122ae9cffdf23262f28ea3126dfe52e | 12781 |
| codex-rs/hepta-intelligence/src/prompt_pipeline.rs | ea15c55a6f7dc299f520fe2763f6e43e976ddc30 | 29404 |
| codex-rs/hepta-intelligence/src/topology_canary_product.rs | 52148b2b9968759782e76963eb16acc0b2e7c34d | 6206 |
| codex-rs/hepta-intelligence/src/topology_product.rs | e4d71ed863344823e5dcf4522375ad4cf1f1dd38 | 21819 |
| codex-rs/hepta-intelligence/src/vertical.rs | eb89f2f5324d861b7bab680c4c99b03a370402e6 | 20199 |
| codex-rs/hepta-plasticity/src/topology_governance.rs | 760922b6a6f259bc71c454ac42f98d0668efcc76 | 12858 |
| codex-rs/hepta-plasticity/src/topology_v2.rs | f851a53968d499748404bc2020e553556aef30ab | 28020 |
| codex-rs/hepta-ndu/src/coefficient_profile.rs | 6643f52aee0c689142323d967f976b76395c7c8b | 7871 |

SEMANTIC_READ_LEDGER.json 逐文件保存 findings/limits。SOURCE_IDENTITY_CHECKS.original.json 逐项核固定blob、UTF-8 bytes/SHA、与旧86原件及后续delta不重复；这些身份门不代替全文阅读，也不是Rust测试结果。
