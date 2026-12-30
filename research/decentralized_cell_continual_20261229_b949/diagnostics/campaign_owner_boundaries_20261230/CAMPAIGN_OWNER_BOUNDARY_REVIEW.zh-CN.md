# Campaign 的真实 owner、来源与撤回边界

审查日期：2026-12-30。基础源码固定为 `e9920642b2f2acb6fed9d1dcb1d0e13771635294`；来源有效窗口后继为 `860c21fb92f73ba69bd4e1155cc4fc30a3e2dc07`，CellHead 兼容图与 HCSN CURRENT 后检查后继为 `47b09f2bad27206a91bafb4b6885181c6b03a97f`。本文是明确调用路径的工程审查，不代表整个仓库或生产部署已经通过验证。

## 结论与状态

固定锚点 campaign 已能沿原 artifact owner 发布、重启后从固定文件冷载，并在贡献窗口清空后以新 generation 恢复 anchor。其 A0 anchor 与 A/B 贡献是不同来源：清空统计量不能清除 A0 的实际数据来源，也不能把模型改成 DatasetIndependent。当前桥接仍是只读候选消费，不等于当前服务中采用的模型已经切换。现有真实 selection、publication、CURRENT 和数值消费各有明确职责，不能用一个非零摘要替代其中任何一层。[campaign adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-agentd/src/cell_head_campaign_publication.rs) · [真实集成测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-agentd/tests/cell_head_campaign_publication.rs) · [selection](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/selection.rs#L1-L7)

| 边界 | 固定源码中已有能力 | 仍需保留的缺口 |
| --- | --- | --- |
| 发布与重试 | 原 owner 对 payload、registry、CURRENT 的持久发布及历史 ACK | 发布 append 不是某个 Cell 当前采用 head 的 CAS |
| 多来源声明 | anchor A0 与每个保留 partition 的来源映射；manifest 包含其精确 dataset 并集 | 宿主必须从原 source/semantic owners 核实声明；摘要本身不授权 |
| 候选冷载 | 固定文件、manifest、CURRENT、trust、payload codec 和撤回检查 | 不自动产生独立评估、选择或生产采用资格 |
| artifact 多前驱 | 请求/内存 transaction snapshot 保留 V2 前驱声明；旧磁盘 checkpoint 只保留承诺及 V1 投影 | 旧 V1 消费限制见下；后继完整正文/DAG 源码已另行发布，原生验证仍待完成 |
| 时间窗口 | 860 在原 Native writer 等待后、47b 在 Pen CURRENT 后与输出前重验 | 尚不是跨 Memory、artifact 与效果 owner 的分布式原子 FinalUse |
| 撤回后 anchor 恢复 | A/B dataset 撤回不删除 A0；新 generation 的无统计量 payload | artifact 历史关系与实际内容依赖仍共用 predecessor 图 |
| 不同 Cell 独立 generation | 单个 head 可逐代更新 | V1 shared feature batch 仍要求同代；见显式 epoch bundle 方案 |

后继 Rust 代码已发布并逐文件读回；隔离原 `just fmt` 和 `git diff --check` 返回 0。编译、原生测试和最终完整工作树门禁交给原有单队列执行；本文不把这些尚未返回的结果记为通过。精确文件摘要和格式观察见同目录 `SOURCES.json`、`NATIVE_SOURCE_WINDOW.zh-CN.md`。

## 1. 为什么 publication CURRENT 不是当前采用的 campaign

`LearningArtifactOwnerService::publish_inner` 处理实际 artifact 发布，涉及 registry 的并发条件、持久检查点、payload、registry 和签名 CURRENT。它允许同一系统保存多个候选。把这一 append 条件误写成“只能发布当前 campaign 的唯一下一代”，会破坏合法候选比较，并仍然没有完成真实 serving owner 的切换。[owner service](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/owner_service.rs#L368)

`VerifiedCurrentRegistryViewV1` 证明的是实际 owner 当前 registry 视图。`RevalidatingCandidate` 明确不携带选择权限。`VerifiedArtifactSelectionV1` 的私有字段由独立 selector 验证得到，但它也只允许精确不可变加载，不授予 activation、canary、promotion 或外部效果权限。这些对象可以成为后续组合的输入，不能改名后当成 campaign adoption 收据。[pinned consumer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/pinned.rs#L200-L250) · [selection 对象](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/selection.rs#L125)

已检查下列看似可复用的 owner；没有找到可直接绑定到当前 CellHead campaign 的真实采用接口：

| 接口 | 实际范围 | 不能替代的工作 |
| --- | --- | --- |
| `CellParameterBundleOwnerV1` | 内存中的 records/head/receipts、精确前驱和幂等 CAS；收据保持 DENY_ALL | 真实服务 owner 的持久切换、进程重启后采用状态、效果边界 |
| `CellBundleCutoverPlanV1` / receipt | 构造状态迁移计划并校验回读字段；receipt 包含外部 owner receipt digest | 真实状态 owner 执行与不透明回执的来源认证 |
| `PinnedCognitiveRanker::load_evaluated` | 使用评估选择加载已有 Tabular pin | campaign typed parent、当前 serving head 与采用 CAS |
| `RuntimeModuleSupervisorV1` | 模块 ABI、topology、shadow/canary 与状态交接 | 把普通数值 head 伪装成模块 ABI 不构成兼容接入 |
| `CellSplitExecutionPortsV1` | 明确 owner ports 和测试实现 | 文档仍要求生产 port adapter，不能把 MockOwners 记为已接线 |

依据：[parameter bundle owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs#L20) · [cutover](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs#L172) · [ranker](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-agentd/src/cognitive_ranker.rs) · [module runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-supervisor/src/module_runtime.rs#L172) · [cell split owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-agentd/src/cell_split_owner.rs) · [cell split owner 接线要求](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md)

这里的结论限定为这些固定源码路径；它不是对任意外部分支、已部署二进制或未审查 adapter 的不存在证明。

### 最小可接受的真实采用集成

实际 serving owner 需要提供一个不可由普通 DTO 构造的当前采用 pin，至少精确绑定 scope、Cell、head artifact、payload、campaign、local generation、encoder/输出契约以及原采用收据。提交动作必须消费原有独立评价/选择结果，在真实 owner 的持久切换点以该 pin 做 expected-current 比较，并提供与启动恢复一致的实际回读。数字化摘要只是绑定值，不能自行颁发权限。

需要真实回归的行为是：已采用 g9 后，基于 g7 的另一个候选可以作为候选发布，但不能被当作 g9 的直接后继采用；合法 g10 以 g9 为实际父代，在原有 gates 下切换；并发的同父候选最多有一个完成同一 owner 的采用 CAS；重启与 ACK 丢失后回读实际采用状态，不复活旧 head。只有 publication registry 或内存 mock CAS 的测试不能关闭这一缺口。本轮没有增加伪 registry 来制造通过结果。

## 2. 可复用的不透明来源对象及其边界

`SharedExperienceUseV1` 由真实 CognitiveStore 发出，保留 owner、consumer/workspace、Replay purpose、policy revision、Memory revision 与有效窗口。使用前 `revalidate_shared_experience` 会重新读取实际源 owner 并核对对象；`revalidate_time_window` 仅检查已经观察到的时间条件，不能发现读取之后发生的新撤回事件。[source 对象与窗口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-memory/src/shared_experience.rs#L66-L119) · [实际重验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-memory/src/shared_experience.rs#L353)

`verify_decision_replay_bindings_v1` 读取真实冻结 dataset，逐个核验 Decision 绑定、原 Generator 身份与实际启用的 Ledger verifier；返回的 digest 是已核验关系的承诺值，不是重新签发的 Replay 许可。原关系和 owner revalidation 仍必须保留。[Decision 关系验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs#L161)

现有 terminal adapter 把上述对象用于原生 source 读取、两动作终端拟合、发布与消费；它没有自动证明任意 trajectory observation 的语义投影、特征提取、partition statistics 或 A0 anchor 都来自这些授权数据。campaign 的 `source_binding_digest` 也不能证明这件事。[terminal adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-agentd/src/shared_terminal_cell.rs) · [campaign 来源匹配](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-agentd/src/cell_head_campaign_publication.rs)

下一步应在宿主 adapter 里持有真实 Memory use、同一 dataset owner 的冻结收据、原有 signed Decision 关系，以及实际 semantic/projection owner 的精确关联。对 A0 与每个保留 partition 分别校验覆盖；冷启动时从原 owners 重建当前对象，不能反序列化一个任意 hash 就恢复权限。若某一来源无法获得这些对象，应明确拒绝该输入，而不是把多来源压缩成虚构的统一授权摘要。这里尚未形成足以关闭该缺口的生产集成。

## 3. dataset 撤回、artifact 撤回与历史必须分开

V2 `DatasetWithdrawalRegistry::admit_manifest` 检查当前 manifest 声明的 `source_dataset_digests`。当前 campaign 来源匹配要求保留 partition 的 source binding 精确对应，manifest 的 datasets 等于 anchor 与保留贡献的并集。因而清除 A/B 贡献后的 g10 仍声明 A0，并保持 DatasetDerived。[withdrawal admission](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/closure_v2.rs#L334) · [campaign mapping](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-agentd/src/cell_head_campaign_publication.rs) · [A0/A/B 集成 fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-agentd/tests/cell_head_campaign_publication.rs)

但 `predecessor_ids` 目前也是 artifact 可用性父图。若 g10 的前驱仍为 g9，直接撤回 g9 artifact 会沿这个图影响 g10，哪怕 g10 的数值已恢复为 A0。已有 A/B dataset 撤回测试不能冒充“直接撤回 g9 artifact 后 g10 仍可用”的证明。为了放行而删除 predecessor 会丢失审计关系，也不正确。[registry ancestor checks](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/registry.rs) · [V2 predecessor 字段](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/closure_v2.rs#L40)

精确的后续协议需要区分两类关系：保留全部更新历史的 campaign/step lineage，以及当前参数仍依赖的内容父图。可能的版本化字段是 `history_predecessor_ids` 和 `retained_content_dependency_ids`，但名称本身不赋予语义。它们必须分别被 codec、manifest、实际 registry reader、撤回规则与采用日志消费；旧版本继续采用原规则，不能悄悄忽略历史或撤回。

旧 `prepare_dataset_revocation` 按 V1 manifest 的 `support_digest == dataset_digest` 选择目标；V2 publication 的 compatibility support 是 manifest digest。因此这个旧 helper 不能自动证明已经完成 V2 多 dataset 的撤回传播。[旧 helper](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/dataset_revocation.rs#L90-L117) · [V2 compatibility projection](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/owner_host.rs#L547)

withdrawal frontier 的安装还需要宿主完成认证、持久化和传播。集成测试重启时显式保留已观察 frontier，只证明对应 owner fixture 下的规则，不是全网实时撤回协议。

## 4. 已实现的兼容图修复

V2 publication 在仅有一个 artifact 前驱时投影为 V1 `Some(parent)`；零个或多个前驱都会投影为 `None`。原 CellHead consumer 依靠这一 V1 图，所以多边情况可能被当作根候选消费。后继 `47b09f2` 在 ridge/campaign 共用 `load_bound` 与 `predict` 中调用 `require_compatibility_lineage`，明确拒绝超过一个 artifact 前驱。predict 在取走 cache 后检查，失败保持关闭。[原投影](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/owner_host.rs#L547) · [修复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47b09f2bad27206a91bafb4b6885181c6b03a97f/codex-rs/hepta-agentd/src/cell_head_publication.rs#L333)

两项新测试使用实际签名 owner 发布请求，磁盘保留声明承诺及 V1 投影，完整 V2 声明由请求/内存 transaction snapshot 保留；随后重开 owner、打开真实 snapshot/payload，断言 cold load 拒绝。它们没有验证从磁盘独立恢复完整 V2 正文。campaign 测试同时保留 A0/A/B 三个 dataset，历史 ACK 仍可读。测试中的两个前驱是明确的已声明 fixture IDs，用于验证不受支持图的消费限制；它不证明这些父 artifact 的真实授权链或多边撤回协议。[ridge 回归](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47b09f2bad27206a91bafb4b6885181c6b03a97f/codex-rs/hepta-agentd/tests/cell_head_publication.rs#L29) · [campaign 回归](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47b09f2bad27206a91bafb4b6885181c6b03a97f/codex-rs/hepta-agentd/tests/cell_head_campaign_publication.rs#L617)

这关闭的是源码中的静默丢失多前驱检查，原生回归执行尚待单队列结果。真正的 V2 多边消费仍为未实现项；多 dataset 来源继续受支持，不能把二者混称为“不支持多源训练”。

## 5. 时间与最终使用边界

Memory 的 grant 在 `now >= expires` 时失效，时间为 Unix seconds；artifact manifest/CURRENT 的既有接口使用其原有 host 时间与边界条件。本轮按 NativeMilliseconds 转换后调用原 Memory 不透明对象的方法，不全局改变比较运算符，也不让逻辑 Fixed fixture 时间冒充 Unix 毫秒。[Memory 时间语义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-memory/src/shared_experience.rs#L110)

860 修复真实 writer 等待后的过期检查；47b 修复 HCSN CURRENT 文件读取后的新时间重验及输出前检查。二者不证明跨 owner 的原子性：Memory revalidation 完成后发生的新撤回，仍需真实 FinalUse 协议处理。数值输出继续 DENY_ALL，也没有获得外部执行或生产采用权限。精确测试范围、状态和日志见同目录的有效窗口报告。

## 6. 后续确认的 terminal 消费遗漏

沿原 terminal consumer 的进一步检查确认，签名 CURRENT 不能替代当前 V2 dataset 准入，多 artifact 前驱也存在相同兼容投影限制。独立后继 `128eb928cdb17bad8c5a3d6ae1020a68f2ef0a6f` 已补实际 owner 检查与三项 Native dispatch 回归，仍保留测试待执行状态。详见 [TERMINAL_CURRENT_ADMISSION.zh-CN.md](TERMINAL_CURRENT_ADMISSION.zh-CN.md) 与其独立 evidence JSON；此前 860/47b 的格式观察仍保持原固定源码范围。


## 2026-12-30 完整正文勘误与后继

此前“V2 sidecar 保留”不能解释为普通 owner 已持久化可独立冷读的完整正文。48a 的 checkpoint 只保存声明/事务承诺与 receipts；原请求/transaction snapshot 才保留完整 manifest/admission。后继 97a941f 首次加入此普通 owner 正文持久化，7a9430d 接通有界同 kind/objective 版本祖先消费；这是源码状态，原生编译/测试仍待统一队列，生产 adoption、lifecycle publisher 和跨 kind Circuit 未闭合。完整范围、证据和限制见 [V2_OWNER_BODY_DAG.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7bfba49c317c788f0df3ace89758373b6d904724/research/decentralized_cell_continual_20261229_b949/diagnostics/campaign_owner_boundaries_20261230/V2_OWNER_BODY_DAG.zh-CN.md)。原格式和测试待执行记录保持历史原貌，不事后改写为通过。
