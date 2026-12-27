# 从真实记录拟合已选动作的结果

[训练前检查](SUPPORT_RUN.md) · [原始运行清单](forecast_run.json) · [复核](forecast_run_check.py)

**新进程可以读出由同一条签名任务历史训练出的预测值。** 一条 read 样本仍然无法拟合完整动作表。增加独立的预测用途，明确记录当前动作的预测，保留原始的动作控制与完整训练要求。

## 两个问题如何分离

- [Bellman 训练](../../codex-rs/hepta-bellman-operator/src/owner_terminal.rs)先使用完整动作表的冻结描述。缺少保留标识、动作总数不足二或样本里真实选过 abstain 时拒绝此种预测。只去掉未选的保留列，其余动作都必须通过原拟合器的有效样本要求。原始训练描述仍参与新训练摘要。记录里没有的弃权收益继续未知。
- [共享宿主](../../codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs)从账本读取冻结数据，验证每条 Generator 对决策和 Memory 来源的绑定。[运行边界](../../codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)新增 TrainForecast，回复中只交付预测产物。不会交出可直接发布的候选句柄。原 TrainBound 保持完整训练语义。
- [学习接口](../../codex-rs/hepta-agentd/src/learning_terminal.rs)使用单独冻结的更新规则和绝对误差评价标识。要求训练者与所属阶段一致。记录数据集、父版本、头部字节摘要、开销及可回滚谱系。严格预检不能接管这个操作。单个二元样本上的绝对误差只用于测试方向，不能据此声称概率已校准。关于两种误差的差别见[六站计算](DAY_WEALTH_RESULTS.md)。

## 实际测试

[新测试](../../codex-rs/hepta-agentd/src/objective_published_learning_tests.rs)经签名 ObjectiveStart、已提交 Sparse、正式学习账本、Memory 授权及 Observer 结果进入训练。训练标签来自测试，真实动作为受控的 action.read。预测表恰有一个条目，样本数 1，均值 1。编码写盘并同步文件和目录后，另启进程从 Experience、Dataset、Training 三项回执验证版本和文件，恢复得到同一个 1。截断文件与查询 abstain 均失败。错误来源回执无法恢复。此版不发出评价回执，恢复只能查回已经预约的 Evaluation。

第一次类型检查因旧六参数调用失配失败。保留原接口并抽出按目标分派的函数后，第一次筛选集有 20 项通过、1 项失败。旧冷恢复测试无条件要求候选文件不存在，这与成功训练的场景冲突。改为比较新进程前后所有文件和缺失状态，未成功训练的路径仍断言无候选。修正后 21 项筛选测试全部通过。将此前的签名期限测试修正接入同一父树后，重新检查、构建本版 CLI 并分别运行两个包。

|范围|通过|跳过|
|---|---:|---:|
|Bellman operator|67|0|
|Agentd|470|13|

Agentd 按完整测试标识保留此前七份原始日志的全部 469 个通过项。两个包均为 signedcheck、四个测试线程、锁定离线、零次重试。报告记录各次失败、原始日志摘要和 Agentd 最终 JUnit。源树 10626 个路径、10497 个不同对象。对独立副本执行两个包的 just fix 和一次 just fmt。仍有告警，建议仅涉及旧测试辅助函数与另一个无关文件，均未带入这次 11 个源码文件。

~~~bash
python3 -B forecast_run_check.py "$COMMIT"
python3 -B forecast_run_check.py "$COMMIT" --logs "$LOGDIR" --cli "$CLI"
~~~
