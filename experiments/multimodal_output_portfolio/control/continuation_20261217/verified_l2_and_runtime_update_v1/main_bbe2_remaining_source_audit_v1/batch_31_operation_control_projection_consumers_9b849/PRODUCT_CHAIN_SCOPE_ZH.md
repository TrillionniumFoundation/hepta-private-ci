# B31：全模态 NDU 产品消费链的实际证据范围

## 已存在的具体能力

固定树中已经存在类型化多模态事件、memory inventory、任务持久 ledger、final-use admission 消费接口、目标去重、恢复、Matrix companion 进程生命周期和 Robrix 控制投影。本批阅读全文确认这些是不同层次的对象，不能因为它们共享 digest、artifact 或 model 名称而混合证据。

operations 的 prepare 与 outbox 在同一事务，进入 dispatch 前持久化边界，租约恢复区分未发送 Prepared 与不确定已发送状态，observer 才能推进 terminal。Agentd create_automation_task 实际接入该链，Automation destination 在同一目标数据库事务内记录本地任务创建的 receipt。这能支持任务派发和本地创建一致性；不证明未来 thread/turn 完成，更不证明 NDU 数值优化已被生产使用。

Supervisor 的 lease、spawn_generation、runtime_generation、binding_revision、process_incarnation 和控制面 snapshot 用于当前进程身份。Robrix 的 schema/corpus 维护接口兼容；实际 Rust validator 还需 selected-process/fence/cursor 等上下文。它们不存储 head tensor，不应用 optimizer step，也不执行 checkpoint 数值恢复。

## 本批不能提供的模型结论

1. cognitive-types 测试中的 HNMF、ndu_state_digest、utility_delta 与 plasticity delta 来自手工 fixture。合法字段或成功序列化不代表真实 encoder 已产生内容。
2. compiled-use 的动作 runner 默认缺少 sandbox 执行者，proposal 分支是合同边界。不能宣称它已经执行外部多模态生成。
3. control-plane 的 organ callback 与 cart Q24 loop 是固定行为。未见本批源把输入 text/audio/image/video 编码成共享数值初态并训练这些器官。
4. intuition 示例按 index+1 赋 utility，learned-scorer 标识为固定构造。它们展示门控/认证接口而非从样本学到的网络。
5. SplitReceiptGate 虽出现 ArtifactLoaded 阶段，只检查阶段顺序和摘要，不提供 artifact loader 或 durable executor。把此阶段标签当实际加载会超出源码。
6. 目标 task creation 的 receipt 是业务结果身份。当前 global NDU、跳跃成本、portfolio policy 与数值参数依赖仍需真实 forward/adjoint、optimizer、dataset 和 checkpoint/loader 证据连接。

## 三个普通修复与研究目标的关系

F31-01 可改善正常过期任务在精确入口的恢复；F31-02 可使 public receipt bridge 与已有 producer 的完整身份合同一致；F31-03 可使 Matrix companion 在正常错误后保留真实 owner 和清理证据。它们提高生产控制与数据通路可靠性，但任何一项通过测试都不能直接记为模型质量、全局 NDU 最优或真实多模态训练成功。

本批不改变 ROOT 的已有数值实验、不选择新候选、不把原失败与 UNKNOWN 清零。源级设计、普通回归的定义、实际 gate、科学结果和模型能力是不同证据，报告须分别引用。

## 后续可核方向

下一批锁定 provider effect/qualification/evidence 的 producer 与消费者、Supervisor paired-process/lease/handoff 的真实普通测试和内存性能范例。关注一个已经执行的 forward/训练结果进入哪些真实数据表、哪些 summary 或证据只要求 metadata，以及当前进程视图如何在恢复后继续观察。继续固定树、逐文件完整读，未知或未接线处按证据保留。
