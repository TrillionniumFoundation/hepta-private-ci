# 完整策略列导出候选：源与权限边界

## 交付状态

这是可供 Root 审查和有限资格的源码候选，不是已经集成／运行的模型控制器。五个 Python 数据核和语义 fixtures 可独立运行；两个 Rust 补丁分别适用于 main c85ff8b89a7111f5deb37e0c42434ab78dac2026 与 research 3d05c133417907cb23a60fc664524e5ab827b0d5 的固定文件。没有 merge、cargo、AST、import、Python fixture、H、模型、LP、exp/log 或 Git 写入。

本目录的最终有效源码是 candidate_v2。candidate_v1 是未发布、未冻结、未执行的起草文件，保留；v2 增加完整逐步 owner trace 与严格状态索引／整型检查。所有旧官方源、既有 owner、五门、24 槽、runtime epoch 和失败记录不动。

## 实际 API 与已有类型

- policy_column_export.export_column(policy_bytes, law_bytes, policy_sha, law_sha)：只消费两个完整冻结 JSON 字节串，返回完整有限策略列及精确／区间证据。
- export_for_exact_solver(requests)：重新准入原始字节，核最多八列共同 scope、context 权重、joint law 与路径预算；仅 exact_rational_reference 且 moment／cost 分子分母均不超过 128 bits 才给已有 solve(columns,b,w) 的 tuple。
- 保存区间始终是 saved_interval160，包含全部原 leaf evidence 和精确未投影 root 上下界；最后一次仅做 160-bit 向外投影。即使宽度为零，也拒绝进入现有 exact solver。
- 没有调用 exp/log、反算 CE、选策略、改 owner、dispatch、checkpoint、rollback、decoder 或模型。

真实复用的 Rust 类型是 GenerationExecutionConfigV1、SnapshotV1、DecisionV1、CompletionEvidenceV1 和 Sealed 相位。新 wire 明确把 Decision.value 保存为 value_bits；它仍只是旧动作值，绝不作为 root moment。所有 modeled_units 与 actual physical_mac 分列。

现有 GenerationExecutionSessionV1 只保当前状态和一个 completion，不保整棵策略、全部实际路径或物理 MAC；JointEntropicEstimateV1 是单 action 的 F64 CE／tilted weights，numerical_error_bound 当前 None。因此新增只读 require_complete_policy_column_source_v1 在当前实际类型上明确 Err：
- owner 尚未 Sealed／没有完成证据：DecoderNotCompleted；
- owner 已 Sealed：MissingCompletePolicyLawPhysicalMacAndRootMoment；
- joint estimate 数值界 None：UnboundedF64Point；
- 即便以后给这个单 action 填了误差界：仍 MissingCompletePolicyLawPhysicalCostAndDecoderEvidence。
两个门都不修改原值、费用、相位或 authority，也不从几个 digest 补造缺失轨迹。

正向 Python API 只支持另行冻结的完整输入记录。当前仓库没有自动产生该整套记录的已验证 producer，本候选没有假称它存在。旧 owner 或 action-Q 的直接 wire schema 会返回 Unsupported；新 producer 必须从真实 begin/observe 保存记录和独立数值证据导出，不能手填成功。此次三项正例只属于显式 synthetic_fixture。

## 两份输入的明确合同

policy schema 为 hepta.policy-column.full-tree.v1。scope 固定 source/model/target/objective/task/validator/cost-registry、正有限 eta 的原 64-bit word、模态 mask、原 modeled budget/horizon 与 evidence_scope。policy_id 和完整 policy 字节 SHA 共同绑定所选 policy；上下文 ID、input SHA、初观察 digest、精确 count/total 权重及根节点都保留。

law schema 为 hepta.policy-column.joint-counts.v1。它保持同 scope 的 state/action、estimate digest、sample_count、每个联合 atom 的 successor、NET reward Q32、正 count、全部 sample/evidence ID。每个 state/action 的 count 总和必须正好等于 sample_count；sample/evidence 全局不重复，最多 16,384 个。净奖励费用不得再次从概率或 moment 中重复扣除。

这些是本候选新定义的导出 wire，不是声称已有 Rust JSON API。其字段对应已读 main JointWorldModelPredictionV1／JointTransitionAtomV1，但 detached prediction 本身仍不是来源认证。独立持有的两个期望 SHA 必须来自 Root 的冻结来源准入。模块只核完整字节与声明的一致性，不鉴定 caller、provider、原奖励语义、数值 verifier 或 decoder 的真实性。

完整图限定为有限 history tree，chosen action 的全部正质量 joint atoms 必须一一覆盖。共享 DAG 节点／循环／额外不可达节点均明确拒绝；调用方若需 DAG，必须预先按真实历史展开并重新冻结，不在此模块自动补节点。state ID→原 usize 索引必须双向一致。

每个 emit 叶必须有：
- 同 task/validator/session 的原 Config、完整终态 Snapshot、CompletionEvidence、Sealed；
- 显式 decoder completed=True、required_mask=completed_mask、同 output digest 及独立 receipt pin；
- 整条 owner_trace：每一步原 before／version／action／cost_units、Refinement 或 Emission observation、after，以及逐步 physical MAC receipt；
- 与沿途同一个 joint atom 的 NET reward 和最终 terminal reward 相符的完整 return_q32；
- 同 eta/target 的 leaf moment 数值证据和 verifier 源／收据 pins。

trace 检查保留原版本从 0 开始、每 begin 加一、refine 消耗一步、modeled cost 每步先扣、observed successor 与后继节点相等、Emit 不消耗 refine 步、after 与最终 snapshot 同一。未完成、失败、unknown、缺叶或缺 trace 不会生成成功列。

## moment 与费用计算

对 context c 的权重 w_c 和完整路径 j：
p_cj = w_c × product(count/sample_count)。
所有 count 使用物理 joint law，不读取 tilted weights。每个 context 的终态 mass 等于其原权重，root mass 精确为 1。

root moment 下／上界为 Σ p_cj × leaf_lower/upper；全 exact 时二者必须相同。physical expected MAC 为 Σ p_cj × (initial_MAC + 每步 observed_MAC)。每一条路径另外核 hard path MAC budget，modeled budget 与 horizon 独立核。小概率超预算路径也拒绝，不能用均值掩盖。

输出 numeric_scope=conditional_on_frozen_leaf_evidence、numeric_verifier_or_decoder_authentication_performed=False、authority=deny_all。exact_rational_reference 表示外部固定有限参考所声明的精确 factor；本模块没有证明 exp(-eta·return) 的来源正确性。saved_interval160 同样保留外部 verifier 的身份和原端点，不把 provenance equality 当成数值证明。真实范围提升仍须原独立 verifier／parent admission，不能仅根据输出 status。

三项正例都取 NET return=0、eta=5，所以数学 oracle 是 exp(0)=1；两个 context 权重各 1/2，A 的联合 count 为 3:1，完整物理路径成本为 7／9／6，故 root moment=1、期望 MAC=27/4、最大路径 MAC=9。这不需要新 exp/log。将 hard budget 降为 8 时，均值仍不超预算，但成本 9 的路径必须拒绝。

## 与真实研究的接合范围

当前原 512-input／320-leaf 大科学结果没有在这里解码、重折叠或转成假 owner 记录。本候选是有限接口 pilot；超过明确 cap 或缺完整真实 producer 的情况返回错误，不宣称整体物理不可行。也没有把未运行 CE 标为 false 或把参考 margin 当物理收益。

没有改变原 root CE／quality／pixel／actual MAC／quarter-Armijo 五门、24 槽及 first-feasible。modeled units、物理路径成本、评价 forward 工作、缓存 IO 和历史费用仍分开。此模块不授予 adopt、回滚或 output 发布权限。

## 必要资格与资源

32 个固定语义用例：3 个正返回、29 个指定拒绝。覆盖联合分支遗漏／配对错位／净奖励绑定、稀有超预算、tilted cost、pending/decoder 不完整、轨迹缺失／版本／action index、bool 冒 integer、F64／conditional CE、160-bit 保真和拒绝 exact solver、context/source/target、重复 receipt、额外节点、非有限 JSON、旧真实类型 Unsupported、源 SHA 与派生 Fraction 超帽。必须不开 -O，普通未知异常不能当预期拒绝。尚未执行，不能称 32 项已通过。

API cap：每输入 8 MiB、512 contexts、8,192 nodes、4,096 emit leaves、每 action 1,024 atoms、总 16,384 samples、深度不超过 horizon+1≤33。单列 Work 上限 250,000 次 Fraction 返回尝试、输入 2,048 bits、返回 4,096 bits；所有派生加／乘都 checked。一次成功 export 的保守返回数为 3+2N+11L≤61,443；拒绝／超帽返回不是“原政策不可行”。整数临时保守 8,193 bits，原比较／JSON／SHA／字典开销不冒充 Fraction 计数。

exact solver 转换另生成 2 个 Fraction／列，不混入 export 的 Work 报告；最多八列完整重新准入，因此成功路径总上界 8×(61,443+2)=491,560 个可归属 Fraction 结果。没有调用原 solver。其输入 128-bit 上限原样保留；160-bit 区间不得通过降精度来满足。

有限 fixtures 建议由 Root 使用已准入的固定 stdlib Python 3.14，以 30 s／512 MiB／CPU100 执行一次，完整 stdout/stderr 归档。REQUEST_TEMPLATE 中解释器及 runtime pin 保持未绑定，不能直接 dispatch。无需安装第三方包、跑旧 Rust tests 或模型。Rust 两窄 patch 尚未编译；兼容性只据源码签名与逐字构造，不称已集成。

## 复建与原件保护

PATCH_MAP 绑定五个原文件的 commit、blob、大小、SHA 和五个候选完整 SHA。MAIN_CAPABILITY.patch 与 RESEARCH_CAPABILITY.patch 各自应用到其基线，不需要先将 main 联合模块并进研究分支；它们仅提供真实“不支持”接缝。Python 正向核只依赖 stdlib，无 Cargo 新依赖。

apply_capability_patches.py 固定 PATCH_MAP 自身 6,441 B／9ed1cd26…，先核全部原字节，再在全新 owned 输出目录逐件 create-only 写候选、fsync、完整回读，并再核原件与映射。它不写 checkout、不 Git、不 build。五候选完整字节已经由本代理文本工具物化在 materialized_v1，均可只读；无需为了重复同一文本构造额外启动 H。原基线不变。

Git 可只发表五个 Python 核／fixtures、应用器、两份 patch 和 map／协议／来源／资格计划／清单；materialized_v1 五个完整旧文件候选可保留为本地复建证据，避免复制旧大源码。每组实际新增文本行数严格小于 500，见 PUBLISH_GROUPS.json；真正 Git numstat 仍由 Root 在发表时确认。
