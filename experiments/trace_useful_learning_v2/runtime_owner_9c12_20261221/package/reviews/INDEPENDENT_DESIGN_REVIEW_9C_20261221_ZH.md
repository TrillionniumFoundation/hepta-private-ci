# §9C 独立设计审阅：固定 g1 输入状态 → 真实 g3 候选 → 有界采用

日期：2026-12-21。审阅者：/root/research_evidence。性质：只读源码与接口设计；没有运行训练、模型或 Rust 门槛，没有修改 publisher、§9B 源码或 ROG 任务。以下 V2/V3 新名称是拟议 API，不是已经实现的能力。

## 1. 可执行结论与基线

现有数值求解器可以继续使用。最短合法实现需要分开绑定**固定数值 anchor、真实部署父模型、来源使用权、采用事务**。实际缺口是 source-aware ridge head 的运行 slot、持久安装读回与 CAS，而不是放松 generation 检查。

第一版只开放同一 Cell 的一次 g2→g3：固定原 g1 anchor/λ、同一编码器和动作/特征坐标、有限累计唯一 Decision、精确已安装 g2，以及 successor generation=3。不自动开放任意后代。数值 helper 可以先编写；生产 fit 必须等显式授权和真实 installed-parent 条件满足，不能拿 published-only 的 g2 代替。

基线是 §9B 最终整树 `8a93482db2f40823ed85ddbdb7a16adedb122411`，codex `0c6ac7368da92e1b0d6964357a185526cdf1ad88`。实施者完整清单 SHA256 为 `11a9356ee2254a8b445de2142329eebde4c285c76e77bc8605bfed14ee793a94`。本审阅独立读取 31 份文件并保留原字与工具返回身份，未重复全树资格。[SOURCE_READ_PINS.json](SOURCE_READ_PINS.json) · [审读范围](REVIEWED_RANGES.json)。

| 身份 | 必须绑定的实际对象 |
|---|---|
| 固定目标 | 原 g1 head/contract、λ、ordered schemas、normalization、action weights/bias mask |
| 累积输入 | 原 Decision/member、行值、精确 G/B、Ledger/consumer/principal 域、全部保留来源 |
| 部署父 | 运行 slot 的 g2 artifact/manifest/head/payload/definition/bundle、generation、单调 epoch |
| 新来源权利 | Memory policy/revision、精确新 target、consumer/workspace、原 Generator 的新关系 |
| 候选/采用 | g3 新身份、完整 predecessor/source closure、独立评价/选择、真实 slot CAS 与读回 |

§9B state 253–348 行仍按原 g1 contract 重建；published parent 48–51 行明确不证明安装。[state](source/codex-rs/hepta-agentd/src/shared_ridge_fixed_anchor_state.rs) · [parent](source/codex-rs/hepta-agentd/src/shared_ridge_parent.rs)。

## 2. 原事件的显式新目标授权

### 2.1 使用现有授权机制，不扩大旧 grant

拟议 `FixedAnchorRidgeTargetV2` 的 canonical 内容至少包括版本/domain、Cell/consumer、原 g1 artifact/head/contract、λ 与 ordered schemas、允许的 action mask、精确 g2 artifact/manifest、successor=3。用其规范摘要生成短于 128 字节的新 parameter_scope；不要重新解释旧字符串的权限。

现有 `CognitiveStore::grant_shared_experience(owner, request, expected_revision)` 已在 BEGIN IMMEDIATE 内验证真实 owner/source revision，按 consumer/workspace/purpose/target/recipient 产生不同 policy，执行 durable revision CAS。`read_shared_experience` 对上述字段、撤回、到期和 Memory revision/content 做当前核对。`revalidate_shared_experience` 要求整份 receipt 与当前值相等。因此不必新增 Memory Replay wire enum，但**必须取得真实 owner 的新授权**。字符串和 cloned receipt 都不授予权利。该接口是受现有 owner composition 约束的 in-process API，不是远端 enrollment，也不授权安装。[Memory 源码](source/codex-rs/hepta-memory/src/shared_experience.rs) 29–53、155–370 行。

第一版采用“这次 g2→g3”的精确目标，避免预设无限后代权利。若未来使用家族 scope，允许的代际/目标/consumer/期限必须由实际 owner 明确授权，另行设计。

### 2.2 新关系必须由原 Generator 产生，原 Decision 不改

`DecisionReplayBindingV1::for_decision` 从实际新 Memory use 与原 record 构造关系，含原 record/event/support、新 policy/revision、consumer/workspace、target/recipient。现有 verifier 要求完整 frozen dataset，并逐一核对原 Decision 的同一 Generator principal、controller、credential chain、signing key、scope、authority epoch。[关系源码](source/codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs) 64–112、161–286 行，特别是 239–260 行。

可行正向路径是**保留原事件字节，只新增 grant 与原 Generator 对新关系的签名**。旧关系绑定旧 target，不能重用；另一把当前 key、同名 principal 或新 epoch 也不能替代。若原身份不可用、过期或已撤回，应拒绝；委托/轮换需要明确的新授权合同，不能顺带放宽 verifier。关系认证不证明 teacher 标签正确或训练有用。

### 2.3 原 g2 与新训练目标要同时复验

原 g2 继续用原 V1 grant、原关系和完整 artifact 祖先闭包；用于 g3 的所有累计成员另须获得新 target 的当前 grant/关系。新授权不替代已撤回的旧 g2 依赖。

`AgentdSharedReplayHostV1` 固定一个 purpose，`read_source` 总以该 purpose 读 Memory；原 `SharedRidgeSourceV1::from_current` 又精确比较 profile.parameter_scope。不能让旧 host 接受任意 scope。最小方案是新私有 V2 composition，分别保留原 parent host 与新 target host，核同一真实 Memory/consumer/workspace/Ledger 域，复用原关系 verifier 与行构造。[host](source/codex-rs/hepta-agentd/src/shared_terminal_cell.rs) 155–225 行；[source](source/codex-rs/hepta-agentd/src/shared_ridge_source.rs) 67–115、145–176 行。

迁移 §9B 输入时重读两套实际 grants，重建原 record/event/sample/values、anchor/contract 与 G/B，要求与选定 §9B snapshot 完全等值；新 permission/closure commitment 单独生成。新旧 relation digest 本来会不同，不能要求其相同，也不能只比较总矩或最终参数。换 policy/wrapper/snapshot 不增加 semantic member；同 member 改值必须拒绝。[rows](source/codex-rs/hepta-agentd/src/shared_ridge_rows.rs) 114–205 行；[row index](source/codex-rs/hepta-agentd/src/shared_ridge_continuation_sources.rs) 287–329 行。

## 3. 现有 owner 的确切能力

| 已有接口 | 可复用 | 不提供 |
|---|---|---|
| read_current_published_ridge_parent / check_ridge_parent_current | 实际 g2 payload、Memory/Ledger/artifact 当前性 | 当前运行安装资格 |
| CellStateOwnerV1 / propose_cell_update | definition、source frontier、writer epoch 前后核对、预算、DENY_ALL | 参数安装或采用 |
| CellOwnerJournalV1::reset_at_frontier | 持久 source invalidation、writer fence、清旧 checkpoint | 新 definition 安装；恢复仍要求原完整表 |
| CellPopulationRunV1 | 固定表的一次 run、原 journal/inference/readback | 热替换；版本表只是描述，新表只影响新 run |
| CellParameterBundleOwnerV1::publish | 内存组合记录 CAS、exact retry、DENY_ALL | durable tensor/runtime 安装 |
| PlasticityRuntimeOwnerV1 | Agentd 生命周期内的 bounded proposal owner | 安装、selection、topology apply 或发布权限 |
| ArtifactSelectionVerifierV1 / record_verified_selection | 当前 registry 上真实独立 selector 与候选绑定 | 自身完成效用测量或 activation |
| CellSplitExecutionPortsV1 | 实际 owners/readback/fence/FinalUse/CNS 规则 | 已有 production 实现；startup 明确未安装 ports |

定位：[update](source/codex-rs/hepta-neuron/src/cell_update.rs) 1–2、75–157；[journal](source/codex-rs/hepta-neuron/src/cell_journal.rs) 46–55、156–178；[population](source/codex-rs/hepta-neuron/src/cell_population.rs) 1–14、41–91、163–174；[bundle](source/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs) 21–137；[plasticity](source/codex-rs/hepta-agentd/src/plasticity_runtime.rs) 1–7；[selection](source/codex-rs/hepta-learning-artifacts/src/selection.rs) 260–396；[split](source/codex-rs/hepta-agentd/src/cell_split_owner.rs) 1–10、217–286。

同一 Cell 续训也不能直接套 Split：CellSplitPlanV1::validate 第 68 行拒绝 predecessor_id==child_id。改 Cell ID 会改变固定 Cell/anchor/target；删该检查不是安装适配。

已审接线没有可直接调用的 ridge-specific installed slot adapter。此结论限定于所读源码，不把文件名检索当成所有分支都不存在实现的证明。

## 4. 真实运行 slot、frontier 与采用

优先接真正持有并服务该 ridge head 的 runtime owner。若该服务尚不存在，最小可交付方案是在既有 Agentd 生命周期内增加有界 readout slot，复用原 artifact/Memory/Ledger owners。它必须实际持有解码 payload、按 slot 执行 forward、持久保存版本并恢复；返回 installed=true 的 metadata 对象不算实现。这首先闭合该 readout 服务，不能自动声称 canonical Agentd/CNS 已切换。

拟议 opaque `InstalledRidgeBaseV2` 只由实际 owner 读回构造：绑定 storage/trust/consumer/Cell、artifact/manifest/head/payload、完整 definition/bundle、generation、slot revision/epoch 和当前 source frontier，并与真实 published parent 交叉核对。权重相同但 artifact 或 owner 域不同也拒绝。

slot journal 至少包含 expected slot identity、operation ID/完整语义 digest、精确新 artifact/definition、fixed-anchor checkpoint identity、累计 member/closure、独立选择/采用依据、下一 epoch 与提交阶段。host 提供受控文件句柄/目录，sidecar 不提供任意路径、trust root 或权威 current 指针。§9B caller-owned expected checkpoint 不是采用高水位。现有 [FileAnchorWitnessStore](source/codex-rs/hepta-neuron/src/witness.rs) 78–177 行提供可借鉴的 durable CAS/失败关闭模式，但其 header/anchor 绑定特定 JournalScope/generation，不能直接冒充任意安装日志。

### 4.1 两种 frontier 与运行中的 pending work

propose_cell_update 96–98 行要求 request.source_frontier 等于 state snapshot。旧 g2 运行 frontier 不必等于累计新数据 frontier。V2 request 应分列 expected_base_frontier 与 training_closure_frontier，由真正 owner 核对；不能手改 request 或临时 admit 假 state 使比较通过。

如复用 reset_at_frontier，必须真实授权迁移、推进 epoch、清 checkpoint，并遵守 pending inference 拒绝 reset 的原规则；该 reset 仍不安装模型。[cell owner](source/codex-rs/hepta-neuron/src/cell_owner.rs) 222–264 行。

第一版在 slot 无未决调用的边界采用。旧 population run 保留原定义表和 pending admission；新模型启动新 run/journal，或另行实现受审 lifecycle transfer。禁止把旧 generation 结果提交到 g3，禁止改旧 journal header 伪装恢复。

### 4.2 捕获—重验—CAS—读回

捕获真实 g2 slot；fit/publish 保留其 epoch；采用前重读 g2、g3 artifact、全部旧/新来源和独立选择依据，重采实际时间，再在单一真实 slot CAS 完整 expected identity。并发两候选只允许一个取得该 predecessor；内容恢复但 epoch 已变化的 ABA 仍拒绝。

slot CAS 不等于跨 Memory/Ledger/artifact 的原子事务。[当前 artifact reader](source/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs) 82–100 行也明确是 point-in-time observation。后检查撤回时关闭可用 consumer，但保留已经/可能提交的历史；不可谎报未采用，或自动启用同样失效的旧 g2。严格跨 store 撤回线性化需实际共同 fence/lease，不能从两次读取推得。

外部效果继续使用原 FinalUse/CNS 边界。新 readout slot、Selection、Replay grant 均不产生效果权限。

## 5. 数值 adapter：g1 求解、g2 保留、g3 新身份

原 CellHeadRidgeLearnerV1 把 definition.runtime、prior generation/head、统计 contract 绑在一起，并要求 from_generation=prior.generation；旧检查不放宽。[learner](source/codex-rs/hepta-neuron/src/cell_ridge_update.rs) 80–126、201–218 行。

新 `FixedAnchorCellHeadLearnerV2` 显式接收 anchor_g1+cumulative_statistics+λ，以及 owner-produced installed_g2+actual_definition+slot observation。Cell、encoder、宽度、ordered schemas、normalization 相同，但各自 generation 保持真实值。

原样调用 `fit_cell_head_ridge_v1(statistics, anchor_g1, λ)`，保留原 contract 和 residual/quantization diagnostics。它返回的 fit.head 仍为 g1 generation，并继承 g1 辅助行，不能整头安装。[solver](source/codex-rs/hepta-neuron/src/head_ridge.rs) 110–125、158–202、241–275 行。

以真实 g2 完整参数为底，只覆盖 action weights 和 action bias；value/uncertainty 行及 bias、abstain threshold 全从 g2 保留。用真实 Cell/encoder、generation=3 重新生成 canonical head digest，再经原 CellHeadV1::new 校验。完整 definition/bundle 仍走自身兼容合同；head hash 不是完整 runtime bundle。

changed_parameters/NoParameterChange 相对真实 g2 判定，不相对零 g1。只改 generation/digest 不能制造候选。新成员即使 Q24 后参数不变，也要保留在独立 durable pending collection；NoNewRows、NoParameterChange、Candidate 三者分开，没有采用就不推进 adopted lineage。

这些诊断只涉及固定 g1 action sum-loss，不覆盖 g2 辅助输出、Circuit 质量或泛化。本设计没有训练时间优势声明。

## 6. g3 制品、闭包和恢复

原 CellRidgeArtifactV1::from_learner 要求 parent bytes 等于 learner.prior；不能将 g1 数值 fit 直接包装成部署父 g2。[artifact](source/codex-rs/hepta-intelligence/src/cell_ridge_artifact.rs) 134–174 行。

新增 `CellRidgeArtifactPinV3` 分别绑定部署部分（g2 parent、g3 head、更新 request）、fixed-anchor objective、累计 snapshot/member/closure、新 target/关系集合。私有 from-learner 构造器读回真实完成候选，核 action 等于数值解、非 action/阈值等于实际 g2；public metadata 不能自行宣称这些等式。

复用真实 artifact owner：原路径已检查 immediate predecessor、generation+1、payload、schema、objective class、source union、parent support/current registry/withdrawal、历史 ACK。[owner](source/codex-rs/hepta-intelligence/src/cell_ridge_artifact_owner.rs) 63–185、243–334 行。新版本只增加 expected binding，不改变旧 V1/V2 含义；compatibility 同时绑定 g1 objective 和 g2 parent，实际 predecessor 为 g2。

源集合保留 g2 的全部 datasets、全部累计行依赖和本次数值 snapshot，仍受 64 项 union、原行/字节上限约束。[V2 sources](source/codex-rs/hepta-intelligence/src/cell_ridge_artifact_v2.rs) 98–149 行。registry 递归检查祖先 eligibility，但这是状态检查，不能声称自动逐个重验所有祖先 manifest expiry。[registry](source/codex-rs/hepta-learning-artifacts/src/registry.rs) 255–270 行。本次有限 g1→g2→g3 链应显式重验保留 manifests，不引入无限历史策略。

新 restore envelope 仅保存有界 claims/原 requests：g2 restore、固定 g1/累计输入、新 scope 下 policy/relations、g3 pin/publication request、slot 历史引用。新进程重新开真实 Memory/Ledger/witness/artifact/runtime owners，读取原保存签名和 payload，当前重验后直接使用 g3；不能重新 sign、fit 或 publish 来“恢复”。原 request.now 与当前 now 分离。

publication/adoption 丢 ACK 后按同 operation 读回；历史提交存在不等于当前可用。延续原 PublicationAcknowledgedSourceUnavailable 的分离语义。[publication](source/codex-rs/hepta-agentd/src/shared_ridge_publication.rs) 78–109、118–175、181–208 行。

## 7. 最小分阶段补丁

| 阶段 | 拟议改动 | 交付与停止条件 |
|---|---|---|
| 9C.1 精确 target/双授权 | agentd 新 shared_ridge_descendant_target.rs、shared_ridge_descendant_sources.rs，复用原关系/行构造 | 实际新 grants/relations、原 g2 闭包、等值累计输入；缺授权就拒绝，仍不 fit/install |
| 9C.2 真正 slot/读回 | 真实运行 owner 的同 Cell readout adapter/journal；新 shared_ridge_installed_base.rs | 实际服务 g2、冷恢复同 payload/epoch；只有 trait/mock/metadata 则安装仍未闭合 |
| 9C.3 fixed-anchor learner | neuron 新 cell_fixed_anchor_ridge_update.rs，小范围 export；旧 learner/solver 不变 | 真实 installed token、双 frontier、DENY_ALL g3；纯数值单测不能单独开放 host API |
| 9C.4 publication/restore | intelligence 新 cell_ridge_artifact_v3.rs，复用原 owner core；agentd 新 continuation publication/restore | 真正 g3、完整 lineage、无 sign/fit/publish 的冷恢复；尚无采用权 |
| 9C.5 实际采用 | runtime 同 Cell CAS，接真实独立评价/selector/必要 FinalUse | slot g2→g3、durable readback、旧 run/pending fencing；只关闭实际覆盖服务 |

这是依赖顺序，不是已通过阶段。可并行编写数值 helper/V3 codec，但生产 fit 必须等 9C.1/9C.2。最窄 readout 服务的安装与完整 Agentd/CNS 切换分别验收。

独立质量评价须绑定实际 g2 基线、g3、任务/成本口径和未曝光确认数据。ArtifactSelectionVerifierV1 成功只认证选择事实，不替代效用测量。只有来源、数值和 owner 正确性时，只能交付对应候选能力，不能把它写成 useful-work 收益。

## 8. 实际 owner 验收矩阵（本审阅未执行）

测试可使用明确的测试 owner/已激活信任，但必须走真正 durable Memory/Ledger/artifact/slot；手写 installed、fake CAS 或仅 serde 往返不算这些门槛。

| 场景 | 应观察到的结果 |
|---|---|
| 正向原事件迁移 | Ledger record/event bytes 不变；真实新 grant、原 Generator 新关系；累计 rows/G/B 等于 §9B，原 V1 依赖继续检查 |
| 只有旧 grant / 新 target 少一源 | 实际 prepare 拒绝；fitter 与 slot commit 次数为 0 |
| 新 grant 配旧 relation；错误原 key/epoch | 原 verifier 拒绝；不修改 Decision 让它通过 |
| published-only g2；同权重不同 artifact；错 owner/scope | 不产生 installed base，生产 fit 关闭 |
| 实际 installed g2 + 固定 g1累计输入 | gen3 canonical payload；action 等于固定 g1数值结果，predecessor=g2、anchor=g1 |
| g2 辅助行/阈值与 g1 不同 | 数值层用非零 fixture 检查保留；E2E 只用实际合法 g2，不能伪造 V1 parent 为此过关 |
| moving-prior 冒充 fixed-anchor | 小型确定性 oracle 区分目标，错误输入/binding 拒绝 |
| 同 member 换 policy/wrapper；同 member 改值 | 前者计一次、后者拒绝；不同 Decision 的等值行保留 |
| 新行但 Q24 参数未变 | pending members/moments 持久保留，NoParameterChange，无新 artifact/generation |
| prepare 后真实 slot 变化；两个采用竞争 | 完整 expected identity/epoch CAS 拒绝 stale；同 predecessor 一次采用，ABA 不过 |
| 原 generation 已 admitted inference | 最小方案拒绝 pending 时切换；旧结果不能提交到 g3，原 operation readback 保留 |
| Memory revoke、Ledger correction/unlearning、artifact withdrawal | 用真实 owner 操作，fit/publish/load/predict/adopt 在对应边界关闭；ACK 不复权 |
| 计算后/postcheck 前实际源变更 | 丢弃结果并关闭 consumer；已提交的历史仍保留，不能谎报无提交 |
| 丢 ACK / 崩溃 | 同 operation 真实冷读，不换 ID 重复提交；不确定保持关闭 |
| restore 少祖先/错 target/anchor/数值重哈希 | 从 owners 重建与独立 expected identity 比较拒绝；自报 hash 不授予权限 |
| A/B 真进程恢复→使用 | A 真正采用 g3；B 只开原 stores、读原签名/payload/slot，执行真实 g3 forward；记录 B sign/fit/publish=0 |
| g3 恢复后旧源撤回 | 当前 use 拒绝，历史 slot 可核；不自动启用同样受影响的 g2 |
| 缺 selection/错基线/过期；仅 ACK | 不采用；选择事实认证与实际质量依据分别检查 |
| 容量/union/generation/epoch 溢出 | 显式拒绝，无部分升级，不删来源换通过 |

A/B 若重新创建 fixture trust/lease，就必须报告该签名行为，不能称完全无签名恢复。单纯同进程 owner 冷重开也不能写成双进程。

## 9. 闭合边界

**现成可复用：** 精确 Memory grant/read/revoke、原 Generator 关系校验、Ledger frozen-record 当前读取、§9A/§9B 唯一行与矩、固定 g1 fitter、真实 artifact current/withdrawal/lineage/ACK、独立 selector 认证。

**需要落实的工程：** 新 target 规范、双 scope composition、真正持有/服务参数的 durable slot/CAS、anchor/base 分离 learner、V3制品/restore、独立采用和组合恢复接线。这里是功能正确性，不改密码原语，不研究其弱点。

**元数据不能补齐：** 数据 owner 未授权新目标、原 Generator 不可用且没有合法委托、缺实际运行/采用 owner、缺独立质量收益。无限后代授权、身份等式放宽、跨 store 原子撤回、全 Agentd/CNS 切换、无限历史/自动 unlearning 与 foundation model 涌现不在这个有限设计中。

§9C 关闭应来自**同一真实链**：实际服务 g2 → 新目标获真实授权 → 原 g1累计目标产生 g3 → owner发布/冷读 → 独立采用条件 → slot CAS → 新进程从原 durable stores使用g3 → 撤回与并发负例关闭。分开的测试结果和文档声明不能相加成该组合链已成立。

