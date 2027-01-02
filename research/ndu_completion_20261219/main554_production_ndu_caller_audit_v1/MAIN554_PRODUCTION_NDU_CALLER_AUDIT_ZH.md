# main554：真实终值、参数 proposal 与持久发布的接合审计

固定仓库：TrillionniumFoundation/hepta-private-ci  
固定版本：554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1  
性质：SOURCE_ONLY 调用链审阅；0 模型、0 Rust、0 H、0 CI、0 候选执行、0 普通 ref 更新。旧基准 2040/3898 不因本包增加信用。

## 结论

最短待补接口是“从真实 owner 读取并冻结完整 episode 终值及同 episode 的已结算费用，再交给独立 evaluator 的净终值 law 适配器”。当前路径已有真正的 Ledger、Memory、Provider evidence、artifact CAS 和 signed CURRENT 机制，不能把它们全部称为声明壳；但这些机制并没有因 proposal 通过而自动组成全局 terminal NDU 的实测净收益比较。

SharedTerminalParameterPlasticityV1 的确定终点是 parameter proposal registry 与独立 rollback anchor。其请求带来候选、coverage 和独立 evaluation。它核验当时的 Ledger / artifact frontier、真实动态 owner 事实及签名后接受 proposal，不在这一调用中执行候选模型、计算候选净终值 law、写参数 payload 或发布 CURRENT。[R01:47–81；S05:102–139；S06:377–679；S08:492–503]

不能据此断言仓库没有实际训练、评估或发布。另一路 SharedTerminalRuntime 确实从当前冻结 Ledger 中的真实 Outcome 拟合 terminal-cell tabular artifact，并可通过 LearningArtifactOwnerService 发布和重新加载；ProductEvaluationRunner 也确实运行受控 holdout 的 IPS / SNIPS / DR 评估。这两条已有路径是可复用接点，却不是当前 parameter proposal 自动调用的 global-terminal-NDU 管线。[S13:231–286,291–354；S40:77–221；S26:1–249；S27:389–589,740–795]

## 1. 范围和来源边界

完整原件在本包 originals/ 下；SOURCE_SCOPE.csv 给每件固定 Git blob、完整 UTF-8 byte pin、行数、确切审读范围。55 件完整原文中，30 件为本任务完整审读，14 件为明确范围或模块索引审读，11 件为此前 001e4dfe39c7054bc9ac904f2a9f64f49a81438f 独审已全读的固定原件复用。本包不把“保存完整原文”偷换成“再次逐行审完全部原文”。

Sxx / Rxx 是 SOURCE_SCOPE.csv 的稳定索引。引用行号只指上述固定 ref。两个 lib.rs 仅用于模块发现，不据 re-export 宣称实现已审。搜索服务的默认分支后来是 7516ab…；本包保留搜索原回执，但搜索只用于找路径，实质结论均转到固定 main554 源，搜索空结果不构成固定树不存在的证明。

原四绑定候选 090141bb04f3d45867300d3ab6dec351013e180a 与其 peer 001e4d…单独保留。本包原件使用 main554 的 before，不混入该候选后像，不把候选当已合入 main。

## 2. Proposal 的真实调用闭包

| 阶段 | 实际调用与事实 | 不能由此推出 |
|---|---|---|
| 提交入口 | AgentdPlasticitySubmissionClientV1 → AgentdState::submit_parameter_plasticity → 内部 producer；producer 将既有请求转给 legacy 或 shared runtime | 名为 producer 不代表它生成 evaluation、费用或训练数据 |
| owner 准入 | shared runtime 的原队列 / generation / admission；原 native clock；短同步 Ledger writer borrow | 队列准入不是候选部署权限 |
| 前沿 | snapshot 与 witness 的 chain digest、record count 相同；artifact owner 当前可用、opaque view 再校验 | 不能只凭调用方提供的 head 字串 |
| 动态事实 | 原 NDU projection journal + SparseJournal 或 typed Cell 历史 action + broadcast Policy artifact；参数 eligibility/modulator 数值重算 | NDU journal 的选中 projection 不代表运行过 global NDU solver |
| 候选完整性 | 按 profile 重新生成有限参数候选、核 coverage、独立 Generator / Observer / Evaluator 签名、每个 update 正好一份 evaluation | 不能从完整候选菜单推出完整 terminal/cost law |
| 提案落盘 | 原 DurableProposalRegistry append，然后独立 anchor；中途不确定则保留/poison 原 writer | 没有 parameter payload materialization、retain、CURRENT 或在线切换 |

来源：[S07:1–84；S12:1–114；S11:303–365；S08:258–320,492–503；R01:47–81；S05:27–139；S09:100–173,184–538；S36:53–163；S06:377–679]。

legacy runtime 也只是把原请求交给 propose_agentd_plasticity_v1；其“无 selection / model installation / release 权限”声明与执行 match 相符。本包没有把 legacy 的 supplied now 套到 shared owner 的 native clock 上。[S10:1–7,301–369；S07:38–78]

## 3. 真实 terminal 从哪里来

### 3.1 Native 和 provider 的已观察事实

NativeTerminalCapture 的 prepare/commit 重读实际 Agentd run owner、Memory source 和原 Decision ACK；签名 Outcome 的 relation 必须对应同一 episode 与捕获 support，且 prepared 对象保留 runtime owner 身份。它不是仅核调用者字符串。但 NativeTerminalObservation 包含的是物理状态、output digest、可选 output_tokens、model/provider/request/source 身份；“物理完成”不推导 usefulness。[S15:1–240；S19:1–325；S11:137–190]

CanonicalProviderOutputCapture 更进一步，从真实 Objective / Prompt / Evidence owner 取得原 publication、已 delivered terminal 和原 ProviderInvocationReceipt，绑定 run、thread、turn、attempt、request、input witness、output。commit 在 Ledger append 前先 fsync 原双签名 intent，支持原身份 reconcile，ACK 后源变化保留真实 ACK。它不会新发 provider 请求。[S16:1–311；S20:1–34；S28:1–225；S29:1–314]

### 3.2 Usefulness 的生产责任

两条 capture 都接收独立 Observer 的 AuthenticatedOutcomeV1 及签名。Outcome 的 value 是 Option<FixedQ32>，另有 unit_profile_digest、support_digest 和 watermark；Pending/Censored 不得携带被当成 Terminal 的值。实际用途值由 Observer 提交，capture 不从模型“完成”自动计算任务收益。[S30:105–195；S19、S29 的 signed outcome / relation；S32:59–63,141–145]

因此可以说“已通过 owner 身份接合的真实观察和外部评分进入 Ledger”，不能说“provider 成功即已测得净终值”或“完整 global NDU law 已生成”。

## 4. Paid cost 与 coverage：两个不同缺口

ProviderInvocationReceipt 的完整类型只有 schema / receipt / attempt / request binding / intent / terminal；Completed 携带 token_usage_sha256，而不是完整 usage 数值、价格、币种、结算记录或 paid cost。Native 捕获中的可选输出 token 数也不是费用结算。[S31:343–470；S19 的 observation 字段]

这不证明仓库别处永远没有成本系统；它证明本次追到的 terminal→proposal 数据通道没有给出将同 episode 的质量和实际费用相减所需的显式连接。Outcome.value 可能被外部定义为某种已净值，但单凭 unit_profile_digest 或命名无法确认；必须读取并认证该单位/费用/目标合同及原始记录。

已有 InformationCostJournalV1 不能填补这项证明：源码明确它是确定性的内存状态转移，reserve 必须由真实 effect owner 在派发前持久化；observe 接受调用者的 Measured(FixedQ32)，不连接 provider settlement，也不认证这个值的测量来源。Unknown/Pending 保持 None 而非零，这一点必须保留。[S39:1–7,57–107,313–342,366–478]

GeneratorCoverageReceiptV1 的 coverage 指信号、gaps、scales、候选语法与 owner frontier。build 使用外部 expected_parameters，verify 从 signals+gaps 重建同一个集合。独立 Observer / owner 合同须负责该集合的权威性。它不等价于“所有真实 episode / 执行费用 / 随机结果都被记录”，也不能替代有限 law 的质量。[S22:122–138,286–427]

共同的随机费用不能删除：即使两个策略共享同一 fee digest 或预算，净值 Y=Q−C 的方差仍含 Cov(Q,C)。本包不把 quality_only 的 advice 改名为 net_terminal，不把未知费当零，不用同单位摘要代替完整联合观察。

## 5. 已有真实 evaluation 与训练，分别覆盖什么

ProductArtifactHoldoutProviderV1 接到的是按实际 bytes 计算 pin 的 candidate / baseline pair；冻结 estimand 绑定二者及原计划。provider 在 holdout 已消费后释放对照输入。它的 runtime/adapter identity 仍是 trusted-host 断言，源码也明确“哈希一致不证明执行”。相同计划重试可能再次调用 provider，不能据该 API 声称模型 exactly-once。[S26:1–249]

ProductEvaluationRunner::evaluate_temporal_comparison 实际消费 holdout、释放输入、验证可比性、计算 candidate/baseline temporal estimator，再生成 metric gates；qualify_and_persist 接独立签名和真实 sink。其可选 metric source 精确为 Ips / Snips / DoublyRobust，输出是区间比较，而不是完整终值原子与二阶矩的 global NDU 核。[S27:389–589,740–795；S25:95–117]

SharedTerminalRuntime 的另一 train 路径真实读取 Ledger freeze；owner_terminal 要求完整冻结 source records、每 episode 一个 Decision 和一个已 finalized Terminal Outcome、同 objective/run snapshot/action set/unit，读取 outcome.value 构建样本，再由 strict tabular fit 拟合。它禁止未观察 action 的伪造 target；fit 前重验 freeze。该源码明确是 constant-state terminal-value baseline，不是一般 Bellman / causal improvement / deployment selection。[S40:1–6,77–221,224–301；S13:255–286]

LearningIterationCoordinatorV1 是另一个可复用协调 core：记录 Experience→Dataset→Training→Evaluation→Proposal→Selection→NextUse，保实际 predecessor / owner / deadline / lineage 约束。但 record 消费的是外部 observation 和 evidence_digest；source 明确认证、检查点及独立 rollback 域由 Agentd owner 完成。不能因这七段记录自洽就证明真实训练和费用发生。[S34:1–5,79–159,197–235,285–471]

## 6. 参数产物究竟由谁持久化

| owner | 实际修改 | 明确边界 |
|---|---|---|
| AnchoredPlasticityWriterV1 | proposal registry append + independent anchor | proposal receipt，没有 candidate bytes |
| PlasticityCandidateOwnerV1::materialize | clone registry 上 Register，真实 ArtifactCasOwner 写 exact payload；成功后提交调用者内存 registry 和 materialization receipt | 没有在这个方法内把 registry snapshot/CURRENT 写到持久 owner；原注释的 durable registry 应按实际调用边界理解 |
| retain / retain_evaluated | 修改该对象 phase/disposition receipt | 不发激活 event，不发 CURRENT |
| quarantine | 向 staged ArtifactRegistry 加 Quarantine，再提交内存 registry | 真正持久 registry checkpoint 仍由外部 owner 保存 |
| rollback | 检查真实 predecessor 仍 eligible、candidate 不 eligible，保 rollback receipt/phase | 不是回写旧 CURRENT，也不自动重启原模型 |
| CellParameterBundleOwnerV1 | 内存 CAS head、records、operation receipts；显式 snapshot_wire/reopen | 需要调用者另行持久保留并认证 snapshot/current head |
| LearningArtifactOwnerService / Host | Prepared→PayloadDurable→RegistryDurable→WitnessDurable→ACK；真实文件写入、文件/目录 fsync、signed head、原 writer lease 与 rollback floor | 是实际 durable publication；仍要求外部签名与当前前件，不能由 NDU 数字授予 |
| PublishedSharedTerminalModelV1 | 读取真实 snapshot/payload，owner 与 Memory/Ledger 再校验后只读 predict | publication/load 不是一般 selection/FinalUse/effect authority |

来源：[S06；R02:131–343；R04；R06；S23:1–408；S03:329–573；S33:529–865,1086–1123,1431–1471；S13:506–730；S14:1–409]。

CURRENT 在这里是 owner 验证的 signed current-head 协议；host 保存 immutable head/witness/registry 记录并 discover 当前 head，不能把任意名为 CURRENT 的文件或 candidate receipt 当成同一机制。

## 7. 第五绑定：candidate_artifact_receipt_digest 不能按名字认定

单独结论见 RECEIPT_KIND_BINDING_ZH.md。固定 main554 的 PlasticityCandidateQualificationReceiptV1 是外部 supplied receipt，字段类型为裸 Digest32；其 verifier 只重算整个 qualification digest、检查代次与 DENY_ALL，未声明该字段等于 PlasticityCandidateMaterializationReceiptV1::receipt_digest。[R08；R09]

发现的真实 generic role harness 另有明确生产链：RoleQualificationOwnerV1::reload_artifact → RoleQualificationArtifactReceiptV1 → content_digest → RoleQualificationReceiptV1.artifact_receipt_digest。该 domain 包含 cell/gen/role/definition、CAS/registry/state/reload，而不是 materialization receipt 的 preimage。[S41:35–100,303–380；S42:73–147,202–270]

本包既不能证明两者应等，也不能证明 Plasticity 字段一定指 generic role receipt 或 CellParameterBundleReceipt。后者甚至没有统一 receipt_digest 字段。正确动作是新增明确 receipt kind + typed body / 经认证 owner bridge，再在特定 materialization-bound 入口核等值，不能悄悄改变旧裸 digest 的语义。

原4绑定补丁保持不动。本包没有把 V2 正例中作者选择 materialization digest 的做法当成旧生产合同，也没有把 qualification.cell_id == decision.cell_id 升级成 manifest 认证。

## 8. 最小可实施接线

建议按 MINIMAL_INTERFACE_PLAN_ZH.md 的三段做窄后继：

1. 在已有当前 Ledger / capture / artifact owner 之外新增只读 owner evidence exporter：输出完整有限 episode manifest、原 record/ACK、实际参数 bytes / generation、完整单位/目标语义。首次可以明确 UnclassifiedObservedScalar，不假装 NetTerminal。
2. 独立费用 observer/settlement port 逐 episode 接入原 measured usage、价格/单位规范、已结算金额、未终态/漏项。全部来源齐全才导出 NetTerminal finite law；保完整 quality/cost 联合，不只均值或摘要。沿已有 ProductArtifactHoldoutProvider 的真实 payload 与 consumed-holdout 边界采集，不重新发明模型执行 owner。
3. existing global MM adapter 只消费该冻结 law，保 raw inputs / returned journal / error bands；独立 evaluator 将 advice 与真实 candidate materialization、当前真实 predecessor 和 evaluation profile 绑定。通过仍只是 ACCEPT_READY / retain eligibility；原 signed publication/CAS/ACK/next-use owner 独立完成后才报告实际动作。

这不是把数学核接进现有 propose() 的几行改动。当前缺真实费用来源、有限 law 的完整 cohort 规范、以及 Plasticity qualification receipt kind 合同；直接添加 accepted 或成本摘要会制造实测和权限。故本包交付可实现的接口/失败边界设计，不提交一个假定这些前件为真的生产补丁。

## 9. 正常验证义务

后继必须沿固定 AGENTS 的正常 test→fix→fmt 门；没有在本轮执行。应先核 fixed-main owner 4绑定修订、真实 Producer/Observer/Evaluator/Selector 边界，测试真实 registry/CAS/Ledger 路径，不能只测新 receipt 的 hash 自洽。

最小有辨别力用例：相同 receipt 但缺实际费用应拒绝 NetTerminal；Pending/Unknown 不得变零；同一 episode 质量/费用错配拒绝；真实旧 predecessor 非 candidate−1；候选版本换而 law 未换拒绝；materialization-kind 与 role-reload-kind 混用拒绝；evaluation 成功但 owner CURRENT/CAS 失败仍为未激活；失 ACK 只协调原 operation；负结果 retain/quarantine 的原事实完整保存。

本审计没有真实 damage、泄漏、收益或部署观察；没有执行这些用例。接口断点是源码可核的缺失接合，既有实际门与旧实验状态保持原样。
