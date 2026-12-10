# B2：实际 Neural 信号进入 Intuition 分布的最小接线设计

**状态：固定 ec884 源码研究与接口设计，尚未实现或执行。** 本文不修改已冻结的 B 因果接线报告、增量 A V2 或 B1a v1。全部源码事实以 `ec8844c4a4e7ad89dd8b26ecf22407c174db07db` 为准；28 个精确函数／类型定位在 `B2_INTERFACE_SOURCE_MAP.json`。原有 34 份源码保持不变，新增 8 份研究原件单独保存在 `B2_INTERFACE_ORIGINALS`。

## 1. 需要接通的是完整数值路径

本次核读的 Owned-Neuron canonical path 先取得完整的 `intuition_request`，随后才准备真实 Neural 输出。正常非弃权输出没有被用来构造本次候选分数或 assignment 分布；它仍影响校验、trace、envelope 及弃权／准入边界。不能把“没有新数值接线”扩大为 Neural 完全无作用，也不能推及所有 Python cell 或已安装 policy 参数。详见原 B 报告及源码定位 `staged_preloaded`、`prepared_neural_source`、`semantic_early_bind`。

需要增加的依赖是：原 Neuron preparation 的实际数值 → 已登记 scorer 的数值输出 → 原 assignment owner 的完整概率分布 → 原 RNG owner 的一次 draw → 原 Intuition 判定。新增一个 signal digest，或把它加入 `support_digest`，均不足以证明该依赖。

当前 CounterBased 分支直接遍历 caller-supplied `assignment_probability`。在 eligible 集、概率向量与 draw 均相同时，单独改变 utility 不会改变该分支的选择；Deterministic 分支才按 utility／confidence 排序。因此随机模式必须同时实现 assignment owner 对新 scores 的真实消费。此结论来自 `calibrated_selection`，不是根据名字推测算法。

## 2. 三种候选 digest 必须严格区分

| 投影 | ec884 中实际编码的主要内容 | 新评分后能否保持不变 |
|---|---|---|
| canonical legal candidate set | set ID、state、generator、grammar、support floor、排序后的 candidate ID 与 support | 可以；前提是这些前置身份字段全部冻结 |
| Intuition candidate identity V2 | candidate ID、legal、hard_veto、support，保留顺序 | 可以；不能由 scorer 改身份或过滤结果 |
| calibrated candidate set V1／completeness 中的集合 digest | 上述候选字段，加 utility、confidence、OOD、assignment probability | 不可以；任何实际评分／分布变化都需要新的完整投影 |

源码定位分别是 `canonical_legal_identity`、`generator_identity`、`calibrated_full_projection`。这三个值属于不同编码域，不能因为都叫 candidate set 就互相替代或要求字节相等。

现有 `ScoringCommitmentV2` 的 scored-outputs digest 不含 assignment probabilities 或 RNG；assignment distribution digest 不含 scorer 的 utility／confidence／OOD，但含候选身份、各候选概率和显式 abstain mass。既有代码已经区分 scorer 和 assignment 的责任，新接口应继续这一分工，参见 `scorer_projection`、`assignment_projection`。

### 循环依赖判断

固定候选身份后，可以形成无环依赖：

1. Generator 提供前置身份集合 C；canonical legal set 和 NDU 输入绑定 C。
2. 实际 NDU 产生 U，原 Neuron preparation 产生 Z。
3. scorer 以 C、Z 和冻结的 scorer artifact 生成数值 S；若其契约还要消费 U 的数值，应从原阶段保留实际 NDU receipt，不能用 digest 代替数值或再次调用 NDU 重算。
4. assignment owner 以 C、S 和其冻结策略生成概率 P。
5. 构造完整 calibrated 投影 F(C,S,P)，由原 Generator 为该新投影出具 completeness 证据。

最后一步不是修改第一步的身份 digest。`qualified.rs` 的 `canonical_completeness_evidence_payload_v1` 绑定完整 calibrated 集合，所以旧 completeness 签名不能认证新 scores／probabilities；原 Generator 必须重新签认新投影，同时保留原身份集合的来源。该签认不会让 Generator 取得 scorer、Evaluator 或 RNG 的权限，原文件也明确区分这些语义，参见 `completeness_signing`。

**仍需新的 typed stage profile。** 上述无环性要求前置 `support_digest` 表示真正前置的来源身份，不能暗中等于后置 scorer 输出、完整请求 digest 或其新 completeness receipt。当前 digest 是不透明字节，仅从字段列表不能证明其来源无环。新 Derived profile 必须冻结前置身份投影、声明 support 的来源类型，并验证 legal 集合、Intuition 身份集合与实际 NDU 候选映射。若某种 Generator 必须在看见 Z 后才改变候选 ID、support、legal 或 hard_veto，就需要显式新一轮候选生成／NDU／Neural，不能事后改写本轮 prefix 的 digest。

## 3. 新接口分成三个 owner 边界

以下类型名是设计名称，不是已经存在的 API。第一版仅支持真正 enrolled 的 Owned-Neuron preparation；不能把 numerical compatibility checkpoint 或 caller 提供的 tensor 提升成同样的 source。

| 设计对象 | 谁能构造 | 内容与限制 |
|---|---|---|
| `PreparedNeuralFeatureFrameV1` | 保有真实 preparation 的 Agentd prefix owner | 原 input、实际 preview 数值、checkpoint、NDU predecessor、原 runtime binding、完整 snapshot 的只读视图；无公开 DTO 构造器 |
| `FrozenCandidateIdentityV1` | 原 Generator／host 验证边界 | 排序后的 ID、legal、hard_veto、前置 support，以及 canonical legal 投影；不含新 scores 或 probabilities |
| `FrozenScoringContextV1` | 已登记 policy/scorer owner | 模型 artifact、feature schema、scorer contract、policy generation、固定校准与 OOD 配置；不含完整 request 或 draw |
| `ScoringProposalV1` | scorer 回调 | 有界数值提案；host 按原候选顺序、实际 frame、已登记 artifact 校验并形成 scored commitment；提案本身不是权限 |
| `FrozenAssignmentDistributionV1` | 原 assignment owner 经 host 校验后 | 完整候选概率与 abstain mass、固定身份和 score provenance、RNG owner／stream／counter 承诺；私有字段，无修改入口 |
| `FrozenAssignedPolicyInputV1` | 原 RNG／host assignment 边界 | 原 owner 的实际 draw、不可再改的完整 calibrated request、对应 scoring／assignment commitments；只供下游认证、capture、Intuition、prediction 和 Eval 消费 |

针对现有软件 PRED 路径，最小 Derived profile 应进一步限制为 utility readout：保留原 PRED 的两个 candidate ID、support、calibrated confidence，并保留原 OOD 字段，只让真实 Neural 改变 utility，再由 assignment owner 改变概率。原 `SoftwarePredictionObservationV1` 已允许这种 utility 替换。若要同时改变 confidence／support 或候选身份，就不能沿用这个原始 PRED 来源契约；必须由相应 owner 提供新的合法来源或明确新 profile，参见下文第 7 节。

最小 scorer 回调在概念上类似：

```rust
// 设计草案，不是可编译补丁，也不授予模型或签名权限。
fn score(
    &mut self,
    original: &PreparedNeuralFeatureFrameV1,
    identities: &FrozenCandidateIdentityV1,
    context: &FrozenScoringContextV1,
) -> Result<ScoringProposalV1, CanonicalPortFailureV1>;
```

回调不能获得 `CalibratedDecisionRequestV1` 或 `AgentdIntuitionProductInvocationV1` 作为“模板”。前者的 CounterBased assignment 直接包含 draw，后者的 assignment commitment 也包含 draw，而且预装了旧的签名／expected head／Decision evidence，参见 `request_contains_draw`、`preloaded_product`。

分布生产接口与 RNG 接口也要分离。assignment 生产时只有固定 scores 和 RNG 身份／counter 承诺；host 验证并封闭完整分布后，才将该封闭对象交给原 RNG adapter。原 RNG adapter 返回真实 owner receipt；scorer 不会收到这个 receipt，也不会在 draw 返回后再次运行。

在本次核读的 policy／serving／runtime-commitment 路径中，draw 是 owner-supplied 字段，代码验证其 pin、stream、counter 和一致性。不能仅凭这些 digest 宣称已观察到实际 RNG 采样。实现时还必须定位并接入部署中的实际 RNG owner，验证一次取样、失败恢复和 counter 消耗协议；本研究没有声称整个仓库不存在其他 RNG 实现。

## 4. 为什么不能把 draw 给 scorer

令 Q32 的总质量 M = 2^32，真实均匀 draw U 取自整数区间 [0,M)。若完整质量向量 p 已固定，且 U 与 p 独立，则原累计区间算法给候选 i 的选择概率恰为 p_i/M：该候选占据的整数区间正好有 p_i 个值。

如果 scorer 或分布生产者先看见 U，可以令第一个候选的质量为 p_1 = U+1，另一个为 M-p_1。所有概率仍合法、质量总和仍为 M，但累计选择器永远选择第一个候选，因为 U < U+1。此时记录的 p_1/M 并不是给定该已产生分布后的真实选择概率；条件在分布上反而泄露了 U。

所以“概率和为 1”“draw 已签名”“scorer 使用正确 dtype”均不能替代信息流顺序。接口只暴露 owner／stream／counter 承诺；实际 draw 在分布封闭后取得一次。若公开 stream/counter 本身就能让 scorer预测同一个 draw，则还需要实际 RNG owner 的独立性／秘密状态边界；隐藏一个字段本身不能证明随机独立性。

配对实验可以由 harness 在 RNG 边界控制相同 draw。harness 不把 draw 传回 scorer，且两臂必须分别运行真实 Neuron preparation，不能直接塞两个手写信号数组冒充实际输出。

## 5. 一次调用的完整顺序

现有 canonical engine 在一个同步函数中执行七阶段，`prepare_intelligence_run` 内的状态包括 request、legal 集合、predecessor、已完成 trace 与各 stage output。不能调用完整函数两遍来模拟 prefix／resume，否则会重做实际 Neuron inference。需要把这些原状态保存在私有、不可 Clone、不可反序列化的 continuation 中，参见 `canonical_prefix`、`canonical_stage_contract`。

| 顺序 | 实际动作 | 该步之后仍不可做什么 |
|---|---|---|
| 1 | 原 RunStart／owner 当前性检查；冻结候选身份与配置；保留原总 deadline | 不得提前承诺未来 scores 或 draw |
| 2 | 原 bounded worker 执行 Objective → NDU → Neuron prepare → Prompt | 无 journal/witness 发布，无 Intuition selection，无动作 dispatch |
| 3 | 从真实 preparation 构造只读 frame；原 scorer 产生数值；原 assignment owner 生成完整分布 | 不可看到实际 draw；不可改候选身份／support |
| 4 | 校验并封闭分布、完整数值投影和 RNG owner/stream/counter | 后续不再调用 scorer 或允许分布变化 |
| 5 | 原 RNG owner 取得一次实际 draw；构造唯一冻结的完整 Q | 不能因不喜欢 draw 而换 counter、重算分布或重抽 |
| 6 | 原 Generator／Evaluator／Observer 提供认证实际 Q 所需的证据；把兼容的原始 PRED 来源绑定实际 Q，必要时由原 owner 另建来源 | 不能套用旧 Q 的完整性／runtime 证据；不能把 producer 当 signer |
| 7 | 原 capture owner 捕获实际 Q 与明确的 prefix 来源；原 LedgerWriter 写入新 reservation 并确认 witness | historical reservation 不能产生新的执行 continuation |
| 8 | 消费原 continuation，重新验证当前性／候选映射／原 deadline，继续 Intuition → Context → Evaluation | 不重算 Neuron，不重置总预算 |
| 9 | 原 Intuition host 对同一 Q 准备实际 Decision；从实际结果生成签名 payload，独立签名并走正式 reserved Decision commit | 不复用旧 Decision evidence；不把 append 当成 action admission |
| 10 | 原 Ready／Neuron journal+witness／Run／Context 边界继续工作，保留已提交回执 | 后续错误不得丢掉已确认 Decision 或 Neuron 来源 |

步骤 6 中 profile qualification 若仍与实际 profile 完全一致且仍在有效期内，可以沿用原合法证据；完整 calibrated projection 变化后，Generator completeness 和 runtime Observer evidence 则必须认证新 payload。实际角色分离由原 `IntuitionQualificationProofV3::verify_at` 执行：Generator、Evaluator、Observer 的签名和控制方独立性都继续检查，参见 `separate_evidence_roles`。

当前 `AgentdIntuitionPolicyHostV1::prepare_v3` 已提供实际 prepared Decision 和 signing payload 的读取；其 commit 仍重新验证 owner/pins/time 与原 writer。新路径可以复用这些责任边界，但 `commit_v3` 当前调用的是普通 V2 append，不会自动获得 reservation ancestry。需要明确接上 `append_reserved_decision_v3` 的新签名域；简单把 reservation digest 塞进 support 不能替代这一步，参见 `policy_prepare`、`policy_commit`、`reserved_decision`。

## 6. Capture／reservation 的版本边界

原 `predecision_input.rs` 明确只承诺捕获发生在该次 canonical runner 调用之前，且不为更早的 Decision 建立因果关系。原 `InputReservationContextV1` 只覆盖有界 structured policy input，`validate_structure` 还把 input profile 固定为 `hepta.agentd.durable-invocation-input.v1`。这不是覆盖所有七类输入、也不是证明此前没有物理计算的协议，参见 `capture_description`、`reservation_profile`。

新路径的 capture 发生在 Neural prefix 之后、Intuition 选择之前。因此应定义明确的 derived-policy input profile：它承认 prefix 已真实执行，绑定 prefix 状态、原准备输入／数值来源、冻结分布、实际 Q、原 RunStart 和预算，而不把 prefix 结果伪装为 ingress 时已存在的输入。新 profile 不能直接借用现有 V1 的固定 profile digest 或历史记录，需正式版本化的 capture／reservation admission。

最低可接受分期是：先完成私有数值接线与 prefix 状态机，作为尚未启用生产的 wiring candidate；然后完成新 profile、原 owner 捕获、fresh reservation 与 reserved Decision 的实际集成，才允许对外宣称该派生调用具备前瞻输入来源。缺少后一阶段时，只能说“数值接线测试”，不能说已建立完整因果学习轨迹。

## 7. 所有复制的旧输入都要替换为同一份新 Q

| 当前位置 | 现状与风险 | 新路径的实际 gate |
|---|---|---|
| `AgentdOwnerPortsV1.intuition_request` | 在 worker 前预装；Intuition 取出后直接判定 | 安装唯一冻结 Q，一次消费，任何评分或概率差异都能在实际 receipt 中观察 |
| `state.rs` 的 `intuition_request` 克隆 | 用于后续 authenticated policy 与观察 | 只能引用同一 Q；旧 Q 的 signature 必须在持久 Decision 前被拒绝 |
| `state.rs` 的 `semantic_prediction.bind_source` | 在 worker 前校验原 PRED 字段并计算 `raw_pred_utilities` | 移到实际 Q 固定后再绑定；兼容的原 PRED 可以保留，utility readout 的来源分类必须依实际 Q 计算 |
| `AgentdStagedEvaluationContextV1.intuition_request` | runner 在前置构建时克隆旧 Q；bounded Eval 调 `require_invocation` | 同一冻结 Q 是 Eval／bounded evidence 的唯一输入；旧 Q evidence 拒绝、新 Q 独立证据通过 |
| predecision capture／reservation | 当前描述的是旧的前置完整输入 | 新 capture profile 记录实际派生 Q，禁止复用旧 capture 充当来源 |

`AgentdStagedEvaluationContextV1` 中的 clone 与 `require_invocation` 是实际代码约束，不是可省略的元数据。对应 bounded readiness evidence 必须认证完整的新 Q；若相关 owner 不能提供该证据，新 Derived path 应明确拒绝对应运行目的。预装兼容路径可以保持其现有行为，但不能因此宣称已经支持全部 production 场景。源码定位为 `runner_clone`、`eval_request_clone`、`semantic_early_bind`。

**PRED 的校验范围需要单独说明。** `cell_semantic_binding.rs::require_policy_input` 校验 decision ID、恰好两个候选、非零来源，以及每个候选的 ID、support、calibrated confidence 与原 activations 相等；它并不要求 utility 或 assignment 与原 PRED 数值相同。`bind_source` 再计算 `raw_pred_utilities`，明确区分原 PRED utility 和后续采用的 head utility。因此只改 utility／assignment 时，同一个真实 PRED source 可以继续有效，不应为此重新跑模型；但必须针对新 Q 再算这个来源标记，不能沿用旧 Q 上的 `true`。若 ID／support／confidence 改了，原校验必须拒绝。这里的“同源”是如实保留原预测来源及实际读出关系，不是宣称原预测 owner 直接生成了新 utility。源码定位为 `prediction_field_contract`、`prediction_source_binding`、`actual_prediction_observation`。

## 8. Worker、预算、取消和未知结果

prefix continuation 要保留同一个原 owner-pool permit。当前 `spawn_owner_work` 把 permit 留在实际 blocking worker 中，即使外层 timeout 也不会提前释放；prefix 返回并在 host 做 capture/evidence 时，同一个 permit 应随 continuation 保留，resume 继续使用它。不能释放后再申请一个新 permit，也不能持有一个 permit 再嵌套申请同一池导致所有调用互等。

只计算一次整体 deadline。它不能超过原 RunStart admission、原 canonical 总预算和相关 owner/evidence 的有效期；prefix、scoring、assignment、capture、签名等待和 suffix 都消耗该预算。Intuition 新增生产成本也必须有明确计费位置，不能只给最终很短的 `decide_calibrated_v2` 计时而隐藏 scorer 工作。若真实证据服务需要更大预算，必须由配置／profile 正式表达，不能在 resume 时重新获得完整时间窗。

取消或超时会丢弃未消费 continuation，但不能取消已经实际发生的 journal/CAS 或为未知 RNG 结果生成第二个 draw。RNG 请求应绑定原 run、distribution、stream、counter 与 attempt 身份；如果 owner 回答未知，只能按该 owner 的原请求恢复协议核对，不能换 counter 或重抽。historical reservation／Decision 的 readback 同样不能重建 fresh continuation。

## 9. 必须执行的验证门槛

以下全部是**待实现／待执行**，没有已通过结果。

| Gate | 要观察的实际行为 | 防止的假闭合 |
|---|---|---|
| G1 身份保持 | prefix 前后 canonical legal digest、identity V2、排序、support、legal/veto 全保持；完整 calibrated digest 随数值变动 | 把不同 digest 互换或事后改 prefix |
| G2 真正数值依赖 | 两个独立真实 Neuron preparations 的不同信号使 scorer 输出、完整概率向量变化；harness 同 draw 时越过选择边界 | 只有 digest 或 utility 改变，CounterBased 行为不变 |
| G3 draw 信息流 | scorer／assignment 生产完成之前实际 RNG issuance 次数为 0；封闭后恰好一次；draw 变化不触发 scorer 重跑 | 按 draw 反向挑概率，伪 propensity |
| G4 签名与角色 | 旧完整性／runtime／Decision 签名不能认证新 Q；正确新签名仍通过原角色分离 | producer 自签或重用旧 payload |
| G5 Eval 同源 | 同一新 Q 的实际 bounded Eval 证据通过；旧 Q 或不同 snapshot 证据拒绝 | 只修改 Intuition ports，Eval 仍引用旧输入 |
| G6 prediction 同源 | utility／assignment 改变但原 PRED 字段不变时，保留同一真实来源并准确重算 `raw_pred_utilities`；ID／support／confidence 漂移拒绝 | 把新 utility 冒充原始 PRED，或无必要重跑预测模型 |
| G7 一次性续跑 | prefix+suffix 合计 Neuron 模型 prepare 一次；重复消费、跨 owner／snapshot、过期 continuation 均失败 | 用两次完整 runner 模拟 resume |
| G8 真实捕获顺序 | 新 profile 的 capture+witness、fresh reservation 先于 Intuition 选择；historical 结果不进入 suffix | 事后 capture 追认旧 Decision |
| G9 完整数值边界 | 候选数量、原顺序、signals 维度、Q32 总质量、非eligible 质量、溢出、NaN/量化转换有界拒绝 | 非法分布或悄悄饱和获得“成功” |
| G10 当前性与已提交错误 | owner/key/fence 在 prefix 与 resume 之间变化被拒；已确认 Decision／Neuron ack 在后续失败中保留 | 旧权限续期或错误路径丢失原事实 |
| G11 预算与池容量 | 原 deadline 不重置，取消中的真实 worker 仍占原 permit，后续无失控并发 | 用暂停／重开逃掉原资源上限 |

一个可审的 wiring fixture 是：同一冻结 readout profile 将两臂真实 Neural 输出映射到不同 utility，原 assignment fixture 产生 [1/4,3/4] 和 [3/4,1/4] 两个完整质量向量；harness 仅在 RNG 边界固定 draw=1/2。此时实际累计选择应分别落在第二、第一候选。两臂保持候选身份、初始 checkpoint、非 Neural 输入和 artifact 相同，并使用各自独立原 owner／ledger，避免把同一个 durable episode 执行两遍。

这类 fixture 只能证明 wiring 与协议边界。要证明策略收益，还需要固定 EVAL、held-out 任务、模型／参数版本、成本和延迟基线，以及冻结读出／零作用读出等对照。自适应细胞是否改善长期表现、是否形成有效学习闭环、是否具备 RSI，都需要更远一层的证据。

## 10. 可复核的实现分期

第一阶段在 `hepta-intelligence` 内提取原 canonical prefix／suffix 状态机，原完整入口组合调用这两段；保留现有数值与 trace 结果，添加一次性 continuation 及取消／deadline gate。第二阶段在独立 Agentd Derived profile 中接入真实只读 Neural frame、固定身份、scorer／assignment／RNG 边界和唯一新 Q，保留原模型与权威 owner，暂不宣称生产可用。

第三阶段完成 derived capture／reservation 的正式 profile 及原签名链路，再把 state、Eval、prediction 的所有旧克隆替换为同源 Q，并将实际 reserved Decision 绑定原 fresh reservation。第四阶段才运行完整关联／终态 Outcome／学习资格的联调与独立能力实验。

每一阶段保持独立源 manifest、native gate 和证据分类；以实际 diff 控制变更规模。B1a 的输入保留、B2 的真实因果数值能力、正式 Decision 来源和最终学习收益分别验收，不能用任一阶段的通过冒充其他阶段。
