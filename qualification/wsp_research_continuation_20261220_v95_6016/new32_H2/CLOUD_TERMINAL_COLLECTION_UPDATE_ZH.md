# 新32实体 H2：原云端成功，首次收集失败仍在恢复

这是早期未确认快照之后的新证据。原 `ACTUAL_CONTROL_STATUS_SNAPSHOT.json` 和 `H2_STATUS_SNAPSHOT_ZH.md` 保留原字，记录当时的超时和未知状态；本补充没有把它们倒改成成功。

正式 retained status 已确认同一原任务 `succeeded`、云端 exit 0、提交次数 1、进程组已停止。原验证清单含 30 科学工件及 stdout/stderr 两个流，科学工件总计 4,498,414 字节。完整叶文件身份见 [ORIGINAL_TERMINAL_ARTIFACT_IDENTITIES.json](ORIGINAL_TERMINAL_ARTIFACT_IDENTITIES.json)。这些是原 adapter 的验证清单身份，尚不等同于全部工件已被本次独立审计收取。

随后的首次正式 `collect` 控制器权威 exit 2，完整 stdout 为 `COLAB_ADAPTER_OPERATION_FAILED`，stderr 为空。当前尚未确认 `COLLECTED` 或资源释放；质量结果和实际 forward 计数尚未读取。因此不能把控制失败称为模型质量失败，也不能从云端 exit 0 推定三臂优劣或全部恢复门通过。正在按原业务、原 adapter 和原来源定位文件下载、结果登记、释放中的故障阶段，不重派模型。

云进程收据起止区间为 **171.67418551445007 秒**，不是 GPU 活跃时间。管理控制器区间分别为原 execute 340.964 秒、后继 live inspect 90.647 秒、retained status 1.683 秒、首次 collect 15.675 秒。正式 live inspect 的内层观察超时为 90 秒。各区间单列；下载、资格、历史编辑器交付、端点发现/训练及其他失败成本继续保留，不把这些管理耗时当 GPU 费用或完整总成本。

三端点、32实体、六格式、评分和预算保持已冻结定义，没有新增编辑器、训练或候选。后处理源码在本次 H2 启动后、任何 H2 质量读取之前冻结，不能称为执行前预注册。只有原业务正常收集及释放确认、全部30+2原件闭合后，才按已审源码执行一次导出、取件、字节提取与保存输出独审。恢复工作继续进行。
