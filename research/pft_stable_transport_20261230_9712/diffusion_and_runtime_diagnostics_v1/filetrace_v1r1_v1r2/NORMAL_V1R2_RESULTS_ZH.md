# 正常 Colab 文件元数据诊断 V1R2：诊断完成，正常 plan 仍失败

## 三层状态与证据缺口

Runtime 外层为 succeeded、退出码 0，终态发布确认，外层输出完整且持久。诊断器返回 completed，没有诊断错误，来源前后身份一致，已启动本地子进程终态明确。

内部 tracer 退出码为 2；通过该 tracer 观察的正常 CLI / plan 返回失败。现存投影为 top_ok=false、error_code=NO_READY_ACCOUNT、readiness_failures=[]、json_parsed=true、traversal_complete=true。诊断完成不等于 plan 成功、云科学执行或资源释放；科学 execute、collect、模型、前向均为 0。

空 readiness_failures 只是当前过滤器输出，不能证明全部账户正常、没有 Backend 失败或原依赖问题已消失。原始正常 plan stdout 没有保存，只有 2,418 B 与 SHA256 `388e233fc7d5163e98a916c84193b09ede5fe0dc9a92266af9e34e0cb2ebb2a0`。本报告不重建它，也不替换原投影。投影的覆盖性问题由后续有来源的审查处理，本次不重新运行 plan 填补缺口。

## 来源与真实工作量

操作器 18,676 B / `43e14cccc8f8a16e905f9b8bd59676c0266bd051df44d4e7664a79b4ad68fa15`；source freeze `50835339b923bdbd08b48cde174b19b44e3391a1f4abbf0b2c30fa0d3197f7b4`。诊断 stdin SHA 为 `b6c32a2083779fa3912a595e01523a05acd54db4a2f6abbaf2d89a324c56fff8`，外层请求文件 SHA 为 `fe3abab81f051c572c29876e439e59c7b0757e9dc79f0cd4798756f25e7abc33`。

全部 16 个来源前后相同，32 次 pin read 尝试全部完成，读取 20,276,734 B。tracer 启动尝试 1 次、完成 1 次，run marker 已创建，stream read 14,610 次。这些是实际计数，不是预算估算。

trace 观察到 7,530,233 B / `2311e1ac4d8e309595a98a226c9bc3b814cb8d30bc708897b3fb1b227dd8ca29`。过滤得到 114 个唯一候选、2,322 次候选事件；完整行 19,941，failed-call 行 19,793，parse skipped 160，非模块或范围外 17,459，最终残行 0 B。原计数逐字段保留，不假设它们形成互斥分区。

114 项只是指定目录中的失败模块文件查找候选，不是实际 ImportError 或 ModuleNotFoundError.name。正常导入可能尝试多个扩展名和位置，查找失败本身不证明模块不存在。有限候选全部保留在公开 JSON；原 trace 不公开，也未从候选重建原 trace。

lookup_coverage_complete=false、actual_exception_type=null、actual_missing_module=null 保持原值。系统共享库查找等未覆盖范围也不能据此排除。本轮没有得到能够唯一解释原 Backend 失败的实际异常证据。

## 终态、日志和成本

cleanup attempted/completed、local terminal confirmed=true、terminal unknown=false、errors=[]。只有一条 tracer wait4，退出码 2；signals attempted/sent 都为 0。原计数 children reaped=1、descendant records=0、proc reads=3、wait4 attempted=14,723、completed=14,721，不能把 wait 调用次数当作子进程数。

操作器 body：user CPU `0.488679 s`、system CPU `0.070159 s`、wall `23.63872906001052 s`、最大 RSS `50,256 KiB`。原 tracer wait4：user CPU `10.475093 s`、system CPU `1.184479 s`、最大 RSS `83,544 KiB`。计量范围不同，raw wait4 也不是独立 provider/service 成本；不盲加为去重全树 CPU。全树 cgroup 成本与外部服务费用仍为 null。body 成本不含解释器启动、最终序列化/写出与外部服务。

Runtime 外层 stdout 为 15,142 B / `b8f07e25ae5323351d920c4716ac742139d9f6896c88f3608228a2d2f9b4d8f0`，stderr 为 0 B。它与内部 2,418 B plan stdout 是不同流。外层工具 text/hex、本地原文与结果 JSON 均已逐项核对；内部原文仍只有 hash 与投影。

## 保全范围

原结果 JSON 为 22,783 B / `79c7d4b300b212775507bc150fead99c39ee876a98fe66c4001e5866ebdf15f2`。匹配 prepared、源码、freeze、准入、start/status/read 原回执和外层日志全部保存在新私包中。V1/V1R1 失败未重标为通过，旧 UNKNOWN 身份未触碰。

新增 154 项仅是文件与跨字段证据一致性核对，不是新资格或 SDK 执行。本次保全没有新增 H、认证、plan、科学、模型、测试或 Git 修改。
