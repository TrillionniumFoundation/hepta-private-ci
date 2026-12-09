# B2 补充：完整性投影、分布与 draw 的确定顺序

本补充对应冻结的 B2_POST_NEURAL_PRODUCER_DESIGN.zh-CN.md v1（SHA-256 e4fd98be00e0d30c9ab1a410577da6dc26b74f2b0b74b432d733ffbd7addb36d）。它细化该稿第 5 节步骤 4–6，不修改原稿、B1a v1 或产品代码。状态：设计，0 次原生行为执行。

## 不能发生的回填

“draw 后形成完整 Q，再准备认证证据”只能指为已经固定的值取得独立签名，不能解释为 Q 已冻结后再改 completeness 的结构值。否则 capture、Intuition、Eval 将消费不同的 Q。

CandidateSetCompletenessBindingV1 的 receipt、generator、grammar、hard_filter、truncation、完整 candidate-set digest、order digest、count、omitted bound 都必须在完整 Q 冻结前确定。其完整集合 digest 包含实际 utility、confidence、OOD、assignment probability，不能继续指向旧数值投影。

## ec884 已提供的分离条件

hepta-intuition/src/qualified.rs:142 的 canonical_completeness_evidence_payload_v1 绑定完整数值投影、顺序、policy/generation/sequence 和完整性元数据，不包含实际 draw。production.rs:330 的 assignment distribution digest 也只绑定身份与概率质量，不包含 draw。

production.rs:419 的 runtime commitment payload 则包含完整 request digest 和 assignment commitment；完整 request 的 CounterBased 字段包含实际 draw。因此 runtime Observer 认证应在实际 draw 已由原 owner 提供且 Q 已固定后进行。

## 严格顺序

| 顺序 | 固定的值或 owner 操作 | 后续限制 |
|---|---|---|
| A | 前置候选身份已冻结；真实 Neural 后原 scorer 产生 scores | 不改变原 ID、legal、veto、前置 support |
| B | 原 assignment owner 生成并封闭完整概率质量 | scorer/distribution builder 此后不再运行或修改数值 |
| C | 原 Generator 针对新完整数值投影确定完整性结构值，并提供 completeness 证据 | payload 不依赖 draw；此后不回填或改写 completeness |
| D | 原 RNG owner 在该固定分布、stream/counter 上取得一次实际 draw | 不因 draw 不利而换 counter、重抽或重建分布 |
| E | host 用固定身份、scores、概率、完整性、配置及实际 draw 构造唯一完整 Q | Q 无公共修改入口；各下游消费同一值 |
| F | 原 Observer 认证对应完整 runtime payload；Evaluator qualification 匹配实际 profile 和有效期 | 签名认证固定值，不修改 Q，不套用旧 runtime payload |
| G | 原 capture owner/fresh reservation 先于 Intuition 选择记录该 Q | historical capture/reservation 不授权本次 suffix |
| H | 实际 Intuition/policy preparation 产生结果后，原 Generator 为正确 Decision 签名域出 evidence | 不提前猜造 Decision；reserved V3 与普通 V2 的签名域独立 |

如果完整性签名因为实现安排延后到 E 后才取得，其全部 payload 结构值仍须在 C 已固定；只允许签名取得时间延后，不允许修改 Q。最小实现宜在 C 一并取得证据，使接口明确。

原 profile qualification 只有在实际 profile 未变且仍有效时才可以复用。新增 readout 若改变 scorer artifact、schema、contract 或 profile，必须走原独立 qualification 流程，不能只换 digest 沿用旧资格。

## 接口与 gate 补充

FrozenAssignmentDistributionV1 只暴露封闭的分布和来源，不向上游暴露 draw。完整性结果只能认证该固定投影，不能返回一个修改后的候选列表。FrozenAssignedPolicyInputV1 的唯一构造点在 E，此时所有字段都已确定；后续没有可变模板在 callback 间传递。

待执行失败场景：新分布配旧 completeness；draw 后企图回填完整性；Generator 返回不同 candidate order/support；Observer 签旧 Q；capture、Eval、policy preparation 之间替换 Q。拒绝应发生在新的持久 Decision/动作准入前；已发生的 RNG owner 事实仍保留，不通过重抽掩盖。

源码使用固定 ec884 的 B2_INTERFACE_ORIGINALS 与原 B snapshot。本补充没有把 owner-supplied digest 当成已发生实际 owner 行为的证明。
