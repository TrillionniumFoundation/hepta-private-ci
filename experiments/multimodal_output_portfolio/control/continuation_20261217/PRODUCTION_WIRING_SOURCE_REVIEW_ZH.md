# B1/B2 生产接线增量源码审阅

固定 main：`1c9bba2f4add855f5f47bde99d340bad3b7ab731`。本轮是只读源码审阅与实现建议；没有编译、测试、H 调用、科学执行或远端写入。完整文件身份、实际阅读区段及原账本关系见 [PRODUCTION_WIRING_SOURCE_REVIEW_FILES.json](PRODUCTION_WIRING_SOURCE_REVIEW_FILES.json)。

## 1. 结论与需要修正的现状

**两个具体接口缺口仍存在，但“生产 learner/modulator 完全没接线”会漏掉已经实现的代码。**

- `CellUpdatePortV1` 仍未找到普通非 test 实现；唯一显式 `impl` 是 `cell_tests.rs` 的 `Learner`。通用 `propose_cell_update` 是有边界检查的候选接口，当前不是实际优化器。
- `IndependentModulatorV1` 字段私有、只有两个读取方法，没有普通外部调用方可以生成首个实例的构造入口。测试通过子模块可见性直接写字段；`Clone` 不能生成首个值。该结论限定于这个 Q24 类型。
- Agentd **已有另一条实际 Q32 生产接线**：`PlasticityDynamicOwnerEvidenceResolverV1` 从 NDU projection journal、SparseJournal 和 broadcast artifact 重新核对 modulator、eligibility 及每个参数的信号；process bootstrap 会实例化该 resolver；runtime 和 product adapter 会重新解析 owner、验证独立角色和 evaluation，再提交有独立 anchor 的 proposal。[S02–S06、S14、S24]
- Agentd 也已有普通非 test 的**窄 terminal learner**：读取真实 ledger Decision/Outcome，冻结、拟合 tabular terminal artifact、编码成实际 payload，经既有 artifact owner 发布和加载，之后在每次预测时重新校验来源。`SharedTerminalRuntimeOwnerV1` 的 `Train`、`TrainBound`、`Publish`、`Load`、`Predict` 已接到这些实现。[S07–S12]
- `WorldModelPredictionV1` 当前给 `mean_outcome` 与 next-state marginal；它没有向调用方提供 outcome/next-state 的联合原子，更没有创新、持有时长及 reset 配对。它支持原有均值型用途，尚不足以直接承载一般 nonlinear NDU backup。[S13]

因此 B1 应拆成“已存在的 owner/候选/terminal 学习路径”和“通用 CellUpdate、147→152 参数及多模态闭环适配”；B2 应拆成“已有数据身份与窄 owner-derived target”和“仍缺保留联合随机结构的 critic 接口”。本轮静态读到实现，不把它登记为本轮生产运行成功。

## 2. 覆盖范围与固定来源

复用了旧 `source_reading_ledger.json`，Git blob `6b7fcd3f0d6f7e26285beaa49066e49817b34a7e`。原55件全文、4件部分阅读及 delegated 范围不被重写。Git compare 显示8e49→1c9b为ahead5/behind0，仅4个 intelligence-eval 路径变化；下表所有 B1/B2 目标源码均未改变。比较原文、旧调用点原文及本轮搜索结果保存在本地审计工作区 `production_wiring_1c9b/`。[C]

本轮**实际全文19个源码文件，共268,894 B、7,288行**：5个原全文复核、2个原局部提升为全文、12个原账本未列入的新增全文。其中1个是完整测试文件；另外5个文件只审明确区段。正文的“生产实现存在”不依赖把测试当调用方。保存完整字节或看到搜索命中均不自动计作全文语义阅读。

| ID | 路径（均位于 codex-rs/） | Git blob SHA1 | B / 行 | 本轮阅读 |
|---|---|---|---:|---|
| S02 | hepta-agentd/src/plasticity_host.rs | 163677cb0b6320b7d027597d85bb8aa9dfbf232f | 49395 / 1272 | 部分1–875；含全部生产实现及测试开头 |
| S03 | hepta-agentd/src/plasticity_learning_producer.rs | 507dc9a4e89399a3a67dc48c8f8b12f2a1a46a67 | 1875 / 47 | 全文；旧全文复核 |
| S04 | hepta-agentd/src/plasticity_owner_evidence.rs | c3db02b42db094556889774b40306198292dc27e | 52605 / 1438 | 部分1–772；生产实现，后续测试未全文 |
| S05 | hepta-agentd/src/plasticity_process_bootstrap.rs | 9916ec5ab7751b981738d993bd441480fd672b29 | 34348 / 936 | 部分276–435、601–689；构造与owner策略绑定 |
| S06 | hepta-agentd/src/plasticity_runtime.rs | d1c57448d9c344171ae85d0abe888fe990e7a021 | 12753 / 354 | 全文；旧全文复核 |
| S07 | hepta-agentd/src/shared_terminal_bound_training.rs | 50621d381ddb58eb795039694fb776761f164855 | 5128 / 139 | 新增全文 |
| S08 | hepta-agentd/src/shared_terminal_cell.rs | cf41ee70b14473f8c590e3b593b0021642268709 | 21017 / 541 | 新增全文 |
| S09 | hepta-agentd/src/shared_terminal_runtime.rs | 6a265ec0890e4b8abc2e9facfd485a4b05428c58 | 19217 / 492 | 新增全文 |
| S10 | hepta-agentd/src/shared_terminal_source_binding.rs | 3ba1e4ceaf696293b124931baeb001e7accae34e | 11636 / 287 | 新增全文 |
| S11 | hepta-bellman-operator/src/dataset_bound.rs | 7ae41bc0310d08ebb7bfb2913c4da60f805b3615 | 5509 / 160 | 原部分→全文 |
| S12 | hepta-bellman-operator/src/owner_terminal.rs | 66563aa4ca9758d6f1d9491ece8eaef6d07f75c4 | 8500 / 222 | 新增全文 |
| S13 | hepta-bellman-operator/src/world_model.rs | 556313af114ccfcc3e1215f4da8cd20529f9ae24 | 17221 / 515 | 全文；旧全文复核 |
| S14 | hepta-intelligence/src/plasticity_product.rs | 80a21bf5b5c235eaa3fd9230550b1ec4f36188b9 | 33201 / 804 | 新增全文 |
| S15 | hepta-learning-ledger/src/dataset_receipt_v3.rs | 342c645e29b6b525df447c8971a24f4fcd69e5c2 | 12303 / 345 | 新增全文 |
| S16 | hepta-neuron/src/cell_journal.rs | 279897dd1d2bb5a719f8aa265d984f0daa868aa8 | 17386 / 516 | 新增全文 |
| S17 | hepta-neuron/src/cell_owner.rs | 71b69648a67b768e62dd9321e9ec14a43c4651a2 | 14980 / 411 | 新增全文 |
| S18 | hepta-neuron/src/cell_tests.rs | d37d24f5ea99b60cf07cd32aca91870665fc26f1 | 25914 / 845 | 部分390–495；唯一CellUpdate实现与相关测试 |
| S19 | hepta-neuron/src/cell_types.rs | 712fe850d16abeea3dc859827e0082bf3343c780 | 12226 / 376 | 新增全文 |
| S20 | hepta-neuron/src/cell_update.rs | 98450a43ac2306f79dfe309628be23108f020094 | 5895 / 148 | 全文；旧全文复核 |
| S21 | hepta-neuron/src/lib.rs | 3aefbb428544b6f13044ea00329d2535e8e50711 | 16807 / 449 | 部分18–46、101–117、163–190；模块与导出 |
| S22 | hepta-neuron/src/plasticity.rs | e8918cea2b8eee409bbdc122c0fa4fdd42a2edca | 15268 / 458 | 全文；旧全文复核 |
| S23 | hepta-neuron/src/plasticity_tests.rs | 5c9a3d33895e647b3666b12f27c0239ad150d6fe | 3939 / 125 | 新增全文；测试源码 |
| S24 | hepta-plasticity/src/generator_v3.rs | afb384276cc0b0deeed6d160e7c1390535d482ad | 42388 / 1138 | 原部分→全文；包括内嵌测试 |
| S25 | hepta-plasticity/src/lib.rs | ba10c760be1c448cb68b14b024ae2dde57e44601 | 8452 / 210 | 新增全文 |

GitHub代码搜索返回的路径均绑定1c9b；对两个接口又对照旧全树调用点文本。这里定位的是显式源码定义/调用，不把搜索结果当成跨所有宏展开、动态装载及运行配置的形式完备证明。

## 3. 通用 CellUpdate 与 Cell owner 的真实边界

S20 的 `propose_cell_update` 先核 definition、scope、base bundle、from/candidate generation相邻关系、source frontier、数据大小和非空预算，再重算 trainable-mask 摘要；调用 learner 后核owner的scope/definition/frontier/writer epoch及candidate的身份、changed parameter子集、步骤/时间/内存上限与DENY_ALL。

**这些是对接口报告的校验，接口本身没有读取数据集或candidate payload，没有创建优化器，也没有主动测量CPU/working bytes。** 新生产实现必须由真实工作和已准入不可变字节生成这些字段；现有测试返回固定 `d("candidate")` 只是接口夹具，不能作为生产 artifact 物化。[S18、S20]

`CellStateOwnerV1` 已具 `admit_inference`、pending、lookup、snapshot、commit、reconcile。S17在内存分区内原子提交checkpoint与decision receipt，按scope、revision、writer epoch等精确快照检查；S16将相同语义接到有独立 witness 的日志，遇不确定提交需要原操作恢复/readback，恢复不再次调用模型。它们是**推理状态owner**，不是自动训练/采纳新权重的owner。[S16、S17、S19]

`CellDecisionReceiptV1`已有真实模型readout、selected candidate、policy、checkpoint前后、source及多项费用；要接critic应消费这类owner记录并补足真实后续outcome。不能用decision receipt中“选择了某动作”代替已经观测到输出质量，也不能把推理commit等同于learning artifact采用。

## 4. 已存在的动态 modulator/eligibility 生产通路

S04具体实现跨三个来源重新计算，而不是仅接收一个非零digest：

1. NDU projection journal须仍含原prefix，并对同objective/subject选中当前 `plasticity_modulator_digest_v1`；modulator向量为1–8维FixedQ32、每分量在[−1,1]。
2. SparseJournal当前checkpoint须可读，并包含独立已确认anchor；eligibility由当前checkpoint读取。其Q24→Q32转换为检查溢出的乘256。
3. broadcast artifact须在固定registry head下eligible，producer/objective/content与规范映射一致；每个参数显式指定eligibility index和L1≤1的modulator权重行。
4. `resolve_parameter_signal`重新计算eligibility及加权modulator，逐值核对query；信号digest再绑定learning rate、bounds与三个来源摘要。

S02的 `verify_agentd_plasticity_owner_evidence_v1`核owner allowlist、上下文和有效时间，admission重新读取artifact与ledger frontier；S05确实在非test启动路径构造dynamic resolver，并核配置owner与真实artifact producer。S06保留单个owner和有界queue；S03只是薄的提交handle，不持签名权或writer。[S02–S06]

S24按冻结profile枚举声明的scale，计算eligibility×modulator×learning-rate×scale，检查显式mutation policy和逐层/全局trust region，保留no-change。S14核Generator、Observer与Evaluator独立角色、全部候选evaluation和coverage，再写proposal且等待独立anchor持久化。它输出**proposal receipt**；没有完成训练、物化/安装权重、选择或发布模型。

故 `IndependentModulatorV1` 的Q24构造缺口仍须准确记录，但它不阻断上述已经存在的Q32通路。给Q24类型增加裸构造器也不会自动提供独立outcome、统计意义上的critic正确性或实际权重学习。

## 5. 已存在的 owner-derived terminal learner

S12的 `freeze_terminal_cell_from_owner_v1`只允许有界固定terminal profile：相同objective/run snapshot/action集合，每episode唯一Decision与已最终观测的terminal Outcome，相同unit profile，完整owner evidence。action从Decision的selected candidate取得，target从对应Outcome取得；拒绝nonterminal、future、缺值及多active outcome heads。`fit_terminal_cell_from_owner_v1`在拟合前再次revalidate dataset，调用真实strict tabular fitter。

S07/S10进一步支持原Generator签名的Decision↔Replay关系，逐项核exact record集合与原Generator身份。S08保留artifact、dataset、Replay use与签名关系；实际编码payload并核内容/size/generation；publish委托真实artifact owner。若发布已ACK而来源随后失效，保留原ACK但不返还可用model handle。S09在同一个生产learning sink中接完训练、发布、加载、使用请求，Memory await不持ledger mutex。

这是已实现的窄terminal经验学习路线。它只有一个固定sensor/state和terminal target，不能直接充当共享神经网络优化器、一般多步joint critic或因果policy improvement。当前B1描述应承认这条路线；本轮没有运行它或新增其质量结论。

## 6. B2缺口：数据身份、owner target与联合law是三件事

S15提供dataset receipt自校验，也提供对实际ledger replay的 `verify_dataset_snapshot_receipt_against_ledger_v3`。S11的verified wrapper核receipt、dataset/objective及完整唯一evidence集合；它接收的 `WorldModelSampleV1` 数值仍由调用方提供。**集合成员核对本身不等于从对应owner event重新派生每个state、next_state与outcome字段。** 实际生产接入应采用S12式owner派生，或有同等严格的字段绑定器，不把接口名字的“verified”解释成联合law已被验证。

S13的输入row确实携带 `(state,action,next_state,outcome,evidence)`；拟合后将outcome加总成一个mean，将next_state独立计数。返回的branch只有state/count/probability，未保留outcome条件分布。样本digest仍提交原配对，能用于身份追溯，但不能从预测数值字段直接恢复联合原子。

一个无需运行的新接口判别例：同一state/action下，两条等权row，令 `v(a)=1/2,v(b)=−1/2`。数据A为 `(a,+1/2),(b,−1/2)`；数据B为 `(a,−1/2),(b,+1/2)`。两者mean_outcome=0、next-state marginal均为1/2，但 `X=outcome+v(next_state)` 分别是±1和恒0，entropic CE分别为 `−log(cosh η)/η` 与0（η>0）。两个数据摘要会不同；问题在于预测接口丢失了计算该非线性备份所需的配对，不是声称其哈希相同。

下一版joint接口至少要保留原子质量、outcome、next-state及原row来源。对含g_z的具体离散NDU，还需同一row的创新/时钟/费用/reset，或证明这些量可由保留字段确定。仅增“每branch平均reward”仍不能表示该branch内的非线性风险；经验原子可计算也不等于总体law泛化误差已小。

## 7. 可先实施的最小生产接线切片

建议第一切片为 **Agentd内部、从当前owner事实生成信号的参数候选准备器**，沿现有Q32路径接到 `generate_parameter_candidates_v3`。这样可复用已经存在的来源核对、trust region、独立评价及anchor语义；它关闭“生产调用方需要自行重复拼装owner数值与来源”的准备缺口，不宣称关闭通用CellUpdate或NDU训练收益。

具体边界：

1. 在 `hepta-agentd` 新增小模块；抽取S04已有的current modulator/current eligibility/broadcast共同读取逻辑，生成crate-private不可变 `PreparedPlasticitySignalsV1`。它保存精确FixedQ32数值、parameter映射、三个来源身份及实际owner frontiers；构造只能来自现有具体owner组合。
2. 输入为已固定的参数集合、mutation/update-rule profile、scale及预算；eligibility和modulator从owner读取。对缺参数按现有coverage gap语义明确处理；真实零信号与来源缺失分别记录。保留Q24→Q32精确映射，第一切片无需经过缺构造器的Q24 `IndependentModulatorV1`。
3. 用这些事实构造原 `ParameterGeneratorProfileV3` 并调用原generator；输出为不可变候选准备件及签名请求材料。后续独立Generator/Observer/Evaluator照原合同签名，原product adapter照原路径重新准入；准备器不自产签名、最终evaluation或新权限。
4. prepare与正式admission可能有时间间隔；正式提交重新读取owner，任何相关projection、checkpoint、registry或dataset变化都走现有拒绝/重新准备语义。CPU/内存/工作量字段必须来自实际监督，第一切片不伪造 `CellUpdateCandidateV1.executed_steps` 等训练数据。
5. 保持API很小：建议一个crate-private准备入口和一个不带发布能力的输出结构，生产代码放新模块，避免继续扩张当前超过800行的owner/host文件。最终实现需按实际Cargo/Bazel依赖与嵌套说明复核。

这个切片不是把proposal digest填入 `candidate_artifact_digest`：proposal只是待评价的参数变化，后者必须绑定实际物化、可解析的候选artifact。通用CellUpdate生产adapter的下一阶段需明确artifact家族与参数映射、真实训练worker/数据owner、工作预算和已完成结果、取消/unknown对账，以及候选返回与artifact采用的边界。S09的async runtime也不能在同步 `CellUpdatePortV1::propose` 内靠无条件阻塞或重放来糊合。

若优先目标是B2，则另开一个小版本的immutable joint prediction surface，保留完整配对row并由owner字段绑定器产生；先验证固定经验backup，再按一般NDU误差预算接critic。它不应在修改V1均值接口的同时暗中改变现有调用方目标。

## 8. 必要集成验证（本轮未执行）

| 验证 | 必须观察到的行为 |
|---|---|
| 真实owner→准备→原generator | 使用真实临时NDU journal、SparseJournal、artifact/ledger owner；输出数值与owner读取精确相同，Q24→Q32无损；无需test-only `IndependentModulatorV1` 字段构造。 |
| 变化后的重新准入 | 准备后推进/撤销相关owner状态，原product admission拒绝旧准备件；来源失效不被转换成成功或NoUpdate。 |
| 参数和scope绑定 | generation、objective、window、参数集合、broadcast及dataset对应原件；缺参数有明确gap，其他模型/参数的事实不能进入本次候选。 |
| 无信号及无可行更新 | 保留现有ZeroEligibleSignals/PolicyDisabledUpdates/NoAdmissibleUpdate区别及独立no-change attestation；不把全部情况压成同一个伪成功。 |
| 发布边界 | 准备器不改变实时weights/checkpoint、proposal registry、artifact head或选择状态；正式proposal只有在既有独立角色/evaluation及anchor全部满足后才ACK。 |
| 工作预算和失败 | 测量实际准备/生成成本；达到上限、取消及owner不可用不返回伪造完整candidate。重试只依据原操作状态，不在unknown后另起重复工作。 |
| 后续CellUpdate adapter | 正例必须读取实际candidate bytes、由同一训练任务生成真实steps/time/peak，核mask与artifact家族；仅mock metadata的旧单测不够。 |
| 后续joint接口 | 上述两row数据产生相同marginal、不同joint backup；改变配对必改变joint身份；原V1均值结果兼容；owner行漂移、时间/reset/费用缺项明确拒绝。 |

实现后按仓库现有规范运行受影响crate的 `just test` 与真实 `just fmt`；不以此次只读审阅冒称这些门已通过。上表是必要集成验证设计，不是已执行结果或新的科学收益。

## 9. 可供当前总报告采用的修订句

“固定main已有真实Cell状态owner、NDU/SparseJournal动态证据适配、独立评价的参数proposal生产路径，以及读取owner Decision/Outcome的窄terminal训练/发布/预测链。通用CellUpdatePort的实际learner实现、Q24 IndependentModulator首构造接口、目标152参数及自然多模态消费者仍未在本次覆盖中接通。现有world model预测提供均值与next-state marginal；一般NDU所需完整联合随机结构、总体误差界与真实自然收益仍待实现和验证。”

[C] 比较、调用点及完整源码副本保存在本地 `/workspace/hepta-ndu-research/publication_queue/repo_audit_v2/production_wiring_1c9b/`；清单中的 `source_copy` 是该工作区路径，不是研究分支内的副本。远端可复核来源是本页固定 main、逐件仓库路径与 Git blob；不重复提交25份既有Rust来源。Git SHA1逐件独立核对；partial文件仍只按清单范围计入审阅。

固定Git来源示例：[CellUpdate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-neuron/src/cell_update.rs)、[dynamic owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-agentd/src/plasticity_owner_evidence.rs)、[terminal runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)、[world model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/codex-rs/hepta-bellman-operator/src/world_model.rs)。
