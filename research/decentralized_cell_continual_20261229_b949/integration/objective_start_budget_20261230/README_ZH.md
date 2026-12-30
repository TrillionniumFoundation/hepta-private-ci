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
