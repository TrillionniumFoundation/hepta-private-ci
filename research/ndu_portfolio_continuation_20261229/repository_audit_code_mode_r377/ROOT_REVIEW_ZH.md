# Code-mode transport/provider 全文审计

新增15份固定基线原件，共131,882字节，canonical覆盖1541/3898，剩余2357。gRPC/process/WebSocket连接、代际cell ID、执行claim、取消等待、callback准入与关闭路径已经逐字审读；没有运行provider或测试。

关键边界：gRPC的60秒transport deadline不涵盖后续notification settle的全部时间；recent callback ID保留4096项而非无限历史；process_group不等同本层已经逐个回收所有后代；结果大小检查发生在完整JSON序列化后。以上按实际源码范围记录，未把单文件边界升级为已复现生产故障。

本批与训练Colab allocation拒绝互相独立。正常训练入口已拒绝未确认归属的runtime，未开始科学子进程；记录另行保留。全仓和最新main全量审计尚未完成。
