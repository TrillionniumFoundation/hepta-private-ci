# 现有代码到 policy/critic bridge 的最小接口增量

状态：SOURCE ONLY。这里按已完整读取的真实代码定位复用点与缺项；没有改动旧源、导入 solver、重跑 Native 测试或宣称生产接线完成。SOURCE_BINDINGS.json 固定原件的字节与 SHA。[S6–S8]

## 1. 两条现有证据链先分清

严格 LP/24 字值资格来自当前训练域的四个冻结参考梯度；下一实际步骤仍是原五门端点评价。Native MP1 有限图与 FrozenContinuation/readback 是另一条已固定实例和接口链。它们可以共享下面的数学契约，但不能只因都叫 Hepta 就把训练 bias、MP1 state_id、条件律、成本单位和 reward contract 视为同一对象。

要把实际局部实验接到有限图，必须提供该实验的实际 forward 路径→状态/动作/条件联合律映射，以及训练输入根混合、全部部署参数和成本计量边界。若采用有限抽象图，抽象/真实差必须进入模型 bridge；不能省略后声称全可达真实网络已展开。连续状态/输出或巨大离散支持的覆盖与计算费用仍是实质工作。

## 2. 可复用对象与具体增量

| 已有真实对象 | 当前确切语义 | 最小新增契约/字段 |
|---|---|---|
| mp1_graph.validate_graph | 固定 MP1 profile、完整合法菜单、正 count 联合 atoms、rank、终端 0、可达闭合与结构工作门 | 对实际训练/部署过程的 comparison_domain、输入根及抽象/真实 law 绑定；不扩大原 MP1 验证的范围 |
| mp1_graph.state_id | 身份包含 policy kind/plan、objective/body-generation/reward-contract、budget 与 snapshot | 跨旧/新政策显式 comparison_state 映射，保留两个原 native_id，逐字段核可比较语义；不同 digest 不准靠删字段对齐 |
| action atoms | next_state_id、reward_raw、count；sample_count 为 count 总和 | 真实物理 cost/duration/failure/settlement 信息，实际政策抽样概率和原始计量依据；现 registered MAC profile 不能自动证明真实模型费用 |
| entropic_solver.backup | 包含计算完整 reward+next_value 联合律的 entropic CE | 同一 operator 可供固定政策 evaluator 复用；一般 driver 必须另固定 operator_id 与比较/误差契约，不能重解释 eta_bits_hex |
| entropic_solver.evaluate | fixed_values=None 算菜单 V*；有 fixed_values 仍逐菜单取 max，算 T*hatV | 新的固定实际政策求值模式：选实际动作/实际混合，不取菜单 max；明确 value_kind=baseline_policy_value 或 baseline_policy_backup |
| FrozenContinuation packet | 原件固定 word、continuation entries、图/目标/η身份及参考包含误差 | baseline_policy_id、critic_source_id、comparison_domain、terminal_error、旧政策 residual、D 包络；V* 只有在旧政策已证明达到 V* 时才能用作 Vπ |
| Native constructor/digest/state-id/readback | 外部 harness 检查对象构造与字值/身份互操作；根另持实际回执 | 独立保留 native_numeric_error、实际 selector、全图政策实现和真实 backend 状态；互操作不能自动填写这些界 |
| 实际共享政策快照 | 三 seed 局部参考方向/字值已知；尚非逐状态动作实现表 | 同一参数快照的每状态实际 action/mix、q+ counts/versions、callback/停止语义和全部未覆盖状态 |
| 新旧 evaluator 回代 | 现有最优/冻结回代不能给真实旧政策 residual | li/ui、各 τ 分项、D、非负 ℓ/L、b 或 b'、有效值域、未知项及公共置信事件身份 |
| 物理指标 | 现有五门固定训练域 root CE/quality/pixel/MAC/Armijo | 成本及必要指标各自的物理概率算子、旧值 critic/误差、预算类型/单位/初始与 paid-stop 开销 |
| 最优性差 | 原表的 argmax 验证只在其 graph/目标/菜单内有效 | 若宣称政策迭代最优：完整固定控制集合、实际政策实现、逐状态 true greedy gap δ、深度 H 及传播界 |

表中新增字段是待实现的协议，不是已返回的结果字段。不存在的值应显式 unknown；不能填 0，也不能修改旧结果中 false/None 的原始含义。

## 3. T*hatV 与 TπhatV 的具体区别

entropic_solver.py 的 evaluate 在每个状态遍历全部 index["nodes"][sid]["actions"]，调用 backup 后按 action table 求最大区间。传入 fixed_values 只改变后继使用哪个表，没有改变最大化操作。[S7]

因此，旧 actor 只选 Emit 时，它的 Bellman residual 应为 hatV−Q_Emit(hatV)；现有 frozen residual 是 hatV−max_a Q_a(hatV)。后二者即使数值很小，也不能证明旧政策 critic 准确。最优性残差与固定政策残差是两种不同对象。

最小实现增量是在已核的 index["order"] 上复用 backup：
- 固定确定政策：核 action_id 属于完整合法菜单，再仅回代该动作。
- 固定随机政策：用实际动作概率与各动作条件联合 atoms 组成政策的完整条件律，或用目标允许的显式机会节点；不能先平均 CE 值。整数分母、零概率处理、合并和费用都需固定。
- 对给定 \hat V 的旧/新政策回代分别记录，不在内部重新择优。
- 若需要 Vπ，按后向顺序用该固定政策刚算出的后继值；若只算 TπhatV，所有状态均用同一冻结 hatV。
- 新结果明确 quantity，绝不覆写已发布 optimal_value/frozen_target_math_backup 或改它们的历史解释。

对于一般 driver，以上控制流可复用，backup 的数值语义不能沿用 CE。GENERAL_DRIVER_ZH.md 给出一种可核的有限隐式步条件；实现必须绑定它实际选择的语义。

## 4. 跨 policy state_id 的对齐不能靠去掉 hash 字段

mp1_graph.state_id 把 config["policy"] 的 kind 和 plan 纳入序列；legal_actions 还按 Adaptive、Clean、Committed 限制菜单。[S6] 所以换 policy 可能同时改变 ID 与可选动作集合。直接按 ID join 会漏状态，直接删 policy 又会丢失原生身份与菜单含义。

可行的比较侧记录至少包含：
1. 旧/新原始完整 config、context、snapshot、native_id；
2. 一个明确的共同语义状态键及两侧映射；
3. 目标/终端/预算/物理状态匹配规则，所有允许不同的字段与它们对 T0、T1 的影响；
4. 各自原 native_id 的原构造回读，和映射后联合律/合法菜单对应关系；
5. 新访问状态上的旧政策补全。

若只是比较同一 MP1 物理图上的两个 actor，可使用完整 Adaptive 物理菜单作参考，再分别绑定政策选择；仍须核其与各自原生 policy 配置的关系。不能把 Clean/Committed 的受限最优当作完整 Adaptive 最优，也不能给未实现的 actor 自动补一个更好动作。

Encoder 改变而无法建立足够状态映射时，局部 statewise 定理暂不可用；可以保留两条独立全 root 过程直接评价共同输入目标，但不能声称得到全状态政策优势。

## 5. 最小 sidecar 记录与准入语义

建议新增独立比较记录，引用已有 packet 和图，不修改原对象：

- comparison_identity：目标、输入根、两部署快照、完整图/抽象身份、状态映射；
- critic_identity：baseline π0、value_kind、每状态 \hat V、终端误差和 residual 原区间；
- operator_bounds：每政策/状态的 reference backup 区间、τ 分项、比较域、单调依据与非负 ℓ 或 L；
- policy_lower_bounds：D、b、可选 b'、ε/E，所有缺失或负状态完整保留；
- physical_constraints：真实 P/c、成本/质量/pixel 的对应独立界、路径硬预算或期望承诺类型；
- realization：实际共享政策 action/mix、原生 selector/数值误差、停止和失败费用；
- result_scope：仅参考代数可核、有限比较图改善、指定 root 改善、实际五门通过、完整有限问题最优分别标记。

各层须依赖已核前层，不能由最后一个 aggregate boolean 覆盖缺项。若实际端点五门通过但 D/τ/覆盖尚缺，正确结论是该已评价根域的五门通过；全状态/全局最优字段仍未证明。若 b 全域成立而尚未实际部署新政策，正确结论是对所绑定的数学政策成立，部署一致性仍待核。

## 6. 本批检查的范围

policy_bridge_examples.py 只接收一个已有限额的有理算术对象，检查十一个固定小例子与有限矩阵；没有新增图求解框架、没有调用模型或原 Native。run_examples.py 仅复用已有 subspace 检查器的 Exact、identity、read_json、deadline 工具，新增入口绑定本批 source/plan，绝不调用旧 main 或旧案例。

所有例子是本次预先声明的数学边界，不能将通过数当作真实 graph/backend 的覆盖率。真正的下一生产接线应在上述原有 reference pipeline 增加固定政策 evaluator 与比较 sidecar，而不是重造一套不绑定实际代码的“全局 NDU 系统”。
