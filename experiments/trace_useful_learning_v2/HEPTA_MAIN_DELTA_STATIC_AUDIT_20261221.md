# 主线推进与研究分支静态兼容性核查（2026-12-21）

## 结论

7e6060e2290d126527565933ba74a50836990ed0 → 6007681c4e37a4d99ea03890a670628737e0cb5f 的主线推进完整地包含 **6 个提交、10 个文件差异**。它没有修改本轮 source-row V4 的 16 个 Rust 路径；相关变化集中在 TaskFlow 恢复、Fleet 租约和 Cell split 的共享参数校验。

这不表示研究分支已经集成最新主线。研究分支与主线确实分叉，真实共同祖先是 45f4d808197b04a6a68ba4b2ac3d6f0c80944573。按该祖先核对，main 修改 68 个 codex-rs 路径，research 修改 34 个；双方共同修改的 Rust 文件只有 hepta-neuron/src/lib.rs。对只读 blob 副本执行文本合成预览，实际出现 **两处冲突**，均是 module/export 的并行新增。未修改任何工作树、index、ref 或 Rust 源文件，也未执行合并。

ridge 求解器和 ridge artifact 是研究侧增量。它们在最新 main 中不存在，并非主线删除了这些研究实现。将 main 的 codex-rs 整体覆盖研究分支，会丢失已测实现；只移植最近 V4 的 16 文件也缺少先前 ridge 基础实现。

## 1. 精确端点与方向

| 比较：左端 base … 右端 head | status | ahead_by（右端独有） | behind_by（左端独有） | merge_base |
|---|---:|---:|---:|---|
| 7e6060… … 600768… | ahead | 6 | 0 | 7e6060e2290d126527565933ba74a50836990ed0 |
| 69be5a… … 600768… | diverged | 51 | 29 | 45f4d808197b04a6a68ba4b2ac3d6f0c80944573 |
| f070929… … 600768… | diverged | 51 | 43 | 45f4d808197b04a6a68ba4b2ac3d6f0c80944573 |

完整 SHA：

- 原主线审计端点：7e6060e2290d126527565933ba74a50836990ed0。
- 本次主线端点：6007681c4e37a4d99ea03890a670628737e0cb5f。
- 本轮实现基线：69be5a4083944f4bed5c1cc6077933b006afd23b。
- 已推研究端点：f070929d1e6c1dacba13ab3a16726d404ffbffad。

后两个 compare 请求仅取一页、每页一个 commit，目的是读取 GitHub 给出的祖先关系和计数；未把这一页冒充完整 51 提交日志。最新主线 6 提交的独立 compare 已全部返回。

## 2. 完整性证据

使用 main 主机 /opt/homebrew/bin/gh 的已有授权执行只读 API。

- 原主线 recursive tree：14,307 entries，truncated=false。
- 最新主线 recursive tree：14,308 entries，truncated=false。
- 共同祖先 recursive tree：14,264 entries，truncated=false。
- 69be 的 codex-rs recursive subtree：11,591 entries，truncated=false。
- f070 的 codex-rs recursive subtree：11,601 entries，truncated=false。
- 比较所有非 tree entry 的 path/type/mode/blob，主线两端为 12,636 → 12,637 项，完整差异恰为 10。
- 这 10 项与 compare API 的 filename/previous_filename 集合精确相等。
- 共同祖先 → main 的完整文件差异为 69 项（其中 codex-rs 68 项），同样与另一次 compare 的 69 项精确相等。

因此结论不依赖 compare 的 300 文件上限。对 10 个主线变更文件获取完整两端 blob，另以完整内容生成 unified diff，未将 API patch 字段视为必然完整。

研究分支的三方重叠检查覆盖完整 codex-rs 子树。未枚举研究分支其余全部目录并进行全仓库合并模拟。研究 experiments 根目录元数据已另查：trace_useful_learning_v2 存在，tree SHA 为 914908995002719681bb48d3624263c9d7ff0c09；本轮没有重审其全部文档内容。

## 3. 最近主线推进与目标路径重叠

以下“变更数”仅指 7e6060 → 600768：

| 范围 | 变更数 | 事实 |
|---|---:|---|
| hepta-agentd 全 crate | 0 | 两端均为 170 个非 tree entry |
| hepta-agentd/src/shared_ridge* | 0 | 两端主线均不存在；这些是研究增量 |
| hepta-agentd/src/shared_terminal* | 0 | 两端 12 个文件完全相同 |
| hepta-neuron | 0 | 两端 137 个文件完全相同 |
| hepta-intelligence | 0 | 两端 50 个文件完全相同 |
| hepta-automation | 6 | TaskFlow 3 个生产文件、3 个测试文件 |
| hepta-learning-ledger | 0 | 两端 54 个文件完全相同 |
| hepta-learning-artifacts | 0 | 两端 72 个文件完全相同 |
| hepta-memory | 0 | 两端 110 个文件完全相同 |
| experiments/trace_useful_learning_v2 | 0 | 两端主线均不存在；研究分支目录存在 |
| hepta-fleet | 2 | lease_ledger.rs 及测试 |
| hepta-types | 2 | cell_split.rs 及测试 |

最近推进没有修改 Circuit V2 的 completion、claim、reconciliation 或 receipt 实现。不能将 TaskFlow 的修复写成已替换或补全了本轮 Circuit host 适配器。

## 4. 十个文件的具体语义

### 4.1 TaskFlow（6 文件）

- codex-rs/hepta-automation/src/automation_taskflow.rs：过期 Running run 的接管判断改用 current_fence.generation，与已保存的 run.generation 比较；原实现使用原始 scheduler lease.lease_generation，二者不是同一编码层。
- codex-rs/hepta-automation/src/taskflow.rs：claim 路径统计 unresolved provider-contact evidence 时联结 taskflow_effect_dispatch_reconciliations，并使用 COALESCE(r.observation, o.observation)。最新 reconciliation 的 proven_absent 能解除 unresolved 计数；仍要求已耐久 requeue，仍验证更高 generation。
- codex-rs/hepta-automation/src/taskflow_kernel.rs：结构回放的 RequeueProvenAbsent、CancelProvenAbsent 接受 Indeterminate 起点，与真实 writer 的恢复路径一致。不是无证据重发。
- codex-rs/hepta-automation/src/taskflow_kernel_tests.rs：新增 cold-open writer/replay parity 测试。
- codex-rs/hepta-automation/tests/authorized_effect.rs：新增 Indeterminate proven-absent reconciliation 后，只允许新 fence 接管的冷打开用例。
- codex-rs/hepta-automation/tests/durable_causal_chain.rs：新增编码 generation 的过期恢复冷打开用例。

### 4.2 Fleet（2 文件）

- codex-rs/hepta-fleet/src/lease_ledger.rs：revoke 和 renew 先 checked_add 下一 generation，再获取可变 grant，避免溢出错误发生前已经改变 revoked/expiry。过期 lease 续期必须将该 grant 的资源重新纳入当前 committed resources，并检查 host capacity。
- codex-rs/hepta-fleet/src/lease_ledger_tests.rs：新增 active/expired renewal、各容量维度、资源相加溢出、generation 耗尽及最终 generation revoke/replay 用例。

这会改变过期资源重新接入和错误原子性，不改变 ridge 的矩阵或 Q24 求解。Circuit 的上层 Fleet admission 仍应使用既有真实 owner；read-only host 接受的 lease metadata 不因这次修复自动成为已验证的 Fleet admission。

### 4.3 Cell split（2 文件）

- codex-rs/hepta-types/src/cell_split.rs：CellBundleInheritanceV1::validate 对 cell_adapter_mode 和 head_mode 也调用既有 validate_shared_mode；SharedImmutable 时各 sibling 的相关 digest 必须相同。
- codex-rs/hepta-types/src/cell_split_tests.rs：新增 shared/non-shared adapter/head 校验覆盖。

这是语义收紧。若未来组织分裂错误地把不同 child head 标成 SharedImmutable，现在会被拒绝；应该保留这项校验并正确声明共享模式。本轮 ridge 更新和来源绑定不应通过绕开该校验集成。

## 5. 六个主线提交

| SHA | 主题 |
|---|---|
| 3617c62a8ef674f8225667a02cc6648abbbee611 | validate shared cell adapters and output heads |
| a281ae44f5a0505bf61f126f12aaf6db0a796377 | preserve fenced recovery and structural replay parity |
| ea0adb8bd8bf570ab24d025e82d093e8ae8dc9a4 | expired-renewal capacity and atomic ledger errors |
| 57aa8d5bbd054a7013870be4c5b1599811b21a97 | Integrate audited Cell, TaskFlow, and Fleet Rust fixes |
| 1a9cd3e8a8de6b85db91effafde0ffeb6ba40c19 | Merge current main into audited Rust integration |
| 6007681c4e37a4d99ea03890a670628737e0cb5f | Merge PR #8775 |

前三项是功能修复，后三项是集成/合并提交。本轮只读审计没有运行上述新增测试，也没有将提交标题中的 audited 当作独立测试收据。

## 6. AGENTS、manifest 与锁文件

最新主线两个端点扫描到的 287 个选定 policy/manifest/lock 文件没有任何差异。匹配覆盖 AGENTS.md、Cargo.toml、Cargo.lock、package manifests、常见锁文件、MODULE.bazel、justfile、rust-toolchain.toml 和 CALLERS.toml。

- 全仓库 AGENTS.md 路径为根 AGENTS.md 与 codex-rs/tui/src/bottom_pane/AGENTS.md，两者均未变化。
- 根 AGENTS.md blob 为 faa57cc0db48123e1011f1eb47692cd3bbbcfc3a；69be、f070、两个 main 端点一致。
- 最新这 6 提交没有改 manifest、依赖或锁文件。
- 跨分支另有一个已存在的锁差异：research/69be 的 serde、serde_core、serde_derive 为 1.0.230；main 为 1.0.229。只有这三个 package 的版本和 checksum 行不同。
- 该锁差异属于研究侧相对共同祖先的增量，不是最新 main 推进。正式集成必须保留、审查既有锁文件选择；本轮没有重算或替换依赖。

## 7. “V4 重叠三路径”的方向澄清

69be 与旧 main 的 78 个 codex 端点差异、与最新 main 的 88 个差异，都不能解读为相应数量的主线单向新增。它们混合了两条分支的独有内容。

| V4 路径 | 共同祖先 / main | 69be / f070 | 结论 |
|---|---|---|---|
| hepta-intelligence/src/cell_ridge_artifact.rs | 不存在 / 不存在 | V1 owner 接线 / V4 拆分后的 V1 接口 | 研究新增，不是删除冲突 |
| hepta-intelligence/src/cell_ridge_artifact_tests.rs | 不存在 / 不存在 | V1 测试 / V4 适配后的测试 | 研究新增，不是删除冲突 |
| hepta-intelligence/src/lib.rs | 两者相同 | 新增 V1 exports / 再增 V2 与共享 owner 模块 | 仅研究侧改动 |

研究侧基础接口包括 CellRidgeArtifactPinV1、CellRidgeArtifactV1、LoadedCellRidgeArtifactV1、publish/load_cell_ridge_artifact_v1；V4 再增加显式 row-source V2。最新 main 没有一套相反的 ridge artifact 实现需要选择。应保留完整研究增量，不能只移植最后一层来源适配。

## 8. 唯一实际 Rust 三方冲突

路径：codex-rs/hepta-neuron/src/lib.rs。

- common blob：3aefbb428544b6f13044ea00329d2535e8e50711。
- main blob：833bb5df9806311b591454f68d9612ceff8d728d。
- 69be 和 f070 blob：f8a1d0b7a4c8f02bd6bdef068946ee631847a0d5。

只读 git merge-file --stdout 对三个 blob 副本返回 exit 2，并输出两处冲突：

1. 同一位置新增 mod cell_population 与 mod cell_ridge_update。
2. 同一位置新增五个 CellPopulation exports 与三个 CellRidge exports。

需要保留两边的 module 和 exports：

- 主线：CellDeferredPreparationV1、CellDispatchTimingV1、CellPendingDispatchV1、CellPopulationRunV1、CellPreparedDispatchV1。
- 研究：CellHeadRidgeLearnerV1、CellRidgeCandidateV1、CellRidgeInputBindingV1。

主线新增的 NeuronRecordedExecutionV1 和研究新增的 payload/ridge/context-filter exports 也应完整保留。文本预览未应用到源文件，未形成合并 commit；不能将预览当作编译成功。

## 9. 数值契约是否可能改变

对共同祖先、main、research 的关键 blob 做了精确比较：

- head_ridge.rs 与 cell_ridge_update.rs 仅研究侧存在；main 没有另一套 solver。f070 与 69be 的这两个文件 blob 完全相同。
- HeadStatisticsV1::snapshot_binding 仅研究侧新增，绑定 contract、排序后的 sample IDs、Gram/RHS Q48 数据；统计和 merge_exact 的原数学计算未被 main 改写。
- cell_head.rs 的研究差异仅将原 canonical bytes 提取为 canonical_cell_head_bytes_v1，再由原 digest 函数使用；evaluate 的 Q24 数值路径没有差异。
- head_payload.rs 是研究新增，对既有 head identity 的 canonical bytes 编解码，未改 head V1 数据身份的原字段顺序。
- CellUpdatePortV1 新增默认返回 None 的 prepared_definition_digest；propose_cell_update 对返回 Some 的生产 learner 检查捕获的 definition identity。这是研究侧绑定收紧，合并时应保留。
- hepta-intelligence/src/neuron_runtime.rs 的研究差异仅将 cfg(test) 的 tests module 改成 pub(crate)，没有生产推理行为差异。
- TwoCellContextFilterV1 是研究侧独立新增的固定 head、显式观测过滤器，不是 main 的 CellPopulation，也不是本轮 Circuit host 的路由器。

因此最近 main 10 文件没有改变已测 ridge 求解器或 Q24 readout 算术。静态上保留两边增量后，没有观察到另一套 solver 覆盖原求解的风险；但这不是已完成集成后的行为测试结论。不可把丢失 ridge 模块后的编译失败误判为数学不兼容，也不可用覆盖 main 的办法删除其独立 runtime 增量。

## 10. 较早主线独有 runtime 增量及边界

这些增量早于本次 6 提交，已包含在 7e6060/600768，69be/f070 尚未包含：

- NeuronMetricsGroupCommitWriterV1::recorded_execution 与 NeuronRecordedExecutionV1：冷读取已记录 execution_digest 及 after_dispatch_intent。unresolved intent 返回 None；poisoned writer 必须重开。它是耐久事实回读，不是新的来源授权。
- cell_population 与 staged dispatch：主线独立新增，需保留相应 lib exports。其存在不等于本轮已接通来源约束 ridge Circuit。
- neuron_feature_runtime_tuple_digest_v1：抽出 request/runtime 完整验证及既有 V1 tuple identity。原 V1 receipt 构建/验证复用此方法，未改变原 digest 字节布局；更明确地复核 request 并非新的数值求解。
- DurableControlJournal：新增 NeuronFeatureJournalRecordV1、neuron journal replay，以及 pending receipt 与 capture response 的合并容量预算。这会影响耐久 journal 的容量/恢复行为，正式 runtime 集成应覆盖。
- NeuronFeaturePlanV2、NeuronFeatureGrantProposalV2、NeuronFeatureBackendV2、recover_neuron_feature_v2 和 SequenceReaderHostV2 是独立 Feature V2 接线。
- NeuronMicrobatchPlanV1 增加内部 LegacyV1/FeatureV2 binding profile；旧 constructor 固定 LegacyV1。Feature V2 使用独立 scope/payload domains 和 neuron.feature.worker.v2 destination。不能把 source-row 或 Circuit 的 numerical receipt 当成 Feature V2/FinalUse grant。
- final_use_authorizer 将 transport 抽成 exchange，typed protocol 各自建/验请求；Feature V2 grant acquisition 与 turn/start token 分开。此处只审接口兼容性，没有执行或研究任何密码机制。
- prompt_pipeline/prompt_delivery 改为只输出错误 variant 名称，避免 diagnostics 展开不透明细节。Typed error variants 保留，不改变 ridge 行为。

主线这套动态 worker/FinalUse route 不会因合并自动接入本轮 fixed-now、read-only advisory 的 source-aware Circuit。该运行时调用闭合仍需单独明确 caller、clock、grant 与 receipt 的结合点。

## 11. 后续集成需要保留的约束

本轮不自动集成。若 root 决定集成，静态审计支持的最小操作边界是：

1. 以真实共同祖先处理两边完整增量，保留研究 solver、payload、artifact 与 source V4，也保留 main 的 population/runtime/恢复修复。
2. 人工审阅 neuron/lib.rs 的两个相邻新增冲突，保留并集；不改各数值函数。
3. 保留现有 serde lock 选择并明确构建使用的版本，不顺带刷新无关依赖。
4. 在最终精确合并树上重新验证 source-row owner、native ridge、Circuit 的关键行为，并覆盖受 main 变更影响的 Cell split / Fleet / TaskFlow 测试。旧 69be+V4 收据不能直接归属于新合并树。
5. 不把来源读取、历史 ACK、CellPopulation、Feature V2/FinalUse 或完整外部 agent capture 混为同一完成状态。

本轮未跑 Rust、未验证 GitHub CI、未自动合并、未编辑任何发布目录或代码。Chain main 未重新读取；沿用 root 给出的未移动状态，不把它记成本轮独立查证。

## 12. 可复核文件

证据目录：main:/private/tmp/hepta-main-delta-d01ae8c518bc。

- retrieval-receipt.json：固定两个 main 端点、compare 和完整树的 hash。
- tree-delta.json：10 文件全量 path/blob 差异与 6 提交日志。
- scope-matrix.json：各目标目录完整计数与研究 trace_v2 目录元数据。
- complete-patches/ 与 complete-patch-receipt.json：完整 blob 重建的主线差异。
- implementation-base-main-compare.json、research-main-compare.json：精确 ancestry metadata。
- common-base-tree.json、common-base-compatibility-analysis.json：实际共同祖先与三方路径关系。
- compatibility-analysis.json：端点差异；需结合共同祖先解释，不能作单向变更清单。
- compatibility-diffs/：main 与 69be 的选定接口/锁差异。
- numeric-runtime-diffs/ 与 numeric-runtime-diff-index.json：关键 numeric/runtime 的共同祖先差异。
- neuron-lib-three-way-preview.txt、neuron-lib-preview-receipt.json：未应用的两处文本冲突。
- evidence-manifest.json：本目录证据文件的 SHA-256 与长度。
- HEPTA_MAIN_DELTA_STATIC_AUDIT_20261221.md：本说明。

每个保存的 tree/blob API 响应均来自固定对象；所有 repo 文件只读。文本预览和报告是本临时证据目录的派生物，未写回研究分支。
