# Workflow 计算准入接线候选

本候选只把计算前预扣接入原 Workflow；源审与 AST 解析不等于运行资格。当前新增七项集成测试未执行，原 058 分支、原生九案和既有成功面板均未运行或修改。

## 1. 原合同与固定输入

基线为 `437d56c0805ec85d5fed05106bb9736a6d46b51e`。其中原 `workflow_owner.py` blob 为 `36c489a11eff2a9a36a9ced362ea8eb86442a5ab`，原 Session 为 `9cc51df83321510c5f494e595df72d27da4c6d7f`。原 Workflow 的 total_attempts 只限制已发布提案，不限制计算后未发布或抛异常的计算。

完整源推导见同基线 `point_native_v2/workflow_native_v1/WORKFLOW_COMPUTE_BOUND_ZH.md`。固定控制流上界为构造 1P、observe 1P+2Q、feedback 2P；P 是一次 Program 入口，Q 是一次 Point 轴入口。这里没有时间、MAC 或能耗上界。

既有 `natural_inputs/durable_state_v1/` 三原件保持原字节：shared_budget.py 为 `251e997b3cbddff90f031ba7635f99bef5e0a2f0`，budget_types.py 为 `b97c8b8e5b12a00a1f0554997f9eb673cf3a4e8a`，durable_owner.py 为 `a09a67a2a6ac181002ca95a7d84e439b819acd63`。这三份在 437d 基线也逐字核对一致。

## 2. 可调用接入点

宿主先取得同一个原 DurableOwner 并固定 run 的 limits、objective 和 maximum_operations；本 consumer 不创建 run，也不调整余额。宿主以 `WorkflowComputeBudget(owner, run_id, process_id, objective_digest)` 创建一次性 consumer，再将它传入原 `Workflow(..., compute_budget=consumer)`。现有 stage_backends 参数照常交给原 Session。

- 构造完成全部纯输入校验后，绑定全部 model_id、Goal、阶段 attempt_cap、时钟参数、总提案预算和原生入口选择。调用原 register_state 登记明确的计算回执初态，再在 _open/Session.start 之前 admit 1。
- observe 入口取得原 Workflow 锁后，先 admit 3，随后进入原 _admit、Session.observe 和可选坐标计算。
- feedback 同理先 admit 2，再进入当前 Session.feedback 及至多一个后续 Session.start。
- revalidate、poll 和 snapshot 不进入模型，不能将其宿主 CPU/I/O 成本称为零。前三项消费的实际资源不由 proposal 数量代替。
- 对未传 compute_budget 的旧调用保留原 process-local 行为；本候选不声称所有仓库消费者已迁移。需要计费的宿主必须显式接入同一 run。
- 不导出新的 SQL 表、余额副本、退款入口、任务重置、重新规划或跨进程 Workflow 恢复入口。

profile 只对原 neural_calls 轴收费，数值是 P+Q 的保守预约；其他三个 Cost 轴填零明确表示此 consumer 没有测量它们。实际 P/Q、运行时长和设备费用应由各自入口证据另记。即使一项调用实际少于预约，固定退款策略也是零。

## 3. 事件次序与异常

每个 reserve 使用新 operation_id；原 admit 在 BEGIN IMMEDIATE 事务中先扣余额并增加操作数，提交后才返回 ticket。模型计算在该事务返回之后执行。成功方法的返回要等 complete_state 成功返回；其 outbox 是空的会计回执，不冒称保存了模型输出或待派发动作。

方法入口的上界预约可能覆盖实际零次调用，例如坏输入或已到期 Workflow 的拒绝。这仍按完整上界扣额并封闭 consumer；宿主可以在进入前做纯校验，但不能凭失败结果退回已提交预约。

- admit 拒绝或其结果未知：不进入模型，封闭该 consumer；不自动重试数据库调用。
- 模型/原 Workflow 抛异常：调用原 fail_pending，费用不变，consumer 保持封闭。
- complete_state 提交前失败：尝试原 fail_pending；已有计算和预扣都不消失。
- complete_state 已提交但返回失败：fail_pending 将拒绝已完成 ticket，记录 completion_unresolved；不把异常推成未执行，不重复计算，也不自动退款。
- 结算再次失败：保留原异常并附结算异常类型，仍封闭。数据库的实际结果必须通过原 owner 查询；本候选不自动恢复任务。

所有新计算、新提案、poll 和提案 revalidate 在封闭后拒绝。只读 snapshot 仍返回最近正常公开的不可变本地边界，保留原 pending 句柄、原时间和阶段信息，并附 ComputeStatus 的 closed、故障阶段、异常类型、最后成功资源 frontier 和已取得的 attempted_ticket。失败期间才生成、尚未正常返回的新候选不通过该只读接口暴露。

Snapshot 新增可选 compute 字段，旧无 consumer 路径为 None。原 feedback/poll 返回类型仍是 Snapshot；需要完整计算故障证据时调用 snapshot。该字段变化属于候选 API 差分，采用前应检查依赖完整 dataclass 字段集合的消费者。

## 4. 持久字节的严格边界

DurableOwner 内保存的是明确标记 `compute_receipt_only`、`workflow_resumable=false` 的 profile、固定 plan 和最近操作回执，不是 Session/Workflow 全状态。没有把普通 snapshot 摘要或这些 bytes 称为模型恢复 codec。

最近正常公开边界的缓存位于同一 Python 进程；它可包含已经成功返回的零模型调用 poll/revalidate 更新。附带的资源 frontier 独立标识最近成功计费事务。两者不能合称一个已跨进程恢复的 Workflow checkpoint。

完整恢复仍需严格编码全部 frontier、Session、pending 原始身份、模型代际和 clock/revision 语义，并将真实结果与 outbox 原子提交。generic DurableOwner 只检查 bytes 身份，不替 Workflow 证明这些语义。本候选不增加该恢复能力。

## 5. 锁与条件上界

顺序固定为 Workflow 的 RLock、consumer 的 RLock、原 owner 的短 SQLite 写事务。模型运行时持有前两个锁，但不持有数据库事务；不同 consumer 的预扣由同一数据库 BEGIN IMMEDIATE 串行化。snapshot 同样按 Workflow 到 consumer 顺序读本地证据，无反向回调。

对本固定实现，在所有受约束调用确实经同一 consumer、私有入口未被绕过、原数据库未被回滚的条件下，成功准入数量 C、O、F 给出累计入口包络 C+3O+2F。原四轴非负扣减和 operation quota 限制其总预约，不受失败后 proposal 数是否增加影响。

两子细胞共享同一 run 时不会复制余额。宿主另开一个 run 等于另行授予资源；本候选不提供跨任意 run 的全局资源总额证明，也不证明操作系统隔离、远程重复效果或长期 RSI 净收益。

## 6. 分阶段与待执行门

阶段 A 为新 consumer、原 Workflow 的最小钩子和本合同，复杂改动小于 500 行。阶段 B 单独加入七项集成测试与精确源身份；不更改既有 ledger、Session、数学模型或原生 backend。

新测试使用已发布 PARENT.model.json，blob `704e8fd5884c22a240fde89986f2bc8e53013f41`，不调用源码编译器或编辑器生成权重。预定检查：两阶段真实 Python Program 的预扣次序、构造拒绝零入口、点读出异常、后续 start 异常保留原 pending、完成提交前/后异常，以及两 consumer 的共同操作上限。故障注入是显式合同测试，不等于真实原生轴故障或物理设备验证。

尚未运行新测试、原生九案、旧成功面板或新 Workflow 应用。执行与最终格式化应在源码审阅后以新身份单独记录，不能承接旧面板绿色状态。
