# 固定 G：独立 critic 到控制/采用接口的只读定位

## 版本与结论

- 审计 source：`615a755b6e1764e6462b50c30fb3b2a5f6dc72c2`（G），tree `c9fdf04a57f782e4e0c176fcffd20f6ad2d719d4`。
- 继承 F：`2fe0a484856dfb70c5bd750607aeb7150ed88b49`。此次没有重新进行 F 算法/来源实现审查，只读取接口字段用于连接性判断。
- 没有修改源码、部署、运行 Rust、科学训练或采样。
- 根代理最终优先级：先闭合完整 Dataset 的 keyed cohort source resolver，再做真实 heldout 预测比较；暂不增加 selection 包装。

## 现成接口及其严格范围

以下路径均相对于该固定 Git 树。

| 接点 | 精确源码位置 | 能做什么／当前缺口 |
|---|---|---|
| 原 Cell 行为选择 | `codex-rs/hepta-neuron/src/cell.rs:171`，尤其 196–242 | 将真实 model 的 drive/prediction 送入 sparse tick，以 activation、mask、校准、费用和 deadline 选择；没有读取独立 CellHead critic。 |
| 纯数值 CellHead route | `codex-rs/hepta-intelligence/src/cell_circuit_route.rs:70,138,188,236` | 真执行 head 并选择 branch，但 router/children 必须同 generation、encoder、width。全树调用定位只发现本模块和测试，没有 Agentd 生产调用。不能删掉同 generation 检查以拼接 critic 8 / behavior 1。 |
| CellUpdate 提案 | `codex-rs/hepta-neuron/src/cell_update.rs:22,38,61,68` | 只生成不可变候选，不采用 live weights；要求真实同 scope owner、definition、base bundle、from_generation、source frontier、训练 mask 和预算。全树 propose 调用只有测试。独立 critic generation 7→8 不能冒充 behavior Cell generation 1 的更新；真实 peak working bytes 仍不能用未知值填零。 |
| 已评估在线 ranker | `codex-rs/hepta-agentd/src/cognitive_ranker.rs:201,243,280`；`config.rs:308` | 精确加载 Policy + TabularPayload，并绑定 body generation。F 发布 Parameters CellHead，格式与身份不同，不能修改此 loader 的 Policy/Tabular 要求来接入。 |
| 参数 artifact 的独立选定加载 | `codex-rs/hepta-learning-artifacts/src/selection.rs:260,352,389` | 独立 selector 密钥、原 CURRENT、完整 manifest 绑定；opaque selection 可用于精确文件加载。`record_verified_selection` 的前态必须是 OperatorAccepted。该 CAS 不能仅凭此源码称为磁盘持久化。当前 F 没有真实 evaluation/shadow/canary/operator-accepted 链，不能补造前态。 |
| 每次使用的 registry 验证 | `codex-rs/hepta-learning-artifacts/src/pinned.rs:230,241,258` | 校验单调真实前缀、exact manifest 与 eligibility；失败关闭缓存。没有全局跨 owner 原子锁，也不替代 Memory/Ledger/Cell 当前来源检查。 |
| 性能选择与回滚 | `codex-rs/hepta-intelligence-eval/src/self_evolution_selection.rs:225,372,424` | 真实 longitudinal evaluation、dataset membership、分离 Generator/Evaluator/Observer/Selector；opaque token 的 current revalidation 在 134 / 185。回滚恢复 predecessor bytes 并推进新 generation，不恢复旧 runtime generation；仍无 effect 权力。 |
| 参数 bundle CAS 与回滚 | `codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle.rs:187`；`cell_parameter_bundle_owner.rs:24,78,168` | 保存三组件引用、lineage 和新 generation rollback successor；owner 当前是内存 Vec/BTreeMap CAS 状态，不是部署或 activation owner，不能称完整磁盘采用链。 |
| 现行 canonical scorer 消费入口 | `codex-rs/hepta-intuition/src/qualified.rs:25,49`；`production.rs:158,297,314,421,485`；`codex-rs/hepta-agentd/src/intuition_policy.rs:450,538,860`；`intuition_policy_serving.rs:76` | 已有 LearnedScorerContract、实际候选 utilities 与 ScoringCommitmentV2 的原签署验证和 Decision commit。尚缺 current-loaded critic 输出到该合同的明确映射；必须保留 action ID/单位、critic identity、原 candidate completeness、独立 calibration/OOD 与 assignment。旧 auxiliary rows 不是已学得的 confidence/OOD。 |
| FinalUse 实际边界 | `codex-rs/hepta-contracts/src/final_use.rs:54,830,860`；`final_use_claim.rs:8,23,60` | 完整 subject/destination/request/scope/payload 绑定、原 authority nonce 消耗、持久等待后实际 clock 再核。selection、Replay 或数值输出不能代替 signed grant。 |
| 真实 provider 效果入口 | `codex-rs/hepta-infer-worker-host/src/native_app_server.rs:183,1136` | TurnStartAuthorizer 与 exact app-server request binding；不是 CellHead 参数采用接口。既有 neuron feature bridge 明示不是 signed FinalUse authorizer。 |
| Cell split 编排 | `codex-rs/hepta-agentd/src/cell_split_owner.rs:217,277,550` | 独立 selection/FinalUse、真实 owner readback、supervisor fence 和 CNS CAS 的接口存在；全 codex-rs 仅测试 MockOwners 实现此 port，不能将其称生产切换已接入。 |

## 不实施 selection 壳的原因

F 只证明 Parameters artifact 已由原 owner 发布、从实际文件冷加载并在每次使用前复核训练来源与 registry。它没有产生独立未来评价、shadow、canary 或 OperatorAccepted 前态。串联 `record_verified_selection` 和 `load_selected_candidate` 若只能靠 fixture 人工推进前态，不能闭合真实采用链。未来接线必须保存 CAS 后已成功的 receipt，即使随后的文件 I/O 失败；独立 selection 签名仍不能替代 F 三 owner 当前来源。

现有 `CellCircuitRoutePolicyV1` 是另一数值 ABI，当前 `CellHead` critic 的 selected-action terminal mean 也不是 gated drive/prediction。独立 critic 的 generation 与 behavior Cell generation 必须分别保留。

## 后续 heldout 数值比较的可实现范围

可复用 E 的真实来源 freezer 和 F 的实际 payload evaluate，对固定 candidate 8 与 exact contract-pinned prior 7，在同一真实历史 Q24 feature 上计算所选 action 的预测误差。保留原 Q32 terminal label；Q24 prediction 乘 256 后可用 checked i128 计算 exact squared error。不得将 Pending/Censored/None 标签当零，也不得改写原成本、propensity、时间域或纠正关系。

训练与评价必须拒绝同 Decision 稳定身份以及同 episode 的重复包装；dataset digest 变化或同 Decision 的 Outcome correction 不能把训练样本变成新的 heldout 样本。所有来源在数值操作前后重读，失败保留已完成数值与实际支出，结果本身不授权采用。

`ProductEvaluationRunnerV1` 当前 `ProductMetricSourceV1` 仅有 IPS/SNIPS/DoublyRobust（`product_runner.rs:55–59`），不是预测 MSE。该 runner 的 consume-before-release 在 409–431；不能把 squared error 冒充 policy value，也不能由一个预测误差结果构造 EligibleForIndependentSelection。接入真实最终 holdout owner 时，consume 后的错误必须保留原 receipt；此记录没有声称已实现该接线。

## 已确认更前置的数据 blocker 与下一步

现有 D `observe_cell_decision_replay_v1`（`codex-rs/hepta-agentd/src/cell_decision_replay.rs:118–163`）硬要求 `bindings.len()==1`，并由原通用 verifier 检查完整 dataset 中的所有 Decision。E/F 沿用一个真实 Decision 的 private frozen row。Theory 的并行源码定位进一步确认：同一 Ledger owner 的普通 same-objective freeze 会包含全部 active episodes，plan 没有任意单例子集选择器。

因此不能从新的多 Decision snapshot 裁切、克隆或重签成 caller 构造的 singleton receipt。旧合法 singleton snapshot 在原来源仍 active 时可继续读；另一个真实独立 owner 的合法 singleton 也需要其明确身份、scope 和 trust，不能冒用原 owner。

根代理裁定先实现：在原完整真实 Dataset receipt 上逐 Decision 解析各自 Memory policy / Cell history query，保持完整覆盖、原签名和当前来源；不改 numeric solver、选择、activation 或已冻结科学结果。完成该 keyed cohort resolver 后，再设计真实 heldout comparator 和现行 scorer 接线。
