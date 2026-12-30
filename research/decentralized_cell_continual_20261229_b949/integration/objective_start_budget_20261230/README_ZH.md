# ObjectiveStart 贯穿预算：独立后继

基底固定为 `32c1e8994c032c138af25712ddc6b752fdcdc00c`，树 `6d74043426d90e87cc59e781cd6e229092d734b0`。本分支与正在原生验证的固定源分离，不改变该验证批次，也不改变 Neuron owner trait。

## 实际接线

ObjectiveRuntime.submit 在验证、编译、journal publication/readback 和可选 input observation 之前记录一个原始单调起点。只有经过原真实来源/签名/当前性检查并完成 publication 后，State 才预约 worker slot，复制 exact material 并调用 provider。因此复制原输入和 provider 运行计入同一工作槽，input observation 的时间也计入最终 provider 返回的 total budget；可选 observation cache 本身不因此获得授权。

owned material 逐值保留原 envelope/profile/context/publication/record，与原 live Prompt owner 共享同一个 Arc；没有从 digest 重建输入。provider build 在 blocking worker 中执行。返回后 total budget 从最初起点截断，三项原输入和完整 invocation identity 继续逐值校验，重新验证当前 AuthBus/Fleet，然后用同一 budget/permit 执行 evaluator factory。默认 provider 兼容行为、独立 evaluator 信任和双来源拒绝保持。

published runner 消费该 permit，并把 current-owner 文件 I/O、队列等待、七 owner 处理、selected evaluation 及最终 snapshot freshness 包在同一个 worker/截止内。selected callback 仍接受 stage 与 total 的较小余量。runner 返回 (outcome, budget)，没有重新预约槽位或重置时钟。

State 保留唯一 permit 至 policy / run / context admission 完成。prepared clone 只携带不可延长的时间界，不会因长期保留结果占住 worker slot。等待真实 runs mutex 后重新读时钟，检查 budget、prepared deadline、durable objective 与 authentication 截止，再 start；context attach 前再检查。新的失败仍经过原 finish_canonical_admission，从而保留已实际提交的 policy receipt。复用 robust 的 complete_context_admission，只关闭本次新建且仍完全相等的 Admitted run；既有幂等记录不修改。

Development 无 canonical composition 的旧兼容入口仍保持原语义，但入账后锁检查改用真实当前时间，runtime deadline 向下取整并取 durable/authentication 较早值。

## 边界与剩余验证

时钟界与授权是独立条件；时间界不能证明 owner 可信或为新对象赋权。blocking provider/owner 超时或请求取消不能强制停止已经运行的同步代码：它继续占自己的 permit，迟到输出丢弃，直到实际退出。宿主已经存在的同步 journal/input/policy 操作和最终 mutex 等待也不获得硬中断能力。本补丁约束可观察的 owner 结果和 run/context 入账；已发生的 publication 或 policy append 保留真实回执，不伪称回滚。

公开 prepare API 没有 ObjectiveStart provider 阶段，从它自己的 owner 准备入口计算预算；真实 signed ObjectiveStart 使用新增 private published 入口。输入缓存、阶段证据、默认未部署的生产 owner 和独立 evaluation 信任没有改成自动就绪。

时钟转换与 run 清理复用 robust 固定源 `f564ad396e3142fa306b6a40305c6c24b33f539d`。当前执行器没有 Cargo、rustfmt 或 just。已做固定源回读和 whitespace 检查，**Rust 编译、格式化和原生回归未执行**；针对性原生回归继续在此独立分支补齐，由既有 Mac 单队列统一执行。

本工作不创建新训练任务，不包含模型质量结果，也不替换尚处 remote unknown 的原四 seed 云实验。

## 针对性回归源码已补齐，原生执行待统一队列

此前 bc2 检查点新增或从 robust 固定源移植的测试共 21 个函数。本后继另外纳入并修正已有 37dcc 的七 owner 迟到交付用例，相对 32c1 共 22 个新增/移植测试函数；这些仍是**测试源码数量**，没有报告通过数：

- 保守时钟转换：暂停夹在两次取样之间、取样期间到期、亚毫秒舍入。
- 唯一 permit：原起点计入先前耗时；provider/factory/owner 交接不再获取第二槽；请求取消或超时后，真正未结束的 worker 继续占槽；worker 已完成而原 timer 同时就绪时拒绝迟到成功。
- 真实 run owner 清理：新增 run 的失败、幂等旧 run、cleanup conflict / missing record、合法 attachment；不撤销其他尝试已经拥有的记录。
- 真实签名 ObjectiveStart socket：阻塞 provider 和 evaluator factory 在 authentication 截止到期后拒绝；真实 publication 仍可回读，原槽到实际 worker 退出才释放；provider 返回的 total 包含实际 provider 耗时。
- 真实 publication、七 owner 和独立 evaluator 产生 Prepared 后调用生产 final admission：合法正例实际进入 ContextAttached；负例持有真实 runs mutex，跨越从最初 ObjectiveStart 起点计算的三秒期限再释放，拒绝新增 run，并精确保留已经真实 append 的 policy receipt。整个测试使用真实时钟；没有修改或伪造 Prepared 结果。
- Prepared clone 保留期间不占唯一 worker permit；最终成功或失败释放 slot。

公开 prepare_and_admit 也在 start 和 attach 前检查 Prepared 的原时间界；attach 失败使用相同 cleanup，独立保留原错误和 cleanup 错误。此方法移至 intelligence_product_admission.rs，避免扩大 runner 模块；公开签名保持。

和另一路 `37dcc39` 迟到完成修复的对应关系：最终 snapshot freshness I/O 位于 budget.run 的 work closure 内，紧接着进行 require_live；await_owner_work 在 timeout_at / JoinHandle 已返回后再次比较同一个绝对单调截止。不能因 ready worker 比 ready timer 先被 poll 而接受迟到结果。

边界测试使用合成独立凭据和真实验证/owner/ledger 代码，仅验证权限、时间、所有权和失败语义。它不是新模型质量、训练收益、PoUW 或部署完成的证据。

## 后继兼容修正：完成与交付分开观测

来源固定为 `26e7139ccbdab850bc3d7d53ffeb83ff7a338cdf`（parent `1348b181d54615afa0bd6aba4c30b104e034c953`）的 intelligence_selected_evaluation_tests.rs，blob `d871b7d9cce87602c42c1ec0a25def424e72c26b`。只改最后的原 37dcc 用例；原版本的原生日志身份与结果保持，不归入本后继验证。

新的 budget.run 将唯一 permit 连同结果保留在已完成的 JoinHandle 输出中，直到结果被消费。因此 available_permits 不能用于证明 worker 已经完成。原用例现名为 selected_owner_delivery_polled_after_shared_deadline_is_rejected：保留实际七 owner 与独立 evaluator 路径，确认真实 evaluation callback 被调用后停止 poll，再在原总预算已过后恢复交付，要求 TimedOut。它不声称验证/最终 freshness 或 worker 已完成，也不把等待本身当作完成证据。

独立机制证据继续由 pending_owner_wait_rechecks_deadline_when_completion_and_timer_are_both_ready 提供：先实际 poll 至 Pending，等原 timer 到期，释放真实 blocking worker，再明确观测 AbortHandle::is_finished 后重 poll。测试没有放宽成功条件、增加超时宽限或改变原三秒 final admission 预算。

两个 budget 测试访问器迁入 intelligence_invocation_budget_test_support.rs；spawn_owner_work 以及仅供原 fixture 使用的两个 RunStart preparation wrapper 迁入 intelligence_product_runner_test_support.rs。生产文件只保留 cfg(test) 模块注册，不再包含这些 test-only helper 实现。此后继没有修改共用 macOS Fixture/socket 临时目录；其短路径修复仍由独立的 26e7139 提交提供。

本后继仅完成源码、静态检查和固定提交回读；原生执行继续等待 root 的统一固定源与唯一队列。
