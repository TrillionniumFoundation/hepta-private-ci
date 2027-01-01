# Handoff8 修复版的 tomas 独立绑定与正常 plan 拒绝

这是明确绑定 account=tomas 的新请求 `ndu-memory-handoff8-282018-colab-tomas-v2`。SOURCE.py 已完整准备、分块回读，261916 字节；既有 262144 字节源码上限保持不变。

相比 qiqian v2，仅 request/account/manifest 相关绑定随账号变化。生产作用域修复、八项原菜单、六件原私有输入、费用和 CPU600/AS16GiB/artifact96MiB 正常资源合同均保持。完整绑定说明在 BINDING.json；原 qiqian v1 的失败与未完成收集不被覆盖。

准备任务 `1a2cfe1b7dc-17916-55d` 实际成功，四件来源文件与六件输入在准备前后全部保持身份；准备没有模型调用或 provider 请求。

随后通过正常 hepta-compute plan 入口执行的任务 `1a2cfe382b8-17916-56d` 退出码 2，完整结果为 NO_READY_ACCOUNT。该次观察发现 tomas 有一个运行时，要求 EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING。此前 readiness 曾报告零运行时；该观察不是之后资源分配的保证。

本请求没有 execute，没有 provider 科学提交。没有把已占用运行时当作本任务所有，也没有终止或重新绑定其他任务。当前正常 plan CLI 没有既有运行时绑定参数。

本目录完整保留准备源码、绑定、六输入 manifest、合同、实际准备与 plan 的普通入口请求、终态、原始输出和根端回读结论。下一次获得正常可用资源时只选择一个独立请求执行；本记录不授权重复运行仍为 UNKNOWN 的其他历史任务。

EARLIER_READINESS 为原始历史观察。原主机时间只作为证据保留；本记录不把旧观察描述为实时资源状态。
