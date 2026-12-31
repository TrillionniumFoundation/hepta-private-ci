# 参数适配器资格 V1R1：独立补丁审阅

本说明保留原V1问题及原freeze，不改原报告/生产源。只读基底完整源码和新diff，独立重建diff逐字相同；并核新freeze的八份文件实际bytes/SHA。

|对象|字节|SHA256|
|---|---:|---|
|原V1 freeze|1859|e4a4fa49b08613b7b5074c09410f858cdcd241579c6c5d78d6710c450ddbd552|
|新V1R1 freeze|2104|b89ea20d2e92f88d25d7a038763f1dad8d9f88149b0f8652828629ac61433ff4|
|新operator|13068|d8409045f3815a58bb4a49363b6173d21c21972c5026b88e5b35073d45dad41d|
|新protocol|7343|e3017a864c2ba4036d21dae8524912e6d18b353b61d158e1fa6dd99364ecad35|

六份未改成员——三生产源、fixture、test、cleanup——与V1原字节一致。测试计划仍9组、64入口、7返回/57预期拒绝，原真实来源pin不变。

## R1分支修补

新增分支放在原finalize_cost之后，因此不会再被其process=None默认逻辑覆盖：

- process=None且child_start_attempted为真：执行/终态保持unknown，partial_child_work_may_be_unknown=true，cleanup_completed=false，complete_child_cost_available=false，完整CPU/RSS=null。
- process=None且未尝试启动：明确childCPU=0、waited RSS=null；不以累计RUSAGE_CHILDREN峰值冒充不存在的child RSS。
- 已取得handle的正常wait4或原bounded cleanup路径不变；旧observed_reaped_child_usage字段保留，没有删除部分真实观测。

child_started_scope明确只计Popen返回的handle，不能用0把未返回handle的启动尝试解释为0执行。成功门仍要求child_terminal_received、exit0、完整成本、无超时/日志超限及无errors，未因补丁放宽。故原失败成本缺口在这个冻结实现中已静态闭合。

## C1范围措辞

新receipt与协议明确parent CPU/wall截至最终JSON序列化/写入之前，不等同整个父进程退出成本。父cleanup CPU属于parent；等待及cleanup墙钟包含在child wall，wait4 CPU仍只表示child自身。此措辞与实际取样位置一致。

## 判定

对新freeze的静态审阅通过，当前无剩余具体源码阻断。这个判定不表示运行资格已通过，也不证明完整真实参数取得成功；根线程后续实际资格与任何真实读取仍是不同记录。本peer没有执行新旧资格、模型、数组或故障注入，0源码import，0Git写入。根线程负责唯一后续派发和发布。

