# 唯一 Colab 执行包装

科学源码固定于 d2c678e6e66b398bc44331cd86955f18296f04b5；本包装不改变算法、参数、网格、精度或验收门。

- 请求：hcsn-state-projection-d2c678-20261230-v1
- payload SHA256：acd08fe354f6726b2c586be90be85c0cd09e16d658960822ac801144482c5a6f
- payload 字节：97870
- 包含 10 个已核对来源文件；科学入口依其 SOURCE_MANIFEST 校验。
- 子进程在 NumPy 导入前调用 sched_setaffinity，固定实际一个已准入 CPU；RLIMIT_AS 软/硬限均为 1 GiB；BLAS/OMP 环境线程数为 1。
- 外层父进程以 240 秒硬超时监督子进程，超时杀死同一子进程组并保留现有结果；没有重试科学面板。
- 科学代码继续执行 180 秒与 400000 Gaussian 请求门。
- SOURCE/PROGRESS/结果/请求日志/精确链以及归档失败均按冻结合同保存；完整子归档仅在收据 SHA 核对后作为内层 ZIP 保留，否则收集已有部分文件。
- 包装准备、子进程、外层归档和恢复各自记录；Colab profile 的 600 秒是监督与收集容量，不是新增科学预算。
- 必须同时读取科学 acceptance、最终 receipt acceptance 与实际资源设置，退出码 0 不证明通过。

本文件发布时 payload 仅作 AST/hash 检查，科学执行尚未启动。执行结果另行归档。
