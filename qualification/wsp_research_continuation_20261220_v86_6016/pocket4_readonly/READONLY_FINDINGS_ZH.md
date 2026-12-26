# Pocket4 V86：实际训练状态与权重只读复核

本次读取两个完整原始状态文件，并独立核对当前 adapter 的完整 SHA256。远端 `status.at_ms=1797923476319`、`admission.at_ms=1797923476128` 原样保留，文档的用户日历按 2026-12-20 America/New_York。分别读取的文件不构成跨文件原子快照。

## 当前结果

队列完成114、失败2、运行0、已准入0。状态仍为 `HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`，等待 `NEW_TRAINING_RESOURCE_PREFLIGHT`。本次内存记录为6,938,304,512字节，低于8,589,934,592字节既有门槛，`admit_new_worker=false`。本轮没有触发训练数据刷新，成熟样本数没有被重新判定。

当前候选ID为 `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`。adapter 9,988字节，SHA256 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，与V81一致。登记仍为 `NO_FORWARD_TRIAL`、future observations为0；原登记不是性能否决。自动交易与 canonical agentd owner connected 均为false。

## 对“反复训练”的具体解释

当前训练血缘明确 `completed_jobs_are_cumulative_updates=false`、`optimizer_reset_each_job=true`、`optimizer_reset_between_epochs=false`。每个episode从配置的父模型起步，episode内部连续优化，而不是把114个已完成任务解释成114轮连续增量学习。price阶段最多32个不同样本、64步；辅助ACT阶段最多20对、40个不同样本、80步，并只更新ACT参数。该记录描述的是训练机制，不证明训练收益。

权重编辑研究必须同时保留三个不同的问题：资源准入不足、缺少新一次前瞻收益证据、已保存数据上的表示和价值控制缺陷。即使离线参数编辑满足预算，也不能自动补出未发生的前瞻观测。当前继续使用HeptaRuntime云端进行公开模型比较，并在隔离工件上验证Hepta候选；没有触碰Pocket4正在使用的权重、服务、交易配置或broker。

## 可核验边界

本轮模型调用0、参数写入0、服务变更0、broker查询0。完整私有原件分别24,645和9,636字节；公共提交仅包含本报告和结构化摘要，不附进程详情与私人路径。摘要的来源哈希可与保留原件核对。

结构化结果：[PUBLIC_SUMMARY.json](PUBLIC_SUMMARY.json)。
