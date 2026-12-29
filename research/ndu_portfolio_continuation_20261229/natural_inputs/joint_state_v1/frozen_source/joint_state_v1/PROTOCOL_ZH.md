# 控制器与模型状态的共同事务

原 completion dispatcher 先提交模型状态，后提交控制器进度。两次提交之间退出时，模型已前进而控制器仍指向旧槽位。真实 tensor durable bridge 已解决单个模型状态与 outbox 的原子性；本候选补跨控制器与所选模型的共同事务。

新 profile `hepta.joint-forward-state.v1` 复用已冻结的资源类型和 SQLite 机制，不改旧 owner。run 显式声明一个 coordinator。batch 包含 coordinator 及至多四个不同模型；dispatch/cleanup 必须带模型，setup/wait/close 仅带 coordinator。coordinator 的四轴资源预留为零，但单独占用操作名额。

admit_batch 在一个事务中验证所有 frontier、动作、操作名、共享余额和总操作数，再统一预留。任一成员拒绝使整个 admission 回滚。batch 保存完整有序 tickets，完成时不能取子集或混入其他 batch。

首个 batch 成功 admission 后，数据库触发器冻结 run 的成员集合；后续不能注册新成员。run 的配置和初始预算也在同一次创建事务中写入。

神经执行发生在成功预留之后。complete_batch 在同一事务中检查全部 pending 与前驱 snapshot，按净存储字节差检查额度，同时提交模型与 controller 实际 payload、frontier、outbox、操作结果和事件。调用者只能在共同事务成功后取得已提交输出。close 要求所有模型已停止。

执行或序列化失败由 fail_batch 一起标记失败，保留已扣费。提交结果未知时冻结本地对象并查询原 batch/operation，不能重做神经计算或退款。admission 后退出保留已付 pending，默认拒绝恢复重试。

restore_portfolio 在一个事务中验证全部注册成员的 immutable binding、实际字节、revision、state digest 和状态。coordinator 必须 active，其他成员 active/stopped，无 pending/failed；全部 epoch 同时增加。任何成员校验失败都不推进任何 epoch。旧单成员 admit/complete/fail/restore 入口在新 profile 中拒绝。

原子性适用于一个可信本地 owner。opaque payload 的控制语义、tensor shape 与策略映射仍由 adapter 检查。先做标准库字节夹具和真实 OS 退出资格，再接实际 HCSN；它不是多机事务、断电实测或外部网络 exactly-once。新增协调操作须计入新执行合同，不能自动沿用原 completion 最优值或预算声明。HIA 尚未在本候选中实现。
