# Next-decision producer 最小契约（设计，未应用）

## 1. 目标、基线与禁止的语义替换

固定 research230a / main476 / integration3377，完整 commit 与路径见同包调用链报告、读取账。已有 integration provider、SmolLM ordinary query、Circuit/Cell 通道不重写。

目标是把**一个已完成、原 owner 可读回的物理操作**变成下一次 utility owner 可消费的有类型输入。它不生成执行权限，不重新执行模型，不交换 canonical 的 utility-before-neural 顺序，不把当前 shadow 数学核改名为全生产聚合器。

最小实现应在 integration 的已有实际 owner callback / completion 路径上接入，并由已有 UtilityOwnerV1 返回给现有 evaluator。若要移到 research/main，需要独立评审前置移植；不能把 integration 的文件当这两者已经存在。

## 2. 一次物理读取能提供什么

### SmolLM

真实原始来源是 `SmolLmNeuralReadPortV1::execute_physical` 的原 request、原 raw_response，以及原 terminal settle。当前 Measurements 已保存同一 ready/request/reservation/response 和 execution_ns/input_tokens/observed_rss_bytes；scores 已由 response.action_ids 按 request.action_ids 对齐。

已有 `with_current_initial_read` 给原 owner 内的有界借用观察；已有 ordinary adapter 也调用同一 port。无需新建模型会话、重新推理、伪造 claim 或将 digest 解释成 quality。若新增观察出口，应从该实际路径直接构造私有字段，输出原请求对应的数值与身份。

### Cell

真实来源是 `AgentdCircuitCellOwnerV1::execute` 经原 CellStateOwner commit / readback 后返回的 `CircuitCellExecutionV1`，配合同次原 `CellStepInputV1` 和原 admission。

可直接保留的量：七个 CellExecutionCost 数值、原 scope / operation / objective / source frontier / NDU snapshot、semantic_request_digest、checkpoint 前后、模型 output 身份、表示值、实际一点 policy / masks。原 pending 的 host_queue_age=None 是未测，不是 0。

该段能够准确传递已完成观察。它仍不提供四模态 decoder bytes、目标评分、未发生 action/chance 结果或下一轮总费用。

## 3. 建议最小源码改动位置（尚未写产品补丁）

| 位置 | 最小改动 | 真实消费者 |
|---|---|---|
| worker-host smollm_neural_measurement.rs / smollm_neural_query.rs | 在现有原字检验与 settlement 后产生 bounded completed observation；保 request→scores 映射、原响应和实际成本。读取 clock 用原执行窗口，不能新建窗口 | 现有 selected-initial observation callback / ordinary adapter 注册的原 host consumer |
| 或 Agentd circuit_cell.rs / 原 Circuit task provider | 以同次已验证 decision、input、admission/completion 形成 completed observation；重放只读回原操作 | 原 host 的 next-decision utility reader，不直接给 Circuit 或模型新权限 |
| Agentd intelligence_ingress_authoritative.rs 的 UtilityOwnerV1 实现处 | 从该原 observer/ledger 读取一次完成记录，按当前 RunStart/objective/units/profile 明确投影为完整或不完整输入；完整才返回现有 ContributionSet | 原 evaluate_candidates_with_policy；原 canonical 顺序不变 |
| 相关实际 owner 测试 | 通过真实 owner commit / observation 路径，然后同一个 utility owner / evaluator；断言数值会改变对应资源判定 | 不只测试 getter 或重写公式的镜像测试 |

当前没有完整的原始质量/law输入，所以本包不提供填满 ContributionSet 的假实现。第一段可以实现为已观察成本/数值生产；若最终无法补齐本 profile 的全部所需 organ/axes，则返回明确 incomplete，不能强造可用组合。

## 4. 必须冻结的类型语义

以下名字是建议的新类型，不声称仓内已有同名 API：

- `CompletedObservationBinding`：原 owner/principal、原 run/operation、request 与 completion 身份、effective model tuple、profile、encoder/decoder身份、source frontier，以及原始 query/action/bytes 对应关系。身份 hash 用于比对；不能替代认证或实际数据。
- `ObservationWindow`：原 clock domain、实际开始/结束或明确 unknown、原 deadline、当前 comparison epoch。Cell 的 circuit_millis 和 cell_micros 不同 epoch；禁止相加或未注册换算。SmolLM 的 Instant deadline 也不等于持久 wall-clock时间戳。
- `ObservedCosts`：每项原单位与数量；费用结算类别区分已花、pending、未来 quote、未知。总费用 complete 只能来自原 budget/settlement owner。不可把 queue/readback 时间重算为原执行费用。
- `ObservedValues`：原 scores 或 drive/prediction 数值与含义；这些不是自动认证的 modality quality。缺原 target / quality profile 时保持未评分。
- `NextDecisionBinding`：当前 durable RunStart、objective/generation、候选集合、公共 history、goal与input/output modality角色。必须由原 host 将历史操作与下一决策明确关联。
- `CompositionReadiness`：`ObservedFragment` 与 `CompleteUtilityInput` 是不同状态。前者可供审计和成本核算，不能进入声称完整32floor的接口。

构造完成观察的入口应在已读真实原 owner 路径内部；外部可提供期待身份作比较，但不能通过手填 receipt/digest 构造“已验证完成”。不过现有许多 receipt 是公开普通数据，不能仅靠新增 wrapper 名字声称认证；必须保原 owner readback与当前性检查。

## 5. 最窄可直接实现的数据转换

直接可实现的是**明确单位下的已观察资源量投影**，并保留原整数以便复核。例如 registered profile 若声明秒单位，n 纳秒可用 checked i128 计算向外上界 ceil(n × 2^32 / 10^9)，再检查 i64 域；不能未声明单位把 ns 原整数塞入 Q32。byte/RSS、token 等各走其已注册单位，不能相互相加。

这类转换只说明数值映射正确：
- 不认证该测量覆盖整个操作；
- 不把它变成未来候选的条件期望成本；
- 不把缺失输入、pending charge、失败成本视为 0；
- 不把收到的一次 scores 向量当成完整 stochastic policy / chance law。

因此没有 owner/profile/clock/目标对应项时应返回精确缺项。生产 hook 即使先实现了这段，也只能宣布“实际观察已进入下一决策输入的已观察资源部分”，不能宣布 multimodal recursive NDU 已闭合。

## 6. 完整组合还需要的原始数据与入口

1. **encoder intake**：实际被消费各模态的原字/长度/格式与独立 input_available，预处理版本与实际截断；不能由模型 weights digest 推输入值。
2. **decoder dispatch/return**：实际 requested_output、同 operation 的 text/audio/image/video raw bytes 或可核原字对象引用、失败/未完成状态、codec规格及真实解码计量。当前 Q24 representation 不等价于四模态 payload。
3. **quality owner**：对这些原字及真实目标/参考计算的 Q 值、评分 profile / 单位 / 目标绑定；未知质量保持 unknown。model score、confidence、OOD 或 hash 都不是替代目标。
4. **law owner**：同一历史和模型下的全部合法 actions、STOP/failure、真实 integer/probability counts、后续 chance law 与完整可观察 history 原字；hidden innovation 不能偷变成 public feature。若只有一条观察轨迹，不得补出未发生叶。
5. **cost/clock owner**：同 comparison epoch 覆盖的 committed+pending前缀、剩余 budget、完整/unknown成本及未来报价窗口。历史 sunk cost 与每候选 future cost 分开，避免复制后多次扣除。
6. **objective/utility owner**：原32κ、current objective/generation、四模态质量坐标、utility/risk/resource/uncertainty axes与归一化；Rational32局部输入只在上述真实事实已存在时做精确检验。

只有这些真实资料齐全，才有资格构造完整 floor 输入。上述缺项不是修改 canonical 先后顺序能解决的。

## 7. 消费顺序

原 physical operation完成/或原 readback → 原 owner验证同次请求和完成 → 保存原数据及未知项 → 原 host 选定 next-decision epoch、objective与profile → utility_owner读取同一已完成记录与当前budget/quality/law → 完整时调用原 evaluator，否则明确 incomplete/Hold。

没有跨 await 原子性或重新授权推论；历史记录本身不授权下一操作。读取历史后仍须原 owner 的当前检查。生成新时钟、延长 deadline、替换 CURRENT 或自动装 child 均不在范围。

对失联/失败/未settled：原实际数值可作为历史失败观察保留，但不可升级为可用 numeric input 或零成本。读回原 operation，不重派。

## 8. 必须有的有意义回归（方案，未执行）

1. 真实原 port / Cell journal 成功完成，原 scores / representation、原成本逐字或逐整数进入 next-decision reader；单位转换输出符合独立有理算式。
2. 同 raw 数值但换 request / operation / model tuple / objective / candidate mapping：在 producer join 拒绝，原物理回执保留。
3. pending host queue / 未settled费用 / 未知clock：保 unknown，完整 utility input 不成立，不能默填0。
4. 原始费用在deadline之后返回或读回：保实际费用与原deadline，不把当前读取耗时替换历史耗时；原owner的既有late/abstain规则不变。
5. 缺四模态payload、reference或任何law分支：完整32floor接口拒绝；single observation仍可保存，不删失败/STOP。
6. 同一原operation重放：只消费一次结算记录或明确幂等引用，不重做encoder/decoder、不过度扣费。
7. 真实 producer 输出经 UtilityOwnerV1 到原 evaluate_candidates_with_policy，改变一个已测资源量会改变相应资源ceiling判定；不能只断言 getter 或digest变了。
8. 原 owner/DENY_ALL/current检查及原canonical阶段顺序保持；无默认自动安装。完整现有相关crate与上述新叶由后续固定source正常CI验证，当前不预填编译/测试通过。

## 9. 就绪判断

- 直接生产/保存已有观察量：可实现。
- 给既有 utility_owner 增加显式、可消费的 observed-resource输入：可实现，但必须以实际 host 的 caller/units/clock/RunStart映射为输入，且保 incomplete。
- 当前已读普通 SmolLM / Cell 接口直接形成四模态完整 law / 32κ输入：不可据现有字段声称成立。
- 本包是否包含可应用 Rust 补丁：否；这是明确源码入口和字段缺项的最小契约，不以未被调用的新类型冒称生产完成。
