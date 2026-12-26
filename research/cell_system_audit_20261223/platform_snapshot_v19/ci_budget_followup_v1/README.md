# CI 构建预算修复候选

原两取消 job 的完整日志已在上级目录保留。本目录从原流直接解析四条完整 planner JSON：两 shard 均 full_workspace=true，Nextest hash:2/4 或 hash:4/4，196包全部保留；初始3条helper构建、后续4个实际binary身份各已留存。

原源码的 full-workspace 分支对每 shard 保留完整 Cargo 构建，不只有 shard0。两项在40分钟附近取消与原配置吻合，取消actor仍无直接证明。候选把四项job统一为已有shard0的有限120分钟预算并修正过时注释，其他字节不变；不调整单测试期限、覆盖、features、重试或失败规则。

本目录只是可审候选。原run51529838132尚有运行作业；没有更新其PR head、取消、重跑或用新结果替换旧结果。等原作业终态后再将这项已审改动接入产品分支。120分钟不是已实测的充足保证。
