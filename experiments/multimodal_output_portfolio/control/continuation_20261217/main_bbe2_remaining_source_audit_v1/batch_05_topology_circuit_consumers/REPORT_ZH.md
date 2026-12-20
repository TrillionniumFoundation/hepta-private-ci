# 固定 bbe2：拓扑、Circuit 与 Cell migration 的真实消费者审阅

## 1. 结论与固定范围

本批新增全文静读 22 个文件、12,280 行、470,176 字节。18 个为 inventory 的实现候选，3 个为 qualification Rust，1 个为 SQL migration（原清点归 other_data；本报告单列其作用，不改原分类）。与此前 208 个不同文件去重后累计 **230 个全文文件**。这是原字阅读与静态语义覆盖数，不是全仓编译、测试、默认启用或功能验证结论。

固定 repository 为 TrillionniumFoundation/hepta-private-ci；commit `bbe2f802c42748a3fbc53ad04937058f0dc459d9`，tree `620a80deab45f92a0787461bcfd299b4ef337e26`。后继 main 已由 ROOT 正常观察到 `a7c6c37848ffaddba8f4addd808c4a97945b3975`；该后继的全树差分与已读文件继承另作一批，本文不把 bbe2 结论直接外推到它。Git 搜索仅用于找路径，所有计入本批的正文均按固定 bbe2 取回。

本批修正了两种容易混淆的判断。第一，拓扑提案确有独立的运行时 apply/recover 消费入口，不能因提案自身 DENY_ALL 就称它完全没有消费者。第二，Cell Circuit 有完整的数值 qualification 调用链，但它明确使用保存的特征和本地 qualification lease；不能把该演示当作默认生产 Fleet 授权、重新编码或完整随机质量法则。

没有运行任何仓库源、测试、模型、AST、solver、H、HIA、CI，也没有更新 Git ref。执行的 121 项检查只读取保存的源码/JSON，核对固定 tree 的 bytes/Git blob/SHA256、完整阅读行数和去重覆盖统计。内联测试已随文件全文阅读，但没有运行；单独引用的测试模块仍未读。

## 2. 逐文件原件

下列正文均已全文读完；具体函数、证据范围和未运行声明还见 READ_LEDGER.json。源码完整原字以固定 commit/path 与 blob 为准，本地副本仅供复核。

| # | 路径 | 行数 | Git blob |
|---|---|---:|---|
| 01 | `codex-rs/hepta-automation/src/neural_circuit.rs` | 610 | `e9a492aad2a5caf4d72ea73cee3f947f4c505843` |
| 02 | `codex-rs/hepta-automation/src/circuit_v2.rs` | 1882 | `1af219b59df6fdcf75aba2f89ade93fa162520b9` |
| 03 | `codex-rs/hepta-automation/src/circuit_v2_recovery.rs` | 152 | `e515b3827963c4dc82c3f2390347711e18de0da6` |
| 04 | `codex-rs/hepta-automation/src/lib.rs` | 199 | `8426af206280fa2963e0553d26ba510c3fd183a3` |
| 05 | `codex-rs/hepta-agentd/src/cell_split_owner.rs` | 909 | `60e66fe5b1ecbbd8e2b63f137fa645f56c17771f` |
| 06 | `codex-rs/hepta-agentd/src/topology_plasticity_host.rs` | 574 | `a21aeb28e95cfaf19c1440ee4f32584f07c6ce36` |
| 07 | `codex-rs/hepta-intelligence/src/topology_product.rs` | 523 | `e4d71ed863344823e5dcf4522375ad4cf1f1dd38` |
| 08 | `codex-rs/hepta-plasticity/src/topology_governance.rs` | 377 | `760922b6a6f259bc71c454ac42f98d0668efcc76` |
| 09 | `codex-rs/hepta-plasticity/src/topology_v2.rs` | 740 | `f851a53968d499748404bc2020e553556aef30ab` |
| 10 | `codex-rs/hepta-runtime/src/cell_split.rs` | 817 | `7f376c82a3d8d36344ba67254244b6ad797c0811` |
| 11 | `codex-rs/hepta-runtime/src/cell_split_persistence.rs` | 368 | `68dee33f6eb57f89dcfbb6fbea08619838835079` |
| 12 | `codex-rs/hepta-operator-acceptance/src/cell_split_production_runtime.rs` | 358 | `e6d9f48cb97cd8cdbd02f8d4890fc9653dd69b2e` |
| 13 | `codex-rs/hepta-operator-acceptance/src/cell_split_production_contract.rs` | 637 | `886fc06285e42f0b5535187a52f4fe581b0672eb` |
| 14 | `codex-rs/hepta-operator-acceptance/src/cell_split_production_steps.rs` | 739 | `8dafc0b992bddfa3ee683845d8bf1d7ccc5828e7` |
| 15 | `codex-rs/hepta-runtime/src/topology_execution.rs` | 379 | `892ed29b7c4be52d2fe6654b4e8b196e276dbefd` |
| 16 | `codex-rs/hepta-runtime/src/lib.rs` | 1202 | `96c74d042d205ce8dfac8b495b2ecfa047e8833c` |
| 17 | `codex-rs/hepta-operator-acceptance/src/lib.rs` | 501 | `f04a40e3d8bcb2d45334dc89317bb210bd34d83a` |
| 18 | `qualification/cell_circuit_route_20261208/native_driver.rs` | 304 | `ae59d9947f79eefc1ebe8099a15f39f90c6b8da9` |
| 19 | `codex-rs/hepta-automation/migrations/0021_neural_circuit_v2.sql` | 77 | `8e2dbcc138ba16dceb6de78e805533b1fa7d1b88` |
| 20 | `codex-rs/hepta-runtime/src/organs.rs` | 418 | `0950be6088f669be5d00837646e624190efa0e5e` |
| 21 | `qualification/cell_circuit_route_20261208/native_profile.rs` | 282 | `5305246590f1b171cd9820de32d2543aff62d9ee` |
| 22 | `qualification/cell_circuit_route_20261208/native_graph.rs` | 232 | `82124dc1bd87823de58730fb0463e968a3bc2c65` |

此前覆盖继承四批及原 94 文件的精确 path/blob，不把再次查阅少量 caller 片段增加到新文件数。第 2 批已完整读的 `hepta-agentd/src/plasticity_runtime.rs`（`d1c57448d9c344171ae85d0abe888fe990e7a021`）仍是本批拓扑 producer 的实际调用证据。

## 3. 拓扑提案与实际迁移：两层边界均存在

### 3.1 提案生产不是执行替换

`PlasticityRuntimeOwnerV1` 的 topology 分支在 ready 状态下将 request、真实 ArtifactRegistry、DurableLedger、verifier、topology writer 与 anchor store 交给 `propose_agentd_topology_plasticity_v1`。新增全文的 topology_plasticity_host.rs 先从当前 registry/ledger 解析 admission，再和请求证据精确比对；不能用请求自报的旧 head 替代当前 owner 状态。成功还依赖独立 anchor 持久化；writer 的 bootstrap/resume/rollover/reopen 明确维护 fence 与 anchor。

`propose_authenticated_topology_plasticity_v1` 在 topology_product.rs 核 generator、observer、evaluator 的独立角色和对应原文、objective、generation、artifact 及 receipt 绑定，随后构造候选、admit typed handoff、追加 durable registry 并返回 anchor。此处的签名与 digest 用来绑定来源及授权上下文；它们本身不是数值质量改善、真实费用或四模态完整 law 的证据。

topology_v2.rs 给的是有限、版本明确的拓扑候选集：最多 31 个 edit 加 NoChange，精确 successor generation、操作/lineage/evidence 和 canonical ID。验证器在候选复制前做已有容量检查。其状态仍是 RequiresIndependentAcceptance，authority 为 DENY_ALL。该已有保护不能重新列作本批未修 bug。

### 3.2 已有真正的 runtime consumer

hepta-runtime/lib.rs 导出的 `HeptaRuntime::apply_governed_topology` 与 recovery 入口实际委托 RuntimeOrgans。topology_execution.rs 把以下各项一起验证：当前 CNS route 与 generation、后继 host/route、governed proposal、唯一选中 Update、实际层级图 digest、migration owner 返回的 handoff plan digest、writer fence，以及 apply/recovery 各自的 FinalUseBinding。

organs.rs 的 apply 顺序是：锁住当前 host；验证 transition；用既有 FinalUseAuthority claim 精确 binding；在 `with_verified_use` 中调用 `replace_read_only_generation_with_migration`；成功后更新 route 并给出 DENY_ALL receipt。恢复走另一个 binding/validation 分支。这是实际代码调用，不只是函数 export；但本批没有触发它，也不由源码推断某个生产部署已配置了新 successor。

该 crate 默认编入的是两节点状态查询图：空 status 输入、状态 adapter、只读输出。其存在不能推出自动运行神经训练或四模态 decoder；也不能反向推出整个 Agentd 项目没有物理模型链，后者在前批另有实际 caller。

### 3.3 Cell migration 运输已选状态，不负责训练或选择

cell_split.rs 的 CellSplitMigrationOwnerV1 实现 OrganStateMigrationV1 和 RuntimeTopologyMigrationOwnerV1。它从已提交 parent checkpoint 取得状态，要求 immutable selected weights、generation、cache/message fence 和 child callbacks 相符，再执行全部 child 的 prepare/validate/commit。失败或持久化不确定会 rollback/quarantine，不会把不确定输出当作可重新训练或可再次生效。

其状态包括 recurrent、eligibility、optimizer/cache 等组件；有组件与 snapshot 尺寸界。cell_split_persistence.rs 提供 regular-file/lock、临时文件持久化、fsync、原子发布及 DurabilityUnknown 分类。局部 witness/checksum 是一致性事实，不是独立 owner 认证；组件上界也不是整个持久化文件读取或进程 RSS 的统一保证。

因此，选定 child 的来源、性能/质量验收、真实 deployment 权限仍由已有外部 owner 与 final-use 流程提供。本批不将迁移成功解释成学到了新神经元或改善了 NDU。

## 4. Cell split owner 与 production qualification 的接线范围

cell_split_owner.rs 有实质性的七步执行编排：Artifact CAS、State Migration、Shadow Child、Independent Selection、Final Use Ready、Supervisor Fence、CNS Route Cutover。plan 绑定 proposal/candidate/lineage、objective/dataset/future window、generation、weights、migration、selection 和 final-use 范围。drive 每次先重验当前 ledger、已保存 receipt 与独立 witness，再观察原 operation key；只有权威 Missing 状态才进入新一步，unknown 不被改成可重试工作。

恢复要求外部独立 anchor，不允许直接从待恢复 journal 自造其信任锚；最终 completed 也要求七步 receipts、witness head 和当次终态重验。该文件明确是一个由 concrete ports 驱动的 product owner。已读 Agentd startup 范围没有安装这些 CellSplitExecutionPortsV1 的具体生产实现；这里只记录这个范围，不用全文搜索缺结果证明全仓不存在。

operator-acceptance 的三份 production 文件比单纯接口多一步：ProductionTargetHostRuntime 及 steps 确实顺序调用配置传入的 owner handles，完成十四阶段生命周期及 canonical packet 验证。contract 明列 11 类 owner：Artifact、CNS route、fault injector、tombstone、TaskFlow、host telemetry、hardware attestation、learning ledger、future-window evaluator、signer、canonical verifier。默认配置缺这些 handles，ensure_ready 返回不可用；它不会凭参数摘要生成真实 owner、硬件证明或部署权限。

resource samples、attestation、baseline/future-window observations、ledger/frontier、签名及独立 evaluator 各保留自己的来源和时间角色。steps 负责顺序和身份核对，不自己读取主机 RSS，也不自己重评媒体。canonical verifier 的正结果仍是外部 verifier 的事实契约，不是此 caller 对其内部实现的独立证明。production_evidence 只有经过这些步骤/flags/原 packet 绑定才可形成；仍不能从代码存在断言已做生产 qualification。

## 5. Circuit V2 与数值 qualification：真实调用但不是默认全模态法则

neural_circuit.rs 是旧 V1 到 TaskFlow 的 candidate-only compiler。Circuit V2 另有定义、run、activation 表及 additive SQL migration；没有把 V1 兼容定义悄悄当成 V2 authority。V2 校验 typed role/ports、同轮 DAG、可达性、明确的跨轮 feedback delay，以及 nodes/edges/round/activation/join 等上限。

实际 store 接口是 `start_circuit_run_v2`，并有 register、claim、complete 和 recovery。事务/fence/lease 检查、精确 completion replay、单 successor 或受限 feedback、node+round 唯一性共同约束流程。recovery 只准 inspect 原 claimed operation 并续一个严格前进且仍在外部 Fleet 范围内的 lease，不会把 unknown model/effect 重新排回 Ready。

CircuitFleetLeaseRefV1 保存 owner 提供的 grant/use/profile/projection 等绑定，本文件的形状和时间检查不等于独立 Fleet authority verifier。CircuitDecisionReceiptV2 保存 candidate_set、policy、model receipt、selected edge 和可选 selected propensity_micros；没有每个合法动作的完整概率、所有 chance 分支、四模态质量或完整运行费用。它足以做原选择的 identity/replay，不足以独立构成本轮 Python 全树 floor 或一般递归 g 的输入。

新增完整读的 qualification 三文件给出可核 caller：
- native_profile.rs 的 RecordedFeaturePort 原样返回输入的已保存 Q24 feature vector，再通过 SharedEncoderOwnerV1 为 router/children 形成同一 SharedFeatureBatch。注释与实现都明确这不是一次新的 Qwen/encoder forward。
- Profile 区分历史 v1 identity preimage 与 v2 exact encoder/head digest；结构化 action contract 必须匹配真实 route rule、margin、child width。边界核的是保存 profile 和数值头的一致性，不是外部模型训练正确性。
- native_graph.rs 构造 parent/router/child/abstain graph，compile 后要求没有 authority；qualification lease 明文标记非签名生产 grant。deterministic route 的 selected propensity 是 1,000,000，不是完整条件分布。
- native_driver.rs 在 prepare/resume 两阶段操作真实 store，持久化/replay route receipt，只执行 selected child 或 abstain。它是 qualification 数值消费者，不应误标成默认 Agentd startup consumer；本轮仅读源码，没有执行该 driver。

## 6. 对原 NDU—Neuron—多模态目标的实际缺口

| 已有事实 | 尚不能由此推出 | 最小下一步所需的真实数据 |
|---|---|---|
| Circuit 保存一次选择和 model receipt | 全合法菜单、完整概率/chance law 与 32 个条件 floor | 在实际 producer 处保留合法动作、每项概率/条件核、原输出与评分对象；未发生分支须由明确模型/枚举过程产生，不能从一次 receipt 猜出 |
| topology candidate 验证三方来源和 handoff | 每个候选的数值 NDU、费用、质量改善已经正确 | evaluator 的可检查数值原件及计量范围；签名只绑定该原件，不代替数值计算 |
| Cell migration 复制已选 state/weights 并可 rollback | 训练/选择已完成、换图改善全模态组合效用 | 选定权重的真实训练/eval 记录和原门；不在 migration 层虚构奖励 |
| configured production owner 提供 telemetry/future-window receipts | 缺失费项为零，或 future law 等于已发生观测 | 已结算费用与前瞻 quote 分开，保实际 clock/owner epoch/覆盖事件；unknown 明确传递 |
| 已读 canonical 流程中 utility 与 neural collection 有固定先后 | 新产生 signal 自动参与同一轮先前 utility 决策 | 沿既有次序，把已完成 observation 提供给明确的 next-decision 输入；不得未经证据交换生产调用顺序 |

这批未形成新的、足够证据支持的生产 bug 修复。上表是相对于原目标的明确数据契约/接线范围差距，不表示这些模块违反了各自声明的 bounded contract。下一可实施增量应落在实际 observation/owner producer：保存当前真实 input/feature/head/selected edge/child-run/receipt 的原字绑定，以及已知费用与时间来源，并由现有 next-decision consumer 使用。完整多模态 raw output、全部条件 law 或 prospective cost 未由现有接口提供时，应拒绝“组合输入已齐”的声明；不再添加一个未消费的 shadow wrapper。

本报告不新增 authority、owner 权限或部署机制，不改 canonical 次序。固定 main 的 coordinate projection 问题仍按此前结论归 main/research integration gap：研究分支已有窄拒绝与测试源码，旧候选 23c1 未应用，也不在本批重做。

## 7. 覆盖与待办的精确区分

| 范围 | 本批后仍 metadata-only / 未全文 |
|---|---:|
| 全仓实现候选 | 4,083 |
| 全仓 test/support | 2,037 |
| 全仓 examples | 57 |
| 全仓 workflows | 61 |
| 49 个 Hepta crates 的实现候选 | 697 |
| 49 个 Hepta crates 的 test/support | 585 |
| 49 个 Hepta crates 的 examples | 24 |
| 原 priority16 的实现候选 | 211 |
| 原 priority16 的 test/support | 274 |

Neuron 仍是实现 50/50 已读，**51 个独立 test/support、4 examples 未读**；不能用本批没有新增 Neuron 文件掩盖这些空缺。hepta-runtime 的 inventory 实现候选本批后全读，但两个独立 tests 文件仍未读。Agentd 仍余 51 implementation/76 test-support；Intelligence 余 8/19；Automation 余 22/22；Plasticity 余 9/5；Operator Acceptance 余 16/9；Control Plane 余 35/25。这些是同一分类器下的文件数，不是编译单元数、行为覆盖率或通过的测试数。

没有把 vendor、generated、归档源码副本、保存实验结果计入自研实现覆盖。SQL migration 的固定分类仍为 other_data，与其本批已全文阅读的事实并列保留。包含内联测试的实现文件按一个全文文件计，未拆成更多覆盖条目。

Git 搜索最初使用的 `start_circuit_v2_run` 拼写没有命中，后纠正为真实 `start_circuit_run_v2` 并按固定原件核 caller；没有把第一次空结果写成 orphan 结论。一次多结果输出截断仅影响展示，完整响应保存在会话，随后改为 path-only 列表，再全文读实际文件。一次尚未派发的本地原字保存工具调用被消息打断，之后重新保存并由 121 项原字核闭合；没有运行仓库源。

下一步先做固定 bbe2→a7c6 的完整 tree 差分，逐个复核已读 230 文件的 blob：未变继承，变更正文优先补读。全量差分不使用 Git compare 的 300-file 截断结果。之后再从真实 owner/utility/Group 邻接接口补覆盖，保持“目录清点、正文阅读、已运行证据”三者分账。
