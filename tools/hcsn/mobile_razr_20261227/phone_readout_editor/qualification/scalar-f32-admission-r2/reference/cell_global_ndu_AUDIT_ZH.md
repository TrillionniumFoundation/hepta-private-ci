# Cell／Neuron 与全局终值 NDU：消费链与接入缺口

## 本轮结论

现役 Cell 已有输入身份、模型接纳、typed kernel、校准、合法候选、owner CAS 与 durable journal。但它没有把冻结条件律、逐 mark 费用、物理 clock 和终值递推作为政策评分来源；实际决策仍比较 kernel 的 activation_q24。贡献向量 evaluator、有限输出分配、有限生成控制和隐式随机 NDU solver 都已存在，属于不同数值目标及不同消费者，不能因为同用 NDU 名称就当作已联通。

本轮新增 cell_global_contract.py 是 **只读 advisory binder**。它对原 committed Cell 状态、同一原请求、完整候选表及外部 NDU 结果做身份和当前性绑定。最终 v2 的 20 组有限功能检查实际通过；真实 Cell owner、全局求解器、模型、HIA 调用均为 0。它没有改写 Cell 的 selected_candidate，**不关闭“真正 Cell 消费 global NDU”这一 blocker**。

## 快照与范围

原始主干固定 00b776c041b6861273df65d41462869a76b9d17e。完整枚举并读取 hepta-neuron/src 与 hepta-ndu/src 下 166 份当前非测试 Rust 源，重点审阅 Cell、kernel、owner、journal、evaluator，并补读 bellman、HIA 与生成研究代码。逐件身份见 SOURCE_BINDINGS.json。

对新主干 2f4421660e80c86d7136098135e0a5e03a837bcf 的增量核查显示：前进 12 个 commit、79 个改动文件，没有当前 codex-rs、顶层 hia 或 CALLERS.toml 改动。故上述消费链在该增量范围内不变；新增概率保持研究另述。这不是对全仓所有历史归档逐行复审的声明。父任务提及的 Global_NDU_MM_Actual_R399_ZH.md 未按该文件名定位，以下结论直接基于源码。

## 1. Cell 实际消费链

enter_cell_step 先查询原操作重放，然后 prepare_cell_step / prepare_from_snapshot → 冻结 encoder → NeuronModelRequestV1 → infer_cell / infer_cell_with_clock → decide_cell → typed native.step → 校准／预算门 → 合法 activation argmax → CellStateProposalV1 → owner commit / journal。

CellStepInputV1 的 objective_digest 和 ndu_snapshot_digest 参加请求、tick、checkpoint 绑定；它们并不是数值 law、费用、终值函数或求解结果。source_frontier 的真实类型为 Digest32；writer_epoch/revision 才是 u64。[C1][C2][C3]

decide_cell 的选择循环从 best=0 与默认 Abstain 开始，按冻结次序比较合法 activation_q24；没有正信号时保持 abstain。Sparse 的局部动态、抑制、阈值、top-k、homeostasis、eligibility 是 kernel 状态机制。[C1][C4]

因此不能直接把全局 U≤0 当作 activation，也不能平移 law atoms 来制造正值：后者会改变非线性 NDU。若未来采用共同基线优势，只能在已经求出的行动值排序层明确转换，保留真实 abstain 值、量化及 tie 规则。

CellKernelV1 与 checkpoint trait sealed；CellStateProposalV1 构造字段 crate-private。外置 Python 不能合法替换任意 kernel 或修改已封存 proposal。实际接入应放在版本化政策选择层，保留 kernel 的纯状态／重放职责。[C2][C4]

扫描当前 166 源，Neuron 消费链没有 solve_stochastic_finite_ndu_tsv_controlled_v1、evaluate_moment_ndu_controlled_v1、solve_generation_control_v1、solve_generation_completion_v1、evaluate_recursive_utility 或 evaluate_candidates_with_policy 调用；Neuron Cargo 没有 hepta-ndu/hepta-bellman 依赖。这是指定当前源的静态调用结论，不否定其他包或研究程序确实调用它们。

### 可直接复用的当前性接口

CellOwnerJournalV1::witnessed_checkpoint(scope, operation_id, semantic_request_digest) 读取当前 committed checkpoint；拒绝目标 partition pending、仅 seed/reset 的空 checkpoint、旧 receipt，核 definition／scope／frontier／bundle／checkpoint，并检查独立 witness.current()==head。其结果包含 journal header digest、共享 frame anchor、partition snapshot 和原 receipt。[C5]

这个导出是观察，不是签名或持续授权，源码明确公开字段可被复制或伪造。host 必须认证 owner／独立 witness，并用 canonical_cell_step_request_digest_v1(definition,input) 从完整原输入重算身份。本轮 Python 中的 scope digest、菜单、objective 和 NDU 字段是带来源义务的投影，不是现役 Rust wire codec。

journal validate_commit 重算 typed kernel checkpoint、检查 policy shape／mask／one-hot／deadline；它不重算 global NDU，不证明外部 law。新提交与冷恢复的复验均有真实成本。[C6]

## 2. 现有 NDU 层级不能混同

| 当前入口 | 真正做的工作 | 不能转移的结论 |
|---|---|---|
| evaluate_candidates_with_policy | 完整贡献／axis 检查，可行性／risk／resource ceiling，Pareto，可选注册 scalarization；歧义进入 slow path | 不是自动识别未来 law 的终值控制 |
| NduOwnerService.evaluate | 上述 evaluator 的 owner 接口 | digest 不证明真实世界 law |
| plan_observed_context → evaluate_prepared_plan_with_ndu | 请求局部只读规划；验证项数与上下文 bytes 等明确贡献，经完整绑定后 finalize | 不是多模态生成终值优化 |
| evaluate_recursive_utility | 有界 Q32 路径递推 U[k]=project(instant[k]+discount[k]U[k+1]) | 不是 learned FBSDE 或随机隐式 φ |
| select_output_portfolio_v1 | 有界确定性 greedy 坐标分配，注册软价格／硬资源约束 | 不保证一般 Merton 全局随机最优 |
| solve_generation_control_v1 / completion | 有限状态／预算的 expectation 或 nested-entropic DP、可行完成路径 | 目标不是所有 NDU profile |
| CellHead／CellComposite/current circuit | 冻结 logits、mask、margin、current registry 后比较 | 不是隐式 terminal solver |

来源为当前 evaluator/scoring、recursive、output_portfolio、generation_control/completion/execution 和规划 caller。[N1][N2][N3][N4][N5]

另有本轮 R5 ContentDecisionAdapter / PaidDecisionAdapter：真实 JointForward、付费 past-only 读取、owner 快照、固定 train bank 条件律和有限目录选择。它证明了独立研究消费者可以联通，不能替代现役 Cell kernel 的调用证据。其响应合同仍明示 generated_prefix_conditioning=false、pending_survival_observation=false，以及初始 query 后没有新 content observation。[R1]

## 3. 隐式目标与 whole-graph 能力

native moment_ndu 的单备份为：

Hδ(u)=(1+δρ)u+δλ logcosh(u)
= E[Y]−βδ(√(1+Var(Y)/δ)−1)+δ reward。

本轮 marked-event 的原目标则为：

Hh(u)=(1+hρ)u+hλ logcosh(u)
= E[Y]−β(√(1+Var(Y))−1)−h c，

其中事件 atoms 是 Y=V(next)−κ，无事件 atom 为 V(current)，事件概率 h·rate；平行 mark、同状态付费事件都保留。[B1][M1]

两者不是仅换名称。独立数学审查给出的全函数、同单位映射，在 β>0 下强制 native δ'=1、β'=β、ρ'=hρ、λ'=hλ、reward'=-hc。实际 h 和原层数必须外部保留；binary64 乘积舍入也要声明，不能把实数等价当逐位等价。具体证明、计数概率／TV 误差和逐层误差传播见 [UNSCALED_NATIVE_CLOCK_EQUIVALENCE_ZH.md](../content_conditional_control_20270101/theory/UNSCALED_NATIVE_CLOCK_EQUIVALENCE_ZH.md)，已发布 commit 909a431d13d597e5a6c3a880148f8ea487484cf2；本 binder 对不同 family 直接拒绝，不自行代换。

费用使 atoms 可能低于 −M，应另用 B≥M+κmax 并重核 βB≤1。native point、outward interval、autograd 的准入不同；例如 interval 与 autograd 要求 B≤4，不能从更宽 point 域转移资格。[B1][B3]

graph 还有独立缺口：Outcome 只有 count 与 next，scalar 直接读 values[next]，没有每 mark fee。用 running reward−Eκ 替换会丢失 Var／covariance；插入普通“扣费节点”会新增 H 层和 clock。单次 moment 调用可由外部构造净 atoms；完整 graph 要新 edge-fee schema 或明确外部 backward driver。[B2]

当前 graph 还限制 next-layer edges、最多 40 层（含 terminal）、一份全图 profile、10^-10 terminal/reward tick。物理时间不能直接等同层号；不同 duration 的 action 不能悄悄混入一份 δ。四个 BIND digest 是身份字段，不能认证上游 law。

原 finite graph 有独立 outward enclosure、选择下界较大行动和 root regret/gap 上界，错误时不返回部分 policy，authority=DENY_ALL。单 point evaluate 的 numerical_error_bound=None，不能冒用 graph 的区间资格。即使数值最优已证明，也只是已提供有限 law 的最优，不是 law 的统计覆盖证明。[B1][B2]

autograd v3 只提供 y／logits／rate 的一阶 CPU F64 梯度，profile 无梯度。只有 h、ρ、λ、β 冻结时，这些局部梯度才覆盖所述计算图；学习偏好或 action 时钟需要补全总导数，不能凭一次 forward 等价推出训练等价。[M2]

## 4. HIA 可用范围和刚更新的参考原语

tools/hia-ndu-bridge 的真实核心是原 evaluate_recursive_utility 与 evaluate_candidates_with_policy；hia-native feature 强制 native source-bound build，没有 Rust 数值 fallback。HIA 实现有界递推、聚合、准入、Pareto、scalarization 等，Rust 仍负责 typed 验证／JSON／回执。它接受提供好的有限路径，不生成缺失 branch law；强制的 abstain 项为零 utility／risk／cost／uncertainty。因此不能把负值 global NDU 目录原样接入并让零项改变最优选择。[H1]

control_ndu_binding.hepta 是真实 planner 的原绑定／排序分支，不是 neural stochastic global solver。[H2]

新增 retention_projection 精确约束同一历史的两个标签概率：
q≥βp，1−q≥β(1−p)。
它提供数学 NLL 退化上限 −lnβ，不证明平均收益为正，不识别真实 law。通用 binary64 整数参考含 subnormal；窄域 HIA 候选在 p∈[1/128,127/128]、D=2^59、β=(d−1)/d 下使用 L=P−floor(P/d)、U=P+floor((D−P)/d)，避免宽乘法。[H3]

现有 R1 通用参考 7,072 案例、16 拒绝控制；窄域参考 4,984 数值输入、27 拒绝。其原结果明示 HIA assemble/verify/compile/VM/native/model/owner 调用均 0。可复用的是精确概率传输／输出保持算法及有界比较，不是已合格的 HIA 终值矩运算，也不是多项联合 law 归一化或 Cell 采用证据。[H4]

Temporal Q61 新接纳模块对既有 native 账本做真实回读，明确本地 arithmetic admission 与完整 Cell／成本接入仍分离。CellExecutionCostV1 只有模型 latency、queue age、resident/transient/checkpoint bytes、consumed/truncated bytes；没有 native.step、回复验证、commit validation、candidate replay 的全部开销。V1 codec 固定编码七项，直接追加字段会破坏原协议。gaussian_pairwise_native 的 LocalAttempt 与 information_action 的 Pending／Unknown／Measured、phase reservation 和单位／价格绑定是可复用语义，仍需真实 durable owner 接合。[H5]

### 当前 HIA 工具的实际可访问性

本轮按正常 hia_describe(section=manifest,max_bytes=8192) 只读请求一次，返回 HIA_OPERATION_UNKNOWN、phase=runtime_observation，要求观察同一原请求，未返回 compact manifest。因此本轮没有证据证明当前 direct compile／verify 可独立于停止的执行 owner 使用，也没有调用 candidate／emit／evaluate／adopt。原请求／job 的私有身份留在工具交接，不进入本公开稿。主机 health 为 healthy 与执行 transport owner 停止可以同时成立；本轮未替换 owner 或绕过正常工具。

## 5. 已实现的绑定参考与真实边界

cell_global_contract.py 要求五类严格数据：Candidate、CellWitnessProjection、GlobalTarget、ActionEvidence、GlobalEvidence。候选必须完整、唯一、顺序一致，包含显式 allowed Abstain 和 masked entries；每行预声明 expected_action_digest 和 expected_resource_quote_digest，结果中的动作与报价必须逐行完全对应，不能只凭同一个 candidate_id 放行。目标绑定原 witness、semantic request、objective、NDU snapshot、model generation、prefix、terminal、law／law evidence、cost、physical clock、精确 binary64 h／profile 以及原 horizon。

bind_advisory 在任何外部回调之前，冻结经验证的 primitive immutable menu／rows 快照并完成确定比较。即使回调临时改分数再恢复原值，选择和返回仍来自原快照；末尾仍核原对象身份。前后两次只读 owner 观察核当前 witness，拒绝 deadline、clock rollback、缺失／旧回读及持久别名变更。按未经平移的有限值排序，精确保留输入 value word，平分按冻结次序。NaN／Inf、bool 伪整数、协议 string subclass、缺候选、family 错配均拒绝。结果固定 DENY_ALL、policy_activation_authorized=false，numerical_interval／true_law_coverage_evidence 为 None、complete_cost_ledger_verified=false。

两个回读不会赋予持续 freshness，也不认证可被伪造的投影。host 还必须从真实 owner 生成投影，并验证 solver 原件。本代码没有求解 NDU、没有结算费用、没有实际 Rust adapter codec。它对应已提交原请求的只读比较，不能被拿作下一请求的预提交 token。

初版 15 组 unittest 实际 exit0，但原结果写盘因 ENOSPC 未形成有效文件；FUNCTIONAL_OBSERVATION.json 保存实际工具观察，未伪称恢复原失败文件字节。修复动作／报价绑定和 ABA 后，v2 新的 20 组检查实际 exit0（unittest 0.087s，外层约0.3066s），FUNCTIONAL_RESULT_V2.json 保存完整原输出及源码前后摘要。两轮均为合成元数据检查；自然样本／模型训练／真实 owner 调用为0，不能累计成业务样本。

四个正整数域针对 committed-decision export：owner 初始化拒绝 writer_epoch=0；初态 revision=0 没有 checkpoint/receipt，genesis 安装设 revision=1 但不产生 decision receipt；witnessed_checkpoint 明确拒绝 seed-only。实际 commit 递增 revision，Cell tick 的 sequence=previous+1，journal frame 的 sequence 也从1开始。因此该 API 的正域没有排除可导出的合法 genesis 后 decision；原始 genesis/pre-commit 状态应使用另一类型，不能混入此投影。[C5][C7][C8]

## 6. 进入现役 Rust 的最小实质变更

这里的“最小”是保留原 kernel／V1 路径、增加版本化政策入口，不是只改 best=0。下列是确切实现位置与合同，尚未合入生产。

### A. sealed kernel 不承担 solver 工作

保留 cell_kernel.rs::CellKernelV1::step 与 CellCheckpointV1 的 sealed 边界。新增 crate 内 cell_ndu_policy.rs，以私有构造器生成 CellGlobalNduEvidenceV1／CellGlobalNduChoiceV1。证据绑定原 definition／scope／frontier／epoch／revision／predecessor、semantic request／model request／模型输出／transition checkpoint，以及完整有序候选菜单和预声明 action／resource-quote 身份。

另绑定 objective family、terminal／law／prefix／fee／physical clock／profile／原层数、solver source／原执行回执、全部 action values、数值误差 scope、真实 work 与 price identity。构造器消费完整原件，不接受调用方只填一个 winner。数值存精确 bit words 并检查 finite，保持 Eq／canonical codec；不同 family 必须经过独立适配，不转移 point／interval 资格。

### B. decision 的确切分支点

cell.rs::decide_cell 中，在 native.step、calibrate_kernel_signal、deadline/resource checks 之后，原 best=0 activation 循环的位置是政策分支点。提取 crate-private 的共有状态／receipt 构造，保留旧 decide_cell 的 LocalActivationV1 行为；新增 decide_cell_with_global_ndu_v1 研究入口。

global 分支从第一个合法值初始化比较，包含真实 abstain，不插零、不裁成 Q24、不改 law atoms。若采用 interval lower-bound 策略，保留原选择规则及 regret 上界，不把区间重叠 winner 说成精确最优。calibrated_abstain／over_budget／late settle 继续有效，已发生费用保留；最终政策与无 hard gate 的数值 argmax 分开记录。

### C. 在 admission 之前绑定政策版本

CellDefinitionV1 的 semantic_digest 当前不含这个 selector/profile。不能只给 decide_cell 增参数而复用原 operation identity。应新增版本化 definition/request profile 或 admission wrapper，域分离地绑定 LocalActivationV1／GlobalNduV1、目标 family 和 law／cost／clock 合同，再经 cell_binding.rs 进入 prepare 与模型请求。旧 V1 digest、codec 和回放保持原义；不同策略复用同一 operation ID 必须冲突。

### D. 真实 solver 工作由 owner 接纳

cell_inference.rs、cell_types.rs::CellInferenceAdmissionV1／CellStateOwnerV1、cell_owner.rs、cell_journal.rs 需加入 global evaluation 阶段。原模型 admission 不能被当作任意 solver 许可。最小状态顺序是：原模型结果已观察 → global work intent 持久化 → 同一次 solve 结果已观察或 unknown → decision commit。

保存原模型输出，避免 global 阶段 crash 后重发模型。每个 solver 事件绑定稳定 ID、上限、已发生 work、Pending／Unknown／Measured 状态；unknown 只做原 readback，不自动重跑。本地失败／超时同样不能抹去费用。当前七项 CellExecutionCostV1 不够，需新版本 local/global attempt 及单位／价格合同。

### E. CAS、journal、恢复验证新政策

cell_owner.rs::check_commit / commit 保留 epoch／revision／frontier／pending gate，proposal 保持私有构造。cell_journal_transition.rs::validate_commit 对 global 分支不能只检验 one-hot shape；应验证完整冻结 solver evidence 和确定政策，或执行有上限的确定复验，禁止在 replay 发模型或无界重算。

cell_journal_codec.rs 增加明确新 record，不能给 V1 七项 cost 尾部直接追加字段。shared witness、header／frame digest、late settle、backup／cold replay 全部绑定新记录。lib.rs 只导出合格 typed 入口；新 driver 显式引入 bellman 依赖不等于 whole-owner 资格。

因此至少涉及政策证据、decision、definition/request、admission、owner、journal、codec 七类修改。只改 kernel trait／activation scorer 会漏掉请求身份、费用、crash 恢复和 policy replay。

### 必须通过的 Rust／owner 验证

| 验证范围 | 具体要求 |
|---|---|
| V1 回归 | Sparse、Temporal、mixed kernel 原 checkpoint、receipt、codec 和已提交 replay 保持不变 |
| 完整消费 | 原 prepare／admit／model result → native global solver → 新 decision → 原 CAS → reopen/readback；实际记录调用者与次数 |
| 数值与菜单 | 全负 U、真实 abstain、masked 最优、tie、NaN／Inf、完整目录、interval overlap 与 gap；不插零或偷偷量化 |
| 目标语义 | unscaled／scaled 明确适配；有 fee covariance、同状态 paid mark、实际 h、原层数、终值边界与合法域 |
| 当前性 | stale frontier、epoch／revision／checkpoint 变更、替换模型／law／cost／clock／菜单均拒绝；不提供自动续租 |
| 故障与费用 | intent 前后、solve 返回前后、commit 前后 crash；unknown 不重跑；普通拒绝、超时、KEEP、冷恢复费用不丢失 |
| 持久化 | 新 record／witness／fsync／backup／cold replay；旧 codec 不被静默扩展；replay 不再调用模型 |
| 实际接入 | 真实原 owner、固定 native binary 与至少一个非链式反馈例；合成 metadata unittest 不能代替 |

本环境当前没有 cargo／rustc／just，本轮未执行上述 Rust 编译或真实 owner 验证；不把源码方案登记成已通过。

## 7. 当前精确 blocker 清单

| Blocker | 已有基础 | 关闭证据 |
|---|---|---|
| 真实 Cell 消费 global NDU | 原 typed owner、kernel、witness；本轮 advisory binder | 新 Rust policy 分支实际走过原 admission／commit／recovery，不是外置排序 |
| 目标与 clock 一致 | 单备份参数映射及误差推导 | 原 h、层数、atom 单位、合法域、fee 与完整 graph 对应 |
| 逐 mark 费用与联合 law | marked-event 参考、有限 count solver | 新 graph edge-fee 或外部 backward driver；不丢 Var／covariance |
| law 的真实覆盖 | 有限 train-bank 条件模型、数值误差界 | 合法支持域、真实条件误差／校准／OOD 证据，不能用 digest 代替 |
| 完整成本 | 原 model receipt、phase／LocalAttempt 模式 | 模型、solver、kernel、验证、journal、搜索与拒绝的持久 ledger＋注册价格／单位 |
| prefix／pending 反馈 | 冻结 past-only 条件控制 | 实际新内容或存活观测改变条件律和下一动作，保持 paid owner 流 |
| 全局训练梯度 | y／logits／rate 局部 autograd | 目标参数／clock 总导数、真实模型链、保留门与独立泛化门 |
| HIA 资格与利益 | 已有有界 native 分支、精确参考新原语 | 正常工具链 compile/verify/native ABI/current owner 结果与全成本收益，不能转移不同 profile 资格 |

这些 blocker 有可执行的分层关闭路径，不需要创建周期续研任务。下一项实质工作应是版本化 Rust policy 消费与原 owner 的最小 end-to-end 资格，同时继续目标／law／费用的独立数学与实验关闭；不能把本轮 20 组绑定检查、参考概率保持或已读源码数量包装为全部闭合。

## 源码引用

所有引用使用本轮固定 commit；逐件 Git blob 另列 SOURCE_BINDINGS.json。研究报告／工具回执中的不同资格范围在正文逐一说明。

[C1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-neuron/src/cell.rs
[C2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-neuron/src/cell_types.rs
[C3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-neuron/src/cell_binding.rs
[C4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-neuron/src/cell_kernel.rs
[C5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-neuron/src/cell_journal_export.rs
[C6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-neuron/src/cell_journal_transition.rs
[N1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-ndu/src/evaluator.rs
[N2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-control-plane/src/planner_ndu.rs
[N3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-ndu/src/recursive.rs
[N4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-ndu/src/output_portfolio.rs
[N5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-ndu/src/generation_completion.rs
[R1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/implementation_r5/response_contract.py
[B1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-bellman-operator/src/moment_ndu.rs
[B2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-bellman-operator/src/stochastic_finite_ndu.rs
[B3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-bellman-operator/src/moment_ndu_enclosure.rs
[M1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/experiments/multimodal_output_portfolio/marked_event_ndu_20270101/model.py
[M2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/research/ndu_portfolio_continuation_20261229/implicit_ndu_autograd_v3/frozen_source/implicit_ndu.py
[H1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/tools/hia-ndu-bridge/README.md
[H2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/hia/CONTROL_NDU_BINDING_NATIVE.md
[H3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2f4421660e80c86d7136098135e0a5e03a837bcf/tools/hcsn/retention_projection_r0/PROOF_ZH.md
[H4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2f4421660e80c86d7136098135e0a5e03a837bcf/research/cell_system_review_20261231/retention_projection_r0/RETENTION_AND_HIA_STAGE_ZH.md
[H5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2f4421660e80c86d7136098135e0a5e03a837bcf/research/cell_system_review_20261231/temporal_v2_hia_admission_r1/HIA_Q61_ADMISSION_AND_COST_GAP_ZH.md


[C7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-neuron/src/cell_owner.rs
[C8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/codex-rs/hepta-neuron/src/cell_journal.rs
