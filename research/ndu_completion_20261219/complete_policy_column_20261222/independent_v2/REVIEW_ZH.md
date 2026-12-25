# 完整策略列 candidate_v2 独立审阅
## 结论
已完整读取 16 个可发表文件及 5 个 materialized Rust 全文，共 21 件、148825 B；首末内容、版本、SHA 相同。没有执行 Python/Rust、import、AST、fixtures、H、LP、模型、decoder、exp/log 或 Git，也未读取工具控制载荷。
发现确定的完整策略准入阻断 F1：当前逐路径 trace 检查没有约束同完整可见历史上的行动一致性，也没有将 action_index/action_id 对应到独立冻结的 owner 模型行动目录。对于本轮“完整合法策略列”目标，不能仅把它写成外部 producer 前提后称准入已闭合。
Root 已要求保留 v2，并以 create-only v3 修复；本报告保留原反例。v3 及后继有界 fixture 入口尚未包含在本报告中。
除此，所审物理质量折叠、逐路径预算、区间投影、类型检查和 32 个纸面案例未发现另一个确定数值错误。两个新增 Rust capability 门均只返回 Unsupported；这一事实不构成真实 producer 已完成。

## 来源与补丁
固定 SOURCE_MANIFEST.json：3900 B，58e4941f8503aafc6a2bde07dea5fcf93d85d8b1169815ddf1a2b78b02d0e5fd。完整独立首末清单见 READ_IDENTITIES.json。
main 基线为 c85ff8b89a7111f5deb37e0c42434ab78dac2026；research 基线为 3d05c133417907cb23a60fc664524e5ab827b0d5。
本次未重新获取 Git 原件。由完整 materialized 文本按 PATCH_MAP 逆构五个父文件，所得大小/SHA 与声明原身份逐一相同；再正向应用 MAP 及两份 unified patch，五候选全文精确相同。此为纯字节重构，不是编译。
两 patch 合计 5 hunks、44 新增行、0 删除行；仅新增两个 enum/只读方法和三个 re-export。四个发表分组实际换行数 387、440、496、366，均小于 500；真实 Git numstat 由 Root 另核。

## F1：非预见性与模型行动绑定
policy_column_trace.verify_path 逐叶核 before/version/action/cost/observation/after，并把观察 successor 与该叶下一 node 相连；export_column 没有跨叶信息集表。
可静态构造一棵单 context、horizon=2、modeled budget=3 的合法字段树：root 选择 Refine，两个正质量 atom 都到 state s1，观察记录给相同已揭示值；两个 atom 的隐藏 NET reward 分别为 0 与 1 个 Q32 原整数单位。
第一 child 在 s1 直接 Emit，第二 child 在同 s1 再 Refine 后 Emit。两条 trace 在 root 之后有相同的可见观察、版本、剩余 budget/horizon，却选择不同动作。分别补全真实形状的终态字段、互异 session/receipt、合法成本和源 ID 即可满足现有逐路径条件。
第二叶 terminal_return_q32 取 −1，第一叶取 0，所有 NET return 均为 0，叶 moment 均可取精确 1；因此配对奖励绑定、数值证据类型、质量及费用核不会自动排除此树。节点保持互异，state_id/index 双射仍满足，且树无共享 child/环。
若隐藏 atom/reward 不属于允许观察，这棵树不能由同一已声明信息上的策略实现。session/context/node/atom 字符串不是对揭示时机或允许信息的证明；不能仅凭不同字符串将同一信息集拆开。
另一个同一准入缺口是 action_index 只和 policy node 比较，action_id 则只和 law 比较；两者没有与原 frozen model 的 state-local refinement 列表/参数相接。错误 action_id 的 law 可以保持内部一致，却不代表该实际 index 对应的行动。
本报告未运行上述反例。反例依据所审函数的明确检查集合与字段构造，不声称实际模型已产生这种数据。
最小修复应在独立冻结的观察投影下，以可见初始输入和完整先前已揭示事件/已选动作组成信息键；同键行动必须相同。禁止隐藏 atom/world/state/session/node 标签或未来值自动进入键；同可见输入也不能仅因 context ID 不同而被分开。
还须冻结 model 身份及 state-local index→稳定 action_id/描述的映射，禁止同 action_id 对应不同描述；Emit 同样纳入一致性。缺观察投影或目录应明确 Unsupported。新增 hidden-pair 拒绝和 genuinely observed-pair 接受应成对，不能把旧 32 例记成新版覆盖。
结构检查只能证明相对于固定观察投影的 adaptedness；投影是否在真实决策前揭示、模型/decoder/verifier 的真实性仍需外部来源认证。v3 不能靠把未来隐藏值改名为 observation 字符串绕过这个前提。

## 支持、质量、配对和成本
law 为每个 state/action 保留 estimate digest、正 count/sample_count 与完整样本来源；全局 sample/evidence ID 不重复。每个 chosen action 的全部正质量 atom 必须恰有一个 child，count 精确求和到 sample_count。
DFS 携带同一 atom 的 successor、NET reward 和 count/sample_count，未将奖励与后继分开边缘化。后继 state 与 atom 相等；叶 return 先作严格整数检查，再等于路径 NET reward 加 terminal reward，bool 不冒整数。
context 质量为正 count/total；每 context 的叶质量精确等于其权重，全部权重与 root mass 等于 1。循环、共享 child、重复 context tree、不可达额外节点拒绝；接口是 history tree，不是一般 DAG。
路径物理 MAC 为 initial_MAC 加全部 observed_MAC；期望使用同一 context×joint-count 质量，未使用 utility tilt。modeled_units、horizon 和每路径 physical budget 独立核验。
小概率路径成本超过 budget 也拒绝，不可用均值掩盖。原 modeled units 不能因此称为 measured MAC，外部 receipt 的真实性也未因字段相等被认证。

## 完整轨迹与 Unsupported 范围
每叶核 Sealed、config/snapshot/evidence 的 session/version/task/validator、模态 mask 完成、decoder/output 绑定；不同叶不得复用 session 或 decoder receipt。
trace 从 version 0 开始，每 begin 加一并扣 modeled cost，Refine 再扣 horizon，Emit 必须最后，after 逐步连接至最终 snapshot。decision.value_bits 只核有限位值，不用于 root moment。
JointEntropicEstimateV1 的 numerical_error_bound=None 返回 UnboundedF64Point；即使 Some 也返回缺完整策略证据。GenerationExecutionSessionV1 未 Sealed/无 completion 返回 DecoderNotCompleted，Sealed 仍返回缺完整策略律/物理 MAC/root moment。
两个方法没有 Ok 路径，不改变 owner 相位、费用或 authority。正向 Python 接口的输出 numeric_scope 只条件于外部冻结叶证据；本候选没有真实完整 producer。

## 区间、exact128 与位界
对非负物理质量 p_j，L_j≤M_j≤U_j 直接给 Σp_jL_j≤Σp_jM_j≤Σp_jU_j。源码精确求和后，仅在 root 最后一次向外投影到 2^−160 网格；原叶 evidence 和未投影上下界完整保存。
不要求叶误差独立；但需要外部叶证据确实包围目标 factor，本模块未重做该数值验证。
saved_interval160 即使零宽，也拒绝旧 exact solver。export_for_exact_solver 重新准入原 policy/law 字节，核至多八列共同 scope/context/law/path budget，再要求 moment/cost 分子分母均≤128 bits；没有静默降低精度，也未调用 LP。
输入≤2048 bits；成功 Fraction 返回≤4096 bits。构造/加/乘先登记 attempted，超位后 returned 不增。4096-bit 已检查操作数的乘积中间数≤8192 bits、加法中间和≤8193 bits；最终乘 2^160 的投影也在此更大上界内。
这些是返回值/已声明整数工作界，不是全部 Python 指令、JSON、SHA、比较或真实 CPU 计数。超帽是 incomplete，不是物理不可行。

## 数量上界和失败记录范围
设 N 个节点、C 个 context、L 个叶。disjoint tree 有 N−C 条边；两次初始化、每 context 两次、每边两次、每 interval 叶最多十一次和末次 budget 一次，得到 3+2N+11L≤61443。
exact 叶少一次构造；旧 solver 转换另有 2 Fraction/列。八列全部重新准入的成功路径上界 8×(61443+2)=491560；不等于一次 Work 的 250000 cap，也不是实测。
export 的局部 Work 仅随成功返回保存。失败后的完整局部计数没有作为结果返回；当前 fixture 只保存预计错误码，派生超帽例在局部断言 attempted/returned/maxbits。不得把其输出称为所有失败 API 的完整费用账本。
未知异常、assert 失败和非指定 ColumnError 不能吞成负例通过。直接调用 fixtures.run 的外层仍须拒绝 −O；原 __main__ 已有该门。有界入口的实际 deadline/IO/失败收尾待另审。

## 32 个纸面 oracle
三正例取 NET return=0、eta=5，故 factor=exp(0)=1；没有新增 exp/log。叶质量 3/8、1/8、1/2，路径成本 7、9、6，因此 root moment=1、期望 MAC=27/4、最大路径 MAC=9。
区间正例每叶均为 [(2^160−1)/2^160,(2^160+1)/2^160]，质量和为 1，root 端点不变且全部原叶保留。exact adapter 只产生 (policy_id,1,27/4)。
29 个负例首错已逐项对照：遗漏支持→incomplete_joint_support；配对→paired_reward_successor_binding；奖励→moment_return_binding；budget8→path_budget_violation；tilted cost→tilted_or_modeled_cost_not_physical。
pending/decoderFalse/outputMismatch 分别为 decoder_not_completed/incomplete_decoder_bundle/decoder_output_binding；缺 trace/错 before/错 index/bool version 分别为 complete_owner_trace_required/trace_before_binding/refine_action_binding/invalid_integer。
F64 moment 与 conditional CE 均为 unsupported_action_q_conditional_ce_or_f64_moment；interval 和零宽 interval 进入 solver 均为 interval_requires_new_solver_contract；错 scale/反向 interval 为 interval_scale/nonpositive_or_inverted_moment。
错 context 权重/初观察/target/重复 receipt/额外 node 分别为 root_physical_mass/initial_observation_binding/law_scope_mismatch/reused_completion_record/unreachable_or_extra_policy_nodes；Infinity JSON 为 f64_or_nonfinite_json_not_numeric_evidence。
三个 legacy schema 分别为 unsupported_owner_missing_complete_policy_law_physical_cost_root_moment、unsupported_action_q_not_complete_policy_moment、unsupported_mean_conditional_ce；错 SHA 为 source_sha_mismatch。
最后一例 a=2^2047 为 2048 bits，平方 2^4094 为 4095 bits，第三乘法产生 2^6141、6142 bits 后拒绝；应 derived_fraction_bit_incomplete、attempted=3、returned=2、maximum_returned_or_rejected_bits=6142。被拒结果不能称成功返回。
这些全是纸面控制流/代数核对，不是 32 项实际通过；没有覆盖 F1 的跨分支非预见性，不能复用为 v3 新资格已通过。
