# 最小真实接口方案：owner 观察 → finite law → NDU advice → 原 owner 动作

基线：TrillionniumFoundation/hepta-private-ci @ 554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1。
本文件是 SOURCE_ONLY 接线设计，尚无新增 Rust/Python 实现、编译、候选运行或部署。既有 global MM 数学核、cell_global_mm_adapter 与有限 poll 控制器保持原字，不复制算法。

## 1. 具体接点，而不是新执行平台

A. 真实 episode 来源：Agentd 的 native/canonical capture 与 LedgerWriter::read_dataset_records。沿当前 signed Outcome、dataset freeze、ACK、withdrawal/correction frontier 读取；不从公开 JSON 任意重构“Verified”对象。[SOURCE_SCOPE S15,S16,S19,S28,S29,S30,S40]

B. 真实候选字节来源：ProductArtifactPayloadV1 / ProductArtifactPairV1 的实际 borrowed bytes + ArtifactCasOwner / LearningArtifactOwnerService 的已存在 payload；独立读取当前 predecessor。生成 ParameterDelta 不等于已经应用到这些 bytes。[S26,R02,R06,S03]

C. 实际对照执行/释放来源：ProductArtifactHoldoutProviderV1::release_after_consumption。它已受 consumed-holdout 入口控制，适合增加 net-terminal evidence 的并列 exporter。不能把其 reported identity 当物理执行证明，也不能在丢 ACK 时无条件重新调用它。[S26]

D. 参数 proposal 仍用原 SharedTerminalParameterPlasticityV1；它是受控 proposal 接口，不在其同步 Ledger borrow 内做模型 I/O 或网络结算。候选的独立 qualification、owner materialization、持久 publication 是后续责任不同的阶段。[R01,S06,S08,R02,S03]

## 2. 需要增加的最小数据合同

下列名称是设计名，不声称已存在。类型应放在 producer 能实际完成认证的层，验证器返回的已核对象字段私有；仅数据反序列化应得到 Unverified 声明，不能直接得到通过态。

| 设计对象 | 必须保留的原事实 | 来源与当前缺口 |
|---|---|---|
| FrozenOwnerEpisodeSetV1 | dataset 原字 receipt、真实 Ledger/witness cuts、correction/revocation/withdrawal cuts、显式 episode/attempt 列表、每项 Terminal/Pending/Censored/Unknown、原 record IDs/digests | 当前 Ledger 和 owner_terminal 已有可复用读取；完整样本策略必须在选择前冻结 |
| ArtifactExecutionPairV1 | 有序 old/new artifact ID、实际 bytes pin/size、generation、实际 predecessor、cell/definition/parameter-scope、执行 owner generation、原 operation/run/attempt 身份 | payload owner 存在；不可把 generic manifest 无 cell 字段当 cell 认证 |
| TerminalValueSemanticsV1 | explicit objective family、units/normalization、payoff support、质量评价定义、有限经验目标或总体目标、概率权重来源、误差/置信来源 | unit_profile_digest 本身不包含这些公开语义 |
| OwnedTerminalAtomV1 | episode/attempt、observation/finalization/watermark、exact observed scalar 原表示、单位、Observer 身份与签名、原 capture + Decision + Ledger ACK | 原标量可以导出，但未明确语义前标 UnclassifiedObservedScalar |
| OwnedPaidCostV1 | 同 episode 的完整执行阶段清单、每项原计量/结算记录与 owner、金额或 exact unit conversion、货币/价格/normalization版本、settled/pending/unknown 状态 | 本次调用链未提供这个真实 port；token_usage digest 和 InformationCostJournal::Measured 标签不够 |
| VerifiedNetTerminalLawV1 | 每原子 quality/cost 的同事件关系、Y=Q−C、权重、cohort 与参数版本、全部原 receipts，missing/unknown 明细、before/after cut | 仅 exporter 完成全部实际 owner 验证后可创建；不是一个 public bool |
| AdviceOwnerBindingV1 | 原核完整结果/journal、law 原件身份、parameter_freeze preimage、old/new 实际 artifact、实际前驱、request/run IDs、误差/阈值/目标 | 数学 advice 不授予 owner 权限；原 owner action 独立回执 |

收集上限应复用已存在的原路径门：terminal-cell 目前最多 4096 source records、最多 128 actions；artifact holdout payload 目前每件最多 16 MiB。新的完整 law/费用件须依据实际字段算清字节与工作量，再冻结独立资源合同；本文件没有自选一个“足够大”的任意生产 cap。

## 3. 两种可交付模式必须分开

### 3.1 只读观察导出，可先实现

由真实 Ledger + capture owner 导出有完整 provenance 的 scalar/usage facts；凡未知保持 Unknown。此模式可以立刻产生可复核文件或只读 typed result，但只有“实测 scalar/usage”含义。它不能自称 quality_only 或 net_terminal，除非外部单位合同明确给出该解释并已认证。

这一步可以与当前模型训练分离，不需要重复 provider/model 调用；按原 dataset cut 导出既有记录，源改变则返回 stale 并保留原观察前缀。

### 3.2 净终值比较，需要补齐 settlement port

独立费用 owner 解析原 billed/settled 数据或可认证的完整 resource→utility 账本。若只提供预估单价或预算上界，输出必须标为 modeled/interval cost，交付对应误差界，不能写“paid”。

对于一个同一有限经验样本集，可以在 exact 原值或向外有界区间上构建 Y；对总体 NDU 另需抽样设计、law 误差/置信及选择偏差控制。经验 law 的 100% 行完整性不是总体分布已知。OPE 的 IPS/SNIPS/DR interval 也不能无证明替代净值方差或完整联合 law。

共同随机成本不能抵消；必须保存 Q 与 C 的同 episode 对应。baseline 和 candidate 未配对时，不伪造跨策略同事件耦合；各自完整边缘 law 可分别评估 J，但测试/采样比较合同必须如实声明。

## 4. 串行 owner 接线与失效处理

1. 读取原 owner 的当前 head / lease / dataset cut，冻结有序候选和 objective。实际候选生成/训练如果未执行，停在 proposal；不能用 parameter delta 文本替代最终 payload。
2. 在已有执行/holdout owner 内完成实际物化与对照，保原 operation 身份、所有失败前缀和实际收费；原执行未知时协调，不用测试循环重放。
3. 冻结完整 finite law 与语义；完整成本未知时返回 INCOMPLETE_COST，未知/未终态样本不得丢掉后归一化为“完整”。
4. 调用既有 MM adapter，保存原输入、完整返回/拒绝/journal。objective_family 显式区分 contribution_vector、recursive_H36、global_terminal_NDU。不得仅靠相同摘要混用。
5. 数值可接受只产生 ACCEPT_READY。独立 evaluator 绑定真实结果、candidate materialization 和特定 receipt-kind 合同；这才进入 retain_evaluated 的后继明确入口。
6. 重新读取真实当前 owner predecessor / source grants；原 signed publication request 经 LearningArtifactOwnerService 完成 payload、registry、witness、ACK。
7. ACK 后的 source stale 保留既有 PublicationAcknowledgedSourceUnavailable；不能改成未发生，也不能授予当前 use。
8. selection/route/next-use 仍走原独立 owner；只有它们给出真实提交/使用回执才报告 ACCEPTED/activated。数值核、retain、publication 彼此不替代。

不要跨 await 持有现有短同步 Ledger writer borrow；不要为集成新增一个自动重试 writer 或绕过 independent current-head floor。

## 5. 拟定最小提交划分

| 单元 | 文件/位置 | 产出 | 仍明确缺什么 |
|---|---|---|---|
| I：owned scalar exporter | Agentd 新只读 module + SharedTerminalRuntimeRequest 的显式新变体；复用 owner_terminal 的 record/episode 校验，不复制数学核 | 冻结来源、全部观测与状态；0 mutation | 成本 settlement、quality/net 语义 |
| II：settlement bridge | 真实费用 producer 的 native port + exact episode join；位置必须在确认该 producer 后确定 | 完整、有单位和 provenance 的 quality/cost 原子 | 总体误差、真实独立 evaluator 的准入 |
| III：evaluation advice | hepta-intelligence-eval 的并列 net-terminal adapter；复用 borrowed artifact pair 和 consumed-holdout | 原核 advice +完整 law/evidence | retain / CURRENT / selection 权限 |
| IV：typed disposition bridge | hepta-learning-artifacts 新明确 materialization-bound 入口；保旧 API | 将已核独立 qualification 与真实物化 receipt 精确连接 | 不自动切换 route，仍需原 publication/selector |

每个单元按 <500 changed lines 可审提交，保完整 before/after。不能为了行数删掉 provenance 或失效分支。当前没有实现/提交上述四单元；优先 I 的完整原件导出和确定 II 的真实费用 producer，而不是先放开 IV。

## 6. 具体未执行资格设计

这些是后继正常 Rust 测试义务，不是本轮 PASS：

- 用真实临时 Ledger/CAS/owner fixture 验证 episode set 必须等于冻结列表，漏一项、重复一项、错 policy/generation、错 unit、错 old checkpoint 均拒绝。
- 原 Outcome Pending/Censored/Unknown 保留；不能推导为零 reward 或零成本。
- token_usage_sha256 已知但 settlement 不存在：INCOMPLETE_COST，不能走 net-terminal ACCEPT_READY。
- 同 amount/价格但 episode/attempt 不同：拒绝；共同随机成本保持逐样本，不能只比较费用均值。
- 完整成本有超预算/未知分项：原记录仍保存，owner 不派新 work；不从失败退款或重试。
- 候选 bytes 与已冻结 ArtifactExecutionPair 不同：原 advice 不可复用。
- materialization 的实际 predecessor generation 非 candidate−1：比较真实 registry predecessor，而非减一构造。
- generic RoleQualificationArtifactReceipt 与 MaterializationReceipt 互换：receipt-kind 不符先拒绝，拒绝前 owner/registry/文件无 mutation。
- 数学 ACCEPT_READY 后原 owner head 前进或 writer lease 失效：不给 ACCEPTED；未知 CAS/ACK 只按原 operation 调整观察。
- 实际 publication ACK 后 Memory/source 撤回：仍留 ACK，当前使用失败；不回写历史结论。
- pure adapter 拒绝、预算耗尽、candidate execution失败和负收益分别记录，不把它们全部归为 COMPLETE_UNSUCCESSFUL。
- 对现有 source-correct path 保留正常 test→fix→fmt，不在 fix/fmt 后擅自补重跑，也不继承其他 checkout 的 PASS。

## 7. 为什么本轮不直接给“全局 NDU 已接入”的补丁

当前付费数据和 receipt-kind 的生产者合同不完整。增加 public paid_cost、verified=true 或仅 hash 完整输入，只能形成更强的声明自洽，不能产生实际来源。这个结论由本包真实 owner/caller 源定位得出，不是等待权限；原任务内的 source-only 工作已经继续到可拆实施的 API 与失败边界，实际启用仍须原 owner 数据和独立验证。
