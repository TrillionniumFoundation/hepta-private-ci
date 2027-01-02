# 失败与不可变小块保管

原science20MiB/480件、run23MiB/512件、artifacts32MiB以及CPU/墙钟不提高。不能为节省空间删数值、slack、dual、梯度或失败事件。token只改物理编码，每个完整逻辑记录仍须逐字恢复。

首次token完整记录先fsync；每次引用再次读回完整原字。目录与文件关闭也fsync。对象已写但封套失败时保留对象，不能计封套完成；最后一次系统调用中断可以留下不完整行，原目录必须保管，禁止按计数补造。

每8个完整投影checkpoint只列已关闭且以后不再追加的成员。清单SHA是导航，不替代内容。Root读取每件时核bytes/SHA，正常Library保存并记录真实收据；worker0网络/0上传。最后close再生成checkpoint，失败也必须收回旧完整块和原始尾部。

完整custody包括实际目录、stdout/stderr、控制/外部观察、源码/inputs/metadata；公开摘要不替代。上传UNKNOWN按原身份追踪，不重投science。新根/home/qian-qi/HeptaRuntimeTasks/wsp-same12-schur-tokens-bd719729-r1的64MiB门只表当次可用空间，不是并行预留或宿主永不丢失保证。
