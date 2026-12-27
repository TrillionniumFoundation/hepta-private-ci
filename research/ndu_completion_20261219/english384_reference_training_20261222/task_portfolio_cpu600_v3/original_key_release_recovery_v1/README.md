# Colab 原 key 释放恢复：已审源码，待恢复运行通道

这份修复针对一个具体的资源生命周期阻断：原任务已产生并收集科学结果，但旧 release effect 仍为 unknown。原 Router 对非 AUTH 的旧 release effect 只执行 reconcile；反复 inspect/collect 不会自动重新进入首次 release 路径。

候选使用同一原 key，通过原 dispatcher、原账户 launcher 和原 manage release 继续正常流程。活动任务、assignment、kernel idle、所有权和一次释放标记仍由原实现检查。观察器只记录有界的安全异常类型与执行位置，用来区分 Ledger 初始化、锁、任务检查、持久化和原释放阶段；不修改原方法或持久化状态。

Root 已逐行复核完整继任源码，并对父子补丁进行正反精确重建。原 dispatcher 在调用时验证其完整 source/interpreter 集合；观察器另显式核对四个源文件首末 SHA。本文不把四文件首末核对写成全部 25 文件的首末核对。

必须由外层执行器实施 150 秒子调用上限，H 留 240 秒收尾；观察器本身没有这两个定时器。外层捕获器尚在准备。若原调用超时、连接失联或显示 release_unknown，应保留原 H/key/日志，走原 reconcile/collect，不能重发 unassign。只有原 released receipt 和 Router 正常 collection 对账都成功后，才继续已打包的原 v3 科学任务。

本继任尚未执行：H=0，release continuation=0，当前服务状态未知。最新运行通道读取返回 tunnel_client_not_seen。已审的 GitHub Actions 均使用 hosted runners，没有生产 controller 的已有恢复入口；插件目录查询也没有发现已安装的独立宿主控制通道。恢复应使用现有 full-operator 服务和原配置。
