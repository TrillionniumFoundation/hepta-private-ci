# Route A 实际 scalar → Group 条件比较：源码候选合同
状态：静态候选，未 AST/import/编译/测试/H/ref；ROOT 负责应用和唯一正常工程验证。
基线 fb486b6ae05b0fca18f63914ab0960d9a5977bbf，已实际应用 Route A 五源。
新增 intelligence/route_a_group.rs、route_a_group_tests.rs；lib/Cargo 仅接模块与已有本地 infer-core 依赖。
Route A 五源、Group 原核、冻结九训练源与已排队工程事件均原字不变。
本实现解决“只传 trace.value 不影响排序”的具体断点：实际 scalar → 内部候选 → 原 Group decision → 原 future-cost preflight。

## 1. 实际入口与职责
assess_route_a_group_v1 消费 owned RouteACellInputV1/RouteACellAttemptV1 槽，返回保留所有槽和 supplied 声明的报告。
它不重算 head、不调用 control、不修改 journal、Cell checkpoint、已提交选择或其它 effect。
输出是下一 continuation 的条件建议；原 Group 与新报告/建议均 DENY_ALL，不是 owner 提交许可。
本文件是可调用的数值 consumer，尚未改 canonical Agentd 默认调度。真实 host 仍需显式调用并处理返回。
冻结 query 的完整角色表在对应 head 调用前固定；其中包含原 CellDefinition 与每个预期 scalar-head 身份。
query 构造本身不认证冻结时刻、producer、调用权限或 head 对某个价值目标的训练事实。

## 2. 同一输入与完整候选
首版仅 Agent scope；1..128 槽，slot0 是真实 baseline，候选/Cell ID 唯一，head 非零，generation/encoder 相同。
每槽来自已有私有 Route A 结果；核原 definition、bundle、scope、frontier、operation、semantic request、request/runtime tuple 和原 model output。
同时比较完整 stem 原字/声明、F32 state、原 observation、mask、时间/期限及完整 recurrent feature vector；并非只核 digest。
完整 mask 必须覆盖 query 全角色且各槽同值；已有 allowed=false 保留原槽/候选，不把未知边界解释为不合法。
当前同 frame 限制可能拒绝状态不同的候选；这不证明不同 Cell 状态等价，也不自行实施 Bellman 状态提升。
真实 native receipt 由既有 verifier 核 request/status；再核 drive/prediction、latency/memory、queue 关系和真实转换后的 output digest。
每槽须有原成功 Cell result、原成功 scalar 与原成功 native；replay 无 scalar、任一 scalar abstain/错误、native unknown 或 Cell 错误均 Hold。
原恢复可能成功而保留早先 native Err；该情形首版仍 Hold，不能把历史 Err 改成成功或重派。
报告保留 original Cell/scalar/native Result、partial work、scalar_elapsed；query 借用方仍持 query 本身。

## 3. 数值、目标与 supplied 声明
单位固定1，Q24 中心和非负半径精确乘256成为 Q32；用 i128 加减/乘法后 checked i64，不能夹值或溢出后接受。
profile contract 必须事前声明同 objective/g、共同 law/创新坐标、终止/STOP、费用、query 历史、候选含义和 root 净值 J_i。
本核心只核声明身份/完整数值/域及算术；非空 coverage_document 不是对误差界真实性的证明，也不是任意 public 授权。
bounds=None 或 costs=None 明确 HoldUnknown；调用者没有真实覆盖/完整费用事实时必须保持 None。
HeadUncertainty 仅复用实际 uncertainty 数值作显式声明半径；该字段非负本身不证明同时覆盖。真实 head 尚未校准不能据此宣称收益。
ExplicitQ24 同样需要共同事实来源；所有半径覆盖须在同一事件上对完整合法候选同时成立。
coverage 还须适用于实际比较 now 的共同历史/state/已发生费用，而非仅原 observed-time 值；时间窗和全文说明绑定进结果。
当前 owner/frontier 仍有效、覆盖声明真实、候选共同可行是 host 的额外义务，不由本数学容器认证。

## 4. 费用和实际时钟
每槽 charged 是所声明口径内完整且互不重叠的过去费用；至少不小于原 model_latency+queue，溢出/超 ceiling 拒绝。
该下限检查不证明费用完整，特别不把 scalar_elapsed、CPU、RSS、durable I/O 或 unknown 执行费用补零。
scope_document 明确费用口径，实际 scalar/native 原费用仍保在报告；这些 supplied 数字不冒称当前自动 durable settlement。
原 subject.resource_ceiling 减全部 charged 得剩余预算；所有合法 nonbaseline future quote 须为正且不超此剩余量。
另核 now 单调且早于原 deadline；future quote 也须不超 deadline−now。该必要门不证明未来执行时 deadline 仍可满足。
baseline quote=0 是本接口的“不发起下一项”的约定，不是 baseline 已经没有历史成本；已有 masked-out 槽的 quote 固定0。
实际执行仍需原 owner 的当时 admission/reservation/metering，不能把此时的 quote 当永久可执行许可。

## 5. 真正改变 Group 排序的映射
令原中心/半径给 [L_i,U_i]；baseline 内部候选为 current=U_0、continuation=U_0。
其余完整候选为 current=U_0、continuation=L_i；cost_q32=risk_q32=0。
这两个0表示 J 已含该版本规定的风险/随机费用，不作第二次外减，绝不表示真实资源零消耗。
只调用原 decide_bound_group_continuation_v1；有正预算时最高 L_i 严格大于 U_0 才能选择非 baseline，否则选择 baseline。
随后调用原 preflight_bound_group_future_cost_v1，实际选中候选的真实 quote 与 Group 结果再次一致核对。
输出 gap_upper=max_legal U_i−L_selected，经 checked u64；只有实际同时覆盖/共同目标及可行域假设成立，才是该有限候选集 regret 上界。
trace 保存原 scalar value/uncertainty/action/evidence 和 supplied cost；它们与内部 candidate 数值分开保留，可完整解释选择。
不把有限候选的条件 regret 说成固定 decoder 外的最优性、全策略最优、训练收敛或自然语义改善。

## 6. 必要真实 journal 回归（未运行）
两叶共266行，使用原 FileAnchorWitnessStore/CellOwnerJournalV1、真实 Route A 进入/准入/scalar/native/decide/commit，不手造 RouteA 私有结果。完整 query 在各原 head/control 调用前冻结。
第一叶三槽实际 head bias 为 0,3/4,1/4，半径1/32,1/16,1/16，内部 Group 必选 a；新完整 fixture 换两非基准实际 bias 后必选 b。
其手算 gain=21/32，gap=1/8；保持原候选只交换 trace.value 则旧 Group 仍选原 ID，但 trace digest 变化。
调用前后逐原字比较已完成 journal；新增 consumer 不回写旧 commit，control 仍恰3次。
第二叶扩大实际 uncertainty 到1和1/2，Group 返回 baseline；缺 bound/成本、过期覆盖和 deadline 不够的 quote 均明确 Hold。
真实 journal drop/reopen 后 replay 无 scalar，仍 Hold 且不派发；第三槽 native Indeterminate 保 pending 与原 Err，重开后旧入口拒绝重复派发。
fixture 的常数-return 真值和半径是解析构造，费用仅原 reported latency+queue 的明确测试口径；不是自然 critic 误差证据或完整物理成本观测。
尚无编译或测试结果；后续正常工程门须覆盖这两叶和原 whole intelligence 范围，不能借 Route A whole-Neuron 门当覆盖。
