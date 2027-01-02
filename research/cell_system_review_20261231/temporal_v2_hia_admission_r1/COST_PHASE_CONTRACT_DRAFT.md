# 原 Cell 各执行阶段的成本承载边界与最小版本化契约

这是接口设计记录，未安装新的 production API、journal tag、价格或付款记录。依据固定 747f 的 CellExecutionCostV1、cell.rs、cell_journal_transition.rs、cell_journal.rs、cell_journal_codec.rs、gaussian_pairwise_native.rs 及 NDU information_action.rs；精确源码身份见 R1 的 SOURCE_BINDINGS_747.json 和 COST_SOURCE_ADDITIONS.json。

## 一、每种真实发生阶段分别记录什么

| 执行阶段 | 当前可保留的原字段 | 当前字段不能承载的工作 | 新记录的归属 |
|---|---|---|---|
| 原模型请求 | model_latency_micros、queue_age_micros、resident_bytes、transient_allocation_bytes 保持原 receipt 值 | 该收据之后的 kernel、提交校验、候选计算 | 原模型 owner 继续负责模型收据；不得用新局部计时重写 |
| 输入编码 | consumed_input_bytes、truncated_input_bytes 是实际字节 | 编码 CPU/wall、分配开销 | 如全成本 profile 要求，独立本地 phase observation |
| 新 decision 的 kernel | checkpoint_bytes 保持结果 checkpoint 的编码尺寸 | 请求编码、HIA、reply admission、普通失败的已发生开销 | FreshDecision 数值 attempt |
| 新 durable commit 校验 | 原 checkpoint_bytes 仍只是一份状态尺寸 | validate_commit 第二次实际运行 step 的局部工作 | CommitValidation attempt，绑定同一原 operation 与 checkpoint |
| 冷恢复 journal 重放 | 重建并保留历史 receipt 原七项值 | 当前恢复进程的新数值校验与 journal 读取成本 | RecoveryReplay attempt，属于当前恢复意图/日志范围，不再收费一个原模型请求 |
| 候选 τ 完整前缀重放 | 不产生一个虚构的 Cell 模型 receipt | baseline、全部候选、验证、失败候选的真实本地工作 | CandidateReplay 批次，绑定原 action/反馈/权重版本、候选定义和完整前缀 |
| 已提交操作 lookup/reconcile | 直接返回原 receipt | 当前读取自身的资源开销不在历史七字段内 | 无实际 kernel 时不得制造 HIA 调用数；需要计读取成本时用该次 Lookup 观察 |
| 构建/资格验证 | 无 V1 Cell 字段可承载 | compiler、builder、验证程序和失败尝试 | 独立 Build/Validate 意图；归入全成本比较时依据已接纳 accounting profile |

checkpoint_bytes 是状态大小，不能改成所有 replay 的内存累计；模型 transient bytes 不能改成 ABI payload 大小。原 receipt 的 source、时间与单位不能在“总成本”名义下被覆盖。

## 二、最小新契约：保留 V1 receipt，新增有版本的本地 attempt

建议新定义 LocalNumericAttemptIntentV1 和 LocalNumericObservationV1，由原 Cell owner 持有。名称在此只是提案，不表示仓库已经导出这些类型。

Intent 至少绑定：

- schema/numeric profile、native artifact/source-bound build digest；
- 当前真实 owner scope、owner epoch、stable intent/attempt ID；
- 原 operation/semantic request/source frontier；
- 执行 purpose：FreshDecision、CommitValidation、RecoveryReplay 或 CandidateReplay；
- 原 checkpoint-before、精确数值输入 digest；
- 候选情形的 candidate definition 和从 sequence=1 开始的完整 prefix digest；
- 原预算预留/会计 profile receipt identity。

Observation 至少包含：

- 同一个 attempt ID、普通返回 outcome 或 Unknown；
- 明确 clock domain 与 elapsed wall 纳秒；CPU、峰值分配等未实测项目保持 Unknown；
- 真正发生的 native call 数、source/reply payload 字节数；不能用计划 width×prefix 代替失败后的实际调用数；
- 完整 batch 结果的 digest，或普通数值拒绝；部分结果不发布 checkpoint；
- 观察证据与最后验证的 current/deadline 边界。

状态转移为 Reserved → Measured 或 Reserved → Unknown。普通拒绝仍保存 Measured；进程 trap/crash 无法证明执行范围时保持 Unknown。Unknown 不能被新读回耗时替换为旧执行耗时，不能变为零，也不能自动批准第二次执行。之前 intent 的 uncertain outcome 应先读取原 owner 的权威记录。

该新契约不是另一个模型 admission。它只记录原 owner 真正执行的本地数值工作。

## 三、journal 版本与原子性

V1 commit codec 当前编码固定七个 cost 数，decode 后严格 finish。不能在 V1 末尾悄悄附加字段，也不能为了放行旧解析器而丢掉新的费用观察。

最小落地方式是显式版本化的 journal/本地 attempt record，并把最终状态提交绑定到它消费的 intent/observation。具体 record tag 应在实现时依据现存协议登记，本文不预占魔数或 opcode。旧 reader 对不认识的新版本应明确拒绝；旧 receipt 原 bytes 保留。

FreshDecision 的数值结果仍经过原 CommitValidation 比较。计量接口应覆盖这些现存调用边界，不能删除 compare-before-persist 来减少观测开销。冷恢复保持原确定性检查，其当前资源消费属于新的恢复活动；不得重复追加历史模型费用。

## 四、原 NDU 字段如何消费新观察

GroupCellObservationV1.cost_micros 接收的是物理时间计量；candidate.cost_q32 处于效用轴。微秒舍入、共享工作去重、并行 wall/CPU 口径、price 和 normalization 必须来自同一已接纳 accounting manifest，不能直接用裸纳秒数填 Q32。

InformationCostJournalV1 的 reservation/Unknown/Measured 规则可复用，但它自身是内存纯算术，不持久化、不认证观察、不校准价目。真实 owner 必须先持久保存预留，再执行，再记录结果。phase 选择要符合已声明意图；不能为每一个 scalar 临时创建独立收费事件以规避批次约束。

计费与收益比较使用完整发生集合：baseline、候选、验证、build、失效候选及 adoption 的适用成本都按已声明 profile 记录，物理共享工作只计一次。选择 KEEP 不退回已花的搜索费用。原 HIA R1 微计时和本次 Rust 回读时间均没有足够价格/owner 证据来生成该账单。

## 五、这份设计没有关闭的门

真实 Temporal V2 Cell 的 Cargo/HIA ABI 接入、上述版本化 durable observation、所有执行 phase 的计量、crash/readback、原价格与单位证据、独立未来目标和净收益验证仍待实现。固定 Rust 1.96 的 std-only admission 资格只解决标量回复接纳模块的编译和既有账本校验，不是这些生产门的替代证据。
