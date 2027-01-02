# 有限 Workflow owner：执行前合同 v1

固定基线：hepta-private-ci cdb0e8459a12a6906887cf51da146c82a75a6f93。
原 object_tasks 的 Model、Session、objects 与 ff7 基线字节一致。本轮只新增研究 API 和独立集成测试。
已有 leased_stem、clock_organ、dual_native 的 owner 绑定不同模型和持久化协议，不能直接替代原 Session。
原 composition_runner 的跨阶段 remaining 由调用方计算；新 API 将该不变量收进一个 owner。

## 固定范围与输入

- 1..16 个不可变 Stage；每个绑定一个冻结 Model、Goal 和 1..8 次局部提案上限。
- 一个 Workflow 共有 1..128 次提案预算 B；阶段模型预先固定，不提供中途改模型/重置/恢复入口。
- 一个单调整数纳秒时钟域、一个连续的观察版本域；start < deadline，pending_timeout > 0。
- 所有模型须接受原 Session 的 start，产生 armed/observe 初态；初态不能自行 complete。
- 本版采用原 Session 的整数 numeric 默认后端，不新增 native/设备执行或原生算术。
- 外部调用者负责 Frame 与 typed Outcome 的真实性；绑定检查不证明设备状态或 postcondition。

## 状态与原 Session 集成

对外状态为 RUNNING、SUCCEEDED、FAILED、STAGE_EXHAUSTED、BUDGET_INFEASIBLE、EXPIRED、UNRESOLVED。
固定计划内只有当前阶段存在活动 Session。事务候选通过 copy.copy 保留其完整字段、同一 session_id、
状态、attempts、pending 和观察元数据，再实际调用原 Session 的 observe/revalidate/feedback。
这不是重新调用构造器、start、恢复失败任务或重放外部动作。
同一 RLock 包住检查、原 Session 调用、预算及状态发布；候选验证成功才一次替换私有 frontier。
对外只暴露冻结 snapshot 和冻结 proposal handle，不暴露可变 Session。
进程崩溃、外部改写私有属性、直接调用绕过 owner 的 Session、跨进程竞争均不在保证内。

每个成功返回的新 proposal 在返回前扣除同一预算，并绑定 workflow_id、stage、全局 ordinal 和
原 Proposal。反馈与重验必须使用 owner 当次返回的同一 handle 对象；本版没有序列化重放 API。
再次 observe 在 pending 时只调用原 Session 的 tick，不发第二个 proposal。
模型在 observe 自行输出 complete 不能产生阶段完成或后继；该候选被拒绝且不发布。
阶段只能经其精确 pending proposal 的 POSTCONDITION_OBSERVED 回执完成；原 Session 必须同时
返回 done、complete、无 pending。NO_EFFECT_CONFIRMED 或 EFFECT_UNCERTAIN 从不推进阶段。
只有完成后且仍可达才构造下一 Session；局部 cap=min(声明 cap, B-used)，模型切换不补预算。
停止状态没有重新开放/同 goal 重建接口；旧 handle、旧 session 回执不能作用于下一阶段。
跨阶段继续保留最后实际 Frame、revision floor 和单调调用时间，不能用新 Session 重置观察历史。

## 预算与期限

已用预算 used 只在新 proposal 发布时 +1。完成或失败都不退款。
无 pending 时，r=计划长度-已完成阶段数；若 B-used < r，则明确 BUDGET_INFEASIBLE。
必要性来自每个未完成阶段至少需要一条自己的 proposal→verified 边，而不是预知故障。
有 pending 时不应用该剪枝：当前阶段可能无需新 proposal 即可完成。
局部尝试耗尽而未完成也停止，不重建该 Session。

poll(now_ns) 不要求有效观察，不调用模型；动作入口也先检查同样的时限。
时间区间为 [start, deadline)；pending 截止为 min(deadline, proposal 发布时刻+pending_timeout)。
达到截止且有 pending 时进入 UNRESOLVED：保留原 handle、原 Session.pending、状态和已用预算，
不伪造 no_effect、verified 或 uncertain，不清 pending，不允许之后 feedback/revalidate/observe 继续。
合法 EFFECT_UNCERTAIN 也实际调用原 Session.feedback 的事务候选、验证其原绑定；随后 Workflow
接收未知回执并记录 reason/时间/revision，但不发布该候选的 clear-pending，而保留原 pending 前沿并
进入 UNRESOLVED。已有 pending 时模型单独输出 stop 同样封住原前沿；这不是伪造 no_effect。
无 pending 的总期限到达进入 EXPIRED。已停止后 poll 可读并推进时钟，不能恢复工作。
倒时钟先拒绝且不变更任何 frontier。未过期时的无效输入候选拒绝，不发布 Session/预算/时间变化。
动作入口若先发现期限，会发布上述停止状态后抛出 WorkflowStopped；这类拒绝与纯输入拒绝区分。
没有 poll 或其他调用时不会自主触发停止；重复相同时刻的调用也不构成物理时间进展证明。

## 保持证明与限制

每个活动阶段创建时 cap<=B-used；期间只有一个私有 Session，故其原尝试上限保证下一提案有余额。
在锁内提交后 used=所有完成阶段的 attempts+尚未入完成记录的当前 Session.attempts，初始为 0。
终止时仍保留的已完成 Session 不再重复计数；每次新提案使 used 恰好 +1。
只有当前阶段 verified 后才更换 Session，旧 attempts 进入完成记录，故该等式与 used<=B 归纳保持。
终止但未完成的当前阶段也保留其 attempts；没有任何 API 降低 used 或退回 stage。
成功路径必须有每个阶段自己的绑定 verified 边。该命题依赖外部回执真值；本 owner 不认证真值。
期限终止只在调用者提供有效、单调且已越过期限的 now 时成立，不宣称自动调度或真实时钟认证。
预算剪枝仅为必要条件，不是完整费用最优控制；观察/推理/资格成本和其他 Workflow 的成本未包含。
它不证明正费用下恢复策略普遍改善 NDU，也不建立全体 RSI 的全局预算或设备 authority。

## 冻结测试预案

源、测试、模型和全部原 Session 依赖哈希冻结后，首轮运行单独新输出目录，保存 stdout/stderr/RESULT。
使用已冻结父/修复子 Model 字节与原 Session；不调用 repair/compiler/differentiate，不运行应用/native。
测试实际原 Session 对象的类型/身份、每次完整 snapshot、提案和外部有限世界的 uid/geometry 回执。
覆盖：一次确认抑制后恢复、再进入第二阶段；两阶段预算 2 一次 no_effect 后的可达性剪枝；
持续抑制；跨阶段父/子模型切换不补预算；pending 全局/局部期限及真实 uncertain 回执保留；
pending 时模型 stop 的统一 UNRESOLVED 处理与旧 handle 不可重放；
无效/缺失/歧义/过期观察可由 poll 结束；倒时钟无突变；阶段切换不重置 revision floor；
初始与 observe 的伪 complete 拒绝；未绑定/重复 verified 拒绝；两个线程同时 observe 只产生一次提案。
保留原首轮失败；若需修复，另立候选身份和后续 attempt，不覆盖原件。
有限合同数量不计成真实任务成功样本，不重跑旧 54-workflow 面板。
