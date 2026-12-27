# Pocket4 再次核对：权重未变，当前暂停原因已变化

本轮通过既有 HeptaRuntime 入口完整读取 control 和 evaluation 两个原状态文件，并重新计算当前 adapter 的完整 SHA。三次只读操作独立完成，不构成跨文件原子快照；设备原时间分别保留为 control `1797938542354`、evaluation `1797938569403`、admission `1797938542138`，不把这些时间解释成用户日历中的研究持续时间。

控制器仍报告 114 个完成任务、2 个失败、0 个运行、0 个已准入；worker lease 未取得，等待 `NEW_TRAINING_RESOURCE_PREFLIGHT`。本次资源原因是 `HOST_AVAILABLE_MEMORY_BELOW_8GIB`：可用内存 7,189,209,088 B，低于现有 8,589,934,592 B 门槛。full-memory PSI 的 avg10 和 avg60 均为 0.06。上一轮 V88 是可用内存超过门槛但 PSI 压力阻塞，两次现场读数不同，不能沿用旧原因。

当前 adapter 仍为 9,988 B、SHA256 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。训练谱系字段逐项与 V88 一致：完成任务数不是累计梯度更新次数，每个 job 从配置父模型开始、job 之间重置优化器；固定预算终点的 price 阶段与独立 ACT 阶段分开。没有从文件的“训练中”命名推断存在正在运行的训练进程。

控制器中候选 `8fe51f35…` 仍为 `NO_FORWARD_TRIAL`，future_observations 为 0，且明确 registration 不是性能结果。评价累计仍为 1,005 observed、3,431 censored、71 REJECTED，自动交易、owner connected、promotion 均为 false。这只描述本次读取的控制器登记，不否定主分支另行封存的 WATCH226 evaluation-only cohort；本轮没有读取其逐行原件。

工作负载与资源压力之间的因果关系在原状态中为 `NOT_ESTABLISHED`。本轮没有加载模型、前向、训练、刷新数据、写参数、改服务或查询 broker。公开摘要保留原文件完整 SHA；含本机路径的原状态文件单独保留。

[结构化摘要](PUBLIC_SUMMARY.json)。
